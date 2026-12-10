#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
sdk=/build/sdk/iPhoneSimulator.sdk
src=/build/qt6-src
cmake=$(command -v cmake)
echo 'c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9  /downloads/qt-everywhere-src-6.8.5.tar.xz' | sha256sum -c -
mkdir -p "$src"
if [ ! -f "$src/CMakeLists.txt" ]; then
    tar -xJf /downloads/qt-everywhere-src-6.8.5.tar.xz -C "$src" --strip-components=2 qt-everywhere-src-6.8.5/qtbase
fi
if [ ! -f /build/qt6-patches-applied ]; then
    for patch in /repo/patches/qt6/all/*.patch; do
        grep -Eq '^(diff --git a/qtbase/|--- a/qtbase/)' "$patch" || continue
        if ! (cd "$src" && git apply -p2 --reverse --check "$patch") 2>/dev/null; then
            (cd "$src" && git apply -p2 "$patch")
        fi
    done
    touch /build/qt6-patches-applied
fi
# UIKit-specific changes apply independently of the common-patches marker.
for patch in /repo/patches/qt6/ios/*.patch; do
    [ -f "$patch" ] || continue
    if ! (cd "$src" && git apply -p2 --reverse --check "$patch") 2>/dev/null; then
        (cd "$src" && git apply -p2 "$patch")
    fi
done
# Explicit cross-SDK regression of the same legacy backports.
if [ "${IOS_APPLY_LEGACY_BACKPORTS:-0}" = 1 ]; then
    for series in ios-legacy-core ios-legacy-gui; do
        for patch in /repo/patches/qt6/"$series"/*.patch; do
            if ! (cd "$src" && git apply -p2 --reverse --check "$patch") 2>/dev/null; then
                (cd "$src" && git apply -p2 "$patch")
            fi
        done
    done
fi
bash /repo/scripts/build/ios-qtcore/build-runtime.sh 16.0
bash /repo/scripts/build/ios-qtcore/write-drivers.sh 16.0
bash /repo/scripts/build/ios-examples/build-availability.sh > /build/ios-availability-build.log 2>&1 \
    || { tail -n 60 /build/ios-availability-build.log; exit 1; }
cat > /build/ios16.cmake <<EOF
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_OSX_SYSROOT "$sdk" CACHE PATH "Original Simulator SDK" FORCE)
set(CMAKE_OSX_ARCHITECTURES x86_64 CACHE STRING "Simulator architecture" FORCE)
set(CMAKE_OSX_DEPLOYMENT_TARGET 16.0 CACHE STRING "Qt6 source default" FORCE)
set(CMAKE_C_COMPILER /build/bin/ios16-cc)
set(CMAKE_CXX_COMPILER /build/bin/ios16-cxx)
set(CMAKE_OBJC_COMPILER /build/bin/ios16-cc)
set(CMAKE_OBJCXX_COMPILER /build/bin/ios16-cxx)
set(CMAKE_ASM_COMPILER /build/bin/ios16-cc)
foreach(lang C CXX OBJC OBJCXX ASM)
    set(CMAKE_\${lang}_COMPILER_TARGET x86_64-apple-ios16.0-simulator)
endforeach()
set(CMAKE_AR /opt/llvm-21/bin/llvm-ar)
set(CMAKE_RANLIB /opt/llvm-21/bin/llvm-ranlib)
set(CMAKE_LINKER /opt/llvm-21/bin/ld64.lld)
set(CMAKE_INSTALL_NAME_TOOL /opt/osxcross/target/bin/x86_64-apple-darwin23-install_name_tool)
set(CMAKE_STRIP /opt/llvm-21/bin/llvm-strip)
set(CMAKE_NM /opt/llvm-21/bin/llvm-nm)
set(CMAKE_FIND_ROOT_PATH "$sdk" /build/qt6-sdk /build/qt6-build)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
foreach(kind LIBRARY INCLUDE PACKAGE)
    set(CMAKE_FIND_ROOT_PATH_MODE_\${kind} ONLY)
endforeach()
EOF
case "${IOS_BUILD_PROFILE:-core}" in
    core) profile_features=OFF ;;
    examples) profile_features=ON ;;
    *) echo "Unknown IOS_BUILD_PROFILE" >&2; exit 2 ;;
esac
unset CC CXX CFLAGS CXXFLAGS LDFLAGS MACOSX_DEPLOYMENT_TARGET
"$cmake" -S "$src" -B /build/qt6-build -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=/build/ios16.cmake -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/build/qt6-sdk -DQT_HOST_PATH=/opt/qt6-host-llvm21 \
    -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF \
    -DFEATURE_gui="$profile_features" -DFEATURE_widgets="$profile_features" -DFEATURE_network="$profile_features" \
    -DFEATURE_sql="$profile_features" -DFEATURE_testlib="$profile_features" -DFEATURE_dbus=OFF -DFEATURE_icu=OFF \
    -DINPUT_pcre=qt \
    -DQT_INTERNAL_APPLE_SDK_VERSION=17.2 -DQT_INTERNAL_XCODE_VERSION=15.2 \
    -DQT_CREATE_VERSIONED_HARD_LINK=OFF -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    > /build/qt6-configure.log 2>&1 || { tail -n 70 /build/qt6-configure.log; exit 1; }
tail -n 35 /build/qt6-configure.log
