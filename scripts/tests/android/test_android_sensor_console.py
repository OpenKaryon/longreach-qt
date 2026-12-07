# SPDX-License-Identifier: GPL-3.0-or-later
"""Recorded console success/readback regressions; no network or emulator."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('sensor_console',Path(__file__).resolve().parents[2]/'run/android/android-sensor-inputs.py')
sensors=importlib.util.module_from_spec(spec);spec.loader.exec_module(sensors)


class Stream:
    def __init__(self,replies):self.replies=io.BytesIO(replies);self.commands=[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def readline(self,size):return self.replies.readline(size)
    def write(self,data):self.commands.append(data)
    def flush(self):pass


class Connection:
    def __init__(self,stream):self.stream=stream
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def settimeout(self,value):pass
    def makefile(self,mode):return self.stream


class SensorConsole(unittest.TestCase):
    def exercise(self,profile='api21-compass',heading='45',authenticated=False,bad_readback=False):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);port=5580 if profile=='api10' else 5582
            raw=json.dumps({'run_id':'fixture','arguments':['-port',str(port)]}).encode()
            sha=hashlib.sha256(raw).hexdigest();(root/'host-process-request.json').write_bytes(raw)
            (root/'host-process-owner.json').write_text(json.dumps({'request_sha256':sha,'run_id':'fixture','contained_before_start':True}))
            lines=['Android Console: '+('authentication required' if authenticated else 'type help'),'OK']
            if authenticated:lines+=['Android Console: type help','OK']
            for sensor,values in sensors.settings_for(heading):
                chosen=':'.join(map(str,values));after='0:0:0' if bad_readback else chosen
                lines += [sensor+' = 0:0:0','OK','OK',sensor+' = '+after,'OK']
            stream=Stream(('\n'.join(lines)+'\n').encode());token=root/'console-token';token.write_text('fixture_token')
            with patch.object(sensors.socket,'create_connection',return_value=Connection(stream)) as connect:
                if bad_readback:
                    with self.assertRaisesRegex(ValueError,'readback differs'):
                        sensors.apply(root,sha,profile,heading,token_file=token)
                    self.assertFalse((root/'native-sensor-inputs.json').exists())
                    self.assertEqual(json.loads((root/'native-sensor-console-failed.json').read_text())['status'],'failed')
                else:
                    record=sensors.apply(root,sha,profile,heading,token_file=token)
                    self.assertEqual(record['status'],'applied-and-readback-verified')
                    if profile=='api21-compass':sensors.validate_record(record,sha,heading)
                    self.assertEqual(len(record['settings']),2)
                connect.assert_called_once_with(('127.0.0.1',port),timeout=3)
                return stream.commands

    def test_api10_default_keeps_legacy_nonparallel_vectors_and_port(self):self.exercise('api10')
    def test_stock_console_applies_and_reads_all_five_directions(self):
        for heading in sensors.HEADINGS:
            commands=self.exercise(heading=heading,authenticated=True)
            self.assertEqual(commands[0],b'auth fixture_token\n')
            self.assertEqual(sum(command.startswith(b'sensor set') for command in commands),2)
    def test_wrong_readback_is_a_failed_input_attempt(self):self.exercise(bad_readback=True)


if __name__=='__main__':unittest.main()
