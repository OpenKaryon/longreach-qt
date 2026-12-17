# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Native functional control: a valid app/main/summary must not override a
# deliberately wrong expected runtime identity. Python2.6, same network app.
from __future__ import print_function
import copy, glob, hashlib, json, os, shutil, subprocess, sys, uuid
if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

root=os.path.abspath(os.path.dirname(__file__))
original=json.load(open(os.path.join(root,'payload.json')))
item=copy.deepcopy(next(x for x in original['apps'] if x['name']=='network-gui'))
actual_version=item['qt_version']
item['qt_version']='0.0.0'
target=os.path.join(root,'negative-identity-'+uuid.uuid4().hex)
os.mkdir(target)
files={}
for name,digest in original['files'].items():
    if not (name.startswith('network-gui.app/') or name.startswith('iossim-reference/')
            or name in ['guest-run.py','legacy-session.m']):continue
    source=os.path.join(root,name)
    assert hashlib.sha256(open(source,'rb').read()).hexdigest()==digest
    destination=os.path.join(target,name)
    directory=os.path.dirname(destination)
    if not os.path.isdir(directory):os.makedirs(directory)
    shutil.copyfile(source,destination)
    if name=='network-gui.app/network-gui':os.chmod(destination,0o755)
    files[name]=digest
manifest={'payload_id':uuid.uuid4().hex,'scope':'Expected negative runtime-identity control; same unchanged network-gui binary',
          'files':files,'apps':[item]}
for key in ['qt_major','simulator_profile']:
    if key in original:manifest[key]=copy.deepcopy(original[key])
json.dump(manifest,open(os.path.join(target,'payload.json'),'w'),indent=2)
command=[sys.executable,os.path.join(target,'guest-run.py')]
status=subprocess.call(command)
paths=glob.glob(os.path.join(target,'results-*','results.json'))
assert len(paths)==1
report=json.load(open(paths[0]));assert len(report['applications'])==1
case=report['applications'][0]
native=case['application_main_return_record']
passed=(status==1 and not report['all_passed'] and not case['passed']
        and not case['runtime_identity_matches']
        and case['compiled_runtime_qt_identity']==[[actual_version,actual_version]]
        and native is not None and native['application_main_return']==0
        and native['pid']==case['session_application_pid']
        and not case['crash_reports'] and case.get('named_checks_match',True)
        and case.get('runtime_frameworks_from_requested_sdk',True)
        and case.get('runtime_SpringBoard',{}).get('matches_requested_sdk',True)
        and case['launcher_exit']==0 and case['observed_process_gone_without_collector_kill']
        and case['summary']==item['expected_counts'] and case['counts']['FAIL']==0)
result={'control_passed':bool(passed),'expected_collector_exit':1,'observed_collector_exit':status,
        'expected_wrong_qt_version':'0.0.0','actual_qt_version':actual_version,'directory':os.path.basename(target),
        'results_sha256':hashlib.sha256(open(paths[0],'rb').read()).hexdigest()}
json.dump(result,open(target+'.json','w'),indent=2)
print('Wrong expected runtime identity correctly rejected:',passed)
sys.exit(0 if passed else 1)
