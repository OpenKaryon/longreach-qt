#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Regression for configure probes that keep -x c++ active while linking stdin.
set -euo pipefail
driver=${1:?C++ driver required}
readobj=${2:?llvm-readobj required}
out=${3:?fresh output directory required}
architecture=${4:-i386}
case "$architecture" in
    i386) format='Mach-O 32-bit i386'; subtype= ;;
    armv6) format='Mach-O arm'; subtype=CPU_SUBTYPE_ARM_V6 ;;
    armv7) format='Mach-O arm'; subtype=CPU_SUBTYPE_ARM_V7 ;;
    *) exit 2 ;;
esac
test ! -e "$out"
mkdir -p "$out"
cat > "$out/main.cpp" <<'CPP'
#include <atomic>
thread_local int value;
#if defined(__arm__) && defined(__APPLE__)
#include <filesystem>
// Bind actual filesystem operations and the emulated TLS destructor hook.
// The SDK builder links this control; it does not execute the ARM program.
struct ExitState { int value = 3; ~ExitState() { value = 0; } };
thread_local ExitState exitState;
// Real half storage operations must link on the original ARM libgcc SDKs.
__attribute__((noinline)) static float halfFloat(float source) {
    volatile __fp16 half = source;
    return half;
}
__attribute__((noinline)) static float halfDouble(double source) {
    volatile __fp16 half = source;
    return half;
}
#endif
int main() {
    std::atomic<int> counter{3};
#if defined(__arm__) && defined(__APPLE__)
    return counter.load() + value == 3 && halfFloat(1.5f) == 1.5f
        && halfDouble(-2.25) == -2.25f && exitState.value == 3
        && std::filesystem::exists("/") ? 0 : 1;
#else
    return counter.load() + value == 3 ? 0 : 1;
#endif
}
CPP
"$driver" -std=c++23 -x c++ - -o "$out/control" < "$out/main.cpp" > "$out/compile.log" 2>&1
"$readobj" --file-headers --macho-version-min "$out/control" > "$out/macho.txt"
grep -Fq "Format: $format" "$out/macho.txt"
if [ -n "$subtype" ]; then grep -Fq "CpuSubType: $subtype " "$out/macho.txt"; fi
grep -q 'MH_NOUNDEFS' "$out/macho.txt"
# Removing the forwarding flag must reproduce the archived-library-as-source
# error. Keep this failure separate; it is not native execution evidence.
sed 's|-Wl,/work/tls/lib/liblongreach-atomic.a|/work/tls/lib/liblongreach-atomic.a|' "$driver" > "$out/negative-driver"
chmod +x "$out/negative-driver"
if cmp -s "$driver" "$out/negative-driver"; then
    echo 'Negative driver did not exercise the archive forwarding flag' >&2
    exit 1
fi
if "$out/negative-driver" -std=c++23 -ferror-limit=1 -w -x c++ - -o "$out/negative-control" < "$out/main.cpp" > "$out/negative.log" 2>&1; then
    echo 'Unexpectedly accepted a static archive as C++ source' >&2
    exit 1
fi
grep -q 'liblongreach-atomic.a' "$out/negative.log"
echo 'PASS: stdin C++ link retains archive forwarding; negative control rejected'
