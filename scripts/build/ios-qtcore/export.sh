#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
generation=${1:?generation required}
mkdir -p /build/artifacts/logs
cp /build/"$generation"-*.log /build/artifacts/logs/
cp /build/runtime-configure.log /build/runtime-build.log /build/ios-availability-build.log /build/artifacts/logs/
/opt/llvm-21/bin/clang --version > /build/artifacts/compiler.txt
sha256sum /opt/llvm-21/bin/clang /opt/llvm-21/bin/ld64.lld > /build/artifacts/compiler.sha256
if [ "$generation" = qt5 ]; then
    cp /build/qt5-build/config.summary /build/artifacts/
    cp /build/qt5-build/lib/libQt5Core.prl /build/artifacts/
    cp /build/qt5-src/mkspecs/longreach-ios-simulator-clang/qmake.conf /build/artifacts/
else
    cp /build/qt6-build/config.summary /build/artifacts/
    cp /build/qt6-build/CMakeCache.txt /build/artifacts/
    cp /build/ios16.cmake /build/artifacts/
fi
