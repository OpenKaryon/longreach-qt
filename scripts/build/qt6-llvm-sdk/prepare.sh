#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
target=${1:?target required}
case "$target" in
    linux-arm64|windows-amd64|windows-arm64|macos-amd64|macos-arm64) ;;
    *) exit 2 ;;
esac
export LLVM_ROOT=/opt/llvm-21 LLVM_BUILD_ROOT=/work LLVM_BUILD_VARIANT=sdk
if [[ "$target" = macos-* ]]; then
    export LLVM_HOST_PYTHON=$(command -v python3)
fi
archive=/src/downloads/llvm-project-21.1.8.src.tar.xz
echo '4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  '"$archive" | sha256sum -c -
mkdir -p /work/source
if [ ! -f /work/source/llvm/CMakeLists.txt ]; then
    tar -xJf "$archive" -C /work/source --strip-components=1
fi
runtime_args=()
map_args=()
if [[ ${2:-} == --h5 ]]; then
    [[ $target == windows-amd64 ]] || exit 2
    python3 -B /recipe/abi/inspect_h5.py win7-x64-mingw13 /opt/h5
    runtime_args=(--h5)
    map_args=(-Wl,--Map=/out/installed-toolchain-cxx23.map)
fi
bash /src/scripts/build/qt6-llvm-probes/build-runtime.sh "$target" "${runtime_args[@]}"
mkdir -p /opt/llvm-runtime-21
cp -a "/work/runtimes/$target/." /opt/llvm-runtime-21/
mkdir -p /opt/longreach-llvm/bin /opt/longreach-llvm/cmake
for item in cc cxx; do
    source_name=c
    if [ "$item" = cxx ]; then source_name=cxx; fi
    sed -e "s#/work/runtimes/$target#/opt/llvm-runtime-21#g" \
        -e "s#/work/sysroots/mingw13/$target#/opt/llvm-sysroot-21#g" \
        "/work/runtimes/$target/bin/clang-$source_name" > "/opt/longreach-llvm/bin/target-$item"
    chmod +x "/opt/longreach-llvm/bin/target-$item"
done
if [[ "$target" = windows-* ]]; then
    case "$target" in
        windows-amd64) arch=amd64; processor=x86_64; version=6.1; pe=pe-x86-64 ;;
        windows-arm64) arch=arm64; processor=aarch64; version=10.0; pe=aarch64-w64-windows-gnu ;;
    esac
    triple=$processor-w64-windows-gnu
    mingw=$processor-w64-mingw32
    mkdir -p /opt/llvm-sysroot-21
    cp -a "/work/sysroots/mingw13/$target/." /opt/llvm-sysroot-21/
    sed -e "s/@ARCH@/$arch/g" -e "s/@PROCESSOR@/$processor/g" \
        -e "s/@VERSION@/$version/g" -e "s/@TRIPLE@/$triple/g" \
        /src/scripts/build/qt6-llvm-sdk/windows-toolchain.cmake.in \
        > /opt/longreach-llvm/cmake/toolchain.cmake
    cat > /opt/longreach-llvm/bin/target-windres <<EOF
#!/bin/sh
exec /opt/llvm-21/bin/llvm-windres --target=$pe \
    --preprocessor=/opt/longreach-llvm/bin/target-cc \
    --preprocessor-arg=-E --preprocessor-arg=-xc --preprocessor-arg=-DRC_INVOKED "\$@"
EOF
    chmod +x /opt/longreach-llvm/bin/target-windres
    ln -sfn target-cc "/opt/longreach-llvm/bin/$mingw-clang"
    ln -sfn target-cxx "/opt/longreach-llvm/bin/$mingw-clang++"
    ln -sfn target-windres "/opt/longreach-llvm/bin/$mingw-windres"
    for tool in ar ranlib nm strip objcopy objdump; do
        ln -sfn "/opt/llvm-21/bin/llvm-$tool" "/opt/longreach-llvm/bin/$mingw-$tool"
    done
