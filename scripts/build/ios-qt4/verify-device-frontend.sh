#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Positive target code-generation check only; never execute the ARM object.
set -euo pipefail
source /repo/scripts/build/ios-qt4/target.sh
test "$IOS_TARGET_PLATFORM" = device
mkdir -p /build/frontend-checks
cat > /build/frontend-checks/device-tls.cpp <<'EOF'
extern void record_destructor();
struct State { int count; ~State() { record_destructor(); } };
thread_local State state;
int next_count() { return ++state.count; }
EOF
compiler=/opt/llvm-21/bin/clang++
"$compiler" --target="$IOS_TARGET_TRIPLE" -std=c++23 -femulated-tls -S -emit-llvm \
    /build/frontend-checks/device-tls.cpp -o /build/frontend-checks/device-tls.ll
"$compiler" --target="$IOS_TARGET_TRIPLE" -std=c++23 -femulated-tls -c \
    /build/frontend-checks/device-tls.cpp -o /build/frontend-checks/device-tls.o
/opt/llvm-21/bin/llvm-nm --undefined-only /build/frontend-checks/device-tls.o > /build/frontend-checks/device-tls.symbols
grep -q '^___emutls_get_address$' /build/frontend-checks/device-tls.symbols
grep -q 'call.*@__cxa_thread_atexit' /build/frontend-checks/device-tls.ll
/opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min /build/frontend-checks/device-tls.o > /build/frontend-checks/device-tls-macho.txt
