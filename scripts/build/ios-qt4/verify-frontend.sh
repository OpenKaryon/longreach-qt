#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
compiler=/opt/llvm-21/bin/clang++
out=/build/frontend-checks
mkdir -p "$out"
cat > "$out/tls.cpp" <<'EOF'
extern void record_destructor();
struct State { int count; ~State() { record_destructor(); } };
thread_local State state;
int next_count() { return ++state.count; }
EOF
"$compiler" --version > "$out/compiler-version.txt"
sha256sum "$compiler" > "$out/compiler-sha256.txt"
for configuration in ios32-emulated ios4-emulated mac104-emulated ios10-native ios17-native; do
    case "$configuration" in
        ios32-emulated) target=i386-apple-ios3.2-simulator; flags=(-femulated-tls);;
        ios4-emulated) target=i386-apple-ios4.3-simulator; flags=(-femulated-tls);;
        mac104-emulated) target=i386-apple-macosx10.4; flags=(-femulated-tls);;
        ios10-native) target=i386-apple-ios10.0-simulator; flags=(-fno-emulated-tls);;
        ios17-native) target=x86_64-apple-ios17.0-simulator; flags=(-fno-emulated-tls);;
    esac
    "$compiler" --target="$target" -std=c++23 "${flags[@]}" -S -emit-llvm "$out/tls.cpp" \
        -o "$out/$configuration.ll" 2> "$out/$configuration.log"
    "$compiler" --target="$target" -std=c++23 "${flags[@]}" -c "$out/tls.cpp" \
        -o "$out/$configuration.o" 2>> "$out/$configuration.log"
    /opt/llvm-21/bin/llvm-nm --undefined-only "$out/$configuration.o" > "$out/$configuration.symbols"
    case "$configuration" in
        *emulated)
            grep -q '^___emutls_get_address$' "$out/$configuration.symbols"
            grep -q 'call.*@__cxa_thread_atexit' "$out/$configuration.ll"
            if grep -q '@_tlv_atexit' "$out/$configuration.ll"; then exit 1; fi;;
        *native)
            grep -q 'call.*@_tlv_atexit' "$out/$configuration.ll"
            if grep -q '___emutls_get_address' "$out/$configuration.symbols"; then exit 1; fi;;
    esac
done
if "$compiler" --target=i386-apple-ios4.3-simulator -std=c++23 -fno-emulated-tls \
    -S -emit-llvm "$out/tls.cpp" -o "$out/rejected.ll" 2> "$out/ios4-native-rejected.log"; then
    echo 'Unexpectedly accepted unavailable native TLS on iOS4.3' >&2
    exit 1
fi
grep -q 'thread-local storage is not supported' "$out/ios4-native-rejected.log"
echo 'PASS: explicit emulated TLS and destructor calls for iOS4.3 and macOS10.4; native TLS retained for iOS10/17; iOS4.3 native TLS rejected'

# Check both class and metaclass metadata with the actual compiler binary.
cat > "$out/legacy-vtable.m" <<'EOF'
__attribute__((objc_root_class)) @interface VtableControl @end
@implementation VtableControl @end
EOF
for target in i386-apple-ios3.2-simulator i386-apple-ios4.3-simulator arm64-apple-ios17.2-simulator x86_64-apple-macosx10.6; do
    "$compiler" --target="$target" -S -emit-llvm "$out/legacy-vtable.m" -o "$out/$target-vtable.ll"
done
python3 - <<'PY'
from pathlib import Path
for path in Path('/build/frontend-checks').glob('*-vtable.ll'):
    text=path.read_text()
    legacy='ios3.2' in path.name or 'macosx10.6' in path.name
    assert text.count('ptr @_objc_empty_cache, ptr @_objc_empty_vtable') == (2 if legacy else 0),path
    if not legacy: assert '@_objc_empty_vtable' not in text,path
print('PASS: actual Clang class/metaclass legacy vtables for iOS3.2 and macOS10.6; iOS4.3 and modern ARM64 unchanged')
PY
