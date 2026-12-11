#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
source /repo/scripts/build/ios-qt4/target.sh
unset MACOSX_DEPLOYMENT_TARGET CC CXX CFLAGS CXXFLAGS LDFLAGS
archive=/downloads/llvm-project-21.1.8.src.tar.xz
echo "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  $archive" | sha256sum -c -
source=/build/llvm-source
if [ ! -e "$source/CMakeLists.txt" ]; then
    mkdir -p "$source"
    tar -xJf "$archive" -C "$source" --strip-components=1
    (cd "$source" && git apply /repo/patches/llvm/macos-snow-leopard/01-legacy-darwin-filesystem-and-clocks.patch \
        /repo/patches/llvm/macos-snow-leopard/03-runtime-emulated-tls.patch /repo/patches/llvm/macos-tiger/*.patch)
fi
if ! (cd "$source" && git apply --reverse --check /repo/patches/llvm/ios-legacy/01-legacy-darwin-runtime.patch) 2>/dev/null; then
    (cd "$source" && git apply /repo/patches/llvm/ios-legacy/01-legacy-darwin-runtime.patch)
fi
patch=/repo/patches/llvm/ios-legacy/04-ios32-aligned-allocation.patch
if ! (cd "$source" && git apply --reverse --check "$patch") 2>/dev/null; then
    (cd "$source" && git apply "$patch")
fi
mkdir -p /build/bin /build/compat-headers/sys /build/licenses
cp /repo/scripts/build/ios-qt4/compat-headers/sys/cdefs.h /build/compat-headers/sys/cdefs.h
if [ "$IOS_TARGET_PLATFORM" = device ]; then
    cp /repo/scripts/build/ios-qt4/compat-headers/unwind.h /build/compat-headers/unwind.h
fi
for component in libcxx libcxxabi compiler-rt; do
    cp "$source/$component/LICENSE.TXT" /build/licenses/$component-LICENSE.txt
done
for language in c cxx; do
    compiler=clang
    header_flags=
    if [ "$language" = cxx ]; then
        compiler=clang++
        header_flags='-stdlib=libc++ -nostdinc++ -isystem /build/runtime/include/c++/v1'
    fi
    cat > "/build/bin/ios4-$language" <<EOF
#!/bin/bash
set -euo pipefail
export IOS_SDK_VERSION=${IOS_SDK_VERSION}
unset MACOSX_DEPLOYMENT_TARGET
action=link
for arg in "\$@"; do
    case "\$arg" in -c|-E|-S|-fsyntax-only|-M|-MM|-dump*|-print*|--version|--help) action=compile;; esac
done
extra=()
if [ "\$action" = link ]; then
    extra=(-fuse-ld=/opt/tiger-toolchain/bin/i386-apple-darwin8-ld -mlinker-version=450 -nostdlib \
           -Wl,-no_pie /build/sdk/${IOS_SDK_NAME}${IOS_SDK_VERSION}.sdk/usr/lib/crt1.o)
    if [ -f /build/runtime/lib/libc++.a ]; then
        extra+=(-Wl,/build/runtime/lib/emutls.o -Wl,/build/runtime/lib/cxa_thread_atexit.o \
                -Wl,/build/runtime/lib/libc++.a -Wl,/build/runtime/lib/libc++abi.a)
    fi
    extra+=(-lSystem -lgcc_s.1)
fi
exec /opt/llvm-21/bin/$compiler --target=${IOS_TARGET_TRIPLE} \
    -isysroot /build/sdk/${IOS_SDK_NAME}${IOS_SDK_VERSION}.sdk -I/build/compat-headers -fno-blocks -femulated-tls $header_flags "\$@" "\${extra[@]}"
EOF
    chmod +x "/build/bin/ios4-$language"
done
# libc++abi builds against libc++'s generated build headers. Adding the installed
# headers too would make include_next stop at a second libc++ wrapper header.
sed 's| -isystem /build/runtime/include/c++/v1||' /build/bin/ios4-cxx > /build/bin/ios4-bootstrap-cxx
chmod +x /build/bin/ios4-bootstrap-cxx
cat > /build/ios4.cmake <<EOF
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR ${IOS_TARGET_ARCH})
set(CMAKE_OSX_SYSROOT /build/sdk/${IOS_SDK_NAME}${IOS_SDK_VERSION}.sdk CACHE PATH "Original SDK plus original Snow host providers" FORCE)
set(CMAKE_OSX_ARCHITECTURES ${IOS_TARGET_ARCH} CACHE STRING "Explicit legacy iOS ABI" FORCE)
set(CMAKE_OSX_DEPLOYMENT_TARGET ${IOS_SDK_VERSION} CACHE STRING "First legacy runtime" FORCE)
set(CMAKE_C_COMPILER /build/bin/ios4-c)
set(CMAKE_CXX_COMPILER /build/bin/ios4-bootstrap-cxx)
set(CMAKE_C_COMPILER_TARGET ${IOS_TARGET_TRIPLE})
set(CMAKE_CXX_COMPILER_TARGET ${IOS_TARGET_TRIPLE})
set(CMAKE_AR /opt/llvm-21/bin/llvm-ar)
set(CMAKE_RANLIB /opt/llvm-21/bin/llvm-ranlib)
set(CMAKE_LINKER /opt/tiger-toolchain/bin/i386-apple-darwin8-ld)
set(CMAKE_INSTALL_NAME_TOOL /opt/tiger-toolchain/bin/i386-apple-darwin8-install_name_tool)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
EOF
cmake -S "$source/runtimes" -B /build/runtime-build -G 'Unix Makefiles' \
    -DCMAKE_TOOLCHAIN_FILE=/build/ios4.cmake -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/build/runtime -DLLVM_ENABLE_RUNTIMES='libcxx;libcxxabi' \
    -DLIBCXX_ENABLE_SHARED=OFF -DLIBCXXABI_ENABLE_SHARED=OFF \
    -DLIBCXX_ENABLE_STATIC=ON -DLIBCXXABI_ENABLE_STATIC=ON \
    -DLIBCXXABI_USE_LLVM_UNWINDER=OFF -DLIBCXX_ENABLE_VENDOR_AVAILABILITY_ANNOTATIONS=OFF \
    -DLIBCXX_INCLUDE_TESTS=OFF -DLIBCXXABI_INCLUDE_TESTS=OFF \
    -DLIBCXX_INCLUDE_BENCHMARKS=OFF -DLIBCXX_INSTALL_MODULES=OFF \
    -DCMAKE_C_FLAGS='-fno-blocks -femulated-tls' -DCMAKE_CXX_FLAGS='-fno-blocks -femulated-tls' \
    > /build/runtime-configure.log 2>&1 || { tail -n 75 /build/runtime-configure.log; exit 1; }
cmake --build /build/runtime-build --target install-cxx install-cxxabi --parallel "${PARALLEL_JOBS:-3}" \
    > /build/runtime-build.log 2>&1 || { tail -n 75 /build/runtime-build.log; exit 1; }
/build/bin/ios4-c -O2 -c "$source/compiler-rt/lib/builtins/emutls.c" -o /build/runtime/lib/emutls.o
/build/bin/ios4-bootstrap-cxx -std=c++23 -O2 -nostdinc++ -isystem /build/runtime/include/c++/v1 \
    -I"$source/libcxxabi/include" -D_LIBCPP_BUILDING_LIBRARY -D_LIBCXXABI_BUILDING_LIBRARY \
    -D_LIBCXXABI_BUILDING_LIBCXXABI -c "$source/libcxxabi/src/cxa_thread_atexit.cpp" \
    -o /build/runtime/lib/cxa_thread_atexit.o
echo "Built original LLVM21 libc++/libc++abi for ${IOS_TARGET_ARCH} iOS${IOS_SDK_VERSION} ${IOS_TARGET_PLATFORM} with explicit recorded legacy Darwin patches"
