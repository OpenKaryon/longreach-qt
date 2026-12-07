# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic plugin diagnostic evidence through actual shared collectors; no guest."""
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import android_api21_sound_cache_fixtures as fixture

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('plugin_api21_collector', ROOT / 'scripts/run/android/android-api21-plugin-owner.py')
owner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(owner)


class Api21PluginOwner(unittest.TestCase):
    @contextmanager
    def ready(self, qt=6, abi='x86'):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = fixture.prepare(root, abi, kind='plugin' if qt == 5 else 'plugin6')
            with patch.object(owner._identity, 'REPO', root / 'fixture-media-repo'):
                yield root, root / 'fixture-run', record

    def test_native_api21_profiles_stay_single_case_diagnostics_with_all_exit_gates(self):
        for qt, abis in ((5, ('arm64-v8a', 'x86_64')), (6, ('armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64'))):
            for abi in abis:
                with self.subTest(qt=qt, abi=abi), self.ready(qt, abi) as (root, run, record):
                    result = owner.collect(root, run.name, abi, qt_major=qt)
                    self.assertTrue(result['completed'])
                    self.assertFalse(result['qualification'])
                    self.assertTrue(result['all_observed_exits_clean'])
                    self.assertEqual(result['diagnostic'], f'qt{qt}-plugin-tls-owner')
                    self.assertEqual(result['cases'], [record])
                    self.assertFalse((root / 'final-results.json').exists())

    def test_wrong_mode_apk_arguments_native_result_or_protocol_never_publish(self):
        for fault in ('mode', 'apk', 'arguments', 'native', 'protocol'):
            with self.subTest(fault=fault), self.ready() as (root, run, record):
                if fault == 'mode':
                    options = json.loads((run / 'run-options.json').read_text())
                    options['diagnostic'] = 'none'
                    (run / 'run-options.json').write_text(json.dumps(options))
                    record['run_options_sha256'] = fixture.data.digest(run / 'run-options.json')
                elif fault == 'apk': record['apk_relative'] = 'apk/extended/qt-selftest.apk'
                elif fault == 'arguments': record['arguments'] = '--selftest'
                elif fault == 'native': (run / 'plugin-tls-owner/files/selftest-result.txt').write_text('1')
                else:
                    stdout = run / 'plugin-tls-owner/files/selftest.stdout'
                    stdout.write_text(stdout.read_text().replace('tls_before_unload=1', 'tls_before_unload=0'))
                    fixture.rebind_stdout(run, record)
                fixture.save(run, record)
                with self.assertRaises(ValueError): owner.collect(root, run.name, 'x86', qt_major=6)
                self.assertFalse((run / 'plugin-tls-owner-result.json').exists())

    def test_native_pass_cannot_hide_missing_final_capture_or_changed_owned_exit(self):
        for fault in ('capture', 'host', 'fatal'):
            with self.subTest(fault=fault), self.ready() as (root, run, record):
                if fault == 'capture': (run / 'final-logcat-capture.json').unlink()
                elif fault == 'host': record['host_process_exit_sha256'] = '0' * 64
                else:
                    with (run / 'final-logcat.log').open('a') as stream:
                        stream.write('\nF/libc(9999): Fatal signal 11 (SIGSEGV), tid 9998 (Binder_2)\n')
                    fixture.rebind_final(run, record)
                fixture.save(run, record)
                with self.assertRaises((OSError, ValueError)): owner.collect(root, run.name, 'x86', qt_major=6)
                self.assertFalse((run / 'plugin-tls-owner-result.json').exists())


if __name__ == '__main__':
    unittest.main()
