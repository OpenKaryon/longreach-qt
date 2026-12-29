#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Check the exported Windows and macOS ARM64 examples without running them."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def require(ok, message):
    if not ok:
        raise ValueError(message)


def string(data, start, end):
    return data[start:data.index(b'\0', start, end)].decode('ascii')


def windows(data):
    pe, = struct.unpack_from('<I', data, 60)
    require(data[:2] == b'MZ' and data[pe:pe+4] == b'PE\0\0', 'missing PE signature')
    machine, count, size, flags = struct.unpack_from('<HH12xHH', data, pe + 4)
    opt = pe + 24
    require(machine == 0xaa64 and flags & 2 and not flags & 0x2000, 'expected ARM64 executable')
    require(size >= 224 and data[opt:opt+2] == b'\x0b\x02', 'expected PE32+')
    major, minor, sub, rev = struct.unpack_from('<HH4xHH', data, opt + 40)
    # Production LLD emits 6.0, the trial toolchain emits 10.0. These are
    # loader requirements, not proof of API availability or a tested OS.
    for version in ((major, minor), (sub, rev)):
        require((6, 0) <= version <= (10, 0), f'incompatible PE minimum {version}')
    sections = [struct.unpack_from('<III', data, opt + size + i * 40 + 12) for i in range(count)]

    def offset(rva, width):
        for base, length, start in sections:
            if base <= rva and rva + width <= base + length:
                pos = start + rva - base
                require(pos + width <= len(data), 'truncated section')
                return pos
        raise ValueError('unmapped import address')

    dirs, = struct.unpack_from('<I', data, opt + 108)
    require(dirs >= 2, 'missing import directory')
    libraries = set()
    for index, stride, name_offset in ((1, 20, 12), (13, 32, 4)):
        if index >= dirs:
            continue
        rva, length = struct.unpack_from('<II', data, opt + 112 + index * 8)
        if not rva and not length and index == 13:
            continue
        start = offset(rva, length)
        for pos in range(start, start + length - stride + 1, stride):
            if not any(data[pos:pos+stride]):
                break
            if index == 13:
                require(struct.unpack_from('<I', data, pos)[0] == 1, 'unsupported delay import format')
            name, = struct.unpack_from('<I', data, pos + name_offset)
            loc = offset(name, 1)
            libraries.add(string(data, loc, loc + 256).lower())
        else:
            raise ValueError('incomplete import table')
    return f'OS {major}.{minor}, subsystem {sub}.{rev}', libraries


def macos(data):
    magic, cpu, _, kind, count, size = struct.unpack_from('<6I', data)
    require((magic, cpu, kind) == (0xfeedfacf, 0x0100000c, 2), 'expected ARM64 Mach-O executable')
    pos = 32
    end = pos + size
    minimum = []
    libraries = set()
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', data, pos)
        require(length >= 8 and pos + length <= end <= len(data), 'invalid load command')
        if cmd == 0x32:  # LC_BUILD_VERSION
            require(length >= 24, 'incomplete build version')
            platform, version = struct.unpack_from('<II', data, pos + 8)
            require(platform == 1, 'expected macOS')
            minimum.append(version)
        elif cmd == 0x24:  # LC_VERSION_MIN_MACOSX
            require(length >= 16, 'incomplete minimum version')
            minimum.append(struct.unpack_from('<I', data, pos + 8)[0])
        elif cmd & 0x7fffffff in (0xc, 0x18, 0x1f, 0x20, 0x23):
            name, = struct.unpack_from('<I', data, pos + 8)
            require(24 <= name < length, 'missing dylib name')
            libraries.add(string(data, pos + name, pos + length))
        pos += length
    require(pos == end and minimum == [11 << 16], f'expected macOS 11.0, got {minimum}')
    return 'macOS 11.0', libraries


# Keep a reviewable baseline of direct dependencies of the static examples.
WINDOWS_DLLS = set("""
advapi32.dll authz.dll avrt.dll bcrypt.dll bthprops.cpl comdlg32.dll crypt32.dll
d3d11.dll d3d9.dll dnsapi.dll dwmapi.dll dwrite.dll dxva2.dll evr.dll gdi32.dll
imm32.dll iphlpapi.dll kernel32.dll mf.dll mfplat.dll mfreadwrite.dll mpr.dll
ncrypt.dll netapi32.dll odbc32.dll ole32.dll oleaut32.dll opengl32.dll propsys.dll
secur32.dll setupapi.dll shell32.dll shlwapi.dll user32.dll userenv.dll uxtheme.dll
version.dll winhttp.dll winmm.dll winscard.dll winspool.drv ws2_32.dll wtsapi32.dll
""".split())


def inspect(data, win):
    floor, libraries = windows(data) if win else macos(data)
    require(libraries, 'empty import set')
    if win:
        unknown = {lib for lib in libraries - WINDOWS_DLLS
                   if not (lib.startswith('api-ms-win-') and lib.endswith('.dll'))}
    else:
        unknown = {lib for lib in libraries if not lib.startswith(('/usr/lib/', '/System/Library/Frameworks/'))}
    require(not unknown, f'unexpected dependencies: {sorted(unknown)}')
    return floor, sorted(libraries)


def audit(directory, image):
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    require(manifest['image'] == image, 'wrong SDK image')
    win = '-win-' in image
    names = (Path(__file__).resolve().parents[2] / 'tests/expected-apps.txt').read_text(encoding='utf-8')
    expected = {name.strip() + ('.exe' if win else '') for name in names.splitlines()
                if name.strip() and not name.startswith('#')}
    files = manifest['artifact']['files']
    require(len(files) == len(expected) and {f['path'] for f in files} == expected, 'wrong manifest inventory')
    require({p.name for p in directory.iterdir()} == expected | {'manifest.json'}, 'wrong export inventory')
    for entry in files:
        path = directory / entry['path']
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == entry['size'] and digest == entry['sha256'], f'changed file: {path}')
        try:
            floor, imports = inspect(data, win)
        except (ValueError, struct.error) as error:
            raise ValueError(f'{path}: {error}') from error
        print(f'PASS {path.name} {digest} ARM64 {floor} imports={",".join(imports)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('image')
    args = parser.parse_args()
    try:
        audit(args.directory, args.image)
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
