# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Owner observation contract fixtures; dedicated rejection cases run in CI."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('tts_owners', Path(__file__).with_name('require-android-tts-owners.py'))
owners = importlib.util.module_from_spec(spec); spec.loader.exec_module(owners)


def fixture():
    lines = ['OBSERVE: owners/contract - version=1 engines=2 live_requests=3 post_destroy_requests=1',
             'OBSERVE: owners/ready - first_ready=1 second_ready=1 first_voices=1 second_voices=1 callback_thread_ok=1',
             'PASS: owners/ready']
    for phase, active, idle in [('first', 'first', 'second'), ('second', 'second', 'first'),
                                ('first-again', 'first', 'second'), ('after-second-destroy', 'first', 'destroyed')]:
        if idle == 'destroyed': lines.append('OBSERVE: owners/after-second-destroy - second_destroyed=1')
        lines += ['OBSERVE: owners/' + phase + '/active - state=' + state for state in ['Speaking', 'Ready']]
        lines.append('OBSERVE: owners/' + phase + ' - active=' + active
                     + ' active_events=Speaking,Ready active_state=Ready idle=' + idle
                     + ' idle_events=none idle_state=' + ('destroyed' if idle == 'destroyed' else 'Ready')
                     + ' callback_thread_ok=1')
        lines.append('PASS: owners/' + phase)
    lines.append('---- tts-owners: 5 passed, 0 failed, 0 skipped ----')
    return '\n'.join(lines) + '\n'


class TtsOwnerProtocol(unittest.TestCase):
    def test_two_live_owners_and_post_destroy_completion(self):
        self.assertEqual(owners.validate(fixture()), {'contract': 1, 'engines': 2,
                         'live_completions': 3, 'post_destroy_completions': 1})

    def test_unrelated_owner_callback_is_not_a_completion(self):
        with self.assertRaises(ValueError):
            owners.validate(fixture() + 'OBSERVE: owners/first/idle - state=Ready\n')

    def test_owner_identity_and_completion_order_are_required(self):
        for before, after in [('active=first active_events=', 'active=second active_events='),
                              ('owners/second/active - state=Speaking', 'owners/second/active - state=Ready'),
                              ('owners/first-again/active - state=Ready\n', ''),
                              ('second_destroyed=1', 'second_destroyed=0'),
                              ('callback_thread_ok=1', 'callback_thread_ok=0')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                owners.validate(fixture().replace(before, after))

    def test_summary_does_not_replace_exact_five_named_results(self):
        for text in [fixture().replace('PASS: owners/second\n', ''),
                     fixture() + 'PASS: owners/first\n',
                     fixture().replace('version=1', 'version=2'),
                     fixture().replace('PASS: owners/first-again', 'SKIP: owners/first-again')]:
            with self.assertRaises(ValueError): owners.validate(text)


if __name__ == '__main__':
    unittest.main()
