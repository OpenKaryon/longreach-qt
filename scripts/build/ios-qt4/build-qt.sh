#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
export IOS_SDK_VERSION=${IOS_SDK_VERSION:-4.3}
unset MACOSX_DEPLOYMENT_TARGET CC CXX CFLAGS CXXFLAGS LDFLAGS
archive=/downloads/qt-everywhere-opensource-src-4.8.7.tar.gz
echo "e2882295097e47fe089f8ac741a95fef47e0a73a3f3cdf21b56990638f626ea0  $archive" | sha256sum -c -
source=/build/qt-source-complete
if [ ! -f "$source/.ios4-patched" ]; then
    if [ -e "$source/configure" ]; then
        echo 'An incomplete unmanifested Qt source tree needs investigation' >&2
        exit 1
    fi
    mkdir -p "$source"
    tar -xzf "$archive" -C "$source" --strip-components=1
    cd "$source"
    for patch in /repo/patches/qt4/all/*.patch; do
        git apply "$patch"
    done
    # This profile, like Android, needs Qt3Support for the shared widgets gallery.
    git apply /repo/patches/qt4/android/04-qpa-qt3support.patch
    git apply /repo/patches/qt4/macos-tiger-llvm/02-xmlpatterns-background-mask.patch
    git apply /repo/patches/qt4/macos-tiger-llvm/03-javascriptcore-ceil.patch
    for patch in /repo/patches/qt4/ios/*.patch; do git apply "$patch"; done
    mkdir -p mkspecs/linux-ios-host-clang
    cp mkspecs/linux-g++/qplatformdefs.h mkspecs/linux-ios-host-clang/qplatformdefs.h
    cat >mkspecs/linux-ios-host-clang/qmake.conf <<'EOF'
include(../linux-g++/qmake.conf)
QMAKE_CC = /opt/llvm-21/bin/clang
QMAKE_CXX = /opt/llvm-21/bin/clang++
QMAKE_LINK = $$QMAKE_CXX
QMAKE_LINK_SHLIB = $$QMAKE_CXX
QMAKE_CXXFLAGS += -std=gnu++98
EOF
    touch .ios4-patched
fi
cd "$source"
python3 - <<'PY'
from pathlib import Path
import os,re
p=Path('mkspecs/common/ios/versions.conf')
text=p.read_text()
text,count=re.subn(r'^QMAKE_IPHONEOS_DEPLOYMENT_TARGET = .+$',
    'QMAKE_IPHONEOS_DEPLOYMENT_TARGET = '+os.environ.get('IOS_SDK_VERSION','4.3'),text,flags=re.M)
assert count==1
p.write_text(text)
PY
mkdir -p mkspecs/macx-iossimulator-longreach-llvm
sed "s/@IOS_SDK_VERSION@/$IOS_SDK_VERSION/g" /repo/scripts/build/ios-qt4/qmake.conf > mkspecs/macx-iossimulator-longreach-llvm/qmake.conf
printf '#include "../common/ios/qplatformdefs.h"\n' > mkspecs/macx-iossimulator-longreach-llvm/qplatformdefs.h
if [ "${1:-}" = prepare ]; then
    echo 'Original Qt4 source prepared with shared patches and the explicit QPA Qt3Support profile change'
    exit 0
fi
if [ ! -f .ios4-configured ]; then
    OPENSSL_LIBS='-L/build/tls/lib -lssl -lcrypto -llongreach-atomic' \
    ./configure -v -prefix /build/qt4-complete -opensource -confirm-license -release -static \
        -platform linux-ios-host-clang -xplatform macx-iossimulator-longreach-llvm -arch i386 -host-arch x86_64 \
        -qpa UIKit -no-framework -no-dwarf2 -no-pch -no-separate-debug-info \
        -nomake tools -nomake demos -nomake examples -nomake docs -nomake translations -nomake tests \
        -little-endian -host-little-endian \
        -no-webkit -no-phonon -no-phonon-backend -no-dbus -no-cups -no-nis -no-icu \
        -no-glib -no-gtkstyle -no-fontconfig -no-freetype -no-openvg \
        -no-sql-mysql -no-sql-psql -no-sql-odbc -qt-sql-sqlite \
        -openssl-linked -I/build/tls/include -L/build/tls/lib \
        -qt-zlib -qt-libpng -qt-libjpeg -qt-libtiff -qt-libmng \
        -opengl es2 -qt3support -xmlpatterns -script -scripttools -svg -declarative \
        -no-javascript-jit -multimedia -audio-backend -accessibility -stl -exceptions -largefile \
        > /build/qt4-complete-configure.log 2>&1 || { tail -n 75 /build/qt4-complete-configure.log; exit 1; }
    touch .ios4-configured
fi
grep -q openssl-linked mkspecs/qconfig.pri
if grep -Eq '^#define QT_NO_(SSL|OPENSSL)( |$)' src/corelib/global/qconfig.h; then
    echo 'Qt4 configure disabled the required TLS backend' >&2
    exit 1
fi
make -C src -j"${PARALLEL_JOBS:-3}" sub-moc sub-rcc sub-uic sub-corelib sub-gui sub-network sub-xml sub-sql sub-testlib sub-qt3support sub-opengl sub-xmlpatterns sub-multimedia sub-svg sub-script sub-declarative sub-scripttools sub-plugins sub-imports > /build/qt4-complete-core-build.log 2>&1 || {
    tail -n 85 /build/qt4-complete-core-build.log; exit 1;
}
test -s lib/libQtCore.a
bin/qmake -v
echo 'Qt4 static modules compiled; native qualification is a separate step'

cd /build/qt-source-complete/src/plugins/platforms/uikit
/build/qt-source-complete/bin/qmake platform.pro
make -j"${PARALLEL_JOBS:-3}" > /build/qt4-complete-uikit-build.log 2>&1 || { tail -n 50 /build/qt4-complete-uikit-build.log; exit 1; }
make -C /build/qt-source-complete -j"${PARALLEL_JOBS:-3}" install > /build/qt4-complete-install.log 2>&1
make install >> /build/qt4-complete-install.log 2>&1
python3 - <<'PY'
from pathlib import Path
prl=Path('/build/qt4-complete/lib/libQtNetwork.prl').read_text()
for library in ['-lssl','-lcrypto','-llongreach-atomic']:
    assert library in prl.split(), 'Installed QtNetwork PRL lost static TLS dependency: '+library
PY
