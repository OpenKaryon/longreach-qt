# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon

import json
import unittest

from repo_scan import LEAKS
from stop_words import StopWords


class HostPaths(unittest.TestCase):
    def assert_decision(self, text, expected):
        with self.subTest(text=text):
            # A public phrase in the local allow list cannot hide a host path.
            rules = StopWords(('private-token',), (text,))
            self.assertEqual('host path' in rules.find(text), expected)
            self.assertEqual(any(pattern.search(text) for kind, pattern in LEAKS
                                 if kind == 'host path'), expected)

    def test_public_names_and_portable_commands(self):
        # Construct the SSH remote so its user and host do not look like a literal email.
        host = 'github.com'
        for text in ('OpenKaryon', 'OpenKaryonLab', 'org.openkaryon.longreach-qt',
                     f'https://{host}/OpenKaryon/longreach-qt',
                     'ghcr.io/openkaryonlab/ubuntu', f'git@{host}:OpenKaryon/repo.git',
                     'docker run -v "$PWD:/src"', 'cache:/out', r'C:\Windows\System32',
                     '/opt/qt/bin', 'docs/targets/qt4-linux.md'):
            self.assert_decision(text, False)

    def test_drive_paths_and_mounts(self):
        for drive in ('d', 'E'):
            windows = drive + ':' + r'\build\OpenKaryon\repo'
            for text in (windows, json.dumps(windows), windows.replace('\\', '/'),
                         'file:///' + drive + ':' + '/work/repo',
                         '/mnt/' + drive + '/work/repo', '/' + drive + '/work/repo'):
                self.assert_decision(text, True)

    def test_developer_directories(self):
        for text in ('C:' + '/Users' + '/developer/src', 'F:' + '/Projects' + '/repo',
                     '/mnt/' + 'c/Users' + '/developer', '/Users/' + 'developer/Documents'):
            self.assert_decision(text, True)

    def test_unrelated_private_terms_still_apply(self):
        rules = StopWords(('private-token',), ('OpenKaryon',))
        self.assertEqual(rules.find('OpenKaryon private_token'), ['private_token'])
