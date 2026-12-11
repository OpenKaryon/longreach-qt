# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Explicit legacy Simulator or unsigned ARM target selection, without host I/O."""


def select_profile(generation, version=None, platform='simulator', architecture=None):
    versions = {'qt5': ('4.0', '4.3'), 'qt6': ('5.0',)}
    if generation not in versions or platform not in ('simulator', 'device'):
        raise ValueError('Unknown legacy Qt generation or target platform')
    version = version or ('4.3' if generation == 'qt5' else '5.0')
    if version not in versions[generation]:
        raise ValueError('Unsupported SDK version for ' + generation)
    if platform == 'simulator':
        architecture = architecture or 'i386'
        if architecture != 'i386':
            raise ValueError('Legacy Simulator requires i386')
    elif architecture not in (('armv6', 'armv7') if generation == 'qt5' else ('armv7',)):
        raise ValueError('Unsigned device preparation requires an explicit supported ARM CPU')
    sdk_name = 'iPhoneOS' if platform == 'device' else 'iPhoneSimulator'
    return {'platform': platform, 'architecture': architecture, 'version': version,
            'sdk_name': sdk_name, 'sdk_canonical_name': sdk_name.lower() + version,
            'sdk_path': '/build/sdk/' + sdk_name + version + '.sdk',
            'triple': architecture + '-apple-ios' + version + ('-simulator' if platform == 'simulator' else ''),
            'qmake_spec': 'longreach-ios-legacy-' + platform + '-clang',
            'qmake_sdk': sdk_name.lower()}
