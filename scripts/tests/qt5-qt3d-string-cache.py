#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Compile pinned real Qt3D cache code and check borrowed/module name lifetimes.

Default pristine failure controls run in CI only. --positive-only omits them.
This host control does not qualify Android plugin/TLS owner or native teardown.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import shlex
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
QT5_COMMIT = 'c3892c3ee3c0a2b8a050d0a1532f34806636eade'
QT5_PINS = {
    'stringtoint.cpp': 'fdf19d3783c2d041381c9e17909de10f1f2db5f7fa5d3ffe92516be8efded42c',
    'stringtoint_p.h': 'dc9406bd64b153b8a263dba247c67394177bc16133f19f0e4f26f7e98f97e0e8',
}
QT6_COMMIT = '3c616e51375fd4d03ca6942e93c2574d74c09480'
QT6_PINS = {
    'stringtoint.cpp': '59cacdf3557b1ea82cf46d3d2430845fbf739ea1ff3dbb69adf0c4cb962b5399',
    'stringtoint_p.h': 'ac874f8c971a31b13acc88fe0ffad70e6655eec33e19454ba80305c80b478b78',
}
PROVIDER = r'''
#include <QString>
extern "C" Q_DECL_EXPORT QString parameter_name()
{
    return QStringLiteral("qt3d-module-\u4e2d");
}
'''
FIXTURE = r'''
#include "stringtoint_p.h"
#include <QByteArray>
#include <QFile>
#include <QString>
#include <dlfcn.h>
#include <cstdio>
using Qt3DRender::Render::StringToInt;
static QByteArray maps() {
    QFile file(QStringLiteral("/proc/self/maps"));
    if (!file.open(QIODevice::ReadOnly)) return {};
    return file.readAll();
}
int main(int argc, char **argv) {
    if (argc != 3) return 90;
    if (QByteArray(argv[1]) == "raw") {
        QChar data[] = {QChar('s'), QChar('h'), QChar('a'), QChar('d'), QChar('e')};
        QString borrowed = QString::fromRawData(data, 5);
        int id = StringToInt::lookupId(borrowed);
        for (auto &character : data) character = QChar('?');
        borrowed.clear();
        if (StringToInt::lookupString(id) != QStringLiteral("shade")) return 41;
        if (StringToInt::lookupId(QStringLiteral("shade")) != id) return 42;
        int empty = StringToInt::lookupId(QString());
        if (StringToInt::lookupId(QStringLiteral("")) != empty) return 43;
        std::puts("PASS: raw buffer lifetime and stable content IDs");
    } else {
        const QByteArray path(argv[2]);
        void *module = dlopen(path.constData(), RTLD_NOW | RTLD_LOCAL);
        if (!module || !maps().contains(path)) return 91;
        auto name = reinterpret_cast<QString (*)()>(dlsym(module, "parameter_name"));
        if (!name) return 92;
        QString literal = name();
        const int id = StringToInt::lookupId(literal);
        literal.clear();
        if (dlclose(module) || maps().contains(path)) return 93;
        if (StringToInt::lookupString(id) != QStringLiteral("qt3d-module-\u4e2d")) return 44;
        if (StringToInt::lookupId(QStringLiteral("qt3d-module-\u4e2d")) != id) return 45;
        std::puts("PASS: literal owner unmapped, cached name and ID preserved");
    }
    // The real process-wide cache is destroyed by the normal exit handlers.
    return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source-dir', type=Path, help='offline pristine files, still hash checked')
    parser.add_argument('--qt-major', choices=(5, 6), type=int, default=5)
    parser.add_argument('--patch', type=Path, help='override selected major version patch')
    parser.add_argument('--cxx', default='g++')
    parser.add_argument('--positive-only', action='store_true')
    args = parser.parse_args()
    commit, pins = (QT5_COMMIT, QT5_PINS) if args.qt_major == 5 else (QT6_COMMIT, QT6_PINS)
    if args.patch is None:
        args.patch = ROOT / f'patches/qt{args.qt_major}/all/30-qt3d-own-interned-strings.patch'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    sources = {}
    for name, digest in pins.items():
        url = f'https://raw.githubusercontent.com/qt/qt3d/{commit}/src/render/backend/{name}'
        data = (args.source_dir / name).read_bytes() if args.source_dir else urllib.request.urlopen(url, timeout=30).read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Pinned Qt3D source differs: ' + name)
        sources[name] = data
    core_package = f'Qt{args.qt_major}Core'
    host_core_version = subprocess.check_output(['pkg-config', '--modversion', core_package], text=True).strip()
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', core_package], text=True))
    common = [args.cxx, '-std=c++17', '-O2', '-fPIC', '-fno-gnu-unique']
    fixture = output / 'fixture.cpp'
    provider = output / 'provider.cpp'
    fixture.write_text(FIXTURE)
    provider.write_text(PROVIDER)
    module = output / 'literal-provider.so'
    rows = []

    def command(arguments, log, **kwargs):
        with log.open('wb') as stream:
            return subprocess.run([str(x) for x in arguments], stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=60, **kwargs)

    command([*common, '-shared', provider, '-o', module, *flags], output / 'provider-build.log', check=True)
    for variant in (['patched'] if args.positive_only else ['pristine', 'patched']):
        base = output / variant
        directory = base / 'qt3d/src/render/backend'
        directory.mkdir(parents=True)
        for name, data in sources.items():
            (directory / name).write_bytes(data)
        include = base / 'include/Qt3DRender/private'
        include.mkdir(parents=True)
        (include / 'qt3drender_global_p.h').write_text('#include <QtCore/qglobal.h>\n#define Q_3DRENDERSHARED_PRIVATE_EXPORT\n')
        if variant == 'patched':
            command(['patch', '--batch', '-p1', '-i', args.patch.resolve()], base / 'patch.log', cwd=base, check=True)
        binary = base / 'cache-control'
        command([*common, '-I', base / 'include', '-I', directory,
                 fixture, directory / 'stringtoint.cpp', '-o', binary, *flags, '-ldl'], base / 'build.log', check=True)
        for mode in ('raw', 'literal'):
            result = command([binary, mode, module], base / (mode + '.log'))
            row = dict(variant=variant, mode=mode, exit=result.returncode)
            rows.append(row)
            (output / 'result.json').write_text(json.dumps(dict(qt_major=args.qt_major, host_core_package=core_package,
                host_core_version=host_core_version, source_commit=commit, pins=pins,
                patch_sha256=hashlib.sha256(args.patch.read_bytes()).hexdigest(), results=rows,
                scope='Host Qt3D name ownership only; no native platform/plugin-owner qualification'), indent=2) + '\n')
            if variant == 'patched' and result.returncode != 0:
                raise ValueError('Patched cache failed: ' + mode)
            if variant == 'pristine' and result.returncode not in (41, 44, -11):
                raise ValueError('Pristine control failed to expose the lifetime problem: ' + mode)
    print(f'Qt{args.qt_major} real Qt3D cache ownership PASS; borrowed buffers, unmapped module literals and normal cache destruction')


if __name__ == '__main__':
    main()
