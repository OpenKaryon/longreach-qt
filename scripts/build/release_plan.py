# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Resource reservations and dependency graph for a fresh release build."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time

from android_targets import ANDROID_TARGETS
from desktop_targets import TARGETS
from fresh_run import resource_flags
from release_matrix import profiles

COMPILER = 'qt6-llvm-compiler'
HOST = 'qt6-host'
LINUX = 'qt6-linux-amd64'
IOS4 = 'qt4-ios-toolchain'
IOS6 = 'qt6-ios-toolchain'
SUPPORT = {COMPILER, HOST, IOS4, IOS6}


@dataclass(frozen=True)
class Limits:
    cpu: int
    memory: int

    def flags(self):
        return resource_flags(self.cpu, self.memory)


@dataclass
class Task:
    family: str
    limits: Limits
    needs: tuple
    steps: list


DEFAULTS = {
    'cpu_budget': (18, 'total reserved compiler jobs'),
    'memory_gb': (28, 'total Docker build budget in GiB'),
    'desktop_memory_gb': (9, 'GiB per desktop recipe'),
    'android_memory_gb': (8, 'GiB per Android recipe'),
    'ios_memory_gb': (10, 'GiB per iOS recipe'),
    'ios_jobs': (4, 'compiler jobs per iOS recipe'),
    'sample_seconds': (10, 'memory polling interval in seconds'),
    'memory_timeout': (600, 'seconds blocked with no active builds'),
}


def options(parser):
    group = parser.add_argument_group('fresh release (Windows, all 41 profiles)')
    group.add_argument('--release', action='store_true', help='include the eight iOS profiles and prerequisites')
    group.add_argument('--plan', action='store_true', help='offline release schedule only, no Docker or file writes')
    group.add_argument('--ios-inputs', type=Path, help='external JSON with original SDK archives and pins')
    for key, (default, help_text) in DEFAULTS.items():
        group.add_argument('--' + key.replace('_', '-'), type=int, help=f'{help_text} (default {default})')


def configure(parser, args):
    args.release = args.release or args.plan
    for key in ('ios_inputs', *DEFAULTS):
        if getattr(args, key) is not None and not args.release:
            parser.error('--' + key.replace('_', '-') + ' requires --release or --plan')
    for key, (default, _) in DEFAULTS.items():
        if getattr(args, key) is None:
            setattr(args, key, default)


def validate(args):
    if (args.only or args.skip or args.list or args.force or args.no_cache or args.sdk_only
            or args.license_profile != 'gpl-enabled'):
        raise ValueError('Release builds require all profiles, examples, fresh inputs and gpl-enabled')
    if not (args.jobs > 0 and args.retries >= 0 and args.start_gap >= 0
            and args.sample_seconds > 0 and args.memory_timeout > 0
            and math.isfinite(args.min_free_gb) and args.min_free_gb > 0):
        raise ValueError('Invalid concurrency, retry, timing or host memory setting')
    limits = {'desktop': Limits(args.make_jobs, args.desktop_memory_gb),
              'android': Limits(args.android_make_jobs, args.android_memory_gb),
              'ios': Limits(args.ios_jobs, args.ios_memory_gb)}
    for family, spec in limits.items():
        minimum = 8 if family == 'ios' else 1
        if not (1 <= spec.cpu <= min(args.cpu_budget, 32)
                and minimum <= spec.memory <= min(args.memory_gb, 128)):
            raise ValueError(f'Invalid {family} limits or one job exceeds the budget')
    return limits


def check_capacity(args):
    result = subprocess.check_output(['docker', 'info', '--format', '{{.NCPU}} {{.MemTotal}}'],
                                     text=True, timeout=30)
    cpu, size = map(int, result.split())
    if cpu < args.cpu_budget or size < (args.memory_gb + 2) * 2**30:
        raise ValueError(f'Docker reports {cpu} CPUs and {size / 2**30:.1f} GiB. '
                         'Reduce budgets and leave at least 2 GiB for Docker')
    return cpu, size / 2**30


