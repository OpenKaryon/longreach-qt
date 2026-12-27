# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Functional legacy payload inventory regressions; no builds, guests or security scans."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ios_expectations', ROOT / 'scripts/run/ios-legacy/expectations.py')
expectations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(expectations)


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


class IosRecipeTests(unittest.TestCase):
    def test_examples_receive_the_coordinator_job_count(self):
        path = ROOT / 'scripts/build/ios-qt4/build-apps.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'make_command')
        scope = {'os': os, 're': re}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), scope)
        for jobs in ('1', '6', '32', '0', '-1', '33', 'invalid'):
            with patch.dict(os.environ, PARALLEL_JOBS=jobs):
                if jobs in ('1', '6', '32'):
                    self.assertEqual(scope['make_command'](), ['make', '-j' + jobs])
                else:
                    with self.assertRaises(ValueError):
                        scope['make_command']()

    def test_avfoundation_current_item_and_replacement(self):
        path = 'qtmultimedia/src/plugins/avfoundation-legacy/mediaplayer/avfmediaplayersession.mm'
        with tempfile.TemporaryDirectory() as work:
            for patch in sorted((ROOT / 'patches/qt5/ios-legacy-modules').glob('*.patch')):
                subprocess.run(['git', 'apply', '--include=' + path, str(patch)], cwd=work, env=os.environ.copy(), check=True)
            source = (Path(work) / path).read_text(encoding='utf-8')
        self.assertIn('audioAvailableChanged(m_audioAvailable = false)', source)
        self.assertIn('videoAvailableChanged(m_videoAvailable = false)', source)
        self.assertEqual(source.count('applyLegacyGain(m_playerItem, m_session, setFileGain)'), 1)
        self.assertEqual(source.count('applyLegacyGain([(AVFMediaPlayerSessionObserver*)m_observer playerItem], this, setFileGain)'), 2)
        self.assertIn('[item setAudioMix:mix]', source)

    def test_qt5_legacy_module_plan_includes_unified_diffs(self):
        path = ROOT / 'scripts/build/ios-examples/sdk.sh'
        self.assertIn('git apply --numstat --include="$module/*"', path.read_text())
        patches = sorted((ROOT / 'patches/qt5/ios-legacy-modules').glob('*.patch'))
        self.assertEqual([int(p.name[:2]) for p in patches], list(range(1, len(patches) + 1)))
        with tempfile.TemporaryDirectory() as source:
            for module, expected in [('qtmultimedia', [1, 2, 4, 5, 8, 9]), ('qtlocation', [2, 6]), ('qtsensors', [2, 7])]:
                selected = []
                for item in patches:
                    files = subprocess.check_output(['git', 'apply', '--numstat', '--include=' + module + '/*',
                                                     str(item)], cwd=source, env=os.environ.copy())
                    if files:
                        selected.append(int(item.name[:2]))
                self.assertEqual(selected, expected)

    def test_optimized_python_must_not_bypass_required_checks(self):
        candidates = [p for folder in (ROOT / 'scripts/build', ROOT / 'scripts/run')
                      for pattern in ('ios*/**/*.py', 'ios-*.py') for p in folder.glob(pattern)]
        for path in candidates:
            tree = ast.parse(path.read_text(encoding='utf-8'))
            if not any(isinstance(node, ast.Assert) for node in ast.walk(tree)):
                continue
            guard = next(node for node in tree.body if isinstance(node, ast.If))
            code = compile(ast.Module(body=[guard], type_ignores=[]), str(path), 'exec', optimize=1)
            with self.assertRaisesRegex(SystemExit, 'assertions enabled'):
                exec(code, {})


