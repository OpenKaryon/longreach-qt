# SPDX-License-Identifier: GPL-3.0-or-later
"""Compass receipt and exit regression tests using recorded data, no guest."""
import importlib.util
import json
import shlex
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import android_api21_sound_cache_fixtures as fixture
ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('compass_collector',ROOT/'scripts/run/android/android-api21-compass.py')
compass=importlib.util.module_from_spec(spec);spec.loader.exec_module(compass)


class CompassCollector(unittest.TestCase):
    def test_five_separate_directions_keep_complete_exit_evidence_and_diagnostic_scope(self):
        for heading in ('0','45','90','180','270'):
            with self.subTest(heading=heading),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);record=fixture.prepare(root,'arm64-v8a',kind='compass',heading=heading)
                with patch.object(compass._identity,'REPO',root/'fixture-media-repo'):
                    report=compass.collect(root,'fixture-run','arm64-v8a')
                self.assertFalse(report['qualification']);self.assertTrue(report['all_observed_exits_clean'])
                self.assertEqual(report['cases'],[record]);self.assertEqual(report['launch_options']['compass_heading'],heading)
                remote=shlex.split(' '.join(record['launch_arguments'][1:]))
                self.assertEqual(remote[remote.index('applicationArguments')+1],'--compass-heading '+heading)

    def test_bad_readback_heading_native_return_or_missing_final_receipt_cannot_publish(self):
        for fault in ('input','heading','native','final'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);record=fixture.prepare(root,'arm64-v8a',kind='compass');run=root/'fixture-run'
                if fault=='input':
                    p=run/'compass-heading/native-sensor-inputs.json';value=json.loads(p.read_text());value['settings'][1]['after']=[0,0,0];p.write_text(json.dumps(value));record['sensor_inputs_sha256']=fixture.data.digest(p)
                elif fault=='heading':
                    p=run/'compass-heading/files/selftest.stdout';p.write_text(p.read_text().replace('azimuth=45','azimuth=90'));fixture.rebind_stdout(run,record)
                elif fault=='native':(run/'compass-heading/files/selftest-result.txt').write_text('1')
                else:(run/'final-logcat-capture.json').unlink()
                fixture.save(run,record)
                with patch.object(compass._identity,'REPO',root/'fixture-media-repo'),self.assertRaises((ValueError,OSError)):
                    compass.collect(root,run.name,'arm64-v8a')
                self.assertFalse((run/'compass-heading-result.json').exists())


if __name__=='__main__':unittest.main()
