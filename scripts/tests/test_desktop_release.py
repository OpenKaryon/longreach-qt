# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline fixtures for desktop release receipts."""
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
with patch.object(sys, 'path', [str(ROOT / 'scripts/tests'), *sys.path]):
    import export_suite
    runner = runpy.run_path(str(ROOT / 'scripts/run/run.py'))
release = runner['desktop_release']


class IdentityTests(unittest.TestCase):
    def test_archive_worktree_dirty_and_unknown(self):
        identity = export_suite.write_manifest.source_identity
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / '.git').mkdir()
            archive = root / 'archive'
            archive.mkdir()
            with patch.object(subprocess, 'check_output') as git:
                self.assertIsNone(identity(archive)['commit'])
                git.assert_not_called()
            (archive / '.git').write_text('gitdir: fixture')
            with patch.object(subprocess, 'check_output', return_value=str(root)):
                self.assertIsNone(identity(archive)['commit'])
            commit = 'd'*40
            for status, expected in [('', False), (' M example', True), (OSError('unknown'), None)]:
                with patch.object(subprocess, 'check_output', side_effect=[
                        str(archive), commit, 'main', status, commit]) as git:
                    self.assertIs(identity(archive)['dirty'], expected)
                    self.assertIn(str(archive), git.call_args.args[0])

    def test_pinned_ids_and_tag_change(self):
        key = 'sha256:' + 'c'*64
        command = ['docker', 'run', '--rm', '-v', '@EXPORT@:/out', 'base-examples', 'copy']
        images = {'base': dict(image_id=key), 'base-examples': dict(image_id='sha256:' + 'b'*64, sdk_base=key)}
        with patch.object(export_suite.write_manifest, 'inspect_image', side_effect=images.__getitem__), \
                patch.dict(os.environ, LONGREACH_EXPORT_BASE=key):
            _, pinned = export_suite.pin_commands('base', [command])
            self.assertEqual(pinned[0][-2], images['base-examples']['image_id'])
            images['base-examples']['sdk_base'] = 'sha256:' + 'a'*64
            with self.assertRaisesRegex(ValueError, 'different SDK'):
                export_suite.pin_commands('base', [command])
            images['base']['image_id'] = 'sha256:' + 'e'*64
            with self.assertRaisesRegex(ValueError, 'tag changed'):
                export_suite.pin_commands('base', [command])


class ReleaseResultTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.suite = self.out / 'suite'
        self.suite.mkdir()
        image = 'qt6-linux-amd64-llvm21'
        sdk_id = 'sha256:' + 'e'*64
        commit = 'c'*40
        apps = sorted(runner['expected_apps']())
        records, rows = [], []
        for app in apps + ['smoke-runner']:
            data = app.encode()
            (self.suite / app).write_bytes(data)
            records.append(dict(path=app, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
            if app != 'smoke-runner':
                name = {'quick-qml-gallery': 'quick-qml', 'graphics-gallery': 'graphics',
                        'gl-heavy-gallery': 'gl-heavy'}.get(app, app)
                rows.append(f'PASS  {app}  ---- {name}: 2 passed, 0 failed, 1 skipped ----')
        self.manifest = dict(image=image, image_id=sdk_id, git=dict(commit=commit, dirty=False),
                             images=[dict(image=image, image_id=sdk_id, revision=commit, inputs_sha256='a'*64)],
                             artifact=dict(files=records), licensing=dict(profile='gpl-enabled'))
        (self.suite / 'manifest.json').write_text(json.dumps(self.manifest))
        self.archive, self.sums = runner['pack'](self.suite, self.manifest)
        (self.out / 'smoke-report.txt').write_text(
            '--- summary ---\n' + '\n'.join(rows) + '\n8 passed, 0 failed, 0 not built\n')
        (self.out / 'runner-exit.txt').write_text('0\n')
        (self.out / 'smoke-release.txt').write_text('PASS\n')
        (self.out / 'smoke-checksums.log').write_bytes(self.sums.encode())
        self.required = [s for s in (ROOT / 'tests/common/moderncpp-required.txt').read_text().splitlines()
                         if s and not s.startswith('#')]
        self.modern = ('__cplusplus: 202302\n' + ''.join('PASS: ' + s + '\n' for s in self.required)
                       + f'SUMMARY: {len(self.required)} passed, 0 failed, 0 skipped\n')
        (self.out / 'smoke-cpp23.log').write_text(self.modern)

    def report(self):
        return runner['result'](self.out, self.suite, self.sums, 'qt6-linux-amd64', 'test guest', 'mock',
                                manifest=self.manifest, release=True)

    def test_legacy_readback_checks_actual_bytes(self):
        def readback():
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode='w') as archive:
                for path in self.suite.iterdir():
                    if path.name != 'manifest.json':
                        archive.add(path, arcname='./' + path.name)
                for name, data in [('.run-id', b'id'), ('SHA256SUMS', self.sums.encode())]:
                    info = tarfile.TarInfo('./' + name)
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
            return stream.getvalue()

        verify = runner['verify_mac_readback']
        self.assertEqual(verify(self.archive, readback()), self.sums.encode())
        (self.suite / 'qt-selftest').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'differs'):
            verify(self.archive, readback())

    def test_runtime_uses_resolved_container_id(self):
        identity = 'sha256:' + 'b' * 64
        inspect = subprocess.CompletedProcess([], 0, json.dumps([dict(Id=identity, RepoDigests=['repo@digest'])]))
        done = subprocess.CompletedProcess([], 0, '', '')
        host = dict(distro='ubuntu-16.04-i386', _payload=self.archive)
        with patch('subprocess.run', side_effect=[subprocess.CompletedProcess([], 1), done, inspect, done]) as run:
            runner['run_docker'](host, self.suite, self.out, '')
        calls = [c.args[0] for c in run.call_args_list]
        self.assertEqual(calls[1][1:4], ['pull', '--platform', 'linux/386'])
        self.assertIn(identity, calls[-1])
        self.assertNotIn(host['_container']['tag'], calls[-1])
        self.assertEqual(host['_container']['repo_digests'], ['repo@digest'])

    def test_sarge_binding_includes_audit_and_manifest(self):
        verify = runpy.run_path(str(ROOT / 'scripts/build/qt4-sarge/run-llvm-qemu.py'))['verify_examples']
        folder = self.out / 'bin'
        folder.mkdir()
        entries = []
        for record in self.manifest['artifact']['files'] + [dict(path='qt-selftest-cxx23')]:
            name = record['path']
            (folder / name).write_bytes(name.encode())
            entries.append(dict(binary=name, sha256=hashlib.sha256(name.encode()).hexdigest()))
        audit = json.dumps(dict(binaries=entries)).encode()
        (self.out / 'elf-audit.json').write_bytes(audit)
        rows = [dict(path='bin/' + e['binary'], sha256=e['sha256']) for e in entries]
        rows.append(dict(path='elf-audit.json', sha256=hashlib.sha256(audit).hexdigest()))
        self.manifest.update(image='qt4-linux-i386-llvm21', artifact=dict(files=rows))
        raw = json.dumps(self.manifest).encode()
        (self.out / 'manifest.json').write_bytes(raw)
        parser = unittest.mock.Mock()
        parser.error.side_effect = ValueError
        self.assertEqual(verify(self.out, 'i386', parser)['manifest_sha256'], hashlib.sha256(raw).hexdigest())
        with self.assertRaises(ValueError):
            verify(self.out, 'amd64', parser)
        (self.out / 'elf-audit.json').write_bytes(audit + b'\n')
        with self.assertRaises(ValueError):
            verify(self.out, 'i386', parser)

    def test_full_and_incomplete_evidence(self):
        result = self.report()
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['release_evidence']['cpp23'], 25)
        self.assertEqual(result['suite_sha256'], result['release_evidence']['received_sha256'])
        for name, bad in [('smoke-checksums.log', self.sums.replace('network-gui', 'other')),
                          ('runner-exit.txt', '1'), ('smoke-release.txt', ''),
                          ('smoke-cpp23.log', self.modern.replace('PASS:', 'SKIP:', 1))]:
            path = self.out / name
            original = path.read_bytes()
            path.write_bytes(bad.encode())
            self.assertEqual(self.report()['status'], 'FAIL', name)
            path.write_bytes(original)
        (self.out / 'smoke-cpp23.log').unlink()
        self.assertEqual(self.report()['status'], 'FAIL')

    def test_successful_guest_log_cannot_cover_a_different_manifest(self):
        self.manifest['artifact']['files'][0]['sha256'] = '9'*64
        with self.assertRaisesRegex(ValueError, 'inventory differs'):
            self.report()

    def test_uncertain_provenance_and_partial_run(self):
        for dirty in (True, None):
            copy = deepcopy(self.manifest)
            copy['git']['dirty'] = dirty
            with self.assertRaises(ValueError):
                release.validate_export(copy, '')
        for flag in ('--only=qt-selftest', '--app-arg=--gallery-selftest', '--gui'):
            with self.assertRaises(ValueError):
                release.validate_export(self.manifest, flag)
        self.manifest['images'][0]['revision'] = 'f'*40
        with self.assertRaises(ValueError):
            self.report()

    def test_received_copy_checked_before_local_launch(self):
        received = self.out / 'received'
        received.mkdir()
        with tarfile.open(fileobj=io.BytesIO(self.archive)) as tar:
            tar.extractall(received, filter='data')
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in received.iterdir()
                  if p.name != 'SHA256SUMS'}
        runner['verify_received'](received, hashes, self.out)
        hashes['qt-selftest'] = 'd'*64
        with self.assertRaises(ValueError):
            runner['verify_received'](received, hashes, self.out)
