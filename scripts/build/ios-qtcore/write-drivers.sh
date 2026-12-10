#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
minimum=${1:?minimum required}
case "$minimum" in 12.0) prefix=ios ;; 16.0) prefix=ios16 ;; *) exit 2 ;; esac
root=/build
test -s "$root/runtime/lib/libc++.a"
test -s "$root/runtime/lib/libc++abi.a"
grep -q '^# *define _LIBCPP_VERSION 210108$' "$root/runtime/include/c++/v1/__config"
mkdir -p "$root/bin"
cat > "$root/bin/ios-cc" <<'EOF'
#!/bin/bash
set -e
extra=()
case " $* " in *' -c '*|*' -E '*|*' -S '*) ;; *) extra=(-fuse-ld=/opt/llvm-21/bin/ld64.lld -nostdlib -Wl,-platform_version,ios-simulator,12.0,17.2 -lSystem);; esac
if [ "${#extra[@]}" -gt 0 ] && [ -f /build/runtime/libclang_rt.iossim-availability.a ]; then
    extra+=(-Wl,/build/runtime/libclang_rt.iossim-availability.a)
fi
exec /opt/llvm-21/bin/clang -target x86_64-apple-ios12.0-simulator -isysroot /build/sdk/iPhoneSimulator.sdk "$@" "${extra[@]}"
EOF
cat > "$root/bin/ios-cxx" <<'EOF'
#!/bin/bash
set -e
extra=()
case " $* " in *' -c '*|*' -E '*|*' -S '*) ;; *) extra=(-L/build/runtime/lib -fuse-ld=/opt/llvm-21/bin/ld64.lld -nostdlib -Wl,-platform_version,ios-simulator,12.0,17.2 -Wl,/build/runtime/lib/libc++.a -lSystem);; esac
if [ "${#extra[@]}" -gt 0 ] && [ -f /build/runtime/libclang_rt.iossim-availability.a ]; then
    extra+=(-Wl,/build/runtime/libclang_rt.iossim-availability.a)
fi
exec /opt/llvm-21/bin/clang++ -target x86_64-apple-ios12.0-simulator -isysroot /build/sdk/iPhoneSimulator.sdk -stdlib=libc++ -nostdinc++ -isystem /build/runtime/include/c++/v1 "$@" "${extra[@]}"
EOF
chmod +x "$root/bin/ios-cc" "$root/bin/ios-cxx"

if [ "$prefix" = ios16 ]; then
    for language in cc cxx; do
        sed 's/ios12.0/ios16.0/g; s/ios-simulator,12.0/ios-simulator,16.0/g' "/build/bin/ios-$language" > "/build/bin/ios16-$language"
        chmod +x "/build/bin/ios16-$language"
    done
fi
