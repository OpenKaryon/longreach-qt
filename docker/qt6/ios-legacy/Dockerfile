# syntax=docker/dockerfile:1
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# The shared Qt4 recipe supplies the patched i386 compiler/cctools only.
ARG LEGACY_IMAGE=qt4-ios-i386-llvm21:toolchain
ARG HOST_IMAGE=qt6-macos-amd64-llvm21:latest
FROM ${LEGACY_IMAGE} AS legacy
RUN mkdir -p /tmp/legacy-linker-deps && \
    cp -L /usr/lib/llvm-14/lib/libLTO.so.14 /usr/lib/llvm-14/lib/libLLVM-14.so.1 \
    /lib/x86_64-linux-gnu/libicuuc.so.70 /lib/x86_64-linux-gnu/libicudata.so.70 \
    /lib/x86_64-linux-gnu/libedit.so.2 /lib/x86_64-linux-gnu/libbsd.so.0 \
    /lib/x86_64-linux-gnu/libmd.so.0 /lib/x86_64-linux-gnu/libbz2.so.1.0 /tmp/legacy-linker-deps/
RUN cp -L /usr/bin/bzip2 /tmp/legacy-bzip2
FROM ${HOST_IMAGE}
# qsb is a Linux host executable; these are its loader dependencies, not
# libraries linked into any iOS target.
RUN apt-get update -qq && apt-get install -y --no-install-recommends libgl1 libegl1 libxcb-glx0 && rm -rf /var/lib/apt/lists/*
COPY --from=legacy /opt/llvm-21 /opt/llvm-21
COPY --from=legacy /opt/tiger-toolchain /opt/tiger-toolchain
COPY --from=legacy /tmp/legacy-linker-deps/ /opt/tiger-toolchain/lib/
COPY --from=legacy /tmp/legacy-bzip2 /usr/bin/bzip2
ENV LD_LIBRARY_PATH=/opt/tiger-toolchain/lib
RUN /opt/tiger-toolchain/bin/i386-apple-darwin8-ld -v && \
    for tool in make ninja tar xz bzip2 perl python3 git; do command -v "$tool" || exit 1; done && \
    bzip2 --help >/dev/null 2>&1 && perl -MFindBin -MFile::Spec -e 1 && /opt/qt6-host-llvm21/bin/qsb --version
