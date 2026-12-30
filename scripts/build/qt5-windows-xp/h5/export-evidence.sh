#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
checks=$(realpath "${1:?checks required}")
out=$(realpath "${2:?export destination required}")
test -s /opt/h5/source.json
mkdir -p "$out/h5"
cp /opt/h5/source.json /opt/h5/libraries.json /opt/h5/LICENSE "$out/h5/"
for name in cpp23 probe smoke widgets boundary;do
    cp "$checks/$name.exe" "$checks/$name.map" "$out/h5/"
done
cp "$checks/"*.map.gz "$checks/providers.json" "$out/h5/"
if [[ -f $checks/h5-threads.exe ]];then
    cp "$checks/h5-threads.exe" "$checks/h5-threads.map" "$checks/thread-providers.json" "$out/h5/"
fi
(cd "$out/h5";sha256sum *.exe *.map *.map.gz *.json LICENSE > SHA256SUMS)
