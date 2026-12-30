#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
export PATH=/opt/llvm-21/bin:/usr/bin:/bin
r=/opt/llvm-runtime-21
sys=/opt/llvm-sysroot-21
kit=/opt/h5
cc=clang
flags=(--no-default-config --target=x86_64-w64-windows-gnu --sysroot="$sys" -resource-dir="$r/resource"
       -I"$kit/include" -march=x86-64
       -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0601 -DWINVER=0x0601 -D_WIN32_WINNT_WIN10=0x0a00
       -DLR_P3_LCONV -ffunction-sections -fdata-sections -Qunused-arguments)
cxx=()
case ${0##*/} in
  *++|*cxx) cc=clang++;flags+=(-nostdinc++ -isystem "$r/include/c++/v1" -stdlib=libc++); cxx=(-lc++ -lc++abi -lunwind);;
esac
flags+=(-isystem "$sys/include")
for arg in "$@"; do
    case "$arg" in
      -c|-E|-S|-M|-MM|-fsyntax-only|--version|-dump*|-print-*|-###) exec "$cc" "${flags[@]}" "$@";;
    esac
done
# Keep the kit in manifest order before the MinGW fallback. In particular,
# using libmingwex first can select a second longjmp provider.
mapfile -t libs < "$kit/link.rsp"
exec "$cc" "${flags[@]}" -nostdlib -static -fuse-ld=lld \
  -Wl,--no-insert-timestamp,--gc-sections,--major-os-version,6,--minor-os-version,1,--major-subsystem-version,6,--minor-subsystem-version,1 \
  "$sys/lib/crt2.o" -L"$r/lib" -L"$sys/lib" "$@" "${cxx[@]}" -lmingw32 \
  "$r/resource/lib/windows/libclang_rt.builtins-x86_64.a" "${libs[@]/#/$kit/}" \
  -lmingwex -lmsvcrt -lmpr -luserenv -lversion -lnetapi32 -lws2_32 -ladvapi32 \
  -lkernel32 -lole32 -lshell32 -luuid -luser32 -lwinmm -lpsapi -lgdi32
