# SPDX-License-Identifier: GPL-3.0-or-later
"""CI-only behavioral checks against the patched pinned Qt6 sensor callback."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('output',type=Path)
p.add_argument('--compiler',default='g++')
a=p.parse_args()
root=Path(__file__).resolve().parents[3]
fixture=root/'scripts/tests/android/fixtures/qt6-sensors'
manifest=json.loads((fixture/'source.json').read_text())
for name,digest in manifest['files'].items():
    if hashlib.sha256((fixture/name).read_bytes()).hexdigest()!=digest:
        raise SystemExit('Pinned Qt6 sensor fixture changed: '+name)
a.output.mkdir(parents=True,exist_ok=False)
prepared=a.output/'source'
target=prepared/'qtsensors/src/plugins/sensors/android'
target.mkdir(parents=True)
for name in manifest['files']:shutil.copyfile(fixture/name,target/name)
subprocess.run(['git','apply',str(root/'patches/qt6/android/18-android-sensor-queue-lifetime.patch')],cwd=prepared,check=True)
checker=root/'scripts/tests/android/qt5-android-sensor-callback.py'
negative=subprocess.run([sys.executable,str(checker),str(fixture/'sensoreventqueue.h'),str(a.output/'negative'),'--compiler',a.compiler],capture_output=True,text=True,timeout=30)
if negative.returncode==0 or 'FAIL' not in negative.stdout:
    raise SystemExit('Original Qt6 callback was not rejected by the behavioral negative control\n'+negative.stdout+negative.stderr)
print('Original Qt6 callback: behavioral negative control rejected',flush=True)
positive=subprocess.run([sys.executable,str(checker),str(target/'sensoreventqueue.h'),str(a.output/'positive'),'--manager',str(target/'sensormanager.cpp'),'--compiler',a.compiler],capture_output=True,text=True,timeout=30)
print(positive.stdout,end='',flush=True)
if positive.returncode:
    raise SystemExit(positive.stderr or 'Patched Qt6 sensor callback failed')
expected=('empty-negative','empty-zero','finite-burst','continuous-producer','retired-queue',
          'destroyed-backend','unpublished-queue','retire-after-post','deferred-dispatch-cleanup',
          'concurrent-retirement-cleanup','retirement-after-dispatch-stopped')
for name in expected:
    lines=[line for line in positive.stdout.splitlines() if line.startswith(name+':')]
    if len(lines)!=1 or not lines[0].endswith(' PASS'):
        raise SystemExit('Missing successful Qt6 sensor behavior: '+name)
print('Qt6 sensor callback host behaviors: 11 PASS; Android ABI and hardware require separate native evidence')
