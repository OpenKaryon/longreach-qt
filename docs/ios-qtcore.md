<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Experimental iOS Simulator QtCore controls

Qt5.15.19 and Qt6.8.5 can build a static QtCore and a C++23 command-line
control for x86_64 iOS Simulator with LLVM21.1.8. Both controls passed all
11 checks on iOS17.2 /21C62, using Xcode15.2 /15C500b on macOS13.7.8 x86_64.
This is the first Core milestone. GUI application bundles, Widgets, QML,
platform lifecycle, other modules, ARM64/device deployment, signing and
older runtimes remain to be qualified. Qt4 is a separate legacy port.

## Inputs

Use Docker Linux containers and Python3.10+ for the build coordinator.
Prepare the project's existing `qt5-macos-amd64-llvm21:latest` and
`qt6-macos-amd64-llvm21:latest` images first (`make qt5-macos-amd64` and
`make qt6-macos-amd64`, or reuse matching ready images). The Core recipes
use their Linux host tools, LLVM and cctools; they compile iOS QtCore again
from the pinned sources. Host Qt6 moc must match 6.8.5.

Place the normal pinned Qt source archives in `downloads/`:

| Source | SHA256 |
| --- | --- |
| `qt-everywhere-opensource-src-5.15.19.tar.xz` | `173c2326dae138bbb0d98921e9d911e55c00163d93a6db29f294b5e19ff306ae` |
| `qt-everywhere-src-6.8.5.tar.xz` | `c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9` |

Supply an original **iPhoneSimulator17.2 SDK** from your licensed Xcode15.2
installation. Apple SDKs, Xcode and runtimes are not distributed by this
repository. On that Mac, archive the complete SDK, preserving symlinks:

```sh
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path)
python3 - "$sdk" <<'PY'
from pathlib import Path
import sys, tarfile
with tarfile.open('iphonesim-sdk.tar.xz', 'w:xz') as archive:
    archive.add(Path(sys.argv[1]).resolve(), arcname='iPhoneSimulator.sdk')
PY
shasum -a256 iphonesim-sdk.tar.xz
```

Use the resulting archive and its own digest with the options below.
SDKSettings must report Version17.2 and CanonicalName `iphonesimulator17.2`.
The default local archive name is
`downloads/apple-ios/apple-xcode15.2-iPhoneSimulator17.2-sdk-resolved.tar.xz`,
SHA256 `f07e891fe382bc139d6480b16dc48b85c18d0644da38a43fb4b32e9a20e404c2`.
That digest identifies the archive used for the initial experiment; an
archive repacked on a Mac normally has a different digest.

## Build

Run the two controls sequentially:

```sh
make qt5-ios-simulator-core IOS_CORE_SDK=/path/iphonesim-sdk.tar.xz IOS_CORE_SDK_SHA256=<sha256>
make qt6-ios-simulator-core IOS_CORE_SDK=/path/iphonesim-sdk.tar.xz IOS_CORE_SDK_SHA256=<sha256>
```

`IOS_CORE_JOBS=3` is the default. `IOS_CORE_IMAGE` selects a ready image.
The direct coordinator also accepts `--downloads` and `--output`:

```sh
python scripts/build/ios-qtcore/run.py qt5 --downloads /path/downloads --sdk-archive /path/iphonesim-sdk.tar.xz --sdk-sha256 <sha256>
```

Only `gpl-enabled` is implemented. These experimental targets are listed
separately by `make help`, outside `build-all`; there is no `-examples` phase.
No input is downloaded during the build. Containers have networking disabled
and read-only input binds. A content fingerprint covers image identity, SDK,
source archive, recipe, probe and common patches. The named Docker volume
retains intermediate objects for a repeated identical build. Different inputs
select another volume. Failed containers and logs are retained for diagnosis;
successful containers are removed after export. Builds share the existing
SDK build lock and do not stop other work.

`artifacts/ios-qtcore/<generation>/<fingerprint>/` contains the executable,
`inputs.json` with its digest, Mach-O metadata, compiler identity and logs.
This control recipe does not install a general-purpose Qt SDK. Qt5 uses
its real Linux qmake bootstrap and an explicit Simulator mkspec. Qt6 uses
a CMake iOS toolchain and the matching Linux moc. Both keep real compiler
ABI/configuration probes. Only the common qtbase fixes under `patches/qtN/all`
are applied; desktop-specific patches are excluded.

The linker is LLVM's `ld64.lld` with an explicit Simulator platform and the
original SDK's libc++ headers/libraries. Source deployment defaults are 12.0
for Qt5 and 16.0 for Qt6; execution has been checked only on 17.2. These defaults
do not establish the lowest working OS. The Qt6 console target sets
`qt_no_entrypoint=TRUE`: UIKit's QtGui main wrapper is unnecessary for a
headless `QCoreApplication`.

## Run on a Mac

Install the iOS17.2 runtime with Xcode's normal tools, select/create an x86_64
Simulator, and obtain its UUID from `xcrun simctl list devices available`.
Transfer the executable, `inputs.json` and `scripts/tests/ios-qtcore/` to the
Mac. Python3.9+ can run the native runner:

```sh
python3 run-native.py --device <uuid> --binary ./qt5-ios-core-probe --sha256 <binary-sha256> --expected-version 5.15.19 --output qt5-native.json
python3 run-native.py --device <uuid> --binary ./qt6-ios-core-probe --sha256 <binary-sha256> --expected-version 6.8.5 --output qt6-native.json
```

The runner boots only the selected Simulator, verifies the binary hash, waits
for boot, then uses `simctl spawn`. It saves stdout/stderr and the process
exit code, requiring exactly the 11 named checks and the expected Qt version.
A build success alone is not a native PASS. A fresh output filename preserves
earlier evidence. The runner leaves the Simulator running; shut down your
test device when finished with `xcrun simctl shutdown <uuid>`.

## Native result from clean builds — 2026-12-01 UTC

| Control | Checks | Exit | Native binary SHA256 |
| --- | --- | --- | --- |
| Qt5.15.19, LLVM21.1.8, x86_64 Simulator | 11/11 | 0 | `47eb2d206abc8431fe1a6f6b829b27926de10acf8f59997376e38bf732218d5e` |
| Qt6.8.5, LLVM21.1.8, x86_64 Simulator | 11/11 | 0 | `3e56ccc219b9d39ced3caafc6cbc8b8d6e6be5be4f7f718a5b31a6b763a828dc` |

Checks: runtime version, LLVM21/C++23 language use, Unicode/UTF-8, JSON
round-trip, temporary directory, file write/read, queued signal/slot, timer,
QThread start/join, worker-to-main queued invocation and event loop/watchdog.
The Core libraries use C++17; the consumer uses C++23 and `if consteval`.
This language check and the SDK libc++ do not qualify the entire C++23 library.
