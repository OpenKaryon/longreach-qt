#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run only in the isolated Linux builder.
set -euo pipefail
dir=$(dirname "$(realpath "$0")")
export PATH=/opt/llvm-21/bin:/usr/bin:/bin
export LLVM_BIN=/opt/llvm-21/bin LLVM_ROOT=/opt/llvm-21 LLVM_BUILD_ROOT=/work
export H5_PROFILE=${H5_PROFILE:-xp-x86}
source "$dir/profile.sh"
python3 -B "$dir/abi/inspect_h5.py" "$H5_PROFILE" /opt/h5
clang --version | grep -E '^clang version 21\.1\.8([[:space:]]|$)'
echo "4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  /src/llvm.tar.xz" | sha256sum -c -
mkdir -p /opt/sysroot-xp /work/source
python3 -B "$dir/headers_xp.py" "${headers[@]}" /src/mingw-5.0.3.tar.gz --out /opt/sysroot-xp/include
tar -xJf /src/llvm.tar.xz -C /work/source --strip-components=1
for f in /src/patches/llvm/windows-xp/*.patch; do
    (cd /work/source && git apply "$f")
done
bash /src/scripts/build/qt6-llvm-probes/build-runtime.sh windows-xp-h5-$arch
runtime=/opt/llvm-runtime-xp
mkdir -p "$runtime"
cp -a /work/runtimes/windows-xp-h5-$arch/{include,lib,resource} "$runtime/"
bash "$dir/build-xp-support.sh" /src/mingw-5.0.3.tar.gz /opt/sysroot-xp "$runtime/resource" /work/startup
cp -a /work/startup/lib /opt/sysroot-xp/
bash "$dir/install.sh"
cp /src/cmake/qt5/toolchain-win-$arch-llvm.cmake "$runtime/toolchain.cmake"
bash "$dir/ssl.sh"
