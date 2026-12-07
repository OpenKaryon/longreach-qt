# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the Linux producer log wrapper; no Qt SDK or target code is built."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'Linux producer wrapper uses Bash')
class SdkLogs(unittest.TestCase):
    def test_full_native_bytes_survive_a_failing_child_without_console_reconstruction(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / 'attempt with spaces'
            payload = b'compiler diagnostic retained completely\n' * 200000
            child = ('import os,sys; '
                     'open(os.environ["LONGREACH_QT6_NATIVE_LOG"],"wb").write('
                     'b"compiler diagnostic retained completely\\n"*200000); '
                     'print("configure and filtered build progress"); sys.exit(17)')
            result = subprocess.run(['bash', str(ROOT / 'scripts/build/qt6-android/record-sdk-attempt.sh'),
                                     str(cache), 'native', sys.executable, '-c', child],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
            self.assertEqual(result.returncode, 17, result.stdout)
            self.assertEqual((cache / 'native.exit-code').read_text(), '17\n')
            self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), payload)
            self.assertEqual((cache / 'native.log').read_bytes(), result.stdout)
            self.assertLess(len(result.stdout), 200)

    def test_validation_phase_keeps_its_own_exit_and_output(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            for status in (0, 9):
                result = subprocess.run(['bash', str(ROOT / 'scripts/build/qt6-android/record-sdk-attempt.sh'),
                                         str(cache), 'validation', sys.executable, '-c',
                                         'import sys; print("validation receipt"); sys.exit(' + str(status) + ')'],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
                self.assertEqual(result.returncode, status)
                self.assertEqual((cache / 'validation.exit-code').read_text(), str(status) + '\n')
                self.assertEqual((cache / 'validation.log').read_bytes(), result.stdout)


if __name__ == '__main__':
    unittest.main()
