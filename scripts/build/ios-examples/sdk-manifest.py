#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind installed modern iOS SDK files to their requested build inputs."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')


mode, generation = sys.argv[1:]
root = Path('/build')
def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()

def ledger(roots):
    paths = {p for source in roots for p in (source.rglob('*') if source.is_dir() else [source]) if p.is_file()}
    return {str(p): sha(p) for p in sorted(paths)}

providers = ledger([root / 'sdk'])
assert providers, 'No original SDK providers'
before = root / 'sdk-providers-before.json'
if mode == 'init':
    if before.exists():
        assert json.loads(before.read_text()) == providers
    else:
        before.write_text(json.dumps(providers, indent=2) + '\n')
else:
    assert json.loads(before.read_text()) == providers, 'SDK providers changed'
    inputs = json.loads((root / 'sdk-inputs.json').read_text())
    roots = [root / (generation + '-sdk'), root / 'bin', root / 'runtime',
             root / ('ios12.cmake' if generation == 'qt5' else 'ios16.cmake')]
    if generation == 'qt5':
        roots.append(root / 'qt5-host')
    files = ledger(roots)
    core_names = {'libQt' + generation[-1] + 'Core.a', 'QtCore'}
    assert any(Path(name).name in core_names for name in files), 'No installed QtCore library'
    record = {'inputs': inputs, 'compiler_sha256': sha(Path('/opt/llvm-21/bin/clang')),
              "installed_files": files, "sdk_providers": providers}
    if inputs.get("imageformats"):
        assert inputs["imageformats"] == {"tiff": "bundled", "webp": "bundled"}
        imageformats = runpy.run_path(str(Path(__file__).parents[1] / "ios-imageformats.py"))
        record["imageformats"] = imageformats["collect"](root / (generation + "-sdk"),
            root / (generation + "-qtimageformats"), generation, "x86_64",
            root / (generation + "-modules") / "qtimageformats")
    path = root / "sdk-manifest.json"
    if mode == 'write':
        with path.open('x') as stream:
            json.dump(record, stream, indent=2)
            stream.write('\n')
    elif mode == 'verify':
        assert json.loads(path.read_text()) == record, 'Installed SDK changed'
    else:
        raise SystemExit('Expected init, write or verify')
print('Modern iOS SDK/provider manifest:', mode)
