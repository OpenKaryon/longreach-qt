# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Tiny source/lock fixtures, not SDK builds. Rejection cases run in CI only."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('resolved_context', ROOT / 'scripts/build/android-api21/resolved-build-context.py')
context = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context)


class AndroidSdkContext(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='longreach-context-')
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.put('scripts/build/source.sh', b'line one\r\nline two\n')
        self.put('.dockerignore', b'.git\n')
        self.put('ignored.log', b'unrelated host output')
        locks = self.repo / 'scripts/fetch/locks'
        locks.mkdir(parents=True)
        api21 = [self.input('downloads/android-lollipop', n) for n in (
            'android-35.jar', 'build-tools_r36_linux.zip', 'android-ndk-r27-linux.zip',
            'tools_r24.4.1-windows.zip', 'x86-21_r05.zip')]
        api10 = [self.input('downloads/android-gingerbread', n, abis) for n, abis in (
            ('android-35.jar', None), ('aosp-cpufeatures-android-4.0.3-r1.tar.gz', None),
            ('aosp-ndk-r7-api9-arm.tar.gz', ['armeabi-v7a']),
            ('aosp-ndk-r7-api9-x86.tar.gz', ['x86']), ('x86-10_r05.zip', ['x86']))]
        shared = [self.input('downloads', 'llvm.tar.xz'), self.input('downloads', 'openssl.tar.gz')]
        for major, name, inputs in [(5, 'qt5-android-api10-inputs.json', api10),
                                     (6, 'qt6-android-api21-inputs.json', api21)]:
            data = dict(sources=inputs, shared_sources=shared + [self.input('downloads', f'qt{major}.tar.xz')])
            (locks / name).write_text(json.dumps(data))

        qt4 = dict(
            shared_sources=[shared[0], self.input('downloads', 'qt4.tar.xz')],
            platform_lock_by_abi={'x86': 'qt5-android-api10-inputs.json',
                                  'x86_64': 'qt6-android-api21-inputs.json',
                                  'arm64-v8a': 'qt6-android-api21-inputs.json'})
        (locks / 'qt4-android-api21-inputs.json').write_text(json.dumps(qt4))

    def put(self, relative, data):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def input(self, directory, name, abis=None):
        data = ('fixture:' + name).encode()
        self.put(directory + '/' + name, data)
        result = dict(file=name, sha256=hashlib.sha256(data).hexdigest())
        if abis:
            result['abis'] = abis
        return result

    def tearDown(self):
        assert self.repo.is_relative_to(self.root)
        self.temporary.cleanup()

    def test_create_plain(self):
        target = self.root / 'context'
        receipt = context.create(self.repo, target, 6, 'x86_64')
        self.assertEqual(context.verify(self.repo, target, 6, 'x86_64'), receipt)
        self.assertEqual((target / 'scripts/build/source.sh').read_bytes(), b'line one\r\nline two\n')
        self.assertEqual(sum(v['kind'] == 'archive' for v in receipt['files'].values()), 6)
        self.assertNotIn('ignored.log', receipt['files'])
        self.assertNotIn('downloads/android-lollipop/tools_r24.4.1-windows.zip', receipt['files'])
        self.assertNotIn('downloads/android-lollipop/x86-21_r05.zip', receipt['files'])

    def test_archive_links_are_materialized(self):
        directory = self.repo / 'downloads/android-lollipop'
        external = self.root / 'archived-platform'
        directory.rename(external)
        directory.symlink_to(external, target_is_directory=True)
        archive = self.repo / 'downloads/qt6.tar.xz'
        outside = self.root / 'archived-qt6.tar.xz'
        archive.rename(outside)
        archive.symlink_to(outside)
        target = self.root / 'context'
        receipt = context.create(self.repo, target, 6, 'x86_64')
        self.assertEqual(context.verify(self.repo, target, 6, 'x86_64'), receipt)
        self.assertFalse((target / 'downloads/android-lollipop').is_symlink())
        self.assertFalse((target / 'downloads/qt6.tar.xz').is_symlink())
        self.assertEqual((target / 'downloads/qt6.tar.xz').read_bytes(), outside.read_bytes())

    def test_eight_profile_selection(self):
        for major in (5, 6):
            for abi in context.ABIS:
                with self.subTest(major=major, abi=abi):
                    files = context.plan(self.repo, major, abi)
                    self.assertIn('downloads/android-lollipop/android-ndk-r27-linux.zip', files)
                    self.assertIn(f'downloads/qt{major}.tar.xz', files)
                    self.assertNotIn(f'downloads/qt{11-major}.tar.xz', files)
                    self.assertNotIn('downloads/android-gingerbread/x86-10_r05.zip', files)
                    if major == 5:
                        self.assertIn('downloads/android-gingerbread/android-35.jar', files)
                        for item, selected in [('arm', abi == 'armeabi-v7a'), ('x86', abi == 'x86')]:
                            self.assertEqual('downloads/android-gingerbread/aosp-ndk-r7-api9-' + item + '.tar.gz' in files, selected)

    def test_qt4_profiles_use_only_their_own_qt_archives(self):
        for abi in ('x86', 'x86_64', 'arm64-v8a'):
            with self.subTest(abi=abi):
                target = self.root / ('context-qt4-' + abi)
                receipt = context.create(self.repo, target, 4, abi)
                self.assertEqual(context.verify(self.repo, target, 4, abi), receipt)
                archives = {n for n, v in receipt['files'].items() if v['kind'] == 'archive'}
                platform = 'gingerbread' if abi == 'x86' else 'lollipop'
                expected = {'downloads/llvm.tar.xz', 'downloads/qt4.tar.xz',
                            'downloads/android-' + platform + '/android-35.jar'}
                if abi == 'x86':
                    expected.update({'downloads/android-gingerbread/aosp-cpufeatures-android-4.0.3-r1.tar.gz',
                                     'downloads/android-gingerbread/aosp-ndk-r7-api9-x86.tar.gz'})
                else:
                    expected.update({'downloads/android-lollipop/android-ndk-r27-linux.zip',
                                     'downloads/android-lollipop/build-tools_r36_linux.zip'})
                self.assertEqual(archives, expected)

    def test_qt4_cli_materializes_archived_api10_inputs(self):
        directory = self.repo / 'downloads/android-gingerbread'
        outside = self.root / 'archived-api10'
        directory.rename(outside)
        directory.symlink_to(outside, target_is_directory=True)
        archive = self.repo / 'downloads/qt4.tar.xz'
        archived_qt = self.root / 'archived-qt4.tar.xz'
        archive.rename(archived_qt)
        archive.symlink_to(archived_qt)
        target = self.root / 'qt4-cli-context'
        helper = ROOT / 'scripts/build/android-api21/resolved-build-context.py'
        for mode in ('create', 'verify'):
            result = subprocess.run([sys.executable, str(helper), mode, '--repo', str(self.repo),
                                     '--directory', str(target), '--qt-major', '4', '--abi', 'x86'],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['archives'], 5)
        self.assertFalse((target / 'downloads/android-gingerbread').is_symlink())
        self.assertFalse((target / 'downloads/qt4.tar.xz').is_symlink())
        self.assertEqual((target / 'downloads/qt4.tar.xz').read_bytes(), archived_qt.read_bytes())

    def test_reject_reused_destination(self):
        target = self.root / 'context'
        context.create(self.repo, target, 6, 'x86_64')
        before = (target / context.RECEIPT).read_bytes()
        with self.assertRaises(FileExistsError):
            context.create(self.repo, target, 6, 'x86_64')
        self.assertEqual((target / context.RECEIPT).read_bytes(), before)

    def test_reject_changed_source_or_context(self):
        target = self.root / 'context'
        context.create(self.repo, target, 6, 'x86_64')
        self.put('scripts/build/source.sh', b'changed')
        with self.assertRaises(ValueError):
            context.verify(self.repo, target, 6, 'x86_64')
        self.put('scripts/build/source.sh', b'line one\r\nline two\n')
        (target / 'scripts/build/source.sh').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            context.verify(self.repo, target, 6, 'x86_64')

    def test_reject_extra_or_linked_context_member(self):
        target = self.root / 'context'
        context.create(self.repo, target, 6, 'x86_64')
        extra = target / 'extra'
        extra.write_text('unexpected')
        with self.assertRaises(ValueError):
            context.verify(self.repo, target, 6, 'x86_64')
        extra.unlink()
        archive = target / 'downloads/qt6.tar.xz'
        archive.unlink()
        archive.symlink_to(self.repo / 'downloads/qt6.tar.xz')
        with self.assertRaises(ValueError):
            context.verify(self.repo, target, 6, 'x86_64')

    def test_reject_wrong_archive_without_overwriting_source(self):
        archive = self.repo / 'downloads/qt6.tar.xz'
        archive.write_bytes(b'wrong input')
        with self.assertRaises(ValueError):
            context.create(self.repo, self.root / 'context', 6, 'x86_64')
        self.assertEqual(archive.read_bytes(), b'wrong input')


if __name__ == '__main__':
    unittest.main()
