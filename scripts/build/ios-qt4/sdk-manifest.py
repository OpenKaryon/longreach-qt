#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind installed headers/libraries/tools/TLS to SDK inputs and verify reuse."""
from pathlib import Path
import argparse
import hashlib
import json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    return {'inputs':inputs,'compiler_sha256':sha(compiler),
            'features':{'TLS':'static OpenSSL3.5.7; native positive exchange not yet qualified'},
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
        assert json.loads(path.read_text())==record, 'SDK contents changed'
    print('Installed Qt4/iOS SDK files, TLS and input identity verified')


if __name__=='__main__':main()
