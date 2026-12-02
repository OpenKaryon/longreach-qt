#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Export existing common app bundles with the legacy native collector."""
from pathlib import Path
import hashlib, json, shutil, sys, uuid
source=Path('/apps/build');out=Path(sys.argv[1] if len(sys.argv)>1 else '/apps/export');repo=Path('/repo')
out.mkdir()
build=json.loads((source/'build.json').read_text())
counts={'graphics-gallery':[32,0,0],'widgets-gallery':[139,0,10],
        'quick-qml-gallery':[32,0,0],'painting-lab':[17,0,0],
        'multimedia-lab':[9,0,3],'gl-heavy-gallery':[13,0,1],
        'network-gui':[2,0,2],'qt-selftest':[115,0,119]}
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
    apps.append(dict(name=name,bundle=name+'.app',bundle_id=app['bundle_id'],qt_version='4.8.7',arguments=app['arguments'],
                     expected_counts=counts[name],summary_format='smoke',required_artifacts=artifacts.get(name,[])))
for path in [repo/'scripts/run/ios-legacy/guest-run.py',repo/'scripts/run/ios-legacy/legacy-session.m',repo/'scripts/run/ios-legacy/check-rejected-identity.py',
             source/'build.json',Path('/build/sdk-inputs.json'),Path('/build/sdk-manifest.json')]:
    shutil.copyfile(path,out/path.name)
shutil.copytree(repo/'scripts/run/ios-legacy/iossim-reference',out/'iossim-reference')
licenses=out/'licenses';licenses.mkdir()
for component in ['libcxx','libcxxabi','compiler-rt']:
    shutil.copyfile(Path('/build/llvm-source')/component/'LICENSE.TXT',licenses/(component+'-LICENSE.txt'))
for path in Path('/build/qt-source-complete').glob('LICENSE*'):
    if path.is_file():shutil.copyfile(path,licenses/('Qt-'+path.name))
files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
       for p in sorted(out.rglob('*')) if p.is_file()}
manifest={'payload_id':uuid.uuid4().hex,'scope':'Same common Qt4 apps on i386 Simulator4.3; native qualification is separate. OS process exit code is unavailable; main return/PID/lifecycle are recorded.',
          'continue_after_failure':True,'files':files,'apps':apps}
(out/'payload.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Exported',len(apps),'common applications and native collector')
