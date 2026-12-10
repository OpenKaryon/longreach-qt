# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Preserve actual API4 compiler transcripts independently of BuildKit display."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys

NATIVE_PHASES = ('runtime-configure', 'runtime-build', 'builtins-configure', 'builtins-build',
                 'core-configure', 'core-modules', 'quick-configure', 'quick-host-tools',
                 'quick-modules', 'quick-minimal', 'import-folderlistmodel', 'import-gestures',
                 'import-particles', 'svg-plugin', 'native')


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(data)
    return result.hexdigest()


def write(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def phase_path(root, phase):
    if not re.fullmatch(r'[a-z][a-z0-9-]*', phase):
        raise ValueError('Invalid API4 build phase')
    return root / (phase + '.phase.json')


def begin(root, phase, command):
    root.mkdir(parents=True, exist_ok=True)
    path = phase_path(root, phase)
    if path.exists() or (root / (phase + '.log')).exists():
        raise ValueError('Existing API4 phase must be preserved: ' + phase)
    if not command:
        raise ValueError('Missing API4 phase command')
    write(path, dict(schema_version=1, phase=phase, origin_attempt=root.name,
                     command=command, cwd=os.getcwd(), started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                     completed=False))


def finish(root, phase, command_exit, capture_exit):
    path = phase_path(root, phase)
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('completed') or record.get('phase') != phase:
        raise ValueError('API4 phase is not pending')
    log = root / (phase + '.log')
    record.update(completed=True, command_exit_code=command_exit, capture_exit_code=capture_exit,
                  return_code=command_exit if command_exit else capture_exit,
                  finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  log=log.name, bytes=log.stat().st_size, sha256=sha(log))
    write(path, record)


def collect(root, installed=True):
    root = Path(root)
    required = NATIVE_PHASES + (('install',) if installed else ())
    phases = {}
    for phase in required:
        path = phase_path(root, phase)
        record = json.loads(path.read_text(encoding='utf-8'))
        if (record.get('schema_version') != 1 or record.get('phase') != phase or
                not record.get('completed') or not record.get('command') or
                any(record.get(key) != 0 for key in ('command_exit_code', 'capture_exit_code', 'return_code'))):
            raise ValueError('Incomplete/failed API4 compiler phase: ' + phase)
        log = root / (phase + '.log')
        if record.get('log') != log.name or not log.stat().st_size or record.get('bytes') != log.stat().st_size or record.get('sha256') != sha(log):
            raise ValueError('API4 compiler transcript differs: ' + phase)
        phases[phase] = dict(record, metadata_sha256=sha(path))
    native_origin = phases['native']['origin_attempt']
    if any(phases[name]['origin_attempt'] != native_origin for name in NATIVE_PHASES):
        raise ValueError('Native API4 phases belong to different attempts')
    return dict(schema_version=1, scope='Actual native SDK and installation stdout/stderr; compiler bootstrap is a separate producer; no guest qualification',
                native_origin_attempt=native_origin,
                install_origin_attempt=phases['install']['origin_attempt'] if installed else None,
                required_phases=list(required), phases=phases)


def copy_logs(source, destination):
    source, destination = Path(source), Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.iterdir()):
        if not path.is_file() or path.suffix not in ('.log', '.json'):
            raise ValueError('Unexpected API4 log entry: ' + path.name)
        target = destination / path.name
        if target.exists():
            if sha(target) != sha(path):
                raise ValueError('Existing API4 log must be preserved: ' + path.name)
        else:
            shutil.copyfile(path, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    p = sub.add_parser('begin'); p.add_argument('root', type=Path); p.add_argument('phase'); p.add_argument('command', nargs=argparse.REMAINDER)
    p = sub.add_parser('finish'); p.add_argument('root', type=Path); p.add_argument('phase'); p.add_argument('command_exit', type=int); p.add_argument('capture_exit', type=int)
    p = sub.add_parser('copy'); p.add_argument('source', type=Path); p.add_argument('destination', type=Path)
    p = sub.add_parser('collect'); p.add_argument('root', type=Path); p.add_argument('--native-only', action='store_true')
    args = parser.parse_args()
    if args.operation == 'begin': begin(args.root, args.phase, args.command)
    elif args.operation == 'finish': finish(args.root, args.phase, args.command_exit, args.capture_exit)
    elif args.operation == 'copy': copy_logs(args.source, args.destination)
    else: print(json.dumps(collect(args.root, not args.native_only), indent=2))


if __name__ == '__main__':
    main()
