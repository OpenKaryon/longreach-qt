#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
generation=${1:?generation required}
profile=${2:?SDK profile required}
jobs=${PARALLEL_JOBS:-3}
case "$generation:$profile" in
    qt5:widgets) modules=(qtsvg qtimageformats) ;;
    qt5:qml|qt5:full) modules=(qtsvg qtimageformats qtdeclarative qtquickcontrols2 qtgraphicaleffects) ;;
    qt6:widgets) modules=(qtsvg qtimageformats qtscxml) ;;
    qt6:qml|qt6:full) modules=(qtsvg qtimageformats qtshadertools qtdeclarative qt5compat qtscxml) ;;
    *) echo "Unsupported iOS SDK profile" >&2; exit 2 ;;
esac
if [ "$profile" = full ]; then
    if [ "$generation" = qt6 ]; then modules+=(qtpositioning); fi
    modules+=(qtmultimedia qtspeech qtlocation qtwebsockets qtwebchannel
              qtconnectivity qtsensors qtremoteobjects qtnetworkauth qt3d qtcharts qtdatavis3d)
    # Qt5 SerialBus retains CAN/Modbus TCP without its optional serial RTU
    # feature. Qt6 excludes the entire repository on UIKit. SerialPort itself
    # is excluded by upstream in both generations.
    if [ "$generation" = qt5 ]; then modules+=(qtserialbus); fi
    if [ "$generation" = qt5 ]; then modules+=(qtscxml qtscript qtxmlpatterns qtgamepad qtpurchasing); fi
fi
run_logged() {
    local log=$1; shift
    if ! "$@" > "$log" 2>&1; then tail -n 60 "$log"; return 1; fi
}
if [ -f /build/sdk-manifest.json ]; then
    cmp /inputs/build-inputs.json /build/sdk-inputs.json
    python3 /repo/scripts/build/ios-examples/sdk-manifest.py verify "$generation"
    exit 0
fi
cp /inputs/build-inputs.json /build/sdk-inputs.json
core=/repo/scripts/build/ios-qtcore
bash "$core/prepare.sh" "$generation"
python3 /repo/scripts/build/ios-examples/sdk-manifest.py init "$generation"
IOS_BUILD_PROFILE=examples bash "$core/configure-$generation.sh"
if [ "$generation" = qt6 ]; then
    run_logged /build/qt6-base-build.log cmake --build /build/qt6-build --parallel "$jobs"
    run_logged /build/qt6-base-install.log cmake --install /build/qt6-build
    archive=/downloads/qt-everywhere-src-6.8.5.tar.xz
    tar_root=qt-everywhere-src-6.8.5
else
    run_logged /build/qt5-base-build.log make -C /build/qt5-build -j"$jobs"
    run_logged /build/qt5-base-install.log make -C /build/qt5-build install
    archive=/downloads/qt-everywhere-opensource-src-5.15.19.tar.xz
    tar_root=qt-everywhere-src-5.15.19
    bash /repo/scripts/build/ios-examples/write-qt5-toolchain.sh
fi
source=/build/$generation-modules
mkdir -p "$source"
if [ ! -f "$source/.extracted-$profile" ]; then
    members=()
    for module in "${modules[@]}"; do members+=("$tar_root/$module"); done
    # Extract the selected repositories in one xz pass.
    tar -xJf "$archive" -C "$source" --strip-components=1 "${members[@]}"
    touch "$source/.extracted-$profile"
fi
for module in "${modules[@]}"; do
    if [ "$generation:$module" = qt5:qtlocation ]; then
        # This compiler fix already serves Linux, Windows and macOS. Reuse its
        # exact source changes for bundled Boost/RapidJSON and camera distance.
        patch=/repo/patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch
        if ! (cd "$source" && git apply --reverse --check "$patch") 2>/dev/null; then
            (cd "$source" && git apply "$patch")
        fi
    fi
    for patch in /repo/patches/"$generation"/all/*.patch; do
        grep -q "^diff --git a/$module/" "$patch" || continue
        if ! (cd "$source" && git apply --include="$module/*" --reverse --check "$patch") 2>/dev/null; then
            (cd "$source" && git apply --include="$module/*" "$patch")
        fi
    done
    if [ "$generation:$module" = qt5:qtscript ]; then
        patch=/repo/patches/qt5/macos-llvm/01-qtscript-use-ceil-helper.patch
        if ! (cd "$source" && git apply --reverse --check "$patch") 2>/dev/null; then
            (cd "$source" && git apply "$patch")
        fi
    fi
    if [ "${IOS_APPLY_LEGACY_BACKPORTS:-0}" = 1 ]; then
        for patch in /repo/patches/"$generation"/ios-legacy-modules/*.patch; do
            # git understands both unified diffs and git-format patches.
            # A malformed patch must stop the build even when it has no git headers.
            changes=$(cd "$source" && git apply --numstat --include="$module/*" "$patch")
            [ -n "$changes" ] || continue
            printf 'Legacy patch %s for %s\n' "${patch##*/}" "$module"
            if ! (cd "$source" && git apply --include="$module/*" --reverse --check "$patch") 2>/dev/null; then
                (cd "$source" && git apply --include="$module/*" "$patch")
            fi
        done
    fi
    build=/build/$generation-$module
    mkdir -p "$build"
    if [ "$generation" = qt6 ]; then
        extra=()
        if [ "$module" = qtimageformats ]; then
            extra+=(-DINPUT_tiff=qt -DINPUT_webp=qt -DFEATURE_tiff=ON -DFEATURE_webp=ON
                    -DFEATURE_system_tiff=OFF -DFEATURE_system_webp=OFF)
        fi
        if [ "$module" = qtmultimedia ]; then extra+=(-DFEATURE_ffmpeg=OFF); fi
        run_logged "$build-configure.log" cmake -S "$source/$module" -B "$build" -G Ninja \
            -DCMAKE_TOOLCHAIN_FILE=/build/ios16.cmake -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_PREFIX_PATH=/build/qt6-sdk -DCMAKE_INSTALL_PREFIX=/build/qt6-sdk \
            -DQT_HOST_PATH=/opt/qt6-host-llvm21 -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF \
            -DBUILD_SHARED_LIBS=OFF -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
            -DQT_CREATE_VERSIONED_HARD_LINK=OFF \
            -DQT_INTERNAL_APPLE_SDK_VERSION=17.2 -DQT_INTERNAL_XCODE_VERSION=15.2 "${extra[@]}"
        run_logged "$build-build.log" cmake --build "$build" --parallel "$jobs"
        run_logged "$build-install.log" cmake --install "$build"
    else
        extra=()
        if [ "$module" = qtimageformats ]; then extra+=(-- -qt-tiff -qt-webp); fi
        (cd "$build" && run_logged "$build-configure.log" /build/qt5-host/bin/qmake "$source/$module" "${extra[@]}")
        run_logged "$build-build.log" make -C "$build" -j"$jobs"
        run_logged "$build-install.log" make -C "$build" install
    fi
    if [ "$module" = qtimageformats ]; then
        python3 /repo/scripts/build/ios-imageformats.py install-notices "$source/$module" "/build/$generation-sdk/share/licenses/qtimageformats"
    fi
    printf 'Built and installed %s %s\n' "$generation" "$module"
done

python3 /repo/scripts/build/ios-examples/sdk-manifest.py write "$generation"
