#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail

jobs=${PARALLEL_JOBS:-4}
version=${QT_VERSION:-6.8.5}
prefix=/opt/qt6-linux-amd64-llvm
test "${LLVM_ROOT:?}" = /opt/llvm-21
"$CXX" --version | head -1 | grep -F '21.1.8'
# Never let newer objects mask a patch rollback to old archive timestamps.
# The standalone coordinator supplies the immutable prepatched base image.
key=$({
    printf '%s\n' "$version" "${LICENSE_PROFILE:-gpl-enabled}" "$CC" "$CXX" "$AR" "$RANLIB" "$NM"
    if [[ -n "${1:-}" ]]; then
        printf '%s\n' "$1"
    else
        sha256sum /opt/qt-source.sha256 /tmp/patches-qt6-all/*.patch
    fi
    sha256sum "$0" /tmp/license-configure-args.sh /opt/longreach-llvm/bin/clang-{c,cxx} \
        /opt/llvm-21/bin/clang
} | sha256sum)
build="/opt/qt-build-llvm/${key%% *}"
mkdir -p "$build"
cd "$build"
license_options=$(bash /tmp/license-configure-args.sh qt6 "${LICENSE_PROFILE:-gpl-enabled}")
read -r -a license_args <<< "$license_options"
"/opt/qt-everywhere-src-$version/configure" \
    -opensource -confirm-license -prefix "$prefix" \
    -release -optimize-size -static \
    -qt-zlib -qt-pcre -qt-libpng -qt-libjpeg -qt-freetype -qt-harfbuzz \
    -nomake examples -nomake tests -skip qtwebengine -skip qtwebview \
    -openssl-linked ${license_args[@]+"${license_args[@]}"} \
    -- -DCMAKE_BUILD_TYPE=Release -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
       -DCMAKE_JOB_POOLS=link_pool=1 -DCMAKE_JOB_POOL_LINK=link_pool \
       -DOPENSSL_ROOT_DIR=/opt/openssl-3 -DOPENSSL_USE_STATIC_LIBS=ON
cmake --build . --parallel "$jobs"
cmake --install .
if grep -rIl '/usr/lib64/libwayland' "$prefix/lib/cmake"; then
    echo 'Qt links libwayland instead of the pinned dlopen stubs' >&2
    exit 1
fi
mkdir -p "$prefix/lib" "$prefix/share/longreach"
ln -sfn /usr/share/fonts/dejavu "$prefix/lib/fonts"
cp config.summary "$prefix/share/longreach/config.summary"
cp CMakeCache.txt "$prefix/share/longreach/CMakeCache.txt"
"$prefix/bin/qtpaths" --qt-version
