#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
generation=${1:?generation required}
apps=${2:?common app names required}
sdk_version=$(python3 -c 'import json; print(json.load(open("/inputs/build-inputs.json"))["sdk_version"])')
unset CC CXX CFLAGS CXXFLAGS LDFLAGS MACOSX_DEPLOYMENT_TARGET QMAKEFEATURES
python3 /repo/scripts/build/ios-legacy/manifest.py verify "$generation"
python3 - <<'PY'
from pathlib import Path
import hashlib,json
repo=Path('/repo')
roots=[repo/'tests',repo/'scripts/build/ios-qt4',repo/'scripts/run/ios-legacy',repo/'scripts/build/ios-qtcore']
files=sorted({p for root in roots for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.pyo'}})
Path('/apps/source-inputs-sha256.json').write_text(json.dumps({p.relative_to(repo).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files},indent=2)+'\n')
PY
host=()
signing=()
if [ "${IOS_TARGET_PLATFORM:-simulator}" = device ]; then
    signing=(-DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED=NO -DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_REQUIRED=NO)
fi
generator="Unix Makefiles"
if [ "$generation" = qt6 ]; then host=(-DQT_HOST_PATH=/opt/qt6-host-llvm21); generator=Ninja; fi
# Static TLS is a separate immutable component of the same installed kit.
printf 'include(/work/legacy.cmake)\nlist(APPEND CMAKE_FIND_ROOT_PATH /work/tls)\n' > /apps/client.cmake
cmake -S /repo/tests -B /apps/build -G "$generator" \
    -DCMAKE_TOOLCHAIN_FILE=/apps/client.cmake -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH="/work/$generation-sdk" "${host[@]}" "${signing[@]}" \
    -DSMOKE_BUILD_APPS="$apps" -DSMOKE_IOS_RECORD_MAIN_RETURN=ON -DCMAKE_CXX_STANDARD=23 \
    -DQT_NO_SET_DEFAULT_IOS_LAUNCH_SCREEN=ON -DOPENSSL_ROOT_DIR=/work/tls \
    -DQT_FORCE_WARN_APPLE_SDK_AND_XCODE_CHECK=ON \
    -DQT_INTERNAL_APPLE_SDK_VERSION="$sdk_version" \
    -DQT_INTERNAL_XCODE_VERSION="$(if [ "$generation" = qt5 ]; then echo 3.2.6; else echo 4.2.1; fi)" \
    > /apps/configure.log 2>&1 || { tail -n 75 /apps/configure.log; exit 1; }
cmake --build /apps/build --parallel "${PARALLEL_JOBS:-3}" \
    > /apps/build.log 2>&1 || { tail -n 75 /apps/build.log; exit 1; }
python3 - <<'PY'
from pathlib import Path
import hashlib,json
for name,digest in json.loads(Path('/apps/source-inputs-sha256.json').read_text()).items():
    assert hashlib.sha256((Path('/repo')/name).read_bytes()).hexdigest()==digest,name
PY
python3 /repo/scripts/build/ios-legacy/export.py "$generation" "$apps"
python3 /repo/scripts/build/ios-legacy/manifest.py verify "$generation"
