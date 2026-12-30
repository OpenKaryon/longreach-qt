#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
export PATH=/opt/llvm-runtime-xp/bin:/opt/llvm-21/bin:/usr/bin:/bin
archive=${OPENSSL_ARCHIVE_PATH:-/src/openssl.tar.gz}
echo "a8c0d28a529ca480f9f36cf5792e2cd21984552a3c8e4aa11a24aa31aeac98e8  $archive" |sha256sum -c -
mkdir /work/ssl-build-llvm
cd /work/ssl-build-llvm
tar xzf "$archive" --strip-components=1
sed -i '/^#include <windows.h>/a #include <emmintrin.h>' crypto/thread/arch/thread_win.c
export SOURCE_DATE_EPOCH=$(stat -c %Y Configure)
source "$(dirname "$(realpath "$0")")/profile.sh"
CC=clang ./Configure "$ssl" --libdir="$libdir" no-async no-shared no-tests no-apps --cross-compile-prefix="$cross-" --prefix=/opt/openssl-3
make -j"${PARALLEL_JOBS:-4}" build_libs
make install_dev
