#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon

set -euo pipefail

version=${QT_FULL_VERSION:-5.15.19}
source=/build/qt-everywhere-src-$version
archive=/src/qt.tar.xz
prefix=${QT_INSTALL_DIR:?}
echo "${QT_SHA256:?}  $archive" | sha256sum -c -
profile=${LICENSE_PROFILE:-gpl-enabled}
license_args=$(sh /src/license-configure-args.sh qt5 "$profile")
wayland-scanner --version

mkdir -p /build/qt
tar -xJf "$archive" -C /build --exclude='*/qtwebengine/*'
for patch in /src/patches/qt5/{all,linux,linux-lucid-llvm}/*.patch /src/mapbox-clang21.patch; do
    (cd "$source" && git apply "$patch")
done
spec="$source/qtbase/mkspecs/linux-lucid-clang"
mkdir "$spec"
cp /src/qt5-lucid/mkspecs/linux-lucid-clang/qmake.conf "$spec/"
cp /src/qt5-lucid/mkspecs/linux-lucid-g++/qplatformdefs.h "$spec/"

cd /build/qt
"$source/configure" -opensource -confirm-license -prefix "$prefix" \
    -platform linux-g++ -xplatform linux-lucid-clang -pkg-config \
    OPENSSL_PATH=/opt/openssl-lucid OPENSSL_LIBS="-L/opt/openssl-lucid/lib64 -L/opt/openssl-lucid/lib -lssl -lcrypto -ldl -pthread" \
    -no-avx -c++std c++14 -static -optimize-size -release \
    -xcb -bundled-xcb-xinput -xkbcommon -fontconfig -system-freetype \
    -nomake examples -nomake tests -nomake tools \
    -no-cups -dbus-runtime -alsa -pulseaudio -gstreamer 1.0 -speechd -gif -no-iconv -no-icu -no-glib \
    -opengl desktop -openssl-linked -no-openvg -no-pch \
    -sql-sqlite -qt-sqlite -ssl -no-libudev -no-libinput -no-mtdev -no-tslib \
    -make libs -qt-harfbuzz -qt-libjpeg -qt-libpng -qt-pcre -qt-zlib -skip qtwebengine $license_args

grep -E '^Qt Wayland Client \.+ yes$' config.summary
grep -E '^Qt Wayland Compositor \.+ yes$' config.summary
make -j"${PARALLEL_JOBS:-4}"
make install
install -m 644 config.summary "$prefix/qt-config.summary"
for module in Core Widgets WaylandClient WaylandCompositor; do
    test -f "$prefix/lib/libQt5$module.a"
done
test -f "$prefix/plugins/geoservices/libqtgeoservices_mapboxgl.a"
if [ "$profile" != lgpl-friendly ]; then
    for importer in assimp uip; do
        test -f "$prefix/plugins/assetimporters/lib$importer.a"
    done
    for tool in balsam meshdebug; do
        test -x "$prefix/bin/$tool"
    done
fi
test "$("$prefix/bin/qmake" -query QT_VERSION)" = "$version"

# Global patch29 must remove the second strong shader-language metaobject,
# including on these non-iOS static SDKs. Inspect and strictly link real objects.
python3 /src/qt5-shader-ownership.py --sdk "$prefix" \
    --llvm-bindir /opt/llvm-21/bin --output /build/qt5-shader-language-probe

# Force Qt's bundled XInput object to resolve against the old core libxcb.
/opt/llvm-runtime-lucid/bin/target-cc /src/qt5-xcb-lucid-link.c \
    "$prefix/lib/libQt5XcbQpa.a" \
    /opt/sysroot-lucid/usr/local/lib/libxcb-lucid-compat.a \
    -lxcb -ldl -o /build/qt5-xcb-link-probe
