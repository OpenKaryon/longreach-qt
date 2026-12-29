#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Produce a target 24 sibling of an intact target 21 example generation."""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import zipfile

from android_targets import ANDROID_TARGETS

BUILD = Path(__file__).resolve().parent
REPO = BUILD.parents[1]
TARGETS = {k: v for k, v in ANDROID_TARGETS.items() if v.dual_apk}


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


qt4 = load('qt4_release_manifest', BUILD / 'qt4-android/artifact-manifest.py')
common = qt4.common


def inputs(root, target):
    if target.qt == 4:
        return qt4.check_examples(root, target.abi)
    return common.check_examples(root, target.qt, target.abi)


def copy_inputs(root, destination, examples):
    # Copy only the files verified by check_examples. Never clone APKs, keys,
    # environment snapshots, guest disks, receipts from a run or lock files.
    destination.mkdir()
    for name in [*examples['files'], 'examples-manifest.json', 'sdk-image-id.txt',
                 'examples-sdk-image-id.txt']:
        source = root / name
        out = destination / name
        if not source.resolve(strict=True).is_relative_to(root) or not out.resolve().is_relative_to(destination):
            raise ValueError(f'Unexpected example path: {name}')
        out.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, out.open('xb') as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)


def native_files(apk, abi):
    result = {}
    with zipfile.ZipFile(apk) as archive:
        for item in archive.infolist():
            name = item.filename
            if not name.endswith('.so'):
                continue
            if name in result or name.split('/') != ['lib', abi, Path(name).name]:
                raise ValueError(f'Unexpected or duplicate library: {name}')
            with archive.open(item) as stream:
                digest = hashlib.sha256()
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
                result[name] = digest.hexdigest()
    if not result:
        raise ValueError(f'No native code in {apk}')
    return result


def inspect(root, target, sdk, level):
    examples = inputs(root, target)
    if target.qt == 4:
        files = {p['apk']: p['sha256'] for p in qt4.check_apks(root, target.abi)}
    else:
        files = common.check_apks(root, target.qt, target.abi)['files']
    manifest = common.read_json(root / 'apk-manifest.json')
    expected = dict(min_sdk=21, target_sdk=level)
    if manifest.get('apk_sdk') != expected or common.apk_sdk_levels(root, sdk, files) != expected:
        raise ValueError(f'Expected min 21 / target {level}')
    if not manifest.get('signing_inputs') or not manifest.get('packaging_inputs'):
        raise ValueError('Missing package inputs')
    return dict(apk_sdk=expected, files=files, generation=examples['generation'],
                sdk_image_id=examples['sdk_image_id'], apk_manifest_sha256=common.digest(root / 'apk-manifest.json'),
                examples_manifest_sha256=common.digest(root / 'examples-manifest.json'),
                signing_inputs=manifest['signing_inputs']), manifest['packaging_inputs']


def compare(primary, sibling, target, sdk):
    first, tools = inspect(primary, target, sdk, 21)
    second, other = inspect(sibling, target, sdk, 24)
    if tools != other or any(first[k] != second[k] for k in ('generation', 'sdk_image_id', 'examples_manifest_sha256')):
        raise ValueError('Different tools, example generation or SDK')
    if first['files'].keys() != second['files'].keys():
        raise ValueError('Different APK sets')
    libraries = {}
    for name in first['files']:
        libraries[name] = native_files(primary / name, target.abi)
        if libraries[name] != native_files(sibling / name, target.abi):
            raise ValueError(f'Native bytes differ: {name}')
    return dict(schema_version=1, qt_major=target.qt, abi=target.abi, target21=first, target24=second,
                libraries=libraries, same_signing_inputs=first['signing_inputs'] == second['signing_inputs'])


def sibling_of(root):
    return root.with_name(root.name + '-target24')


def require_fresh(root):
    sibling = sibling_of(root)
    if sibling.exists() or sibling.is_symlink():
        raise ValueError(f'Preserving existing alternate output: {sibling}')


def package(root, target, sdk, powershell):
    sibling = sibling_of(root)
    with common.artifact_lease(root):
        require_fresh(root)
        inspect(root, target, sdk, 21)
        # Keep failed attempts for diagnosis without reserving the final name.
        stage = sibling.with_name(sibling.name + '.partial-' + uuid.uuid4().hex[:12])
        print(f'Packaging in {stage}', flush=True)
        copy_inputs(root, stage, inputs(root, target))
        subprocess.run([powershell, '-NoProfile', '-File', str(BUILD / f'qt{target.qt}-android.ps1'),
                        '-Mode', 'package', '-Abi', target.abi, '-OutputDirectory', str(stage),
                        '-AndroidSdk', str(sdk), '-TargetSdk24'], cwd=REPO, check=True)
        with common.artifact_lease(stage):
            result = compare(root, stage, target, sdk)
            common.write_json(stage / 'apk-pair.json', result)
        require_fresh(root)
        stage.rename(sibling)
        return result


def verify(root, target, sdk):
    sibling = sibling_of(root)
    recorded = common.read_json(sibling / 'apk-pair.json')
    if compare(root, sibling, target, sdk) != recorded:
        raise ValueError('Stale or changed APK pair')
    return recorded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True, choices=sorted(TARGETS))
    parser.add_argument('--root', default='')
    parser.add_argument('--android-sdk', default='')
    parser.add_argument('--powershell', default='pwsh')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--preflight', action='store_true', help='Check output before compiling examples')
    args = parser.parse_args()
    target = TARGETS[args.target]
    sdk = args.android_sdk or os.environ.get('ANDROID_HOME')
    if not sdk:
        parser.error('Set ANDROID_HOME or pass --android-sdk')
    sdk = Path(sdk).resolve(strict=True)
    root = Path(args.root or REPO / target.artifacts).resolve(strict=not args.preflight)
    if args.preflight:
        require_fresh(root)
        return
    if args.check:
        with common.artifact_lease(root), common.artifact_lease(sibling_of(root)):
            result = verify(root, target, sdk)
    else:
        result = package(root, target, sdk, args.powershell)
    print(f"{len(result['libraries'])} verified APK pairs: {sibling_of(root)}")


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        sys.exit(f'Android package pair failed: {exc}')