class LegacyNativeExpectationTests(unittest.TestCase):
    def test_baselines_match_exact_original_native_witnesses(self):
        data = json.loads(expectations.DATA.read_text(encoding='utf-8'))
        snapshot_path = ROOT / data['snapshot_path']
        # The retained authoring snapshot used CRLF, while Git stores LF.
        # Reconstruct each explicit complete-file representation and match the
        # original recorded SHA; never substitute a normalized producer ID.
        lf = snapshot_path.read_bytes().replace(b'\r\n', b'\n')
        variants = {'Git LF JSON': lf, 'explicit CRLF JSON': lf.replace(b'\n', b'\r\n')}
        matched = [name for name, value in variants.items()
                   if hashlib.sha256(value).hexdigest() == data['snapshot_sha256']]
        self.assertEqual(len(matched), 1)
        profiles = {p['profile']: p for p in json.loads(snapshot_path.read_text(encoding='utf-8'))['profiles']}
        for generation, config in data['profiles'].items():
            for name in config['native_witnesses']:
                original = profiles[name]
                witness = data['native_witnesses'][name]
                self.assertEqual(original['payload_manifest_sha256'], witness['payload_manifest_sha256'])
                self.assertEqual(original['native_results_archive_sha256'], witness['native_results_archive_sha256'])
                self.assertEqual(original['SDK']['fingerprint'], witness['SDK_fingerprint'])
                self.assertEqual(len(original['applications']), 8)
                for app in original['applications']:
                    checks = data['baselines'][generation][app['name']]
                    self.assertEqual(canonical(checks), app['named_checks_sha256'])
                    self.assertEqual(expectations.counts(checks), [app['counts'][k] for k in ['PASS', 'FAIL', 'SKIP']])
                    self.assertEqual(canonical(checks), witness['named_checks_sha256'][app['name']])
                    if app['name'] == 'qt-selftest':
                        self.assertEqual(app['stdout_sha256'], witness['selftest_stdout_sha256'])
                self.assertEqual(data['native_route_observations'][generation], witness['native_default_audio_routes'])

    def test_new_inventory_preserves_routes_and_requires_storage_and_core_xml(self):
        for generation, version, totals, routes in [
                ('qt5', '4.0', [512, 0, 98], {'input': True, 'output': True}),
                ('qt5', '4.3', [512, 0, 98], {'input': True, 'output': True}),
                ('qt6', '5.0', [502, 0, 84], {'input': False, 'output': True})]:
            with self.subTest(generation=generation, version=version):
                checks, provenance = expectations.profile(generation, version)
                self.assertEqual(len(checks), 8)
                self.assertEqual([sum(expectations.counts(app)[i] for app in checks.values()) for i in range(3)], totals)
                self.assertNotIn('multimedia/audioinput-output-construct', checks['qt-selftest'])
                for direction, present in routes.items():
                    self.assertEqual(checks['qt-selftest']['multimedia/audio%s-construct' % direction], 'PASS' if present else 'SKIP')
                self.assertEqual(provenance['native_route_observations'], routes)
                changes = provenance['inventory_changes']
                self.assertEqual(len(changes), 5 if generation == 'qt5' else 2)
                if generation == 'qt5':
                    self.assertEqual({key: changes[0][key] for key in ['app', 'check', 'from', 'to']},
                                     {'app': 'qt-selftest', 'check': 'io/storageinfo', 'from': 'SKIP', 'to': 'PASS'})
                    self.assertEqual({change['check'] for change in changes[1:3]},
                                     {'core5compat/sax-reader-and-handlers', 'core5compat/regexp-codec-linkedlist'})
                    for change in changes[1:3]:
                        self.assertEqual((change['app'], change['from'], change['to']), ('qt-selftest', 'SKIP', 'PASS'))
                        self.assertEqual(checks['qt-selftest'][change['check']], 'PASS')
                self.assertEqual({change['check'] for change in changes[-2:]}, {'image/tiff', 'image/webp'})
                for change in changes[-2:]:
                    self.assertEqual((change['app'], change['from'], change['to']), ('qt-selftest', 'SKIP', 'PASS'))
                    self.assertEqual(checks['qt-selftest'][change['check']], 'PASS')

    def test_all_other_named_outcomes_remain_the_original_contract(self):
        data = json.loads(expectations.DATA.read_text(encoding='utf-8'))
        for generation, version in [('qt5', '4.0'), ('qt5', '4.3'), ('qt6', '5.0')]:
            original = json.loads(json.dumps(data['baselines'][generation]))
            original['qt-selftest'].pop('multimedia/audioinput-output-construct')
            current, _ = expectations.profile(generation, version)
            current['qt-selftest'].pop('multimedia/audioinput-construct')
            current['qt-selftest'].pop('multimedia/audiooutput-construct')
            if generation == 'qt5':
                self.assertEqual(original['qt-selftest'].pop('io/storageinfo'), 'SKIP')
                self.assertEqual(current['qt-selftest'].pop('io/storageinfo'), 'PASS')
                for name in ['core5compat/sax-reader-and-handlers', 'core5compat/regexp-codec-linkedlist']:
                    self.assertEqual(original['qt-selftest'].pop(name), 'SKIP')
                    self.assertEqual(current['qt-selftest'].pop(name), 'PASS')
            for name in ['image/tiff', 'image/webp']:
                self.assertEqual(original['qt-selftest'].pop(name), 'SKIP')
                self.assertEqual(current['qt-selftest'].pop(name), 'PASS')
            self.assertEqual(current, original)

    def test_qt4_tls_contract_keeps_original_witnesses_and_declares_every_delta(self):
        data = json.loads(expectations.DATA.read_text(encoding='utf-8'))
        for version in ['3.2', '4.3']:
            checks, provenance = expectations.profile('qt4', version)
            self.assertEqual([sum(expectations.counts(app)[i] for app in checks.values()) for i in range(3)], [370,0,129])
            self.assertEqual(checks['qt-selftest']['network/ssl-value-types'], 'PASS')
            original = data['baselines']['qt4']
            self.assertEqual([sum(expectations.counts(app)[i] for app in original.values()) for i in range(3)], [359,0,135])
            self.assertIsNone(provenance['native_route_observations'])
            self.assertEqual(len(provenance['inventory_changes']),13)
            self.assertEqual(checks['qt-selftest']['image/ico'], 'PASS')
            for name in ['multimedia4/audio-device-info', 'multimedia4/audio-output-construct']:
                self.assertEqual(checks['multimedia-lab'][name], 'PASS')
            for change in provenance['inventory_changes']:
                self.assertEqual(checks[change['app']].pop(change['check']),change['to'])
                if change['from'] is not None:
                    checks[change['app']][change['check']]=change['from']
            self.assertEqual(checks,original)
            for name in ['net/tls-reject-untrusted-certificate','net/tls-reject-wrong-hostname']:
                self.assertEqual(expectations.profile('qt4',version)[0]['qt-selftest'][name],'SKIP')

    def test_qt4_manifest_records_real_tls_headers_archives_prl_and_licenses(self):
        spec = importlib.util.spec_from_file_location('qt4_sdk_manifest', ROOT / 'scripts/build/ios-qt4/sdk-manifest.py')
        manifest = importlib.util.module_from_spec(spec);spec.loader.exec_module(manifest)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {'sdk-inputs.json':'{"profile":"metadata fixture only"}',
                     'qt4-complete/mkspecs/qconfig.pri':'QT_CONFIG = static openssl-linked',
                     'qt4-complete/lib/libQtNetwork.prl':'QMAKE_PRL_LIBS = -L/build/tls/lib -lssl -lcrypto -llongreach-atomic',
                     'tls/include/openssl/ssl.h':'fixture TLS header',
                     'tls/lib/libssl.a':'fixture SSL archive',
                     'tls/lib/libcrypto.a':'fixture crypto archive',
                     'tls/lib/liblongreach-atomic.a':'fixture atomic archive',
                     'tls/share/licenses/legacy-tls/OpenSSL.txt':'fixture OpenSSL license',
                     'tls/share/licenses/legacy-tls/compiler-rt.txt':'fixture compiler-rt license'}
            for name in ['qmake','moc','rcc','uic']:
                files['qt4-complete/bin/'+name]='fixture host tool '+name
            for index in range(14):
                files['qt4-complete/lib/libQtFixture%d.a'%index]='fixture Qt archive %d'%index
            for name, value in files.items():
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(value)
            providers = ('sdk/Simulator.sdk/usr/lib/crt1.o', 'sdk/Simulator.sdk/usr/include/Test.h',
                         'sdk-original/Simulator.sdk/usr/include/Test.h', 'host/usr/lib/fixture.dylib',
                         'sdk-provider-resolution.json')
            for name in providers:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
            compiler=root/'compiler';compiler.write_bytes(b'fixture compiler')
            record=manifest.collect(root,root/'sdk-inputs.json',compiler)
            self.assertEqual(record,manifest.collect(root,root/'sdk-inputs.json',compiler))
            for name in files:
                if name!='sdk-inputs.json':
                    self.assertEqual(record['files'][name],hashlib.sha256((root/name).read_bytes()).hexdigest())
            self.assertEqual(record['compiler_sha256'],hashlib.sha256(compiler.read_bytes()).hexdigest())
            self.assertIn('native positive exchange not yet qualified',record['features']['TLS'])
            for name in providers:
                path = root / name
                path.write_bytes(b'changed')
                self.assertNotEqual(record, manifest.collect(root, root/'sdk-inputs.json', compiler), name)
                path.write_bytes(b'fixture')
            alias = root/'sdk/Simulator.sdk/Header'
            try:
                alias.symlink_to('usr/include/Test.h')
            except OSError:
                return  # Some Windows hosts disallow symlinks. CI checks the alias case.
            original = manifest.provider_ledger(root)
            alias.unlink()
            alias.symlink_to('usr/lib/crt1.o')
            self.assertNotEqual(original, manifest.provider_ledger(root))

    def test_unknown_sdk_profiles_have_no_fallback(self):
        for generation, version in [('qt4', '4.0'), ('qt5', '5.0'), ('qt6', '4.0'), ('qt6', '17.2')]:
            with self.assertRaises(ValueError):
                expectations.profile(generation, version)

    def test_current_common_source_has_the_declared_named_inventory(self):
        source = (ROOT / 'tests/qt-selftest/checks_multimedia.cpp').read_text(encoding='utf-8')
        self.assertNotIn('r.check("multimedia/audioinput-output-construct"', source)
        for direction in ['input', 'output']:
            self.assertEqual(source.count('r.check("multimedia/audio%s-construct"' % direction), 1)


    def test_focused_contracts_reuse_new_bundles_and_preserve_the_base_payload(self):
        data = json.loads(expectations.DATA.read_text(encoding='utf-8'))
        snapshot = json.loads((ROOT / data['snapshot_path']).read_text(encoding='utf-8'))
        profiles = {p['profile']: p for p in snapshot['profiles']}
        for generation, version in [('qt5', '4.0'), ('qt6', '5.0')]:
            checks, provenance = expectations.profile(generation, version)
            manifest = {'payload_id': 'new-producer', 'native_expectation_provenance': provenance,
                        'apps': [{'name': name, 'bundle_id': 'new.' + name} for name in checks]}
            original = json.loads(json.dumps(manifest))
            focused = expectations.focused_payloads(manifest, generation)
            self.assertEqual(manifest, original)
            self.assertEqual(set(focused), {'gallery-qml.json', 'gallery-gl.json', 'playback.json'} if generation == 'qt5' else {'gallery-qml.json', 'gallery-gl.json'})
            for kind, baseline in data['focused_baselines'][generation].items():
                filename = 'playback.json' if kind == 'playback' else 'gallery-' + kind + '.json'
                payload = focused[filename]
                self.assertEqual(payload['payload_id'], 'new-producer')
                self.assertEqual(len(payload['apps']), 1)
                app = payload['apps'][0]
                self.assertEqual(app['bundle_id'], 'new.' + baseline['app'])
                self.assertEqual(app['expected_checks'], baseline['expected_checks'])
                self.assertEqual(app['expected_counts'], [50 if kind == 'qml' else 4 if kind == 'gl' else 12, 0, 0])
                witness = next(s for s in profiles[baseline['native_profile']]['separate_suites'] if s['suite'] == kind)
                self.assertEqual(witness['result_sha256'], baseline['native_result_sha256'])
                self.assertEqual(app['expected_counts'], [witness['counts'][key] for key in ['PASS', 'FAIL', 'SKIP']])


    def test_selected_app_builds_emit_only_matching_focused_payloads(self):
        for generation, version, name, wanted in [
                ('qt5', '4.0', 'qt-selftest', set()),
                ('qt5', '4.3', 'quick-qml-gallery', {'gallery-qml.json'}),
                ('qt5', '4.0', 'multimedia-lab', {'playback.json'}),
                ('qt6', '5.0', 'multimedia-lab', set())]:
            _, provenance = expectations.profile(generation, version)
            manifest = {'payload_id': 'selected', 'native_expectation_provenance': provenance,
                        'apps': [{'name': name, 'bundle_id': 'selected.' + name}]}
            self.assertEqual(set(expectations.focused_payloads(manifest, generation)), wanted)


    def test_audio_output_payload_reuses_multimedia_and_preserves_base(self):
        for generation, version in [('qt4', '3.2'), ('qt4', '4.3'), ('qt5', '4.0'), ('qt6', '5.0')]:
            _, provenance = expectations.profile(generation, version)
            manifest = {'payload_id': 'new-source', 'files': {'bundle': 'unchanged'},
                        'native_expectation_provenance': provenance,
                        'apps': [{'name': 'multimedia-lab', 'bundle_id': 'same.multimedia',
                                  'arguments': ['-platform', 'ios', '--selftest', '--longreach-return-grace-ms=1000']},
                                 {'name': 'qt-selftest', 'bundle_id': 'same.core'}]}
            original = json.loads(json.dumps(manifest))
            focused = expectations.audio_output_payloads(manifest)
            self.assertEqual(manifest, original)
            self.assertEqual(set(focused), {'audio-output.json'})
            payload = focused['audio-output.json']
            self.assertEqual(payload['files'], manifest['files'])
            self.assertEqual(payload['payload_id'], 'new-source')
            self.assertEqual(len(payload['apps']), 1)
            app = payload['apps'][0]
            self.assertEqual(app['bundle_id'], 'same.multimedia')
            self.assertEqual(app['arguments'], ['-platform', 'ios', '--selftest-audio-output', '--longreach-return-grace-ms=1000'])
            self.assertEqual(app['expected_counts'], [8, 0, 0])
            self.assertEqual(len(app['expected_checks']), 8)
            self.assertEqual(set(app['expected_checks'].values()), {'PASS'})
            self.assertEqual(app['required_artifacts'], [])
            self.assertFalse(payload['native_expectation_provenance']['audio_output_requirement']['audible_or_hardware_qualification'])

    def test_audio_output_payload_keeps_other_selected_apps_unchanged(self):
        manifest = {'apps': [{'name': 'qt-selftest', 'bundle_id': 'core.only'}]}
        self.assertEqual(expectations.audio_output_payloads(manifest), {})
        self.assertEqual(manifest, {'apps': [{'name': 'qt-selftest', 'bundle_id': 'core.only'}]})


