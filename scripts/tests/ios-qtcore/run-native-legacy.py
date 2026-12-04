# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Python 2.6-compatible collector for the existing shared Qt5/Qt6 Core probe.
from __future__ import print_function
import os,sys,json,hashlib,plistlib,subprocess,time,signal,errno,re,uuid
root=os.path.abspath(os.path.dirname(__file__))
inputs=json.load(open(os.path.join(root,'inputs.json')))
sdk=sys.argv[1] if len(sys.argv)>1 else '/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator4.3.sdk'
expected=set(['runtime-version','llvm21-cxx23','unicode-utf8','json-roundtrip','temporary-directory','file-write-read','queued-signal-slot','timer','qthread','worker-to-main-queued-invoke','event-loop'])
sha=lambda path:hashlib.sha256(open(path,'rb').read()).hexdigest()
binary=os.path.join(root,inputs.get('probe_binary','qt5-ios-core-probe'))
assert sha(binary)==inputs['binary_sha256']
settings=plistlib.readPlist(os.path.join(sdk,'SDKSettings.plist'))
version=plistlib.readPlist(os.path.join(sdk,'System/Library/CoreServices/SystemVersion.plist'))
assert settings['CanonicalName']==inputs['sdk_settings']['CanonicalName']
assert version['ProductVersion']==inputs['sdk_runtime']['ProductVersion']
frameworks={}
for path,digest in inputs['expected_native_frameworks'].items():
    actual=sha(os.path.join(sdk,path));assert actual==digest,(path,actual,digest);frameworks[path]=actual
output=os.path.join(root,'native-'+uuid.uuid4().hex);os.mkdir(output)
temporary=os.path.join(output,'tmp');os.mkdir(temporary)
home=os.path.join(output,'home');os.mkdir(home)
env=dict(os.environ)
env.update({'DYLD_ROOT_PATH':sdk,'IPHONE_SIMULATOR_ROOT':sdk,'DYLD_PRINT_LIBRARIES':'1','DYLD_SHARED_REGION':'avoid','CFFIXED_USER_HOME':home,'HOME':home,'TMPDIR':temporary+'/'})
stdout=os.path.join(output,'stdout.txt');stderr=os.path.join(output,'stderr.txt')
start=time.time();timed_out=False
with open(stdout,'wb') as out:
    with open(stderr,'wb') as err:
        process=subprocess.Popen([binary],stdout=out,stderr=err,env=env)
        while process.poll() is None:
            if time.time()-start>45:
                timed_out=True;os.kill(process.pid,signal.SIGTERM);break
            time.sleep(0.1)
        if timed_out:
            for attempt in range(50):
                if process.poll() is not None:break
                time.sleep(0.1)
            if process.poll() is None:os.kill(process.pid,signal.SIGKILL)
        code=process.wait()
text=open(stdout,'rb').read();errors=open(stderr,'rb').read()
values=[line[7:] for line in text.splitlines() if line.startswith('RESULT ')]
result=json.loads(values[0]) if len(values)==1 else None
loaded=re.findall(r'^dyld: loaded: (.+)$',errors,re.M)
matched={}
for framework in ['Foundation.framework','CoreFoundation.framework','UIKit.framework']:
    matches=[path for path in loaded if framework+'/' in path]
    matched[framework]=bool(matches) and all(os.path.realpath(path).startswith(os.path.realpath(sdk)+os.sep) for path in matches)
gone=False
try:os.kill(process.pid,0)
except OSError as error:gone=error.errno==errno.ESRCH
passed=False
if result is not None:
    checks=result.get('checks',[])
    passed=(not timed_out and code==0 and gone and result.get('passed') is True
        and result.get('qt_version')==inputs['qt'] and result.get('compiler','').startswith('21.')
        and len(checks)==len(expected) and set(item['name'] for item in checks)==expected
        and all(item['passed'] is True for item in checks) and all(matched.values()))
record={'passed':passed,'kind':'legacy-headless-Simulator-root-Core-control','binary_sha256':inputs['binary_sha256'],
    'sdk':sdk,'SDKSettings':settings,'runtime_SystemVersion':version,'framework_hashes':frameworks,
    'host_sw_vers':subprocess.Popen(['/usr/bin/sw_vers','-productVersion'],stdout=subprocess.PIPE).communicate()[0].strip(),
    'process_pid':process.pid,'OS_exit_code':code,'pid_gone':gone,'timed_out_or_killed':timed_out,
    'elapsed_seconds':time.time()-start,'result':result,'loaded_libraries':loaded,'runtime_frameworks_from_requested_sdk':matched,
    'stdout_sha256':sha(stdout),'stderr_sha256':sha(stderr),
    'scope':'Core only; no GUI/application lifecycle/device qualification. Exact SDK framework hashes and dyld paths are required.'}
json.dump(record,open(os.path.join(output,'native.json'),'w'),indent=2)
open(os.path.join(root,'latest-native-path.txt'),'w').write(output+'\n')
print('NATIVE_CORE_RESULT',json.dumps({'passed':passed,'exit':code,'pid_gone':gone,'timed_out':timed_out,'output':output}))
sys.exit(0 if passed else 1)
