#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Select the target before configuring compilers, link order or probes.
export H5_PROFILE=${H5_PROFILE:-xp-x86}
case $H5_PROFILE in
    xp-x86)
        cpu=i686; arch=i386; level=0x0501; minor=1; pe=pe-i386
        abi=(-march=i686 -msse2 -D_USE_32BIT_TIME_T)
        headers=(); ssl=mingw; libdir=lib; options=(); extra=(); audit=i386 ;;
    xp-x64)
        cpu=x86_64; arch=amd64; level=0x0502; minor=2; pe=pe-x86-64
        abi=(-march=x86-64)
        headers=(--amd64); ssl=mingw64; libdir=lib64; options=(-DH5_XP_X64)
        extra=(/opt/sysroot-xp/lib/longreach-h5-wcsnlen.lib); audit=amd64-xp ;;
    win7-x64-mingw13)
        cpu=x86_64; arch=amd64; level=0x0601; minor=1; pe=pe-x86-64
        ssl=mingw64; libdir=lib; options=(-DH5_MINGW13); audit=amd64 ;;
    *) echo "Unsupported H5 target" >&2; exit 2 ;;
esac
cross=$cpu-w64-mingw32
if [[ $H5_PROFILE == win7-x64-mingw13 ]]; then
    export PATH=/opt/longreach-llvm/bin:/opt/llvm-21/bin:/opt/qt6-host-llvm21/bin:/usr/bin:/bin
    export QT_HOST_PATH=/opt/qt6-host-llvm21
    export SMOKE_QT_PREFIX=/opt/qt6-windows-amd64-llvm SMOKE_OPENSSL_PREFIX=
    if [[ ${H5_OPENSSL_LINKED:-0} == 1 ]]; then
        export SMOKE_OPENSSL_PREFIX=/opt/openssl-3
    fi
    export SMOKE_CMAKE_TOOLCHAIN=/opt/longreach-llvm/cmake/toolchain.cmake
else
    export PATH=/opt/llvm-runtime-xp/bin:/opt/llvm-21/bin:/usr/bin:/bin
    export SMOKE_QT_PREFIX=/opt/qt5-win-$arch-llvm SMOKE_OPENSSL_PREFIX=/opt/openssl-3
    export SMOKE_CMAKE_TOOLCHAIN=/opt/llvm-runtime-xp/toolchain.cmake
fi
