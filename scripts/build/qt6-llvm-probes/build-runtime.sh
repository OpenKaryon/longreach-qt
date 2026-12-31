#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail

target=${1:?target required}
h5_win7=0
if [[ ${2:-} == --h5 ]]; then
    [[ $target == windows-amd64 ]] || exit 2
    h5_win7=1
fi
work=${LLVM_BUILD_ROOT:-/work}
llvm=${LLVM_ROOT:-$work/toolchain}
source=$work/source
prefix=$work/runtimes/$target
jobs=${PARALLEL_JOBS:-4}
build_root=$work
if [ -n "${LLVM_BUILD_VARIANT:-}" ]; then
    case "$LLVM_BUILD_VARIANT" in
        *[!a-zA-Z0-9_-]*) echo 'invalid runtime build variant' >&2; exit 2 ;;
    esac
    build_root="$work/variants/$LLVM_BUILD_VARIANT"
    mkdir -p "$build_root"
fi
compiler_flags=()
c_flags=
cmake_args=(-DCMAKE_EXPORT_COMPILE_COMMANDS=ON)
link_flags='-fuse-ld=lld -Wl,--threads=2'
exe_suffix=
mkdir -p "$prefix/resource"
cp -a "$llvm/lib/clang/21/include" "$prefix/resource/"

