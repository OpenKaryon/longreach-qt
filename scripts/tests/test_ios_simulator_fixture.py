# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Simulator launch and installation receipts using local fixture bundles."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ios_simulator_fixture', ROOT / 'scripts/run/ios-simulator.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class SimulatorFixtureTests(unittest.TestCase):
    def test_interactive_gallery_requires_both_rotations_and_retained_edit(self):
        run_id = "a" * 32

        def sample(section=6, orientation=1, checked=False, state=4):
            w, h = (400, 800) if orientation == 1 else (800, 400)
            return dict(pid=97, run=run_id, state=state, section=section,
                        orientation=orientation, checked=checked, width=w, height=h)

        events = [sample(section=0), sample(checked=True), sample(),
                  sample(orientation=8), sample(orientation=2), sample(),
                  sample(state=2), sample(state=0), sample(state=2),
                  sample(), sample(checked=True)]

        def trace(entries):
            return b"".join((json.dumps(dict(row, index=i)) + "\n").encode()
                            for i, row in enumerate(entries))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            data = root / "Documents" / "longreach" / run_id
            data.mkdir(parents=True)
            blob = trace(events)
            (data / "gallery-lifecycle.jsonl").write_bytes(blob)
            probe = dict(bundle_id="org.example", data_container=dict(exit_code=0, output=str(root)))
            with patch("builtins.input", return_value=""):
                proof = runner.collect_lifecycle(root, probe, dict(output="org.example: 97\n"), run_id)
                self.assertTrue(proof["passed"])
                self.assertEqual(proof["sha256"], hashlib.sha256(blob).hexdigest())
                for output in ("org.example: 98", "orgXexample: 97", "org.example: 97\norg.example: 98"):
                    with self.subTest(output=output):
                        self.assertFalse(runner.collect_lifecycle(
                            data.parent, probe, dict(output=output), run_id)["passed"])
        for index, change in [(1, dict(checked=False)), (2, dict(checked=True)), (3, dict(orientation=2)),
                              (4, dict(width=200)), (5, dict(orientation=0)), (7, dict(state=2)),
                              (7, dict(section=0)), (9, dict(pid=98)), (9, dict(run="b"*32)),
                              (9, dict(checked=True)), (10, dict(checked=False))]:
            with self.subTest(index=index, change=change):
                rows = list(events)
                rows[index] = dict(rows[index], **change)
                try:
                    verdict = runner.lifecycle_verdict(trace(rows), run_id, 97)
                except ValueError:
                    continue
                self.assertFalse(verdict["passed"])
        for invalid in [blob[:-1], blob + blob, b"", trace(events * 48)]:
            with self.assertRaises(ValueError):
                runner.lifecycle_verdict(invalid, run_id, 97)

    def test_gallery_requires_named_pages_and_actual_graphics_observations(self):
        names = ['section-count', 'first-frame', 'controls-fit', 'popup-controls-fit',
                 'table-delegates', 'shader/08', 'shader/09', 'particle-pixels']
        names.extend(f'{kind}/{page:02}' for page in range(14) for kind in ('layout', 'pixels', 'artifact'))
        entries = ''.join(f'PASS: qml/gallery-{name}\n' for name in names)
        frames = [dict(name=name, bytes=100) for name in runner.GALLERY_FRAMES]
        log = ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
               'OBSERVE: qml/gallery-renderer - backend=graphics\n'
               'OBSERVE: qml/shader-output/08 - status=2 shader pixels=123 green=52 blue=51 log=\n'
               'OBSERVE: qml/shader-output/09 - status=2 shader pixels=51 green=0 blue=0 log=\n'
               'OBSERVE: qml/particle-pixels - cyan particle pixels=4\n'
               + entries + '---- quick-qml-gallery-render: 50 passed, 0 failed, 0 skipped ----\n')

        def check(text, images):
            verdict = runner.parse_selftest(dict(output=text, exit_code=0), '5.15.19')
            self.assertTrue(verdict['passed'])
            return runner.gallery_evidence(verdict, text, images)

        result = check(log, frames)
        self.assertTrue(result['passed'])
        self.assertEqual(result['cyan_particle_pixels'], 4)
        self.assertEqual(result['shaders']['08']['blue'], 51)
        self.assertEqual(check(log, frames[:-1])['missing_frames'], ['quick-gallery-13.png'])
        for before, after in [('blue=51', 'blue=50'), ('shader pixels=51', 'shader pixels=50'),
                              ('pixels=4', 'pixels=3'), ('layout/09', 'layout/99'),
                              ('backend=graphics', 'backend=software')]:
            with self.subTest(observation=before):
                self.assertFalse(check(log.replace(before, after), frames)['passed'])

    def test_visual_launch_requires_current_install(self):
        for fault in ('bootstatus', 'migration', 'install', 'mismatch', 'replacement'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                app = root / 'fixture.app'
                app.mkdir()
                bundle_id = 'org.openkaryon.longreach-qt.fixture'
                (app / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='demo',
                                                                    CFBundleIdentifier=bundle_id)))
                binary = app / 'demo'
                binary.write_bytes(b'current')
                item = dict(name='demo', bundle=app.name, bundle_id=bundle_id, qt_version='5.15.19',
                            executable_sha256=runner.sha256(binary))
                manifest = root / 'apps.json'
                manifest.write_text(json.dumps(dict(apps=[item])))
                launches = []
                operations = []

                def command(args, timeout, environment=None):
                    operation = args[2]
                    operations.append(operation)
                    result = dict(exit_code=int(operation == fault), output='')
                    if operation == 'bootstatus' and fault == 'migration':
                        result['output'] = ('Status=3, isTerminal=YES, Elapsed=00:32.\n'
                                            '\tData Migration Failed\n')
                    if operation == 'get_app_container':
                        if args[-1] == 'data':
                            result['exit_code'] = 1
                        else:
                            result['output'] = str(app)
                            if fault == 'mismatch' or (fault == 'replacement' and launches):
                                binary.write_bytes(b'other')
                    if operation == 'launch':
                        launches.append(args)
                        result['output'] = ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
                                            'PASS: demo\n---- demo: 1 passed, 0 failed, 0 skipped ----\n')
                    return result

                args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'demo',
                        '--output', str(root / 'result'), '--open-after', 'demo']
                with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                        patch.object(runner, 'local_socket_scope', side_effect=lambda e: contextlib.nullcontext((dict(e), {}))), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 1)
                result = json.loads((root / 'result/results.json').read_text())
                if fault in ('bootstatus', 'migration'):
                    self.assertFalse(result['boot']['passed'])
                    self.assertEqual(operations, ['bootstatus'])
                    self.assertEqual(result['probes'], [])
                self.assertFalse(result['visual_install']['verified'])
                self.assertNotIn('opened_for_visual_check', result)
                self.assertEqual(len(launches), int(fault == 'replacement'))
                if launches:
                    self.assertIn('--console', launches[0])

    def test_multi_app_and_visual_launch_have_independent_owned_socket_directories(self):
        directories = []
        try:
            with tempfile.TemporaryDirectory() as work:
                root = Path(work)
                apps = []
                for name in ['first', 'second']:
                    bundle = root / (name + '.app')
                    bundle.mkdir()
                    binary = bundle / name
                    binary.write_bytes(b'positive runner fixture')
                    identifier = 'org.openkaryon.longreach-qt.fixture.' + name
                    (bundle / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable=name, CFBundleIdentifier=identifier)))
                    apps.append(dict(name=name, bundle=bundle.name, bundle_id=identifier, qt_version='5.15.19',
                                     executable_sha256=hashlib.sha256(binary.read_bytes()).hexdigest()))
                apps[0]['result_artifact'] = runner.RESULT_ARTIFACT
                manifest = root / 'apps.json'
                manifest.write_text(json.dumps(dict(apps=apps)))
                launches = []

                def command(args, timeout, environment=None):
                    output = ''
                    if args[2] == 'launch':
                        self.assertEqual(environment['SCOPED_SENTINEL'], 'caller-kept')
                        self.assertEqual(environment['SIMCTL_CHILD_TEST_SETTING'], 'chosen')
                        directory = Path(environment['SIMCTL_CHILD_LONGREACH_LOCAL_SOCKET_DIR'])
                        directories.append(directory)
                        self.assertTrue(directory.is_absolute() and directory.is_dir())
                        if os.name == "posix":
                            self.assertEqual(directory.stat().st_uid, os.getuid())
                            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
                        (directory / "fixture.socket").write_bytes(b"owned socket fixture")
                        launches.append(dict(directory=str(directory), artifact=environment['SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN']))
                        output = ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
                                  'PASS: positive-fixture\n---- fixture: 1 passed, 0 failed, 0 skipped ----\n')
                        if '--selftest' in args and args[-2].endswith('.first'):
                            self.assertEqual(environment['SIMCTL_CHILD_LONGREACH_SELFTEST_REPORT'], '1')
                            source = root / 'data/Documents/longreach' / environment['SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN']
                            source.mkdir(parents=True)
                            (source / runner.RESULT_ARTIFACT).write_text(output, encoding='utf-8')
                            output = output.replace('PASS: positive-fixture', 'PASwarning from stderr\nS: positive-fixture')
                    elif args[2] == 'get_app_container' and args[-1] == 'app':
                        output = str(root / (args[-2].split('.')[-1] + '.app'))
                    elif args[2] == 'get_app_container':
                        output = str(root / 'data')
                    return dict(command=args, exit_code=0, output=output)

                args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'positive-fixture',
                        '--output', str(root / 'results'), '--env', 'TEST_SETTING=chosen', '--open-after', 'first']
                make_directory = tempfile.mkdtemp
                def owned_directory(*args, **kwargs):
                    return make_directory(prefix="lrqt-ipc-", dir=root)
                with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                        patch.object(runner.tempfile, "mkdtemp", side_effect=owned_directory), \
                        patch.dict(os.environ, {'SCOPED_SENTINEL': 'caller-kept'}), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 0)
                result = json.loads((root / 'results/results.json').read_text())
                self.assertTrue(result['passed'])
                self.assertEqual(len(result['probes']), 2)
                self.assertTrue(result['boot']['passed'])
                first, second = result['probes']
                self.assertEqual(first['launch']['exit_code_scope'], 'simctl')
                self.assertEqual(result['opened_for_visual_check']['exit_code_scope'], 'simctl')
                self.assertEqual(first['result_channel'], 'report-artifact')
                self.assertFalse(first['console_verdict']['passed'])
                self.assertEqual(first['verdict']['named_checks'], {'positive-fixture': 'PASS'})
                self.assertEqual(first['result_report']['sha256'], first['artifacts'][0]['sha256'])
                self.assertEqual(second['result_channel'], 'console')  # Historical manifest, no implicit new requirement.
                self.assertEqual(len(launches), 3)
                self.assertEqual(len({entry['directory'] for entry in launches}), 3)
                self.assertEqual(len({entry['artifact'] for entry in launches}), 3)
                self.assertEqual([entry['local_socket_directory']['path'] for entry in result['probes']],
                                 [entry['directory'] for entry in launches[:2]])
                self.assertEqual(result['opened_for_visual_local_socket_directory']['path'], launches[2]['directory'])
                self.assertTrue(all(entry['local_socket_directory']['cleanup'] == 'removed' for entry in result['probes']))
                self.assertTrue(all(not Path(entry['directory']).exists() for entry in launches[:2]))
                self.assertEqual(result['opened_for_visual_local_socket_directory']['cleanup'], 'retained')
                self.assertTrue(Path(launches[2]['directory']).is_dir())
        finally:
            for directory in directories:
                if directory.exists():
                    (directory / "fixture.socket").unlink()
                    directory.rmdir()  # Only this positive fixture's retained visual directory.


if __name__ == '__main__':
    unittest.main()
