#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later

set -euo pipefail
source /repo/scripts/build/qt6-android/target-config.sh
source=/work/api21/qt-src
build=/work/api21/qt-sdk-build
prefix=$sdk_prefix
phase=${1:-all}
archive=/repo/downloads/qt-everywhere-src-6.8.5.tar.xz
echo 'c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9  '"$archive" | sha256sum -c -
if [[ ! -f "$source/configure" ]]; then
    mkdir -p "$source"
    tar -xJf "$archive" --strip-components=1 -C "$source" --exclude='*/qtwebengine/*'
fi
python3 /repo/scripts/build/qt6-android/apply-qt-patches.py /repo "$source" "$archive"
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
unset PKG_CONFIG_SYSROOT_DIR PKG_CONFIG_PATH
export PKG_CONFIG_LIBDIR=/opt/openssl-api21/lib/pkgconfig
link_options=()
if [[ "$abi" == x86 ]]; then
    # The i386 assembler uses local PC-relative references to OpenSSL's CPU
    # capabilities. Keep the statically linked archives private in each DSO,
    # including MODULE plugins, so LLD can bind those references locally.
    link_options=(
        -DCMAKE_SHARED_LINKER_FLAGS=-Wl,--exclude-libs,libssl.a:libcrypto.a
        -DCMAKE_MODULE_LINKER_FLAGS=-Wl,--exclude-libs,libssl.a:libcrypto.a
    )
fi
if [[ "$phase" != build ]]; then
# Preserve actionable compiler/link diagnostics in Docker's log on failure.
trap 'result=$?; if [[ -f "$build/CMakeFiles/CMakeError.log" ]]; then cat "$build/CMakeFiles/CMakeError.log"; fi; exit "$result"' ERR
cmake -S "$source" -B "$build" -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=/opt/longreach-android-api21/toolchain.cmake \
    -DQT_HOST_PATH=/opt/qt6-host-llvm21 -DCMAKE_INSTALL_PREFIX="$prefix" \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=17 \
    -DCMAKE_C_FLAGS=-DANDROID -DCMAKE_CXX_FLAGS=-DANDROID -DCMAKE_ASM_FLAGS=-DANDROID \
    -DBUILD_SHARED_LIBS=ON -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF \
    -DBUILD_qtwebengine=OFF -DBUILD_qtwayland=OFF \
    -DQT_FEATURE_dbus=OFF -DQT_FEATURE_glib=OFF -DQT_FEATURE_icu=OFF \
    -DQT_FEATURE_iconv=OFF -DINPUT_opengl=es2 -DQT_FEATURE_vulkan=OFF \
    -DINPUT_zlib=qt -DINPUT_pcre=qt -DINPUT_libpng=qt -DINPUT_libjpeg=qt \
    -DINPUT_freetype=qt -DINPUT_harfbuzz=qt -DINPUT_sqlite=qt \
    -DINPUT_openssl=linked -DOPENSSL_ROOT_DIR=/opt/openssl-api21 -DOPENSSL_USE_STATIC_LIBS=ON \
    -DCMAKE_PREFIX_PATH=/opt/openssl-api21 -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
    -DCMAKE_DISABLE_FIND_PACKAGE_Clang=ON \
    -DCMAKE_JOB_POOLS=link_pool=1 -DCMAKE_JOB_POOL_LINK=link_pool \
    -DQT_QMAKE_TARGET_MKSPEC=android-clang -DQT_QMAKE_DEVICE_OPTIONS=ANDROID_PLATFORM=android-21 \
    "${link_options[@]}"
trap - ERR
fi
if [[ "$phase" == configure ]]; then
    exit 0
fi
mkdir -p /out
native_log=${LONGREACH_QT6_NATIVE_LOG:-/out/qt-sdk-build.log}
mkdir -p "$(dirname "$native_log")"
# Keep the complete compiler/install output in the sealed producer reports.
# Limit console progress so repeated warnings cannot exhaust BuildKit's log cap.
native_failure_log() {
    tail -n 120 "$native_log"
    sha256sum "$native_log"
    echo 'The host failure-export target preserves the complete native log outside this console.'
}
if ! cmake --build "$build" --parallel "${PARALLEL_JOBS:-2}" 2>&1 | tee "$native_log" | python3 -u -c '
import re, sys
for line in sys.stdin:
    match = re.match(r"^\[([0-9]+)/([0-9]+)\] ", line)
    if match and (int(match[1]) == 1 or int(match[1]) % 100 == 0 or match[1] == match[2]):
        sys.stdout.write(line)
        sys.stdout.flush()
'; then
    native_failure_log
    exit 1
fi
if ! cmake --install "$build" >>"$native_log" 2>&1; then
    native_failure_log
    exit 1
fi
if [[ "$native_log" != /out/qt-sdk-build.log ]]; then
    cp "$native_log" /out/qt-sdk-build.log
fi
echo "Qt native build and installation completed; full log: $native_log"
cp "$build/config.summary" /out/qt-sdk-config.summary
find "$prefix/lib" -maxdepth 1 -type f -name 'libQt6*.so' -printf '%f\n' | sort > /out/sdk-modules.txt