case "$target" in
    linux-amd64)
        triple=x86_64-unknown-linux-gnu
        compiler_flags=(--gcc-toolchain=/opt/rh/devtoolset-11/root/usr -pthread)
        ;;
    linux-lucid-amd64|linux-lucid-i386)
        cpu=x86_64
        if [ "$target" = linux-lucid-i386 ]; then cpu=i686; fi
        triple=$cpu-unknown-linux-gnu
        sysroot=/opt/sysroot-lucid
        compiler_flags=(--sysroot="$sysroot" -pthread -nostdinc
                        -isystem "$llvm/lib/clang/21/include" -isystem "$sysroot/usr/include"
                        -B"$sysroot/usr/lib/" -L"$sysroot/usr/lib" -L"$sysroot/lib"
                        -Wl,-rpath-link,"$sysroot/lib:$sysroot/usr/lib")
        cmake_args=(-DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR="$cpu"
                    -DCMAKE_SYSROOT="$sysroot" -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY)
        link_flags='-fuse-ld=lld -no-pie -Wl,--threads=2'
        ;;
    linux-sarge-i386|linux-sarge-amd64)
        cpu=x86_64
        march=x86-64
        if [ "$target" = linux-sarge-i386 ]; then
            cpu=i686
            march=pentium3
            cmake_args+=(-DCOMPILER_RT_HAS_i386_FLOAT16=OFF -DCOMPILER_RT_HAS_i386_BFLOAT16=OFF)
        fi
        triple=$cpu-unknown-linux-gnu
        sysroot=/opt/sysroot-sarge
        compiler_flags=(--sysroot="$sysroot" -march="$march" -DLONGREACH_SARGE -pthread -nostdinc
                        -isystem "$llvm/lib/clang/21/include" -isystem "$sysroot/usr/include"
                        -B/opt/sarge-crt/ -B"$sysroot/usr/lib/" -L"$sysroot/usr/lib" -L"$sysroot/lib"
                        -Wl,-rpath-link,"$sysroot/lib:$sysroot/usr/lib")
        cmake_args+=(-DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR="$cpu"
                     -DCMAKE_SYSROOT="$sysroot" -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY)
        c_flags=-fgnu89-inline
        link_flags='--ld-path=/usr/bin/ld -no-pie -Wl,--hash-style=sysv'
        ;;
    linux-arm64)
        triple=aarch64-unknown-linux-gnu
        sysroot=/opt/sysroot-arm64
        compiler_flags=(--sysroot="$sysroot" --gcc-toolchain=/usr -pthread -nostdinc
                        -isystem "$llvm/lib/clang/21/include" -isystem "$sysroot/usr/include"
                        -B"$sysroot/usr/lib64" -L"$sysroot/usr/lib64"
                        -Wl,-rpath-link,"$sysroot/usr/lib64")
        cmake_args=(-DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64
                    -DCMAKE_SYSROOT="$sysroot" -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY)
        ;;
    windows-95-i386)
        triple=i686-w64-windows-gnu
        sysroot=/opt/sysroot-xp
        exe_suffix=.exe
        link_flags="-fuse-ld=lld -static -Wl,--major-subsystem-version,4,--minor-subsystem-version,0 $sysroot/lib/chkstk-ms.o $sysroot/lib/tls-lld.o /opt/win95-cxx14/exe-exit.o -Wl,--start-group -lmingwex -lmsvcrt -Wl,--end-group"
        compiler_flags=(--sysroot="$sysroot" -D_WIN32_WINNT=0x0400 -DWINVER=0x0400
                        -D_WIN32_WINNT_WIN10=0x0a00 -march=pentium -mno-sse -mno-sse2
                        -fdata-sections --rtlib=compiler-rt -isystem "$sysroot/include" -L"$sysroot/lib" -pthread)
        cmake_args=(-DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_VERSION=4.0
                    -DCMAKE_SYSTEM_PROCESSOR=i686 -DCMAKE_SYSROOT="$sysroot"
                    -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY
                    -DLIBCXX_HAS_WIN32_THREAD_API=OFF -DLIBCXX_HAS_PTHREAD_API=ON)
        ;;
    windows-xp-i386|windows-xp-amd64|windows-xp-h5-i386|windows-xp-h5-amd64)
        if [[ "$target" == windows-xp-amd64 || "$target" == windows-xp-h5-amd64 ]]; then
            processor=x86_64
            minimum=0x0502
            minor=2
        else
            processor=i686
            minimum=0x0501
            minor=1
        fi
        triple=$processor-w64-windows-gnu
        sysroot=/opt/sysroot-xp
        exe_suffix=.exe
        link_flags="-fuse-ld=lld -static -Wl,--major-subsystem-version,5,--minor-subsystem-version,$minor $sysroot/lib/chkstk-ms.o $sysroot/lib/tls-lld.o -lpsapi -lmsvcr100"
        compiler_flags=(--sysroot="$sysroot" -D_WIN32_WINNT="$minimum" -DWINVER="$minimum"
                        -D_WIN32_WINNT_WIN10=0x0a00 -fdata-sections --rtlib=compiler-rt
                        -isystem "$sysroot/include" -L"$sysroot/lib" -pthread)
        if [[ "$target" == windows-xp-h5-* ]]; then
            # The H5 startup and final link driver are installed after the runtimes.
            link_flags="-nostdlib -fuse-ld=lld -static"
            compiler_flags+=(-D_FILE_OFFSET_BITS=64)
            if [[ "$processor" == i686 ]]; then compiler_flags+=(-D_USE_32BIT_TIME_T -march=i686 -msse2); fi
        fi
        cmake_args=(-DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_VERSION="5.$minor"
                    -DCMAKE_SYSTEM_PROCESSOR="$processor" -DCMAKE_SYSROOT="$sysroot"
                    -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY
                    -DLIBCXX_HAS_WIN32_THREAD_API=OFF -DLIBCXX_HAS_PTHREAD_API=ON)
        ;;
    windows-amd64|windows-arm64)
        bash /src/scripts/build/qt6-llvm-probes/build-windows-sysroot.sh "$target"
        sysroot=$work/sysroots/mingw13/$target
        exe_suffix=.exe
        if [ "$target" = windows-amd64 ]; then
            triple=x86_64-w64-windows-gnu
            minimum=0x0601
            system_version=6.1
            link_flags='-fuse-ld=lld -Wl,--major-subsystem-version,6,--minor-subsystem-version,1'
        else
            triple=aarch64-w64-windows-gnu
            minimum=0x0A00
            system_version=10.0
            link_flags='-fuse-ld=lld -Wl,--major-subsystem-version,10,--minor-subsystem-version,0'
        fi
        compiler_flags=(--sysroot="$sysroot" -D_WIN32_WINNT="$minimum" -DWINVER="$minimum"
                        --rtlib=compiler-rt -isystem "$sysroot/include" -L"$sysroot/lib")
        if ((h5_win7)); then compiler_flags+=(-D_FILE_OFFSET_BITS=64); fi
        cmake_args=(-DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_VERSION="$system_version"
                    -DCMAKE_SYSROOT="$sysroot" -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY
                    -DLIBCXX_HAS_WIN32_THREAD_API=ON -DLIBCXX_HAS_PTHREAD_API=OFF)
        ;;
    macos-amd64|macos-arm64)
        sdk_version=${OSXCROSS_SDK_VERSION:-14.0}
        sysroot=/opt/osxcross/target/SDK/MacOSX$sdk_version.sdk
        if [ "$target" = macos-amd64 ]; then
            arch=x86_64
            minimum=${MACOSX_DEPLOYMENT_TARGET:-10.13}
        else
            arch=arm64
            minimum=11.0
        fi
        host_python=${LLVM_HOST_PYTHON:-$work/host-python/bin/python3.11}
        "$host_python" -c \
            'import plistlib, sys; data = plistlib.load(open(sys.argv[1], "rb")); assert sys.argv[2] in data["SupportedTargets"]["macosx"]["Archs"]' \
            "$sysroot/SDKSettings.plist" "$arch"
        triple=$arch-apple-darwin23
        link_flags='-fuse-ld=lld -Wl,-fatal_warnings'
        compiler_flags=(-isysroot "$sysroot" -mmacosx-version-min="$minimum")
        cmake_args=(-DCMAKE_SYSTEM_NAME=Darwin -DCMAKE_SYSTEM_PROCESSOR="$arch"
                    -DCMAKE_OSX_SYSROOT="$sysroot" -DCMAKE_OSX_ARCHITECTURES="$arch"
                    -DCMAKE_OSX_DEPLOYMENT_TARGET="$minimum"
                    -DPython3_EXECUTABLE="$host_python"
                    -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY
                    -DCOMPILER_RT_OSX_ARCHITECTURES="$arch" -DDARWIN_osx_ARCHS="$arch"
                    -DDARWIN_osx_BUILTIN_ARCHS="$arch"
                    -DDARWIN_osx_SYSROOT="$sysroot" -DDARWIN_macosx_CACHED_SYSROOT="$sysroot"
                    -DDARWIN_macosx_OVERRIDE_SDK_VERSION="$sdk_version"
                    -DCOMPILER_RT_ENABLE_IOS=OFF -DCOMPILER_RT_ENABLE_TVOS=OFF
                    -DCOMPILER_RT_ENABLE_WATCHOS=OFF -DCOMPILER_RT_ENABLE_VISIONOS=OFF
                    -DLIBCXX_ENABLE_VENDOR_AVAILABILITY_ANNOTATIONS=OFF)
        ;;
    *)
        echo "unsupported target: $target" >&2
        exit 2
        ;;
