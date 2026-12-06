#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
export IOS_SDK_VERSION=${IOS_SDK_VERSION:-4.3}
if [ -f /build/sdk-manifest.json ]; then
    python3 /repo/scripts/build/ios-qt4/sdk-manifest.py verify
    exit 0
fi
if [ -f /build/sdk-inputs.json ]; then
    cmp /inputs/build-inputs.json /build/sdk-inputs.json
else
    cp /inputs/build-inputs.json /build/sdk-inputs.json
fi
bash /repo/scripts/build/ios-qt4/verify-frontend.sh
if [ ! -f /build/sdk-provider-resolution.json ]; then
    bash /repo/scripts/build/ios-qt4/prepare-sdk.sh
fi
if [ "$IOS_SDK_VERSION" = 3.2 ]; then
    mkdir -p /build/compat-headers/sys
    cp /repo/scripts/build/ios-qt4/compat-headers/sys/cdefs.h /build/compat-headers/sys/cdefs.h
    bash /repo/scripts/tests/ios-legacy/ios32-abi.sh
fi
bash /repo/scripts/build/ios-qt4/build-runtime.sh
bash /repo/scripts/build/ios-qt4/build-qt.sh
python3 /repo/scripts/build/ios-qt4/sdk-manifest.py write
