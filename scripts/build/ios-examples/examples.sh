#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
generation=${1:?generation required}
apps=${2:?semicolon-separated apps required}
case "$generation" in
    qt5) toolchain=/build/ios12.cmake; generator='Unix Makefiles'; host_args=() ;;
    qt6) toolchain=/build/ios16.cmake; generator=Ninja; host_args=(-DQT_HOST_PATH=/opt/qt6-host-llvm21) ;;
    *) exit 2 ;;
esac
python3 - <<'PY'
import json, os
with open('/build/sdk-inputs.json') as stream:
    assert json.load(stream)['fingerprint'] == os.environ['IOS_SDK_FINGERPRINT']
PY
python3 /repo/scripts/build/ios-examples/sdk-manifest.py verify "$generation"
cmake -S /repo/tests -B /apps/build -G "$generator" \
    -DCMAKE_TOOLCHAIN_FILE="$toolchain" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH="/build/$generation-sdk" \
    "${host_args[@]}" -DSMOKE_BUILD_APPS="$apps" \
    -DCMAKE_CXX_STANDARD=23 -DQT_NO_SET_DEFAULT_IOS_LAUNCH_SCREEN=ON \
    > /apps/configure.log 2>&1 || { tail -n 65 /apps/configure.log; exit 1; }
cmake --build /apps/build --parallel "${PARALLEL_JOBS:-3}" \
    > /apps/build.log 2>&1 || { tail -n 65 /apps/build.log; exit 1; }
export_dir=/apps/export/${IOS_EXPORT_ID:?export ID required}
mkdir -p "$export_dir"
python3 /repo/scripts/build/ios-examples/export-apps.py "$generation" "$apps" "$export_dir"
tar -C "$export_dir" -cf "/apps/examples-$IOS_EXPORT_ID.tar" .

python3 /repo/scripts/build/ios-examples/sdk-manifest.py verify "$generation"
