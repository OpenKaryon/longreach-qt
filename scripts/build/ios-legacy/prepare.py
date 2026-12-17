#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Prepare pinned legacy Qt sources and explicit legacy compiler drivers."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import runpy
import shutil
import subprocess
import sys

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

generation = sys.argv[1]
inputs = json.loads(Path('/inputs/build-inputs.json').read_text())
select_profile = runpy.run_path(str(Path(__file__).with_name('target.py')))['select_profile']
target = select_profile(generation, inputs['sdk_version'], inputs.get('target_platform', 'simulator'), inputs['architecture'])
version, architecture = target['version'], target['architecture']
device = target['platform'] == 'device'
work = Path('/work')
repo = Path('/repo')
sdk = Path(target['sdk_path'])
if generation == 'qt6' and not device:
    original = work / 'sdk-original'
    if not original.exists():
        original.mkdir()
        subprocess.run(['tar', '-xJf', '/inputs/sdk50.tar.xz', '-C', str(original)], check=True)
        shutil.copytree(original, work / 'sdk', symlinks=True)
        sdk = work / 'sdk/iPhoneSimulator5.0.sdk'
        report = json.loads(Path('/inputs/snow-host-inputs.json').read_text())
        for entry in report['files']:
            provider = Path('/build/host') / entry['path'].lstrip('/')
            destination = sdk / entry['path'].lstrip('/')
            if not destination.exists() and not destination.is_symlink():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(provider, destination)
        resolved = []
        optional_aliases = []
        for path in sdk.rglob('*'):
            if not path.is_symlink() or not path.readlink().is_absolute():
                continue
            link_target = path.readlink()
            provider = Path('/build/host') / str(link_target).lstrip('/')
            if not provider.is_file():
                relative = path.relative_to(sdk).as_posix()
                if (relative == 'usr/lib/libCRFSuite0.10.dylib'
                        and str(link_target).startswith('/BinaryCache/CRFSuite_Sim/')
                        and link_target.name == 'libCRFSuite.dylib'):
                    # Original SDK packaging alias to Apple's build machine;
                    # retained by the qualified SDK and unused by these links.
                    optional_aliases.append({'path': relative, 'target': str(link_target)})
                    continue
                raise SystemExit('Missing original SDK5 host provider: ' + str(link_target))
            path.unlink()
            shutil.copyfile(provider, path)
            resolved.append({'path': str(path.relative_to(sdk)), 'host_path': str(link_target)})
        (work / 'sdk5-provider-resolution.json').write_text(json.dumps({'resolved': resolved, 'unresolved_optional_aliases': optional_aliases}, indent=2) + '\n')
    sdk = work / 'sdk/iPhoneSimulator5.0.sdk'
settings = plistlib.loads((sdk / 'SDKSettings.plist').read_bytes())
assert settings['Version'] == version
assert settings['CanonicalName'] == target['sdk_canonical_name']

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()

provider_roots = [Path('/build/sdk'), Path('/build/sdk-original'), Path('/build/host')]
if generation == 'qt6' and not device:
    provider_roots += [work / 'sdk', work / 'sdk-original']
providers = {str(path): sha(path) for root in provider_roots for path in sorted(root.rglob('*')) if path.is_file()}
provider_ledger = work / 'providers-before-build.json'
if provider_ledger.exists():
    assert json.loads(provider_ledger.read_text()) == providers, 'Providers changed during SDK build'
else:
    provider_ledger.write_text(json.dumps(providers, indent=2) + '\n')

modules = ['qtsvg', 'qtimageformats', 'qtdeclarative']
if generation == 'qt5':
    modules += ['qtquickcontrols2', 'qtgraphicaleffects']
else:
    modules = ['qtsvg', 'qtimageformats', 'qtshadertools', 'qtdeclarative', 'qt5compat', 'qtscxml', 'qtpositioning']
modules += ['qtmultimedia', 'qtspeech', 'qtlocation', 'qtwebsockets', 'qtwebchannel',
            'qtconnectivity', 'qtsensors', 'qtremoteobjects', 'qtnetworkauth', 'qt3d',
            'qtcharts', 'qtdatavis3d']
if generation == 'qt5':
    modules += ['qtserialbus', 'qtscxml', 'qtscript', 'qtxmlpatterns', 'qtgamepad', 'qtpurchasing']
