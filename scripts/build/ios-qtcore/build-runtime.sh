#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# A private static libc++21/ABI for modern x86_64 Simulator applications.
set -euo pipefail
minimum=${1:?minimum required}
case "$minimum" in 12.0|16.0) ;; *) exit 2 ;; esac
archive=/downloads/llvm-project-21.1.8.src.tar.xz
echo "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  $archive" | sha256sum -c -
source=/build/llvm-runtime-source
if [ ! -f "$source/libc/shared/fp_bits.h" ]; then
    mkdir -p "$source"
    # libc/shared provides charconv's floating-point utilities in LLVM21.
    tar -xJf "$archive" -C "$source" --strip-components=1 \
        llvm-project-21.1.8.src/libcxx llvm-project-21.1.8.src/libcxxabi \
        llvm-project-21.1.8.src/libc llvm-project-21.1.8.src/libunwind/include \
        llvm-project-21.1.8.src/runtimes llvm-project-21.1.8.src/cmake \
        llvm-project-21.1.8.src/llvm/cmake llvm-project-21.1.8.src/llvm/utils/llvm-lit
fi
cat > /build/runtime-bootstrap.cmake <<EOF
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_OSX_SYSROOT /build/sdk/iPhoneSimulator.sdk CACHE PATH "Original Simulator SDK" FORCE)
set(CMAKE_OSX_ARCHITECTURES x86_64 CACHE STRING "Simulator ABI" FORCE)
set(CMAKE_OSX_DEPLOYMENT_TARGET $minimum CACHE STRING "Runtime floor" FORCE)
set(CMAKE_C_COMPILER /opt/llvm-21/bin/clang)
set(CMAKE_CXX_COMPILER /opt/llvm-21/bin/clang++)
set(CMAKE_ASM_COMPILER /opt/llvm-21/bin/clang)
foreach(lang C CXX ASM)
    set(CMAKE_\${lang}_COMPILER_TARGET x86_64-apple-ios$minimum-simulator)
endforeach()
set(CMAKE_AR /opt/llvm-21/bin/llvm-ar)
set(CMAKE_RANLIB /opt/llvm-21/bin/llvm-ranlib)
set(CMAKE_LINKER /opt/llvm-21/bin/ld64.lld)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
EOF
# Bootstrap against libc++'s generated headers, never the Apple C++ headers or
# a second installed copy of the wrappers used by include_next.
cmake -S "$source/runtimes" -B /build/modern-runtime-build -G 'Unix Makefiles' \
    -DCMAKE_TOOLCHAIN_FILE=/build/runtime-bootstrap.cmake -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/build/runtime -DLLVM_ENABLE_RUNTIMES='libcxx;libcxxabi' \
    -DLLVM_ENABLE_PER_TARGET_RUNTIME_DIR=OFF \
    -DLIBCXX_ENABLE_SHARED=OFF -DLIBCXXABI_ENABLE_SHARED=OFF \
    -DLIBCXX_ENABLE_STATIC=ON -DLIBCXXABI_ENABLE_STATIC=ON \
    -DLIBCXXABI_USE_LLVM_UNWINDER=OFF \
    -DLIBCXX_ENABLE_STATIC_ABI_LIBRARY=ON -DLIBCXX_STATICALLY_LINK_ABI_IN_STATIC_LIBRARY=ON \
    -DLIBCXX_HERMETIC_STATIC_LIBRARY=ON -DLIBCXXABI_HERMETIC_STATIC_LIBRARY=ON \
    -DLIBCXX_ENABLE_VENDOR_AVAILABILITY_ANNOTATIONS=OFF \
    -DLIBCXX_INCLUDE_TESTS=OFF -DLIBCXXABI_INCLUDE_TESTS=OFF \
    -DLIBCXX_INCLUDE_BENCHMARKS=OFF -DLIBCXX_INSTALL_MODULES=OFF \
    -DCMAKE_CXX_FLAGS=-nostdinc++ \
    > /build/runtime-configure.log 2>&1 || { tail -n 75 /build/runtime-configure.log; exit 1; }
cmake --build /build/modern-runtime-build --target install-cxx install-cxxabi \
    --parallel "${PARALLEL_JOBS:-3}" \
    > /build/runtime-build.log 2>&1 || { tail -n 75 /build/runtime-build.log; exit 1; }
mkdir -p /build/runtime/share/licenses
for component in libcxx libcxxabi; do
    cp "$source/$component/LICENSE.TXT" "/build/runtime/share/licenses/$component-LICENSE.txt"
done
test -s /build/runtime/lib/libc++.a
test -s /build/runtime/lib/libc++abi.a
grep -q '^# *define _LIBCPP_VERSION 210108$' /build/runtime/include/c++/v1/__config
