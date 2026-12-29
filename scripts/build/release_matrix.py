#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""List the release profiles and check the structure of the evidence index."""
import argparse
import csv
from pathlib import Path
import re
import runpy
import sys

from android_targets import ANDROID_TARGETS, QT_VERSIONS
from desktop_targets import TARGETS, image_of

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / 'docs/releases/matrix.csv'
SELECT_IOS = runpy.run_path(str(ROOT / 'scripts/build/ios-legacy/target.py'))['select_profile']
PLATFORMS = {
    'qt4-win': ('Windows 95 OSR2 + Winsock 2', 'Windows XP x64'),
    'qt5-win': ('Windows XP SP3', 'Windows XP x64', 'Windows 10'),
    'qt6-win': (None, 'Windows 7 SP1', 'Windows 10'),
    'qt4-linux': ('Debian 3.1', 'Debian 3.1'),
    'qt5-linux': ('Ubuntu 10.04', 'Ubuntu 10.04', 'Ubuntu 14.04'),
    'qt6-linux': (None, 'CentOS 7', 'CentOS 7'),
    'qt4-macos': ('Mac OS X 10.4', None, None, 'Mac OS X 10.2'),
    'qt5-macos': ('Mac OS X 10.6', 'Mac OS X 10.6', 'macOS 11'),
    'qt6-macos': (None, 'macOS 10.13', 'macOS 11'),
}
INPUTS = ('family', 'profile', 'qt', 'abi', 'floor_or_sdk', 'target_sdk', 'route', 'scope')
STAGES = ('build', 'audit', 'runtime', 'current_os')
HASHES = ('recipe_commit', 'sdk_image_id', 'suite_sha256')
RESULTS = ('guest', 'apps_pass_fail', 'checks_pass_fail_skip', 'cpp23', 'exceptions', 'evidence')
COLUMNS = INPUTS + STAGES + HASHES + RESULTS
PENDING = 'NOT RUN'


def profiles():
    for name in TARGETS:
        qt, os_name, abi = name.split('-')
        floor = PLATFORMS[f'{qt}-{os_name}'][('i386', 'amd64', 'arm64', 'ppc').index(abi)]
        if not floor:
            raise ValueError(f'No floor for {name}')
        audit_only = abi == 'arm64' and os_name in ('win', 'macos')
        scope = 'build + audit only' if audit_only else 'floor and current OS'
        yield ('desktop', name, QT_VERSIONS[int(qt[-1])], abi, floor, '', image_of(name, 'gpl-enabled'), scope)
    for name, target in ANDROID_TARGETS.items():
        scope = 'resident JNI' if target.qt == 4 else 'natural exit'
        if target.api == 4:
            scope = 'mandatory 8 resident diagnostics'
        elif target.qt > 4 and target.abi == 'x86_64':
            scope += ' via AM32'
        elif target.qt == 5 and target.abi == 'x86':
            scope += ' on corrected classic emulator'
        yield ('android', name, QT_VERSIONS[target.qt], target.abi, f'API {target.api}',
               str(target.api), target.image, scope)
    for qt, version in ((4, '3.2'), (5, '4.0'), (6, '5.0')):
        gen = f'qt{qt}'
        for platform, abi in (('simulator', 'i386'), ('device', 'armv7')):
            if qt > 4:
                SELECT_IOS(gen, version, platform, abi)
            key = f'{gen}-ios-{abi}-{version}'
            route = 'ios-qt4' if qt == 4 else 'ios-legacy'
            scope = 'Simulator' if platform == 'simulator' else 'unsigned preparation only'
            yield ('ios', key, QT_VERSIONS[qt], abi, version, '', f'scripts/build/{route}/run.py', scope)
        if qt > 4:
            yield ('ios', f'{gen}-ios-x86_64-17.2', QT_VERSIONS[qt], 'x86_64', '17.2', '',
                   'scripts/build/ios-examples/run.py', 'Simulator with legacy backports')


def blank_rows():
    for profile in profiles():
        yield dict(zip(INPUTS, profile), **dict.fromkeys(STAGES, PENDING),
                   **dict.fromkeys(HASHES + RESULTS, ''))


def check(rows):
    expected = list(profiles())
    if [sum(p[0] == k for p in expected) for k in ('desktop', 'android', 'ios')] != [21, 12, 8]:
        raise ValueError('Review the 21 desktop, 12 Android and 8 iOS profiles before changing scope')
    actual = [tuple(row[k] for k in INPUTS) for row in rows]
    if sorted(actual) != sorted(expected) or len({p[1] for p in actual}) != len(expected):
        raise ValueError('Missing, duplicate or changed release profile')
    for row in rows:
        name = row['profile']
        if set(row) != set(COLUMNS) or any(v is None for v in row.values()):
            raise ValueError(f'{name}: malformed row')
        for field in STAGES:
            if row[field] not in {PENDING, 'PASS', 'FAIL'}:
                raise ValueError(f'{name}: invalid {field}')
        for field, regex in zip(HASHES, (r'[a-f0-9]{40}', r'sha256:[a-f0-9]{64}', r'[a-f0-9]{64}')):
            if row[field] and not re.fullmatch(regex, row[field]):
                raise ValueError(f'{name}: incomplete {field}')
        if all(row[k] == PENDING for k in STAGES):
            if any(row[k] for k in RESULTS if k != 'exceptions'):
                raise ValueError(f'{name}: results without a run')
            continue
        if not row['recipe_commit'] or not row['evidence']:
            raise ValueError(f'{name}: missing revision or evidence')
        link = (MATRIX.parent / row['evidence']).resolve()
        if ROOT / 'docs/results' not in link.parents or not link.is_file():
            raise ValueError(f'{name}: evidence must identify a result file under docs/results')
        if row['build'] == 'PASS' and not all(row[k] for k in HASHES):
            raise ValueError(f'{name}: missing build identity')
        if row['build'] != 'PASS' and any(row[k] != PENDING for k in STAGES[1:]):
            raise ValueError(f'{name}: downstream results without a build')
        if 'FAIL' in (row[k] for k in STAGES) and not row['exceptions'].strip():
            raise ValueError(f'{name}: describe the failure')
        if row['scope'] == 'unsigned preparation only' and any(row[k] != PENDING for k in STAGES[2:]):
            raise ValueError(f'{name}: device execution is outside preparation')
        if any(row[k] == 'PASS' for k in STAGES[2:]):
            if row['audit'] != 'PASS' or not row['guest'].strip():
                raise ValueError(f'{name}: runtime needs an audit and guest identity')
        # The CSV counters describe only the floor. A current-OS pass
        # has its own counts in the linked report.
        if row['runtime'] == 'PASS':
            if not re.fullmatch(r'[1-9]\d*/0', row['apps_pass_fail']) or not re.fullmatch(
                    r'[1-9]\d*/0/\d+', row['checks_pass_fail_skip']):
                raise ValueError(f'{name}: missing counts or failed checks')
            if row['apps_pass_fail'] != '8/0':
                raise ValueError(f'{name}: all eight required applications or resident cases must pass')
            if row['cpp23'] != '25/25':
                if row['family'] == 'desktop' or row['cpp23'] != PENDING or not row['exceptions'].strip():
                    raise ValueError(f'{name}: record strict C++23 coverage or explain an unavailable mobile check')


