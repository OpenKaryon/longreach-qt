# SPDX-License-Identifier: GPL-3.0-or-later
"""Decode capture pixels and reject incomplete images, independently of stored hashes."""
from pathlib import Path
import runpy
import tempfile
import struct
import unittest
import zlib

from test_android_donut_state import state


def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)


def image(raw, width=2, height=2, color=2):
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, color, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


class GalleryPng(unittest.TestCase):
    def test_all_five_filters_decode_to_known_rgb_pixels(self):
        # Hand-written scanlines for two RGB rows containing bytes1..12.
        encoded = (
            [0, 1, 2, 3, 4, 5, 6, 0, 7, 8, 9, 10, 11, 12],
            [1, 1, 2, 3, 3, 3, 3, 1, 7, 8, 9, 3, 3, 3],
            [2, 1, 2, 3, 4, 5, 6, 2, 6, 6, 6, 6, 6, 6],
            [3, 1, 2, 3, 4, 4, 5, 3, 7, 7, 8, 5, 5, 5],
            [4, 1, 2, 3, 3, 3, 3, 4, 6, 6, 6, 3, 3, 3],
        )
        for method, raw in enumerate(encoded):
            with self.subTest(filter=method):
                self.assertEqual(state.decode_gallery_png(image(bytes(raw))), (2, 2, bytes(range(1, 13))))

    def test_api10_and_api21_gallery_receipt(self):
        captures = runpy.run_path(str(Path(state.__file__).with_name('android-gallery.py')))['captures']
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            data = image((b'\0' + bytes(600)) * 200, 200, 200)
            for name in ('qml-gallery.png', 'widgets-gallery.png'):
                (directory / name).write_bytes(data)
            hashes = {row['name']: row['sha256'] for row in captures(directory)}
            path = directory / 'widgets-gallery.png'
            path.write_bytes(data[:24])
            with self.assertRaisesRegex(ValueError, 'gallery PNG'):
                captures(directory, hashes)
            path.write_bytes(image((b'\0' + bytes([1])*600)*200, 200, 200))
            with self.assertRaisesRegex(ValueError, 'differs from run receipt'):
                captures(directory, hashes)

    def test_rgba_capture_preserves_alpha(self):
        self.assertEqual(state.decode_gallery_png(image(b'\x00\x01\x02\x03\x04', 1, 1, 6)),
                         (1, 1, b'\x01\x02\x03\x04'))

    def test_complete_headers_and_hashes_do_not_make_truncated_pixels_decodable(self):
        good = image(bytes([0, 1, 2, 3, 4, 5, 6, 0, 7, 8, 9, 10, 11, 12]))
        for bad in (good[:24], good[:-12], good + b'extra',
                    good[:40] + bytes([good[40] ^ 1]) + good[41:],
                    image(b'\x05' + bytes(6) + b'\x00' + bytes(6)),
                    image(b'\x00' + bytes(6)),
                    image(b'\x00' + bytes(6) + b'\x00' + bytes(7))):
            with self.subTest(length=len(bad)), self.assertRaisesRegex(ValueError, 'gallery PNG'):
                state.decode_gallery_png(bad)


if __name__ == '__main__':
    unittest.main()
