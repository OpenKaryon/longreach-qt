#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
cd /build/qt5-build
make -j"${PARALLEL_JOBS:-3}" sub-src-qmake_all > /build/qt5-generate.log 2>&1 || { tail -n 40 /build/qt5-generate.log; exit 1; }
make -C src -j"${PARALLEL_JOBS:-3}" sub-corelib > /build/qt5-build.log 2>&1 || { tail -n 55 /build/qt5-build.log; exit 1; }
ls -lh lib/libQt5Core.a
