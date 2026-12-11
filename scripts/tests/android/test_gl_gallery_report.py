# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Common render-report contract fixtures; rejection cases run in CI only."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('require_gl_gallery', ROOT / 'scripts/tests/require-gl-gallery.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
baseline_spec = importlib.util.spec_from_file_location('gallery_android_baselines', ROOT / 'scripts/run/android/android-baselines.py')
baselines = importlib.util.module_from_spec(baseline_spec)
baseline_spec.loader.exec_module(baselines)


def chunk(kind, data):
    return struct.pack('>I',len(data)) + kind + data + struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def png(rgba=False, neutral=False):
    pixel = (b'\x20\x20\x20' if neutral else b'\xf0\x10\x20') + (b'\xff' if rgba else b'')
    scanline = b'\0' + pixel*120
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',struct.pack('>IIBBBBB',120,100,8,6 if rgba else 2,0,0,0))
            + chunk(b'IDAT',zlib.compress(scanline*100)) + chunk(b'IEND',b''))


class GlGalleryReport(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='common-gl-gallery-')
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.report=self.root/'selftest.stdout'
        self.names=('gl-bars','gl-scatter','gl-bars-return','gl-qt3d')
        self.lines=[f'PASS: {name} - 120x100 coloured=12000; /app/files/{name}.png' for name in self.names]
        self.report.write_text('\n'.join(self.lines)+'\n---- gl-gallery: 4 passed, 0 failed, 0 skipped ----\n')
        for name in self.names:(self.root/(name+'.png')).write_bytes(png())

    def test_valid_rgb_and_rgba_frames_use_independently_decoded_geometry(self):
        for rgba in (False,True):
            with self.subTest(rgba=rgba):
                for name in self.names:(self.root/(name+'.png')).write_bytes(png(rgba))
                proof=gate.require(self.report,self.root)
                self.assertEqual([r['name'] for r in proof['captures']],list(self.names))
                self.assertEqual([r['decoded_coloured'] for r in proof['captures']],[12000]*4)
                self.assertTrue(all(r['reported_coloured'] == r['decoded_coloured'] for r in proof['captures']))
                self.assertTrue(all(r['width']==120 and r['height']==100 for r in proof['captures']))

    def test_actual_smoke_reporter_plain_pass_names_are_supported(self):
        # Success detail is not printed by tests/common/smokecheck.h.
        text='OBSERVE: runtime/qt-version - compiled=5.15.19 runtime=5.15.19\n'
        text+=''.join(f'RUN: {name}\nPASS: {name}\n' for name in self.names)
        text+='---- gl-gallery: 4 passed, 0 failed, 0 skipped ----\n'
        self.report.write_text(text)
        proof=gate.require(self.report,self.root)
        self.assertEqual([r['name'] for r in proof['captures']],list(self.names))
        self.assertTrue(all(r['decoded_coloured']==12000 for r in proof['captures']))
        self.assertTrue(all(r['reported_coloured'] is None and not r['native_statistics_present'] for r in proof['captures']))
        self.assertEqual(baselines.require(5,21,'x86_64','gl-heavy-gui',text),(4,0,0))

    def test_opt_in_policy_keeps_existing_cases_and_requires_exact_four(self):
        targets=((5,'arm64-v8a'),(5,'x86_64'),(6,'armeabi-v7a'),(6,'arm64-v8a'),(6,'x86'),(6,'x86_64'))
        text=self.report.read_text()
        for qt,abi in targets:
            with self.subTest(qt=qt,abi=abi):
                self.assertEqual(baselines.require(qt,21,abi,'gl-heavy-gui',text),(4,0,0))
                # Five PASS cannot replace the exact four-outcome contract.
                extra=text.replace('4 passed','5 passed')+'PASS: unrelated - 120x100 coloured=12000; unrelated.png\n'
                with self.assertRaises(ValueError):baselines.require(qt,21,abi,'gl-heavy-gui',extra)
        for qt,api,abi in ((5,10,'x86'),(5,21,'x86'),(5,10,'armeabi-v7a'),(5,21,'armeabi-v7a')):
            with self.subTest(qt=qt,api=api,abi=abi):
                with self.assertRaises(KeyError):baselines.policy(qt,api,abi,'gl-heavy-gui')

    def test_named_missing_duplicate_skip_and_extra_results_are_rejected(self):
        original=self.report.read_text()
        for text in (original.replace(self.lines[0]+'\n',''),original.replace('gl-scatter -','gl-bars -'),
                     original.replace('PASS: gl-qt3d','SKIP: gl-qt3d'),original+'PASS: unrelated\n',
                     original.replace('4 passed','5 passed')):
            with self.subTest(text=text):
                self.report.write_text(text)
                with self.assertRaises(ValueError):gate.require(self.report,self.root)

    def test_claimed_geometry_cannot_replace_neutral_truncated_or_absent_pixels(self):
        path=self.root/'gl-qt3d.png'
        for data in (png(neutral=True),png()[:-12]):
            with self.subTest(bytes=len(data)):
                path.write_bytes(data)
                with self.assertRaises(ValueError):gate.require(self.report,self.root)
        path.unlink()
        with self.assertRaises(ValueError):gate.require(self.report,self.root)

    def test_report_dimensions_and_png_names_must_match(self):
        original=self.report.read_text()
        for text in (original.replace('120x100','121x100',1),
                     original.replace('/app/files/gl-bars.png','/app/files/unrelated.png'),
                     original.replace('coloured=12000','coloured=12001',1),
                     original.replace('coloured=12000','coloured=11999',1)):
            with self.subTest(text=text):
                self.report.write_text(text)
                with self.assertRaises(ValueError):gate.require(self.report,self.root)


if __name__ == '__main__':
    unittest.main()
