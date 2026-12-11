#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
source /repo/scripts/build/ios-qt4/target.sh
if [ -f /build/sdk-manifest.json ]; then
    python3 /repo/scripts/build/ios-qt4/sdk-manifest.py verify
    exit 0
fi
if [ -f /build/sdk-inputs.json ]; then
    cmp /inputs/build-inputs.json /build/sdk-inputs.json
else
    cp /inputs/build-inputs.json /build/sdk-inputs.json
fi
if [ "$IOS_TARGET_PLATFORM" = device ]; then
    bash /repo/scripts/build/ios-qt4/verify-device-frontend.sh
else
    bash /repo/scripts/build/ios-qt4/verify-frontend.sh
fi
if [ ! -f /build/sdk-provider-resolution.json ]; then
    bash /repo/scripts/build/ios-qt4/prepare-sdk.sh
fi
if [ "$IOS_SDK_VERSION" = 3.2 ] && [ "$IOS_TARGET_PLATFORM" = simulator ]; then
    mkdir -p /build/compat-headers/sys
    cp /repo/scripts/build/ios-qt4/compat-headers/sys/cdefs.h /build/compat-headers/sys/cdefs.h
    bash /repo/scripts/tests/ios-legacy/ios32-abi.sh
fi
bash /repo/scripts/build/ios-qt4/build-runtime.sh
if [ ! -f /build/tls-ready ]; then
    if ! bash /repo/scripts/build/ios-qtcore/build-legacy-tls.sh \
        /downloads/openssl-3.5.7.tar.gz /downloads/llvm-project-21.1.8.src.tar.xz \
        /build/tls-build /build/tls /build/bin/ios4-c \
        /opt/llvm-21/bin/llvm-ar /opt/llvm-21/bin/llvm-ranlib \
        > /build/tls-build.log 2>&1; then
        tail -n 75 /build/tls-build.log
        exit 1
    fi
    touch /build/tls-ready
fi
bash /repo/scripts/build/ios-qt4/build-qt.sh
python3 /repo/scripts/build/ios-qt4/sdk-manifest.py write
