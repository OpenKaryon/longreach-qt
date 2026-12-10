# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Positive multi-app runner flow; no guests, scans or rejection tests."""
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


@unittest.skipUnless(os.name == 'posix', 'Simulator fixture uses a POSIX host')
class SimulatorFixtureTests(unittest.TestCase):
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
                        self.assertEqual(directory.stat().st_uid, os.getuid())
                        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
                        launches.append(dict(directory=str(directory), artifact=environment['SIMCTL_CHILD_LONGREACH_ARTIFACT_RUN']))
                        output = ('OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
                                  'PASS: positive-fixture\n---- fixture: 1 passed, 0 failed, 0 skipped ----\n')
                    elif args[2] == 'get_app_container':
                        output = str(root / 'data')
                    return dict(command=args, exit_code=0, output=output)

                args = ['ios-simulator.py', '--manifest', str(manifest), '--device', 'positive-fixture',
                        '--output', str(root / 'results'), '--env', 'TEST_SETTING=chosen', '--open-after', 'first']
                with patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=command), \
                        patch.dict(os.environ, {'SCOPED_SENTINEL': 'caller-kept'}), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 0)
                result = json.loads((root / 'results/results.json').read_text())
                self.assertTrue(result['passed'])
                self.assertEqual(len(result['probes']), 2)
                self.assertEqual(len(launches), 3)
                self.assertEqual(len({entry['directory'] for entry in launches}), 3)
                self.assertEqual(len({entry['artifact'] for entry in launches}), 3)
                self.assertEqual([entry['local_socket_directory']['path'] for entry in result['probes']],
                                 [entry['directory'] for entry in launches[:2]])
                self.assertEqual(result['opened_for_visual_local_socket_directory']['path'], launches[2]['directory'])
        finally:
            for directory in directories:
                directory.rmdir()  # Only the empty directories this positive flow created.


if __name__ == '__main__':
    unittest.main()
