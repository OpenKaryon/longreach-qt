# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Desktop SDK image names and artifact locations shared by builders and runners."""

# target: (whether a licence profile other than the default is added to its
# image name, whether it needs qt6-host first).
TARGETS = {
    'qt4-win-i386': (False, False),
    'qt4-win-amd64': (False, False),
    'qt4-linux-i386': (False, False),
    'qt4-linux-amd64': (False, False),
    'qt4-macos-i386': (False, False),
    'qt4-macos-ppc': (False, False),
    'qt5-win-i386': (True, False),
    'qt5-win-amd64': (True, False),
    'qt5-win-arm64': (True, False),
    'qt5-linux-i386': (True, False),
    'qt5-linux-amd64': (True, False),
    'qt5-linux-arm64': (True, False),
    'qt5-macos-amd64': (True, False),
    'qt5-macos-i386': (True, False),
    'qt5-macos-arm64': (True, False),
    'qt6-win-amd64': (True, False),
    'qt6-win-arm64': (True, True),
    'qt6-linux-amd64': (True, False),
    'qt6-linux-arm64': (True, False),
    'qt6-macos-amd64': (True, False),
    'qt6-macos-arm64': (True, True),
}
QT6_LLVM_TARGETS = {'qt6-linux-amd64', 'qt6-linux-arm64', 'qt6-win-amd64', 'qt6-macos-amd64'}


def image_of(target: str, profile: str) -> str:
    if target.startswith('qt4-') and target in TARGETS:
        return f'{target}-llvm21'
    suffix = f'-{profile}' if TARGETS[target][0] and profile != 'gpl-enabled' else ''
    if target in QT6_LLVM_TARGETS or (target.startswith('qt5-') and target not in {'qt5-win-arm64', 'qt5-macos-arm64'}):
        return f'{target}-llvm21{suffix}'
    return f'{target}{suffix}'


def output_of(target: str, profile: str) -> str:
    return f'artifacts/tests-{image_of(target, profile)}'


BIN_TARGETS = {'qt4-linux-i386', 'qt4-linux-amd64', 'qt4-win-amd64'}


def suite_dir(target: str, profile: str) -> str:
    root = output_of(target, profile)
    return root + '/bin' if target in BIN_TARGETS else root
