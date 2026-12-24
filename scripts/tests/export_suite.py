#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Stage a desktop suite, validate its payload and preserve previous exports."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import uuid

import write_manifest


def expected(image, profile):
    lines = (write_manifest.ROOT / 'tests/expected-apps.txt').read_text(encoding='utf-8').splitlines()
    apps = {name.strip() for name in lines if name.strip() and not name.startswith('#')}
    if profile == 'lgpl-friendly' and image.startswith(('qt5-linux-', 'qt6-linux-')):
        apps.remove('gl-heavy-gallery')
    return apps


def regular(path):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f'expected a nonempty file: {path}')
    return path


def payload(root, image, profile):
    apps = expected(image, profile)
    files = []
    if image in ('qt4-macos-ppc-llvm21', 'qt4-macos-i386-llvm21'):
        # Finder launch requires the original bundle hierarchy and mode bits.
        if image == 'qt4-macos-ppc-llvm21':
            suite = 'qt4-jaguar-ppc-examples.tar.gz'
            extras = ['qt-selftest-jaguar-strict', 'qtcore-probe', 'qtgui-probe', 'qt-libraries.txt']
        else:
            suite = 'qt4-tiger-i386-examples.tar.gz'
            extras = ['qt4-tiger-i386-strict.tar.gz', 'macho-audit.json', 'macho-audit-strict.json', 'README.txt']
            extras.extend(p.name for p in root.iterdir() if 'LICENSE' in p.name or 'EXCEPTION' in p.name)
        for name in (suite, *extras):
            files.append(regular(root / name))
            if name.endswith('.tar.gz'):
                wanted = apps if name == suite else {'qt-selftest'}
                with tarfile.open(root / name, 'r:gz') as archive:
                    members = [PurePosixPath(m.name) for m in archive if m.isfile() and m.size]
                binaries = [p for p in members if p.parent.name == 'MacOS']
                if sorted(map(str, binaries)) != sorted(f'{a}.app/Contents/MacOS/{a}' for a in wanted):
                    raise ValueError(f'wrong application set in {name}')
        return files

    folder = root / 'bin' if (root / 'bin').is_dir() else root
    if folder.is_symlink():
        raise ValueError(f'expected a fresh suite directory: {folder}')
    if image.startswith('qt4-linux-'):
        apps.add('qt-selftest-cxx23')
        files.append(regular(root / 'elf-audit.json'))
    if image.startswith('qt4-win-'):
        apps.update(('qt-selftest-cxx23', 'cxx23-probe'))
    for name in sorted(apps):
        if '-macos-' in image and (folder / (name + '.app')).is_dir():
            bundle = folder / (name + '.app')
            regular(bundle / 'Contents/MacOS' / name)
            if bundle.is_symlink() or any(p.is_symlink() for p in bundle.rglob('*')):
                raise ValueError(f'unexpected link in {bundle}')
            files.extend(sorted(p for p in bundle.rglob('*') if p.is_file()))
        else:
            files.append(regular(folder / (name + '.exe' if '-win-' in image else name)))
    return files


def inventory(root, files):
    return [{'path': p.relative_to(root).as_posix(), 'size': p.stat().st_size,
             'sha256': write_manifest.sha256_file(p)} for p in files]


def publish(stage, destination):
    # Both renames stay on one filesystem. Preserve old reports and diagnostics.
    backup = destination.with_name(destination.name + '.previous-' + uuid.uuid4().hex)
    if destination.is_symlink() or getattr(destination, 'is_junction', lambda: False)():
        raise ValueError(f'cannot rotate a linked destination: {destination}')
    if destination.exists():
        if not destination.is_dir():
            raise ValueError(f'not a directory: {destination}')
        destination.rename(backup)
        print(f'previous export preserved in {backup}')
    try:
        stage.rename(destination)
    except OSError:
        if backup.exists() and not destination.exists():
            backup.rename(destination)
        raise


