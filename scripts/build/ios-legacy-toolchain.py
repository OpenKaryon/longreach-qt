#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Combine the patched i386 compiler/cctools with matching Qt6 Linux host tools."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[2]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-image', default='qt4-ios-i386-llvm21:toolchain')
    parser.add_argument('--host-image', default='qt6-macos-amd64-llvm21:latest')
    parser.add_argument('--image', default='qt6-ios-i386-llvm21:toolchain')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/ios-legacy/toolchain')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('ensure_image', ROOT / 'scripts/build/ensure-image.py')
    ensure = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ensure)
    def identity(name):
        return subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}', name], text=True).strip()
    with ensure.held(ensure.BUILD_LOCK, wait=False, busy=ensure.ONE_BUILD):
        inputs = {name: identity(name) for name in [args.legacy_image, args.host_image]}
        dockerfile = ROOT / 'docker/qt6/ios-legacy/Dockerfile'
        dockerfile_sha = hashlib.sha256(dockerfile.read_bytes()).hexdigest()
        destination = args.output.resolve() / uuid.uuid4().hex[:12]
        destination.mkdir(parents=True)
        command = ['docker', 'build', '--network', 'default', '--build-arg', 'LEGACY_IMAGE=' + args.legacy_image,
                   '--build-arg', 'HOST_IMAGE=' + args.host_image, '-f', str(dockerfile), '-t', args.image, str(ROOT)]
        with (destination / 'build.log').open('x') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise SystemExit('Toolchain failed; log retained: ' + str(destination))
        assert inputs == {name: identity(name) for name in inputs}, 'Base image changed during build'
        assert hashlib.sha256(dockerfile.read_bytes()).hexdigest() == dockerfile_sha
        record = {'base_images': inputs, 'dockerfile_sha256': dockerfile_sha, 'image_id': identity(args.image)}
        (destination / 'inputs.json').write_text(json.dumps(record, indent=2) + '\n')
        print('Toolchain ready:', record['image_id'], '; provenance:', destination)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
