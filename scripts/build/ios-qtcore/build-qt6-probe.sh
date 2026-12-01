#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
mkdir -p /build/qt6-probe-src /build/artifacts
cat > /build/qt6-probe-src/CMakeLists.txt <<'EOF'
cmake_minimum_required(VERSION 3.21)
project(LongreachIOSCoreProbe LANGUAGES CXX)
set(CMAKE_AUTOMOC ON)
list(APPEND CMAKE_MODULE_PATH /build/qt6-src/cmake)
find_package(Qt6 6.8.5 EXACT REQUIRED COMPONENTS Core)
add_executable(qt6-ios-core-probe /build/core-probe.cpp)
set_target_properties(qt6-ios-core-probe PROPERTIES
    qt_no_entrypoint TRUE MACOSX_BUNDLE FALSE CXX_STANDARD 23 CXX_STANDARD_REQUIRED TRUE CXX_EXTENSIONS FALSE)
target_link_libraries(qt6-ios-core-probe PRIVATE Qt6::Core)
EOF
cmake -S /build/qt6-probe-src -B /build/qt6-probe -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=/build/ios16.cmake -DCMAKE_BUILD_TYPE=Release \
    -DQt6_DIR=/build/qt6-build/lib/cmake/Qt6 \
    -DQT_HOST_PATH=/opt/qt6-host-llvm21 > /build/qt6-probe-configure.log 2>&1 || { tail -n 45 /build/qt6-probe-configure.log; exit 1; }
cmake --build /build/qt6-probe --parallel "${PARALLEL_JOBS:-3}" > /build/qt6-probe-build.log 2>&1 || { tail -n 45 /build/qt6-probe-build.log; exit 1; }
cp /build/qt6-probe/qt6-ios-core-probe /build/artifacts/
/opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min --needed-libs /build/qt6-probe/qt6-ios-core-probe > /build/artifacts/qt6-ios-core-probe.macho.txt
sha256sum /build/artifacts/qt6-ios-core-probe