esac
# The compact CRT keeps native ambient locale separate from explicit LR
# handles. Its FILE64 counter requires a known binary non-append owner.
h5_bridge=0
if [[ "$target" == windows-xp-h5-* ]] || ((h5_win7)); then
    h5_bridge=1
    python3 -B /recipe/ctype-policy.py "$sysroot/include/ctype.h"
    for bridge in /recipe/03-libcxx-native-bridge.patch /recipe/04-libcxx-text-position.patch; do
        if git -C "$source" apply --check "$bridge" 2>/dev/null; then
            git -C "$source" apply "$bridge"
        elif ! git -C "$source" apply --reverse --check "$bridge" 2>/dev/null; then
            echo "LLVM patch $bridge differs. Use a fresh runtime source directory." >&2
            exit 1
        fi
    done
    compiler_flags+=(-D_LIBCPP_LONGREACH_MSVCRT=1)
fi

compiler_flags=(--target="$triple" -resource-dir="$prefix/resource" -Qunused-arguments "${compiler_flags[@]}")
read -r -a linker_flags <<< "$link_flags"
printf -v flags '%q ' "${compiler_flags[@]}"

common_args=(
    "${cmake_args[@]}"
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$prefix"
    -DCMAKE_C_COMPILER="$llvm/bin/clang" -DCMAKE_CXX_COMPILER="$llvm/bin/clang++"
    -DCMAKE_C_COMPILER_TARGET="$triple" -DCMAKE_CXX_COMPILER_TARGET="$triple"
    -DCMAKE_ASM_COMPILER="$llvm/bin/clang" -DCMAKE_ASM_COMPILER_TARGET="$triple"
    -DCMAKE_ASM_FLAGS="$flags"
    -DCMAKE_AR="$llvm/bin/llvm-ar" -DCMAKE_RANLIB="$llvm/bin/llvm-ranlib"
    -DCMAKE_C_FLAGS="$flags $c_flags" -DCMAKE_CXX_FLAGS="$flags"
    -DCMAKE_EXE_LINKER_FLAGS="$link_flags"
    -DLLVM_DEFAULT_TARGET_TRIPLE="$triple" -DLLVM_ENABLE_PER_TARGET_RUNTIME_DIR=OFF
)
# libc++abi and libunwind query Clang for an existing compiler-rt archive.
# Install builtins first, so a clean build does not depend on a prior attempt.
cmake -S "$source/runtimes" -B "${build_root}/build-builtins-$target" -G Ninja \
    "${common_args[@]}" -DLLVM_ENABLE_RUNTIMES=compiler-rt \
    -DCOMPILER_RT_INSTALL_PATH="$prefix/resource" \
    -DCOMPILER_RT_DEFAULT_TARGET_ONLY=ON -DCOMPILER_RT_INCLUDE_TESTS=OFF \
    -DCOMPILER_RT_BUILD_SANITIZERS=OFF -DCOMPILER_RT_BUILD_XRAY=OFF \
    -DCOMPILER_RT_BUILD_LIBFUZZER=OFF -DCOMPILER_RT_BUILD_PROFILE=OFF \
    -DCOMPILER_RT_BUILD_CTX_PROFILE=OFF -DCOMPILER_RT_BUILD_ORC=OFF \
    -DCOMPILER_RT_BUILD_MEMPROF=OFF