class LegacyRuntimeContextTests(unittest.TestCase):
    """CI-only preflight rejection fixtures; no Simulator process is started."""

    def setUp(self):
        import ast
        import os
        import subprocess
        from unittest import mock
        self.ast, self.mock = ast, mock
        self.tree = ast.parse((ROOT / 'scripts/run/ios-legacy/guest-run.py').read_text())
        function = next(node for node in self.tree.body
                        if isinstance(node, ast.FunctionDef)
                        and node.name == 'inspect_active_runtime_context')
        module = ast.Module(body=[function], type_ignores=[])
        namespace = {'os': os, 'hashlib': hashlib, 'subprocess': subprocess}
        exec(compile(module, 'guest-run.py', 'exec'), namespace)
        self.inspect = namespace['inspect_active_runtime_context']
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.services = []
        for version in ['4.0', '4.3']:
            path = self.base / ('Developer ' + version) / 'SpringBoard.app/SpringBoard'
            path.parent.mkdir(parents=True)
            path.write_bytes(('original fixture ' + version).encode())
            self.services.append(path)
        self.requested = self.services[1]
        self.digest = hashlib.sha256(self.requested.read_bytes()).hexdigest()
        self.uid = os.getuid() if hasattr(os, 'getuid') else 501

    def observe(self, rows, exit_code=0, expected=None):
        process = self.mock.Mock(returncode=exit_code)
        process.communicate.return_value = ('\n'.join(rows).encode(), b'')
        with self.mock.patch('subprocess.Popen', return_value=process) as launch:
            with self.mock.patch('os.getuid', return_value=self.uid, create=True):
                result = self.inspect(str(self.requested), self.digest if expected is None else expected)
        return result, launch

    def row(self, path, pid=120, uid=None):
        return '%d %d 1 %s' % (self.uid if uid is None else uid, pid, path)

    def test_idle_guest_can_boot_requested_runtime(self):
        result, launch = self.observe([self.row('/usr/bin/python')])
        self.assertTrue(result['passed'])
        self.assertEqual(result['active_services'], [])
        self.assertEqual(result['requested_sha256'], self.digest)
        self.assertEqual(launch.call_args.args[0],
                         ['/bin/ps', '-axww', '-o', 'uid=,pid=,ppid=,comm='])

    def test_matching_runtime_with_spaces_and_other_user_context(self):
        result, _ = self.observe([self.row(self.requested),
                                  self.row(self.services[0], pid=121, uid=self.uid + 1)])
        self.assertTrue(result['passed'])
        self.assertEqual(len(result['active_services']), 1)
        self.assertEqual(result['active_services'][0]['pid'], 120)
        self.assertEqual(result['active_services'][0]['sha256'], self.digest)

    def test_old_springboard_prevents_new_application_launch(self):
        result, _ = self.observe([self.row(self.services[0])])
        self.assertFalse(result['passed'])
        self.assertFalse(result['active_services'][0]['matches_requested_sdk'])
        self.assertEqual(result['active_services'][0]['path'], str(self.services[0]))

    def test_duplicates_are_not_a_single_matching_context(self):
        for second in self.services:
            with self.subTest(second=second):
                result, _ = self.observe([self.row(self.requested), self.row(second, pid=121)])
                self.assertFalse(result['passed'])
                self.assertEqual(len(result['active_services']), 2)

    def test_failed_or_incomplete_process_snapshot_is_not_idle(self):
        for rows, code in [([], 1), (['501 120'], 0), (['invalid 120 1 /usr/bin/python'], 0)]:
            with self.subTest(rows=rows, code=code):
                result, _ = self.observe(rows, exit_code=code)
                self.assertFalse(result['passed'])
                self.assertIn('error', result)

    def test_changed_or_missing_service_is_not_a_valid_context(self):
        self.requested.write_bytes(b'changed after initial payload validation')
        result, launch = self.observe([])
        self.assertFalse(result['passed'])
        launch.assert_not_called()
        self.requested.unlink()
        result, _ = self.observe([])
        self.assertFalse(result['passed'])

    def test_unreadable_active_service_fails_without_killing_it(self):
        self.services[0].unlink()
        with self.mock.patch('os.kill') as kill:
            result, _ = self.observe([self.row(self.services[0])])
        self.assertFalse(result['passed'])
        kill.assert_not_called()

    def test_actual_case_loop_saves_partial_failure_before_case_or_launcher(self):
        import contextlib
        import io
        import os
        import sys
        # Execute the real production loop: rejection must occur before case
        # creation/launch, preserving an earlier completed application's result.
        loops = [node for node in self.tree.body if isinstance(node, self.ast.For)
                 and isinstance(node.iter, self.ast.Subscript)
                 and isinstance(node.iter.value, self.ast.Name)
                 and node.iter.value.id == 'manifest']
        self.assertEqual(len(loops), 2)
        record = {'applications': [{'name': 'already-complete', 'passed': True}],
                  'all_passed': False}
        preflight = {'passed': False, 'error': 'previous runtime still active'}
        namespace = {'manifest': {'apps': [{'name': 'next-app'}]}, 'record': record,
                     'inspect_active_runtime_context': lambda *args: dict(preflight),
                     'service_path': str(self.requested),
                     'service_expected': {'SpringBoard': self.digest}, 'json': json,
                     'os': os, 'sys': sys, 'output': str(self.base)}
        module = self.ast.Module(body=[loops[-1]], type_ignores=[])
        with self.mock.patch('os.mkdir') as mkdir, self.mock.patch('subprocess.Popen') as launch:
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                exec(compile(module, 'guest-run.py', 'exec'), namespace)
        self.assertEqual(stopped.exception.code, 2)
        mkdir.assert_not_called()
        launch.assert_not_called()
        saved = json.loads((self.base / 'results.json').read_text())
        self.assertEqual(saved['applications'], record['applications'])
        self.assertFalse(saved['all_passed'])
        self.assertEqual(saved['runtime_context_preflights'][0]['application'], 'next-app')
        self.assertEqual(saved['runtime_context_failure'], preflight['error'])