source = work / 'sources'
marker = work / 'sources-prepared.json'
if not marker.exists():
    if source.exists():
        raise SystemExit('Incomplete source preparation retained for investigation')
    source.mkdir()
    archive = {'qt5': 'qt-everywhere-opensource-src-5.15.19.tar.xz',
               'qt6': 'qt-everywhere-src-6.8.5.tar.xz'}[generation]
    root = {'qt5': 'qt-everywhere-src-5.15.19', 'qt6': 'qt-everywhere-src-6.8.5'}[generation]
    subprocess.run(['tar', '-xJf', '/downloads/' + archive, '-C', str(source),
                    '--strip-components=1', *[root + '/' + name for name in ['qtbase', *modules]]], check=True)
    selected = {'qtbase', *modules}
    def apply(path):
        # Common series can include repositories outside this kit.
        command = ['git', 'apply', *['--include=' + name + '/*' for name in sorted(selected)], str(path)]
        subprocess.run(command, cwd=source, check=True)
    for path in sorted((repo / 'patches' / generation / 'all').glob('*.patch')):
        apply(path)
    if generation == 'qt5':
        apply(repo / 'patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch')
        apply(repo / 'patches/qt5/macos-llvm/01-qtscript-use-ceil-helper.patch')
    for series in (['ios'] if generation == 'qt6' else []) + ['ios-legacy-core', 'ios-legacy-gui', 'ios-legacy-modules']:
        for path in sorted((repo / 'patches' / generation / series).glob('*.patch')):
            apply(path)
    marker.write_text(json.dumps({'generation': generation, 'modules': modules}, indent=2) + '\n')

bindir = work / 'bin'
bindir.mkdir(exist_ok=True)
for language, compiler in [('c', 'clang'), ('cxx', 'clang++')]:
    cxx_flags = '-stdlib=libc++ -nostdinc++ -isystem /build/runtime/include/c++/v1' if language == 'cxx' else ''
    if language == 'cxx' and generation == 'qt6':
        cxx_flags += ' -faligned-allocation'
    gcc = '-Wl,/build/host/usr/lib/libgcc_s.1.dylib' if generation == 'qt6' and not device else '-lgcc_s.1'
    compat_flags = ' -I/build/compat-headers' if device else ''
    builtins_flag = ' -Wl,/build/runtime/lib/liblongreach-builtins.a' if device else ''
    driver = f'''#!/bin/bash
set -euo pipefail
unset MACOSX_DEPLOYMENT_TARGET
action=link
kind=executable
objc_flags=()
for arg in "$@"; do
    case "$arg" in
        *.m|*.mm|objective-c|objective-c++) objc_flags=(-fblocks -fobjc-abi-version=2 -fobjc-legacy-dispatch);;
        -c|-E|-S|-fsyntax-only|-M|-MM|-dump*|-print*|--version|--help|-###) action=compile;;
        -dynamiclib|-shared|-bundle) kind=library;;
    esac
done
extra=()
if [ "$action" = link ]; then
    extra=(-fuse-ld=/opt/tiger-toolchain/bin/i386-apple-darwin8-ld -mlinker-version=450 -nostdlib)
    if [ "$kind" = executable ]; then extra+=(-Wl,-no_pie -Wl,{sdk}/usr/lib/crt1.o); fi
    extra+=(-Wl,/build/runtime/lib/emutls.o -Wl,/build/runtime/lib/cxa_thread_atexit.o
            -Wl,/build/runtime/lib/libc++.a -Wl,/build/runtime/lib/libc++abi.a{builtins_flag} -lSystem {gcc})
    if [ -f /work/tls/lib/liblongreach-atomic.a ]; then extra+=(-Wl,/work/tls/lib/liblongreach-atomic.a); fi
fi
exec /opt/llvm-21/bin/{compiler} --target={target['triple']} \\
    -isysroot {sdk} -fno-blocks -femulated-tls -D_DARWIN_C_SOURCE{compat_flags} "${{objc_flags[@]}}" {cxx_flags} "$@" "${{extra[@]}}"
'''
    path = bindir / ('legacy-' + language)
    path.write_text(driver)
    path.chmod(0o755)

