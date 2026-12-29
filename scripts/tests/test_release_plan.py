# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline tests. No Docker, Make, SDKs or guests."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

BUILD = Path(__file__).resolve().parents[1] / 'build'
with patch.object(sys, 'path', [str(BUILD), *sys.path]):
    import fresh_run
    import release_plan as plan
    spec = importlib.util.spec_from_file_location('release_batch', BUILD / 'build-all.py')
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)


class PlanTests(unittest.TestCase):
    def setUp(self):
        parser = argparse.ArgumentParser()
        plan.options(parser)
        self.args = parser.parse_args(['--plan'])
        plan.configure(parser, self.args)
        vars(self.args).update(only=[], skip=[], list=False, force=False, no_cache=False, sdk_only=False,
                               license_profile='gpl-enabled', jobs=3, make_jobs=5, android_make_jobs=4,
                               start_gap=0, retries=1, min_free_gb=12, make='make', powershell=None)
        self.tasks = plan.graph(self.args, batch.steps_for)

    def test_offline_preview(self):
        with patch.object(sys, 'argv', ['build-all', '--plan']), patch('builtins.print') as output, \
                patch('subprocess.Popen', side_effect=AssertionError), patch('pathlib.Path.open', side_effect=AssertionError):
            self.assertEqual(batch.main(), 0)
        lines = '\n'.join(call.args[0] for call in output.call_args_list)
        for row in plan.profiles():
            self.assertEqual(lines.split().count(row[1]), 1)
        self.assertIn('41 profiles', lines)
        self.assertIn('12 SDKs, 18 APK sets including 6 target 24 variants', lines)

    def test_release_limits_never_silently_run_the_default_builder(self):
        for option, value in (('--cpu-budget', '18'), ('--memory-gb', '28'), ('--ios-jobs', '1')):
            with patch.object(sys, 'argv', ['build-all', option, value, '--yes']), \
                    patch('sys.stderr'), patch('subprocess.Popen', side_effect=AssertionError), \
                    self.assertRaises(SystemExit) as stopped:
                batch.main()
            self.assertEqual(stopped.exception.code, 2)

    def test_all_audit_only_profiles_check_exported_apps(self):
        names = {row[1] for row in plan.profiles() if row[7] == 'build + audit only'}
        self.assertEqual(len(names), 4)
        for name in names:
            self.assertEqual([s[2] for s in self.tasks[name].steps], [name + '-examples', name + '-audit'])

    def test_resources(self):
        self.assertEqual(len(self.tasks.keys() - plan.SUPPORT), 41)
        for name, task in self.tasks.items():
            if task.family == 'ios':
                continue
            flags = 'DOCKER_BUILD_FLAGS=' + ' '.join(task.limits.flags())
            for step in task.steps:
                self.assertIn(flags, step)
                self.assertIn(f'PARALLEL_JOBS={task.limits.cpu}', step)
            if task.family == 'android':
                self.assertIn(f'ANDROID_PARALLEL_JOBS={task.limits.cpu}', task.steps[0])
                self.assertEqual(len(task.steps), 2)
                self.assertEqual('ANDROID_PACKAGE_PAIR=1' in task.steps[1], name.endswith(('-amd64', '-arm64')))
        with patch.dict('os.environ', LONGREACH_FRESH_RUN='a'*32, LONGREACH_BUILDS_COORDINATED='1',
                        LONGREACH_JOB_CPUS='4', LONGREACH_JOB_MEMORY_GB='10'):
            self.assertEqual(fresh_run.build_flags()[1:], self.tasks[plan.IOS4].limits.flags())
        with patch('subprocess.check_output', return_value=f'24 {29*2**30}'):
            with self.assertRaises(ValueError):
                plan.check_capacity(self.args)
        self.args.ios_memory_gb = 29
        with self.assertRaises(ValueError):
            plan.graph(self.args, batch.steps_for)

    def test_qt5_ios_waits_for_the_source_archive(self):
        names = [name for name in self.tasks if name.startswith('qt5-ios-')]
        self.assertEqual(len(names), 3)
        for name in names:
            self.assertIn('qt5-macos-amd64', self.tasks[name].needs)
            self.assertIsNone(plan.select(self.args, self.tasks, [name], [], [plan.IOS4]))
            ready = [plan.IOS4, 'qt5-macos-amd64']
            self.assertEqual(plan.select(self.args, self.tasks, [name], [], ready), name)

    def test_selection(self):
        def choose(target, running=(), passed=()):
            return plan.select(self.args, self.tasks, [target], running, passed)
        self.assertIsNone(choose(plan.IOS6, (), [plan.IOS4]))
        self.assertIsNone(choose('qt6-android-i386'))
        self.assertIsNone(choose('qt4-android-i386', ['qt4-android-arm']))
        self.assertIsNone(choose('qt6-win-amd64', ['qt6-macos-amd64'], [plan.LINUX]))
        self.assertIsNone(choose('qt4-ios-i386-3.2', [plan.IOS6], [plan.IOS4]))
        active = ['qt4-android-arm', plan.IOS4]
        self.assertEqual(choose(plan.HOST, active), plan.HOST)
        self.args.cpu_budget = 12
        self.assertIsNone(choose(plan.HOST, active))
        self.args.cpu_budget, self.args.memory_gb = 18, 26
        self.assertIsNone(choose(plan.HOST, active))

    def test_apple_inputs_and_routes(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            data = {'host_archive': 'host', 'host_manifest': 'manifest'}
            digest = hashlib.sha256(b'fixture').hexdigest()
            (folder / 'host').write_bytes(b'fixture')
            (folder / 'manifest').write_text(json.dumps({'archive_sha256': digest}))
            for key in ('simulator-3.2', 'simulator-4.0', 'simulator-4.3', 'simulator-5.0', 'simulator-17.2',
                        'device-3.2', 'device-4.0', 'device-5.0'):
                (folder / key).write_bytes(b'fixture')
                data[key] = dict(path=key, sha256=digest)
            index = folder / 'index.json'
            index.write_text(json.dumps(data))
            tasks = plan.graph(self.args, batch.steps_for, plan.read_inputs(index))
            for name in tasks.keys() - plan.SUPPORT:
                if tasks[name].family != 'ios':
                    continue
                command, = tasks[name].steps
                self.assertIn('artifacts/ios/' + name, command)
                self.assertEqual('--legacy-backports' in command, 'x86_64' in name)
                self.assertEqual('--host-manifest' in command, 'i386' in name)
                self.assertEqual('--sdk50' in command, name == 'qt6-ios-i386-5.0')
                if '--sdk50' in command:
                    self.assertTrue(command[command.index('--sdk-archive')+1].endswith('simulator-4.3'))
            (folder / 'device-5.0').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                plan.read_inputs(index)

    def test_monitor(self):
        with tempfile.TemporaryDirectory() as work, patch('time.monotonic', side_effect=[0, 601]):
            log = Path(work)
            monitor = plan.Monitor(self.args, self.tasks, log, (24, 31), Mock())
            self.assertFalse(monitor.sample([plan.IOS4], 3))
            self.assertTrue(monitor.sample([], 12))
            self.assertFalse(monitor.sample([], None))
            with self.assertRaises(RuntimeError):
                monitor.sample([], 4)
            first = json.loads((log / 'memory.jsonl').read_text().splitlines()[0])
            self.assertEqual((first['host_available_gib'], first['reserved_gib']), (3, 10))

    def test_full_queue_and_serial_retry(self):
        # Exercise the Windows queue on Linux CI without changing pathlib's host.
        windows = SimpleNamespace(name='nt', environ={}, SEEK_END=os.SEEK_END)
        process = Mock()
        process.run.return_value.returncode = 0
        attempts = []
        def start(step, **kwargs):
            attempts.append(step[2] if step[0] == "make" else step[1])
            code = int(attempts[-1] == 'build-qt6-llvm-compiler' and attempts.count(step[2]) == 1)
            return Mock(poll=Mock(return_value=code))
        process.Popen.side_effect = start
        fake = Mock(return_value=None)
        fetch = Mock(try_lock=lambda stream: stream.close() or True)
        with tempfile.TemporaryDirectory() as work, patch.object(sys, 'path', list(sys.path)), \
                patch.dict(sys.modules, {'fetch': fetch}), patch('builtins.print'), \
                patch.object(plan, 'read_inputs', return_value=None), \
                patch.object(plan, 'check_capacity', return_value=(24, 31)), \
                patch.object(fresh_run, 'stage_salt', return_value='a'*32), \
                patch.multiple(batch, create=True, os=windows, ROOT=Path(work), subprocess=process,
                               Step=fake, prune=fake, wait=fake,
                               free_memory_gb=Mock(return_value=20), install_stop_handlers=fake,
                               contain_self=Mock(return_value=(True, None)), builds_left=fake):
            logs = Path(work) / 'logs'
            with patch.object(sys, 'argv', ['build-all', '--release', '--yes', '--ios-inputs', 'mock',
                                           '--start-gap', '0', '--log-dir', str(logs)]):
                self.assertEqual(batch.main(), 0)
            rows = {r['target']: r for r in json.loads((logs / 'summary.json').read_text())}
            self.assertEqual(rows.keys(), self.tasks.keys())
            self.assertEqual(rows[plan.COMPILER]['attempts'], 2)
            self.assertEqual(rows[plan.LINUX]['history'][0]['status'], 'SKIP')
            self.assertTrue(all(r['status'] == 'PASS' for r in rows.values()))


if __name__ == '__main__':
    unittest.main()
