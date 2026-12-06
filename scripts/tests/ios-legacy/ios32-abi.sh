#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
out=/build/pthread-abi-control
mkdir -p "$out"
compiler=/opt/llvm-21/bin/clang
sdk=/build/sdk/iPhoneSimulator3.2.sdk
"$compiler" --target=i386-apple-ios3.2-simulator -isysroot "$sdk" -std=gnu99 \
    -c /repo/scripts/tests/ios-legacy/ios32-abi.c -o "$out/original.o"
/opt/llvm-21/bin/llvm-nm --undefined-only "$out/original.o" > "$out/original.symbols"
grep -qx '_pthread_cond_init$UNIX2003' "$out/original.symbols"
for language in c objective-c++; do
    standard=gnu99
    if [ "$language" = objective-c++ ]; then standard=c++23; fi
    for order in pthread-first signal-first; do
        flags=()
        if [ "$order" = signal-first ]; then flags=(-DSIGNAL_FIRST); fi
        name="$language-$order"
        "$compiler" --target=i386-apple-ios3.2-simulator -isysroot "$sdk" -I/build/compat-headers \
            -x "$language" -std="$standard" "${flags[@]}" \
            -c /repo/scripts/tests/ios-legacy/ios32-abi.c -o "$out/$name.o" > "$out/$name.log" 2>&1 || { cat "$out/$name.log"; exit 1; }
        /opt/llvm-21/bin/llvm-nm --undefined-only "$out/$name.o" > "$out/$name.symbols"
        grep -qx '_pthread_cond_init' "$out/$name.symbols"
        grep -qx '_stat' "$out/$name.symbols"
        if grep -Eq '\$(UNIX2003|INODE64|1050)' "$out/$name.symbols"; then exit 1; fi
    done
done
"$compiler" --target=i386-apple-ios3.2-simulator -isysroot "$sdk" -std=gnu99 -S -emit-llvm /repo/scripts/tests/ios-legacy/ios32-abi.c -o "$out/original.ll"
"$compiler" --target=i386-apple-ios3.2-simulator -isysroot "$sdk" -I/build/compat-headers -std=gnu99 -S -emit-llvm /repo/scripts/tests/ios-legacy/ios32-abi.c -o "$out/unified.ll"
grep '^@abi_layout =' "$out/original.ll" > "$out/original.layout"
grep '^@abi_layout =' "$out/unified.ll" > "$out/unified.layout"
cmp "$out/original.layout" "$out/unified.layout"
echo 'PASS: original problematic symbol reproduced; pthread alias fixed in C and ObjC++/CoreFoundation, both header orders; original stat/dirent/pthread type layouts and feature macros preserved; unified stat symbol selected.'