elif [[ "$target" = macos-* ]]; then
    arch=${target#macos-}
    processor=arm64
    version=11.0
    if [ "$arch" = amd64 ]; then
        processor=x86_64
        version=${MACOSX_DEPLOYMENT_TARGET:-10.13}
        mv /opt/longreach-llvm/bin/target-cxx /opt/longreach-llvm/bin/target-cxx-runtime
        cat > /opt/longreach-llvm/bin/target-cxx <<'EOF'
#!/bin/sh
exec /opt/longreach-llvm/bin/target-cxx-runtime -faligned-allocation "$@"
EOF
        chmod +x /opt/longreach-llvm/bin/target-cxx
    fi
    sed -e "s/@ARCH@/$arch/g" -e "s/@PROCESSOR@/$processor/g" -e "s/@VERSION@/$version/g" -e "s/@SDK_VERSION@/${OSXCROSS_SDK_VERSION:-14.0}/g" \
        /src/scripts/build/qt6-llvm-sdk/macos-toolchain.cmake.in \
        > /opt/longreach-llvm/cmake/toolchain.cmake
else
    cp "/src/scripts/build/qt6-llvm-sdk/$target.cmake" /opt/longreach-llvm/cmake/toolchain.cmake
fi
if [[ ${H5_PREPARE_OPENSSL:-0} == 1 ]]; then
    [[ ${2:-} == --h5 && $target == windows-amd64 ]]
    bash /recipe/ssl.sh
    cat /recipe/openssl.cmake >> /opt/longreach-llvm/cmake/toolchain.cmake
fi

for tool in moc rcc qsb qmlcachegen qmltyperegistrar; do
    binary="/opt/qt6-host-llvm21/libexec/$tool"
    if [ ! -f "$binary" ]; then binary="/opt/qt6-host-llvm21/bin/$tool"; fi
    test -f "$binary"
    ldd "$binary" > "/out/host-$tool-dependencies.log"
    if grep -F 'not found' "/out/host-$tool-dependencies.log"; then exit 1; fi
done
if [[ "$target" = windows-* ]]; then
    cat > /tmp/toolchain-version.rc <<'EOF'
#include <windows.h>
1 RCDATA { 21, 1, 8 }
EOF
    /opt/longreach-llvm/bin/target-windres --input=/tmp/toolchain-version.rc \
        --output=/tmp/toolchain-version.o --output-format=coff
    /opt/longreach-llvm/bin/target-cxx -std=c++23 -O2 \
        /src/scripts/tests/qt6-llvm-probes/main.cpp /tmp/toolchain-version.o \
        "${map_args[@]}" -o /out/installed-toolchain-cxx23.exe
    if [[ ${2:-} == --h5 ]]; then
        python3 -B /recipe/pe/audit_map.py --json /out/installed-toolchain-providers.json \
            /out/installed-toolchain-cxx23.exe
    fi
    /opt/llvm-21/bin/llvm-readobj --file-headers --coff-imports \
        /out/installed-toolchain-cxx23.exe > /out/installed-toolchain-dependencies.log
    if [ "$target" = windows-amd64 ]; then
        PATH=/opt/llvm-21/bin:$PATH bash /src/scripts/audit/qt6-win7-audit.sh /out/installed-toolchain-cxx23.exe
    fi
elif [[ "$target" = macos-* ]]; then
    /opt/longreach-llvm/bin/target-cxx -std=c++23 -O2 \
        /src/scripts/tests/qt6-llvm-probes/main.cpp -o /out/installed-toolchain-cxx23
    MACHO_AUDIT_ARCH="$processor" bash /src/scripts/audit/qt6-macos-audit.sh \
        "$version" /out/installed-toolchain-cxx23
else
    /opt/longreach-llvm/bin/target-cxx -std=c++23 -O2 \
        /src/scripts/tests/qt6-llvm-probes/main.cpp -o /out/installed-toolchain-cxx23
    timeout 60 env -u LD_LIBRARY_PATH qemu-aarch64-static -L /opt/sysroot-arm64 \
        /out/installed-toolchain-cxx23 | tee /out/installed-toolchain-cxx23.log
    python3 /src/scripts/tests/require-modern-cpp.py /out/installed-toolchain-cxx23.log
fi
