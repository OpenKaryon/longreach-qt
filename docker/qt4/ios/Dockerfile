# syntax=docker/dockerfile:1
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
ARG LLVM_COMPILER_IMAGE=longreach-llvm:21.1.8-compiler
ARG QT4_MACOS_IMAGE=qt4-macos-i386-llvm21:latest
FROM ${LLVM_COMPILER_IMAGE} AS compiler
ARG IOS_COMPILER_KEY
ARG IOS_LLVM_TARGETS="X86;ARM;AArch64"
ARG PARALLEL_JOBS=3
RUN --network=none \
    --mount=type=bind,from=archives,source=llvm-project-21.1.8.src.tar.xz,target=/src/llvm.tar.xz \
    --mount=type=bind,source=patches/llvm/macos-snow-leopard/02-clang-emulated-tls.patch,target=/src/snow.patch \
    --mount=type=bind,source=patches/llvm/ios-legacy/02-clang-emulated-tls.patch,target=/src/ios.patch \
    --mount=type=bind,source=patches/llvm/ios-legacy/03-clang-ios32-empty-vtable.patch,target=/src/objc.patch \
    --mount=type=bind,source=scripts/build/qt6-llvm-probes/build-compiler.sh,target=/src/build-compiler.sh \
    --mount=type=cache,id=qt4-llvm21-ios-compiler-${IOS_COMPILER_KEY},target=/work,sharing=locked \
    set -eu; test -n "$IOS_COMPILER_KEY"; \
    echo '4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142  /src/llvm.tar.xz' | sha256sum -c -; \
    if [ ! -f /work/source/llvm/CMakeLists.txt ]; then \
        mkdir -p /work/source; tar -xJf /src/llvm.tar.xz -C /work/source --strip-components=1; \
    fi; \
    cd /work/source; \
    for patch in /src/snow.patch /src/ios.patch /src/objc.patch; do \
        if git apply --check "$patch"; then git apply "$patch"; \
        else git apply --reverse --check "$patch"; fi; \
    done; \
    LLVM_TARGETS="$IOS_LLVM_TARGETS" PARALLEL_JOBS=$PARALLEL_JOBS bash /src/build-compiler.sh /src/llvm.tar.xz; \
    for target in arm aarch64 x86-64; do \
        /opt/llvm-21/bin/clang --print-targets | grep -E "^[[:space:]]+$target[[:space:]]"; \
    done

# Only the Linux host tools/cctools come from the existing macOS build image.
# No Tiger target library is linked into an iOS application.
FROM ${QT4_MACOS_IMAGE} AS toolchain
COPY --from=compiler /opt/llvm-21 /opt/llvm-21