toolchain = f'''set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR {architecture})
set(CMAKE_OSX_SYSROOT {sdk} CACHE PATH "Original legacy SDK plus original host providers" FORCE)
set(CMAKE_OSX_ARCHITECTURES {architecture} CACHE STRING "Simulator ABI" FORCE)
set(CMAKE_OSX_DEPLOYMENT_TARGET {version} CACHE STRING "Qualified experimental profile" FORCE)
set(CMAKE_C_COMPILER /work/bin/legacy-c)
set(CMAKE_CXX_COMPILER /work/bin/legacy-cxx)
set(CMAKE_OBJC_COMPILER /work/bin/legacy-c)
set(CMAKE_OBJCXX_COMPILER /work/bin/legacy-cxx)
set(CMAKE_ASM_COMPILER /work/bin/legacy-c)
foreach(lang C CXX OBJC OBJCXX ASM)
    set(CMAKE_${{lang}}_COMPILER_TARGET {target['triple']})
endforeach()
set(CMAKE_AR /opt/llvm-21/bin/llvm-ar)
set(CMAKE_RANLIB /opt/llvm-21/bin/llvm-ranlib)
set(CMAKE_LINKER /opt/tiger-toolchain/bin/i386-apple-darwin8-ld)
set(CMAKE_INSTALL_NAME_TOOL /opt/tiger-toolchain/bin/i386-apple-darwin8-install_name_tool)
set(CMAKE_STRIP /opt/llvm-21/bin/llvm-strip)
set(CMAKE_NM /opt/llvm-21/bin/llvm-nm)
set(CMAKE_FIND_ROOT_PATH {sdk} /work/{generation}-sdk /work/{generation}-build /work/tls)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
foreach(kind LIBRARY INCLUDE PACKAGE)
    set(CMAKE_FIND_ROOT_PATH_MODE_${{kind}} ONLY)
endforeach()
'''
(work / 'legacy.cmake').write_text(toolchain)
if generation == 'qt5':
    base = source / 'qtbase'
    spec = base / 'mkspecs' / target['qmake_spec']
    (spec / 'features').mkdir(parents=True, exist_ok=True)
    for feature in ['default_pre', 'default_post']:
        (spec / 'features' / (feature + '.prf')).write_text(f'include({base}/mkspecs/features/{feature}.prf)\n')
    shutil.copyfile(base / 'mkspecs/macx-ios-clang/qplatformdefs.h', spec / 'qplatformdefs.h')
    conf = '''include(../common/ios.conf)
include(../common/gcc-base-mac.conf)
include(../common/clang.conf)
include(../common/clang-mac.conf)
include(../common/uikit/clang.conf)
include(../common/uikit/qmake.conf)
CONFIG -= sdk app_bundle asset_catalogs rez
CONFIG += simulator objective_c
QMAKE_MAC_SDK = iphonesimulator
QMAKE_MAC_SDK_PATH = @SDK@
QMAKE_MAC_SDK_VERSION = @VERSION@
QMAKE_IOS_DEPLOYMENT_TARGET = @VERSION@
QMAKE_APPLE_SIMULATOR_ARCHS = i386
QMAKE_APPLE_DEVICE_ARCHS = i386
QMAKE_CC = /work/bin/legacy-c
QMAKE_CXX = /work/bin/legacy-cxx
QMAKE_LINK = $$QMAKE_CXX
QMAKE_LINK_SHLIB = $$QMAKE_CXX
QMAKE_OBJECTIVE_CFLAGS += -fblocks -fobjc-abi-version=2 -fobjc-legacy-dispatch
QMAKE_AR = /opt/llvm-21/bin/llvm-ar cqs
QMAKE_RANLIB = /opt/llvm-21/bin/llvm-ranlib
QMAKE_NM = /opt/llvm-21/bin/llvm-nm -P
QMAKE_STRIP = /opt/llvm-21/bin/llvm-strip
DEFINES += _DARWIN_C_SOURCE
QMAKE_CFLAGS_ARCH_HASWELL = -march=core-avx2
load(qt_config)
'''
    if device:
        conf = conf.replace('CONFIG -= sdk app_bundle asset_catalogs rez',
                            'CONFIG -= sdk app_bundle asset_catalogs rez simulator')
        conf = conf.replace('CONFIG += simulator objective_c', 'CONFIG += device iphoneos objective_c')
        conf = conf.replace('QMAKE_MAC_SDK = iphonesimulator', 'QMAKE_MAC_SDK = iphoneos')
        conf = conf.replace('QMAKE_APPLE_SIMULATOR_ARCHS = i386', 'QMAKE_APPLE_SIMULATOR_ARCHS =')
        conf = conf.replace('QMAKE_APPLE_DEVICE_ARCHS = i386', 'QMAKE_APPLE_DEVICE_ARCHS = ' + architecture)
        conf = conf.replace('QMAKE_CFLAGS_ARCH_HASWELL = -march=core-avx2\n', '')
    (spec / 'qmake.conf').write_text(conf.replace('@SDK@', str(sdk)).replace('@VERSION@', version))
print('Prepared pinned legacy sources, original providers and compiler drivers:', generation)
