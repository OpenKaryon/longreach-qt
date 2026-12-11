#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Optional RAM workspace; preserve a failed build just as faithfully as a pass.
set -euo pipefail
stage=${1:?sdk or examples required}; shift
case "$stage" in sdk|examples) ;; *) exit 2;; esac
if [ "$stage" = examples ]; then
    echo "${IOS_STATE_SHA256:?state SHA required}  /inputs/build-state.tar.gz" | sha256sum -c -
    tar -xzf /inputs/build-state.tar.gz -C /build
fi
finish() {
    status=$?
    trap - EXIT
    if [ "$stage" = sdk ]; then
        for file in sdk-inputs.json sdk-manifest.json sdk-provider-resolution.json; do
            if [ -f /build/$file ]; then cp /build/$file /state/$file; fi
        done
        # Installed runtime headers/libraries and license copies suffice for
        # clients. The immutable LLVM source is unnecessary in a client stage.
        exclusions=()
        # Preserve the entire compiled LLVM source for new ARM ABI producers.
        # Existing Simulator client archives retain their previous layout.
        if [ "${IOS_TARGET_PLATFORM:-simulator}" = simulator ]; then exclusions+=(--exclude='./llvm-source'); fi
        if tar -C /build "${exclusions[@]}" -czf /state/build-state.tar.gz.partial .; then
            mv /state/build-state.tar.gz.partial /state/build-state.tar.gz
        else
            echo 'Failed to preserve RAM workspace' >&2
            exit 1
        fi
    fi
    printf '%s\n' "$status" > /state/stage-exit.txt
    exit "$status"
}
trap finish EXIT
bash /repo/scripts/build/ios-qt4/$stage.sh "$@"
