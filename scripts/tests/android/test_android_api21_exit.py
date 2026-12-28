# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary natural-exit/cleanup metadata regressions; no guests or native code."""
import contextlib
import os
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import android_result_fixtures as fixture

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('api21_exit_collector', ROOT / 'scripts/build/android-api21/collect-results.py')
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def package(qt, app):
    return ('org.longreachqt.examples.qt6.' + app.replace('-', '_') if qt == 6
            else 'org.longreachqt.examples.' + app.replace('-', ''))


def final_capture(root, records, text=None, **changed):
    run = root / 'fixture-run'
    if text is not None:
        (run / 'final-logcat.log').write_text(text)
    capture = {'schema_version': 1, 'captured': True, 'serial': 'emulator-5582',
               'logcat_sha256': fixture.digest(run / 'final-logcat.log'),
               'host_process_owner_sha256': records[0]['host_process_owner_sha256'],
               'host_process_request_sha256': records[0]['host_process_request_sha256']}
    capture.update(changed)
    (run / 'final-logcat-capture.json').write_text(json.dumps(capture))
    for record in records:
        record.update(final_logcat_sha256=capture['logcat_sha256'],
                      final_logcat_capture_sha256=fixture.digest(run / 'final-logcat-capture.json'))
    (run / 'results.json').write_text(json.dumps(records))


def collect(root, qt, abi='x86_64'):
    with patch.object(collector._identity, 'REPO', root / 'fixture-media-repo'), contextlib.redirect_stdout(io.StringIO()):
        return collector.collect(SimpleNamespace(root=root, run='fixture-run', abi=abi, qt_major=qt))


