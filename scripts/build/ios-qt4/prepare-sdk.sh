#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
unset MACOSX_DEPLOYMENT_TARGET CC CXX CFLAGS CXXFLAGS LDFLAGS
source /repo/scripts/build/ios-qt4/target.sh
sdk_archive=${IOS_SDK_ARCHIVE:-/inputs/iphonesim-sdk.tar.xz}
echo "${IOS_SDK_SHA256:?SDK SHA required}  $sdk_archive" | sha256sum -c -
if [ "$IOS_TARGET_PLATFORM" = simulator ]; then
    echo "${IOS_HOST_SHA256:?host providers SHA required}  /inputs/snow-host-inputs.tar.bz2" | sha256sum -c -
fi
test ! -e /build/sdk-original
mkdir -p /build/sdk-original /build/sdk /build/host /build/controls
tar -xJf "$sdk_archive" -C /build/sdk-original
if [ "$IOS_TARGET_PLATFORM" = simulator ]; then
    tar -xjf /inputs/snow-host-inputs.tar.bz2 -C /build/host
fi
cp -a /build/sdk-original/. /build/sdk/
export IOS_SDK_VERSION=${IOS_SDK_VERSION:-4.3}
python3 /repo/scripts/build/ios-qt4/prepare-sdk.py
mkdir -p /build/compat-headers/sys
cp /repo/scripts/build/ios-qt4/compat-headers/sys/cdefs.h /build/compat-headers/sys/cdefs.h
cat > /build/controls/tiny.c <<'EOF'
#include <stdio.h>
int main(void) { return puts("Longreach LLVM21 legacy iOS C control") < 0; }
EOF
cat > /build/controls/tiny.m <<'EOF'
#import <Foundation/Foundation.h>
int main(void) { NSAutoreleasePool *pool = [[NSAutoreleasePool alloc] init]; NSLog(@"Longreach LLVM21 legacy iOS Objective-C control"); [pool drain]; return 0; }
EOF
sdk=/build/sdk/${IOS_SDK_NAME}${IOS_SDK_VERSION}.sdk
minimum_flag=-ios_simulator_version_min
if [ "$IOS_TARGET_PLATFORM" = device ]; then minimum_flag=-iphoneos_version_min; fi
ld=/opt/tiger-toolchain/bin/i386-apple-darwin8-ld
for lang in c m; do
    /opt/llvm-21/bin/clang -target "$IOS_TARGET_TRIPLE" -isysroot "$sdk" -I/build/compat-headers -c "/build/controls/tiny.$lang" -o "/build/controls/tiny-$lang.o" > "/build/controls/$lang-compile.log" 2>&1 || { cat "/build/controls/$lang-compile.log"; exit 1; }
    extra=()
    if [ "$lang" = m ]; then extra=(-framework Foundation -lobjc); fi
    "$ld" -arch "$IOS_TARGET_ARCH" -no_pie "$minimum_flag" "$IOS_SDK_VERSION" -syslibroot "$sdk" -o "/build/controls/tiny-$lang" \
        "$sdk/usr/lib/crt1.o" "/build/controls/tiny-$lang.o" -lSystem -lgcc_s.1 "${extra[@]}" \
        > "/build/controls/$lang-link.log" 2>&1 || { cat "/build/controls/$lang-link.log"; exit 1; }
    /opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min --needed-libs "/build/controls/tiny-$lang" > "/build/controls/$lang-macho.txt"
    printf 'Compiled and linked real LLVM21 %s/%s iOS%s %s control; target execution NOT_RUN\n' "$IOS_TARGET_PLATFORM" "$IOS_TARGET_ARCH" "$IOS_SDK_VERSION" "$lang"
done
