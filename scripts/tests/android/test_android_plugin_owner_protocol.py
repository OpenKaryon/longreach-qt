# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded plugin/TLS report samples; never a plugin or Android execution."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('plugin_owner_protocol', Path(__file__).with_name('require-android-plugin-owner.py'))
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)


def fixture():
    # Independent sample of the six-check guest output and its three observations.
    return '''PLUGIN_TLS_OWNER: path_source=android-application-nativeLibraryDir context_valid=1 info_valid=1 absolute_directory=1 probe_present=1
PASS: plugin-owner/packaged-library
PASS: plugin-owner/metadata
PASS: plugin-owner/instance-interface
PASS: plugin-owner/worker-joined
PASS: plugin-owner/tls-destructor-before-unload
PLUGIN_TLS_OWNER: protocol=1 joined=1 return=43 tls_before_unload=1 object_before_unload=0 loaded_before_unload=1
PASS: plugin-owner/unload-after-join
PLUGIN_TLS_OWNER: unload_after_join=1 loaded_after_unload=0 object_after_unload=1 tls_after_unload=1 live_TLS_unload_executed=0 callback_after_unmapping_invoked=0
---- plugin-tls-owner: 6 passed, 0 failed, 0 skipped ----
'''


class PluginOwnerProtocol(unittest.TestCase):
    def test_six_checks_and_retained_owner_protocol(self):
        protocol.validate(fixture())

    def test_counts_cannot_replace_the_actual_owner_lifetime_observations(self):
        for old, new in (('probe_present=1', 'probe_present=0'), ('joined=1', 'joined=0'),
                         ('tls_before_unload=1', 'tls_before_unload=0'),
                         ('object_before_unload=0', 'object_before_unload=1'),
                         ('live_TLS_unload_executed=0', 'live_TLS_unload_executed=1'),
                         ('PASS: plugin-owner/metadata', 'SKIP: plugin-owner/metadata'),
                         ('6 passed', '5 passed')):
            with self.subTest(field=old), self.assertRaises(ValueError):
                protocol.validate(fixture().replace(old, new))

    def test_duplicate_or_unknown_checks_are_not_a_six_check_result(self):
        for suffix in ('PASS: plugin-owner/metadata\n', 'FAIL: late lifecycle\n',
                       'PLUGIN_TLS_OWNER: protocol=1\n'):
            with self.assertRaises(ValueError):
                protocol.validate(fixture() + suffix)


if __name__ == '__main__':
    unittest.main()
