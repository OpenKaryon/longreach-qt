#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Package the existing common apps for ARM ABI preparation, never installation."""
from pathlib import Path
import hashlib,json,plistlib,shutil,sys
if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

repo=Path('/repo');source=Path('/apps/build');out=Path(sys.argv[1] if len(sys.argv)>1 else '/apps/export')
inputs=json.loads(Path('/build/sdk-inputs.json').read_text());build=json.loads((source/'build.json').read_text())
assert inputs['target_platform']=='device' and inputs['architecture'] in ['armv6','armv7']
assert build['target_platform']=='device' and build['architecture']==inputs['architecture']
out.mkdir();apps=[]
for app in build['apps']:
    name=app['name'];bundle=source/(name+'.app');info=plistlib.loads((bundle/'Info.plist').read_bytes())
    assert info['CFBundleSupportedPlatforms']==['iPhoneOS'] and info['MinimumOSVersion']==inputs['sdk_version']
    assert info['CFBundleExecutable']==name and not (bundle/'_CodeSignature').exists()
    shutil.copytree(bundle,out/bundle.name)
    for suffix in ['-macho.txt','-undefined-symbols.txt']:
        shutil.copyfile(source/(name+suffix),out/(name+suffix))
    logs=out/'build-logs'/name;logs.mkdir(parents=True)
    for path in (source/(name+'-build')).glob('*.log'):shutil.copyfile(path,logs/path.name)
    apps.append(dict(name=name,bundle=bundle.name,executable_sha256=app['executable_sha256'],project_sha256=app['project_sha256'],target_execution='NOT_RUN'))
for path in [source/'build.json',Path('/build/sdk-inputs.json'),Path('/build/sdk-manifest.json'),Path('/build/sdk-provider-resolution.json')]:
    shutil.copyfile(path,out/path.name)
licenses=out/'licenses';licenses.mkdir()
for component in ['libcxx','libcxxabi','compiler-rt']:
    shutil.copyfile(Path('/build/licenses')/(component+'-LICENSE.txt'),licenses/(component+'-LICENSE.txt'))
shutil.copytree('/build/tls/share/licenses/legacy-tls',licenses/'legacy-tls')
for path in Path('/build/qt-source-complete').glob('LICENSE*'):
    if path.is_file():shutil.copyfile(path,licenses/('Qt-'+path.name))
files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file()}
(out/'payload.json').write_text(json.dumps(dict(target_platform='device',architecture=inputs['architecture'],SDK_version=inputs['sdk_version'],SDK_fingerprint=inputs['fingerprint'],apps=apps,files=files,scope='Same common apps: compile/link/unsigned package preparation only. No signing, installation, target execution, native API/UI/hardware or physical-device qualification.'),indent=2)+'\n')
print('Exported',len(apps),'common unsigned ARM app bundles; target execution NOT_RUN')
