#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Verify installed legacy SDK and original/derived provider identities."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

mode, generation = sys.argv[1:]
def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()

work = Path('/work')
inputs = json.loads((work / 'sdk-inputs.json').read_text())
assert inputs == json.loads(Path('/inputs/build-inputs.json').read_text())
roots = [work / (generation + '-sdk'), work / 'tls', work / 'bin', work / 'legacy.cmake',
         Path('/build/runtime'), Path('/build/sdk'), Path('/build/sdk-original'), Path('/build/host')]
roots += [Path('/build/compat-headers'), Path('/build/licenses')]
if generation == 'qt5':
    roots.append(work / 'qt5-host')
else:
    roots += [work / 'sdk', work / 'sdk-original']
files = {}
for root in roots:
    for path in sorted(root.rglob('*')) if root.is_dir() else [root]:
        if path.is_file():
            files[str(path)] = sha(path)
assert any('/lib/libQt' in name and name.endswith('.a') for name in files)
providers = json.loads((work / 'providers-before-build.json').read_text())
assert all(files.get(name) == digest for name, digest in providers.items()), 'Original/derived providers changed'
record = {'inputs': inputs, 'compiler_sha256': sha(Path('/opt/llvm-21/bin/clang')),
          'installed_and_provider_files': files}
if inputs.get('imageformats'):
    assert inputs['imageformats'] == {'tiff': 'bundled', 'webp': 'bundled'}
    imageformats = runpy.run_path(str(Path(__file__).parents[1] / 'ios-imageformats.py'))
    record['imageformats'] = imageformats['collect'](work / (generation + '-sdk'),
        work / 'build-qtimageformats', generation, inputs['architecture'], work / 'sources/qtimageformats')
if inputs.get('target_platform') == 'device':
    resolution = json.loads(Path('/build/sdk-provider-resolution.json').read_text())
    assert resolution['target_platform'] == 'device' and not resolution['original_sdk_modified']
    assert not list(Path('/build/host').rglob('*')), 'Device profile must not contain Snow host providers'
    sdk_name = 'iPhoneOS' + inputs['sdk_version'] + '.sdk'
    provider_links = {}
    for base in [Path('/build/sdk-original') / sdk_name, Path('/build/sdk') / sdk_name]:
        expected = resolution['symlinks']
        actual = {p.relative_to(base).as_posix(): str(p.readlink()) for p in base.rglob('*') if p.is_symlink()}
        assert actual == expected, 'Original device SDK links changed'
        original_files = {p.relative_to(base).as_posix(): sha(p) for p in base.rglob('*') if p.is_file() and not p.is_symlink()}
        assert original_files == resolution['files'], 'Original device SDK file set changed'
        provider_links[str(base)] = actual
    record['original_device_provider_links'] = provider_links
path = work / 'sdk-manifest.json'
if mode == 'write':
    with path.open('x') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')
elif mode == 'verify':
    assert json.loads(path.read_text()) == record, 'Installed SDK/providers changed'
else:
    raise SystemExit('Expected write or verify')
print('Verified legacy installed SDK, runtime and original/derived providers:', len(files))
