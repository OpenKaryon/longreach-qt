# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""OpenSSL helper metadata with an inert archive and make; no compiler or SDK."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'Linux producer uses Bash')
class OpenSslEpoch(unittest.TestCase):
    def invoke(self, root, epoch=None, qt6_android=False):
        archive = root / 'source.tar.gz'
        with tarfile.open(archive, 'w:gz') as package:
            code = b'#!/bin/sh\nprintf "%s\\n" "$SOURCE_DATE_EPOCH" > "$OPENSSL_EPOCH_RECEIPT"\n'
            member = tarfile.TarInfo('openssl-fixture/Configure')
            member.size, member.mode, member.mtime = len(code), 0o755, 946684800
            package.addfile(member, io.BytesIO(code))
        tools = root / 'bin'
        tools.mkdir(exist_ok=True)
        make = tools / 'make'
        make.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$OPENSSL_MAKE_RECEIPT"\n')
        make.chmod(0o755)
        env = dict(os.environ, PATH=str(tools)+os.pathsep+os.environ['PATH'], PARALLEL_JOBS='1',
                   OPENSSL_EPOCH_RECEIPT=str(root/'epoch.txt'), OPENSSL_MAKE_RECEIPT=str(root/'make.txt'))
        env.pop('SOURCE_DATE_EPOCH', None)
        if epoch is not None:
            env['SOURCE_DATE_EPOCH'] = epoch
        command = ['bash', str(ROOT/'scripts/build/openssl.sh'), str(archive),
                   'inert-target', str(root/'prefix')]
        if qt6_android:
            # Execute the actual Configure/build tail. The surrounding Qt6
            # producer requires a sealed sysroot and source cache, outside this
            # metadata fixture; substitute only their already-extracted inputs.
            configure = root/'Configure'
            configure.write_bytes(code)
            configure.chmod(0o755)
            os.utime(configure, (member.mtime, member.mtime))
            script = (ROOT/'scripts/build/qt6-android/build-openssl.sh').read_text()
            tail = script[script.index('cd "$source"\n'):]
            env.update(source=str(root), openssl_target='inert-target', prefix=str(root/'prefix'))
            command = ['bash', '-eu', '-c', tail]
        return subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)

    def test_pinned_archive_mtime_supplies_the_default_epoch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.invoke(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root/'epoch.txt').read_text(), '946684800\n')
            self.assertEqual((root/'make.txt').read_text().splitlines(), ['-j 1', 'install_sw'])

    def test_explicit_caller_epoch_is_preserved_including_zero(self):
        for epoch in ('0', '1600000000'):
            with self.subTest(epoch=epoch), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                result = self.invoke(root, epoch)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((root/'epoch.txt').read_text(), epoch+'\n')

    def test_qt6_android_configure_tail_uses_the_same_epoch_policy(self):
        for supplied, expected in ((None, '946684800'), ('0', '0'), ('1600000000', '1600000000')):
            with self.subTest(epoch=supplied), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                result = self.invoke(root, supplied, qt6_android=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((root/'epoch.txt').read_text(), expected+'\n')
                self.assertEqual((root/'make.txt').read_text().splitlines(), ['-j1', 'install_sw'])

    def test_invalid_epoch_is_rejected_before_configure_or_make(self):
        for qt6_android in (False, True):
            for epoch in ('', '-1', 'not-a-time'):
                with self.subTest(epoch=epoch, qt6_android=qt6_android), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    result = self.invoke(root, epoch, qt6_android=qt6_android)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('SOURCE_DATE_EPOCH', result.stderr)
                    self.assertFalse((root/'epoch.txt').exists())
                    self.assertFalse((root/'make.txt').exists())


if __name__ == '__main__':
    unittest.main()