class Api21Exit(unittest.TestCase):
    def test_single_core_binder_diagnostic(self):
        for qt in (5, 6):
            with self.subTest(qt=qt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                fixture.api21(root, qt, collector._artifacts, single_core=True)
                report = collect(root, qt)
                self.assertFalse(report['qualification'])
                self.assertTrue(report['launch_options']['single_core'])
                self.assertEqual(report['emulator_identity']['cpu_cores'], 1)
                self.assertEqual(report['guest_cpu_baseline']['processor_ids'], [0])
                self.assertEqual(report['required_cases'], 13 if qt == 5 else 11)
                self.assertIn('Single-core', report['diagnostic_reasons'][0])

    def test_single_core_requires_matching_options_avd_and_guest(self):
        for fault in ('missing', 'integer', 'avd', 'guest', 'abi'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                if fault == 'abi':
                    with self.assertRaisesRegex(ValueError, 'single-core emulator profile'):
                        fixture.api21(root, 6, collector._artifacts, 'arm64-v8a', single_core=True)
                    continue
                fixture.api21(root, 6, collector._artifacts, single_core=True)
                run = root / 'fixture-run'
                if fault == 'guest':
                    info = run / 'guest-cpuinfo.txt'
                    data = info.read_bytes()
                    info.write_bytes(data + data.replace(b'processor\t: 0', b'processor\t: 1'))
                    baseline = collector._cpu.inspect(info.read_bytes(), 'x86_64')
                    (run / 'guest-cpu-baseline.json').write_text(json.dumps(baseline))
                    error = 'exactly CPU 0'
                elif fault == 'avd':
                    config = (run / 'emulator-config-input.ini').read_text().replace('ncore=1', 'ncore=2')
                    with self.assertRaisesRegex(ValueError, 'AVD CPU configuration'):
                        collector._identity.check_launch(root, run, 'x86_64',
                            json.loads((run / 'emulator-launch.json').read_text()),
                            json.loads((run / 'emulator-media.json').read_text()), config,
                            (run / 'emulator-avd-input.ini').read_text())
                    continue
                else:
                    path = run / 'run-options.json'
                    options = json.loads(path.read_text())
                    if fault == 'missing':
                        del options['single_core']
                    else:
                        options['single_core'] = 1
                    path.write_text(json.dumps(options))
                    error = 'single-core launch options'
                with self.assertRaisesRegex(ValueError, error):
                    collect(root, 6)
                self.assertFalse((root / 'final-results.json').exists())

    def test_explicit_x86_helper_cannot_relabel_an_arm64_guest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            records = fixture.api21(root, 6, collector._artifacts, 'arm64-v8a')
            options_path = root / 'fixture-run/run-options.json'
            options = json.loads(options_path.read_text())
            options['activity_manager_abi'] = 'x86'
            options_path.write_text(json.dumps(options))
            with self.assertRaisesRegex(ValueError, 'Invalid Activity Manager helper ABI'):
                collect(root, 6, 'arm64-v8a')
            self.assertFalse((root / 'final-results.json').exists())

    def test_explicit_x86_am_helper_keeps_full_coverage_and_fatal_gate(self):
        for fault in ('none', 'missing', 'wrong-abi', 'changed-bytes', 'native-launch', 'late-helper-fatal'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                records = fixture.api21(root, 6, collector._artifacts)
                run = root / 'fixture-run'
                helper = bytearray(52)
                helper[:7] = b'\x7fELF\x01\x01\x01'
                helper[18] = 3
                (run / 'activity-manager-helper.elf').write_bytes(helper)
                options = json.loads((run / 'run-options.json').read_text())
                options.update(activity_manager_abi='x86',
                               activity_manager_helper_sha256=fixture.digest(run / 'activity-manager-helper.elf'))
                (run / 'run-options.json').write_text(json.dumps(options))
                prefix = ['shell', 'CLASSPATH=/system/framework/am.jar',
                          '/system/bin/app_process32', '/system/bin', 'com.android.commands.am.Am']
                for record in records:
                    record['launch_arguments'] = prefix + record['launch_arguments'][2:]
                    record['run_options_sha256'] = fixture.digest(run / 'run-options.json')
                (run / 'results.json').write_text(json.dumps(records))
                if fault == 'missing':
                    (run / 'activity-manager-helper.elf').unlink()
                elif fault == 'wrong-abi':
                    helper[4] = 2
                    (run / 'activity-manager-helper.elf').write_bytes(helper)
                    options['activity_manager_helper_sha256'] = fixture.digest(run / 'activity-manager-helper.elf')
                    (run / 'run-options.json').write_text(json.dumps(options))
                    for record in records:
                        record['run_options_sha256'] = fixture.digest(run / 'run-options.json')
                    (run / 'results.json').write_text(json.dumps(records))
                elif fault == 'changed-bytes':
                    (run / 'activity-manager-helper.elf').write_bytes(bytes(helper) + b'changed')
                elif fault == 'native-launch':
                    records[0]['launch_arguments'] = ['shell', 'am'] + records[0]['launch_arguments'][6:]
                    (run / 'results.json').write_text(json.dumps(records))
                elif fault == 'late-helper-fatal':
                    text = (run / 'final-logcat.log').read_text()
                    final_capture(root, records, text + '\nF/libc(9999): Fatal signal 11 (SIGSEGV), tid 9998 (Binder_2)\n')
                if fault == 'none':
                    report = collect(root, 6)
                    self.assertTrue(report['qualification'])
                    self.assertEqual(report['required_cases'], 11)
                    self.assertEqual(report['launch_options']['activity_manager_abi'], 'x86')
                    condition, = report['qualification_conditions']
                    self.assertEqual(condition['kind'], 'activity-manager-abi-workaround')
                    self.assertEqual(condition['guest_abi'], 'x86_64')
                    self.assertEqual(condition['helper_abi'], 'x86')
                    self.assertEqual(condition['helper_sha256'], options['activity_manager_helper_sha256'])
                    table = (root / 'final-results-table.md').read_text()
                    self.assertIn('default AM64 and general helper reliability unqualified', table)
                    self.assertIn(condition['helper_sha256'], table)
                else:
                    with self.assertRaises((OSError, ValueError, RuntimeError)):
                        collect(root, 6)
                    self.assertFalse((root / 'final-results.json').exists())

    def test_full_collector_refuses_late_own_pid_debuggerd_with_rebound_capture(self):
        for qt in (5, 6):
            with self.subTest(qt=qt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                records = fixture.api21(root, qt, collector._artifacts)
                last = records[-1]
                text = (root / 'fixture-run' / last['name'] / 'logcat-raw.log').read_text()
                text += ('\nI/DEBUG(99): *** *** ***\nI/DEBUG(99): pid: ' + str(last['process_id'])
                         + ' >>> ' + package(qt, last['app']) + ' <<<\n')
                final_capture(root, records, text)
                with self.assertRaisesRegex((ValueError, RuntimeError), 'Fatal cleanup'):
                    collect(root, qt)


    def test_all_six_supported_api21_targets_keep_required_case_counts_and_final_capture(self):
        for qt in (5, 6):
            abis = ('arm64-v8a', 'x86_64') if qt == 5 else ('armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64')
            for abi in abis:
                with self.subTest(qt=qt, abi=abi), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    fixture.api21(root, qt, collector._artifacts, abi)
                    report = collect(root, qt, abi)
                    self.assertTrue(report['qualification'])
                    self.assertTrue(report['all_observed_exits_clean'])
                    if abi == 'x86_64':
                        self.assertEqual(report['emulator_identity']['cpu_cores'], 2)
                    self.assertEqual(report['qualification_conditions'], [])
                    self.assertEqual(report['required_cases'], 13 if qt == 5 else 11)
                    self.assertEqual(len(report['case_cleanup_evidence']), report['required_cases'])
                    self.assertEqual(report['final_logcat_capture_sha256'], fixture.digest(root / 'fixture-run/final-logcat-capture.json'))

    def test_earlier_case_debuggerd_is_refused_even_when_last_capture_is_clean(self):
        for qt in (5, 6):
            with self.subTest(qt=qt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                records = fixture.api21(root, qt, collector._artifacts)
                first = records[0]
                case = root / 'fixture-run' / first['name']
                extra = ('\nI/DEBUG(99): *** *** ***\nI/DEBUG(99): pid: ' + str(first['process_id'])
                         + ' >>> ' + package(qt, first['app']) + ' <<<\n')
                for name in ('logcat-after-cleanup-raw.log', 'logcat-after-cleanup.log'):
                    with (case / name).open('a') as out:
                        out.write(extra)
                first['case_cleanup_raw_logcat_sha256'] = fixture.digest(case / 'logcat-after-cleanup-raw.log')
                first['case_cleanup_logcat_sha256'] = fixture.digest(case / 'logcat-after-cleanup.log')
                (root / 'fixture-run/results.json').write_text(json.dumps(records))
                self.assertNotIn('DEBUG', (root / 'fixture-run/final-logcat.log').read_text())
                with self.assertRaisesRegex(ValueError, 'Fatal cleanup'):
                    collect(root, qt)

    def test_missing_or_wrong_final_receipts_and_case_capture_never_keep_prior_pass(self):
        for fault in ('missing-final', 'owner', 'serial', 'case-missing', 'case-boundary', 'case-pid'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                records = fixture.api21(root, 5, collector._artifacts)
                collect(root, 5)
                run = root / 'fixture-run'
                case = run / records[0]['name']
                if fault == 'missing-final':
                    (run / 'final-logcat-capture.json').unlink()
                elif fault == 'owner':
                    final_capture(root, records, host_process_owner_sha256='0' * 64)
                elif fault == 'serial':
                    final_capture(root, records, serial='emulator-5580')
                elif fault == 'case-missing':
                    (case / 'logcat-after-cleanup-raw.log').unlink()
                else:
                    raw = case / 'logcat-after-cleanup-raw.log'
                    content = raw.read_text()
                    if fault == 'case-boundary':
                        content = content.replace(records[0]['log_marker'], 'BEGIN-' + 'f' * 32)
                    else:
                        content = content.replace('pid=' + str(records[0]['process_id']), 'pid=7777')
                    raw.write_text(content)
                    # Rebind both file hashes so this reaches scope/PID policy.
                    lines = content.splitlines()[1:]
                    (case / 'logcat-after-cleanup.log').write_text('\n'.join(lines) + '\n')
                    records[0]['case_cleanup_raw_logcat_sha256'] = fixture.digest(raw)
                    records[0]['case_cleanup_logcat_sha256'] = fixture.digest(case / 'logcat-after-cleanup.log')
                    (run / 'results.json').write_text(json.dumps(records))
                with self.assertRaises((OSError, ValueError, RuntimeError)):
                    collect(root, 5)
                self.assertFalse((root / 'final-results.json').exists())

    def test_stdout_bytes_remain_bound_even_with_the_same_ordinary_summary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            records = fixture.api21(root, 6, collector._artifacts)
            collect(root, 6)
            stdout = root / 'fixture-run' / records[0]['name'] / 'files/selftest.stdout'
            with stdout.open('a') as out:
                out.write('\nlate replacement without changing the summary\n')
            with self.assertRaisesRegex(ValueError, 'stdout or native return'):
                collect(root, 6)
            self.assertFalse((root / 'final-results.json').exists())

    def test_shared_cli_validates_selected_case_without_claiming_full_coverage(self):
        for qt in (5, 6):
            with self.subTest(qt=qt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                records = fixture.api21(root, qt, collector._artifacts)
                selected = [r for r in records if r['name'] == 'network-gui']
                fixture.api21_cleanup_evidence(root, selected)
                (root / 'fixture-run/results.json').write_text(json.dumps(selected))
                command = [sys.executable, str(ROOT / 'scripts/run/android/android-api21-exit.py'), '--root', str(root),
                           '--run', 'fixture-run', '--qt-major', str(qt), '--abi', 'x86_64']
                good = subprocess.run(command, capture_output=True, text=True, timeout=10)
                self.assertEqual(good.returncode, 0, good.stderr)
                self.assertIn('does not qualify full-suite coverage', good.stdout)
                if os.name == 'nt':
                    # Windows resolves this spelling to the same retained run.
                    mixed_case = list(command)
                    mixed_case[mixed_case.index('--run') + 1] = 'Fixture-Run'
                    compatible = subprocess.run(mixed_case, capture_output=True, text=True, timeout=10)
                    self.assertEqual(compatible.returncode, 0, compatible.stderr)
                self.assertFalse((root / 'final-results.json').exists())
                final = root / 'fixture-run/final-logcat.log'
                with final.open('a') as out:
                    out.write('\nI/DEBUG(99): *** *** ***\n')
                final_capture(root, selected)
                bad = subprocess.run(command, capture_output=True, text=True, timeout=10)
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn('Fatal cleanup', bad.stderr)
                self.assertFalse((root / 'final-results.json').exists())


if __name__ == '__main__':
    unittest.main()
