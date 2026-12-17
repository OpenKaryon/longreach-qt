#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind installed headers/libraries/tools/TLS to SDK inputs and verify reuse."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess


if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provider_ledger(root):
    """Cover both SDK copies and Snow Leopard providers without following Apple aliases."""
    files, links = {}, {}
    for name in ('sdk', 'sdk-original', 'host'):
        tree = root / name
        if not tree.is_dir() or tree.is_symlink():
            raise ValueError('Missing or redirected provider tree: ' + name)
        for path in sorted(tree.rglob('*')):
            key = path.relative_to(root).as_posix()
            if path.is_symlink():
                links[key] = path.readlink().as_posix()
            elif path.is_file():
                files[key] = sha(path)
            elif not path.is_dir():
                raise ValueError('Unexpected provider entry: ' + key)
        if name != 'host' and not any(key.startswith(name + '/') for key in files):
            raise ValueError('Empty provider tree: ' + name)
    receipt = root / 'sdk-provider-resolution.json'
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError('Missing or redirected provider resolution')
    files[receipt.name] = sha(receipt)
    return {'files': files, 'symlinks': links}


def collect(root=Path('/build'), inputs_path=Path('/inputs/build-inputs.json'),
            compiler=Path('/opt/llvm-21/bin/clang')):
    inputs=json.loads((root/'sdk-inputs.json').read_text())
    assert inputs==json.loads(inputs_path.read_text())
    paths=list((root/'qt4-complete').rglob('*.a'))
    paths+=list((root/'qt4-complete/lib').glob('*.prl'))
    paths+=list((root/'tls').rglob('*'))
    paths+=list((root/'runtime/lib').glob('*'))
    paths+=list((root/'qt4-complete/include').rglob('*'))
    paths+=list((root/'runtime/include').rglob('*'))
    paths+=list((root/'qt4-complete/mkspecs').rglob('*'))
    paths+=list((root/'bin').glob('*'))
    paths+=list((root/'compat-headers').rglob('*'))
    paths+=[root/'qt4-complete/bin'/name for name in ['qmake','moc','rcc','uic']]
    for name in ['libssl.a','libcrypto.a','liblongreach-atomic.a']:
        assert (root/'tls/lib'/name).is_file() and (root/'tls/lib'/name).stat().st_size>0
    config=(root/'qt4-complete/mkspecs/qconfig.pri').read_text()
    assert 'openssl-linked' in config.split()
    prl=(root/'qt4-complete/lib/libQtNetwork.prl').read_text()
    for library in ['-lssl','-lcrypto','-llongreach-atomic']:
        assert library in prl.split(), 'Missing installed QtNetwork TLS link closure: '+library
    for name in ['OpenSSL.txt','compiler-rt.txt']:
        assert (root/'tls/share/licenses/legacy-tls'/name).is_file()
    assert len([p for p in paths if p.name.startswith('libQt') and p.suffix=='.a'])==14
    features={'TLS':'static OpenSSL3.5.7; native positive exchange not yet qualified'}
    if 'patches/qt4/ios/18-audioqueue-output.patch' in inputs.get('files', {}):
        multimedia=root/'qt4-complete/lib/libQtMultimedia.a'
        prl=(root/'qt4-complete/lib/libQtMultimedia.prl').read_text().split()
        for framework in ['AVFoundation', 'AudioToolbox']:
            assert any(prl[i:i+2]==['-framework',framework] for i in range(len(prl)-1)), 'Missing output framework: '+framework
        nm=compiler.with_name('llvm-nm')
        defined=subprocess.check_output([str(nm),'--demangle','--defined-only',str(multimedia)],text=True)
        undefined=subprocess.check_output([str(nm),'--demangle','--undefined-only',str(multimedia)],text=True)
        assert 'QAudioOutputPrivate::start(QIODevice*)' in defined, 'AudioQueue engine missing'
        for symbol in ['AudioQueueNewOutput','AudioQueueStart','AudioQueueEnqueueBuffer','AudioQueueStop','AudioQueueDispose']:
            assert symbol in undefined, 'Missing AudioQueue dependency: '+symbol
        assert 'QAudioInputPrivate::' not in undefined, 'iOS factory selected desktop input'
        features['AudioOutput']='iOS AudioQueue output-only; native streaming qualification is separate'
    if inputs.get('target_platform') == 'device':
        architecture=inputs['architecture']
        assert architecture in ['armv6','armv7']
        archives=sorted({path for path in paths if path.is_file() and path.suffix=='.a'})
        metadata=subprocess.check_output([str(compiler.with_name('llvm-readobj')), '--file-headers',
                                          *map(str,archives)],text=True)
        assert set(re.findall(r'^Format: (.+)$',metadata,re.M))=={'Mach-O arm'}
        assert set(re.findall(r'^Arch: (.+)$',metadata,re.M))=={'arm'}
        subtypes=set(re.findall(r'CpuSubType: (\w+)',metadata))
        expected='CPU_SUBTYPE_ARM_V6' if architecture=='armv6' else 'CPU_SUBTYPE_ARM_V7'
        assert expected in subtypes and subtypes <= {expected,'CPU_SUBTYPE_ARM_ALL'}
        features['TargetABI']={'platform':'device','architecture':architecture,
                               'archives':len(archives),'objects':len(re.findall(r'^Format:',metadata,re.M)),
                               'qualification':'Compile/link preparation only; target execution NOT_RUN'}
    return {'inputs':inputs,'compiler_sha256':sha(compiler),
            'features':features,'providers':provider_ledger(root),
            'files':{x.relative_to(root).as_posix():sha(x) for x in sorted(paths) if x.is_file()}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['write','verify'])
    args=parser.parse_args()
    record=collect()
    path=Path('/build/sdk-manifest.json')
    if args.mode=='write':
        with path.open('x') as stream:
            json.dump(record,stream,indent=2);stream.write('\n')
    else:
        if json.loads(path.read_text()) != record:
            raise ValueError('SDK contents changed')
    print('Installed Qt4/iOS SDK files, TLS and input identity verified')


if __name__=='__main__':main()
