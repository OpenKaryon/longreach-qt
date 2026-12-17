# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Bind bundled iOS image handlers to their real configuration and archives."""
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys


if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

def notice_files(source):
    source = Path(source) / 'src/3rdparty'
    files = {}
    names = {'AUTHORS', 'COPYING', 'COPYRIGHT', 'PATENTS', 'qt_attribution.json', 'REUSE.toml'}
    for codec in ('libtiff', 'libwebp'):
        for path in sorted((source / codec).rglob('*')):
            if path.is_file() and (path.name in names or path.name.upper().startswith(('LICENSE', 'NOTICE'))):
                files[path.relative_to(source).as_posix()] = path
    required = {'libtiff/COPYRIGHT', 'libwebp/COPYING', 'libwebp/PATENTS', 'libwebp/AUTHORS'}
    assert required <= files.keys(), 'Bundled codec notices missing'
    return files


def install_notices(source, destination):
    destination = Path(destination)
    files = notice_files(source)
    for relative, source in files.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == source.read_bytes(), 'Existing codec notice differs: ' + relative
        else:
            shutil.copyfile(source, target)
    assert {p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file()} == files.keys()


def collect(prefix, build, generation, architecture, source):
    prefix, build = Path(prefix), Path(build)
    relative = ('src/imageformats/qtimageformats-config_p.h' if generation == 'qt5'
                else 'src/plugins/imageformats/qtimageformats-config_p.h')
    configuration = (build / relative).read_bytes()
    features = {name: int(value) for name, value in re.findall(
        r'^#define QT_FEATURE_(\w+) (-?\d+)\s*$', configuration.decode(), re.M)}
    required = {'tiff': 1, 'webp': 1, 'system_tiff': -1, 'system_webp': -1}
    assert all(features.get(name) == value for name, value in required.items()), 'Bundled TIFF/WebP required'
    formats = {'i386': 'Mach-O 32-bit i386', 'x86_64': 'Mach-O 64-bit x86-64',
               'armv6': 'Mach-O arm', 'armv7': 'Mach-O arm'}
    expected_format = formats[architecture]
    plugins = {}
    for name, factory in [('qtiff', 'QTiffPlugin'), ('qwebp', 'QWebpPlugin')]:
        archive = prefix / 'plugins/imageformats' / ('lib' + name + '.a')
        symbols = subprocess.check_output(['/opt/llvm-21/bin/llvm-nm', '--defined-only',
                                           '--demangle', str(archive)], text=True)
        assert 'qt_static_plugin_' + factory + '()' in symbols, 'Static handler factory missing: ' + name
        headers = subprocess.check_output(['/opt/llvm-21/bin/llvm-readobj', '--file-headers',
                                           str(archive)], text=True)
        assert set(re.findall(r'^Format: (.+)$', headers, re.M)) == {expected_format}, 'Wrong plugin architecture: ' + name
        if architecture in ('armv6', 'armv7'):
            expected_subtype = 'CPU_SUBTYPE_ARM_V6' if architecture == 'armv6' else 'CPU_SUBTYPE_ARM_V7'
            assert set(re.findall(r'^  CpuSubType: (\S+) ', headers, re.M)) == {expected_subtype}, 'Wrong plugin ARM CPU: ' + name
        plugins[name] = {'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'static_factory': factory, 'architecture': architecture}
    notices = {}
    for relative, source in notice_files(source).items():
        target = prefix / 'share/licenses/qtimageformats' / relative
        assert target.read_bytes() == source.read_bytes(), 'Installed codec notice differs: ' + relative
        notices[relative] = hashlib.sha256(target.read_bytes()).hexdigest()
    return {'configured_features': required,
            'configuration_sha256': hashlib.sha256(configuration).hexdigest(),
            'plugins': plugins, 'third_party_notices': notices}


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] != 'install-notices':
        raise SystemExit('Usage: ios-imageformats.py install-notices SOURCE DESTINATION')
    install_notices(sys.argv[2], sys.argv[3])
