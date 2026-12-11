<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Qt5 ARMv7/iOS4.0 unsigned package preparation

A clean selected Qt5 5.15.19 SDK and the same eight common applications now
compile, link and export unsigned ARMv7 bundles against original iPhoneOS4.0.
[Source3e1a336](https://github.com/OpenKaryon/longreach-qt/commit/3e1a33640b16be3d34f4f3cf4e78145cfc5983af)
and its [CI48732350284](https://github.com/OpenKaryon/longreach-qt/actions/runs/48732350284)
passed. Commands are in the [legacy recipes](../ios-legacy-build.md).
The [compact machine-readable record](ios-qt5-arm-preparation-20261211.json)
contains original IDs, executable hashes and independent proof hashes.

| Check | Observed result |
| --- | --- |
| Complete selected SDK | QtBase +23 modules;188 static Qt archives/5609 ARMv7 objects |
| LLVM21 runtime | 78 ARMv7 objects, including real IEEE half conversions |
| Installed target tree | 8263 regular files match the saved SDK manifest |
| Same eight applications | ARMv7, minimum4.0/SDK4.0, device families1/2, no code signature |
| Original-provider availability | All6665 strong imports resolve;0 missing/weak/dynamic-lookup imports |
| Original Apple inputs | 2485 files/66 symlinks unchanged; no Snow host providers |

The first clean attempt stopped at `pthread_threadid_np`, which the original
SDK4 pthread header declares only for Intel. The ARM-only backport obtains the
real kernel thread ID through `thread_info` using the borrowed pthread Mach
port, with Qt's real pthread identity fallback if the flavor is unsupported.
The next attempt reached QML linking and exposed missing half conversions in
original ARM libgcc. The recipe compiles the original pinned LLVM21
compiler-rt implementations; the actual SDK archive is byte-identical to the
independently linked ARMv7 control. Both original failures remain archived.
The early C++23 compiler control now includes real half storage operations.

Three default i386 profiles produce byte-identical compiler/configuration
files. A separate positive SDK5 provider fixture checks the Qt6 Simulator
symlink path without overwriting the selected target profile. These are
functional controls, not new Simulator qualification. Rejection/security
fixtures run in CI only.

Sources were frozen on 9f74b96 plus the candidate group throughout the actual
build. All310 inputs bind to3e1a336:307 match Git blobs literally, and three
unchanged inherited patches have exact reversible mixed-CRLF line maps.
Original raw producer fingerprints are preserved, not replaced with normalized
hashes. Full logs, SDK/app archives and manifests remain outside Git.

This record establishes selected ARMv7/SDK4.0 preparation only. No signing,
installation, target execution, native API/UI/media/hardware, audible output
or physical-device qualification was performed. Other complete Qt5 ARM and
Qt6 device profiles remain open; the accepted CLI options do not qualify them.
