#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Compile the actual Qt6 yield header after the public iOS patch composition.

Requires caller-provisioned Apple/Qt headers and LLVM21. Objects are not linked
or executed; this does not qualify a complete device SDK or a deployment floor.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_SHA256 = 'c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9'
HEADER = 'qtbase/src/corelib/thread/qyieldcpu.h'


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt-archive', type=Path, required=True)
    parser.add_argument('--cxx', type=Path, required=True)
    parser.add_argument('--frameworks', type=Path, required=True, help='QtCore.framework parent')
    parser.add_argument('--sdk', type=Path, required=True, help='Original Apple SDK headers')
    parser.add_argument('--libcxx', type=Path, required=True, help='LLVM libc++ include/c++/v1')
    parser.add_argument('--target', required=True)
    parser.add_argument('--output', type=Path, required=True, help='New result directory')
    parser.add_argument('--expect-pristine-yield-error', action='store_true',
                        help='ARM control: upstream header must reject undeclared __yield')
    args = parser.parse_args()
    if sha(args.qt_archive) != ARCHIVE_SHA256:
        parser.error('Wrong Qt6.8.5 source archive')
    with tarfile.open(args.qt_archive) as archive:
        member = archive.getmember('qt-everywhere-src-6.8.5/' + HEADER)
        if not member.isfile():
            parser.error('Expected original regular yield header')
        original = archive.extractfile(member).read()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    tree = output / 'composed'
    header = tree / HEADER
    header.parent.mkdir(parents=True)
    header.write_bytes(original)
    patches = {}
    # Match the public modern/legacy recipe order, including any later change
    # to this header in these series. Apply only this file, not unrelated Qt.
    for series in ('all', 'ios', 'ios-legacy-core', 'ios-legacy-gui'):
        for patch in sorted((ROOT / 'patches/qt6' / series).glob('*.patch')):
            if HEADER not in patch.read_text(encoding='utf-8'):
                continue
            subprocess.run(['git', 'apply', '--include=' + HEADER, str(patch)], cwd=tree, check=True)
            patches[patch.relative_to(ROOT).as_posix()] = sha(patch)
    record = {'scope': 'C++23 target objects only; no runtime/link/device qualification',
              'target': args.target, 'archive_sha256': ARCHIVE_SHA256, 'patches': patches,
              'original_header_sha256': hashlib.sha256(original).hexdigest(),
              'composed_header_sha256': sha(header),
              'compiler': subprocess.check_output([str(args.cxx), '--version'], text=True),
              'results': []}
    for name, data in (('pristine', original), ('composed', header.read_bytes())):
        selected = output / (name + '.h')
        selected.write_bytes(data)
        source = output / (name + '.cpp')
        source.write_text('#include "' + selected.as_posix() + '"\nvoid probe() { qYieldCpu(); }\n')
        command = [str(args.cxx), '--target=' + args.target, '-std=c++23',
                   '-Werror=implicit-function-declaration', '-F' + str(args.frameworks),
                   '-isysroot', str(args.sdk), '-stdlib=libc++', '-nostdinc++',
                   '-isystem', str(args.libcxx), '-c', str(source), '-o', str(source.with_suffix('.o'))]
        process = subprocess.run(command, capture_output=True, text=True, timeout=60)
        log = process.stdout + process.stderr
        source.with_suffix('.log').write_text(log)
        result = {'kind': name, 'exit': process.returncode, 'command': command,
                  'log_sha256': sha(source.with_suffix('.log'))}
        if process.returncode == 0:
            result['object_sha256'] = sha(source.with_suffix('.o'))
        if name == 'pristine' and args.expect_pristine_yield_error:
            result['expected'] = process.returncode != 0 and "'__yield'" in log and 'implicitly declaring' in log
        else:
            result['expected'] = process.returncode == 0
        record['results'].append(result)
    record['passed'] = all(result['expected'] for result in record['results'])
    (output / 'result.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