cmake --build "${build_root}/build-builtins-$target" --parallel "$jobs"
cmake --install "${build_root}/build-builtins-$target"

runtime_args=(-DLLVM_ENABLE_RUNTIMES='libunwind;libcxxabi;libcxx')
if [[ "$target" = windows-xp-* || "$target" = windows-95-i386 ]]; then
    runtime_args+=(-DLIBCXXABI_HAS_CXA_THREAD_ATEXIT_IMPL=OFF)
fi
if [[ "$target" = linux-* ]]; then
    # The 2.17 sysroots lack this glibc entry point. Cross compile-only checks
    # cannot detect that, so select libc++abi's existing weak-symbol fallback.
    runtime_args+=(-DLIBCXXABI_HAS_CXA_THREAD_ATEXIT_IMPL=OFF)
fi
cmake -S "$source/runtimes" -B "${build_root}/build-runtime-$target" -G Ninja \
    "${common_args[@]}" "${runtime_args[@]}" \
    -DLIBUNWIND_ENABLE_SHARED=OFF -DLIBUNWIND_ENABLE_STATIC=ON \
    -DLIBUNWIND_USE_COMPILER_RT=ON -DLIBUNWIND_INCLUDE_TESTS=OFF \
    -DLIBCXXABI_ENABLE_SHARED=OFF -DLIBCXXABI_ENABLE_STATIC=ON \
    -DLIBCXXABI_USE_COMPILER_RT=ON -DLIBCXXABI_USE_LLVM_UNWINDER=ON \
    -DLIBCXXABI_STATICALLY_LINK_UNWINDER_IN_STATIC_LIBRARY=ON \
    -DLIBCXXABI_INCLUDE_TESTS=OFF -DLIBCXXABI_HERMETIC_STATIC_LIBRARY=ON \
    -DLIBCXX_ENABLE_SHARED=OFF -DLIBCXX_ENABLE_STATIC=ON \
    -DLIBCXX_USE_COMPILER_RT=ON -DLIBCXX_CXX_ABI=libcxxabi \
    -DLIBCXX_ENABLE_STATIC_ABI_LIBRARY=ON -DLIBCXX_STATICALLY_LINK_ABI_IN_STATIC_LIBRARY=ON \
    -DLIBCXX_INCLUDE_TESTS=OFF -DLIBCXX_INCLUDE_BENCHMARKS=OFF \
    -DLIBCXX_HERMETIC_STATIC_LIBRARY=ON -DLIBCXX_INSTALL_MODULES=OFF
cmake --build "${build_root}/build-runtime-$target" --parallel "$jobs"
cmake --install "${build_root}/build-runtime-$target"

if ((h5_bridge)); then
    config="$prefix/include/c++/v1/__config_site"
    test -s "$config"
    if ! grep -q '^#define _LIBCPP_LONGREACH_MSVCRT 1$' "$config"; then
        printf '\n#ifndef _LIBCPP_LONGREACH_MSVCRT\n#define _LIBCPP_LONGREACH_MSVCRT 1\n#endif\n' >> "$config"
    fi
fi

# The standalone H5 recipes run the C++23 probe with the installed drivers.
if ((h5_win7)); then
    mkdir -p "$prefix/bin"
    for lang in c cxx; do
        install -m755 /recipe/win7-driver.sh "$prefix/bin/clang-$lang"
    done
    exit 0
fi
if [[ "$target" == windows-xp-h5-* ]]; then
    exit 0
fi

