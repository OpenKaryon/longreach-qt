#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
export IOS_SDK_VERSION=${IOS_SDK_VERSION:-4.3}
python3 /repo/scripts/build/ios-qt4/sdk-manifest.py verify
LONGREACH_QT4_PREFIX=/build/qt4-complete python3 /repo/scripts/build/ios-qt4/build-apps.py /apps/build "$@"
python3 /repo/scripts/build/ios-qt4/export.py
python3 /repo/scripts/build/ios-qt4/sdk-manifest.py verify
