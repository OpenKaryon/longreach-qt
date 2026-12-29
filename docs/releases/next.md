# Next Longreach Qt release (unreleased)

The published [v0.3.0](0.3.0.md) source pre-release and the measurements
below are historical references. The next version has not been selected.

## Qualification matrix

The [41-profile matrix](matrix.csv) tracks the new build. All profiles start at
**NOT RUN**. A row is a target configuration. The evidence link must preserve
the individual runs for each guest, including failures and earlier attempts.

| Family | Profiles | Required evidence |
| --- | ---: | --- |
| [Desktop](../platforms.md) | 21 | SDK, binary audit, eight common applications and separate strict C++23 check on the floor and a current OS where available |
| [Android](../android-build.md) | 12 | Installed SDK, ABI and APK audit, complete ABI-specific suite including resident diagnostics on API4 |
| iOS Simulator | 5 | SDK and provider audit, eight application bundles, installed identity, API, separate rendering and lifecycle evidence |
| iOS device preparation | 3 | Unsigned ARMv7 bundles and original-provider audits only |

Use `python3 scripts/build/release_matrix.py` to check both CSV files against
the desktop and Android inventories and selected iOS routes. The optional
`--blank` and `--blank-android-packages` options print fresh templates
to stdout. This checks structure only.
`build-all.py --list` lists the 33 desktop and Android targets. Android
requires a Windows host. Use the [parallel release scheduler](parallel.md)
to include all eight iOS profiles and their toolchains. Preview the 41
profiles offline with `python -B scripts/build/build-all.py --plan`.

### Recording results

- `build`, `audit`, `runtime` and `current_os` are independent. Runtime
  means the named OS or Simulator checkpoint. Keep absent runs at
  `NOT RUN`. Explain each failure or limitation under `exceptions`.
- Record the full clean Git SHA, immutable SDK image ID including
  `sha256:`, suite SHA256, exact guest and evidence path relative to
  this document. For iOS record the toolchain image ID and include
  the installed SDK manifest digest and Apple input hashes in the report.
  A mutable image tag in `route` identifies the recipe only.
- Record application pass/fail and check pass/fail/skip counts separately
  for the checkpoint. The linked report must distinguish extra cases,
  current-system results and unavailable checks. Keep a separate C++23
  verdict for each run. For full coverage use `8/0` for the applications
  (resident cases on API4), and `25/25` for strict C++23. Record extra
  cases separately. An unavailable mobile C++23 probe requires `NOT RUN`
  and an explicit exception. A strict pass requires every named check exactly
  once, with no failures or skips. Never infer it from an application pass.
- Downloaded sources, binary link maps, captures and verbose logs stay
  local. Link the compact record under `docs/results/`. A build receipt
  alone does not establish runtime coverage.

### Desktop

