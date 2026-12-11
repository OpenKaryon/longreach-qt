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
    changes = []
    routes = data['native_route_observations'][generation]
    if generation == 'qt4':
        # Preserve both original no-SSL native witnesses. A new TLS SDK must
        # satisfy these explicit additions; counts never rewrite old results.
        changes_to_apply = [('qt-selftest', 'net/tls-loopback-handshake', 'SKIP', 'PASS'),
                            ('qt-selftest', 'network/ssl-value-types', 'SKIP', 'PASS'),
                            ('network-gui', 'ssl/supported', 'SKIP', 'PASS')]
        changes_to_apply += [('network-gui', name, None, 'PASS')
                             for name in ['ssl/ciphers', 'ssl/certificate', 'ssl/public-key']]
        changes_to_apply += [('qt-selftest', name, None, 'SKIP')
                             for name in ['net/tls-reject-untrusted-certificate', 'net/tls-reject-wrong-hostname']]
        for app, name, prior, expected in changes_to_apply:
            if checks[app].get(name) != prior:
                raise ValueError('Historical Qt4 TLS inventory changed: ' + name)
            checks[app][name] = expected
            changes.append({'app':app, 'check':name, 'from':prior, 'to':expected,
                'basis':'TLS-enabled SDK requires native positive exchange/cipher/certificate/key checks; explicit rejection tests are CI-only',
                'original_contract_recovery_sha256':'dcb74e31c7f5f329b562d0bd140090fcd8ef400834bb0317f7dfc639795c8b4d'})
    else:
        # I-5: preserve the independent original route observations for Qt5/6.
        audio = checks['qt-selftest']
        prior = 'PASS' if all(routes.values()) else 'SKIP'
        if audio.pop('multimedia/audioinput-output-construct') != prior:
            raise ValueError('Audio baseline disagrees with the original native route witness')
        for direction in ['input', 'output']:
            audio['multimedia/audio%s-construct' % direction] = 'PASS' if routes[direction] else 'SKIP'
    if generation == 'qt5':
        # Source-level native controls isolate the iOS4 CF property failure.
        # A fresh SDK/app run must now pass this case; keep the saved baseline.
        if audio['io/storageinfo'] != 'SKIP':
            raise ValueError('Historical Qt5 storage baseline changed')
        audio['io/storageinfo'] = 'PASS'
        changes.append({
            'app': 'qt-selftest', 'check': 'io/storageinfo',
            'from': 'SKIP', 'to': 'PASS',
            'basis': 'Original iOS4.0/4.3 CF/statfs negative and positive standalone source controls; fresh SDK and eight-app qualification remains required',
            'source_control_result_sha256': 'a499e89ee2203e00005296430840f2f218e175942c50d4ec053e8f20bdd3c793',
        })
    if generation in {'qt4', 'qt5'}:
        # These APIs are already supplied by Core/Xml on Qt4/Qt5. The shared
        # suite now executes the same bodies used for Qt6 Core5Compat.
        # Keep the historical SKIPs and declare the new requirements here.
        for name in ['core5compat/sax-reader-and-handlers',
                     'core5compat/regexp-codec-linkedlist']:
            if checks['qt-selftest'][name] != 'SKIP':
                raise ValueError('Historical Core/Xml baseline changed: ' + name)
            checks['qt-selftest'][name] = 'PASS'
            changes.append({
                'app': 'qt-selftest', 'check': name,
                'from': 'SKIP', 'to': 'PASS',
                'basis': 'Shared functional bodies enabled for original Core/Xml APIs; fresh client/runtime qualification remains required',
            })
    if generation == 'qt4':
        # The retained static SDK contains qico. Client glue must import/link
        # it so the unchanged shared image round-trip exercises the handler.
        if checks['qt-selftest']['image/ico'] != 'SKIP':
            raise ValueError('Historical Qt4 ICO baseline changed')
        checks['qt-selftest']['image/ico'] = 'PASS'
        changes.append({
            'app': 'qt-selftest', 'check': 'image/ico',
            'from': 'SKIP', 'to': 'PASS',
            'basis': 'Existing qico archive imported and linked into common clients; fresh native round-trip qualification remains required',
        })
    if generation == 'qt4':
        for name in ['multimedia4/audio-device-info', 'multimedia4/audio-output-construct']:
            if checks['multimedia-lab'][name] != 'SKIP':
                raise ValueError('Historical Qt4 output baseline changed: ' + name)
            checks['multimedia-lab'][name] = 'PASS'
            changes.append({
                'app': 'multimedia-lab', 'check': name, 'from': 'SKIP', 'to': 'PASS',
                'basis': 'Built-in AudioQueue output requires original public device/construct checks; fresh production SDK/all8/runtime qualification remains required',
            })
    if generation in {'qt5', 'qt6'}:
        for name in ['image/tiff', 'image/webp']:
            if checks['qt-selftest'][name] != 'SKIP':
                raise ValueError('Historical image-format baseline changed: ' + name)
            checks['qt-selftest'][name] = 'PASS'
            changes.append({
                'app': 'qt-selftest', 'check': name, 'from': 'SKIP', 'to': 'PASS',
                'basis': 'Recipe-selected bundled static handler; unchanged shared encode/decode/size check requires fresh SDK/all8/native qualification',
            })
    provenance = {
        'baseline_file_sha256': hashlib.sha256(DATA.read_bytes()).hexdigest(),
        'historical_snapshot_sha256': data['snapshot_sha256'],
        'native_witnesses': data['profiles'][generation]['native_witnesses'],
        'native_route_observations': routes,
        'inventory_change': ('Qt4 enables TLS with mandatory positive checks and explicit CI-only rejection SKIP outcomes' if generation == 'qt4' else 'I-5 splits the aggregate audio check; additional named changes are declared separately, all remaining original outcomes unchanged'),
        'inventory_changes': changes,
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


def audio_output_payloads(manifest):
    """New streaming requirements, separate from historical native baselines."""
    selected = [a for a in manifest['apps'] if a['name'] == 'multimedia-lab']
    if not selected:
        return {}
    if len(selected) != 1 or selected[0]['arguments'].count('--selftest') != 1:
        raise ValueError('Expected one ordinary multimedia selftest payload')
    focused = copy.deepcopy(manifest)
    app = copy.deepcopy(selected[0])
    app['arguments'] = ['--selftest-audio-output' if arg == '--selftest' else arg
                        for arg in app['arguments']]
    app['summary_format'] = 'smoke'
    app['required_artifacts'] = []
    app['expected_checks'] = {name: 'PASS' for name in [
        'audio-output/default-route', 'audio-output/pull-progress',
        'audio-output/push-progress', 'audio-output/suspend-resume',
        'audio-output/stop', 'audio-output/reset', 'audio-output/inflight-destruction',
        'audio-output/open-error-state-change']}
    app['expected_counts'] = counts(app['expected_checks'])
    focused['apps'] = [app]
    focused['scope'] = 'Same common multimedia app; new silent streaming requirements, not a native qualification'
    focused.setdefault('native_expectation_provenance', {})['audio_output_requirement'] = {
        'scope': 'New public output streaming/stop/reset/destruction checks; source/SDK/client/runtime verification required',
        'audible_or_hardware_qualification': False,
    }
    return {'audio-output.json': focused}
