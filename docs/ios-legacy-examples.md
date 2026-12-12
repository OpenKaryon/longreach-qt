<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Experimental Qt5 examples on original iOS4.0/4.3 Simulators

Original SDK/client/runtime identities and coverage limits are bound in the
[compact qualification snapshot](results/ios-qualification-20261207.md).
Historical checkpoints do not qualify the current shared HEAD.

## iOS4.0 research checkpoint — 2026-12-06

A fresh complete selected Qt5 SDK and all eight common C++23 clients passed on
the original i386 Simulator4.0/8A293 from Xcode3.2.3. API: **506/0/103**;
separate rendered QML: **50/0/0**; rendered GL: **4/0/0** (PASS/FAIL/SKIP).
All named statuses match the independent 4.3 baseline. All 23 captured PNGs were
reviewed. Original framework/SpringBoard hashes and loaded paths, matching
PID/main=0, natural termination, a crash observation bounded to 3 seconds and the
negative Qt identity control passed. The old session API still provides no OS
exit status. This qualifies the captured API/GUI paths, not every interaction.

The SDK used fresh runtime/Qt source, object and install trees, with no imported
research SDK state or recipe overrides. The previously source-built patched
Clang 21 was reused; no LLVM IR adapter was used. The coordinator accepts the
original 4.0 SDK through `--sdk-version 4.0 --sdk-archive ... --sdk-sha256 ...`.
See the [public recipes](ios-legacy-build.md) for RAM storage and native paths.

The 4.0 backports cover explicit UUID declarations, independent KVO removal,
original RFC2292 IPv6 receive options, CoreGraphics glyph drawing, actual PNG
copies for old photo selection, available accessibility/CoreLocation APIs,
AVAsset duration and capture-header availability. UIKit uses separate depth
and stencil buffers when packed support is absent, binding/allocating stencil
before attachment. Native QML confirmed 8 stencil bits and a complete FBO.
Separate diagnostic calls exercised KVO registration/copy/move/removal, real
IPv6 destination/hop/interface ancillary data and the production PNG helper.
No additional platform-specific public example was added.

### AVFoundation4.0 loading and playback follow-up

The original separate WAV control failed after 30 seconds in `LoadingMedia`.
Tracing the original Apple API isolated two independent issues. On a valid
one-second PCM WAV, asynchronous `tracks` completes, while requesting both
`tracks` and `duration` never completes within the 20-second observation.
The pre-4.3 backend now loads only `tracks` asynchronously and reads the real
`AVAsset.duration` getter. It does not synthesize duration or successful loading.

The backend follows the current `AVPlayerItem.status` instead of
`AVPlayer.status`, preserves item failure as `InvalidMedia`, rejects obsolete
load completions after replacement/clear, and removes observers before releasing
the old player. It rechecks readiness after initial synchronous KVO delivery.

