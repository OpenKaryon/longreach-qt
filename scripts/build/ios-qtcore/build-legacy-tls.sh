#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Static OpenSSL and compiler-rt atomics for an explicit legacy iOS ABI.
set -euo pipefail

if [ "$#" -ne 7 ]; then
    echo "usage: $0 <openssl-archive> <llvm-archive> <fresh-build-dir> <prefix> <ios-cc> <llvm-ar> <llvm-ranlib>" >&2
    exit 2
fi
openssl_archive=$1
llvm_archive=$2
build=$3
prefix=$4
compiler=$5
archiver=$6
ranlib=$7
jobs=${PARALLEL_JOBS:-3}
[[ "$jobs" =~ ^[1-9][0-9]*$ ]]
for path in "$build" "$prefix" "$compiler" "$archiver" "$ranlib"; do
    [[ "$path" = /* && "$path" != / ]]
done
test ! -e "$build"
test -x "$compiler" && test -x "$archiver" && test -x "$ranlib"
printf '%s  %s\n' a8c0d28a529ca480f9f36cf5792e2cd21984552a3c8e4aa11a24aa31aeac98e8 "$openssl_archive" | sha256sum -c -
printf '%s  %s\n' 4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142 "$llvm_archive" | sha256sum -c -
mkdir -p "$build/openssl" "$build/llvm" "$prefix/lib" "$prefix/share/licenses/legacy-tls"
"$compiler" -dM -E -x c /dev/null > "$build/compiler-macros.txt"
cpu_flags=()
openssl_target=iossimulator-i386-xcrun
if grep -q '^#define __i386__ 1$' "$build/compiler-macros.txt"; then
    cpu_flags=(-march=i686)
else
    grep -q '^#define __arm__ 1$' "$build/compiler-macros.txt"
    grep -Eq '^#define __ARM_ARCH [67]$' "$build/compiler-macros.txt"
    openssl_target=longreach-ios-arm
fi
grep -q '^#define __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__ ' "$build/compiler-macros.txt"
tar -xzf "$openssl_archive" -C "$build/openssl" --strip-components=1
tar -xJf "$llvm_archive" -C "$build/llvm" --strip-components=1 --wildcards \
    'llvm-project-21.1.8.src/compiler-rt/lib/builtins/*.h' \
    'llvm-project-21.1.8.src/compiler-rt/lib/builtins/atomic.c' \
    'llvm-project-21.1.8.src/compiler-rt/LICENSE.TXT'

(
    cd "$build/openssl"
    # The target wrapper pins ARMv6/v7. Do not inherit ios-xcrun's hard-coded
    # -arch armv7 or use host xcrun; keep upstream ios-common OS behavior.
    if [ "$openssl_target" = longreach-ios-arm ]; then
        cat > Configurations/99-longreach-ios.conf <<'EOF'
my %targets = (
    "longreach-ios-arm" => {
        inherit_from => [ "ios-common" ],
        CC => "cc",
        cflags => add("-fno-common"),
        bn_ops => "BN_LLONG",
    },
);
EOF
    fi
    CC="$compiler" AR="$archiver" RANLIB="$ranlib" \
        perl Configure "$openssl_target" no-shared no-dso no-tests no-module no-asm \
        "${cpu_flags[@]}" --prefix="$prefix" --libdir=lib --openssldir=/etc/ssl
    make -j"$jobs" build_libs
    make install_dev
)

# Darwin has no libatomic. Use compiler-rt's genuine generic operations for
# alignment-dependent calls; keep the same CPU baseline as their callers.
"$compiler" "${cpu_flags[@]}" -Os -fno-builtin -Wno-builtin-requires-header \
    -Wno-atomic-alignment -c "$build/llvm/compiler-rt/lib/builtins/atomic.c" \
    -o "$build/generic-atomics.o"
"$archiver" rcs "$build/liblongreach-atomic.a" "$build/generic-atomics.o"
install -m 0644 "$build/liblongreach-atomic.a" "$prefix/lib/liblongreach-atomic.a"
install -m 0644 "$build/openssl/LICENSE.txt" "$prefix/share/licenses/legacy-tls/OpenSSL.txt"
install -m 0644 "$build/llvm/compiler-rt/LICENSE.TXT" "$prefix/share/licenses/legacy-tls/compiler-rt.txt"
sha256sum "$prefix/lib/libssl.a" "$prefix/lib/libcrypto.a" \
    "$prefix/lib/liblongreach-atomic.a" > "$build/installed-libraries.sha256"
cat "$build/installed-libraries.sha256"
echo 'Static TLS libraries built; native TLS/verification qualification is still required.'
