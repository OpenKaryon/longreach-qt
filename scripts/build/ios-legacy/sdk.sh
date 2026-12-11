#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
generation=${1:?generation required}
jobs=${PARALLEL_JOBS:-3}
target_platform=${IOS_TARGET_PLATFORM:-simulator}
architecture=${IOS_TARGET_ARCH:-i386}
qt_spec=longreach-ios-legacy-simulator-clang
qt_sdk=iphonesimulator
if [ "$target_platform" = device ]; then qt_spec=longreach-ios-legacy-device-clang; qt_sdk=iphoneos; fi
unset CC CXX CFLAGS CXXFLAGS LDFLAGS MACOSX_DEPLOYMENT_TARGET QMAKEFEATURES
run_logged() {
    local log=$1; shift
    if ! "$@" > "$log" 2>&1; then tail -n 75 "$log"; return 1; fi
}
if [ -f /work/sdk-manifest.json ]; then
    python3 /repo/scripts/build/ios-legacy/manifest.py verify "$generation"
    exit 0
fi
if [ -f /work/sdk-inputs.json ]; then
    cmp /inputs/build-inputs.json /work/sdk-inputs.json
else
    cp /inputs/build-inputs.json /work/sdk-inputs.json
fi
if [ ! -f /build/sdk-provider-resolution.json ]; then
    bash /repo/scripts/build/ios-qt4/verify-frontend.sh
    bash /repo/scripts/build/ios-qt4/prepare-sdk.sh
fi
if [ ! -f /build/runtime-ready ]; then
    bash /repo/scripts/build/ios-qt4/build-runtime.sh
    touch /build/runtime-ready
fi
if [ "$target_platform" = device ] && [ ! -f /build/arm-builtins-ready ]; then
    bash /repo/scripts/build/ios-legacy/build-arm-builtins.sh
    touch /build/arm-builtins-ready
fi
python3 /repo/scripts/build/ios-legacy/prepare.py "$generation"
if [ ! -f /work/tls-ready ]; then
    run_logged /work/tls-build.log bash /repo/scripts/build/ios-qtcore/build-legacy-tls.sh \
        /downloads/openssl-3.5.7.tar.gz /downloads/llvm-project-21.1.8.src.tar.xz \
        /work/tls-build /work/tls /work/bin/legacy-c \
        /opt/llvm-21/bin/llvm-ar /opt/llvm-21/bin/llvm-ranlib
    touch /work/tls-ready
fi
if [ ! -f /work/compiler-driver-checked ]; then
    timeout 45s bash /repo/scripts/tests/ios-legacy/compiler-driver.sh /work/bin/legacy-cxx \
        /opt/llvm-21/bin/llvm-readobj /work/compiler-driver-control "$architecture"
    touch /work/compiler-driver-checked
fi
source=/work/sources
base="$source/qtbase"
mkdir -p "/work/$generation-build"
if [ "$generation" = qt5 ]; then
    if [ ! -f /work/base-configured ]; then
        (cd /work/qt5-build && run_logged /work/base-configure.log "$base/configure" \
            -prefix /work/qt5-sdk -hostprefix /work/qt5-host \
            -platform linux-g++ -xplatform "$qt_spec" -sdk "$qt_sdk" \
            -release -static -opensource -confirm-license -c++std c++17 \
            -opengl es2 -openssl-linked -no-securetransport \
            -sql-sqlite -qt-sqlite -qt-libpng -qt-libjpeg -qt-freetype -qt-harfbuzz \
            -no-dbus -no-icu -no-iconv -no-pch -qt-zlib -qt-pcre -nomake examples -nomake tests \
            -I /work/tls/include -L /work/tls/lib \
            'OPENSSL_LIBS=-L/work/tls/lib -lssl -lcrypto -llongreach-atomic')
        touch /work/base-configured
    fi
    run_logged /work/base-generate.log make -C /work/qt5-build -j"$jobs" sub-src-qmake_all
    run_logged /work/base-build.log make -C /work/qt5-build/src -j"$jobs"
    run_logged /work/base-install.log make -C /work/qt5-build install
