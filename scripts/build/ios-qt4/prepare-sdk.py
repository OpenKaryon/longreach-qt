#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Resolve only original Apple host aliases in a separate derived link sysroot."""
from pathlib import Path
import hashlib, json, os, plistlib, shutil

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')


version = os.environ.get('IOS_SDK_VERSION', '4.3')
platform = os.environ.get('IOS_TARGET_PLATFORM', 'simulator')
assert platform in ['simulator', 'device']
assert version in (['3.2', '4.0', '4.3', '5.0'] if platform == 'device' else ['3.2', '4.0', '4.3'])
sdk = Path('/build/sdk') / (('iPhoneOS' if platform == 'device' else 'iPhoneSimulator') + version + '.sdk')
original = Path('/build/sdk-original') / sdk.name
if platform == 'device':
    settings = plistlib.loads((original / 'SDKSettings.plist').read_bytes())
    assert settings['Version'] == version and settings['CanonicalName'] == 'iphoneos' + version
    files, links = {}, {}
    for path in original.rglob('*'):
        relative = path.relative_to(original).as_posix()
        copy = sdk / relative
        if path.is_symlink():
            assert copy.is_symlink() and os.readlink(path) == os.readlink(copy)
            links[relative] = os.readlink(path)
        elif path.is_file():
            assert hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(copy.read_bytes()).digest()
            files[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    Path('/build/sdk-provider-resolution.json').write_text(json.dumps({
        'description': 'Original device SDK only; no Snow host providers or alias rewriting',
        'target_platform': platform, 'SDK_version': version,
        'original_sdk_modified': False, 'files': files, 'symlinks': links}, indent=2) + '\n')
    raise SystemExit(0)
host = Path('/build/host')
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
report = json.loads(Path('/inputs/snow-host-inputs.json').read_text())
for entry in report['files']:
    provider = host / entry['path'].lstrip('/')
    assert sha(provider) == entry['sha256'], entry['path']
    destination = sdk / entry['path'].lstrip('/')
    if not destination.exists() and not destination.is_symlink():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(provider, destination)

optional = ('System/Library/Frameworks/JavaVM.framework/Versions/1.3.1/Libraries/libappshell.dylib',
            '/System/Library/PrivateFrameworks/JavaApplicationLauncher.framework/JavaApplicationLauncher')
resolved, unused = [], []
for path in list(sdk.rglob('*')):
    if not path.is_symlink() or not path.readlink().is_absolute():
        continue
    target = path.readlink().as_posix()
    provider = host / target.lstrip('/')
    relative = path.relative_to(sdk).as_posix()
    if not provider.is_file():
        assert (relative, target) == optional, (relative, target)
        unused.append({'path': relative, 'target': target})
        continue
    path.unlink()
    shutil.copyfile(provider, path)
    resolved.append({'path': relative, 'host_path': target, 'sha256': sha(provider)})

# Never rewrite SDK-owned files or forge SDKSettings/SystemVersion metadata.
for path in original.rglob('*'):
    if path.is_file() and not path.is_symlink():
        assert sha(path) == sha(sdk / path.relative_to(original)), path
settings = plistlib.loads((original / 'SDKSettings.plist').read_bytes())
runtime = plistlib.loads((original / 'System/Library/CoreServices/SystemVersion.plist').read_bytes())
assert settings['Version'] == runtime['ProductVersion'] == version
assert settings['CanonicalName'] == 'iphonesimulator' + version
Path('/build/sdk-provider-resolution.json').write_text(json.dumps({
    'description': 'Separate derived sysroot; only original recorded Snow host providers resolve external aliases',
    'SDK_version': version, 'runtime_build': runtime['ProductBuildVersion'],
    'resolutions': resolved, 'preserved_unused_aliases': unused,
    'original_sdk_modified': False}, indent=2) + '\n')