class LegacyDeviceTargetTests(unittest.TestCase):
    """Target/profile and exporter rejection fixtures run in CI only."""

    @classmethod
    def setUpClass(cls):
        import runpy
        cls.select = staticmethod(runpy.run_path(str(ROOT / 'scripts/build/ios-legacy/target.py'))['select_profile'])

    def test_application_data_follows_runtime_unless_overridden(self):
        import runpy
        for generation, sdk, expected in [('qt4', None, '4.3'), ('qt4', '3.2', '3.2'),
                                           ('qt5', None, '4.3'), ('qt5', '4.0', '4.0'),
                                           ('qt6', None, '5.0')]:
            folder = 'ios-qt4' if generation == 'qt4' else 'ios-legacy'
            parse = runpy.run_path(str(ROOT / 'scripts/build' / folder / 'run.py'))['parse_options']
            argv = [] if generation == 'qt4' else [generation, '--sdk-archive', 'fixture']
            if sdk:
                argv += ['--sdk-version', sdk]
            with self.subTest(generation=generation, sdk=sdk):
                self.assertEqual(parse(argv)[1].application_data_version, expected)
                override = argv + ['--application-data-version', '4.3']
                self.assertEqual(parse(override)[1].application_data_version, '4.3')

    def test_existing_simulator_defaults_and_sdk_names(self):
        for generation, version in [('qt5', '4.3'), ('qt6', '5.0')]:
            target = self.select(generation)
            self.assertEqual(target['architecture'], 'i386')
            self.assertEqual(target['version'], version)
            self.assertEqual(target['triple'], 'i386-apple-ios' + version + '-simulator')
            self.assertEqual(target['sdk_canonical_name'], 'iphonesimulator' + version)
            self.assertEqual(target['qmake_spec'], 'longreach-ios-legacy-simulator-clang')
        self.assertEqual(self.select('qt5', '4.0')['sdk_path'], '/build/sdk/iPhoneSimulator4.0.sdk')

    def test_explicit_unsigned_arm_profiles(self):
        for generation, version, architecture in [
                ('qt5', version, architecture) for version in ['4.0', '4.3'] for architecture in ['armv6', 'armv7']
                ] + [('qt6', '5.0', 'armv7')]:
            target = self.select(generation, version, 'device', architecture)
            self.assertEqual(target['triple'], architecture + '-apple-ios' + version)
            self.assertEqual(target['sdk_path'], '/build/sdk/iPhoneOS' + version + '.sdk')
            self.assertEqual(target['qmake_sdk'], 'iphoneos')
            self.assertEqual(target['qmake_spec'], 'longreach-ios-legacy-device-clang')

    def test_incompatible_or_implicit_device_identities_are_rejected(self):
        for args in [('qt4',), ('qt5', '5.0'), ('qt6', '4.0'),
                     ('qt5', '4.0', 'device'), ('qt5', '4.0', 'device', 'i386'),
                     ('qt6', '5.0', 'device', 'armv6'), ('qt5', '4.0', 'simulator', 'armv7')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.select(*args)


class LegacyDeviceExportTests(unittest.TestCase):
    """Execute the actual exporter with tiny metadata fixtures, never a build or guest."""

    def setUp(self):
        import ast
        import contextlib
        import io
        import plistlib
        import shutil
        import sys
        from unittest import mock
        self.ast, self.contextlib, self.io, self.mock = ast, contextlib, io, mock
        self.shutil, self.sys = shutil, sys
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.names = [name for name in (ROOT / 'tests/expected-apps.txt').read_text().splitlines()
                      if name and not name.startswith('#') and name != 'smoke-runner']
        self.assertEqual(len(self.names), 8)
        self.platform = 'iPhoneOS'
        self.format = 'Mach-O arm'
        self.subtype = 'CPU_SUBTYPE_ARM_V7'
        self.signed = False
        for name in self.names:
            bundle = self.redirect('/apps/build') / name / (name + '.app')
            bundle.mkdir(parents=True)
            (bundle / name).write_bytes(('metadata-only executable fixture: ' + name).encode())
            info = {'MinimumOSVersion': '4.0', 'CFBundleSupportedPlatforms': [self.platform],
                    'CFBundleExecutable': name, 'CFBundleIdentifier': 'fixture.' + name,
                    'UIDeviceFamily': [1, 2]}
            (bundle / 'Info.plist').write_bytes(plistlib.dumps(info))
        metadata = {'/work/sdk-inputs.json': {'generation': 'qt5', 'sdk_version': '4.0',
                    'target_platform': 'device', 'architecture': 'armv7', 'fingerprint': 'fixture-sdk'},
                    '/work/sdk-manifest.json': {'fixture': True},
                    '/work/sources-prepared.json': {'modules': []},
                    '/apps/source-inputs-sha256.json': {'fixture': True},
                    '/inputs/client-inputs.json': {'fixture': True},
                    '/build/sdk-provider-resolution.json': {'fixture': True}}
        for name, value in metadata.items():
            path = self.redirect(name); path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))
        for component in ['libcxx', 'libcxxabi', 'compiler-rt']:
            path = self.redirect('/build/licenses') / (component + '-LICENSE.txt')
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text('metadata fixture license')
        for name in ['/work/sources/qtbase/LICENSE', '/work/tls/share/licenses/legacy-tls/OpenSSL.txt']:
            path = self.redirect(name); path.parent.mkdir(parents=True, exist_ok=True); path.write_text('metadata fixture license')

    def redirect(self, value):
        path = Path(value)
        if path.is_absolute() and any(str(path) == prefix or str(path).startswith(prefix + '/')
                                      for prefix in ['/apps', '/work', '/inputs', '/build']):
            return self.base / str(path).lstrip('/')
        return path

    def tool_output(self, command, **kwargs):
        tool = Path(command[0]).name
        if tool == 'llvm-readobj':
            return ('Format: ' + self.format + '\nMachHeader {\n  CpuSubType: ' + self.subtype + ' (0x9)\n'
                    '  Flags [ MH_NOUNDEFS ]\n}\nNeededLibraries [\n /usr/lib/libSystem.B.dylib\n]\n'
                    'MinVersion {\n Cmd: LC_VERSION_MIN_IPHONEOS\n Size: 16\n Version: 4.0\n SDK: 4.0\n}\n')
        if tool == 'llvm-objdump':
            return 'Load command: LC_CODE_SIGNATURE\n' if self.signed else 'Load command: LC_SEGMENT\n'
        if tool == 'llvm-nm':
            return ' U _puts\n' if '--undefined-only' in command else '0 T _main\n0 T __Z5qMainiPPc\n0 T _OPENSSL_init_ssl\n'
        self.fail('Exporter attempted an unexpected external command: ' + repr(command))

    def execute_export(self):
        script = ROOT / 'scripts/build/ios-legacy/export.py'
        tree = self.ast.parse(script.read_text())
        tree.body = [node for node in tree.body
                     if not (isinstance(node, self.ast.ImportFrom) and node.module == 'pathlib')]
        copyfile, copytree = self.shutil.copyfile, self.shutil.copytree
        def redirected_copyfile(source, destination, *args, **kwargs):
            return copyfile(self.redirect(source), self.redirect(destination), *args, **kwargs)
        def redirected_copytree(source, destination, *args, **kwargs):
            return copytree(self.redirect(source), self.redirect(destination), *args, **kwargs)
        with self.mock.patch.object(self.sys, 'argv', [str(script), 'qt5', ';'.join(self.names)]):
            with self.mock.patch('subprocess.check_output', side_effect=self.tool_output), \
                 self.mock.patch('shutil.copyfile', side_effect=redirected_copyfile), \
                 self.mock.patch('shutil.copytree', side_effect=redirected_copytree), \
                 self.contextlib.redirect_stdout(self.io.StringIO()):
                exec(compile(tree, str(script), 'exec'), {'__file__': str(script), 'Path': self.redirect})

    def test_same_eight_apps_export_without_simulator_claims_or_collectors(self):
        self.execute_export()
        root = self.redirect('/apps/export')
        payload = json.loads((root / 'payload.json').read_text())
        self.assertEqual({app['name'] for app in payload['apps']}, set(self.names))
        self.assertEqual(payload['target_platform'], 'device')
        self.assertEqual(payload['architecture'], 'armv7')
        self.assertEqual(payload['target_execution'], 'NOT_RUN')
        self.assertNotIn('simulator_profile', payload)
        self.assertNotIn('native_expectation_provenance', payload)
        for app in payload['apps']:
            self.assertNotIn('expected_counts', app)
            self.assertNotIn('expected_checks', app)
        for name in ['guest-run.py', 'legacy-session.m', 'check-rejected-identity.py', 'iossim-reference']:
            self.assertFalse((root / name).exists())

    def test_device_export_does_not_publish_wrong_cpu_or_signed_payloads(self):
        for kind in ['i386', 'wrong-ARM-subtype', 'signed']:
            with self.subTest(kind=kind):
                root = self.redirect('/apps/export')
                if root.exists(): self.shutil.rmtree(root)
                self.format = 'Mach-O 32-bit i386' if kind == 'i386' else 'Mach-O arm'
                self.subtype = 'CPU_SUBTYPE_ARM_V6' if kind == 'wrong-ARM-subtype' else 'CPU_SUBTYPE_ARM_V7'
                self.signed = kind == 'signed'
                with self.assertRaises(AssertionError): self.execute_export()
                self.assertFalse((root / 'payload.json').exists())



