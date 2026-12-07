#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The BuildKit cache mount survives a failed RUN; its export is a separate target.
set -euo pipefail
directory=$1
phase=$2
shift 2
mkdir -p "$directory"
export LONGREACH_QT6_NATIVE_LOG="$directory/qt-sdk-build.log"
# A report-only validation can reuse a previously completed native build layer.
# Carry its complete log/output without claiming a new native compilation.
if [[ "$phase" == validation && ! -f "$directory/native.exit-code" && -f /out/qt-sdk-build.log ]]; then
    cp /out/qt-sdk-build.log "$directory/qt-sdk-build.log"
    cp /out/sdk-native-attempt/native.log "$directory/native.log"
    cp /out/sdk-native-attempt/native.exit-code "$directory/native.exit-code"
    printf 'Native build layer reused; original log copied from that completed layer.\n' >"$directory/native-layer-reused.txt"
fi
set +e
"$@" 2>&1 | tee "$directory/$phase.log"
statuses=("${PIPESTATUS[@]}")
result=${statuses[0]}
if [[ "$result" == 0 && "${statuses[1]}" != 0 ]]; then result=${statuses[1]}; fi
set -e
printf '%s\n' "$result" >"$directory/$phase.exit-code"
if [[ "$phase" == native && "$result" == 0 ]]; then
    mkdir -p /out/sdk-native-attempt
    cp "$directory/native.log" "$directory/native.exit-code" /out/sdk-native-attempt/
fi
exit "$result"
