#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if [[ -f /opt/h5-profile ]]; then
    H5_PROFILE=$(cat /opt/h5-profile)
fi
source /recipe/profile.sh
qt6=OFF
if [[ $H5_PROFILE == win7-x64-mingw13 ]]; then qt6=ON; fi
cmake -G Ninja -S "$(dirname "$(realpath "$0")")" -B /tmp/h5-threads \
    -DH5_QT6="$qt6" -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE="$SMOKE_CMAKE_TOOLCHAIN" \
    -DCMAKE_PREFIX_PATH="$SMOKE_QT_PREFIX;$SMOKE_OPENSSL_PREFIX"
cmake --build /tmp/h5-threads --parallel 2
cd /tmp/h5-threads
python3 -B /recipe/pe/audit_pe.py --arch "$audit" h5-threads.exe
python3 -B /recipe/pe/audit_map.py --json thread-providers.json h5-threads.exe
cp h5-threads.exe h5-threads.map thread-providers.json /out/