else
    run_logged /work/base-configure.log cmake -S "$base" -B /work/qt6-build -G Ninja \
        -DCMAKE_TOOLCHAIN_FILE=/work/legacy.cmake -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/work/qt6-sdk -DQT_HOST_PATH=/opt/qt6-host-llvm21 \
        -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF \
        -DFEATURE_gui=ON -DFEATURE_widgets=ON -DFEATURE_network=ON -DFEATURE_sql=ON -DFEATURE_testlib=ON \
        -DFEATURE_dbus=OFF -DFEATURE_icu=OFF -DFEATURE_securetransport=OFF \
        -DFEATURE_openssl=ON -DFEATURE_openssl_linked=ON -DFEATURE_ssl=ON \
        -DINPUT_openssl=linked -DOPENSSL_USE_STATIC_LIBS=TRUE \
        -DOPENSSL_ROOT_DIR=/work/tls -DOPENSSL_INCLUDE_DIR=/work/tls/include \
        -DOPENSSL_SSL_LIBRARY=/work/tls/lib/libssl.a -DOPENSSL_CRYPTO_LIBRARY=/work/tls/lib/libcrypto.a \
        -DCMAKE_C_STANDARD_LIBRARIES=/work/tls/lib/liblongreach-atomic.a \
        -DCMAKE_CXX_STANDARD_LIBRARIES=/work/tls/lib/liblongreach-atomic.a \
        -DFEATURE_graphicsframecapture=OFF -DFEATURE_permissions=OFF -DFEATURE_metal=OFF \
        -DFEATURE_opengl=ON -DFEATURE_opengles2=ON -DINPUT_pcre=qt \
        -DQT_FORCE_WARN_APPLE_SDK_AND_XCODE_CHECK=ON \
        -DQT_INTERNAL_APPLE_SDK_VERSION=5.0 -DQT_INTERNAL_XCODE_VERSION=4.2.1 \
        -DQT_CREATE_VERSIONED_HARD_LINK=OFF -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON
    run_logged /work/base-build.log cmake --build /work/qt6-build --parallel "$jobs"
    run_logged /work/base-install.log cmake --install /work/qt6-build
fi
while read -r module; do
    build=/work/build-$module
    mkdir -p "$build"
    if [ "$generation" = qt5 ]; then
        extra=()
        if [ "$module" = qtimageformats ]; then extra+=(-- -qt-tiff -qt-webp); fi
        (cd "$build" && run_logged "$build-configure.log" /work/qt5-host/bin/qmake "$source/$module" "${extra[@]}")
        run_logged "$build-build.log" make -C "$build" -j"$jobs"
        run_logged "$build-install.log" make -C "$build" install
    else
        extra=()
        if [ "$module" = qtimageformats ]; then
            extra+=(-DINPUT_tiff=qt -DINPUT_webp=qt -DFEATURE_tiff=ON -DFEATURE_webp=ON
                    -DFEATURE_system_tiff=OFF -DFEATURE_system_webp=OFF)
        fi
        run_logged "$build-configure.log" cmake -S "$source/$module" -B "$build" -G Ninja \
            -DCMAKE_TOOLCHAIN_FILE=/work/legacy.cmake -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH=/work/qt6-sdk -DCMAKE_INSTALL_PREFIX=/work/qt6-sdk \
            -DOPENSSL_ROOT_DIR=/work/tls \
            -DQT_HOST_PATH=/opt/qt6-host-llvm21 -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF \
            -DBUILD_SHARED_LIBS=OFF -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
            -DQT_CREATE_VERSIONED_HARD_LINK=OFF -DQT_FORCE_WARN_APPLE_SDK_AND_XCODE_CHECK=ON \
            -DQT_INTERNAL_APPLE_SDK_VERSION=5.0 -DQT_INTERNAL_XCODE_VERSION=4.2.1 "${extra[@]}"
        run_logged "$build-build.log" cmake --build "$build" --parallel "$jobs"
        run_logged "$build-install.log" cmake --install "$build"
    fi
    if [ "$module" = qtimageformats ]; then
        python3 /repo/scripts/build/ios-imageformats.py install-notices "$source/$module" "/work/$generation-sdk/share/licenses/qtimageformats"
    fi
    echo "Built and installed $generation $module"
done < <(python3 -c 'import json; print("\n".join(json.load(open("/work/sources-prepared.json"))["modules"]))')
python3 /repo/scripts/build/ios-legacy/manifest.py write "$generation"
