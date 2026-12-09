<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Experimental Qt6 examples on the original iOS5.0 Simulator

Original SDK/client/runtime identities and coverage limits are bound in the
[compact qualification snapshot](results/ios-qualification-20261207.md).
Historical checkpoints do not qualify the current shared HEAD.

## Clean recipe qualification — 2026-12-05

A fresh complete selected Qt6 SDK and all eight common clients repeated API 499/0/86, QML 50/0/0, GL 4/0/0, negative identity, original Apple runtime identities and eight ordinary GUI scenes on Simulator5.0.
See the [clean SDK/client recipes and scope](ios-legacy-build.md).
Earlier checkpoints below refer to their original binaries and retain their
coverage limits. This does not qualify device ARM/signing, hardware, earlier
research floors or full lifecycle behavior.

Qt6.8.5 / LLVM21.1.8 / i386 runs the same eight common test applications on
the original iOS5.0 Simulator. The host is Snow Leopard10.6.8 with Xcode3.2.6's
installed session framework, selecting an original Xcode4.2.1 SDK5 root.
The runtime is verified by SDKSettings/SystemVersion, original framework hashes,
loaded Foundation/CoreFoundation/UIKit/OpenGLES paths and the actual SDK5
SpringBoard executable and process. The host framework stores application data
under a directory labelled 4.3; that label is recorded separately from runtime5.0.

The final API matrix is **499 PASS / 0 FAIL / 86 SKIP**, across **585 named
checks**. Separate real rendered checks are **QML 50/0/0** on fourteen pages and
**GL 4/0/0** for Bars, Scatter, return to Bars and Qt3D. A fresh main=0 receipt,
matching PID, natural process disappearance and required artifact hashes are
required. The private Apple session API does not expose application OS exit
status; matching new crash reports are observed for a bounded three seconds.

## Patch order and build scope

These are experimental series outside the ordinary modern iOS build profiles.
The complete public legacy GUI/modules coordinator remains separate work.

1. Use the pinned Qt6.8.5 archive, SHA256
   `c0537548bb3871cbb3cac85fb55813430d45ac4d5d4daa64bdf41f3c2ae65ff9`.
   Apply the existing common `patches/qt6/all/` and `patches/qt6/ios/` series,
   then `patches/qt6/ios-legacy-core/`, then `patches/qt6/ios-legacy-gui/`.
   The qtbase patches use `qtbase/` paths: use `git apply -p2` from qtbase.
2. Extract the selected modules from the same archive, apply their common
   patches, then `patches/qt6/ios-legacy-modules/` in filename order from the
   extracted archive root. The kit contains Svg, ShaderTools, Declarative,
   Core5Compat, Scxml, Positioning, Multimedia, Speech, Location, WebSockets,
   WebChannel, Connectivity, Sensors, RemoteObjects, NetworkAuth, Qt3D, Charts
   and DataVisualization. A common patch for an unbuilt module does not add it.
3. Use a genuine `i386-apple-ios5.0-simulator` compiler/link profile with the
   original pre-LC_MAIN CRT, original SDK providers and the patched static
   LLVM21 C++ runtime. Libraries use C++17; shared applications use C++23.
   Selected C++14/17/20/23 checks pass; this is not full standard-library coverage.
4. Configure Gui/Widgets/Network/Sql/Testlib and GLES2, disable Metal and Qt's
   newer permissions subsystem for this kit, and use static linked OpenSSL.
   Original and derived SDKs remain immutable. Internal SDK/version metadata
   does not substitute newer headers or framework implementations.
5. Set `SMOKE_IOS_RECORD_MAIN_RETURN=ON` for the shared CMake applications.
   The default is OFF. It reuses the existing common application entry helper,
   renames the original main symbol and records its real return. Before iOS6,
   crt1 enters QPA's main, UIKit then calls qMain; no modern `-e` override is used.

The five consolidated patches replay exactly across 100 source files, including
44 qtbase and 56 module files, from the pinned archive plus existing public
patches. Each changed file matches its build-source SHA256. The eight applications
are built fresh. This does not claim a clean rebuild of the entire final SDK.

## Backports and native fixes

- UIKit uses pre-Scene windows, original bounds/orientation/frame timing and
  older text/input/accessibility/clipboard APIs, with Qt fallback dialogs where
  native helpers are absent. SDK guards retain other platforms' existing paths.
- CoreText uses actual old native fonts/cascades and DeviceRGB where required;
  application fonts use real CGFont data. Shared text/CJK render checks and compact
  shared layouts are shown in the local report.
- Metal links and native texture paths are conditional. Raster and video paths
  retain actual GLES/CPU upload. EAGL reports allocated channel sizes, and old
  render workers publish their Core Animation transactions after present.
- Qt3D uses its genuine ES2 techniques, a private RGBA glyph atlas and a
  distance-field fallback without derivatives. Qt6's actual feature macro is
  used. DataVisualization retains runtime index-extension checks, with short
  indices or expanded vertices when uint indices are absent.
