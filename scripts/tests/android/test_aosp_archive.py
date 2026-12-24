# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Functional checks for reproducible AOSP sysroots without network access."""

import gzip
import io
from pathlib import Path
import runpy
import sys
import tarfile
import tempfile
import unittest

FETCH = Path(__file__).resolve().parents[2] / 'fetch'
sys.path.insert(0, str(FETCH))
try:
    canonical = runpy.run_path(str(FETCH / 'aosp.py'))['canonical']
finally:
    sys.path.pop(0)


def snapshot(path, timestamp, reverse=False):
    with tarfile.open(path, 'w:gz') as archive:
        entries = [('usr', None), ('usr/tool', b'abc' * 48000), ('usr/empty', b'')]
        for name, data in reversed(entries) if reverse else entries:
            member = tarfile.TarInfo(name)
            member.pax_headers = {'mtime': str(timestamp)}
            if data is None:
                member.type = tarfile.DIRTYPE
                member.mode = 0o755
                archive.addfile(member)
            else:
                member.mode = 0o755 if data else 0o644
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))


class GitilesArchive(unittest.TestCase):
    def test_timestamps_order_permissions_and_block_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'sdk.tar.gz'
            snapshot(path, '100.1230000')
            first = canonical(path)
            snapshot(path, '200.9870000', reverse=True)
            self.assertEqual(first, canonical(path))
            path.write_bytes(first)
            self.assertEqual(first, canonical(path))
            with tarfile.open(fileobj=io.BytesIO(gzip.decompress(first)), mode='r:') as result:
                self.assertEqual(result.getnames(), ['usr', 'usr/empty', 'usr/tool'])
                self.assertTrue(result.getmember('usr').isdir())
                self.assertEqual(result.getmember('usr/tool').mode, 0o755)
                self.assertEqual(result.getmember('usr/empty').mode, 0o644)
                self.assertEqual(result.extractfile('usr/tool').read(), b'abc' * 48000)
                self.assertEqual(result.extractfile('usr/empty').read(), b'')


if __name__ == '__main__':
    unittest.main()
