# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate five input-matched compass samples; no physical accuracy claim."""
import argparse
import math
from pathlib import Path
import re

HEADINGS=('0','45','90','180','270')
MAGNETIC={'0':(0,20,-40),'45':(-20,20,-40),'90':(-20,0,-40),'180':(0,-20,-40),'270':(20,0,-40)}


def validate(text,heading):
    if heading not in HEADINGS: raise ValueError('Invalid compass heading')
    checks=re.findall(r'^(PASS|FAIL|SKIP): (.+?)\s*$',text,re.M)
    if checks != [('PASS','compass/'+name) for name in ('native-backends','native-streams','known-heading','stop')]:
        raise ValueError('Compass requires four ordered passing checks')
    if re.findall(r'^---- [^\r\n]*',text,re.M) != ['---- compass-heading: 4 passed, 0 failed, 0 skipped ----']:
        raise ValueError('Compass summary differs from four checks')
    counts=re.findall(r'^OBSERVE: compass/counts - expected=(\d+) acceleration_samples=(\d+) magnetic_samples=(\d+) compass_samples=(\d+) consecutive=(\d+)\s*$',text,re.M)
    if len(counts)!=1 or counts[0][0]!=heading or min(map(int,counts[0][1:4]))<1 or int(counts[0][3])<5 or counts[0][4]!='5':
        raise ValueError('Compass requires five consecutive native samples')
    samples=re.findall(r'^OBSERVE: compass/sample - ([^\r\n]*)',text,re.M)
    if len(samples)!=5: raise ValueError('Compass requires exactly five measured samples')
    elapsed=-1
    for line in samples:
        fields=dict(item.split('=',1) for item in line.split())
        if set(fields)!= {'expected','azimuth','calibration','accel','magnetic','elapsed_ms','native_stamp'} or fields['expected']!=heading:
            raise ValueError('Compass sample direction/fields differ')
        angle,calibration=map(float,(fields['azimuth'],fields['calibration']))
        if not math.isfinite(angle) or abs((angle-int(heading)+180)%360-180)>2 or not math.isfinite(calibration) or not 0<=calibration<=1:
            raise ValueError('Compass heading/calibration outside diagnostic bounds')
        for key,wanted,tol in [('accel',(0,0,9.81),0.2),('magnetic',tuple(v*1e-6 for v in MAGNETIC[heading]),0.2e-6)]:
            values=list(map(float,fields[key].split(':')))
            if len(values)!=3 or any(not math.isfinite(a) or abs(a-b)>tol for a,b in zip(values,wanted)):
                raise ValueError('Compass native vectors differ from requested inputs')
        now=int(fields['elapsed_ms']);stamp=int(fields['native_stamp'])
        if now<elapsed or now<0 or stamp<0: raise ValueError('Invalid compass sample times')
        elapsed=now


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stdout',type=Path)
    parser.add_argument('--heading',choices=HEADINGS,required=True)
    args=parser.parse_args(argv)
    try: validate(args.stdout.read_text(encoding='utf-8-sig'),args.heading)
    except (OSError,ValueError,KeyError) as error: parser.exit(1,str(error)+'\n')
    print('Compass: four checks and five input-matched samples; physical calibration/timestamps unqualified')


if __name__=='__main__': main()
