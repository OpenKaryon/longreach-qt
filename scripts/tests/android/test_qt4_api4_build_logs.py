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

    def run_core_preamble(self, command):
        # Execute the real entry-script preamble, stopping before SDK setup.
        # Stand-in commands exercise argv/exit semantics, not compiler work.
        text = (ROOT / 'scripts/build/qt4-android/build-qtcore.sh').read_text()
        preamble, separator, unused = text.partition('\nsource /repo/scripts/build/qt4-android/target-config.sh\n')
        self.assertTrue(separator, 'Could not isolate the real Qt4 build preamble')
        env = dict(os.environ)
        env.pop('LONGREACH_QT4_LOG_DIR', None)
        return subprocess.run([shutil.which('bash'), '--noprofile', '--norc', '-s'],
                              input=(preamble + '\n' + command + '\n').encode(), env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)

    @unittest.skipUnless(shutil.which('bash'), 'Bash functional fixture')
    def test_default_core_phase_forwards_command_arguments(self):
        for phase in ('core-configure', 'quick-host-tools', 'quick-modules', 'quick-minimal'):
            with self.subTest(phase=phase):
                result = self.run_core_preamble(
                    'api4_phase ' + phase + " printf '%s\\0' 'two words' 'quoted\"argument' 'line1\nline2'")
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(result.stdout, b'two words\0quoted"argument\0line1\nline2\0')

    @unittest.skipUnless(shutil.which('bash'), 'Bash functional fixture')
    def test_default_core_phase_preserves_command_exit(self):
        result = self.run_core_preamble('ordinary_result() { return 7; }; api4_phase quick-minimal ordinary_result')
        self.assertEqual(result.returncode, 7, result.stdout)
        self.assertEqual(result.stdout, b'')


    @unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'POSIX Docker RUN fixture')
    def test_docker_native_and_install_run_reach_declared_commands(self):
        # Execute the actual RUN shell grammar with a valid attempt. Stand-ins
        # record only the expensive compiler/install endpoints; no SDK builds.
        text = (ROOT / 'docker/qt4/android/Dockerfile').read_text()
        logical = text.replace('\\\n', ' ')
        stages = {}
        stage = None
        for line in logical.splitlines():
            if line.startswith('FROM '): stage = line.rsplit(' AS ', 1)[-1]
            elif line.startswith('RUN ') and stage in ['api4-built', 'api4-export']:
                import re
                stages[stage] = re.sub(r'^RUN (?:--\S+\s+)*', '', line)
        self.assertEqual(set(stages), {'api4-built', 'api4-export'})
        attempt = self.root / 'attempt'; attempt.write_text('a' * 32)
        jobs = self.root / 'jobs'; jobs.write_text('2')
        for stage, body in stages.items():
            with self.subTest(stage=stage):
                calls = self.root / (stage + '.calls')
                replacements = {'/run/secrets/longreach-sdk-log-id': str(attempt),
                                '/run/secrets/longreach-jobs': str(jobs),
                                '/out': str(self.root / 'out'),
                                '/longreach-sdk-log': str(self.root / 'cache')}
                for source, target in replacements.items(): body = body.replace(source, target)
                env = dict(os.environ, CALLS=str(calls))
                standins = ('bash() { printf "bash %s\\n" "$*" >> "$CALLS"; }; '
                            'python3() { printf "python3 %s\\n" "$*" >> "$CALLS"; }; ')
                result = subprocess.run(['bash', '-ec', standins + body], env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertEqual(result.returncode, 0, result.stdout.decode(errors='replace'))
                invoked = calls.read_text().splitlines()
                self.assertEqual(len(invoked), 1 if stage == 'api4-built' else 2)
                self.assertIn('api4-build-logs.sh ', invoked[0])
                self.assertIn('/' + 'a' * 32 + ' ', invoked[0])
                endpoint = 'build-native.sh' if stage == 'api4-built' else 'install-api4-sdk.sh'
                self.assertTrue(invoked[0].endswith('/' + endpoint), invoked)
                if stage == 'api4-export': self.assertTrue(invoked[1].endswith('/api4-sdk.py seal'))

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
