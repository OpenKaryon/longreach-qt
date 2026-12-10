# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind reusable host packages to the selected compiler and its APT inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

PACKAGES = (
    'git', 'openjdk-17-jdk-headless', 'pkg-config', 'libgl1', 'libegl1', 'libxkbcommon-x11-0',
    'libxcb-icccm4', 'libxcb-util1', 'libxcb-image0', 'libxcb-keysyms1', 'libxcb-randr0',
    'libxcb-render-util0', 'libxcb-shm0', 'libxcb-sync1', 'libxcb-xfixes0', 'libxcb-render0',
    'libxcb-shape0', 'libxcb-xkb1', 'libxcb-glx0', 'libx11-xcb1',
)
QT5_PACKAGES = PACKAGES[:3]
PACKAGES_BY_QT = {5: QT5_PACKAGES, 6: PACKAGES}
TOOLS = ('clang-21', 'clang++-21', 'ld.lld-21', 'llvm-ar-21', 'llvm-ranlib-21')


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''): value.update(data)
    return value.hexdigest()


def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).strip()


def compiler():
    binaries = {}
    for name in TOOLS:
        found = shutil.which(name)
        if not found: raise ValueError('Missing host compiler tool: ' + name)
        path = Path(found).resolve(strict=True)
        binaries[name] = {'path': str(path), 'sha256': digest(path)}
    version = output('clang-21', '--version')
    if not re.search(r'\bclang version 21\.1\.8(?:\s|$)', version):
        raise ValueError('Host compiler must be LLVM 21.1.8')
    root = Path('/opt/llvm-21')
    inputs = sorted({path for pattern in ('lib/clang/*/include/**/*', 'lib/libclang*.so*', 'lib/libLLVM*.so*')
                     for path in root.glob(pattern) if path.is_file()})
    if not any('/include/' in str(path) for path in inputs):
        raise ValueError('Missing host compiler resource headers')
    return {'version': version, 'tools': binaries,
            'resource_files': {str(path.relative_to(root)): digest(path) for path in inputs}}


def apt_inputs(root=Path('/etc/apt')):
    # Hash configuration, sources and public archive keys. Do not collect APT
    # credentials, and never serialize arbitrary source/configuration contents.
    paths = sorted(path for path in root.rglob('*') if path.is_file()
                   and not any(part == 'auth.conf' or part == 'auth.conf.d' for part in path.relative_to(root).parts))
    snapshots = set()
    for path in paths:
        if path.name == 'sources.list' or path.suffix in ('.list', '.sources'):
            snapshots.update(re.findall(r'https?://snapshot\.ubuntu\.com/ubuntu/(\d{8}T\d{6}Z)', path.read_text()))
    return {'file_sha256': {str(path.relative_to(root)): digest(path) for path in paths},
            'ubuntu_snapshots': sorted(snapshots)}


def baseline():
    return {'schema_version': 1, 'compiler': compiler(), 'apt_inputs': apt_inputs()}


def packages(required_packages=PACKAGES):
    text = output('dpkg-query', '-W', '-f=${binary:Package}\t${Version}\t${Status}\n', *required_packages)
    result = {}
    for line in text.splitlines():
        binary, version, status = line.split('\t')
        name = binary.split(':', 1)[0]
        if name in result or name not in required_packages or status != 'install ok installed':
            raise ValueError('Required host package is not uniquely installed: ' + binary)
        result[name] = {'binary_package': binary, 'version': version}
    if set(result) != set(required_packages): raise ValueError('Incomplete host dependency set')
    return result


def verify(expected, current, installed, external_image_id, required_packages=PACKAGES):
    if expected.get('schema_version') != 1 or current['schema_version'] != 1:
        raise ValueError('Unknown compiler baseline format')
    if expected['compiler'] != current['compiler']:
        raise ValueError('Host dependency image changed the selected compiler/resources')
    if expected['apt_inputs'] != current['apt_inputs']:
        raise ValueError('Host dependency image changed compiler-base APT sources/configuration')
    if set(installed) != set(required_packages): raise ValueError('Incomplete installed host dependency set')
    if external_image_id:
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', external_image_id):
            raise ValueError('External host dependencies require an immutable image ID')
        if not current['apt_inputs']['ubuntu_snapshots']:
            raise ValueError('External host dependencies require a pinned Ubuntu snapshot')
    return {'schema_version': 1, 'scope': 'Host build dependencies, not an Android target SDK qualification',
            'external_image_id': external_image_id or None, 'compiler': current['compiler'],
            'apt_inputs': current['apt_inputs'], 'installed_packages': installed,
            'required_packages': list(required_packages)}


def reject_target_tree():
    patterns = ('/opt/qt[456]-*', '/opt/longreach-android*', '/opt/openssl-api*',
                '/ndk', '/work/android-sdk', '/work/api21')
    for pattern in patterns:
        if list(Path('/').glob(pattern.lstrip('/'))):
            raise ValueError('Use a host-only dependency image, not a previously built SDK: ' + pattern)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['baseline', 'record'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--external-image-id', default='')
    parser.add_argument('--qt-major', type=int, choices=[5, 6], default=6)
    args = parser.parse_args()
    current = baseline()
    if args.mode == 'baseline': record = current
    else:
        if args.baseline is None: parser.error('record requires --baseline')
        reject_target_tree()
        required = PACKAGES_BY_QT[args.qt_major]
        record = verify(json.loads(args.baseline.read_text()), current, packages(required), args.external_image_id, required)
        java = output('java', '-version')
        if not re.search(r'(?:openjdk|java) version "17\.', java):
            raise ValueError('Host build requires Java 17')
        record['java_version'] = java
    with args.output.open('x') as stream: stream.write(json.dumps(record, indent=2, sort_keys=True) + '\n')
    print('Recorded host', args.mode, 'for LLVM 21.1.8; no target SDK qualification inferred')


if __name__ == '__main__': main()
