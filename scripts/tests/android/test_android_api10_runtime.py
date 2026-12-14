# SPDX-License-Identifier: GPL-3.0-or-later
"""Selected API10 member hashes identify the guest independently of its path."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('runtime_pin', Path(__file__).resolve().parents[2] / 'build/qt5-android/verify-runtime.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class Api10Runtime(unittest.TestCase):
    def test_selected_member_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lock = dict(abi='x86',api=10,archive='fixture.zip',archive_sha256='1'*64,members={})
            for name in ('system.img','userdata.img','kernel-qemu','ramdisk.img'):
                value = name.encode()
                (root / name).write_bytes(value)
                lock['members'][name] = dict(bytes=len(value),sha256=hashlib.sha256(value).hexdigest())
            result = runtime.verify(root,root/'kernel-qemu',root/'ramdisk.img',lock)
            self.assertEqual(result['members'],lock['members'])
            for name in lock['members']:
                original = (root / name).read_bytes()
                (root / name).write_bytes(original+b'changed')
                with self.assertRaisesRegex(ValueError, 'differs from pinned'):
                    runtime.verify(root,root/'kernel-qemu',root/'ramdisk.img',lock)
                (root / name).write_bytes(original)


if __name__ == '__main__':
    unittest.main()
