#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
if [ "${1:?generation required}" = qt5 ]; then
echo '173c2326dae138bbb0d98921e9d911e55c00163d93a6db29f294b5e19ff306ae  /downloads/qt-everywhere-opensource-src-5.15.19.tar.xz' | sha256sum -c -
fi
echo "${IOS_SDK_SHA256:?SDK digest required}  /inputs/iphonesim-sdk.tar.xz" | sha256sum -c -
mkdir -p /build/qt5-src /build/sdk
if [ "$1" = qt5 ] && [ ! -f /build/qt5-src/configure ]; then
    tar -xJf /downloads/qt-everywhere-opensource-src-5.15.19.tar.xz -C /build/qt5-src --strip-components=2 qt-everywhere-src-5.15.19/qtbase
fi
if [ ! -f /build/sdk/iPhoneSimulator.sdk/SDKSettings.plist ]; then
    tar -xJf /inputs/iphonesim-sdk.tar.xz -C /build/sdk
fi
python3 - <<'PY'
import plistlib
with open('/build/sdk/iPhoneSimulator.sdk/SDKSettings.plist', 'rb') as stream:
    settings = plistlib.load(stream)
assert settings['Version'] == '17.2', settings
assert settings['CanonicalName'] == 'iphonesimulator17.2', settings
PY
