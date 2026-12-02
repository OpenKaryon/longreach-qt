#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
unset MACOSX_DEPLOYMENT_TARGET CC CXX CFLAGS CXXFLAGS LDFLAGS
sdk_archive=/inputs/iphonesim-sdk.tar.xz
echo "${IOS_SDK_SHA256:?SDK SHA required}  $sdk_archive" | sha256sum -c -
echo "${IOS_HOST_SHA256:?host providers SHA required}  /inputs/snow-host-inputs.tar.bz2" | sha256sum -c -
test ! -e /build/sdk-original
mkdir -p /build/sdk-original /build/sdk /build/host /build/controls
tar -xJf "$sdk_archive" -C /build/sdk-original
tar -xjf /inputs/snow-host-inputs.tar.bz2 -C /build/host
cp -a /build/sdk-original/. /build/sdk/
python3 - <<'PY'
from pathlib import Path
import hashlib, json, plistlib, shutil
sdk = Path('/build/sdk/iPhoneSimulator4.3.sdk')
report = json.loads(Path('/inputs/snow-host-inputs.json').read_text())
for entry in report['files']:
    path = Path('/build/host') / entry['path'].lstrip('/')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
    destination = sdk / entry['path'].lstrip('/')
    if not destination.exists() and not destination.is_symlink():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
resolved = []
for entry in report['SDK_symlink_providers']:
    path = sdk / entry['sdk_path']
    assert path.is_symlink() and path.readlink().as_posix() == entry['host_path']
    provider = Path('/build/host') / entry['host_path'].lstrip('/')
    path.unlink()
    shutil.copyfile(provider, path)
    resolved.append(dict(entry, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
settings = plistlib.loads((sdk / 'SDKSettings.plist').read_bytes())
assert settings['Version'] == '4.3' and settings['CanonicalName'] == 'iphonesimulator4.3'
Path('/build/sdk-provider-resolution.json').write_text(json.dumps(dict(
    description='Derived link sysroot: original SDK preserved separately; original Snow host providers resolve its external symlinks',
    resolutions=resolved, original_sdk_modified=False), indent=2) + '\n')
PY
cat > /build/controls/tiny.c <<'EOF'
#include <stdio.h>
int main(void) { return puts("Longreach LLVM21 iOS4.3 C control") < 0; }
EOF
cat > /build/controls/tiny.m <<'EOF'
#import <Foundation/Foundation.h>
int main(void) { NSAutoreleasePool *pool = [[NSAutoreleasePool alloc] init]; NSLog(@"Longreach LLVM21 iOS4.3 Objective-C control"); [pool drain]; return 0; }
EOF
sdk=/build/sdk/iPhoneSimulator4.3.sdk
ld=/opt/tiger-toolchain/bin/i386-apple-darwin8-ld
for lang in c m; do
    /opt/llvm-21/bin/clang -target i386-apple-ios4.3-simulator -isysroot "$sdk" -c "/build/controls/tiny.$lang" -o "/build/controls/tiny-$lang.o" > "/build/controls/$lang-compile.log" 2>&1 || { cat "/build/controls/$lang-compile.log"; exit 1; }
    extra=()
    if [ "$lang" = m ]; then extra=(-framework Foundation -lobjc); fi
    "$ld" -arch i386 -ios_simulator_version_min 4.3 -syslibroot "$sdk" -o "/build/controls/tiny-$lang" \
        "$sdk/usr/lib/crt1.o" "/build/controls/tiny-$lang.o" -lSystem "${extra[@]}" \
        > "/build/controls/$lang-link.log" 2>&1 || { cat "/build/controls/$lang-link.log"; exit 1; }
    /opt/llvm-21/bin/llvm-readobj --file-headers --macho-version-min --needed-libs "/build/controls/tiny-$lang" > "/build/controls/$lang-macho.txt"
    printf 'Compiled and linked real LLVM21 Simulator4.3 %s control; native execution pending\n' "$lang"
done