if [[ "$target" = macos-* ]]; then
    mkdir -p "/out/$target"
    lipo=$(find /opt/osxcross/target/bin -maxdepth 1 -name '*-lipo' | sort | head -1)
    test -n "$lipo"
    : > "/out/$target/runtime-architectures.log"
    for library in "$prefix/resource/lib/darwin/libclang_rt.osx.a" \
                   "$prefix/lib/libunwind.a" "$prefix/lib/libc++abi.a" "$prefix/lib/libc++.a"; do
        "$lipo" "$library" -verify_arch "$arch"
        "$lipo" "$library" -info | tee -a "/out/$target/runtime-architectures.log"
    done
fi

mkdir -p "$prefix/bin"
for language in c cxx; do
    arguments=("$llvm/bin/clang" "${compiler_flags[@]}" -L"$prefix/lib"
               --rtlib=compiler-rt --unwindlib=libunwind)
    if [ "$language" = cxx ]; then
        arguments=("$llvm/bin/clang++" -stdlib=libc++ -nostdinc++
                   -isystem "$prefix/include/c++/v1" "${compiler_flags[@]}" -L"$prefix/lib"
                   --rtlib=compiler-rt --unwindlib=libunwind)
    fi
    {
        echo '#!/bin/bash'
        printf 'exec '
        printf '%q ' "${arguments[@]}" "${linker_flags[@]}"
        printf '"$@"'
        if [[ "$target" == linux-sarge-* && "$language" == cxx ]]; then
            printf ' -Wl,--no-as-needed -ldl -lrt -Wl,--as-needed'
        fi
        printf '\n'
    } > "$prefix/bin/clang-$language"
    chmod +x "$prefix/bin/clang-$language"
done

cmake -S /src/scripts/tests/qt6-llvm-probes -B "${build_root}/build-probe-$target" -G Ninja \
    "${cmake_args[@]}" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_CXX_COMPILER="$prefix/bin/clang-cxx" -DCMAKE_CXX_COMPILER_TARGET="$triple"
cmake --build "${build_root}/build-probe-$target" --clean-first --parallel 2
mkdir -p "/out/$target"
binary=/out/$target/cxx23-probe$exe_suffix
cp "${build_root}/build-probe-$target/cxx23-probe$exe_suffix" "$binary"
export PATH="$llvm/bin:$PATH"
case "$target" in
    linux-*)
        glibc_floor=2.17
        if [[ "$target" = linux-lucid-* ]]; then glibc_floor=2.11; fi
        if [[ "$target" = linux-sarge-* ]]; then glibc_floor=2.3.2; fi
        python3 /src/scripts/build/qt5-lucid/max-glibc.py "$binary" "$glibc_floor" || {
            readelf --dyn-syms --wide "$binary" | grep GLIBC_ >&2
            exit 1
        }
        readelf -d "$binary" | grep NEEDED | tee "/out/$target/dependencies.log"
        if grep -E 'lib(c\+\+|stdc\+\+|gcc_s|unwind)' "/out/$target/dependencies.log"; then
            echo 'unexpected shared C++ runtime dependency' >&2
            exit 1
        fi
        if [ "$target" = linux-amd64 ]; then
            timeout 60 "$binary" | tee "/out/$target/run.log"
        elif [[ "$target" = linux-lucid-* || "$target" = linux-sarge-* ]]; then
            # The native loader requires vsyscall emulation, absent on WSL2.
            # These probes run in the target guest after the image build.
            exit 0
        else
            timeout 60 env -u LD_LIBRARY_PATH qemu-aarch64-static -L "$sysroot" "$binary" \
                | tee "/out/$target/run.log"
        fi
        python3 /src/scripts/tests/require-modern-cpp.py "/out/$target/run.log"
        ;;
    windows-95-i386|windows-xp-i386|windows-xp-amd64)
        llvm-readobj --file-headers --coff-imports "$binary" > "/out/$target/pe.log"
        llvm-objdump -p "$binary" > "/out/$target/dependencies.log"
        ;;
    windows-amd64)
        bash /src/scripts/audit/qt6-win7-audit.sh "$binary" | tee "/out/$target/audit.log"
        llvm-objdump -p "$binary" > "/out/$target/dependencies.log"
        ;;
    windows-arm64)
        llvm-readobj --file-headers --coff-imports "$binary" | tee "/out/$target/dependencies.log"
        ;;
    macos-*)
        MACHO_AUDIT_ARCH="$arch" bash /src/scripts/audit/qt6-macos-audit.sh "$minimum" "$binary" \
            | tee "/out/$target/audit.log"
        llvm-objdump --macho --dylibs-used "$binary" | tee "/out/$target/dependencies.log"
        ;;
esac
