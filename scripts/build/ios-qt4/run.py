#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Build the experimental LLVM21/Qt4 i386 iOS4.3 Simulator kit, offline."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, re, subprocess, uuid

ROOT=Path(__file__).resolve().parents[3]
LABEL='org.openkaryon.longreach-qt.ios-examples'
SOURCES={'qt-everywhere-opensource-src-4.8.7.tar.gz':'e2882295097e47fe089f8ac741a95fef47e0a73a3f3cdf21b56990638f626ea0',
         'llvm-project-21.1.8.src.tar.xz':'4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142'}
def sha(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda:stream.read(1024*1024),b''):value.update(data)
    return value.hexdigest()
def output(*args):return subprocess.check_output(args,text=True).strip()
def run(command,log):
    print('Running',command[0],'; log:',log,flush=True)
    with log.open('x',encoding='utf-8') as stream:
        result=subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise SystemExit('Build failed; container/cache/log retained: '+str(log))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',choices=['toolchain','sdk','examples','all'],default='all')
    parser.add_argument('--downloads',type=Path,default=ROOT/'downloads')
    parser.add_argument('--sdk-archive',type=Path)
    parser.add_argument('--sdk-sha256')
    parser.add_argument('--host-archive',type=Path)
    parser.add_argument('--host-manifest',type=Path)
    parser.add_argument('--image',default='qt4-ios-i386-llvm21:toolchain')
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--apps',help='Comma-separated common app names; default all eight')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--cache-salt',default='',help='Optional fresh cache namespace; use the same value for both stages')
    parser.add_argument('--license-profile',choices=['gpl-enabled'],default='gpl-enabled')
    args=parser.parse_args()
    if not 1<=args.jobs<=32:parser.error('--jobs must be between1 and32')
    downloads=args.downloads.resolve()
    for name,digest in SOURCES.items():
        if not (downloads/name).is_file() or sha(downloads/name)!=digest:parser.error('Missing input or SHA256 mismatch: '+name)
    spec=importlib.util.spec_from_file_location('ensure_image',ROOT/'scripts/build/ensure-image.py')
    ensure=importlib.util.module_from_spec(spec);spec.loader.exec_module(ensure)
    with ensure.held(ensure.BUILD_LOCK,wait=False,busy=ensure.ONE_BUILD):
        if output('docker','ps','--filter','label='+LABEL,'--format','{{.Names}}'):parser.error('Another iOS build is active')
        if args.stage=='toolchain':
            compiler_base=output('docker','image','inspect','--format','{{.Id}}','longreach-llvm:21.1.8-compiler')
            key=hashlib.sha256(compiler_base.encode()+b''.join((ROOT/path).read_bytes() for path in [
                'patches/llvm/macos-snow-leopard/02-clang-emulated-tls.patch',
                'patches/llvm/ios-legacy/02-clang-emulated-tls.patch',
                'scripts/build/qt6-llvm-probes/build-compiler.sh'])).hexdigest()
            destination=(args.output or ROOT/'artifacts/ios-qt4/toolchain').resolve();destination.mkdir(parents=True,exist_ok=True)
            run(['docker','build','--network','none','--build-context','archives='+str(downloads),
                 '--build-arg','IOS_COMPILER_KEY='+key,'--build-arg','PARALLEL_JOBS='+str(args.jobs),
                 '--target','toolchain','-f',str(ROOT/'docker/qt4/ios/Dockerfile'),'-t',args.image,str(ROOT)],
                destination/('build-'+uuid.uuid4().hex+'.log'))
            print('Toolchain ready:',output('docker','image','inspect','--format','{{.Id}}',args.image));return 0
        if not all([args.sdk_archive,args.sdk_sha256,args.host_archive,args.host_manifest]):
            parser.error('SDK/examples require --sdk-archive --sdk-sha256 --host-archive --host-manifest')
        if not re.fullmatch('[a-fA-F0-9]{64}',args.sdk_sha256):parser.error('Invalid SDK SHA256')
        sdk=args.sdk_archive.resolve(); host=args.host_archive.resolve();host_manifest=args.host_manifest.resolve()
        host_report=json.loads(host_manifest.read_text())
        host_sha=host_report['archive_sha256']
        if sha(sdk)!=args.sdk_sha256.lower() or sha(host)!=host_sha:parser.error('SDK or host archive hash mismatch')
        for path in [ROOT,downloads,sdk,host,host_manifest]:
            if ',' in str(path):parser.error('Docker bind paths must not contain commas')
        expected=[x for x in (ROOT/'tests/expected-apps.txt').read_text().splitlines() if x and not x.startswith('#') and x!='smoke-runner']
        apps=args.apps.split(',') if args.apps else expected
        if not apps or len(set(apps))!=len(apps) or not set(apps)<=set(expected):parser.error('Invalid common --apps list')
        directory=ROOT/'scripts/build/ios-qt4'
        recipes=[directory/x for x in ['sdk.sh','sdk-manifest.py','prepare-sdk.sh','verify-frontend.sh','build-runtime.sh','build-qt.sh','qmake.conf']]
        recipes+=list((ROOT/'patches/qt4/all').glob('*.patch'))+list((ROOT/'patches/qt4/ios').glob('*.patch'))
        recipes+=[ROOT/'patches/qt4/android/04-qpa-qt3support.patch',ROOT/'patches/qt4/macos-tiger-llvm/02-xmlpatterns-background-mask.patch',ROOT/'patches/qt4/macos-tiger-llvm/03-javascriptcore-ceil.patch']
        recipes+=list((ROOT/'patches/llvm/macos-tiger').glob('*.patch'))
        recipes+=[ROOT/'patches/llvm/macos-snow-leopard/01-legacy-darwin-filesystem-and-clocks.patch',ROOT/'patches/llvm/macos-snow-leopard/03-runtime-emulated-tls.patch',ROOT/'patches/llvm/ios-legacy/01-legacy-darwin-runtime.patch']
        image=output('docker','image','inspect','--format','{{.Id}}',args.image)
        inputs={'target':'i386-apple-ios4.3-simulator','image_id':image,'source_archives':SOURCES,'sdk_sha256':sha(sdk),
                'host_archive_sha256':host_sha,'host_manifest_sha256':sha(host_manifest),'cache_salt':args.cache_salt,
                'files':{x.relative_to(ROOT).as_posix():sha(x) for x in sorted(recipes)}}
        fingerprint=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
        destination=(args.output or ROOT/'artifacts/ios-qt4'/fingerprint[:24]).resolve();destination.mkdir(parents=True,exist_ok=True)
        inputs_path=destination/'sdk-inputs.json'
        if inputs_path.exists():assert json.loads(inputs_path.read_text())==inputs
        else:inputs_path.write_text(json.dumps(inputs,indent=2)+'\n')
        volume='longreach-ios4-sdk-'+fingerprint[:24]
        mounts=['type=bind,source='+str(ROOT)+',target=/repo,readonly',
                'type=bind,source='+str(downloads)+',target=/downloads,readonly',
                'type=bind,source='+str(sdk)+',target=/inputs/iphonesim-sdk.tar.xz,readonly',
                'type=bind,source='+str(host)+',target=/inputs/snow-host-inputs.tar.bz2,readonly',
                'type=bind,source='+str(host_manifest)+',target=/inputs/snow-host-inputs.json,readonly',
                'type=bind,source='+str(inputs_path)+',target=/inputs/build-inputs.json,readonly']
        for stage in (['sdk','examples'] if args.stage=='all' else [args.stage]):
            tag=uuid.uuid4().hex[:12];name='longreach-ios4-'+stage+'-'+tag
            command=['docker','run','--name',name,'--label',LABEL+'=1','--network','none','--cpus',str(args.jobs),'--memory','10g']
            for mount in mounts+['type=volume,source='+volume+',target=/build'+(',readonly' if stage=='examples' else '')]:command+=['--mount',mount]
            if stage=='examples':command+=['--mount','type=volume,source=longreach-ios4-apps-'+tag+',target=/apps']
            for key,value in {'IOS_SDK_SHA256':args.sdk_sha256.lower(),'IOS_HOST_SHA256':host_sha,'PARALLEL_JOBS':str(args.jobs),'LONGREACH_SOURCE_HEAD':output('git','-C',str(ROOT),'rev-parse','HEAD')}.items():command+=['--env',key+'='+value]
            command+=['--entrypoint','/bin/bash',image,'/repo/scripts/build/ios-qt4/'+stage+'.sh']
            if stage=='examples':command+=apps
            run(command,destination/(stage+'-'+tag+'.log'))
            export=destination/(stage+'-'+tag);export.mkdir()
            if stage=='sdk':
                for path in ['sdk-inputs.json','sdk-manifest.json','sdk-provider-resolution.json']:
                    subprocess.run(['docker','cp',name+':/build/'+path,str(export/path)],check=True)
            else:subprocess.run(['docker','cp',name+':/apps/export/.',str(export)],check=True)
            print('Exported',export,'; retained container',name,'and SDK volume',volume,flush=True)
    return 0
if __name__=='__main__':raise SystemExit(main())
