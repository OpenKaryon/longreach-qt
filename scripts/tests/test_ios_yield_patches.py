# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline composition of the real Qt6 yield header; no SDK or compiler."""
import difflib
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HEADER = 'qtbase/src/corelib/thread/qyieldcpu.h'
ORIGINAL = ROOT / 'scripts/tests/fixtures/qt6-yield/qyieldcpu.h'
PIN = '1e7e609f6e1b88051349c8aa804cc56cfcdaa7b6d07e4ce5755c316229e33412'
PROFILES = {
    'modern-core': ('all', 'ios'),
    'modern-core-with-legacy': ('all', 'ios', 'ios-legacy-core', 'ios-legacy-gui'),
    'legacy-sdk': ('all', 'ios', 'ios-legacy-core', 'ios-legacy-gui', 'ios-legacy-modules'),
}


def compose(series, patches=ROOT / 'patches/qt6'):
    original = ORIGINAL.read_bytes()
    if hashlib.sha256(original).hexdigest() != PIN:
        raise ValueError('Original Qt6 yield fixture differs from its upstream pin')
    with tempfile.TemporaryDirectory() as temporary:
        tree = Path(temporary)
        subprocess.run(['git', 'init', '--quiet', str(tree)], check=True)
        header = tree / HEADER
        header.parent.mkdir(parents=True)
        header.write_bytes(original)
        for name in series:
            for patch in sorted((patches / name).glob('*.patch')):
                # Include every later edit to this file, not just common29.
                if HEADER not in patch.read_text(encoding='utf-8'):
                    continue
                subprocess.run(['git', 'apply', '--include='+HEADER, str(patch.resolve())],
                               cwd=tree, check=True, capture_output=True)
        return header.read_text(encoding='utf-8')


def require_arm_first(text):
    function = text[text.index('void qYieldCpu(void)\n'):]
    arm = '#if __has_builtin(__builtin_arm_yield)'
    generic = '#elif __has_builtin(__yield)'
    if (function.count(arm) != 1 or function.count(generic) != 1
            or function.index(arm) > function.index(generic)
            or function.count('__builtin_arm_yield();') != 1):
        raise ValueError('ARM builtin must remain the first yield branch')


class IosYieldComposition(unittest.TestCase):
    @unittest.skipUnless(shutil.which('patch'), 'GNU patch unavailable')
    def test_common_patch_applies_with_zero_fuzz(self):
        version = subprocess.run(['patch', '--version'], capture_output=True)
        if b'GNU patch' not in version.stdout:
            self.skipTest('GNU patch unavailable')
        patch = ROOT / 'patches/qt6/all/29-qtbase-arm-yield-builtin.patch'
        with tempfile.TemporaryDirectory() as temporary:
            header = Path(temporary) / HEADER
            header.parent.mkdir(parents=True)
            shutil.copyfile(ORIGINAL, header)
            subprocess.run(['patch', '--batch', '-p1', '--fuzz=0'], cwd=temporary,
                           input=patch.read_bytes(), check=True)
            require_arm_first(header.read_text(encoding='utf-8'))

    def test_pinned_header_survives_every_public_ios_profile(self):
        supported = set(PROFILES['legacy-sdk'])
        self.assertTrue({p.name for p in (ROOT / 'patches/qt6').glob('ios*') if p.is_dir()} <= supported)
        for name, series in PROFILES.items():
            with self.subTest(profile=name):
                require_arm_first(compose(series))

    def test_profiles_track_current_public_recipe_order(self):
        modern = (ROOT / 'scripts/build/ios-qtcore/configure-qt6.sh').read_text()
        self.assertLess(modern.index('/patches/qt6/all/'), modern.index('/patches/qt6/ios/'))
        self.assertLess(modern.index('/patches/qt6/ios/'), modern.index('for series in ios-legacy-core ios-legacy-gui'))
        legacy = (ROOT / 'scripts/build/ios-legacy/prepare.py').read_text()
        common = "repo / 'patches' / generation / 'all'"
        later = "(['ios'] if generation == 'qt6' else []) + ['ios-legacy-core', 'ios-legacy-gui', 'ios-legacy-modules']"
        self.assertLess(legacy.index(common), legacy.index(later))

    def test_missing_common_fix_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'first yield branch'):
                require_arm_first(compose(PROFILES['legacy-sdk'], Path(temporary)))

    def test_later_ios_patch_cannot_roll_back_the_common_fix(self):
        with tempfile.TemporaryDirectory() as temporary:
            patches = Path(temporary)
            (patches / 'all').mkdir()
            shutil.copyfile(ROOT / 'patches/qt6/all/29-qtbase-arm-yield-builtin.patch',
                            patches / 'all/29-qtbase-arm-yield-builtin.patch')
            fixed = compose(('all',), patches)
            rollback = ''.join(difflib.unified_diff(fixed.splitlines(True), ORIGINAL.read_text().splitlines(True),
                                                  fromfile='a/'+HEADER, tofile='b/'+HEADER))
            (patches / 'ios').mkdir()
            (patches / 'ios/99-rollback.patch').write_bytes(rollback.encode('utf-8'))
            with self.assertRaisesRegex(ValueError, 'first yield branch'):
                require_arm_first(compose(PROFILES['legacy-sdk'], patches))


if __name__ == '__main__':
    unittest.main()
