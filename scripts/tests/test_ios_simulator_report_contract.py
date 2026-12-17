# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI-only failure-closed report/preflight contracts; do not run locally."""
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
spec = importlib.util.spec_from_file_location('ios_report_contract', ROOT / 'scripts/run/ios-simulator.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@unittest.skipUnless(os.name == 'posix', 'Simulator fixture uses a POSIX host')
class IsolatedReportContractTests(unittest.TestCase):
    def manifest(self, root, report):
        bundle = root / 'fixture.app'
        bundle.mkdir()
        binary = bundle / 'fixture'
        binary.write_bytes(b'CI report-contract fixture')
        identifier = 'org.openkaryon.longreach-qt.report-fixture'
        (bundle / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='fixture', CFBundleIdentifier=identifier)))
        manifest = root / 'apps.json'
        manifest.write_text(json.dumps(dict(apps=[dict(name='fixture', bundle=bundle.name, bundle_id=identifier,
            executable_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), qt_version='5.15.19', result_artifact=report)])))
        return manifest

    def test_passing_console_does_not_replace_missing_or_failed_declared_report(self):
        for mode in ['missing', 'failed']:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                manifest = self.manifest(root, runner.RESULT_ARTIFACT)
                text = ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
                        'PASS: report-contract\n---- fixture: 1 passed, 0 failed, 0 skipped ----\n')

                def command(args, timeout, environment=None):
                    output = ''
                    if args[2] == 'launch':
                        output = text
                        if mode == 'failed':
                            folder = root / 'data/Documents/longreach' / environment['SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN']
                            folder.mkdir(parents=True)
                            (folder / runner.RESULT_ARTIFACT).write_text(text.replace('PASS:', 'FAIL:').replace(
                                '1 passed, 0 failed', '0 passed, 1 failed'), encoding='utf-8')
                    elif args[2] == 'get_app_container' and args[-1] == 'app':
                        return dict(command=args, exit_code=0, output=str(root / 'fixture.app'))
                    elif args[2] == 'get_app_container':
                        output = str(root / 'data')
                    return dict(command=args, exit_code=0, output=output)

                args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'CI-fixture', '--output', str(root / 'result')]
                with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 1)
                entry = json.loads((root / 'result/fixture.json').read_text())
                self.assertTrue(entry['console_verdict']['passed'])
                self.assertFalse(entry['passed'])
                self.assertFalse(entry['verdict']['passed'])
                self.assertEqual(entry['result_channel'], 'report-artifact')
                if mode == 'missing':
                    self.assertEqual(entry['missing_artifacts'], [runner.RESULT_ARTIFACT])
                else:
                    self.assertEqual(entry['verdict']['counts'], dict(PASS=0, FAIL=1, SKIP=0))

    def test_failed_install_and_timeout_cleanup_respect_application_lifetime(self):
        for mode, expected in [('install-failed', 'removed'), ('terminated', 'removed'),
                               ('termination-unconfirmed', 'retained')]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                manifest = self.manifest(root, runner.RESULT_ARTIFACT)
                directories = []
                create = runner.local_socket_environment

                def environment(values):
                    child, info = create(values)
                    directories.append(Path(info['path']))
                    (directories[-1] / 'owned.socket').write_bytes(b'CI lifetime fixture')
                    return child, info

                def command(args, timeout, environment=None):
                    result = dict(command=args, exit_code=0, output='')
                    if args[2] == 'install' and mode == 'install-failed':
                        result['exit_code'] = 1
                    elif args[2] == 'launch':
                        result.update(exit_code=None, timed_out=True)
                    elif args[2] == 'terminate' and mode == 'termination-unconfirmed':
                        result['exit_code'] = 1
                    elif args[2] == 'get_app_container' and args[-1] == 'app':
                        return dict(command=args, exit_code=0, output=str(root / 'fixture.app'))
                    elif args[2] == 'get_app_container':
                        result['exit_code'] = 1
                    return result

                args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'CI-fixture',
                        '--output', str(root / 'result')]
                try:
                    with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                            patch.object(runner, 'local_socket_environment', side_effect=environment), \
                            contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(runner.main(), 1)
                    info = json.loads((root / 'result/fixture.json').read_text())['local_socket_directory']
                    self.assertEqual(info['cleanup'], expected)
                    self.assertEqual(directories[0].exists(), expected == 'retained')
                    if expected == 'retained':
                        self.assertIn('unconfirmed', info['retain_reason'])
                finally:
                    for directory in directories:
                        if directory.exists():
                            (directory / 'owned.socket').unlink()
                            directory.rmdir()

    def test_collection_exception_cleans_up_after_completed_console_launch(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            manifest = self.manifest(root, runner.RESULT_ARTIFACT)
            directories = []
            create = runner.local_socket_environment

            def environment(values):
                child, info = create(values)
                directories.append(Path(info['path']))
                return child, info

            def command(args, timeout, environment=None):
                if args[2] == 'get_app_container' and args[-1] == 'app':
                    return dict(command=args, exit_code=0, output=str(root / 'fixture.app'))
                if args[2] == 'get_app_container':
                    raise OSError('CI collection failure after console launch returned')
                return dict(command=args, exit_code=0, output='')

            args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'CI-fixture',
                    '--output', str(root / 'result')]
            with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                    patch.object(runner, 'local_socket_environment', side_effect=environment), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(OSError):
                    runner.main()
            self.assertEqual(len(directories), 1)
            self.assertFalse(directories[0].exists())

    def test_unsupported_report_path_is_rejected_before_simulator_calls(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            manifest = self.manifest(root, '../report.txt')
            args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'CI-fixture', '--output', str(root / 'result')]
            with patch.object(sys, 'argv', args), patch.object(runner, 'run') as command, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    runner.main()
                self.assertEqual(result.exception.code, 2)
                command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