def pin_commands(image, commands):
    """Use the IDs we inspected, even if a tag is retargeted during the copy."""
    images = {image: write_manifest.inspect_image(image)}
    sdk_id = images[image]['image_id']
    if os.environ.get('LONGREACH_EXPORT_BASE', sdk_id) != sdk_id:
        raise ValueError('SDK tag changed since the examples stage began')
    # Qt 6 compiles its desktop examples inside the export container.
    limits = []
    if os.environ.get('LONGREACH_FRESH_RUN') and os.environ.get('LONGREACH_BUILDS_COORDINATED') == '1' \
            and 'LONGREACH_JOB_CPUS' in os.environ:
        cpu = int(os.environ['LONGREACH_JOB_CPUS'])
        memory = int(os.environ['LONGREACH_JOB_MEMORY_GB'])
        if not 1 <= cpu <= 32 or not 1 <= memory <= 128:
            raise ValueError('Invalid export job limits')
        limits = ['--cpus', str(cpu), '--memory', f'{memory}g']
    pinned = []
    for command in commands:
        if command[:2] != ['docker', 'run'] or not any('@EXPORT@:' in word for word in command):
            raise ValueError('expected a docker run export mount')
        i = 2
        while i < len(command) and command[i].startswith('-'):
            if command[i] in ('-v', '--network'):
                i += 2
            elif command[i] == '--rm':
                i += 1
            else:
                raise ValueError(f'unrecognized export flag: {command[i]}')
        tag = command[i]
        if tag not in images:
            images[tag] = write_manifest.inspect_image(tag)
            if images[tag]['sdk_base'] not in (None, sdk_id):
                raise ValueError(f'{tag}: examples use a different SDK')
        pinned.append(command[:2] + limits + command[2:i] + [images[tag]['image_id']] + command[i+1:])
    return images, pinned


def export(destination, args, commands):
    image = args[args.index('--image') + 1]
    profile = args[args.index('--license-profile') + 1]
    source = write_manifest.source_identity(write_manifest.ROOT)
    images, pinned = pin_commands(image, commands)
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=destination.name + '.partial-', dir=destination.parent)).resolve()
    for command in pinned:
        subprocess.run([word.replace('@EXPORT@:', stage.as_posix() + ':') for word in command], check=True)
    folder = stage / 'bin' if (stage / 'bin').is_dir() else stage
    files = payload(stage, image, profile)
    if image not in ('qt4-macos-i386-llvm21', 'qt4-macos-ppc-llvm21'):
        unexpected = {p.name for p in folder.iterdir() if p.is_file() and p.suffix in ('', '.exe')}
        unexpected -= {p.name for p in files if p.parent == folder}
        if unexpected:
            raise ValueError(f'unexpected executables: {sorted(unexpected)}')
    manifest_args = [*args, '--out', str(folder), '--manifest-name', str(stage / 'manifest.json')]
    write_manifest.main(manifest_args, artifact_path=destination / folder.relative_to(stage),
                        files=inventory(stage, files), images=images, source=source)
    for tag, identity in images.items():
        if write_manifest.inspect_image(tag) != identity:
            raise ValueError(f'{tag}: image changed during export')
    publish(stage, destination)


def package(root):
    raw = (root / 'manifest.json').read_bytes()
    manifest = json.loads(raw)
    files = payload(root, manifest['image'], manifest['licensing']['profile'])
    recorded = manifest['artifact']['files']
    if inventory(root, files) != recorded:
        raise ValueError('suite does not match the export manifest')
    archive = root.with_name(root.name + '.tar.gz')
    temp = archive.with_name(archive.name + '.partial-' + uuid.uuid4().hex)
    with tarfile.open(temp, 'x:gz') as tar:
        for path, entry in zip(files, recorded):
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f'file changed during packaging: {path}')
            info = tar.gettarinfo(str(path), arcname=entry['path'])
            if not info.isfile():
                raise ValueError(f'expected regular file: {path}')
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(data))
        info = tarfile.TarInfo('manifest.json')
        info.size = len(raw)
        tar.addfile(info, io.BytesIO(raw))
    checksum = write_manifest.sha256_file(temp)
    digest = temp.with_name(temp.name + '.sha256')
    digest.write_bytes(f'{checksum}  {archive.name}\n'.encode())
    temp.replace(archive)
    digest.replace(archive.with_name(archive.name + '.sha256'))


def main(args):
    if len(args) == 2 and args[0] == '--package':
        package(Path(args[1]))
        return
    groups = [[]]
    for arg in args:
        if arg == '--':
            groups.append([])
        else:
            groups[-1].append(arg)
    if len(groups) < 2:
        raise ValueError('expected export directory, manifest options and -- docker run ...')
    export(Path(groups[0][0]), groups[0][1:], groups[1:])


if __name__ == '__main__':
    main(sys.argv[1:])