PACKAGES = MATRIX.with_name('android-packages.csv')
PACKAGE_INPUTS = ('profile', 'qt', 'abi', 'min_sdk', 'target_sdk', 'apk_count', 'api21_cases', 'api35_cases')
PACKAGE_STAGES = ('package', 'api21', 'api35')
PACKAGE_DIGESTS = ('pair_sha256', 'api21_sha256', 'api35_sha256')
PACKAGE_FIELDS = PACKAGE_INPUTS + PACKAGE_STAGES + HASHES[:2] + PACKAGE_DIGESTS + ('exceptions', 'evidence')


def blank_packages():
    for name, target in ANDROID_TARGETS.items():
        if target.dual_apk:
            qt = target.qt
            apks, control, modern = {4: (12, 12, 9), 5: (9, 13, 13), 6: (8, 11, 11)}[qt]
            values = (name, QT_VERSIONS[qt], target.abi, str(target.api), '24', str(apks), str(control),
                      str(modern) if target.abi == 'x86_64' else '')
            yield dict(zip(PACKAGE_INPUTS, values), **dict.fromkeys(PACKAGE_STAGES, PENDING),
                       **dict.fromkeys(HASHES[:2] + PACKAGE_DIGESTS + ('exceptions', 'evidence'), ''))


def check_packages(rows, profiles_index):
    expected = list(blank_packages())
    actual = [tuple(row[k] for k in PACKAGE_INPUTS) for row in rows]
    if len(expected) != 6 or sorted(actual) != sorted(tuple(row[k] for k in PACKAGE_INPUTS) for row in expected):
        raise ValueError('Expected six additional 64-bit Android package sets')
    for row in rows:
        name = row['profile']
        base = profiles_index[name]
        if set(row) != set(PACKAGE_FIELDS) or any(v is None for v in row.values()):
            raise ValueError(f'{name}: malformed package row')
        previous = base['build']
        for field, digest in zip(PACKAGE_STAGES, PACKAGE_DIGESTS):
            stage = row[field]
            if stage not in {PENDING, 'PASS', 'FAIL'} or (stage != PENDING and previous != 'PASS'):
                raise ValueError(f'{name}: invalid package stage {field}')
            if stage != PENDING and field == 'api35' and not row['api35_cases']:
                raise ValueError(f'{name}: API 35 comparison requires x86_64')
            if stage == 'FAIL' and not row['exceptions'].strip():
                raise ValueError(f'{name}: describe the failure')
            if (stage == PENDING and row[digest]) or ((stage == 'PASS' or row[digest])
                                                      and not re.fullmatch('[a-f0-9]{64}', row[digest])):
                raise ValueError(f'{name}: invalid {digest}')
            previous = stage
        if row['package'] == PENDING:
            if row['evidence'] or any(row[k] for k in HASHES[:2]):
                raise ValueError(f'{name}: results without packaging')
            continue
        if any(not row[k] or row[k] != base[k] for k in HASHES[:2]):
            raise ValueError(f'{name}: different recipe or SDK from the base profile')
        link = (PACKAGES.parent / row['evidence']).resolve()
        if ROOT / 'docs/results' not in link.parents or not link.is_file():
            raise ValueError(f'{name}: missing package evidence under docs/results')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--blank-android-packages', action='store_true', help='print empty variant CSV')
    mode.add_argument('--blank', action='store_true', help='print an empty CSV to stdout')
    args = parser.parse_args()
    if args.blank or args.blank_android_packages:
        columns = COLUMNS if args.blank else PACKAGE_FIELDS
        writer = csv.DictWriter(sys.stdout, columns, lineterminator='\n')
        writer.writeheader()
        writer.writerows(blank_rows() if args.blank else blank_packages())
        return
    with MATRIX.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(COLUMNS):
            parser.error('unexpected release matrix columns')
        rows = list(reader)
    check(rows)
    with PACKAGES.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(PACKAGE_FIELDS):
            parser.error('unexpected Android package columns')
        packages = list(reader)
    check_packages(packages, {row['profile']: row for row in rows})
    print(f'{len(rows)} profile definitions checked. {len(packages)} additional Android package sets checked. '
          'This is a structure check only.')


if __name__ == '__main__':
    main()
