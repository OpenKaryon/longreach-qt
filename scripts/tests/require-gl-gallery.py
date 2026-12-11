#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Require the common GL gallery's four actual rendered PNGs and named results."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('gallery_png_decoder', ROOT / 'scripts/run/android/android-donut-state.py')
_png = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_png)
FRAMES = ('gl-bars', 'gl-scatter', 'gl-bars-return', 'gl-qt3d')


def require(report_path, artifacts):
    report_bytes = report_path.read_bytes()
    text = report_bytes.decode('utf-8-sig')
    summaries = re.findall(r'^---- [^\r\n:]+: (\d+) passed, (\d+) failed, (\d+) skipped ----\s*$', text, re.M)
    results = re.findall(r'^(PASS|FAIL|SKIP): ([^\r\n]+?)(?: - ([^\r\n]*))?\r?$', text, re.M)
    all_results = re.findall(r'^(?:PASS|FAIL|SKIP): [^\r\n]*\r?$', text, re.M)
    if summaries != [('4', '0', '0')] or len(results) != 4 or len(all_results) != 4:
        raise ValueError('GL gallery requires exactly four PASS, zero FAIL and zero SKIP')
    if [name for state, name, detail in results] != list(FRAMES) or any(state != 'PASS' for state, _, _ in results):
        raise ValueError('GL gallery requires Bars, Scatter, Bars return and Qt3D in order')
    captures = []
    for _, name, detail in results:
        # SmokeReporter intentionally emits only the name on PASS. Older or
        # external reports may also include statistics; validate them if present.
        match = re.fullmatch(r'(\d+)x(\d+) coloured=(\d+); (.+)', detail) if detail else None
        if detail and (not match or int(match[3]) < 100
                       or int(match[3]) > int(match[1]) * int(match[2])
                       or match[4].replace('\\', '/').rsplit('/', 1)[-1] != name + '.png'):
            raise ValueError('Invalid native geometry statistics: ' + name)
        paths = list(artifacts.rglob(name + '.png'))
        if len(paths) != 1 or paths[0].is_symlink() or not paths[0].is_file():
            raise ValueError('Expected exactly one captured PNG: ' + name)
        path = paths[0]
        raw = path.read_bytes()
        width, height, pixels = _png.decode_gallery_png(raw)
        if width < 100 or height < 100:
            raise ValueError('Captured image is too small: ' + name)
        if match and (width, height) != (int(match[1]), int(match[2])):
            raise ValueError('Captured dimensions differ from the native report: ' + name)
        channels = len(pixels) // (width * height)
        if channels not in (3, 4):
            raise ValueError('Expected decoded RGB/RGBA pixels: ' + name)
        coloured = sum(max(pixels[i:i+3]) - min(pixels[i:i+3]) > 40
                       for i in range(0, len(pixels), channels))
        if match and coloured != int(match[3]):
            raise ValueError('Captured coloured-pixel count differs from the native report: ' + name)
        if coloured < 100:
            raise ValueError('Capture contains no qualifying coloured geometry: ' + name)
        captures.append(dict(name=name,relative_path=path.relative_to(artifacts).as_posix(),
                             sha256=hashlib.sha256(raw).hexdigest(),width=width,height=height,
                             reported_coloured=int(match[3]) if match else None,decoded_coloured=coloured,
                             native_statistics_present=match is not None))
    return dict(schema_version=1,scope='Four common renderer captures; no process-exit, native embedding or physical GPU qualification',
                stdout_sha256=hashlib.sha256(report_bytes).hexdigest(),captures=captures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--artifacts',type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(require(args.report,args.artifacts)))


if __name__ == '__main__':
    try:
        main()
    except (OSError,ValueError) as error:
        sys.exit('GL gallery evidence failed: ' + str(error))
