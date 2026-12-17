# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Validate the final table of a desktop smoke-runner report."""
from pathlib import Path
import re
import shlex

ROOT = Path(__file__).resolve().parents[2]
REPORT_NAMES = {'graphics-gallery': 'graphics', 'quick-qml-gallery': 'quick-qml',
                'gl-heavy-gallery': 'gl-heavy'}
RENDER_NAMES = {'widgets-gallery': 'widgets-gallery-render-only',
                'quick-qml-gallery': 'quick-qml-gallery-render', 'gl-heavy-gallery': 'gl-gallery'}


ARTIFACTS = {'widgets-gallery': ('gallery/save-contact-sheet',),
             'quick-qml-gallery': ('qml/gallery-artifact/00',),
             'gl-heavy-gallery': ('gl-bars', 'gl-bars-return', 'gl-scatter', 'gl-qt3d')}


def expected_apps(runner_args='', omit_gl=False):
    names = (ROOT / 'tests/expected-apps.txt').read_text(encoding='utf-8').splitlines()
    apps = {name.strip() for name in names if name.strip() and not name.startswith('#')} - {'smoke-runner'}
    if omit_gl:
        apps.remove('gl-heavy-gallery')
    only = [arg[7:] for arg in shlex.split(runner_args) if arg.startswith('--only=')]
    if only:
        if len(only) != 1 or only[0] not in apps:
            raise ValueError('Expected one application from this build profile')
        return set(only)
    return apps


def parse_report(text, runner_args='', omit_gl=False):
    expected = expected_apps(runner_args, omit_gl)
    gallery = '--app-arg=--gallery-selftest' in shlex.split(runner_args)
    headers = list(re.finditer(r'^--- summary ---$', text, re.M))
    totals = list(re.finditer(r'^(\d+) passed, (\d+) failed, (\d+) not built(?: for this platform)?$', text, re.M))
    counts = tuple(map(int, totals[0].groups())) if totals else (0, 0, 0)
    apps = []
    valid = (len(headers) == len(totals) == 1 and totals[0].start() > headers[0].end()
             and counts == (len(expected), 0, 0) and bool(expected))
    table = text[headers[0].end():totals[0].start()] if headers and totals else ''
    if totals and re.search(r'^(?:PASS|FAIL|SKIP|CRASH|TIMEOUT)\s+', text[totals[0].end():], re.M):
        valid = False
    for line in table.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r'(PASS|FAIL)\s+(\S+)\s+---- ([^:]+): (\d+) passed, (\d+) failed, (\d+) skipped ----', line)
        if not match:
            valid = False
            continue
        status, name, suite, *numbers = match.groups()
        wanted = RENDER_NAMES.get(name) if gallery else REPORT_NAMES.get(name, name)
        passed, failed, skipped = map(int, numbers)
        valid &= status == 'PASS' and suite == wanted and passed > 0 and failed == 0
        if gallery and headers:
            transcript = text[:headers[0].start()].splitlines()
            marker = f'=== {name} --gallery-selftest ==='
            valid &= len(expected) == 1 and transcript.count(marker) == 1
            if marker in transcript:
                child = transcript[transcript.index(marker)+1:]
                valid &= any('PASS: ' + item in child for item in ARTIFACTS.get(name, ()))
        apps.append(dict(application=name, status=status, passed=passed, failed=failed, skipped=skipped))
    missing = sorted(expected - {a['application'] for a in apps})
    valid &= not missing and len(apps) == len(expected)
    summary = dict(zip(('apps_passed', 'apps_failed', 'apps_not_built'), counts))
    for key in ('passed', 'failed', 'skipped'):
        summary['checks_' + key] = sum(a[key] for a in apps)
    return valid, summary, apps, missing
