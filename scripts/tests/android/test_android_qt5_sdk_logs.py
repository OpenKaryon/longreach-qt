# SPDX-License-Identifier: GPL-3.0-or-later
"""Qt5 producer log lifecycle with inert children, never a Qt or guest build."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
WRAPPER = ROOT / 'scripts/build/qt5-android/record-sdk-attempt.sh'


@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'Linux producer uses Bash')
class Qt5SdkLogs(unittest.TestCase):
    def invoke(self, cache, output, phase, code):
        return subprocess.run(['bash', str(WRAPPER), str(cache), phase, str(output),
                               sys.executable, '-c', code], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=30)

    def test_failed_base_retains_all_stdout_stderr_and_original_exit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            code = 'import os,sys; os.write(1,b"compiler output\\n"*200000); os.write(2,b"last diagnostic\\n"); sys.exit(17)'
            result = self.invoke(root / 'cache', root / 'out', 'base', code)
            expected = b'compiler output\n' * 200000 + b'last diagnostic\n'
            self.assertEqual(result.returncode, 17)
            self.assertEqual(result.stdout, expected)
            self.assertEqual((root / 'cache/base.log').read_bytes(), expected)
            self.assertEqual((root / 'cache/qt-sdk-build.log').read_bytes(), expected)
            self.assertEqual((root / 'cache/base.exit-code').read_text(), '17\n')

    def test_cached_base_and_failed_modules_keep_both_original_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / 'out'
            self.assertEqual(self.invoke(root / 'old attempt', output, 'base', 'print("configure/base/install")').returncode, 0)
            cache = root / 'new attempt'
            result = self.invoke(cache, output, 'modules', 'import sys; print("module compile failure"); sys.exit(23)')
            self.assertEqual(result.returncode, 23)
            self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), b'configure/base/install\nmodule compile failure\n')
            self.assertEqual((cache / 'base.exit-code').read_text(), '0\n')
            self.assertEqual((cache / 'modules.exit-code').read_text(), '23\n')
            self.assertIn('base layer reused', (cache / 'reused-phases.txt').read_text())

    def test_cached_native_layers_supply_full_log_before_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / 'out'
            self.assertEqual(self.invoke(root / 'base attempt', output, 'base', 'print("base")').returncode, 0)
            self.assertEqual(self.invoke(root / 'modules attempt', output, 'modules', 'print("modules/install")').returncode, 0)
            for status in (0, 9):
                cache = root / f'validation {status}'
                code = ('from pathlib import Path; import sys; '
                        f'assert Path({str(output / "qt-sdk-build.log")!r}).read_bytes()==b"base\\nmodules/install\\n"; '
                        f'print("validation"); sys.exit({status})')
                result = self.invoke(cache, output, 'validation', code)
                self.assertEqual(result.returncode, status, result.stdout)
                self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), b'base\nmodules/install\n')
                self.assertEqual((cache / 'validation.exit-code').read_text(), f'{status}\n')
                self.assertEqual((cache / 'validation.log').read_bytes(), result.stdout)
                self.assertIn('modules layer reused', (cache / 'reused-phases.txt').read_text())

    def test_reused_attempt_replaces_failed_cache_with_selected_successful_layers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache, old = root / 'manual', root / 'old output'
            self.assertEqual(self.invoke(cache, old, 'base', 'print("OLD-base")').returncode, 0)
            self.assertEqual(self.invoke(cache, old, 'modules',
                'import sys; print("OLD-modules-fail"); sys.exit(5)').returncode, 5)
            output = root / 'selected output'
            self.assertEqual(self.invoke(root / 'selected base', output, 'base', 'print("NEW-base")').returncode, 0)
            self.assertEqual(self.invoke(root / 'selected modules', output, 'modules', 'print("NEW-modules")').returncode, 0)
            result = self.invoke(cache, output, 'validation', 'print("validation")')
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), b'NEW-base\nNEW-modules\n')
            self.assertEqual((cache / 'modules.exit-code').read_text(), '0\n')

    def test_reused_successful_cache_cannot_supply_another_layers_log(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache = root / 'shared attempt'
            for name in ('old', 'selected'):
                output = root / name
                self.assertEqual(self.invoke(cache if name == 'old' else root / 'fresh base', output,
                    'base', f'print("{name}-base")').returncode, 0)
                self.assertEqual(self.invoke(cache if name == 'old' else root / 'fresh modules', output,
                    'modules', f'print("{name}-modules")').returncode, 0)
            result = self.invoke(cache, root / 'selected', 'validation', 'print("validation")')
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), b'selected-base\nselected-modules\n')

    def test_restarted_base_does_not_export_stale_later_phase_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache, output = root / 'manual', root / 'out'
            self.assertEqual(self.invoke(cache, output, 'base', 'print("old-base")').returncode, 0)
            self.assertEqual(self.invoke(cache, output, 'modules', 'print("old-modules")').returncode, 0)
            self.assertEqual(self.invoke(cache, output, 'validation', 'print("old-validation")').returncode, 0)
            result = self.invoke(cache, output, 'base', 'import sys; print("new-base"); sys.exit(7)')
            self.assertEqual(result.returncode, 7, result.stdout)
            self.assertEqual((cache / 'qt-sdk-build.log').read_bytes(), b'new-base\n')
            for name in ('modules.log', 'modules.exit-code', 'validation.log', 'validation.exit-code'):
                self.assertFalse((cache / name).exists())
                self.assertFalse((output / 'qt5-sdk-native-attempt' / name).exists())


if __name__ == '__main__':
    unittest.main()
