#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
# Clang's @available helper is part of compiler-rt, not libSystem. Build the
# unmodified upstream implementation for Simulator; never use a macOS object.
archive=/downloads/llvm-project-21.1.8.src.tar.xz
echo "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  $archive" | sha256sum -c -
source=/build/ios-compiler-rt
mkdir -p "$source" /build/runtime
tar -xJf "$archive" -C "$source" --strip-components=2 \
    llvm-project-21.1.8.src/compiler-rt/lib/builtins/os_version_check.c \
    llvm-project-21.1.8.src/compiler-rt/LICENSE.TXT
/build/bin/ios-cc -O2 -fPIC -fvisibility=hidden -c "$source/lib/builtins/os_version_check.c" \
    -o /build/runtime/os_version_check.o
/opt/llvm-21/bin/llvm-ar rcs /build/runtime/libclang_rt.iossim-availability.a \
    /build/runtime/os_version_check.o
/opt/llvm-21/bin/llvm-nm /build/runtime/libclang_rt.iossim-availability.a \
    > /build/runtime/availability-symbols.txt
/opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min /build/runtime/os_version_check.o \
    > /build/runtime/availability-macho.txt
