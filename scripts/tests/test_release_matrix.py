# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline regression checks for the next release index."""
import csv
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
with patch.object(sys, 'path', [str(ROOT / 'scripts/build'), *sys.path]):
    import release_matrix as matrix


class ReleaseMatrixTests(unittest.TestCase):
    def test_additional_packages(self):
        base = {r['profile']: r for r in matrix.blank_rows()}
        rows = list(matrix.blank_packages())
        matrix.check_packages(rows, base)
        self.assertEqual(sum(int(r['apk_count']) for r in rows), 58)
        self.assertEqual(sum(int(r['api35_cases'] or 0) for r in rows), 33)
        with self.assertRaises(ValueError):
            matrix.check_packages(rows[:-1], base)
        for changes in (dict(api21='PASS'), dict(package='PASS'), dict(target_sdk='21')):
            with self.assertRaises(ValueError):
                matrix.check_packages([dict(rows[0], **changes), *rows[1:]], base)
        for row in rows:
            identity = dict(recipe_commit='a' * 40, sdk_image_id='sha256:' + 'b' * 64)
            base[row['profile']].update(identity, build='PASS')
            row.update(identity, package='PASS', api21='PASS', pair_sha256='c' * 64,
                       api21_sha256='d' * 64, evidence='../results/android-qt5-api10-x86-current13-20261211.md')
            matrix.check_packages(rows, base)
            row.update(api35='PASS', api35_sha256='e' * 64)
            if row['abi'] == 'x86_64':
                matrix.check_packages(rows, base)
            else:
                with self.assertRaises(ValueError):
                    matrix.check_packages(rows, base)
                row.update(api35=matrix.PENDING, api35_sha256='')

    def test_inventory(self):
        with matrix.MATRIX.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, list(matrix.COLUMNS))
            rows = list(reader)
        matrix.check(rows)
        targets = {x.split()[0] for x in subprocess.check_output(
            [sys.executable, '-B', str(ROOT / 'scripts/build/build-all.py'), '--list'], text=True
        ).splitlines() if ' -> ' in x}
        self.assertEqual(len(targets), 33)
        self.assertEqual(targets, {r['profile'] for r in rows if r['family'] != 'ios'})
        ios = [r for r in rows if r['family'] == 'ios']
        for row in ios:
            self.assertTrue((ROOT / row['route']).is_file())
        self.assertEqual({(r['qt'][0], r['abi'], r['floor_or_sdk']) for r in ios},
                         {(qt, abi, floor) for qt, floor in zip('456', ['3.2', '4.0', '5.0'])
                          for abi in ('armv7', 'i386')} |
                         {('5', 'x86_64', '17.2'), ('6', 'x86_64', '17.2')})
        current_android = [r for r in rows if r['family'] == 'android' and r['abi'] == 'x86_64']
        self.assertEqual([r['target_sdk'] for r in current_android], ['21'] * 3)
        api4, = [r for r in rows if r['target_sdk'] == '4']
        self.assertEqual((api4['abi'], api4['scope']), ('armeabi', 'mandatory 8 resident diagnostics'))

    def test_unqualified_runs(self):
        rows = list(matrix.blank_rows())
        matrix.check(rows)
        with self.assertRaises(ValueError):
            matrix.check(rows[:-1] + [rows[0]])
        for mismatch in [dict(recipe_commit='abc123'), dict(sdk_image_id='latest'),
                         dict(runtime='PASS'), dict(runtime='FAIL'), dict(guest='previous VM'),
                         dict(checks_pass_fail_skip='20/0/1'), dict(build='SKIP')]:
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                matrix.check([dict(rows[0], **mismatch)] + rows[1:])

    def test_checkpoint_counts_are_independent_of_current_os(self):
        rows = list(matrix.blank_rows())
        row = rows[0]
        row.update(build='PASS', audit='PASS', runtime='FAIL', current_os='PASS', apps_pass_fail='7/1',
                   checks_pass_fail_skip='201/1/13', cpp23='24/25', guest='floor + current',
                   exceptions='one floor app failed', evidence='../results/ios-qualification-20261207.json',
                   recipe_commit='a'*40, sdk_image_id='sha256:' + 'b'*64, suite_sha256='e'*64)
        matrix.check(rows)
        row.update(runtime='PASS', current_os='FAIL', exceptions='one current app failed')
        with self.assertRaises(ValueError):
            matrix.check(rows)
        row.update(apps_pass_fail='8/0', checks_pass_fail_skip='210/0/13', cpp23='25/25')
        matrix.check(rows)

    def test_partial_suite_cannot_qualify(self):
        rows = list(matrix.blank_rows())
        rows[0].update(build='PASS', audit='PASS', runtime='PASS', apps_pass_fail='8/0',
                       checks_pass_fail_skip='250/0/10', cpp23='25/25', guest='fixture',
                       evidence='../results/ios-qualification-20261207.json',
                       recipe_commit='a'*40, sdk_image_id='sha256:' + 'b'*64, suite_sha256='e'*64)
        matrix.check(rows)
        for incomplete in [dict(apps_pass_fail='1/0'), dict(cpp23='24/25'), dict(cpp23='NOT RUN')]:
            with self.assertRaises(ValueError):
                matrix.check([dict(rows[0], **incomplete)] + rows[1:])
