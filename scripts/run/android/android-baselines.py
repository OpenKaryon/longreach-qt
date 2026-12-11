# SPDX-License-Identifier: GPL-3.0-or-later
"""Require qualified per-target smoke coverage in addition to native exit zero."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys

BASELINES = Path(__file__).with_suffix('.json')
ALIASES = {'widgets-gallery-render': 'widgets-gui', 'quick-qml-gallery-render': 'qml-gui'}
NATIVE_SENSOR_CHECKS = ('sensors/android-acceleration-input', 'sensors/android-queue-lifecycle',
                        'sensors/android-compass-queue-lifecycle')
_spec = importlib.util.spec_from_file_location('android_timed_sync', Path(__file__).with_name('android-timed-sync.py'))
TIMED_SYNC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TIMED_SYNC)


def policy(qt, api, abi, case):
    """Resolve a target's shared named policy without duplicating capability lists."""
    catalog = json.loads(BASELINES.read_text(encoding='utf-8'))
    if catalog.get('schema') not in (1, 2):
        raise ValueError('Unsupported Android coverage policy schema')
    baseline = dict(catalog['targets'][f'{qt}/{api}/{abi}'][ALIASES.get(case, case)])
    profile = baseline.pop('named_profile', None)
    if profile is not None:
        names = catalog['named_profiles'][profile]
        # Per-target omissions extend the shared profile; required checks still conflict.
        allowed = baseline.get('allowed_skip', []) + names['allowed_skip']
        required = list(dict.fromkeys(baseline.get('required_pass', []) + names['required_pass']))
        if (not all(isinstance(name, str) and name for name in allowed + required)
                or len(allowed) != len(set(allowed)) or set(allowed) & set(required)):
            raise ValueError('Invalid named Android coverage policy: ' + profile)
        baseline.update(allowed_skip=allowed, required_pass=required, max_skip=len(allowed))
    return baseline


def native_sensor_evidence(stdout):
    inventories = re.findall(r'^OBSERVE: sensors/android-native-inventory - count=(-?\d+)\s*$', stdout, re.M)
    if len(inventories) != 1 or int(inventories[0]) < 0:
        raise ValueError('Missing, ambiguous or failed native Android sensor inventory')
    count = int(inventories[0])
    expected = 'PASS' if count else 'SKIP'
    for name in NATIVE_SENSOR_CHECKS:
        states = re.findall(r'^(PASS|FAIL|SKIP): ' + re.escape(name) + r'(?: - .*|)\s*$', stdout, re.M)
        if states != [expected]:
            raise ValueError('Native Android sensor inventory requires ' + expected + ': ' + name)
    return {'native_sensor_count': count,
            'native_sensor_coverage': 'native-queues-exercised' if count else 'unavailable'}


def audio_coverage(stdout, counts):
    """Compare split audio construction against the original one-slot floor.

    Count every native result in the returned report. Only the coverage gate
    removes the additional slot, so a newly split PASS cannot replace an
    unrelated missing PASS, and two absent routes cannot consume two old slots.
    """
    routes = re.findall(r'^OBSERVE: multimedia/default-audio-routes - input=([01]) output=([01])\s*$', stdout, re.M)
    outcomes = re.findall(r'^(PASS|FAIL|SKIP): multimedia/audio(input|output)-construct(?: - [^\r\n]*)?\r?$', stdout, re.M)
    combined = re.search(r'^(?:PASS|FAIL|SKIP): multimedia/audioinput-output-construct(?: - |\s*$)', stdout, re.M)
    has_inventory = re.search(r'^OBSERVE: multimedia/default-audio-routes(?: - |\s*$)', stdout, re.M)
    if not outcomes and (combined or not has_inventory):
        return counts  # Historical combined check keeps its original policy.
    if len(routes) != 1 or combined:
        raise ValueError('Split audio coverage requires one independent route inventory')
    expected = [('PASS' if available == '1' else 'SKIP', direction)
                for direction, available in zip(('input', 'output'), routes[0])]
    if outcomes != expected:
        raise ValueError('Split audio outcomes differ from the independent route inventory')
    actual = re.findall(r'^(PASS|FAIL|SKIP): [^\r\n]+\r?$', stdout, re.M)
    if tuple(actual.count(status) for status in ('PASS', 'FAIL', 'SKIP')) != counts:
        raise ValueError('Split audio named outcomes differ from the summary')
    has_route = '1' in routes[0]
    return (counts[0] - int(has_route), counts[1], counts[2] - int(not has_route))