The independent original AVPlayer error −11800 was an environment failure:
this VM initially had no working audio device. Enabling VMware Ensoniq AudioPCI
and installing the Snow Leopard payload from the
[VMsvga2 Ensoniq1.0.3 package](https://downloads.sourceforge.net/project/vmsvga2/Audio/EnsoniqAudioPCI_v1.0.3_Common_Installer.pkg)
allowed real playback. The VMX backup, exact installed-driver hashes, original
failed controls and independent Apple probes remain local. No driver installer
scripts or host security changes were used.

After rebuilding the AVFoundation plugin from the prior checked clean SDK state,
all eight common C++23 clients were rebuilt through the public coordinator.
Only the installed AVFoundation archive changed; the 39,909-file SDK/provider
manifest was verified before and after the client build. This is a recorded
plugin-only continuation, not a second complete clean SDK build. Final patch
replay produced exactly the compiled Objective-C++ source bytes.

The repeated API **506/0/103**, rendered QML **50/0/0** and GL **4/0/0** results
retained all independent named expectations. All 23 new images were reviewed;
original frameworks/SpringBoard, matching PID/main=0, natural termination,
bounded crash observation and negative Qt identity passed again.
The same `multimedia-lab` has an optional Qt5/Qt6 `--selftest-playback` mode;
its default `--selftest` contract remains unchanged. On original Simulator4.0,
the new mode passed **12/0/0**: actual WAV duration 1000 ms, advancing position
and EndOfMedia, invalid-file rejection/stability, pending clear/replacement,
recovery and destruction of pending players. Qt5 retains its last error until
`play()`; recovery checks new error signals rather than requiring an early reset.
The unchanged SDK4.0/min4.0 binary also passed the same 12/0/0 playback
checks on original runtime4.3/8F192, with original loaded frameworks and
SpringBoard, main/PID, natural termination and bounded crash observation.
This forward-runtime regression does not compile or qualify the SDK4.3-specific
API branch.

This mode requires a working media backend and audio output. PCM samples are
silence: neither audible sound nor physical audio hardware is qualified.

The Simulator 4.0 SDK genuinely omits capture headers; its recipe builds the
available player backend and does not fabricate capture declarations. Device
ARM/signing, camera/sensors/connectivity/audio hardware, earlier floors and
full lifecycle coverage remain unqualified. Full artifacts stay outside Git.

## Clean recipe qualification — 2026-12-05

A fresh complete selected Qt5 SDK and all eight common clients repeated API 506/0/103, QML 50/0/0, GL 4/0/0, negative identity, original Apple runtime identities and eight ordinary GUI scenes on Simulator4.3. The final fixes are included.
See the [clean SDK/client recipes and scope](ios-legacy-build.md).
Earlier checkpoints below refer to their original binaries and retain their
coverage limits. This does not qualify device ARM/signing, hardware, earlier
research floors or full lifecycle behavior.

All eight shared test applications have run with Qt5.15.19 / LLVM21.1.8 on
an original i386 iOS4.3 Simulator, hosted by Snow Leopard10.6.8 / Xcode3.2.6.
The final native API run is **506 PASS / 0 FAIL / 103 SKIP**. A separate
14-page rendered QML gallery is **50 / 0 / 0**. A separate rendered GL
gallery is **4 / 0 / 0**: Bars, Scatter, return to Bars and Qt3D. All 609
named API checks and the required artifact hashes were verified. Each selftest records main=0,
matching PID and natural process disappearance without collector termination.
Apple's old session API does not expose the application OS exit code.

The applications remain the same shared examples. The common TableView layout
keeps two rows visible on short portrait screens. Shared native entry glue
accepts explicit per-launch result/artifact/temp paths because old Simulator
sessions can reuse a previous environment. Its optional
`--longreach-return-grace-ms=1000` lets very short selftests remain alive long
enough for the Simulator launch notification. The default is zero; the grace
neither changes assertions nor converts failures. Values must be in 0..5000.

## Patch order and provenance

These experimental series are outside the ordinary modern iOS profiles.
The [public legacy coordinator](ios-legacy-build.md) now applies these series
and builds the installed SDK and common clients in separate stages. The
earlier manual recipe below describes the original 4.3 checkpoint.

1. Prepare the real original SDK and the patched LLVM21/static C++ runtime as
   described in [the Qt4 profile](ios-qt4.md). Keep original SDK/providers immutable.
2. Apply the project's common Qt5 qtbase patches, then
   `patches/qt5/ios-legacy-core/*.patch` in filename order, then
   `patches/qt5/ios-legacy-gui/*.patch` in filename order. These patches use
   `qtbase/` paths: use `git apply -p2` from the qtbase source directory.
3. Extract the selected modules from the pinned Qt5.15.19 source archive and
   apply the existing common module patches. Reuse the exact existing
   `patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch` and
   `patches/qt5/macos-llvm/01-qtscript-use-ceil-helper.patch` for their modules.
   Apply `patches/qt5/ios-legacy-modules/*.patch` from the extracted archive root.
4. Configure the genuine i386-apple-ios4.3-simulator target with its pre-LC_MAIN
   CRT, static C++17 libraries and C++23 applications. The mkspec must supply the
   real SDK/deployment/architecture and per-i386 SIMD flags; the modern profile
   and its x86_64/SDK17.2 defaults are not interchangeable with this experiment.

The early AVFoundation implementation comes from official qt/qtmultimedia
v5.2.0, Git tree `ea9f9788d502d4a4307a464d87a00be198df09ad`.
The patch retains original copyright/license files and a per-file upstream
Git-blob/SHA256 manifest. The legacy backend is selected only for iOS SDK<6;
the modern backend source is retained. It uses real AVPlayerLayer widgets and
CPU CVPixelBuffer camera frames. Missing MIME enumeration means unknown support,
not a fabricated codec list. The legacy iOS backend does not advertise an
unimplemented VideoSurface capability. Capture callbacks are detached and the
serial callback queue is drained before C++ destruction. Empty audio/video
lists are handled without first-element access.

The final consolidated GUI patches replayed exactly across 40 files, and module
patches across 80 files including 54 added upstream legacy files. Resulting
source bytes matched the incrementally built source. This is patch replay
verification, not a clean rebuild of the entire final GUI SDK.

Final source review then fixed a stray `>` in the SDK>=8 Objective-C callback
signature and replaced StoreKit's newer `firstObject` message with the guarded
legacy `objectAtIndex:0` equivalent. The callback declaration passed an isolated
Clang syntax check, with the original typo failing its negative control. These
two source edits are recorded separately from the native payload: the callback
branch is excluded on SDK4.3 and StoreKit purchases were not exercised.

## Scope and remaining work

4.3 is the earliest runtime qualified on this available stand; an earlier iOS
or the absolute support minimum does not follow from this result.

- Ordinary GUI paths include Widgets, CJK/native keyboard input, QML TableView
  editing and local TCP echo. Charts rendered on the actual old software driver.
- Shaped-window native composition now preserves alpha. DataVisualization Bars
  and Scatter render real coloured geometry; its compact axis-label legibility
  is outside the numerical frame check. Q3DSurface remains unavailable because
  the actual ES2 driver reports zero vertex texture units.
- Qt3D's ES2 material techniques render the five-mesh catalogue and text. The
  torus uses Phong below ES3 because PBR has no ES2 technique. The patches fix
  offscreen-helper initialization/cleanup, unspecified framebuffer channel bits,
  the private ES2 text atlas and shaders without standard derivatives.
  Legacy UIKit render workers explicitly publish Core Animation transactions
  after present. Ordinary opening, camera drag and tab return were checked
  separately from framebuffer capture: capture alone missed the white view.
- Static OpenSSL3.5.7 is qualified for a verified local TLS1.3 exchange using
  TLS_AES_256_GCM_SHA384 and an explicit fixture CA, with VerifyPeer and hostname
  verification. System/public CA discovery and production TLS distribution are
  not qualified. The common Qt5/Qt6 leaf fixture expires on 2028-11-01 and must
  be rotated before then. CI enforces a 180 day rotation margin; see the
  [fixture maintenance procedure](tls-loopback-fixture.md). Qt4 material is unchanged.
- Speech has no native AVSpeechSynthesizer engine before iOS7; CoreBluetooth is
  absent in SDK4.3 and CoreMotion magnetic-field APIs start with iOS5. No physical
  sensor, camera, Bluetooth/NFC/GPS, audible sound or device/signing claim is made.
- Upstream Qt5 UIKit has no PrintSupport. The temporary-volume StorageInfo query
  returned unavailable data and remains an explicit named skip.
- Final clean GUI rebuild, a reproducible public coordinator, modern Qt5/Qt6 and
  Android regressions, complete lifecycle/dialog/gesture coverage and ARM/device
  qualification remain open. No source-specific iOS example fork was added.

The legacy collector uses a short, owned 0700 temporary directory so Darwin's
AF_UNIX path limit does not turn local-socket or RemoteObjects checks into skips.
It records fresh matching-PID crash reports during a bounded three-second window.
Original failed runs, including the capture/ordinary-window discrepancy, remain
in the local evidence archive; they are not converted into successful results.

For the pinned TLS archives and genuine i386 compiler, use
`scripts/build/ios-qtcore/build-legacy-tls.sh` (see its usage). It verifies the
OpenSSL/LLVM archive hashes, keeps threading and OS entropy, builds static
libraries and compiler-rt generic atomics with a matching i686 CPU baseline,
and records installed-library hashes. Configure Qt with `-openssl-linked`
and link `ssl`, `crypto` and `longreach-atomic`; keep the original SDK immutable.
The [public SDK/client coordinator](ios-legacy-build.md) now records the full
selected GUI/module build and separate client/native qualification.

Screenshots, SDKs, binaries, full logs and native JSON are local artifacts, not
repository content. Keep only source/patches and compact coverage summaries in Git.

For the separate Qt6/original SDK5.0 experiment, see
[Qt6 legacy GUI and the same eight common examples](ios-qt6-legacy-gui.md).

The [clean Qt5/iOS4.0 checkpoint](results/ios-qt5-ios40-clean-20261207.md)
now confirms a complete final SDK build, eight new shared apps and native
API 507/0/103, QML 50/0/0, GL 4/0/0 and WAV 12/0/0 with exact producer bindings.

The [separate clean Qt5/SDK4.3 branch](results/ios-qt5-ios43-clean-20261207.md)
now passes API 507/0/103, QML 50/0/0, GL 4/0/0 and WAV 12/0/0 with new SDK/client
identities; this is distinct from forwarding the SDK4.0 binary to runtime4.3.
