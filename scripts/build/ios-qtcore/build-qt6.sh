#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
cmake --build /build/qt6-build --target Core --parallel "${PARALLEL_JOBS:-3}" > /build/qt6-build.log 2>&1 || { tail -n 50 /build/qt6-build.log; exit 1; }
test -f /build/qt6-build/lib/QtCore.framework/QtCore
/opt/llvm-21/bin/llvm-ar t /build/qt6-build/lib/QtCore.framework/QtCore > /build/qt6-core-archive-members.txt
ls -lh /build/qt6-build/lib/QtCore.framework/QtCore