The previous [migration runs](0.3.0-migration.md#validation-complete)
predate the latest TLS, Qt3D and XInput changes. The four Qt5/Qt6
Windows and macOS ARM64 rows are build and audit only until runtime
evidence exists. Identify QEMU user-mode Linux tests and their host
kernel explicitly. Keep unavailable hardware graphics and OS-specific
omissions visible.

### iOS

Select [Qt4](../ios-qt4.md) 3.2 and [Qt5/Qt6](../ios-legacy-build.md)
4.0/5.0 explicitly for the i386 Simulators. These lower checkpoints
replace separate 4.3 qualification rows. Earlier 4.3 runs remain in
[the historical results](../results/ios-qualification-20261207.json).
Qt6 Simulator 5.0 still needs the 4.3 compilation input.
Use [modern Simulator](../ios-examples.md) 17.2 x86_64 with legacy
backports enabled for Qt5 and Qt6. A Simulator SDK version and an
application's deployment target are separate fields.

The other three rows cover unsigned device SDK and package preparation
only. Earlier [Qt4 3.2](../results/ios-qt4-arm-preparation-20261211.md),
[Qt5 4.0](../results/ios-qt5-arm-preparation-20261211.md) and
[Qt6 5.0](../results/ios-qt6-arm-preparation-20261211.md) records retain
their original scope. Keep ARMv7 runtime columns at `NOT RUN`.

## Android release matrix

The [matrix](matrix.csv) records the minimum and target APIs separately.
The local debug APKs use v1 signatures. The recipes set
`targetSdkVersion` equal to `minSdkVersion` (4, 10 or 21). Keep API4
`armeabi` mandatory for all eight resident diagnostics. It has no
natural process-exit requirement. The other Qt4 profiles also use
resident JNI. Qt5 and Qt6 require natural application exit.

### Current Android

Keep the result of the ordinary target 21 installation in the base row,
including the exact error on refusal. Do not count a target 24 launch or
an installation override as a target 21 pass.

The [additional package index](android-packages.csv) tracks six more
sets with minimum 21 and target 24, built from the same examples. For
each ABI the Qt4, Qt5 and Qt6 sets contain 12, 9 and 8 APKs respectively.
They share the recipe revision and SDK image ID of their base profiles.
Follow the [paired packaging and comparison steps](../android-build.md#two-packages-from-one-build).
Record the SHA-256 of `apk-pair.json`, the target 24 API 21 control
`final-results.json` and, on x86_64 only, `api35.json`. Preserve the
renderer, boot identity, install errors, named changes and diagnostics
in the linked evidence. A successful comparison covers only these APKs.
Leave the ARM64 API 35 column at **NOT RUN**.

The release rows remain **NOT RUN** until a release candidate has its
own evidence. In the December 27 diagnostic run Android 15 rejected all
26 unmodified target 21 APKs with `INSTALL_FAILED_DEPRECATED_SDK_VERSION`.
The [separate target 24 packaging mode](../android-build.md) retained
min SDK 21 and byte-identical native libraries. All 26 installed normally
and ran across several sessions on API 35 x86_64. The older-target warning
remained. This does not qualify the default packages or Play distribution.
Check `apk_sdk.target_sdk` against the matrix before recording a result.
Older API21 reports could set `qualification` based on launch options alone.
Use the archived APK hashes and aapt output to identify their actual target.

On API 35 with target 24 packages, Qt4 Painting Lab passed 17/17 with
the updated font fallback list. Both Qt5 and Qt6 QML galleries passed
50/50 with host graphics. The Qt6 gallery also passed on SwiftShader
after the GLES changes. With Vulkan disabled on the host GPU, all 11
Qt6 scenarios exited successfully. The 634 passes and 54 skips matched
the previous full run by name. Multimedia Lab still skipped speech
synthesis. The earlier GLES error during video output creation did not
recur. Both the QtGui build and emulator settings changed, so this run
cannot establish the cause of the earlier emulator crashes.

On API 21, the diagnostic ARMv7 and ARM64 Qt6 builds each completed
11 scenarios, including 50/50 QML rendering checks. On x86_64 the
single-core control passed. System commands still crashed intermittently
in the two-core configuration, including in runs without Qt.

### Historical emulator results from December 14–16

These are earlier SDK ID prefixes and UTC completion dates. Cases include
extra compiler and GUI profiles. None qualifies the next build.

| Qt | ABI | API | SDK SHA256 | Date (UTC) | Cases | Pass / fail / skip | Scope |
|---|---|---:|---|---|---:|---:|---|
| 4 | `x86_64` | 21 | `63234759edf1` | 2026-12-14 | 12 | 388 / 0 / 137 | Pass, resident JNI |
| 5 | `x86` | 10 | `7248ebe146e7` | 2026-12-16 | 14 | 655 / 0 / 95 | Pass, classic emulator |
| 5 | `armeabi-v7a` | 10 | `0e9fa3796a85` | 2026-12-16 | 13 | 649 / 0 / 98 | Pass |
| 5 | `x86_64` | 21 | `960fb55ba7f0` | 2026-12-16 | 13 | 671 / 0 / 89 | Pass, AM32 |
| 6 | `x86_64` | 21 | `79f5b82bf4e1` | 2026-12-15 | 11 | 635 / 0 / 53 | Pass, AM32 |

Qt4 uses resident JNI with explicit cleanup. Qt5 and Qt6 require natural
application exits. AM32 uses an x86 Activity Manager helper to launch
x86_64 applications. Default AM64 remains unverified.

Qt5 used the same sound effect lifetime fix across all three builds.
The x86 suite used the corrected classic emulator for atomic COW. Its
[separate WAV test](../targets/qt5-android-gingerbread.md#wav-cancellation-and-teardown)
ran on the stock x86 emulator. All 20 processes cleared a pending load,
played a second silent sample and exited without an ignored OpenSL ES
engine destruction. This diagnostic is outside the profile totals.
Audible output and physical devices remain unverified.

### Earlier emulator measurements

These earlier measurements preserve the last recorded coverage for older
images. They cannot qualify a newer SDK for release.

| Qt | ABI | API | SDK SHA256 | Date (UTC) | Cases | Pass / fail / skip | Scope |
|---|---|---:|---|---|---:|---:|---|
| 4 | `arm64-v8a` | 21 | `d3ed268c36d7` | 2026-11-28 | 12 | 383 / 0 / 138 | Earlier Qt4 inputs |
| 4 | `armeabi` | 4 | `43b0b06e8532` | 2026-11-28 | 8 | 185 / 0 / 124 | Resident diagnostics only |
| 4 | `x86` | 10 | `6634cc1782d2` | 2026-11-28 | 12 | 383 / 0 / 138 | Earlier Qt4 inputs |
| 5 | `arm64-v8a` | 21 | `f25be055bb4f` | 2026-11-28 | 13 | 618 / 0 / 91 | Before the WAV fix |
| 5 | `armeabi-v7a` | 10 | `d52d2576e821` | 2026-12-15 | 13 | 649 / 0 / 98 | Before the WAV fix |
| 5 | `x86_64` | 21 | `9f3a8653298e` | 2026-12-14 | 13 | 671 / 0 / 89 | AM32, before the WAV fix |
| 5 | `x86` | 10 | `0442f5f17ba0` | 2026-11-28 | 14 | 605 / 0 / 94 | Before the WAV fix |
| 6 | `arm64-v8a` | 21 | `e24197b44d64` | 2026-11-28 | 11 | 584 / 0 / 53 | Before the sensor fix |
| 6 | `armeabi-v7a` | 21 | `a49e9448acd8` | 2026-11-28 | 11 | 584 / 0 / 53 | Before the sensor fix |
| 6 | `x86` | 21 | `ea471fce7080` | 2026-12-10 | 11 | 635 / 0 / 53 | Before the sensor fix |

The [November snapshot](../results/android-qualification-20261127.md)
covers the older profiles. The later [Qt4 API4 build](../results/qt4-android-api4-sdk-20261210.md)
checked compilation and linking only. The [Qt5 x86 selected run](../results/android-qt5-api10-x86-current13-20261211.md)
omitted one required case. The [Qt6 x86 run](../results/android-qt6-api21-x86-20261210.md)
predates the sensor lifetime change.

## Scope and limits

### Known failures and limits

- The [earlier Qt5 QML gray-particle failure](../results/ios-isolated-reports-20261210.md)
  on iOS 17.2 remains in the historical record. Follow-up Qt5 and Qt6
  Simulator runs passed 50/50 rendering checks and preserved the gallery
  selection across rotation and backgrounding. A Qt5 selftest timed out
  during local TLS negotiation and passed on repeat with the same binary.
  The cause remains open. Modern playback, Qt4 audio input, CJK/IME and
  physical touch need separate evidence.
- Physical sensors, compass accuracy, audible output, signed iOS
  packages and device execution remain unqualified. A captured scene
  establishes only what its pixel checks cover.
- The Qt5/Qt6 API21 x86_64 results use AM32. Default AM64 remains
  unverified. Qt5 API10 x86 used a corrected classic emulator for atomic
  COW. Only the separate WAV series used the stock emulator.

- All four Qt4 Android profiles now require 17 named Painting Lab passes.
  The two tested CJK glyphs were available on the emulator images used
  for the follow-ups. Font selection, full CJK coverage and IME behavior
  remain unqualified.
  [Qt4 Android scope](../targets/qt4-android-lollipop.md#release-scope-cjk-fonts).
- The stock API21 x86_64 emulator's Pico TTS provider crashes at shutdown.
  This is an emulator-provider limitation, not the location of a Qt or
  Longreach patch crash. Qt6's state/input protocol passed 8/0/0, but the
  complete TTS diagnostic remains FAILED and `qualification=false`. The
  global fatal gate is unchanged and Pico crashes are never filtered out.
  Audible output remains unqualified.
  [Qt6 Android scope](../targets/qt6-android-lollipop.md#release-scope-stock-pico64-tts).
