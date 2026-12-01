#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
mkdir -p /build/qt5-probe /build/artifacts
cat > /build/qt5-probe/probe.pro <<'EOF'
TEMPLATE = app
TARGET = qt5-ios-core-probe
QT = core
CONFIG += console release
CONFIG -= app_bundle debug debug_and_release
QMAKE_CXXFLAGS += -std=c++23
QMAKE_CXXFLAGS_CXX11 = -std=c++23
QMAKE_CXXFLAGS_CXX14 = -std=c++23
QMAKE_CXXFLAGS_CXX1Z = -std=c++23
QMAKE_CXXFLAGS_CXX17 = -std=c++23
QMAKE_CXXFLAGS_CXX2A = -std=c++23
SOURCES = /build/core-probe.cpp
EOF
cd /build/qt5-probe
/build/qt5-build/bin/qmake probe.pro > /build/qt5-probe-qmake.log 2>&1
make -j"${PARALLEL_JOBS:-3}" > /build/qt5-probe-build.log 2>&1 || { tail -n 40 /build/qt5-probe-build.log; exit 1; }
cp qt5-ios-core-probe /build/artifacts/
/opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min --needed-libs qt5-ios-core-probe > /build/artifacts/qt5-ios-core-probe.macho.txt
sha256sum qt5-ios-core-probe
