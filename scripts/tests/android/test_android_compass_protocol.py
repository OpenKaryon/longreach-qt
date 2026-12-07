# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent compass report samples; no Android execution."""
import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('compass_protocol',Path(__file__).with_name('require-android-compass.py'))
protocol=importlib.util.module_from_spec(spec);spec.loader.exec_module(protocol)


def fixture(heading='45'):
    fields={'0':'0:2e-05:-4e-05','45':'-2e-05:2e-05:-4e-05','90':'-2e-05:0:-4e-05','180':'0:-2e-05:-4e-05','270':'2e-05:0:-4e-05'}
    angle={'180':'-180','270':'-90'}.get(heading,heading)
    lines=['PASS: compass/native-backends','PASS: compass/native-streams',
           'OBSERVE: compass/counts - expected='+heading+' acceleration_samples=4 magnetic_samples=4 compass_samples=5 consecutive=5']
    lines += ['OBSERVE: compass/sample - expected='+heading+' azimuth='+angle+' calibration=0.5 accel=0:0:9.81000041962 magnetic='+fields[heading]+' elapsed_ms='+str(n*200)+' native_stamp=0' for n in range(1,6)]
    return '\n'.join(lines+['PASS: compass/known-heading','PASS: compass/stop','---- compass-heading: 4 passed, 0 failed, 0 skipped ----'])+'\n'


class CompassProtocol(unittest.TestCase):
    def test_all_five_directions_accept_historical_signed_angles_and_zero_timestamps(self):
        for heading in protocol.HEADINGS: protocol.validate(fixture(heading),heading)

    def test_counts_cannot_replace_input_vectors_or_five_measured_directions(self):
        for old,new in [('azimuth=45','azimuth=90'),('magnetic=-2e-05','magnetic=0'),('calibration=0.5','calibration=nan'),('consecutive=5','consecutive=4'),('PASS: compass/stop','SKIP: compass/stop'),('4 passed','3 passed')]:
            with self.subTest(field=old),self.assertRaises(ValueError):protocol.validate(fixture().replace(old,new),'45')
        with self.assertRaises(ValueError):protocol.validate(fixture().replace(fixture().splitlines()[3]+'\n',''),'45')


if __name__=='__main__':unittest.main()
