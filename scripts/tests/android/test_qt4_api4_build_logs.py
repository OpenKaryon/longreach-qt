# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Ordinary functional transcript/status checks; no SDK or guest executes."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('api4_log_fixture', ROOT / 'scripts/build/qt4-android/api4-logs.py')
logs = importlib.util.module_from_spec(spec); spec.loader.exec_module(logs)
WRAPPER = ROOT / 'scripts/build/qt4-android/api4-build-logs.sh'


class Api4BuildLogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='api4-ordinary-logs-')
        self.addCleanup(temporary.cleanup); self.root = Path(temporary.name)

    def run_phase(self, phase, command, capture=True):
        env = dict(os.environ, LONGREACH_QT4_LOG_HELPER=str(ROOT / 'scripts/build/qt4-android/api4-logs.py'))
        if capture: env['LONGREACH_QT4_LOG_DIR'] = str(self.root / ('a' * 32))
        else: env.pop('LONGREACH_QT4_LOG_DIR', None)
        return subprocess.run(['bash', '-c', 'source "$1"; shift; api4_phase "$@"', 'fixture',
                               str(WRAPPER), phase, *command], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    @unittest.skipUnless(shutil.which('bash'), 'Bash functional fixture')
    def test_large_transcript_keeps_eof_and_original_command_failure(self):
        expected = b'begin\n' + b'native-object\n' * 300000 + b'stderr-eof\n'
        program = "import sys;sys.stdout.buffer.write(b'begin\\n'+b'native-object\\n'*300000);sys.stdout.flush();sys.stderr.write('stderr-eof\\n');sys.stderr.flush();sys.exit(17)"
        result = self.run_phase('compiler', ['python3', '-c', program])
        self.assertEqual(result.returncode, 17); self.assertEqual(result.stdout, expected)
        root = self.root / ('a' * 32); self.assertEqual((root / 'compiler.log').read_bytes(), expected)
        metadata = json.loads((root / 'compiler.phase.json').read_text())
        self.assertEqual((metadata['command_exit_code'], metadata['capture_exit_code'], metadata['return_code']), (17, 0, 17))
        self.assertEqual(metadata['sha256'], logs.sha(root / 'compiler.log'))
        self.assertEqual(metadata['bytes'], len(expected)); self.assertTrue(metadata['completed'])

    def test_cached_native_logs_keep_original_origin_during_installation(self):
        native = self.root / ('a' * 32); target = self.root / ('b' * 32)
        for phase in logs.NATIVE_PHASES:
            logs.begin(native, phase, ['ordinary-data-fixture', phase])
            (native / (phase + '.log')).write_text('recorded compiler output/' + phase + '\n')
            logs.finish(native, phase, 0, 0)
        logs.copy_logs(native, target)
        logs.begin(target, 'install', ['ordinary-install-fixture'])
        (target / 'install.log').write_text('recorded install output\n'); logs.finish(target, 'install', 0, 0)
        result = logs.collect(target)
        self.assertEqual(result['native_origin_attempt'], 'a' * 32)
        self.assertEqual(result['install_origin_attempt'], 'b' * 32)
        self.assertEqual(len(result['phases']), len(logs.NATIVE_PHASES) + 1)
        for phase in logs.NATIVE_PHASES:
            self.assertEqual((native / (phase + '.log')).read_bytes(), (target / (phase + '.log')).read_bytes())
            self.assertEqual(result['phases'][phase]['origin_attempt'], 'a' * 32)

    @unittest.skipUnless(shutil.which('bash'), 'Bash functional fixture')
    def test_command_arguments_survive_phase_capture(self):
        program = 'import sys;print(repr(sys.argv[1:]))'
        command = ['python3', '-c', program, 'two words', 'quoted"argument', 'line1\nline2']
        result = self.run_phase('arguments', command); self.assertEqual(result.returncode, 0)
        root = self.root / ('a' * 32); metadata = json.loads((root / 'arguments.phase.json').read_text())
        self.assertEqual(metadata['command'], command); self.assertEqual((root / 'arguments.log').read_bytes(), result.stdout)

    @unittest.skipUnless(shutil.which('bash'), 'Bash functional fixture')
    def test_optional_logging_preserves_plain_command_output(self):
        result = self.run_phase('plain', ['python3', '-c', "print('ordinary unchanged output')"], capture=False)
        self.assertEqual(result.returncode, 0); self.assertEqual(result.stdout, b'ordinary unchanged output\n')
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
