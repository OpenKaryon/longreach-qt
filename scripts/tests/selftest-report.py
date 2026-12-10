#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Compile the actual common reporter and exercise independent diagnostic-log rotation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--qt', required=True, choices=['Qt5Core', 'Qt6Core'])
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=False)
flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', args.qt], text=True))
binary = output / 'report-fixture'
command = ['c++', '-std=c++17', '-fPIC', '-I', str(root / 'tests/common'),
           str(root / 'scripts/tests/selftest-report.cpp'), '-o', str(binary), *flags]
with (output / 'compile.log').open('x') as log:
    subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
with (output / 'native.log').open('x') as log:
    subprocess.run([str(binary)], cwd=output, stdout=log, stderr=subprocess.STDOUT, check=True)
directory = output / ('b' * 32)
report = (directory / 'selftest-results.txt').read_text()
first = (directory / 'first-diagnostic.txt').read_text()
second = (directory / 'second-diagnostic.txt').read_text()
assert re.findall(r'^(PASS|FAIL|SKIP): (.+)$', report, re.M) == [('PASS', 'report/first'), ('PASS', 'report/second')]
assert report.count('OBSERVE: runtime/qt-version - compiled=') == 1
assert report.count('---- isolated-report-fixture: 2 passed, 0 failed, 0 skipped ----') == 1
assert 'report/first' in first and 'report/second' not in first
assert 'report/second' in second and 'report/first' not in second
assert 'backend warning' in (output / 'native.log').read_text() and 'backend warning' not in report
result = dict(passed=True,provider=args.qt,command=command,header_sha256=hashlib.sha256((root / 'tests/common/smokecheck.h').read_bytes()).hexdigest(),
              report_sha256=hashlib.sha256((directory / 'selftest-results.txt').read_bytes()).hexdigest())
(output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(args.qt, 'real common reporter: two named outcomes survive diagnostic-log rotation')
