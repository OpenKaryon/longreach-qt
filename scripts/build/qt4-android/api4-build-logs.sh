#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Logs live in a BuildKit cache mount, including after a failed native RUN.
api4_phase() (
    set -euo pipefail
    local phase=$1; shift
    if [[ -z "${LONGREACH_QT4_LOG_DIR:-}" ]]; then "$@"; exit; fi
    local helper="${LONGREACH_QT4_LOG_HELPER:-/repo/scripts/build/qt4-android/api4-logs.py}"
    python3 "$helper" begin "$LONGREACH_QT4_LOG_DIR" "$phase" "$@"
    set +e
    "$@" 2>&1 | tee "$LONGREACH_QT4_LOG_DIR/$phase.log"
    statuses=("${PIPESTATUS[@]}")
    set -e
    python3 "$helper" finish "$LONGREACH_QT4_LOG_DIR" "$phase" "${statuses[0]}" "${statuses[1]}"
    if [[ "${statuses[0]}" != 0 ]]; then exit "${statuses[0]}"; fi
    exit "${statuses[1]}"
)

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    set -euo pipefail
    export LONGREACH_QT4_LOG_DIR=$1
    phase=$2; output=$3; shift 3
    helper="${LONGREACH_QT4_LOG_HELPER:-/repo/scripts/build/qt4-android/api4-logs.py}"
    case "$phase" in
        native) ;;
        install) python3 "$helper" copy /out/api4-sdk-native-logs "$LONGREACH_QT4_LOG_DIR" ;;
        *) echo "Unknown API4 attempt stage: $phase" >&2; exit 2 ;;
    esac
    printf 'API4 SDK log attempt: %s (%s)\n' "${LONGREACH_QT4_LOG_DIR##*/}" "$phase"
    api4_phase "$phase" "$@"
    if [[ "$phase" == native ]]; then
        python3 "$helper" collect "$LONGREACH_QT4_LOG_DIR" --native-only >/dev/null
    else
        python3 "$helper" collect "$LONGREACH_QT4_LOG_DIR" >/dev/null
    fi
    python3 "$helper" copy "$LONGREACH_QT4_LOG_DIR" "$output"
fi
