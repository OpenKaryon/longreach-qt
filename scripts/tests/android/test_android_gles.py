# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the Android QRhi GLES patch bodies without an SDK or GPU."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
PATCHES = ROOT / 'patches/qt6/android'


def additions(name):
    """Keep the original preprocessor guards in each insertion-only hunk."""
    text = (PATCHES / name).read_text(encoding='utf-8')
    if '+++ b/qtbase/src/gui/rhi/qrhigles2.cpp\n' not in text:
        raise ValueError(f'Unexpected GLES patch target in {name}')
    for hunk in re.split(r'^@@ .*?@@.*\n', text, flags=re.MULTILINE)[1:]:
        lines = hunk.splitlines()
        if any(line.startswith('-') for line in lines):
            raise ValueError(f'Update GLES fixture for non-additive patch {name}')
        yield '\n'.join(line[1:] for line in lines if line.startswith('+')) + '\n'


@unittest.skipUnless(shutil.which('g++'), 'requires a host C++ compiler')
class GlesPatchTests(unittest.TestCase):
    def test_android_and_non_android(self):
        restart, = additions('19-android-swiftshader-primitive-restart.patch')
        switch, finish = additions('20-android-gles-retire-attributes.patch')
        external, = additions('21-android-gles-external-storage.patch')
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for name, body in [('restart', restart), ('switch', switch), ('finish', finish),
                               ('external', external)]:
                (folder / f'{name}.inc').write_text(body, encoding='utf-8')
            source = Path(__file__).with_name('qt6-android-gles.cpp')
            for platform, flags in [('android', ['-DQ_OS_ANDROID']), ('other', [])]:
                with self.subTest(platform=platform):
                    binary = folder / (platform + '.exe')
                    subprocess.run(['g++', '-std=c++17', '-O1', *flags, '-I', folder,
                                    source, '-o', binary], check=True)
                    subprocess.run([binary], check=True, timeout=30)


if __name__ == '__main__':
    unittest.main()
