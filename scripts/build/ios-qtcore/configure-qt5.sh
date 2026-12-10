#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
root=/build
sdk=$root/sdk/iPhoneSimulator.sdk
src=$root/qt5-src
mkdir -p "$root/bin" "$src/mkspecs/longreach-ios-simulator-clang/features" "$root/qt5-build"
bash /repo/scripts/build/ios-qtcore/build-runtime.sh 12.0
bash /repo/scripts/build/ios-qtcore/write-drivers.sh 12.0
bash /repo/scripts/build/ios-examples/build-availability.sh > /build/ios-availability-build.log 2>&1 \
    || { tail -n 60 /build/ios-availability-build.log; exit 1; }
cat > "$src/mkspecs/longreach-ios-simulator-clang/features/default_pre.prf" <<EOF
include($src/mkspecs/features/default_pre.prf)
EOF
cat > "$src/mkspecs/longreach-ios-simulator-clang/features/default_post.prf" <<EOF
include($src/mkspecs/features/default_post.prf)
EOF
cat > "$src/mkspecs/longreach-ios-simulator-clang/qmake.conf" <<'EOF'
include(../common/ios.conf)
include(../common/gcc-base-mac.conf)
include(../common/clang.conf)
include(../common/clang-mac.conf)
include(../common/uikit/clang.conf)
include(../common/uikit/qmake.conf)
CONFIG -= sdk app_bundle asset_catalogs rez
CONFIG += simulator objective_c
QMAKE_MAC_SDK = iphonesimulator
QMAKE_MAC_SDK_PATH = /build/sdk/iPhoneSimulator.sdk
QMAKE_MAC_SDK_VERSION = 17.2
QMAKE_IOS_DEPLOYMENT_TARGET = 12.0
QMAKE_APPLE_SIMULATOR_ARCHS = x86_64
QMAKE_APPLE_DEVICE_ARCHS = x86_64
QMAKE_CC = /build/bin/ios-cc
QMAKE_CXX = /build/bin/ios-cxx
QMAKE_LINK = $$QMAKE_CXX
QMAKE_LINK_SHLIB = $$QMAKE_CXX
QMAKE_AR = /opt/llvm-21/bin/llvm-ar cqs
QMAKE_RANLIB = /opt/llvm-21/bin/llvm-ranlib
QMAKE_NM = /opt/llvm-21/bin/llvm-nm -P
QMAKE_STRIP = /opt/llvm-21/bin/llvm-strip
load(qt_config)
EOF
# Keep unchanged platform headers' timestamps, so cached objects remain reusable.
if ! cmp -s "$src/mkspecs/macx-ios-clang/qplatformdefs.h" "$src/mkspecs/longreach-ios-simulator-clang/qplatformdefs.h"; then
    cp "$src/mkspecs/macx-ios-clang/qplatformdefs.h" "$src/mkspecs/longreach-ios-simulator-clang/"
fi
# Keep the project's common Qt fixes. The existing patch paths include qtbase/.
if [ ! -f "$root/qt5-patches-applied" ]; then
    for patch in /repo/patches/qt5/all/*.patch; do
        grep -q '^diff --git a/qtbase/' "$patch" || continue
        if ! (cd "$src" && git apply -p2 --reverse --check "$patch") 2>/dev/null; then
            (cd "$src" && git apply -p2 "$patch")
        fi
    done
    touch "$root/qt5-patches-applied"
fi
# Explicit cross-SDK regression of the same legacy backports.
if [ "${IOS_APPLY_LEGACY_BACKPORTS:-0}" = 1 ]; then
    for series in ios-legacy-core ios-legacy-gui; do
        for patch in /repo/patches/qt5/"$series"/*.patch; do
            if ! (cd "$src" && git apply -p2 --reverse --check "$patch") 2>/dev/null; then
                (cd "$src" && git apply -p2 "$patch")
            fi
        done
    done
fi
profile_args=()
case "${IOS_BUILD_PROFILE:-core}" in
    core) profile_args=(-no-gui -no-widgets -no-opengl -no-feature-sql -no-feature-testlib -no-feature-network) ;;
    examples) profile_args=(-opengl es2 -no-openssl -securetransport -sql-sqlite -qt-sqlite -qt-libpng -qt-libjpeg -qt-freetype -qt-harfbuzz) ;;
    *) echo "Unknown IOS_BUILD_PROFILE" >&2; exit 2 ;;
esac
unset QMAKEFEATURES
cd "$root/qt5-build"
"$src/configure" -prefix /build/qt5-sdk -hostprefix /build/qt5-host \
    -platform linux-g++ -xplatform longreach-ios-simulator-clang -sdk iphonesimulator \
    -release -static -opensource -confirm-license -c++std c++17 \
    "${profile_args[@]}" -no-dbus -no-icu -no-iconv -no-pch \
    -qt-zlib -qt-pcre -nomake examples -nomake tests \
    > "$root/qt5-configure.log" 2>&1 || { tail -n 60 "$root/qt5-configure.log"; exit 1; }
tail -n 45 "$root/qt5-configure.log"
