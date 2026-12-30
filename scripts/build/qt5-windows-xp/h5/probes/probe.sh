#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
dir=$(dirname "$(realpath "$0")")/..
source "$dir/profile.sh"
cc=$cross-clang
cxx=$cc++
prefix=${1:-$SMOKE_QT_PREFIX}
out=${2:-/work/probe}
mkdir -p "$out"
cd "$out"
python3 -B "$dir/abi/inspect_h5.py" "$H5_PROFILE" /opt/h5
flags=(-Os -DQT_CORE_LIB -DQT_STATIC -DQT_NO_DEBUG -I"$prefix/include" -I"$prefix/include/QtCore" "${options[@]}")
verify=()
if [[ $H5_PROFILE == win7-x64-mingw13 ]]; then
    standard=c++17
    libs=(-lQt6Core -lQt6BundledPcre2 -lQt6BundledZLIB -lversion -luserenv -lshell32 -lwinmm -lmpr -lnetapi32 -ladvapi32 -lauthz -lole32 -luuid)
else
    standard=c++14
    flags+=(-DH5_OPENSSL -I/opt/openssl-3/include)
    libs=(-lQt5Core -lqtpcre2 -L/opt/openssl-3/"$libdir" -lssl -lcrypto -lcrypt32)
    verify=(--openssl)
fi
"$cc" "${flags[@]}" -std=c11 -c "$dir/abi/consumer.c" -o consumer-c.o
"$cc" -std=c11 -ffreestanding -nostdinc -I/opt/h5/include -c "$dir/abi/owner.c" -o owner.o
"$cxx" "${flags[@]}" -std="$standard" -c "$dir/abi/consumer.cpp" -o consumer-cxx.o
"$cxx" -Wl,--Map=probe.map,--verbose,--fatal-warnings,--error-limit=0 consumer-c.o consumer-cxx.o owner.o -L"$prefix/lib" "${libs[@]}" -o probe.exe > probe.log 2>&1 || { grep -A2 'lld: error:' probe.log |head -35;exit 1; }
llvm-readobj --file-headers --coff-imports --coff-tls-directory probe.exe >probe.pe
python3 -B "$dir/abi/inspect_h5.py" "$H5_PROFILE" /opt/h5 --probe probe "${verify[@]}"
python3 -B "$dir/pe/audit_pe.py" --arch "$audit" probe.exe