- Old AVFoundation uses actual native camera/audio APIs. Logical FlashOff or
  TorchOff defaults do not call a native setter that the device rejects. Device
  format lists stay unknown when no enumeration API exists. Finite seekable
  QIODevice input can use an owned file; live/sequential input is unsupported by
  that legacy path. Decoded video uses native image generation and CPU frames;
  frame rate, encoding, capture and advanced subtitles are not qualified here.
- CoreAudio route/delegate notifications post through a stable process-lifetime
  context. Teardown serializes with in-flight posting and invalidates the target;
  queued QObject deliveries cannot outlive the manager. CoreBluetooth's old
  asynchronous retrieval is serialized, checks its returned UUID and ignores
  cancellation or obsolete target requests. No hardware functionality is claimed.
- Native TTS requires iOS7; the mock engine is restricted to test builds.
  Missing CoreNFC and pre-iOS8 pressure APIs retain genuine unavailable behavior.
  Old positioning/Bluetooth use their native authorization/state APIs rather than
  fabricating Qt permission grants.

## Collection, visual inspection and limits

The common legacy collector accepts an optional `simulator_profile`; its default
remains SDK4.3. SDK5 profiles require original framework/SpringBoard hashes.
`expected_checks` optionally pins every named status in addition to counts.
The wrong expected Qt identity must fail even when the real app returns zero.
The previously qualified Qt5 network app is also checked with the default4.3
collector profile; it is a focused helper regression, not another full Qt5 run.

Ordinary windows are inspected separately from renderer PNGs. The same shared
GL application accepts `--gallery-tab=charts|datavis|qt3d` for ordinary scenes,
without a capture node. Its existing `--gallery-selftest` accepts an optional
`--gallery-inspect-ms=0..60000` to pause on rendered scenes. Defaults preserve
the existing gallery behavior and four assertions; no iOS-specific example is added.

The common QML StackView toolbar distributes available width among Push A,
Push B and Pop, keeping all three buttons visible on a 320-pixel window. The
full API/render/ordinary-screen sequence was repeated after this shared fix.

Static OpenSSL3.5.7 is qualified only for the existing verified loopback exchange
with an explicit fixture CA, peer/hostname checks and TLS1.3. System/public CA
discovery and production distribution are not qualified. The common Qt5/Qt6 leaf
fixture expires on 2028-11-01 and must be rotated before then.

5.0 is the earliest Qt6 runtime tested on this stand, not proof of an absolute
minimum. Metal, PBR and Surface on a driver without vertex texture fetch remain
unavailable. ARM/device/signing, physical sensors/camera/Bluetooth/NFC/GPS,
audible sound, media performance, full lifecycle/gestures/dialogs, the public
coordinator, full clean SDK rebuild and modern regressions remain open.
Android environment and coverage limits remain unchanged.

Screenshots, SDKs, binaries, full logs, source-replay manifests and original
failed runs belong in the local artifact archive. Git contains only source,
patches and compact summaries.

The [clean Qt6/iOS5.0 checkpoint](results/ios-qt6-ios50-clean-20261207.md)
now binds a fresh complete selected SDK and eight current common apps to
native API 500/0/86, QML 50/0/0 and GL 4/0/0. Available audio output PASS and
absent input SKIP are separate; this is not a Qt6 WAV playback qualification.

## ARM preparation and the shared yield header

The legacy GUI series preserves common patch29's directly callable ARM yield
builtin. Its former reversal selected the undeclared ACLE `__yield` library
builtin under LLVM21; an Intel Simulator build did not expose that ARM issue.
The iOS compiler recipe now requests X86, ARM and AArch64 and checks all three
backends. The target set participates in its compiler cache key; retained
Intel/AArch64-only toolchains are not relabelled as ARM-capable builds.

With caller-provisioned original Apple SDK and matching Qt/libc++ headers,
`scripts/tests/ios-qt6-yield.py` extracts the pinned Qt6.8.5 header, applies the
public common/iOS/core/GUI series in recipe order and compiles C++23 target
objects. `--expect-pristine-yield-error` enables the ARM control. For example:

```sh
python3 scripts/tests/ios-qt6-yield.py \
  --qt-archive /downloads/qt-everywhere-src-6.8.5.tar.xz \
  --cxx /opt/llvm-21/bin/clang++ --frameworks /build/qt6-sdk/lib \
  --sdk /inputs/iPhoneOS5.0.sdk --libcxx /opt/llvm-runtime-21/include/c++/v1 \
  --target armv7-apple-ios5.0 --expect-pristine-yield-error --output /out/yield-armv7
```

The local LLVM21 C++23 composition control rejects the pristine ARMv7/SDK5
and arm64/SDK17 headers at undeclared `__yield` and accepts the composed
headers. i386/SDK5 and x86_64/SDK17 Simulator controls compile both variants.

This header/target check does not link Qt or qualify a full ARM SDK, device
deployment floor, signature or runtime. Apple inputs are supplied locally;
the ordinary public CI does not contain those SDKs. Full device-library and
application cross-build/link/package preparation remains a separate gate.