def read_inputs(path):
    """Check all private inputs before the first expensive build."""
    data = json.loads(path.read_text(encoding='utf-8-sig'))

    def resolve(value):
        if not isinstance(value, str) or not value:
            raise ValueError('Missing archive path')
        location = (path.parent / value).resolve()
        if not location.is_file() or ',' in str(location):
            raise ValueError(f'Missing or invalid bind path: {location}')
        return location

    def checked(location, pin):
        if not isinstance(pin, str) or not re.fullmatch('[a-fA-F0-9]{64}', pin):
            raise ValueError(f'Invalid SHA256 for {location}')
        digest = hashlib.sha256()
        with location.open('rb') as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(block)
        if digest.hexdigest() != pin.lower():
            raise ValueError(f'SHA256 mismatch: {location}')
        return str(location), pin.lower()

    manifest = resolve(data['host_manifest'])
    host_pin = json.loads(manifest.read_text(encoding='utf-8'))['archive_sha256']
    host, _ = checked(resolve(data['host_archive']), host_pin)
    inputs = {'host': (host, str(manifest))}
    for key in ('simulator-3.2', 'simulator-4.0', 'simulator-4.3', 'simulator-5.0',
                'simulator-17.2', 'device-3.2', 'device-4.0', 'device-5.0'):
        entry = data[key]
        inputs[key] = checked(resolve(entry['path']), entry['sha256'])
    return inputs


def ios_command(row, inputs, limits):
    _, name, _, abi, version, _, script, _ = row
    generation = name.split('-')[0]
    command = [sys.executable, script]
    if generation != 'qt4':
        command.append(generation)
    command += ['--stage', 'all', '--jobs', str(limits.cpu), '--memory-gb', str(limits.memory),
                '--output', 'artifacts/ios/' + name]
    platform = 'device' if abi == 'armv7' else 'simulator'

    def pair(key):
        return inputs[key] if inputs is not None else (f'<{key}>', '<sha256>')

    sdk = platform + '-' + version
    if abi == 'x86_64':
        command += ['--legacy-backports', '--profile', 'full']
    else:
        command += ['--architecture', abi, '--target-platform', platform, '--sdk-version', version]
        if platform == 'simulator':
            host, manifest = pair('host')
            command += ['--host-archive', host, '--host-manifest', manifest]
            if generation == 'qt6':
                archive, pin = pair(sdk)
                command += ['--sdk50', archive, '--sdk50-sha256', pin]
                sdk = 'simulator-4.3'
    archive, pin = pair(sdk)
    return command + ['--sdk-archive', archive, '--sdk-sha256', pin]


def graph(args, steps_for, inputs=None):
    limits = validate(args)
    rows = list(profiles())
    tasks = {}
    ios = limits['ios']
    tasks[IOS4] = Task('ios', ios, ('qt4-macos-i386',),
                       [[sys.executable, 'scripts/build/ios-qt4/run.py', '--stage', 'toolchain',
                         '--jobs', str(ios.cpu), '--memory-gb', str(ios.memory)]])
    tasks[IOS6] = Task('ios', ios, (IOS4, 'qt6-macos-amd64'),
                       [[sys.executable, 'scripts/build/ios-legacy-toolchain.py']])
    for row in rows:
        family, name = row[:2]
        if family != 'ios':
            continue
        needs = (IOS6 if name.startswith('qt6-') else IOS4,)
        if name.startswith('qt5-'):
            # The macOS recipe stages the shared 5.15.19 source archive.
            # Only legacy iOS profiles also need the Qt4 host toolchain.
            needs = ('qt5-macos-amd64',) if row[3] == 'x86_64' else (IOS4, 'qt5-macos-amd64')
        tasks[name] = Task(family, ios, needs, [ios_command(row, inputs, ios)])

    # Prioritize the mobile lanes and their parents. One Android and one iOS
    # recipe may overlap, but never two writers to either family's shared state.
    priority = [COMPILER, HOST, LINUX, 'qt4-macos-i386', 'qt6-macos-amd64', 'qt5-macos-amd64']
    ordered = priority + [r[1] for kind in ('android', 'desktop') for r in rows
                          if r[0] == kind and r[1] not in priority]
    for name in ordered:
        family = 'desktop' if name in TARGETS or name in SUPPORT else 'android'
        spec = limits[family]
        variables = ['LICENSE_PROFILE=gpl-enabled', f'PARALLEL_JOBS={spec.cpu}',
                     f'ANDROID_PARALLEL_JOBS={spec.cpu}', 'DOCKER_BUILD_FLAGS=' + ' '.join(spec.flags())]
        if family == 'android' and ANDROID_TARGETS[name].dual_apk:
            variables.append('ANDROID_PACKAGE_PAIR=1')
        if args.powershell:
            variables.append('POWERSHELL=' + args.powershell)
        needs = ()
        if name in TARGETS and TARGETS[name][1]:
            needs = (HOST,)
        elif name.startswith('qt6-android-'):
            needs = (LINUX,)
            variables.append('ANDROID_HOST_IMAGE=qt6-linux-amd64-llvm21:latest')
        elif name in ('qt6-win-amd64', 'qt6-macos-amd64', 'qt6-linux-arm64'):
            needs = (LINUX,)
        elif family == 'desktop' and name not in SUPPORT:
            needs = (COMPILER,)
        tasks[name] = Task(family, spec, needs, steps_for(name, args.make, variables, name in SUPPORT))
    return tasks


