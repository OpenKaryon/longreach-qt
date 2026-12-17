#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Offline coverage check for SPDX expressions, including added lines in patches."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / 'licenses/spdx-texts.json'
HEADER = re.compile(r'^\s*[+ -]?\s*(?:#|//|/\*|<!--|\*)?\s*SPDX-License-Identifier:\s*(.*?)\s*(?:\*/|-->)?\s*$')


def verify_texts(index):
    for group in ('licenses', 'exceptions'):
        for name, entry in index[group].items():
            data = (INDEX.parent / entry['file']).read_bytes()
            if not data or hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f'{name}: text digest mismatch')
    for name, base in index['variants'].items():
        if base not in index['licenses'] or name.replace('-or-later', '-only') != base:
            raise ValueError(f'unexpected version mapping: {name}')
    for name, reason in index['references'].items():
        if not name.startswith('LicenseRef-') or not reason.strip():
            raise ValueError(f'unexplained reference: {name}')


def verify_expression(expression, index):
    # AND and OR have the same coverage requirement: index both operands.
    tokens = re.findall(r'[^()\s]+|[()]', expression)
    licenses = set(index['licenses']) | set(index['variants']) | set(index['references'])
    pos = 0

    def take(value):
        nonlocal pos
        if pos < len(tokens) and tokens[pos] == value:
            pos += 1
            return True
        return False

    def operand():
        nonlocal pos
        if take('('):
            group()
            if not take(')'):
                raise ValueError('missing closing parenthesis')
            return
        if pos >= len(tokens) or tokens[pos] not in licenses:
            raise ValueError('missing or unmapped license')
        pos += 1
        if take('WITH'):
            if pos >= len(tokens) or tokens[pos] not in index['exceptions']:
                raise ValueError('missing or unmapped exception')
            pos += 1

    def group():
        operand()
        while take('AND') or take('OR'):
            operand()

    group()
    if pos != len(tokens):
        raise ValueError('unexpected SPDX token')


def main():
    index = json.loads(INDEX.read_text(encoding='utf-8'))
    verify_texts(index)
    names = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                                    cwd=ROOT, env=os.environ.copy())
    counts = Counter()
    for name in names.decode('utf-8').split('\0'):
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            continue
        data = path.read_bytes()
        if b'SPDX-License-Identifier:' not in data or b'\0' in data:
            continue
        for line_no, line in enumerate(data.decode('utf-8', errors='replace').splitlines(), 1):
            match = HEADER.fullmatch(line)
            if match:
                try:
                    verify_expression(match[1], index)
                except ValueError as exc:
                    raise SystemExit(f'{name}:{line_no}: {exc} in {match[1]!r}') from exc
                counts[match[1]] += 1
    if not counts:
        raise SystemExit('No SPDX headers found')
    print(f'{sum(counts.values())} declarations, {len(counts)} expressions with indexed texts or references')


if __name__ == '__main__':
    main()
