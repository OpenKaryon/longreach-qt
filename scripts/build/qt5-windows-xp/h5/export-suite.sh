#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
out=$(realpath "${1:?export destination required}")
# Build and audit with the same compiler, sysroot and CRT installed in the SDK.
bash /recipe/check.sh /tmp/h5-checks
cp /tmp/h5-checks/examples/*.exe "$out/"
bash /recipe/export-evidence.sh /tmp/h5-checks "$out"
