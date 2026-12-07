#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check real Qt5 static ELF shader-language ownership and strict partial linking."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SYMBOL='QShaderLanguage::staticMetaObject'


def digest(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):value.update(chunk)
    return value.hexdigest()


def command(arguments):
    return subprocess.run([str(value) for value in arguments],stdout=subprocess.PIPE,stderr=subprocess.PIPE)


def inspect(archive,tools,output,label):
    listing=command([tools/'llvm-ar','t',archive])
    if listing.returncode:raise ValueError('Cannot list '+str(archive))
    members=[name for name in listing.stdout.decode().splitlines() if 'qshaderlanguage' in name and name.endswith('.o')]
    if not members or len(members)!=len(set(members)):raise ValueError('Missing or ambiguous shader-language objects')
    rows=[]
    for member in members:
        read=command([tools/'llvm-ar','p',archive,member])
        if read.returncode:raise ValueError('Cannot read '+member)
        path=output/(label+'-'+member);path.write_bytes(read.stdout)
        if read.stdout[:4]!=b'\x7fELF':raise ValueError('This probe requires static ELF SDK objects')
        symbols=command([tools/'llvm-nm','--defined-only','--demangle',path])
        if symbols.returncode:raise ValueError('Cannot inspect '+member)
        definitions=[line for line in symbols.stdout.decode().splitlines() if line.endswith(' '+SYMBOL)]
        rows.append({'member':member,'object_sha256':digest(path),'definition_count':len(definitions),'path':path})
    return rows


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk',type=Path,required=True)
    parser.add_argument('--llvm-bindir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    args.output.mkdir(parents=True,exist_ok=False)
    gui=args.sdk/'lib/libQt5Gui.a';render=args.sdk/'lib/libQt53DRender.a'
    try:
        gui_rows=inspect(gui,args.llvm_bindir,args.output,'gui')
        render_rows=inspect(render,args.llvm_bindir,args.output,'render')
        gui_count=sum(row['definition_count'] for row in gui_rows)
        render_count=sum(row['definition_count'] for row in render_rows)
        if gui_count!=1:raise ValueError('QtGui must define the shader-language metaobject exactly once')
        # Link the actual generated Gui metaobject and Qt3D registration objects.
        # Relocatable linking retains unrelated undefined Qt references, but must
        # reject duplicate strong definitions without allow-multiple-definition.
        objects=[row['path'] for row in gui_rows if row['definition_count']]
        objects += [row['path'] for row in render_rows]
        linked=command([args.llvm_bindir/'ld.lld','-r',*objects,'-o',args.output/'shader-language.o'])
        (args.output/'link.stdout').write_bytes(linked.stdout)
        (args.output/'link.stderr').write_bytes(linked.stderr)
        passed=render_count==0 and linked.returncode==0
        report={'schema_version':1,'scope':'Real static ELF objects; no Android/iOS runtime or full application qualification',
                'Gui_archive_sha256':digest(gui),'Qt3DRender_archive_sha256':digest(render),
                'Gui_definition_count':gui_count,'Qt3DRender_definition_count':render_count,
                'strict_partial_link_exit':linked.returncode,'passed':passed,
                'objects':[{key:value for key,value in row.items() if key!='path'} for row in gui_rows+render_rows]}
        (args.output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        if not passed:raise ValueError('Qt3D must use the single QtGui metaobject; strict partial link failed or duplicate owner remains')
    except (OSError,ValueError) as error:
        parser.exit(1,str(error)+'\n')
    print('Qt5 shader-language ownership: PASS; QtGui1, Qt3D0, strict real-object partial link0')


if __name__=='__main__':main()
