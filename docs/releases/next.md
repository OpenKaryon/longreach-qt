# Next Longreach Qt release (unreleased)

These notes describe release preparation after the published 0.3.0
pre-release. They do not change the historical validation of 0.3.0.

## Android release matrix

Each row identifies a tested SDK by its Docker image ID prefix. Counts
include the extra compiler and GUI profiles. Dates refer to suite completion
or the dated historical snapshot. All runs used emulators. The five current
profiles cover Qt 4.8.7, Qt 5.15.19 and Qt 6.8.5 with LLVM 21.1.8.

### Current emulator results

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

### Stale results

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

- Qt4 Android CJK font fallback is outside this release's coverage. The
  measured API21 x86_64 painting profile permits only the named
  `painting/cjk-font-fallback` omission; the sixteen ordinary painting checks
  remain mandatory. Gates for other Qt4 ABIs are not expanded in advance.
  [Qt4 Android scope](../targets/qt4-android-lollipop.md#release-scope-cjk-fonts).
- The stock API21 x86_64 emulator's Pico TTS provider crashes at shutdown.
  This is an emulator-provider limitation, not the location of a Qt or
  Longreach patch crash. Qt6's state/input protocol passed 8/0/0, but the
  complete TTS diagnostic remains FAILED and `qualification=false`. The
  global fatal gate is unchanged and Pico crashes are never filtered out.
  Audible output remains unqualified.
  [Qt6 Android scope](../targets/qt6-android-lollipop.md#release-scope-stock-pico64-tts).
