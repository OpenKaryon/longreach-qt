#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The cache survives failed RUNs; successful layers carry their own phase logs.
set -euo pipefail
directory=$1
phase=$2
output=$3
shift 3
case "$phase" in
    base) inherited=() ;;
    modules) inherited=(base) ;;
    validation) inherited=(base modules) ;;
    *) echo "Unknown Qt5 SDK phase: $phase" >&2; exit 2 ;;
esac
mkdir -p "$directory" "$output/qt5-sdk-native-attempt"
for previous in "${inherited[@]}"; do
    if [[ ! -f "$directory/$previous.log" ]]; then
        cp "$output/qt5-sdk-native-attempt/$previous.log" "$directory/$previous.log"
        cp "$output/qt5-sdk-native-attempt/$previous.exit-code" "$directory/$previous.exit-code"
        printf '%s layer reused; original log retained.\n' "$previous" >>"$directory/reused-phases.txt"
    fi
    test "$(cat "$directory/$previous.exit-code")" = 0
done
combine_native_logs() {
    local logs=()
    for name in base modules; do
        if [[ -f "$directory/$name.log" ]]; then logs+=("$directory/$name.log"); fi
    done
    if [[ ${#logs[@]} -gt 0 ]]; then cat "${logs[@]}" >"$directory/qt-sdk-build.log"; fi
}
if [[ "$phase" == validation ]]; then
    combine_native_logs
    cp "$directory/qt-sdk-build.log" "$output/qt-sdk-build.log"
fi
set +e
"$@" 2>&1 | tee "$directory/$phase.log"
statuses=("${PIPESTATUS[@]}")
result=${statuses[0]}
if [[ "$result" == 0 && "${statuses[1]}" != 0 ]]; then result=${statuses[1]}; fi
set -e
printf '%s\n' "$result" >"$directory/$phase.exit-code"
combine_native_logs
if [[ "$phase" != validation && "$result" == 0 ]]; then
    cp "$directory/$phase.log" "$directory/$phase.exit-code" "$output/qt5-sdk-native-attempt/"
    cp "$directory/qt-sdk-build.log" "$output/qt-sdk-build.log"
fi
exit "$result"
