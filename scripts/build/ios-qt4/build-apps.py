#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build unchanged common applications against the installed legacy iOS SDK."""
from pathlib import Path
import hashlib, json, os, plistlib, re, subprocess, sys, uuid

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')


def make_command():
    jobs = os.environ.get('PARALLEL_JOBS', '3')
    if not re.fullmatch(r'[1-9][0-9]?', jobs) or int(jobs) > 32:
        raise ValueError('PARALLEL_JOBS must be between 1 and 32')
    return ['make', '-j' + jobs]


make = make_command()
repo=Path('/repo')
inputs=json.loads(Path('/build/sdk-inputs.json').read_text())
version=inputs.get('sdk_version','4.3')
platform=inputs.get('target_platform','simulator')
architecture=inputs.get('architecture','i386')
assert platform in ['simulator','device']
assert architecture in (['i386'] if platform=='simulator' else ['armv6','armv7'])
spec_name='macx-ios'+('device' if platform=='device' else 'simulator')+'-longreach-llvm'
assert version in ['3.2','4.3']
assert os.environ.get('IOS_SDK_VERSION',version)==version
family=2 if version=='3.2' else 1
prefix=Path(os.environ.get('LONGREACH_QT4_PREFIX', '/build/qt4-complete'))
output=Path(sys.argv[1])
names=sys.argv[2:] or ['graphics-gallery']
assert not output.exists()
output.mkdir()
driver=Path('/build/bin/ios4-cxx')
def run(command, cwd, log):
    with log.open('wb') as stream:
        result=subprocess.run(list(map(str,command)),cwd=cwd,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_text()[-14000:])
        raise SystemExit(result.returncode)
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def tree_digest(root):
    entries={p.relative_to(root).as_posix():digest(p) for p in sorted(root.rglob('*')) if p.is_file()}
    return {'files':len(entries),'sha256':hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()}

objects=output/'glue'
objects.mkdir()
run([driver,'-std=c++23','-O2','-Dmain=longreachRecordedMain','-c','/repo/scripts/build/ios-qt4/application-entry.cpp','-o',objects/'recorded-main.o'],objects,objects/'recorded-main.log')
run([driver,'-std=c++23','-O2','-fblocks','-fobjc-abi-version=2','-fobjc-legacy-dispatch','-c','/repo/scripts/build/ios-qt4/uikit-entry.mm','-o',objects/'uikit-entry.o'],objects,objects/'uikit-entry.log')
imports=objects/'imports.cpp'
imports.write_text('#include <QtPlugin>\nQ_IMPORT_PLUGIN(UIKit)\nQ_IMPORT_PLUGIN(qsvg)\nQ_IMPORT_PLUGIN(qico)\n')
run([driver,'-std=c++23','-O2','-DQ_OS_IOS','-I'+str(prefix/'include'),'-I'+str(prefix/'include/QtCore'),'-c',imports,'-o',objects/'imports.o'],objects,objects/'imports.log')
link=objects/'app-link'
link.write_text('#!/bin/bash\nexec /build/bin/ios4-cxx '+' '.join(str(objects/name) for name in ['recorded-main.o','uikit-entry.o','imports.o'])+' "$@"\n')
link.chmod(0o755)
records=[]
bundle_run=uuid.uuid4().hex
for name in names:
    project=repo/'tests'/name/(name+'.pro')
    assert project.is_file()
    build=output/(name+'-build')
    build.mkdir()
    bundle=output/(name+'.app')
    bundle.mkdir()
    arguments=[prefix/'bin/qmake','-spec',prefix/'mkspecs'/spec_name,project,'-after',
        'QMAKE_CXXFLAGS+=-std=gnu++23','DEFINES+=main=longreachAppMain',
        'QMAKE_LINK='+str(link),'CONFIG-=app_bundle incremental',
        'QT+=declarative opengl',
        'LIBS+= '+str(prefix/'plugins/platforms/libquikit.a')+' '+str(prefix/'plugins/imageformats/libqsvg.a')+' '+str(prefix/'plugins/imageformats/libqico.a')+
        ' -framework CoreText -framework OpenGLES -framework UIKit -framework QuartzCore -framework CoreGraphics -framework Foundation -framework CoreFoundation -framework Security -lobjc']
    run(arguments,build,build/'qmake.log')
    run(make,build,build/'build.log')
    binary=bundle/name
    binary.write_bytes((build/name).read_bytes())
    binary.chmod(0o755)
    info=dict(CFBundleIdentifier='org.openkaryon.longreach-qt.qt4.'+bundle_run+'.'+name,
        CFBundleExecutable=name,CFBundleName=name,CFBundlePackageType='APPL',CFBundleVersion='1',
        CFBundleSupportedPlatforms=['iPhoneOS' if platform=='device' else 'iPhoneSimulator'],MinimumOSVersion=version,LSRequiresIPhoneOS=True,
        UIDeviceFamily=[family],UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'])
    (bundle/'Info.plist').write_bytes(plistlib.dumps(info))
    run(['/opt/llvm-21/bin/llvm-readobj','--file-headers','--macho-version-min','--needed-libs',binary],build,output/(name+'-macho.txt'))
    metadata=(output/(name+'-macho.txt')).read_text()
    if architecture=='i386':
        assert 'Format: Mach-O 32-bit i386' in metadata and 'Arch: i386' in metadata
    else:
        subtype='ARM_V6' if architecture=='armv6' else 'ARM_V7'
        assert 'Format: Mach-O arm' in metadata and 'CPU_SUBTYPE_'+subtype+' ' in metadata
    assert 'MH_NOUNDEFS' in metadata and 'FileType: Executable' in metadata
    macho_version=re.search(r'Cmd: LC_VERSION_MIN_IPHONEOS\s+Size: \d+\s+Version: (\S+)\s+SDK: (\S+)',metadata)
    assert macho_version and macho_version.groups()==(version,version), name
    run(['/opt/llvm-21/bin/llvm-nm','--undefined-only',binary],build,output/(name+'-undefined-symbols.txt'))
    if version=='3.2':
        assert not re.search(r'\$(UNIX2003|INODE64|1050)',(output/(name+'-undefined-symbols.txt')).read_text()),name
    records.append(dict(name=name,bundle_id=info['CFBundleIdentifier'],executable_sha256=digest(binary),project_sha256=digest(project),
        arguments=['-platform','UIKit','--qt-checks-only' if name=='qt-selftest' else '--selftest'],native_execution='NOT_RUN'))
    print('Built same shared application:',name,flush=True)
(output/'build.json').write_text(json.dumps(dict(apps=records,bundle_run=bundle_run,source_base=os.environ['LONGREACH_SOURCE_HEAD'],
    target_platform=platform,architecture=architecture,
    scope='Fresh installed-SDK common app build; unsigned device preparation or separate Simulator qualification',compiler_sha256=digest(Path('/opt/llvm-21/bin/clang')),
    common_tests_tree=tree_digest(repo/'tests'),
    artifact_helper_sha256=digest(repo/'tests/common/artifacts.h'),
    installed_headers_tree=tree_digest(prefix/'include'),
    libraries={str(p.relative_to(prefix)):digest(p) for p in sorted(prefix.rglob('*.a'))},
    tls_libraries={p.name:digest(p) for p in sorted(Path('/build/tls/lib').glob('*.a'))},
    host_tools={name:digest(prefix/'bin'/name) for name in ['qmake','moc','rcc','uic']},
    glue={str(p):digest(p) for p in [Path('/repo/scripts/build/ios-qt4/application-entry.cpp'),Path('/repo/scripts/build/ios-qt4/uikit-entry.mm')]}),indent=2)+'\n')
