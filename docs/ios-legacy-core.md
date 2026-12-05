<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Legacy iOS: experimental Qt5/Qt6 Core backports

The unchanged shared `scripts/tests/ios-qtcore/core-probe.cpp` has passed
all eleven checks in two i386 headless Simulator-root Core controls:

| Qt | Original Apple runtime/SDK | Compiler | Result |
| --- | --- | --- | --- |
| 5.15.19 | 4.3 / Xcode3.2.6 | LLVM21.1.8 | 11/11, OS exit0 |
| 6.8.5 | 5.0 / Xcode4.2.1 | LLVM21.1.8 | 11/11, OS exit0 |

Both ran on a Snow Leopard10.6.8 host. The collector verified executable and
framework SHA256 values, actual SDK/runtime versions, dyld paths for Foundation,
CoreFoundation and UIKit, the exact check set and natural process disappearance.
Neither run timed out or required termination. Libraries use C++17; the same
consumer uses C++23. This qualifies the named Core control, not the whole C++23
library, Simulator.app GUI, application lifecycle or an iOS device.

The experimental patches are deliberately outside the normal `ios/` series:

- `patches/qt5/ios-legacy-core/01-core-backports.patch`
- `patches/qt6/ios-legacy-core/01-core-backports.patch`

Apply the matching patch to `qtbase` with `git apply -p2` after the project's
common qtbase patches (and existing Qt6 UIKit patches). They retain real ABI and
configuration probes. Old APIs use genuine alternatives: stderr logging,
SystemVersion.plist from the actual Simulator root, CF callbacks, ordinary file
copy, MobileCoreServices UTI, gettimeofday and wall-clock pthread deadlines.
Mach-O declarations retain their Apple ABI. Random data still comes from the
system PRNG; NSUUID conversion uses the actual class when present.

The i386 build needs the existing patched LLVM21 toolchain and static
libc++/libc++abi from [the Qt4 legacy profile](ios-qt4.md), strict cctools linking,
an original Apple SDK and its verified original host-library providers. Qt6 also
needs matching Linux6.8.5 host tools and aligned allocation supplied by that
static libc++abi. Apple SDKs, runtimes and host libraries are not distributed.
The legacy build coordinator is still being integrated; the ordinary Core
Make targets continue to use their existing modern profile.

For native collection, place `run-native-legacy.py`, the executable and its
`inputs.json` in one fresh payload directory. The manifest supplies `qt`,
`binary_sha256`, `probe_binary`, original `sdk_settings` and `sdk_runtime`, and
`expected_native_frameworks` mapping framework-relative paths to original
SHA256 values. On the licensed old Mac, run:

```sh
/usr/bin/python run-native-legacy.py /absolute/path/iPhoneSimulator.sdk
```

The Python2.6-compatible collector keeps each attempt in a new directory and
fails identity, missing checks, wrong framework paths, nonzero exits or timeouts.
Keep its JSON/stdout/stderr locally; they are test artifacts, not source files.

Qt6 permissions were explicitly disabled for this first Core bring-up: old
permission backends remain unfinished. Qt6's subsequent QtGui/Widgets/QML and eight-example qualification is recorded
in [the original iOS5.0 report](ios-qt6-legacy-gui.md). Qt5's subsequent
GUI/example qualification is recorded in [the iOS4.3 report](ios-legacy-examples.md).
Modern-runtime regression, reproducible public coordinator integration,
device/ARM/signing and hardware qualification remain open for the legacy
profiles. No platform-specific example fork was introduced.
