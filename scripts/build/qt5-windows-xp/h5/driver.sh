#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
export PATH=/opt/llvm-21/bin:/usr/bin:/bin
r=/opt/llvm-runtime-xp
sys=/opt/sysroot-xp
kit=/opt/h5
cc=clang
case ${0##*/} in
    target-*) H5_PROFILE=$(cat /opt/h5-profile) ;;
    i686-*) H5_PROFILE=xp-x86 ;;
    x86_64-*) H5_PROFILE=xp-x64 ;;
    *) exit 2 ;;
esac
source /recipe/profile.sh
export PATH=/opt/llvm-21/bin:/usr/bin:/bin
flags=(--no-default-config --target=$cpu-w64-windows-gnu --sysroot="$sys" -resource-dir="$r/resource"
       -I"$kit/include" "${abi[@]}"
       -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=$level -DWINVER=$level -D_WIN32_WINNT_WIN10=0x0a00
       -D_POSIX_THREAD_SAFE_FUNCTIONS=200112L -pthread -ffunction-sections -fdata-sections -Qunused-arguments)
cxx=()
case ${0##*/} in
  *++|target-cxx) cc=clang++;flags+=(-nostdinc++ -isystem "$r/include/c++/v1" -stdlib=libc++); cxx=(-lc++ -lc++abi -lunwind);;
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
  -Wl,--no-insert-timestamp,--gc-sections,--major-os-version,5,--minor-os-version,$minor,--major-subsystem-version,5,--minor-subsystem-version,$minor \
  "$sys/lib/crt2.o" -L"$r/lib" -L"$sys/lib" "$@" "${cxx[@]}" -lwinpthread -lmingw32 \
  "$r/resource/lib/windows/libclang_rt.builtins-${cpu/i686/i386}.a" "${extra[@]}" "${libs[@]/#/$kit/}" \
  -lmingwex -lmsvcrt -lmpr -luserenv -lversion -lnetapi32 -lws2_32 -ladvapi32 \
  -lkernel32 -lole32 -lshell32 -luuid -luser32 -lwinmm -lpsapi -lgdi32
