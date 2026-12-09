# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Require Qt-facing TTS states; audio work and process exit are separate.

Below API15, Speaking is emitted on accepted enqueue. On later APIs it follows
the provider's onStart callback. Neither is proof of audible output. Stop/pause
Ready/Paused and a 250ms stable window do not prove native work was cancelled or
exclude arbitrarily late callbacks. Historical input-error Ready after stop is
an adapter reset; a new explicit recovery phase additionally requires completion.
"""
import argparse
from pathlib import Path
import re

CASES = ('android-ready-and-voices', 'short-completion', 'repeated-short-completions',
         'stop-active-request', 'pause-stable-before-resume', 'resume-to-completion',
         'replace-active-request', 'destroy-active-and-recreate')
EXPECTED_STATES = {
    'short-completion': ('Speaking', 'Ready'),
    'repeated-short-completions': ('Speaking', 'Ready') * 4,
    'stop-active-request': ('Speaking', 'Ready'),
    'pause-stable-before-resume': ('Speaking', 'Paused'),
    'resume-to-completion': ('Speaking', 'Ready'),
    'replace-active-request': ('Speaking', 'Ready', 'Speaking', 'Ready'),
    'destroy-active-and-recreate/old': ('Speaking',),
    'destroy-active-and-recreate/new': ('Speaking', 'Ready'),
}


def input_boundary_evidence(text, required=False):
    """Versioned evidence; historical eight-case reports do not prove both limits."""
    phase = r'^OBSERVE: speech/input-error-and-recover - '
    markers = re.findall(phase + r'input_boundary_contract=([^\r\n]*)\s*$', text, re.M)
    boundaries = re.findall(phase + r'(boundary=[^\r\n]*)\s*$', text, re.M)
    if not markers:
        if required or boundaries:
            raise ValueError('TTS input boundaries have no versioned contract')
        return None
    if len(markers) != 1 or not re.fullmatch(r'2 input_limit=[1-9][0-9]*', markers[0]):
        raise ValueError('TTS input boundaries have an ambiguous or unsupported contract')
    limit = int(markers[0].split('=')[-1])
    if limit > 65536:
        raise ValueError('TTS input boundaries have an invalid input limit')
    expected = []
    for boundary, length in (('at-limit', limit), ('above-limit', limit + 1)):
        expected += [f'boundary={boundary} input_limit={limit} input_length={length} '
                     'state=Error reason=Input errors=1 callback_thread_ok=1',
                     f'boundary={boundary} reset=1 state=Ready reason=NoError '
                     'error_string_empty=1 callback_thread_ok=1']
    if boundaries != expected:
        raise ValueError('TTS input boundaries require both ordered errors and independent resets')
    relevant = re.findall(r'^OBSERVE: speech/(input-error-and-recover|input-recovery-completion) - '
                          r'(input_boundary_contract=[^\r\n]*|boundary=[^\r\n]*|state=Speaking)\s*$', text, re.M)
    ordered = [('input-error-and-recover', 'input_boundary_contract=' + markers[0])]
    ordered += [('input-error-and-recover', value) for value in expected]
    ordered += [('input-recovery-completion', 'state=Speaking')]
    if relevant != ordered:
        raise ValueError('TTS input boundaries require recovery after both resets')
    return {'contract': 2, 'input_limit': limit, 'input_lengths': [limit, limit + 1]}


def validate(text, require_input_boundaries=False):
    if re.search(r'^(FAIL|SKIP):', text, re.M):
        raise ValueError('TTS behavior requires all eight checks without FAIL/SKIP')
    outcomes = re.findall(r'^PASS: (.+?)\s*$', text, re.M)
    if outcomes != ['speech/' + name for name in CASES]:
        raise ValueError('Missing, duplicate, unordered or unknown TTS behavior result')
    if re.findall(r'^(---- [^\r\n]+ ----)[ \t]*\r?$', text, re.M) != ['---- tts-behavior: 8 passed, 0 failed, 0 skipped ----']:
        raise ValueError('TTS behavior summary differs from eight explicit results')
    ready = re.findall(r'^OBSERVE: speech/android-ready-and-voices - engines=([^\n]*) voices=([1-9][0-9]*) state=Ready callback_thread_ok=1\s*$', text, re.M)
    if len(ready) != 1 or 'android' not in ready[0][0].split(','):
        raise ValueError('TTS behavior has no ready Android engine with voices on its owner thread')
    for name, expected in EXPECTED_STATES.items():
        actual = re.findall(r'^OBSERVE: speech/' + re.escape(name) + r' - state=(.+?)\s*$', text, re.M)
        # Each freshly created engine can emit Ready before its request.
        if name.startswith('destroy-active-and-recreate/'):
            while actual and actual[0] == 'Ready':
                actual.pop(0)
        if actual != list(expected):
            raise ValueError('TTS observed state order differs: ' + name)
    boundaries = input_boundary_evidence(text, required=require_input_boundaries)
    if boundaries or 'OBSERVE: speech/input-recovery-completion -' in text:
        phase = r'^OBSERVE: speech/input-recovery-completion - '
        if re.findall(phase + r'state=(.+?)\s*$', text, re.M) != ['Speaking', 'Ready']:
            raise ValueError('TTS input recovery has no subsequent provider completion state order')
        if len(re.findall(phase + r'provider_completion=1 state=Ready reason=NoError callback_thread_ok=1\s*$', text, re.M)) != 1:
            raise ValueError('TTS input recovery did not complete successfully')
    for name, state in (('stop-active-request', 'Ready'), ('pause-stable-before-resume', 'Paused')):
        observed = re.findall(r'^OBSERVE: speech/' + name + r' - observation_ms=([0-9]+) final=' + state + r' callback_thread_ok=1\s*$', text, re.M)
        if len(observed) != 1 or int(observed[0]) < 250:
            raise ValueError('TTS bounded stop/pause observation differs: ' + name)
    if re.findall(r'^OBSERVE: speech/repeated-short-completions - completed_requests=([0-9]+)\s*$', text, re.M) != ['4']:
        raise ValueError('TTS repeated completion count differs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stdout', type=Path)
    parser.add_argument('--require-input-boundaries', action='store_true',
                        help='Require Qt6 exact-limit and above-limit errors, resets and recovery')
    args = parser.parse_args()
    try:
        validate(args.stdout.read_text(encoding='utf-8-sig'), args.require_input_boundaries)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print('TTS behavior observations: PASS; native/host exit and audible output need separate evidence')


if __name__ == '__main__':
    main()
