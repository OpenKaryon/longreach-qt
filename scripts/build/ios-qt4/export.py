#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Export existing common app bundles with the legacy native collector."""
from pathlib import Path
import hashlib, importlib.util, json, os, plistlib, shutil, sys, uuid
if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

source=Path('/apps/build');out=Path(sys.argv[1] if len(sys.argv)>1 else '/apps/export');repo=Path('/repo')
inputs=json.loads(Path('/build/sdk-inputs.json').read_text())
if inputs.get('target_platform')=='device':
    import runpy
    runpy.run_path(str(Path(__file__).with_name('export-device.py')),run_name='__main__')
    raise SystemExit(0)
out.mkdir()
version=inputs.get('sdk_version','4.3')
sdk=Path('/build/sdk')/('iPhoneSimulator'+version+'.sdk')
settings=plistlib.loads((sdk/'SDKSettings.plist').read_bytes())
runtime=plistlib.loads((sdk/'System/Library/CoreServices/SystemVersion.plist').read_bytes())
assert settings['Version']==runtime['ProductVersion']==version
build=json.loads((source/'build.json').read_text())
spec=importlib.util.spec_from_file_location('qt4_native_expectations',repo/'scripts/run/ios-legacy/expectations.py')
expectations=importlib.util.module_from_spec(spec);spec.loader.exec_module(expectations)
checks,expectation_provenance=expectations.profile('qt4',version)
counts={name:expectations.counts(value) for name,value in checks.items()}
artifacts={'graphics-gallery':['graphics-gallery-pages.png','graphics-shaped-window.png'],
           'widgets-gallery':['widgets-gallery-pages.png','widgets-gallery-compact.png'],'quick-qml-gallery':['qml-gallery-pages.png','qml-gallery-compact.png'],
           'painting-lab':['painting-lab-pages.png'],'multimedia-lab':['multimedia-lab-pages.png'],
           'gl-heavy-gallery':['gl-gallery-frame.png']}
apps=[]
for app in build['apps']:
    name=app['name']; assert name in counts
    shutil.copytree(source/(name+'.app'),out/(name+'.app'))
    shutil.copyfile(source/(name+'-macho.txt'),out/(name+'-macho.txt'))
    logs=out/'build-logs'/name;logs.mkdir(parents=True)
    for path in (source/(name+'-build')).glob('*.log'):shutil.copyfile(path,logs/path.name)
    arguments = list(app['arguments'])
    if name == 'network-gui':
        # Its short selftest can exit before the legacy session reports launch.
        # The existing entry wrapper records this bounded post-main grace.
        arguments.append('--longreach-return-grace-ms=500')
    apps.append(dict(name=name,bundle=name+'.app',bundle_id=app['bundle_id'],qt_version='4.8.7',arguments=arguments,
                     expected_counts=counts[name],expected_checks=checks[name],summary_format='smoke',required_artifacts=artifacts.get(name,[])))
for path in [repo/'scripts/run/ios-legacy/guest-run.py',repo/'scripts/run/ios-legacy/legacy-session.m',repo/'scripts/run/ios-legacy/check-rejected-identity.py',
             source/'build.json',Path('/build/sdk-inputs.json'),Path('/build/sdk-manifest.json')]:
    shutil.copyfile(path,out/path.name)
shutil.copytree(repo/'scripts/run/ios-legacy/iossim-reference',out/'iossim-reference')
licenses=out/'licenses';licenses.mkdir()
for component in ['libcxx','libcxxabi','compiler-rt']:
    source_license=Path('/build/licenses')/(component+'-LICENSE.txt')
    if not source_license.exists():source_license=Path('/build/llvm-source')/component/'LICENSE.TXT'
    shutil.copyfile(source_license,licenses/(component+'-LICENSE.txt'))
shutil.copytree('/build/tls/share/licenses/legacy-tls',licenses/'legacy-tls')
for path in Path('/build/qt-source-complete').glob('LICENSE*'):
    if path.is_file():shutil.copyfile(path,licenses/('Qt-'+path.name))
files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
       for p in sorted(out.rglob('*')) if p.is_file()}
manifest={'payload_id':uuid.uuid4().hex,'scope':'Same common Qt4 apps on i386 Simulator'+version+'; native qualification is separate. OS process exit code is unavailable; main return/PID/lifecycle are recorded.',
          'continue_after_failure':True,'files':files,'apps':apps,
          'native_expectation_provenance':expectation_provenance}
manifest['simulator_profile']={
    'sdk_version':version,'runtime_build':runtime['ProductBuildVersion'],
    'sdk_path':os.environ.get('IOS_NATIVE_SDK_PATH','/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator'+version+'.sdk'),
    'developer_directory':os.environ.get('IOS_NATIVE_DEVELOPER_DIRECTORY','/Developer'),
    'application_data_version':os.environ.get('IOS_APPLICATION_DATA_VERSION',version),
    'device_family':2 if version=='3.2' else 1,
    'runtime_service_sha256':{'SpringBoard':hashlib.sha256((sdk/'System/Library/CoreServices/SpringBoard.app/SpringBoard').read_bytes()).hexdigest()},
    'runtime_framework_sha256':{name:hashlib.sha256((sdk/('System/Library/Frameworks/'+name+'.framework/'+name)).read_bytes()).hexdigest()
                              for name in ['Foundation','CoreFoundation','UIKit','OpenGLES']}}
(out/'payload.json').write_text(json.dumps(manifest,indent=2)+'\n')
for filename, focused in expectations.audio_output_payloads(manifest).items():
    (out / filename).write_text(json.dumps(focused, indent=2) + '\n')
print('Exported',len(apps),'common applications and native collector')
