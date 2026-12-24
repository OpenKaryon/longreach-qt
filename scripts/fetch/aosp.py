#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Pin the SDK input bytes independently of Gitiles PAX timestamps."""

import gzip
import io
from pathlib import Path
import struct
import sys
import tarfile
import zlib

import fetch


def stored_gzip(data):
    """RFC 1951 stored blocks keep these small inputs identical across zlib versions."""
    result = bytearray(b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff')
    for start in range(0, len(data), 65535):
        block = data[start:start + 65535]
        size = len(block)
        result += struct.pack('<BHH', start + size == len(data), size, size ^ 0xffff)
        result += block
    return result + struct.pack('<II', zlib.crc32(data), len(data))


def canonical(path):
    # All four pinned trees contain only directories and plain files.
    # Never extract an upstream archive to the host filesystem.
    limit = 16 * 1024 * 1024
    with gzip.open(path, 'rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Oversized AOSP input')
    output = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as src, \
            tarfile.open(fileobj=output, mode='w:', format=tarfile.USTAR_FORMAT) as dst:
        seen = set()
        for item in sorted(src, key=lambda member: member.name):
            name = item.name
            if (not (item.isdir() or item.isreg()) or item.sparse is not None
                    or name in seen or any(p in ('', '.', '..') for p in name.split('/'))):
                raise ValueError('Unexpected AOSP member: ' + name)
            seen.add(name)
            entry = tarfile.TarInfo(name)
            entry.mode = item.mode & 0o777
            if item.isdir():
                entry.type = tarfile.DIRTYPE
                dst.addfile(entry)
            else:
                entry.size = item.size
                dst.addfile(entry, src.extractfile(item))
    return stored_gzip(output.getvalue())


def prepare(url, path, expected):
    with fetch.downloading(path):
        dest = Path(path)
        if dest.exists() and fetch.sha256(path) == expected:
            return
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise ValueError('Expected a regular SDK input file')
        # Upgrade existing timestamped caches only if the resulting SHA-256
        # matches the independently pinned canonical archive.
        part = Path(fetch.partial(path))
        try:
            if dest.exists():
                data = canonical(dest)
            else:
                raw = fetch.download(url, path, order=[url])
                data = canonical(raw)
            part.unlink(missing_ok=True)
            with part.open('xb') as stream:
                stream.write(data)
            fetch.verify(str(part), expected)
            fetch.finish(str(part), path)
        finally:
            part.unlink(missing_ok=True)


if __name__ == '__main__':
    prepare(*sys.argv[1:])
