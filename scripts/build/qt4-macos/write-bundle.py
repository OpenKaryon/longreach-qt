#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Write the bundle metadata for the selected Qt 4 macOS target."""
import os
from pathlib import Path
import plistlib

name = os.environ['TARGET_NAME']
bundle = Path(os.environ['BUNDLE'])
minimum = os.environ['BUNDLE_MINIMUM_OS']
if minimum not in ('10.2', '10.4') or not (bundle / 'Contents/MacOS' / name).is_file():
    raise ValueError(f'Invalid bundle executable or deployment target: {name}, {minimum}')
with (bundle / 'Contents/Info.plist').open('wb') as stream:
    plistlib.dump({'CFBundleExecutable': name, 'CFBundleName': name,
                  'CFBundleIdentifier': 'org.openkaryon.longreach-qt.' + name,
                  'CFBundlePackageType': 'APPL', 'CFBundleVersion': '4.8.7',
                  'LSMinimumSystemVersion': minimum, 'NSHighResolutionCapable': False}, stream)
(bundle / 'Contents/PkgInfo').write_bytes(b'APPL????')