class LegacyQt6ProviderPreparationTests(unittest.TestCase):
    @unittest.skipUnless(__import__('os').name == 'posix', 'SDK symlink fixture requires POSIX')
    def test_sdk5_provider_resolution_preserves_target_profile(self):
        import ast
        import contextlib
        import io
        import plistlib
        import subprocess
        import sys
        import tarfile
        from unittest import mock
        script = ROOT / 'scripts/build/ios-legacy/prepare.py'
        tree = ast.parse(script.read_text())
        stop = next(i for i, node in enumerate(tree.body)
                    if isinstance(node, ast.FunctionDef) and node.name == 'sha')
        tree.body = [node for node in tree.body[:stop]
                     if not (isinstance(node, ast.ImportFrom) and node.module == 'pathlib')]
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            def redirect(value):
                path = Path(value)
                if path.is_absolute() and any(str(path) == prefix or str(path).startswith(prefix + '/')
                                              for prefix in ['/build', '/work', '/inputs']):
                    return base / str(path).lstrip('/')
                return path
            def write(name, value):
                path = redirect(name); path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
                return path
            write('/inputs/build-inputs.json', json.dumps({'sdk_version': '5.0', 'architecture': 'i386'}).encode())
            write('/inputs/snow-host-inputs.json', json.dumps({'files': [{'path': '/usr/lib/libSystem.B.dylib'}]}).encode())
            provider = b'positive provider-resolution fixture, not an SDK binary\n'
            write('/build/host/usr/lib/libSystem.B.dylib', provider)
            redirect('/work').mkdir()
            settings = plistlib.dumps({'Version': '5.0', 'CanonicalName': 'iphonesimulator5.0'})
            with tarfile.open(redirect('/inputs/sdk50.tar.xz'), 'w:xz') as archive:
                info = tarfile.TarInfo('iPhoneSimulator5.0.sdk/SDKSettings.plist')
                info.size = len(settings); archive.addfile(info, io.BytesIO(settings))
                info = tarfile.TarInfo('iPhoneSimulator5.0.sdk/usr/lib/libSystem.dylib')
                info.type = tarfile.SYMTYPE; info.linkname = '/usr/lib/libSystem.B.dylib'
                archive.addfile(info)
            run = subprocess.run
            def redirected_run(command, **kwargs):
                return run([str(redirect(arg)) if str(arg).startswith('/') else arg for arg in command], **kwargs)
            namespace = {'__file__': str(script), 'Path': redirect}
            with mock.patch.object(sys, 'argv', [str(script), 'qt6']), \
                 mock.patch('subprocess.run', side_effect=redirected_run), \
                 contextlib.redirect_stdout(io.StringIO()):
                exec(compile(tree, str(script), 'exec'), namespace)
            self.assertEqual(namespace['target']['triple'], 'i386-apple-ios5.0-simulator')
            original = redirect('/work/sdk-original/iPhoneSimulator5.0.sdk/usr/lib/libSystem.dylib')
            derived = redirect('/work/sdk/iPhoneSimulator5.0.sdk/usr/lib/libSystem.dylib')
            self.assertEqual(str(original.readlink()), '/usr/lib/libSystem.B.dylib')
            self.assertFalse(derived.is_symlink())
            self.assertEqual(derived.read_bytes(), provider)
            report = json.loads(redirect('/work/sdk5-provider-resolution.json').read_text())
            self.assertEqual(report['resolved'], [{'path': 'usr/lib/libSystem.dylib', 'host_path': '/usr/lib/libSystem.B.dylib'}])


if __name__ == '__main__':
    unittest.main()
