#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
dir=$(dirname "$(realpath "$0")")
source "$dir/profile.sh"
export SMOKE_REQUIRE_CXX23=1
qt6=OFF
if [[ $H5_PROFILE == win7-x64-mingw13 ]]; then qt6=ON; fi
out=${1:-/out}
mkdir -p "$out"
out=$(realpath "$out")
cd "$out"
bash "$dir/probes/probe.sh" "$SMOKE_QT_PREFIX" "$out"
"$cross-clang++" -std=c++23 -Os -Werror -Wall -Wextra \
    /src/scripts/tests/qt6-llvm-probes/main.cpp -Wl,--fatal-warnings,--Map=cpp23.map -o cpp23.exe
cmake -G Ninja -DH5_QT6="$qt6" -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE="$SMOKE_CMAKE_TOOLCHAIN" \
    -DCMAKE_PREFIX_PATH="$SMOKE_QT_PREFIX;$SMOKE_OPENSSL_PREFIX" "$dir/probes"
ninja -j"${PARALLEL_JOBS:-4}" -v > link.log 2>&1 || { tail -40 link.log; exit 1; }
llvm-readobj --file-headers --coff-tls-directory --coff-imports smoke.exe > smoke.pe
python3 -B "$dir/check-thread.py" smoke.map smoke.pe link.log
python3 -B "$dir/pe/audit_pe.py" --arch "$audit" cpp23.exe smoke.exe widgets.exe boundary.exe
probes=(cpp23.exe probe.exe smoke.exe widgets.exe boundary.exe)
if [[ ${2:-} == --probes-only ]]; then
    python3 -B "$dir/pe/audit_map.py" --json providers.json "${probes[@]}"
    exit 0
fi
# A missing import library can silently turn off a Qt feature at configure time.
if [[ $qt6 == OFF ]]; then
    for feature in DirectWrite ODBC DirectShow; do
        grep -Eq "^[[:space:]]*$feature [ .]+yes$" "$SMOKE_QT_PREFIX/qt-config.summary" || {
            echo "Missing Qt5 feature: $feature" >&2
            exit 1
        }
    done
fi
# Qt 5 rcc otherwise records the configure-time mtime of GraphicalEffectsTab.qml.
# Default to the configure file timestamp in the pinned Qt 5.15.19 source tarball.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1764072754}
cp -a /src/tests /tmp/qt-h5-examples
export SMOKE_LLD_MAP_DIR="$out"
bash /src/scripts/build/tests.sh /tmp/qt-h5-examples "$out/examples"
# Verify the common manifest and also audit auxiliary executables.
apps=("$out"/examples/*.exe)
while IFS= read -r app; do
    case "$app" in ''|\#*) continue ;; esac
    test -s "$out/examples/$app.exe"
done < /src/tests/expected-apps.txt
python3 -B "$dir/pe/audit_pe.py" --arch "$audit" --json "${apps[@]}" > imports.json
if [[ ${H5_OPENSSL_LINKED:-0} == 1 ]]; then
    # Release PE files are stripped. Check plugin metadata and the linked
    # library version here, then require a verified session in the guest.
    for app in qt-selftest network-gui; do
        grep -aFq 'QTlsBackendOpenSSL' "$out/examples/$app.exe"
        grep -aFq 'OpenSSL 3.5.7 ' "$out/examples/$app.exe"
    done
    if grep -Eiq '"(libssl|libcrypto|ssleay|libeay)[^"]*[.]dll"' imports.json; then
        echo "Unexpected external OpenSSL dependency" >&2
        exit 1
    fi
fi
if [[ $qt6 == ON ]]; then
    bash /src/scripts/audit/qt6-win7-audit.sh cpp23.exe probe.exe smoke.exe widgets.exe boundary.exe "${apps[@]}"
fi
python3 -B "$dir/pe/audit_map.py" --map-dir "$out" --json providers.json \
    "${probes[@]}" "${apps[@]}"
# Keep the evidence without shipping hundreds of MiB of text per SDK.
for app in "${apps[@]}"; do
    name=${app##*/}
    gzip -1 "$out/${name%.exe}.map"
done
