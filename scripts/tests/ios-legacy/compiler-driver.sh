#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Regression for configure probes that keep -x c++ active while linking stdin.
set -euo pipefail
driver=${1:?C++ driver required}
readobj=${2:?llvm-readobj required}
out=${3:?fresh output directory required}
test ! -e "$out"
mkdir -p "$out"
cat > "$out/main.cpp" <<'CPP'
#include <atomic>
thread_local int value;
int main() { std::atomic<int> counter{3}; return counter.load() + value == 3 ? 0 : 1; }
CPP
"$driver" -std=c++23 -x c++ - -o "$out/control" < "$out/main.cpp" > "$out/compile.log" 2>&1
"$readobj" --file-headers --macho-version-min "$out/control" > "$out/macho.txt"
grep -q 'Format: Mach-O 32-bit i386' "$out/macho.txt"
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
