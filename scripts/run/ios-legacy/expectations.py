#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Independent named expectations for current common legacy iOS clients."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).with_name('native-expectations.json')


def profile(generation, sdk_version):
    data = json.loads(DATA.read_text(encoding='utf-8'))
    if generation not in data['profiles'] or sdk_version not in data['profiles'][generation]['sdk_versions']:
        raise ValueError('No independently recorded native baseline for this SDK profile')
    checks = data['baselines'][generation]
    # I-5: recover each direction from the original native route observation.
    # Qt5 had both routes; Qt6 had only output. An available direction must
    # now pass its own round-trip; the new path still needs native qualification.
    audio = checks['qt-selftest']
    routes = data['native_route_observations'][generation]
    prior = 'PASS' if all(routes.values()) else 'SKIP'
    if audio.pop('multimedia/audioinput-output-construct') != prior:
        raise ValueError('Audio baseline disagrees with the original native route witness')
    for direction in ['input', 'output']:
        audio['multimedia/audio%s-construct' % direction] = 'PASS' if routes[direction] else 'SKIP'
    provenance = {
        'baseline_file_sha256': hashlib.sha256(DATA.read_bytes()).hexdigest(),
        'historical_snapshot_sha256': data['snapshot_sha256'],
        'native_witnesses': data['profiles'][generation]['native_witnesses'],
        'native_route_observations': routes,
        'inventory_change': 'I-5 splits the aggregate check: require PASS for every originally available direction, SKIP only for each absent direction; all other named outcomes unchanged',
        'scope': 'Independent expected outcomes; new SDK/app/runtime qualification remains required',
    }
    return checks, provenance


def counts(checks):
    value = Counter(checks.values())
    if set(value) - {'PASS', 'FAIL', 'SKIP'}:
        raise ValueError('Unknown expected status')
    return [value[name] for name in ['PASS', 'FAIL', 'SKIP']]


def focused_payloads(manifest, generation):
    data = json.loads(DATA.read_text(encoding='utf-8'))
    result = {}
    for kind, baseline in data['focused_baselines'][generation].items():
        focused = copy.deepcopy(manifest)
        selected = [a for a in manifest['apps'] if a['name'] == baseline['app']]
        if not selected:
            continue
        app = copy.deepcopy(selected[0])
        for field in ['arguments', 'summary_format', 'required_artifacts', 'expected_checks']:
            app[field] = copy.deepcopy(baseline[field])
        app['expected_counts'] = counts(app['expected_checks'])
        focused['apps'] = [app]
        focused['scope'] = 'Fresh common app, focused native checks; independent expectations, not qualification of the new binary'
        focused['native_expectation_provenance']['focused_native_profile'] = baseline['native_profile']
        focused['native_expectation_provenance']['focused_native_result_sha256'] = baseline['native_result_sha256']
        filename = 'playback.json' if kind == 'playback' else 'gallery-' + kind + '.json'
        result[filename] = focused
    return result
