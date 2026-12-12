#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""CI-only dispatch control of the pinned, patched Qt3D initialization function.

Uses host Qt value types and a recording GL provider, not a graphics context.
It does not qualify a target SDK, renderer, allocation lifetime or native exit.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {
    5: ('c3892c3ee3c0a2b8a050d0a1532f34806636eade',
        '0807b1f2f7593e184dd02dc329c738c54592318230fbeeb596fb83b7a16eb89c'),
    6: ('3c616e51375fd4d03ca6942e93c2574d74c09480',
        'd00e78ff3f829f522862ecf99652985b3439e87063699583fdad7e801e6321a9'),
}
RELATIVE = 'qt3d/src/plugins/renderers/opengl/graphicshelpers/graphicscontext.cpp'
FIXTURE = r'''
#include <QByteArray>
#include <QSet>
#include <QSurfaceFormat>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
using GLint = int;
using GLuint = unsigned;
constexpr unsigned GL_MAX_TEXTURE_IMAGE_UNITS = 0x8872;
constexpr unsigned GL_MAX_IMAGE_UNITS = 0x8f38;
struct NoDebug {
    template<class T> NoDebug &operator<<(const T &) { return *this; }
};
#define qCDebug(category) NoDebug()
struct Driver {
    bool supportsImages;
    int units;
    int imageQueries = 0;
    int textureQueries = 0;
    void glGetIntegerv(unsigned token, int *value) {
        if (token == GL_MAX_TEXTURE_IMAGE_UNITS) { ++textureQueries; *value = 16; }
        else if (token == GL_MAX_IMAGE_UNITS) {
            ++imageQueries;
            // The native API21 control returned -59 plus GL_INVALID_ENUM.
            // No allocation is attempted from this deliberately invalid limit.
            *value = supportsImages ? units : -59;
        } else std::abort();
    }
};
struct Context {
    bool es;
    QSurfaceFormat value;
    QSet<QByteArray> extensionSet;
    Driver driver;
    Driver *functions() { return &driver; }
    QSurfaceFormat format() const { return value; }
    bool isOpenGLES() const { return es; }
    bool hasExtension(const QByteArray &name) const { return extensionSet.contains(name); }
    QSet<QByteArray> extensions() const { return extensionSet; }
    unsigned defaultFramebufferObject() const { return 73; }
};
struct GraphicsContext {
    bool m_initialized = false;
    bool m_supportsVAO = false;
    int m_maxTextureUnits = 0;
    int m_maxImageUnits = 0;
    unsigned m_defaultFBO = 0;
    Context *m_gl;
    void initialize();
};
@INITIALIZE@
struct Case { const char *name; bool es; int major; int minor; bool arb; bool supports; };
int main(int argc, char **argv) {
    if (argc != 2) return 90;
    const bool patched = QByteArray(argv[1]) == "patched";
    const Case cases[] = {
        {"es2",true,2,0,false,false}, {"es3.0",true,3,0,false,false},
        {"es2-desktop-arb-ignored",true,2,0,true,false},
        {"es3.1",true,3,1,false,true}, {"es3.2",true,3,2,false,true},
        {"future-es4.0",true,4,0,false,true},
        {"gl2.0",false,2,0,false,false}, {"gl3.3",false,3,3,false,false},
        {"gl4.1",false,4,1,false,false}, {"gl4.2",false,4,2,false,true},
        {"gl4.3",false,4,3,false,true}, {"gl4.6",false,4,6,false,true},
        {"future-gl5.0",false,5,0,false,true},
        {"gl3.0-arb",false,3,0,true,true}, {"gl3.3-arb",false,3,3,true,true}
    };
    int checks = 0;
    for (const Case &item : cases) {
        for (int units : {1, 8, 64}) {
            Context context{item.es, {}, {}, {item.supports, units}};
            context.value.setVersion(item.major, item.minor);
            if (item.arb) context.extensionSet.insert(QByteArrayLiteral("GL_ARB_shader_image_load_store"));
            GraphicsContext graphics;
            graphics.m_gl = &context;
            graphics.initialize();
            const int expectedQueries = (patched && !item.supports) ? 0 : 1;
            const int expectedLimit = item.supports ? units : (patched ? 0 : -59);
            if (context.driver.imageQueries != expectedQueries || graphics.m_maxImageUnits != expectedLimit
                    || context.driver.textureQueries != 1 || graphics.m_maxTextureUnits != 16
                    || !graphics.m_initialized || graphics.m_defaultFBO != 73
                    || graphics.m_supportsVAO != (item.major >= 3)) {
                std::fprintf(stderr,"FAIL %s units=%d queries=%d limit=%d\n",item.name,units,
                             context.driver.imageQueries,graphics.m_maxImageUnits);
                return 41;
            }
            ++checks;
        }
    }
    std::printf("PASS: %s %d query dispatch controls; no limit-dependent allocation\n",argv[1],checks);
    return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--qt-major', type=int, choices=(5, 6), default=6)
    args = parser.parse_args()
    commit, pin = PROFILES[args.qt_major]
    qt = f'Qt{args.qt_major}'
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        parser.error('This control, including its pristine invalid-query variant, runs in CI only')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    url = f'https://raw.githubusercontent.com/qt/qt3d/{commit}/{RELATIVE.removeprefix("qt3d/")}'
    original = urllib.request.urlopen(url, timeout=30).read()
    if hashlib.sha256(original).hexdigest() != pin:
        raise ValueError('Pinned original GraphicsContext differs')
    flags = shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs',qt+'Core',qt+'Gui'],text=True))
    version = subprocess.check_output(['pkg-config','--modversion',qt+'Core'],text=True).strip()
    patch = ROOT / f'patches/qt{args.qt_major}/all/31-qt3d-image-unit-capability.patch'
    if f'diff --git a/{RELATIVE}' not in patch.read_text():
        raise ValueError('Common module patch must be selected by the iOS recipe')
    results = []
    for variant in ('pristine', 'patched'):
        base = output / variant
        source = base / RELATIVE
        source.parent.mkdir(parents=True)
        source.write_bytes(original)
        if variant == 'patched':
            with (base/'patch.log').open('wb') as log:
                subprocess.run(['patch','--batch','-p1','-i',str(patch)],cwd=base,
                               stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
        text = source.read_text()
        signature = 'void GraphicsContext::initialize()\n{'
        if text.count(signature) != 1:
            raise ValueError('Unexpected original initialization definition')
        start = text.index(signature)
        finish = text.index('\n}\n', start) + 3
        function = text[start:finish]
        fixture = base/'control.cpp'
        fixture.write_text(FIXTURE.replace('@INITIALIZE@',function))
        binary = base/'control'
        with (base/'build.log').open('wb') as log:
            subprocess.run(['c++','-std=c++17','-O2','-fPIC',str(fixture),'-o',str(binary),*flags],
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        with (base/'run.log').open('wb') as log:
            result = subprocess.run([str(binary),variant],stdout=log,stderr=subprocess.STDOUT,timeout=30)
        results.append(dict(variant=variant,exit=result.returncode,controls=45,
                            exact_function_sha256=hashlib.sha256(function.encode()).hexdigest()))
        (output/'result.json').write_text(json.dumps(dict(qt_major=args.qt_major,source_commit=commit,source_sha256=pin,
            patch_sha256=hashlib.sha256(patch.read_bytes()).hexdigest(),host_QtCore_version=version,
            results=results,scope='Exact Qt3D initialization function with recording provider only; no target SDK/driver/renderer/native qualification'),indent=2)+'\n')
        if result.returncode:
            raise ValueError(f'{variant} query dispatch control failed')
    print(f'{qt} pinned Qt3D image-unit dispatch PASS: 45 pristine +45 patched controls; no GPU or large allocation')


if __name__ == '__main__':
    main()
