# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline checks for the API 35 comparison."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
with patch.object(sys, 'path', [str(ROOT / 'scripts/run/android'), *sys.path]):
    import api35

pair = api35.pair


class ComparisonTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(pair.TARGETS), 6)
        self.assertEqual(len(api35.TARGETS), 3)
        for qt, size, apks in [(4, 9, 9), (5, 13, 9), (6, 11, 8)]:
            cases = api35.scenarios(qt)
            self.assertEqual((len(cases), len(set(cases.values()))), (size, apks))
        with self.assertRaises(ValueError):
            api35.Emulator(None, 'physical', 'suite')

    @staticmethod
    def log(body, passed=2, skipped=0):
        return ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\nPASS: required\n'
                f'{body}\n---- Test: {passed} passed, 0 failed, {skipped} skipped ----\n')

    def test_named_results(self):
        base = self.log('PASS: ' + api35.SPEECH)
        speech = self.log('SKIP: ' + api35.SPEECH + ' - no usable platform speech backend', 1, 1)
        with patch.object(api35.gate, 'require'):
            validate = lambda log: api35.validate(5, 'multimedia-lab', base, log)
            self.assertEqual(validate(speech)['counts'], (1, 0, 1))
            for bad in [speech.replace('no usable', 'unknown'), base.replace('required', 'other'),
                        base.replace('2 passed', '3 passed'), base.replace('5.15.19', '5.15.18'),
                        base + 'FAIL: late', base + base]:
                with self.assertRaises(ValueError):
                    validate(bad)
            api35.validate(5, 'qt-selftest', self.log('SKIP: ' + api35.VULKAN, 1, 1),
                           self.log('PASS: ' + api35.VULKAN))

    def test_probe_install_and_cleanup(self):
        emulator = object.__new__(api35.Emulator)
        apk = Path(__file__)
        pkg = api35.package_name(6, 'qt-selftest')
        digest = pair.common.digest(apk)
        packages = 'package:android'
        installed = digest
        calls = []

        def adb(*args):
            calls.append(args)
            if args[:4] == ('shell', 'pm', 'list', 'packages'):
                return packages
            if args[:3] == ('shell', 'pm', 'path'):
                return 'package:/data/app/test/base.apk'
            if args[:2] == ('shell', 'sha256sum'):
                return installed + '  /data/app/test/base.apk'
            if args[0] == 'logcat':
                marker = next(c[-1] for c in calls if c[:2] == ('shell', 'log'))
                return (f'I/LongreachCase( 1234): {marker}\nI/ActivityManager( 201): Start proc 79:{pkg}/u0\n'
                        f'I/ActivityManager( 201): Process {pkg} (pid 79) has died\n'
                        'I/Zygote  ( 101): Process 79 exited cleanly (0)')
            if args[:2] == ('shell', 'ps'):
                return 'PID NAME\n1 init'
            return 'Success'

        with tempfile.TemporaryDirectory() as tmp, patch.object(emulator, 'call', adb), \
                patch.object(emulator, 'check'), patch.object(emulator, 'launch', return_value={}) as launch, \
                patch.object(api35, 'package_name', return_value=pkg):
            def probe():
                return emulator.probe(6, 'qt-selftest', apk, Path(tmp), '')

            self.assertEqual(probe()['installed_sha256'], digest)
            self.assertIn(('install', str(apk)), calls)
            self.assertIn(('uninstall', pkg), calls)
            calls.clear()
            installed = 'changed'
            with self.assertRaisesRegex(RuntimeError, 'bytes differ'):
                probe()
            self.assertIn(('uninstall', pkg), calls)
            launch.assert_called_once()
            calls.clear()
            def refused(*args):
                if args[0] == 'install':
                    raise RuntimeError('INSTALL_FAILED_DEPRECATED_SDK_VERSION')
                return adb(*args)

            with patch.object(emulator, 'call', refused), self.assertRaises(RuntimeError):
                probe()
            self.assertIn('INSTALL_FAILED_DEPRECATED_SDK_VERSION', (Path(tmp) / 'install.txt').read_text())
            self.assertNotIn(('uninstall', pkg), calls)
            calls.clear()
            packages += '\npackage:' + pkg
            with self.assertRaisesRegex(RuntimeError, 'already exists'):
                probe()
            self.assertFalse(any(c[0] in ('install', 'uninstall') for c in calls))

    def test_no_exit_on_query_error_signal_or_missing_death(self):
        emulator = object.__new__(api35.Emulator)
        lines = ['I/ActivityManager( 1): Start proc 22:app/u0',
                 'I/ActivityManager( 1): Process app (pid 22) has died',
                 'I/Zygote ( 2): Process 22 exited cleanly (0)']
        with tempfile.TemporaryDirectory() as tmp, patch.object(api35.time, 'sleep'), \
                patch.object(emulator, 'capture') as capture, patch.object(emulator, 'shell') as shell:
            for log in (lines[:-1], lines[::2], lines[:-1] + ['I/Zygote ( 2): Process 22 exited due to signal 9'],
                        lines + ['F/libc ( 22): Fatal signal 11']):
                capture.return_value = log
                with self.assertRaises((ValueError, RuntimeError)):
                    emulator.confirm_process(6, 'app', 'marker', Path(tmp))
            capture.return_value = lines
            shell.side_effect = RuntimeError('adb ps failed')
            with self.assertRaisesRegex(RuntimeError, 'adb ps failed'):
                emulator.confirm_process(5, 'app', 'marker', Path(tmp))
            shell.side_effect = None
            shell.return_value = '22'
            capture.return_value = lines[:1]
            self.assertEqual(emulator.confirm_process(4, 'app', 'marker', Path(tmp))['process_id'], 22)

    def test_permission_dialog_is_scoped(self):
        xml = ('<hierarchy><node package="com.android.permissioncontroller" text="Allow qt-selftest to record audio?"/>'
               '<node package="com.android.permissioncontroller" enabled="true" bounds="[10,20][30,40]" '
               'text="Deny" resource-id="com.android.permissioncontroller:id/permission_deny_button"/></hierarchy>')
        args = ('GrantPermissionsActivity', 'qt-selftest', 'test.app', 'launchedFromPackage=test.app')
        self.assertEqual(api35.dialog_action(xml, *args), ('deny', '20', '30'))
        self.assertIsNone(api35.dialog_action(xml.replace('Deny', 'Allow'), *args))
        self.assertIsNone(api35.dialog_action(xml, *args[:-1], 'launchedFromPackage=other'))

    def test_qt4_control_only_apk_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            identity = dict(apk_sdk=dict(min_sdk=21, target_sdk=24), sdk_image_id='image',
                            examples_manifest_sha256='examples')
            rows = [dict(profile=case, apk_sha256=case, apk_generation_manifest_sha256='manifest')
                    for case in pair.qt4.PROFILES]
            report = dict(identity, abi='x86_64', api=21, run='run', all_required_passed=True,
                          all_host_process_trees_exited=True, apk_generation_manifest_sha256='manifest',
                          cases=rows, required_cases=len(rows))
            pair.common.write_json(root / 'final-results.json', report)
            files = {case + '.apk': case for case in pair.qt4.PROFILES}
            files['bootstrap.apk'] = 'other'
            variant = dict(identity, files=files, apk_manifest_sha256='manifest')
            with self.assertRaisesRegex(ValueError, 'bootstrap: mismatched APK'):
                api35.floor_reports(root, 4, variant)

    def test_control_bound_to_packages_and_logs(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(api35, 'validate'):
            root = Path(tmp).resolve()
            files = {}
            rows = []
            for name, apk in api35.scenarios(6).items():
                path = root / 'run' / name / 'files/selftest.stdout'
                path.parent.mkdir(parents=True)
                path.write_bytes(b'log')
                files[apk] = apk
                rows.append(dict(name=name, apk_sha256=apk, stdout_sha256=pair.common.digest(path),
                                 apk_manifest_sha256='manifest'))
            identity = dict(apk_sdk=dict(min_sdk=21, target_sdk=24), sdk_image_id='image',
                            apk_manifest_sha256='manifest', examples_manifest_sha256='examples')
            variant = dict(identity, files=files)
            report = dict(identity, abi='x86_64', api=21, run='run', all_required_passed=True,
                          all_host_process_trees_exited=True, all_process_exits_confirmed=True,
                          cases=rows, required_cases=len(rows))
            pair.common.write_json(root / 'final-results.json', report)
            self.assertEqual(len(api35.floor_reports(root, 6, variant)[0]), 11)
            with self.assertRaises(ValueError):
                api35.floor_reports(root, 6, dict(variant, apk_manifest_sha256='other'))
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                api35.floor_reports(root, 6, variant)


if __name__ == '__main__':
    unittest.main()
