# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Require bounded real two-engine owner observations; process exit and audio are separate."""
import argparse
from pathlib import Path
import re

CASES = ('owners/ready', 'owners/first', 'owners/second', 'owners/first-again',
         'owners/after-second-destroy')


def validate(text):
    if re.search(r'^(FAIL|SKIP):', text, re.M):
        raise ValueError('TTS owners require all five checks without FAIL/SKIP')
    if re.findall(r'^PASS: (.+?)\s*$', text, re.M) != list(CASES):
        raise ValueError('TTS owners have missing, duplicate or unknown named results')
    if re.findall(r'^---- [^\r\n]+ ----[ \t]*\r?$', text, re.M) != [
            '---- tts-owners: 5 passed, 0 failed, 0 skipped ----']:
        raise ValueError('TTS owners require the five-check summary')
    if re.findall(r'^OBSERVE: owners/contract - (.+?)\s*$', text, re.M) != [
            'version=1 engines=2 live_requests=3 post_destroy_requests=1']:
        raise ValueError('TTS owners require explicit contract1')
    ready = re.findall(r'^OBSERVE: owners/ready - first_ready=1 second_ready=1 '
                       r'first_voices=([1-9][0-9]*) second_voices=([1-9][0-9]*) callback_thread_ok=1\s*$', text, re.M)
    if len(ready) != 1:
        raise ValueError('TTS owners need two initialized engines with voices')
    pairs = [('first', 'second'), ('second', 'first'), ('first', 'second'), ('first', 'destroyed')]
    for phase, (active, idle) in zip(CASES[1:], pairs):
        prefix = r'^OBSERVE: ' + re.escape(phase)
        if re.findall(prefix + r'/active - state=(.+?)\s*$', text, re.M) != ['Speaking', 'Ready']:
            raise ValueError('TTS owner completion state order differs: ' + phase)
        if re.findall(prefix + r'/idle - state=(.+?)\s*$', text, re.M):
            raise ValueError('Unrelated TTS owner received state transitions: ' + phase)
        expected = ('active=' + active + ' active_events=Speaking,Ready active_state=Ready idle='
                    + idle + ' idle_events=none idle_state=' + ('destroyed' if idle == 'destroyed' else 'Ready')
                    + ' callback_thread_ok=1')
        if re.findall(prefix + r' - (active=[^\r\n]+)\s*$', text, re.M) != [expected]:
            raise ValueError('TTS completion changed the wrong owner: ' + phase)
    if re.findall(r'^OBSERVE: owners/after-second-destroy - second_destroyed=(.+?)\s*$', text, re.M) != ['1']:
        raise ValueError('Second TTS owner was not destroyed before recovery')
    return {'contract': 1, 'engines': 2, 'live_completions': 3, 'post_destroy_completions': 1}


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('stdout', type=Path); args = p.parse_args()
    try:
        validate(args.stdout.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as error:
        p.exit(1, str(error) + '\n')
    print('TTS owner contract1: PASS; bounded owner callbacks only, no audible qualification')


if __name__ == '__main__':
    main()
