#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Launch one operator-supplied build sequence on an already empty Docker engine."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[2]
RUN = 'LONGREACH_FRESH_RUN'


def stage_salt(requested=''):
    run = os.environ.get(RUN, '')
    if run and (not re.fullmatch('[a-f0-9]{32}', run) or requested not in ('', run)):
        raise ValueError('Inconsistent fresh run namespace')
    return run or requested


def resource_flags(cpu, memory):
    if not 1 <= cpu <= 32 or not 1 <= memory <= 128:
        raise ValueError('Invalid coordinated job limits')
    return [f'--resource=cpu-quota={cpu * 100000}', f'--resource=memory={memory}g',
            f'--resource=memory-swap={memory}g']


def build_flags():
    salt = stage_salt()
    flags = ['--build-arg=BUILDKIT_CACHE_MOUNT_NS=' + salt] if salt else []
    if salt and os.environ.get('LONGREACH_BUILDS_COORDINATED') == '1' and 'LONGREACH_JOB_CPUS' in os.environ:
        flags += resource_flags(int(os.environ['LONGREACH_JOB_CPUS']), int(os.environ['LONGREACH_JOB_MEMORY_GB']))
    return flags


def environment(context, parent):
    inherited = ('DOCKER_HOST', 'BUILDKIT_HOST', 'DOCKER_BUILD_FLAGS', RUN, 'MAKEFLAGS', 'MFLAGS',
                 'IOS_CACHE_SALT', 'IOS4_CACHE_SALT', 'IOS_LEGACY_CACHE_SALT')
    if not context.strip() or any(parent.get(k) for k in inherited):
        raise ValueError('Select a context and start outside another build, without inherited overrides')
    run = uuid.uuid4().hex
    return dict(parent, DOCKER_CONTEXT=context, BUILDX_BUILDER=context, DOCKER_BUILDKIT='1',
                LONGREACH_FRESH_RUN=run, IOS_CACHE_SALT=run, IOS4_CACHE_SALT=run, IOS_LEGACY_CACHE_SALT=run)


def check_engine(env):
    def output(*args):
        return subprocess.check_output(['docker', *args], env=env, text=True).strip()

    builder = output('buildx', 'inspect', env['DOCKER_CONTEXT'])
    if not re.search(r'^Driver:\s+docker\s*$', builder, re.M):
        raise ValueError('A context-backed Docker builder is required')
    engine = output('info', '--format', '{{.ID}}')
    if not engine or engine == '<no value>':
        raise ValueError('Unable to identify the Docker engine')
    usage = output('system', 'df')
    for kind in ('Images', 'Containers', 'Local Volumes', 'Build Cache'):
        rows = re.findall(r'^' + kind + r'[ \t]+(\d+)\b', usage, re.M)
        if rows != ['0']:
            raise ValueError(f'Expected an empty engine, check {kind}')
    return engine


def launch(context, command):
    env = environment(context, os.environ)
    identity = runpy.run_path(str(ROOT / 'scripts/build/source_identity.py'))['source_identity']
    source = identity(ROOT)
    if source['dirty'] is not False:
        raise ValueError('Fresh runs require a clean checkout with a known commit')
    for path in (ROOT / 'build', ROOT / 'artifacts'):
        if path.is_symlink() or (path.exists() and (path.resolve() != path or any(path.iterdir()))):
            raise ValueError(f'Fresh runs require empty local output roots: {path}')
    engine = check_engine(env)
    receipt = ROOT / 'build/fresh-run.json'
    receipt.parent.mkdir(exist_ok=True)
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump(dict(engine=engine, context=context, source=source, namespace=env[RUN],
                       initial_engine_empty=True), stream, indent=2)
    print(f"Fresh run {env[RUN]} on {engine}", flush=True)
    status = subprocess.run(command, env=env, cwd=ROOT).returncode
    if identity(ROOT) != source:
        raise ValueError('Checkout changed during fresh run')
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if len(args.command) < 2 or args.command[0] != '--':
        parser.error('Supply -- followed by a build command and its arguments')
    try:
        return launch(args.context, args.command[1:])
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
