#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
source /recipe/profile.sh
cp /recipe/01-private-stat.patch /tmp/h5.patch
if [[ $arch == amd64 ]]; then
    cat /recipe/02-tiff-amd64.patch >> /tmp/h5.patch
fi
export XP_CROSS=$cross XP_OPENSSL_LIBDIR=$libdir XP_H5_PATCH=/tmp/h5.patch
bash /src/build-qt.sh
