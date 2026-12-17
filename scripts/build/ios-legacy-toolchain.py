#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Combine the patched legacy compiler/cctools with matching Qt6 Linux host tools."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import runpy
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[2]

def build_plan(args):
    ready = args.ready_host_image is not None
    host = args.ready_host_image if ready else args.host_image
    if ready and args.image in [args.legacy_image, host]:
        raise ValueError('Ready-host composition requires a distinct output --image tag')
    dockerfile = ROOT / 'docker/qt6/ios-legacy' / ('Dockerfile.ready' if ready else 'Dockerfile')
    arguments = [('COMPILER_IMAGE', args.legacy_image), ('READY_HOST_IMAGE', host)] if ready else [
        ('LEGACY_IMAGE', args.legacy_image), ('HOST_IMAGE', host)]
    return {'host_image': host, 'dockerfile': dockerfile, 'arguments': arguments,
            'network': 'none' if ready else 'default',
            'context': dockerfile.parent if ready else ROOT,
            'composition': 'ready-host-offline' if ready else 'legacy-host'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-image', default='qt4-ios-i386-llvm21:toolchain')
    host_source = parser.add_mutually_exclusive_group()
    host_source.add_argument('--host-image', default='qt6-macos-amd64-llvm21:latest')
    host_source.add_argument('--ready-host-image', help='Reuse an existing matching Qt6 host-tool/loader image offline; requires a distinct --image tag')
    parser.add_argument('--image', default='qt6-ios-i386-llvm21:toolchain')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/ios-legacy/toolchain')
    args = parser.parse_args()
    fresh = runpy.run_path(str(ROOT / 'scripts/build/fresh_run.py'))
    if fresh['stage_salt']() and args.ready_host_image:
        parser.error('Fresh builds require the normal compiler and host-tool composition')
    try:
        plan = build_plan(args)
    except ValueError as error:
        parser.error(str(error))
    spec = importlib.util.spec_from_file_location('ensure_image', ROOT / 'scripts/build/ensure-image.py')
    ensure = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ensure)
    def identity(name):
        return subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}', name], text=True).strip()
    with ensure.held(ensure.BUILD_LOCK, wait=False, busy=ensure.ONE_BUILD):
        inputs = {name: identity(name) for name in [args.legacy_image, plan['host_image']]}
        dockerfile = plan['dockerfile']
        dockerfile_sha = hashlib.sha256(dockerfile.read_bytes()).hexdigest()
        destination = args.output.resolve() / uuid.uuid4().hex[:12]
        destination.mkdir(parents=True)
        command = ['docker', 'build', *fresh['build_flags'](), '--network', plan['network']]
        for name, value in plan['arguments']:
            command += ['--build-arg', name + '=' + value]
        command += ['-f', str(dockerfile), '-t', args.image, str(plan['context'])]
        with (destination / 'build.log').open('x') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise SystemExit('Toolchain failed; log retained: ' + str(destination))
        if inputs != {name: identity(name) for name in inputs}:
            raise RuntimeError('Base image changed during build')
        if hashlib.sha256(dockerfile.read_bytes()).hexdigest() != dockerfile_sha:
            raise RuntimeError('Dockerfile changed during build')
        record = {'cache_salt': fresh['stage_salt'](), 'composition': plan['composition'], 'network': plan['network'], 'base_images': inputs, 'dockerfile_sha256': dockerfile_sha, 'image_id': identity(args.image)}
        (destination / 'inputs.json').write_text(json.dumps(record, indent=2) + '\n')
        print('Toolchain ready:', record['image_id'], '; provenance:', destination)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