def totals(tasks, active):
    return Limits(sum(tasks[t].limits.cpu for t in active), sum(tasks[t].limits.memory for t in active))


def select(args, tasks, pending, active, passed):
    used = totals(tasks, active)
    busy = {tasks[t].family for t in active}
    # These two recipes both publish qt6-llvm-cross-host.
    shared = {'qt6-macos-amd64', 'qt6-win-amd64'}
    for name in pending:
        task = tasks[name]
        if name in shared and shared.intersection(active):
            continue
        if task.family != 'desktop' and task.family in busy:
            continue
        if (all(p in passed for p in task.needs) and used.cpu + task.limits.cpu <= args.cpu_budget
                and used.memory + task.limits.memory <= args.memory_gb):
            return name
    return None


def preview(args, tasks):
    pending, passed = list(tasks), set()
    print(f'{len(tasks) - len(SUPPORT)} profiles + {len(SUPPORT)} prerequisites, '
          f'{args.jobs} slots, {args.cpu_budget} CPUs, {args.memory_gb} GiB, '
          f'host reserve {args.min_free_gb:g} GiB')
    android = [task for task in tasks.values() if task.family == 'android']
    extra = sum('ANDROID_PACKAGE_PAIR=1' in task.steps[-1] for task in android)
    print(f'Android: {len(android)} SDKs, {len(android) + extra} APK sets including {extra} target 24 variants')
    while pending:
        batch = []
        while len(batch) < args.jobs and (name := select(args, tasks, pending, batch, passed)):
            pending.remove(name)
            batch.append(name)
        if not batch:
            raise ValueError('Unresolvable release dependencies')
        used = totals(tasks, batch)
        print(f'{used.cpu:2} CPUs {used.memory:3} GiB  ' + '  '.join(batch))
        passed.update(batch)


class Monitor:
    """Observe actual host availability separately from planned Docker usage."""
    def __init__(self, args, tasks, log_dir, capacity, say):
        self.args = args
        self.tasks = tasks
        self.path = log_dir / 'memory.jsonl'
        self.capacity = capacity
        self.say = say
        self.blocked = None
        self.low = False

    def sample(self, active, free):
        used = totals(self.tasks, active)
        low = free is None or free < self.args.min_free_gb
        entry = dict(time=time.time(), host_available_gib=free, low=low, active=active,
                     reserved_gib=used.memory, cpu_jobs=used.cpu,
                     docker_gib=self.capacity[1], docker_cpus=self.capacity[0])
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(entry) + '\n')
        if low != self.low:
            self.say(f'Host memory low or unknown ({free} GiB), pausing starts' if low
                     else 'Host memory recovered, resuming starts')
            self.low = low
        if low and not active:
            if self.blocked is None:
                self.blocked = time.monotonic()
            elif time.monotonic() - self.blocked >= self.args.memory_timeout:
                raise RuntimeError('Host memory did not recover within --memory-timeout')
        else:
            self.blocked = None
        return not low
