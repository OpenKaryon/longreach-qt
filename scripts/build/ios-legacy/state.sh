#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Optional RAM workspaces; preserve failed stages as well as successful stages.
set -euo pipefail
stage=${1:?sdk or examples required}; shift
case "$stage" in sdk|examples) ;; *) exit 2;; esac
if [ "$stage" = examples ]; then
    echo "${IOS_BUILD_STATE_SHA256:?build state SHA required}  /inputs/build-state.tar.gz" | sha256sum -c -
    echo "${IOS_WORK_STATE_SHA256:?work state SHA required}  /inputs/work-state.tar.gz" | sha256sum -c -
    tar -xzf /inputs/build-state.tar.gz -C /build
    tar -xzf /inputs/work-state.tar.gz -C /work
fi
finish() {
    status=$?
    trap - EXIT
    if [ "$stage" = sdk ]; then
        for file in sdk-inputs.json sdk-manifest.json sources-prepared.json; do
            if [ -f /work/$file ]; then cp /work/$file /state/$file; fi
        done
        # Installed runtime and copied license notices suffice for clients.
        tar -C /build --exclude='./llvm-source' -czf /state/build-state.tar.gz.partial . || exit 1
        mv /state/build-state.tar.gz.partial /state/build-state.tar.gz
        tar -C /work -czf /state/work-state.tar.gz.partial . || exit 1
        mv /state/work-state.tar.gz.partial /state/work-state.tar.gz
    fi
    printf '%s\n' "$status" > /state/stage-exit.txt
    exit "$status"
}
trap finish EXIT
bash /repo/scripts/build/ios-legacy/$stage.sh "$@"
