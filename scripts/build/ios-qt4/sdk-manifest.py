#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind installed headers/libraries/tools to their SDK inputs and verify reuse."""
from pathlib import Path
import hashlib, json, sys
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
root=Path('/build')
inputs=json.loads((root/'sdk-inputs.json').read_text())
assert inputs==json.loads(Path('/inputs/build-inputs.json').read_text())
paths=list((root/'qt4-complete').rglob('*.a'))
paths+=list((root/'runtime/lib').glob('*'))
paths+=list((root/'qt4-complete/include').rglob('*'))
paths+=list((root/'runtime/include').rglob('*'))
paths+=list((root/'qt4-complete/mkspecs').rglob('*'))
paths+=list((root/'bin').glob('*'))
paths+=list((root/'compat-headers').rglob('*'))
paths+=[root/'qt4-complete/bin'/name for name in ['qmake','moc','rcc','uic']]
record={'inputs':inputs,'compiler_sha256':sha(Path('/opt/llvm-21/bin/clang')),
        'files':{x.relative_to(root).as_posix():sha(x) for x in sorted(paths) if x.is_file()}}
assert len([p for p in paths if p.name.startswith('libQt') and p.suffix=='.a'])==14
path=root/'sdk-manifest.json'
if sys.argv[1]=='write':
    with path.open('x') as stream: json.dump(record,stream,indent=2);stream.write('\n')
elif sys.argv[1]=='verify': assert json.loads(path.read_text())==record, 'SDK contents changed'
else: raise SystemExit('Expected write or verify')
print('Installed Qt4/iOS SDK files and input identity verified')
