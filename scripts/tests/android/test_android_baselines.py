# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary coverage regressions, including formerly successful degraded GL."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import android_result_fixtures as fixtures

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('baselines', ROOT / 'scripts/run/android/android-baselines.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class CoverageTests(unittest.TestCase):
    def software_qml_report(self):
        names = ['qml/gallery-section-count', 'qml/gallery-first-frame',
                 'qml/gallery-controls-fit', 'qml/gallery-popup-controls-fit', 'qml/gallery-table-delegates']
        for page in range(14):
            names += [f'qml/gallery-{kind}/{page:02}' for kind in ('layout', 'pixels', 'artifact')]
        lines = ['OBSERVE: qml/gallery-renderer - backend=software'] + ['PASS: ' + name for name in names]
        lines += ['SKIP: ' + name + ' - unsupported by the actual software renderer'
                  for name in ('qml/gallery-shader/08', 'qml/gallery-shader/09', 'qml/gallery-particle-pixels')]
        return '\n'.join(lines) + '\n---- quick-qml-gallery-render: 47 passed, 0 failed, 3 skipped ----\n'

    def test_api10_software_qml_keeps_actual_counts_and_requires_every_ordinary_check(self):
        report = self.software_qml_report()
        for abi in ('x86', 'armeabi-v7a'):
            for newline in ('\n', '\r\n'):
                with self.subTest(abi=abi, newline=newline):
                    self.assertEqual(gate.require(5, 10, abi, 'quick-qml-gallery-render', report.replace('\n', newline)), (47, 0, 3))

    def test_software_qml_cannot_trade_missing_layout_for_another_pass(self):
        report = self.software_qml_report().replace('PASS: qml/gallery-layout/03', 'PASS: fixture/compensating-check')
        with self.assertRaisesRegex(ValueError, '47 ordinary'):
            gate.require(5, 10, 'x86', 'qml-gui', report)

    def test_software_qml_requires_exact_unavailable_operations_and_truthful_totals(self):
        report = self.software_qml_report()
        changed = [report.replace('SKIP: qml/gallery-shader/08', 'SKIP: fixture/unexpected-loss'),
                   report.replace('PASS: qml/gallery-layout/03', 'PASS: qml/gallery-layout/02'),
                   report.replace('3 skipped', '0 skipped'),
                   report.replace('PASS: qml/gallery-layout/03', 'SKIP: qml/gallery-layout/03').replace('47 passed', '46 passed').replace('3 skipped', '4 skipped'),
                   report.replace('PASS: qml/gallery-layout/03', 'FAIL: qml/gallery-layout/03').replace('47 passed', '46 passed').replace('0 failed', '1 failed')]
        for text in changed:
            with self.subTest(text=text[-160:]), self.assertRaises(ValueError):
                gate.require(5, 10, 'x86', 'qml-gui', text)

    def test_api21_never_inherits_api10_software_exceptions(self):
        for qt, abi in ((5, 'x86_64'), (6, 'x86')):
            with self.subTest(qt=qt, abi=abi), self.assertRaisesRegex(ValueError, 'not qualified'):
                gate.require(qt, 21, abi, 'qml-gui', self.software_qml_report())

    def test_graphics_qml_still_requires_shader_and_particle_success(self):
        report = self.software_qml_report().replace('backend=software', 'backend=graphics')
        report = report.replace('SKIP:', 'PASS:').replace('47 passed', '50 passed').replace('3 skipped', '0 skipped')
        self.assertEqual(gate.require(6, 21, 'x86', 'qml-gui', report), (50, 0, 0))
        missing = report.replace('PASS: qml/gallery-layout/03\n', '').replace('50 passed', '49 passed')
        with self.assertRaises(ValueError):
            gate.require(6, 21, 'x86', 'qml-gui', missing)
        report = report.replace('PASS: qml/gallery-shader/08', 'SKIP: qml/gallery-shader/08').replace('50 passed', '49 passed').replace('0 skipped', '1 skipped')
        with self.assertRaises(ValueError):
            gate.require(6, 21, 'x86', 'qml-gui', report)

    def test_software_qml_requires_an_unambiguous_actual_renderer(self):
        report = self.software_qml_report()
        for text in (report + 'OBSERVE: qml/gallery-renderer - backend=software\n',
                     report.replace('backend=software', 'backend=unknown'),
                     report.replace('backend=software', 'backend=graphics'),
                     report.replace('OBSERVE: qml/gallery-renderer - backend=software\n', '')):
            with self.subTest(text=text[-100:]), self.assertRaises(ValueError):
                gate.require(5, 10, 'x86', 'qml-gui', text)

    def test_historical_qml_reports_keep_the_original_policy(self):
        report = '---- quick-qml-gallery-render: 3 passed, 0 failed, 0 skipped ----\n'
        self.assertEqual(gate.require(5, 10, 'x86', 'qml-gui', report), (3, 0, 0))

    def audio_report(self, target, capture=0, playback=0):
        base = gate.policy(*target, 'qt-selftest')
        # Start with exactly the historical floor and ceiling, including one
        # combined audio SKIP (or PASS when both routes exist), then split it.
        ordinary_pass = base['min_pass'] - int(capture and playback)
        ordinary_skip = base['max_skip'] - int(not (capture and playback))
        passed = base['required_pass'][:]
        passed += [f'fixture/check-{i}' for i in range(ordinary_pass - len(passed))]
        lines = ['PASS: ' + name for name in passed]
        lines += [f'SKIP: fixture/skip-{i} - historical capability' for i in range(ordinary_skip)]
        lines += [f'OBSERVE: multimedia/default-audio-routes - input={capture} output={playback}']
        for direction, available in (('input', capture), ('output', playback)):
            lines.append(('PASS' if available else 'SKIP') + ': multimedia/audio' + direction + '-construct')
        for name in gate.TIMED_SYNC.CHECKS:
            acquired, elapsed = (0, 200) if name.endswith('-timeout') else (1, 250)
            lines.append(f'OBSERVE: {name} - attempt=1 ready=1 unavailable=1 armed=1 released_before_call=0 acquired={acquired} elapsed_ms={elapsed} joined=1 verdict=pass')
        count = (sum(line.startswith('PASS: ') for line in lines), 0,
                 sum(line.startswith('SKIP: ') for line in lines))
        lines.append(f'---- fixture: {count[0]} passed, 0 failed, {count[2]} skipped ----')
        return '\n'.join(lines) + '\n', count

    def test_split_audio_preserves_old_coverage_gate_and_actual_native_totals(self):
        for target in ((5, 10, 'x86'), (6, 21, 'x86')):
            for capture, playback in ((0, 0), (0, 1), (1, 0), (1, 1)):
                text, count = self.audio_report(target, capture, playback)
                for newline in ('\n', '\r\n'):
                    with self.subTest(target=target, routes=(capture, playback), newline=newline):
                        self.assertEqual(gate.require(*target, 'qt-selftest', text.replace('\n', newline)), count)

    def test_extra_audio_pass_cannot_replace_an_ordinary_pass(self):
        target = (6, 21, 'x86')
        text, count = self.audio_report(target, 0, 1)
        text = text.replace('PASS: fixture/check-0\n', '')
        text = text.replace(f'{count[0]} passed', f'{count[0] - 1} passed')
        with self.assertRaisesRegex(ValueError, 'coverage'):
            gate.require(*target, 'qt-selftest', text)

    def test_two_missing_audio_routes_cannot_hide_another_skip(self):
        target = (5, 10, 'x86')
        text, count = self.audio_report(target)
        text = text.replace('---- fixture:', 'SKIP: fixture/additional-loss\n---- fixture:')
        text = text.replace(f'{count[2]} skipped', f'{count[2] + 1} skipped')
        with self.assertRaisesRegex(ValueError, 'coverage'):
            gate.require(*target, 'qt-selftest', text)

    def test_split_audio_requires_consistent_inventory_outcomes_and_summary(self):
        text, count = self.audio_report((6, 21, 'x86'))
        mutations = [text.replace('input=0 output=0', 'input=1 output=0'),
                     text.replace('SKIP: multimedia/audioinput-construct\n', ''),
                     text + 'OBSERVE: multimedia/default-audio-routes - input=0 output=0\n',
                     text + 'SKIP: multimedia/audioinput-output-construct\n',
                     text.replace(f'{count[2]} skipped', f'{count[2] - 1} skipped')]
        for changed in mutations:
            with self.subTest(changed=changed[-150:]), self.assertRaisesRegex(ValueError, 'audio'):
                gate.require(6, 21, 'x86', 'qt-selftest', changed)

    def test_historical_counts_keep_their_original_audio_policy(self):
        count = (213, 0, 63)
        self.assertEqual(gate.audio_coverage('SKIP: multimedia/audioinput-output-construct\n', count), count)

    def test_historical_combined_check_can_already_have_a_route_inventory(self):
        # The parent of the split-audio change already printed this inventory.
        # Its single combined result must not opt in to split normalization.
        for target in ((5, 10, 'x86'), (6, 21, 'x86')):
            for capture, playback in ((0, 0), (0, 1), (1, 0), (1, 1)):
                text, _ = self.audio_report(target, capture, playback)
                lines = [line for line in text.splitlines()
                         if 'multimedia/audioinput-construct' not in line
                         and 'multimedia/audiooutput-construct' not in line
                         and not line.startswith('---- ')]
                lines += [('PASS' if capture and playback else 'SKIP')
                          + ': multimedia/audioinput-output-construct']
                base = gate.policy(*target, 'qt-selftest')
                counts = (base['min_pass'], 0, base['max_skip'])
                lines += [f'---- fixture: {counts[0]} passed, 0 failed, {counts[2]} skipped ----']
                with self.subTest(target=target, routes=(capture, playback)):
                    self.assertEqual(gate.require(*target, 'qt-selftest', '\n'.join(lines) + '\n'), counts)

    def sensor_report(self, count):
        baseline = gate.policy(5, 10, 'armeabi-v7a', 'qt-selftest-extended')
        passed = baseline['required_pass'][:]
        passed += [f'fixture/check-{i}' for i in range(baseline['min_pass'] - len(passed))]
        if count:
            passed += list(gate.NATIVE_SENSOR_CHECKS)
        skipped = [name for name in baseline['allowed_skip'] if name not in passed]
        lines = ['PASS: ' + name for name in passed] + ['SKIP: ' + name + ' - native capability limit' for name in skipped]
        lines += [f'OBSERVE: sensors/android-native-inventory - count={count}',
                  f'---- fixture: {len(passed)} passed, 0 failed, {len(skipped)} skipped ----']
        return '\n'.join(lines) + '\n'

    def test_arm_native_sensor_skips_require_zero_os_inventory(self):
        self.assertEqual(gate.require(5, 10, 'armeabi-v7a', 'qt-selftest-extended', self.sensor_report(0)), (106, 0, 7))
        self.assertEqual(gate.require(5, 10, 'armeabi-v7a', 'qt-selftest-extended', self.sensor_report(4)), (109, 0, 4))
        report = self.sensor_report(0)
        for changed in (report.replace('count=0', 'count=4'),
                        report.replace('count=0', 'count=-1'),
                        report.replace('OBSERVE: sensors/android-native-inventory - count=0', ''),
                        report + 'OBSERVE: sensors/android-native-inventory - count=0\n',
                        self.sensor_report(4).replace('count=4', 'count=0')):
            with self.subTest(report=changed), self.assertRaisesRegex(ValueError, 'native Android sensor|Native Android sensor'):
                gate.require(5, 10, 'armeabi-v7a', 'qt-selftest-extended', changed)

    def test_arm_sensor_allowance_cannot_hide_another_missing_check(self):
        report = self.sensor_report(0).replace('PASS: fixture/check-0', 'SKIP: fixture/check-0')
        report = report.replace('SKIP: sensors/android-queue-lifecycle', 'PASS: sensors/android-queue-lifecycle')
        with self.assertRaisesRegex(ValueError, 'unexpected SKIP: fixture/check-0'):
            gate.require(5, 10, 'armeabi-v7a', 'qt-selftest-extended', report)

    def test_native_passes_cannot_compensate_for_missing_ordinary_coverage(self):
        report = self.sensor_report(4)
        for i in range(3):
            report = report.replace(f'PASS: fixture/check-{i}\n', '')
        report = report.replace('109 passed', '106 passed')
        with self.assertRaisesRegex(ValueError, 'Native sensor PASS cannot replace'):
            gate.require(5, 10, 'armeabi-v7a', 'qt-selftest-extended', report)

    def report(self, passed=13, skipped=1):
        checks = ['qgl/widget-context', 'qgl/vertex-buffer', 'qgl/framebuffer-render-readback',
                  'qgl/shader-program', 'qgl/gallery-triangle-render']
        checks += [f'fixture/check-{index}' for index in range(max(0, passed - len(checks)))]
        lines = ['PASS: ' + c for c in checks]
        if skipped:
            lines.append('SKIP: qgl/pixel-buffer - unavailable')
        return '\n'.join(lines) + f'\n---- gl-heavy: {passed} passed, 0 failed, {skipped} skipped ----\n'

    def test_qualified_gl(self):
        self.assertEqual(gate.require(4, 10, 'x86', 'gl', self.report()), (13, 0, 1))

    def test_degraded_gl_is_rejected(self):
        for report in (self.report(2, 12), self.report().replace('PASS: qgl/shader-program', 'SKIP: qgl/shader-program')):
            with self.assertRaises(ValueError):
                gate.require(4, 10, 'x86', 'gl', report)

    def test_strict_and_ordinary_limits(self):
        for report in ('---- cpp23: 25 passed, 0 failed, 1 skipped ----',
                       '---- cpp23: 26 passed, 0 failed, 0 skipped ----'):
            with self.assertRaises(ValueError):
                gate.require(6, 21, 'x86', 'strict-cxx23', report)
        with self.assertRaises(ValueError):
            gate.require(5, 10, 'x86', 'qt-selftest', '---- qt-selftest: 213 passed, 0 failed, 63 skipped ----')

    def test_unknown_target_and_ambiguous_report(self):
        with self.assertRaises(KeyError):
            gate.require(4, 21, 'unknown', 'gl', self.report())
        with self.assertRaises(ValueError):
            gate.require(4, 10, 'x86', 'gl', self.report() * 2)

    def qt4_report(self, target, case, with_skips=True):
        baseline = gate.policy(*target, case)
        passed = baseline['required_pass'][:]
        passed += [f'fixture/check-{index}' for index in range(baseline['min_pass'] - len(passed))]
        skipped = baseline['allowed_skip'] if with_skips else []
        text = '\n'.join(['PASS: ' + name for name in passed] +
                         ['SKIP: ' + name + ' - expected module/platform limitation' for name in skipped])
        return text + f'\n---- fixture: {len(passed)} passed, 0 failed, {len(skipped)} skipped ----\n'

    def test_qt4_shared_named_profiles_accept_known_limits_and_fewer_skips(self):
        for target in ((4, 10, 'x86'), (4, 21, 'x86_64'), (4, 21, 'arm64-v8a')):
            for case in ('selftest', 'widgets', 'multimedia', 'network', 'gl'):
                for with_skips in (True, False):
                    with self.subTest(target=target, case=case, skips=with_skips):
                        result = gate.require(*target, case, self.qt4_report(target, case, with_skips))
                        self.assertEqual(result[1], 0)
                        self.assertEqual(gate.require(*target, case, self.qt4_report(target, case, with_skips).replace('\n', '\r\n')), result)

    def test_qt4_compensating_pass_cannot_hide_a_new_skip(self):
        target = (4, 21, 'x86_64')
        text = self.qt4_report(target, 'selftest')
        text = text.replace('PASS: fixture/check-0', 'SKIP: fixture/check-0 - lost capability')
        text = text.replace('SKIP: core/versionnumber - expected module/platform limitation',
                            'PASS: core/versionnumber')
        with self.assertRaisesRegex(ValueError, 'unexpected SKIP: fixture/check-0'):
            gate.require(*target, 'selftest', text)

    def test_qt4_required_checks_cannot_disappear_behind_another_pass(self):
        for target in ((4, 10, 'x86'), (4, 21, 'x86_64'), (4, 21, 'arm64-v8a')):
            for case in ('selftest', 'widgets', 'multimedia', 'network', 'gl'):
                baseline = gate.policy(*target, case)
                critical = baseline['required_pass'][0]
                text = self.qt4_report(target, case).replace('PASS: ' + critical + '\n', 'PASS: fixture/replacement\n')
                with self.subTest(target=target, case=case), self.assertRaisesRegex(ValueError, 'missing required PASS:'):
                    gate.require(*target, case, text)

    def test_qt4_duplicate_missing_or_falsely_summarized_named_checks_fail(self):
        target = (4, 21, 'x86_64')
        text = self.qt4_report(target, 'network')
        mutations = [text.replace('SKIP: ssl/supported - expected module/platform limitation', ''),
                     text.replace('SKIP: ssl/supported - expected module/platform limitation', 'SKIP: network/websocket-server-construct - duplicate'),
                     text.replace('SKIP: ssl/supported - expected module/platform limitation', 'FAIL: ssl/supported - falsely summarized'),
                     text.replace('PASS: network/udp-bind-construct', 'PASS: network/tcp-server-construct'),
                     text.replace('PASS: network/udp-bind-construct', 'PASS: ssl/supported').replace('\n', '\r\n')]
        for changed in mutations:
            with self.subTest(text=changed), self.assertRaisesRegex(ValueError, 'named outcomes|duplicate named'):
                gate.require(*target, 'network', changed)

    def test_qt4_named_policy_change_is_shared_but_does_not_relax_other_targets(self):
        catalog = json.loads(gate.BASELINES.read_text())
        catalog['named_profiles']['qt4-network']['allowed_skip'].append('fixture/new-common-check')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'baselines.json'
            path.write_text(json.dumps(catalog))
            with patch.object(gate, 'BASELINES', path):
                for api, abi in ((10, 'x86'), (21, 'x86_64'), (21, 'arm64-v8a')):
                    self.assertEqual(gate.policy(4, api, abi, 'network')['max_skip'], 3)
                self.assertNotIn('allowed_skip', gate.policy(5, 21, 'x86_64', 'qt-selftest'))
            catalog['named_profiles']['qt4-network']['allowed_skip'].append('network/tcp-server-construct')
            path.write_text(json.dumps(catalog))
            with patch.object(gate, 'BASELINES', path), self.assertRaisesRegex(ValueError, 'Invalid named'):
                gate.policy(4, 21, 'x86_64', 'network')

    def test_donut_named_profiles_accept_only_declared_limits_and_fewer_skips(self):
        target = (4, 4, 'armeabi')
        for case in ('selftest', 'network'):
            for with_skips in (True, False):
                for newline in ('\n', '\r\n'):
                    text = self.qt4_report(target, case, with_skips).replace('\n', newline)
                    with self.subTest(case=case, skips=with_skips, newline=newline):
                        self.assertEqual(gate.require(*target, case, text)[1], 0)
        policy = gate.policy(*target, 'selftest')
        self.assertEqual(policy['min_pass'], 103)
        self.assertEqual(policy['max_skip'], 122)
        self.assertIn('xmlpatterns/xquery-eval', policy['allowed_skip'])
        self.assertIn('xmlpatterns/extras', policy['allowed_skip'])
        self.assertIn('script/engine-eval', policy['required_pass'])
        self.assertNotIn('xmlpatterns/xquery-eval', policy['required_pass'])
        for case in ('graphics', 'painting', 'strict'):
            self.assertEqual(gate.policy(*target, case)['max_skip'], 0)

    def test_donut_lost_noncritical_pass_cannot_hide_below_recorded_floor(self):
        target = (4, 4, 'armeabi')
        text = self.qt4_report(target, 'selftest')
        # Keep the named critical checks and all permitted skips. Losing even
        # an unnamed ordinary check must fail, despite truthful totals.
        changed = text.replace('PASS: fixture/check-0\n', '')
        changed = changed.replace('103 passed', '102 passed')
        with self.assertRaisesRegex(ValueError, 'coverage .*102'):
            gate.require(*target, 'selftest', changed)

    def test_donut_same_counters_cannot_hide_replaced_skip_or_required_pass(self):
        target = (4, 4, 'armeabi')
        for case in ('selftest', 'network'):
            policy = gate.policy(*target, case)
            text = self.qt4_report(target, case)
            allowed = policy['allowed_skip'][0]
            changed = text.replace('SKIP: ' + allowed + ' - expected module/platform limitation',
                                   'SKIP: fixture/lost-capability - unexpected')
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, 'unexpected SKIP'):
                gate.require(*target, case, changed)
            required = policy['required_pass'][0]
            changed = text.replace('PASS: ' + required + '\n', 'PASS: fixture/replacement\n')
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, 'missing required PASS'):
                gate.require(*target, case, changed)

    def test_donut_duplicate_missing_or_falsely_summarized_checks_fail(self):
        target = (4, 4, 'armeabi')
        text = self.qt4_report(target, 'network')
        first = 'SKIP: network/websocket-server-construct - expected module/platform limitation'
        second = 'SKIP: ssl/supported - expected module/platform limitation'
        for changed in (text.replace(second, ''), text.replace(second, first),
                        text.replace(second, 'FAIL: ssl/supported - hidden failure')):
            with self.subTest(text=changed), self.assertRaisesRegex(ValueError, 'named outcomes|duplicate named'):
                gate.require(*target, 'network', changed)

    def test_donut_extension_does_not_allow_xmlpatterns_skips_on_installed_abis(self):
        for target in ((4, 10, 'x86'), (4, 21, 'x86_64'), (4, 21, 'arm64-v8a')):
            policy = gate.policy(*target, 'selftest')
            expected = (116, 118) if target == (4, 21, 'x86_64') else (114, 120)
            self.assertEqual((policy['min_pass'], policy['max_skip']), expected)
            self.assertIn('xmlpatterns/xquery-eval', policy['required_pass'])
            self.assertNotIn('xmlpatterns/xquery-eval', policy['allowed_skip'])
            text = self.qt4_report(target, 'selftest')
            text = text.replace('PASS: xmlpatterns/xquery-eval', 'PASS: fixture/replacement')
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'missing required PASS'):
                gate.require(*target, 'selftest', text)

    def test_named_profile_extensions_reject_duplicates_and_required_pass_conflicts(self):
        catalog = json.loads(gate.BASELINES.read_text())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'baselines.json'
            for extra in ('process/run', 'script/engine-eval'):
                changed = json.loads(json.dumps(catalog))
                changed['targets']['4/4/armeabi']['selftest']['allowed_skip'].append(extra)
                path.write_text(json.dumps(changed))
                with self.subTest(extra=extra), patch.object(gate, 'BASELINES', path):
                    with self.assertRaisesRegex(ValueError, 'Invalid named'):
                        gate.policy(4, 4, 'armeabi', 'selftest')

    def core_xml_report(self):
        text = fixtures.stdout(5, 10, 'x86', 'qt-selftest')
        skips = ''.join(f'SKIP: fixture/unavailable-{i} - unavailable\n' for i in range(61))
        return text.replace('---- fixture:', skips + '---- fixture:').replace('0 skipped', '61 skipped')

    def test_qt5_x86_requires_the_qualified_core_xml_outcomes(self):
        rule = gate.policy(5, 10, 'x86', 'qt-selftest')
        self.assertEqual((rule['min_pass'], rule['max_skip']), (215, 61))
        self.assertTrue({'core5compat/regexp-codec-linkedlist', 'core5compat/sax-reader-and-handlers'} <= set(rule['required_pass']))
        self.assertEqual(gate.require(5, 10, 'x86', 'qt-selftest', self.core_xml_report()), (215, 0, 61))
        self.assertEqual(gate.policy(5, 10, 'armeabi-v7a', 'qt-selftest')['min_pass'], 213)
        self.assertNotIn('core5compat/sax-reader-and-handlers', gate.policy(5, 10, 'armeabi-v7a', 'qt-selftest')['required_pass'])

    def test_qt5_x86_core_xml_cannot_regress_or_be_replaced_by_another_pass(self):
        text = self.core_xml_report()
        for check in ('core5compat/regexp-codec-linkedlist', 'core5compat/sax-reader-and-handlers'):
            changed = text.replace('PASS: '+check, 'PASS: fixture/compensating-check')
            with self.subTest(check=check), self.assertRaisesRegex(ValueError, 'missing required PASS'):
                gate.require(5, 10, 'x86', 'qt-selftest', changed)
        fewer = text.replace('PASS: fixture/check-0\n', '').replace('215 passed', '214 passed')
        extra_skip = text.replace('---- fixture:', 'SKIP: fixture/additional-loss\n---- fixture:').replace('61 skipped', '62 skipped')
        for changed in (fewer, extra_skip):
            with self.assertRaisesRegex(ValueError, 'coverage'):
                gate.require(5, 10, 'x86', 'qt-selftest', changed)


    def observed_qt4_report(self, case):
        path = ROOT / 'scripts/tests/android/fixtures/qt4-api21-x86_64' / (case + '.stdout')
        return path.read_text(encoding='utf-8-sig')

    def test_qt4_api21_x64_observed_core_xml_and_font_coverage(self):
        self.assertEqual(gate.require(4, 21, 'x86_64', 'selftest', self.observed_qt4_report('selftest')), (116, 0, 118))
        self.assertEqual(gate.require(4, 21, 'x86_64', 'painting', self.observed_qt4_report('painting')), (16, 0, 1))
        for api, abi in ((10, 'x86'), (21, 'arm64-v8a')):
            rule = gate.policy(4, api, abi, 'selftest')
            self.assertEqual((rule['min_pass'], rule['max_skip']), (114, 120))
            self.assertIn('core5compat/sax-reader-and-handlers', rule['allowed_skip'])
            self.assertEqual(gate.policy(4, api, abi, 'painting')['max_skip'], 0)

    def test_qt4_api21_x64_core_xml_cannot_be_replaced_or_demoted(self):
        text = self.observed_qt4_report('selftest')
        for check in ('core5compat/regexp-codec-linkedlist', 'core5compat/sax-reader-and-handlers'):
            replaced = text.replace('PASS: ' + check, 'PASS: fixture/compensating-check')
            with self.subTest(check=check), self.assertRaisesRegex(ValueError, 'missing required PASS'):
                gate.require(4, 21, 'x86_64', 'selftest', replaced)
            demoted = text.replace('PASS: ' + check, 'SKIP: ' + check)
            demoted = demoted.replace('116 passed', '115 passed').replace('118 skipped', '119 skipped')
            with self.subTest(check=check), self.assertRaises(ValueError):
                gate.require(4, 21, 'x86_64', 'selftest', demoted)

    def test_qt4_api21_x64_font_omission_cannot_hide_ordinary_painting_loss(self):
        text = self.observed_qt4_report('painting')
        changed = text.replace('PASS: painting/png-roundtrip', 'SKIP: painting/png-roundtrip')
        changed = changed.replace('SKIP: painting/cjk-font-fallback - installed fonts have no CJK glyphs',
                                  'PASS: painting/cjk-font-fallback')
        with self.assertRaisesRegex(ValueError, 'unexpected SKIP'):
            gate.require(4, 21, 'x86_64', 'painting', changed)
        changed = text.replace('PASS: painting/png-roundtrip', 'PASS: fixture/replacement')
        with self.assertRaisesRegex(ValueError, 'missing required PASS'):
            gate.require(4, 21, 'x86_64', 'painting', changed)
        available = text.replace('SKIP: painting/cjk-font-fallback - installed fonts have no CJK glyphs',
                                 'PASS: painting/cjk-font-fallback')
        available = available.replace('16 passed', '17 passed').replace('1 skipped', '0 skipped')
        self.assertEqual(gate.require(4, 21, 'x86_64', 'painting', available), (17, 0, 0))


if __name__ == '__main__':
    unittest.main()
