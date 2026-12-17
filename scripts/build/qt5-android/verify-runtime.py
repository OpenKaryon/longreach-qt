#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bind selected API10 x86 runtime members to the locked official r05 archive."""
import argparse
import hashlib
import json
from pathlib import Path

LOCK = Path(__file__).resolve().parents[2] / 'fetch/locks/qt5-android-api10-runtime.json'


def verify(system, kernel, ramdisk, lock=None):
    lock = lock if lock is not None else json.loads(LOCK.read_text())
    paths = {'system.img':system / 'system.img', 'userdata.img':system / 'userdata.img',
             'kernel-qemu':kernel, 'ramdisk.img':ramdisk}
    if set(lock['members']) != set(paths) or lock['abi'] != 'x86' or lock['api'] != 10:
        raise ValueError('Invalid API10 runtime member lock')
    records = {}
    for name, path in paths.items():
        expected = lock['members'][name]
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != expected['sha256'] or path.stat().st_size != expected['bytes']:
            raise ValueError('Selected runtime differs from pinned official API10 r05: ' + name)
        records[name] = expected
    return {'schema_version':1,'abi':'x86','api':10,'archive':lock['archive'],
            'archive_sha256':lock['archive_sha256'],'members':records}


def validate_receipt(path, batch):
    if not path.is_file():
        raise ValueError('Missing API10 x86 runtime receipt')
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != batch.get('runtime_inputs_sha256'):
        raise ValueError('API10 x86 runtime receipt differs from batch')
    lock = json.loads(LOCK.read_bytes())
    proof = json.loads(data)
    if (proof != lock or lock.get('schema_version') != 1 or lock.get('api') != 10 or
            lock.get('abi') != 'x86' or set(lock['members']) != {'system.img', 'userdata.img', 'kernel-qemu', 'ramdisk.img'}):
        raise ValueError('API10 x86 runtime receipt differs from lock')
    return digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--system',type=Path,required=True)
    p.add_argument('--kernel',type=Path,required=True)
    p.add_argument('--ramdisk',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a = p.parse_args()
    record = verify(a.system,a.kernel,a.ramdisk)
    a.output.write_text(json.dumps(record,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('Official API10 x86 r05 runtime: four selected member hashes PASS')


if __name__ == '__main__':
    main()
