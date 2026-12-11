#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Materialize pinned Android build inputs as regular files for Docker contexts.

Windows junctions and file symlinks work for host reads but are omitted by
BuildKit's context importer. Keep the archives at their resolved locations and
copy only the selected inputs into a new, explicit build context.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

RECEIPT = '.longreach-android-context.json'
ROOTS = ('docker', 'scripts', 'patches', 'cmake', 'tests', 'licenses', '.dockerignore')
ABIS = ('armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64')


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def plan(repo, major, abi):
    raw = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others',
                                   '--exclude-standard', '--', *ROOTS], cwd=repo)
    paths = sorted(set(os.fsdecode(p) for p in raw.split(b'\0') if p))
    files = {}
    for relative in paths:
        source = repo / relative
        if not source.exists():
            continue  # Tracked deletions are absent from ordinary contexts too.
        if not source.is_file() or not source.resolve().is_relative_to(repo):
            raise ValueError('Source must be a regular file inside the checkout: ' + relative)
        files[relative] = dict(sha256=sha(source), kind='source')

    def lock(name):
        return json.loads((repo / 'scripts/fetch/locks' / name).read_text(encoding='utf-8-sig'))

    def add(directory, item):
        name = item['file']
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError('Invalid pinned input filename')
        relative = directory + '/' + name
        value = dict(sha256=item['sha256'], kind='archive')
        if relative in files and files[relative] != value:
            raise ValueError('Conflicting pinned input: ' + relative)
        files[relative] = value

    api21 = lock('qt6-android-api21-inputs.json')
    vm21 = re.compile(r'^(?:tools_r.*-windows\.zip|emulator-windows.*\.zip|(?:armeabi-v7a|arm64-v8a|x86|x86_64)-21_r\d+\.zip)$')
    if major == 4:
        qt4 = lock('qt4-android-api21-inputs.json')
        platform_name = qt4['platform_lock_by_abi'].get(abi)
        if not platform_name:
            raise ValueError('Qt4 API10/API21 does not support ABI: ' + abi)
        directory = 'downloads/android-gingerbread' if abi == 'x86' else 'downloads/android-lollipop'
        test_inputs = {'android-2.3.3_r02-linux.zip', 'kernel-qemu-armv7',
                       'tools_r24.4.1-windows.zip', 'x86-10_r05.zip'}
        for item in lock(platform_name)['sources']:
            if item.get('abis') and abi not in item['abis']:
                continue
            if item['file'] not in test_inputs and not vm21.fullmatch(item['file']):
                add(directory, item)
        for item in qt4['shared_sources']:
            add('downloads', item)
        return dict(sorted(files.items()))

    if major == 6 or abi in ('arm64-v8a', 'x86_64'):
        for item in api21['sources']:
            if not vm21.fullmatch(item['file']):
                add('downloads/android-lollipop', item)
    if major == 6:
        shared = api21['shared_sources']
    else:
        api10 = lock('qt5-android-api10-inputs.json')
        test_inputs = {'android-2.3.3_r02-linux.zip', 'kernel-qemu-armv7',
                       'tools_r24.4.1-windows.zip', 'x86-10_r05.zip'}
        for item in api10['sources']:
            if abi in ('arm64-v8a', 'x86_64') and item['file'] != 'android-35.jar':
                continue
            if item.get('abis') and abi not in item['abis']:
                continue
            if item['file'] not in test_inputs:
                add('downloads/android-gingerbread', item)
        if abi in ('armeabi-v7a', 'x86'):
            forward = [item for item in api21['sources'] if item['file'] == 'android-ndk-r27-linux.zip']
            if len(forward) != 1:
                raise ValueError('Expected one pinned API21 forward symbol input')
            add('downloads/android-lollipop', forward[0])
        shared = api10['shared_sources']
    for item in shared:
        add('downloads', item)
    return dict(sorted(files.items()))


def regular_tree(directory):
    paths = set()
    for root, dirs, names in os.walk(directory, followlinks=False):
        for name in dirs + names:
            path = Path(root) / name
            mode = path.lstat()
            if stat.S_ISLNK(mode.st_mode) or getattr(mode, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Materialized context contains a link: ' + str(path))
        paths.update((Path(root) / name).relative_to(directory).as_posix() for name in names)
    return paths


def verify(repo, directory, major, abi):
    receipt = json.loads((directory / RECEIPT).read_text())
    expected = plan(repo, major, abi)
    if receipt.get('schema_version') != 1 or receipt['qt_major'] != major or receipt['abi'] != abi or receipt['files'] != expected:
        raise ValueError('Build context no longer matches the checkout and selected input locks')
    if regular_tree(directory) != set(expected) | {RECEIPT}:
        raise ValueError('Build context membership changed')
    for relative, value in expected.items():
        if sha(directory / relative) != value['sha256']:
            raise ValueError('Build context file changed: ' + relative)
    return receipt


def create(repo, directory, major, abi):
    if repo.is_relative_to(directory) or any(directory.is_relative_to(repo / root) for root in ROOTS):
        raise ValueError('Choose a new context outside the checkout source directories')
    files = plan(repo, major, abi)
    directory.mkdir(parents=True, exist_ok=False)
    for relative, value in files.items():
        source, target = repo / relative, directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # copyfile follows a source junction/symlink, creating regular bytes.
        shutil.copyfile(source, target)
        shutil.copymode(source, target)
        if sha(target) != value['sha256']:
            raise ValueError('Source changed or pinned archive differs: ' + relative)
    receipt = dict(schema_version=1, qt_major=major, abi=abi, files=files)
    (directory / RECEIPT).write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    return verify(repo, directory, major, abi)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('create', 'verify'))
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--qt-major', choices=(4, 5, 6), type=int, required=True)
    parser.add_argument('--abi', choices=ABIS, required=True)
    args = parser.parse_args()
    receipt = (create if args.mode == 'create' else verify)(
        args.repo.resolve(), args.directory.resolve(), args.qt_major, args.abi)
    print(json.dumps(dict(context=str(args.directory.resolve()), files=len(receipt['files']),
                          archives=sum(v['kind'] == 'archive' for v in receipt['files'].values()))))


if __name__ == '__main__':
    main()