def qml_renderer_coverage(qt, api, stdout, counts):
    """Only API10 may omit the three operations unavailable in software Qt Quick.

    Preserve raw totals. All 47 remaining named checks are mandatory, so this
    cannot trade a lost layout, capture or control for an unavailable shader.
    Historical reports without a renderer observation retain their old policy.
    """
    markers = re.findall(r'^OBSERVE: qml/gallery-renderer(?: - ([^\r\n]*))?\r?$', stdout, re.M)
    if not markers and 'OBSERVE: qml/gallery-renderer' not in stdout:
        return counts
    if markers not in (['backend=software'], ['backend=graphics']):
        raise ValueError('QML coverage requires one unambiguous renderer observation')
    software = markers[0] == 'backend=software'
    if software and (qt, api) != (5, 10):
        raise ValueError('Software QML rendering is not qualified for this Android profile')
    required = {'qml/gallery-section-count', 'qml/gallery-first-frame',
                'qml/gallery-controls-fit', 'qml/gallery-popup-controls-fit', 'qml/gallery-table-delegates'}
    required.update(f'qml/gallery-{kind}/{page:02}'
                    for kind in ('layout', 'pixels', 'artifact') for page in range(14))
    unavailable = {'qml/gallery-shader/08', 'qml/gallery-shader/09', 'qml/gallery-particle-pixels'}
    outcomes = re.findall(r'^(PASS|FAIL|SKIP): (.+?)(?: - [^\r\n]*)?\r?$', stdout, re.M)
    names = [name for _, name in outcomes]
    actual = tuple(sum(status == value for status, _ in outcomes) for value in ('PASS', 'FAIL', 'SKIP'))
    if len(names) != len(set(names)) or actual != counts:
        raise ValueError('QML renderer named outcomes differ from the summary or are duplicated')
    if not software:
        if counts != (50, 0, 0) or set(names) != required | unavailable:
            raise ValueError('Graphics QML requires all 50 named checks including shaders and particles')
        return counts
    if ({name for status, name in outcomes if status == 'PASS'} != required
            or {name for status, name in outcomes if status == 'SKIP'} != unavailable
            or counts != (47, 0, 3)):
        raise ValueError('Software QML requires all 47 ordinary checks and exactly three unsupported operations')
    return counts[0], counts[1], 0  # Only the gate excludes the explicit unsupported operations.


def require(qt, api, abi, case, stdout):
    case = ALIASES.get(case, case)
    key = f'{qt}/{api}/{abi}'
    baseline = policy(qt, api, abi, case)
    summaries = re.findall(r'^---- [^\n:]+: (\d+) passed, (\d+) failed, (\d+) skipped ----\s*$', stdout, re.M)
    if len(summaries) != 1:
        raise ValueError(f'{key}/{case}: expected one unambiguous summary')
    counts = tuple(map(int, summaries[0]))
    coverage = audio_coverage(stdout, counts) if qt in (5, 6) and case in ('qt-selftest', 'qt-selftest-extended') else counts
    if case == 'qml-gui':
        coverage = qml_renderer_coverage(qt, api, stdout, counts)
    if 'exact_counts' in baseline and list(counts) != baseline['exact_counts']:
        raise ValueError(f'{key}/{case}: native counts {counts} differ from the exact policy')
    if coverage[0] < baseline['min_pass'] or coverage[1] or coverage[2] > baseline['max_skip']:
        raise ValueError(f'{key}/{case}: coverage {coverage} (native {counts}), expected at least {baseline["min_pass"]} PASS and at most {baseline["max_skip"]} SKIP')
    lines = stdout.splitlines()
    if 'allowed_skip' in baseline:
        outcomes = re.findall(r'^(PASS|FAIL|SKIP): (.+?)(?: - .*)?$', '\n'.join(lines), re.M)
        names = [name for status, name in outcomes]
        if len(names) != len(set(names)):
            raise ValueError(f'{key}/{case}: duplicate named check outcomes')
        actual = tuple(sum(status == value for status, name in outcomes) for value in ('PASS', 'FAIL', 'SKIP'))
        if actual != counts:
            raise ValueError(f'{key}/{case}: named outcomes {actual} differ from summary {counts}')
        unexpected = sorted(name for status, name in outcomes
                            if status == 'SKIP' and name not in baseline['allowed_skip'])
        if unexpected:
            raise ValueError(f'{key}/{case}: unexpected SKIP: ' + ', '.join(unexpected))
    for check in baseline.get('required_pass', []):
        if not any(line == 'PASS: ' + check or line.startswith('PASS: ' + check + ' - ') for line in lines):
            raise ValueError(f'{key}/{case}: missing required PASS: {check}')
    if baseline.get('require_timed_sync_evidence'):
        TIMED_SYNC.require(stdout)
    if baseline.get('require_native_sensor_inventory'):
        sensor = native_sensor_evidence(stdout)
        native_passes = len(NATIVE_SENSOR_CHECKS) if sensor['native_sensor_count'] else 0
        if coverage[0] - native_passes < baseline['min_pass']:
            raise ValueError('Native sensor PASS cannot replace the ordinary coverage floor')
    if case in ('strict', 'strict-cxx23', 'strict-cxx23-extended') and counts != (25, 0, 0):
        raise ValueError('C++23 must pass exactly25 without SKIP')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt', type=int, required=True)
    parser.add_argument('--api', type=int, required=True)
    parser.add_argument('--abi', required=True)
    parser.add_argument('--case', required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    counts = require(args.qt, args.api, args.abi, args.case, args.report.read_text(encoding='utf-8-sig'))
    print(f'{args.case}: coverage {counts} PASS')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f'Android coverage validation failed: {error}')
