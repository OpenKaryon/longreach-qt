# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Decode Qt 4 Android gallery captures and bind the original bytes to the run."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib


def decode_gallery_png(data):
    """Decode the RGB8/RGBA8 non-interlaced profile emitted by the ARGB bitmap capture."""
    def invalid(reason):
        raise ValueError('Invalid Android gallery PNG: ' + reason)

    if data[:8] != b'\x89PNG\r\n\x1a\n':
        invalid('signature')
    offset, header, ended, idat_ended = 8, None, False, False
    blocks = []
    while offset < len(data):
        if offset + 12 > len(data):
            invalid('truncated chunk')
        length, = struct.unpack_from('>I', data, offset)
        kind = data[offset + 4:offset + 8]
        end = offset + length + 12
        if end > len(data):
            invalid('truncated chunk body')
        payload = data[offset + 8:end - 4]
        crc, = struct.unpack_from('>I', data, end - 4)
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            invalid('chunk CRC')
        if header is None and kind != b'IHDR':
            invalid('missing initial IHDR')
        if kind == b'IHDR':
            if header is not None or length != 13:
                invalid('duplicate or malformed IHDR')
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', payload)
            channels = {2: 3, 6: 4}.get(color)
            if (not channels or depth != 8 or compression or filtering or interlace or
                    not width or not height or width * height > 4 * 1024 * 1024):
                invalid('unsupported capture dimensions or pixel profile')
            header = width, height, channels
        elif kind == b'IDAT':
            if idat_ended:
                invalid('noncontiguous IDAT')
            blocks.append(payload)
        elif kind == b'IEND':
            if length or not blocks or end != len(data):
                invalid('invalid IEND or trailing data')
            ended = True
            break
        elif not kind[0] & 32:
            invalid('unsupported critical chunk')
        elif blocks:
            idat_ended = True
        offset = end
    if not ended:
        invalid('missing IEND')
    width, height, channels = header
    stride = width * channels
    expected = height * (stride + 1)
    try:
        stream = zlib.decompressobj()
        raw = stream.decompress(b''.join(blocks), expected + 1)
    except zlib.error:
        invalid('invalid compressed pixels')
    if len(raw) != expected or not stream.eof or stream.unused_data or stream.unconsumed_tail:
        invalid('incomplete or excess compressed pixels')
    pixels, previous = bytearray(), bytearray(stride)
    for offset in range(0, expected, stride + 1):
        method = raw[offset]
        if method > 4:
            invalid('unknown scanline filter')
        row = bytearray(raw[offset + 1:offset + 1 + stride])
        for i in range(stride):
            left = row[i - channels] if i >= channels else 0
            up = previous[i]
            corner = previous[i - channels] if i >= channels else 0
            if method == 4:
                p = left + up - corner
                distances = (abs(p - left), abs(p - up), abs(p - corner))
                predictor = (left, up, corner)[distances.index(min(distances))]
            else:
                predictor = (0, left, up, (left + up) // 2)[method]
            row[i] = (row[i] + predictor) & 255
        pixels.extend(row)
        previous = row
    return width, height, bytes(pixels)


def captures(directory, expected=None):
    rows = []
    for name in ('qml-gallery.png', 'widgets-gallery.png'):
        data = (directory / name).read_bytes()
        width, height, _ = decode_gallery_png(data)
        if min(width, height) < 200:
            raise ValueError('Gallery PNG is too small')
        rows.append(dict(name=name, width=width, height=height, sha256=hashlib.sha256(data).hexdigest()))
    if expected is not None and expected != {row['name']: row['sha256'] for row in rows}:
        raise ValueError('Gallery PNG differs from run receipt')
    return rows


if __name__ == '__main__':
    print(json.dumps({row['name']: row['sha256'] for row in captures(Path(sys.argv[1]))}))
