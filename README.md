# Longreach Qt

Qt SDKs that reach old operating systems. Longreach Qt builds Qt 4.8.7,
Qt 5.15.19 and Qt 6.8.5 in Docker for Windows, Linux and macOS, with
experimental Android/iOS profiles. It backports each generation to older
operating systems. Within a desktop target architecture, the same application
binary can serve older and newer systems.

The SDK build pipeline is based on LLVM. Clang builds the target Qt
libraries and applications. Seventeen desktop targets default to upstream LLVM
21.1.8 and static libc++. The four Windows and macOS ARM64 profiles use
their existing Clang toolchains. Bootstrap stages, host tools and legacy
platform inputs can use other compilers and linkers. See the
[toolchain matrix](docs/toolchains.md).

| Qt | Windows | Linux | macOS |
|----|---------|-------|-------|
| 4.8.7 | Windows 95 OSR2 (i386); XP x64 (amd64) | Debian 3.1 Sarge, glibc 2.3.2 (i386; amd64) | Mac OS X 10.2 Jaguar (PowerPC); 10.4 Tiger (Intel) |
| 5.15.19 | Windows XP SP3 (i386); XP x64 (amd64); Windows 10* (arm64) | Ubuntu 10.04 Lucid, glibc 2.11 (amd64, i386); Ubuntu 14.04, glibc 2.19 (arm64) | Mac OS X 10.6 Snow Leopard (x86_64, i386); 11.0* (arm64) |
| 6.8.5 | Windows 7 SP1 (amd64); Windows 10* (arm64) | RHEL/CentOS 7, glibc 2.17 (amd64, arm64) | macOS 10.13 High Sierra (x86_64); 11.0* (arm64) |

\* Build and binary-audit evidence is available. Runtime validation is pending.

The floors, how each was reached and what has been run where are in
[docs/platforms.md](docs/platforms.md). Upstream Qt starts at Windows XP SP3 /
Ubuntu 10.04 / Mac OS X 10.4 for Qt 4.8, Windows 7 / Ubuntu 18.04 / macOS
10.13 for Qt 5.15, and Windows 10 / Ubuntu 22.04 / macOS 12 for Qt 6.8.

## Experimental Android and iOS profiles

The mobile profiles build the same eight common `tests/` applications.
Android uses static Qt4 and shared Qt5/Qt6 with QtActivity; iOS uses static,
flat `.app` bundles. The table records tested emulator/Simulator checkpoints.

| Qt | Android recorded floors and ABIs | iOS target floor | Tested iOS Simulators |
| --- | --- | --- | --- |
| 4.8.7 | [1.6/API4 `armeabi`](docs/targets/qt4-android-donut.md); [2.3/API10 `x86`](docs/targets/qt4-android-gingerbread.md); [5/API21 `arm64-v8a`, `x86_64`](docs/targets/qt4-android-lollipop.md) | 3.2; research | [3.2 and 4.3, `i386`](docs/ios-qt4.md) |
| 5.15.19 | [API10 `armeabi-v7a`, `x86`](docs/targets/qt5-android-gingerbread.md); [API21 `arm64-v8a`, `x86_64`](docs/targets/qt5-android-lollipop.md) | 4.0; research | [4.0 and 4.3, `i386`](docs/ios-legacy-examples.md); [17.2, `x86_64`](docs/ios-examples.md) |
| 6.8.5 | [5/API21 `armeabi-v7a`, `arm64-v8a`, `x86`, `x86_64`](docs/targets/qt6-android-lollipop.md) | 5.0 | [5.0, `i386`](docs/ios-qt6-legacy-gui.md); [17.2, `x86_64`](docs/ios-examples.md) |

The iOS backport target for Qt5/Qt6 follows the preceding generation:
[Qt4.8.7's experimental mkspec sets 4.0](https://github.com/qt/qt/blob/v4.8.7/mkspecs/common/ios/versions.conf),
and [Qt5.2's mkspec sets 5.0](https://github.com/qt/qtbase/blob/v5.2.0/mkspecs/macx-ios-clang/qmake.conf).
These source settings guide the target; runtime qualification is recorded
separately. Qt4's 3.2 research profile passed fresh SDK/client builds and native
checks, with a 4.3 regression from the same public recipes. Qt5's 4.0 research
profile also passed a fresh SDK/client build and native API/GUI checks. Its
separate common WAV playback check now passes **12/0/0** on Simulator4.0,
including duration, EndOfMedia, cancellation/replacement and error recovery. Device
ARM/signing, physical hardware and full lifecycle coverage remain open.

The historical legacy iOS API matrices are Qt4 **359/0/135** on both 3.2 and 4.3, Qt5 **506/0/103** on 4.0 and 4.3, and
Qt6 **499/0/86** (PASS/FAIL/SKIP). Qt5/Qt6 separately passed QML **50/0/0**
and GL **4/0/0** on their old runtimes. Fresh iOS17.2 regression repeated
Qt5 **492/0/116** and Qt6 **485/0/99**, with separate QML **50/0/0** and
GL **4/0/0** each. All named statuses matched their recorded baselines.
The five earlier profiles passed fresh complete selected SDK builds and eight
installed clients each, followed by native API checks and negative identity
controls. Legacy original Apple framework/SpringBoard identities were checked;
39 ordinary GUI scenes were reviewed separately. Named SKIPs and the linked
reports' limits remain part of each result. The new Qt4/3.2 run and its 4.3
regression add 18 captured GUI images; Qt5/4.0 adds 23. These images were
reviewed locally outside Git.
Device/ARM/signing, untested floors, hardware and full lifecycle coverage remain open.

Review requalification now covers separate fresh complete Qt5 SDK4.0 and SDK4.3
builds, each with eight new common clients: **API 507/0/103, QML 50/0/0, GL 4/0/0
and WAV12/0/0**. The extra API check comes from independent audio directions.
See the [SDK4.0](docs/results/ios-qt5-ios40-clean-20261207.md) and
[SDK4.3](docs/results/ios-qt5-ios43-clean-20261207.md) producer/runtime bindings.
The separate fresh Qt6/SDK5.0 review producer now passes **API 500/0/86,
QML 50/0/0 and GL 4/0/0**, including the available-output check with absent input
reported separately. See the [Qt6 producer/runtime record](docs/results/ios-qt6-ios50-clean-20261207.md).
Fresh common clients on retained modern SDKs now also pass Simulator17.2:
**Qt5 API 493/0/116, Qt6 API 486/0/99; each QML 50/0/0 and GL 4/0/0**.
See the [new source/runtime bindings](docs/results/ios-modern-20261208.md)
and the 16 reviewed ordinary-window captures recorded there. Historical producers
remain separate; Android new-source qualification remains open.

[Modern iOS recipes](docs/ios-examples.md), [Qt4 legacy recipes](docs/ios-qt4.md)
and [legacy Qt5/Qt6 recipes](docs/ios-legacy-build.md) keep SDK and installed-client
stages separate. The iOS targets remain outside `build-all`. Apple SDKs and
runtimes are supplied by the owner from licensed installations.

The [Android make/build-all interface](docs/android-build.md) exposes the twelve
installed-SDK profiles and `-examples` targets producing ready APKs. Packaging
uses Windows and PowerShell7; Android runners launch the saved APKs. LLVM21.1.8
builds the target libraries/applications in both mobile families.

The [Android qualification snapshot](docs/results/android-qualification-20261127.md)
binds all twelve recorded profiles to their SDK/client/runner identities and
named checks. API4 retains limited resident diagnostics and open screenshot
coverage. Separate audio/provider, TTS, forward-lifecycle and physical-device
limits remain open; the 64-bit TTS failures are preserved. Strict C++23 has its
separate 25/25 requirement. New iOS builds do not refresh Android runtime evidence.

## Quick start

You need Docker, GNU make and Python 3.11 or newer
([details](docs/getting-started.md)).

```sh
make qt5-win-amd64            # the SDK: toolchain and static Qt
make qt5-win-amd64-examples   # the SDK if needed, then the test applications
```

Desktop `<target>-examples` builds the eight test applications against the
SDK and copies them to `artifacts/tests-<image>/` on this machine; copy that
directory to the target system and run `smoke-runner`, or let
`scripts/run/run.py` do it ([testing](docs/testing.md)).

Desktop targets, one per Qt version, OS and architecture, each from its floor:

| Qt | Windows | Linux | macOS |
|----|---------|-------|-------|
| 4.8.7 | `qt4-win-i386`, `qt4-win-amd64` | `qt4-linux-i386`, `qt4-linux-amd64` | `qt4-macos-i386`, `qt4-macos-ppc` |
| 5.15.19 | `qt5-win-i386`, `qt5-win-amd64`, `qt5-win-arm64` | `qt5-linux-i386`, `qt5-linux-amd64`, `qt5-linux-arm64` | `qt5-macos-i386`, `qt5-macos-amd64`, `qt5-macos-arm64` |
| 6.8.5 | `qt6-win-amd64`, `qt6-win-arm64` | `qt6-linux-amd64`, `qt6-linux-arm64` | `qt6-macos-amd64`, `qt6-macos-arm64` |

Each name works with `make <target>` and `make <target>-examples` (`make help`
lists them in pairs); the floors
and details are on the [target pages](docs/targets/). Make variables tune a
build (compiler jobs, Qt version, licence profile, deployment target): see
[getting started](docs/getting-started.md).

Android adds `qt4-android-{arm,i386,amd64,arm64}`,
`qt5-android-{armv7,i386,amd64,arm64}` and
`qt6-android-{armv7,i386,amd64,arm64}`. Each has only the SDK target and
`-examples`, which consumes a ready SDK and produces APKs. Android ABI names
remain `-Abi` values in the scripts rather than additional make aliases.
Use the [Android runners](docs/android-build.md#reusing-native-outputs-and-running-apks)
to run saved APKs; individual script phases remain available for reusing outputs.

All of them in one run - hours to a day or more, so it asks before it
starts:

```sh
make build-all                # every SDK
make build-all-examples       # every SDK and its test applications
```

`BUILD_ALL_JOBS=2` builds two targets at once; logs and a summary go to
`build/build-all-<time>/`. `scripts/build/build-all.py --help` has the other
options (`--only`, `--skip`, `--no-cache`, ...).
Android runs alone and currently requires a Windows host. Its batch examples
route explicitly prepares the SDK, then builds and packages applications;
it never runs APKs. `--list` is read-only on every host.

## How it works

- Each Qt generation has one patch series per operating system under
  `patches/qt<N>/<os>/`, applied whole by every build of that OS. The patches
  select every API newer than the floor at run time (or from the deployment
  target), so the newest system still takes the modern path
  ([backports](docs/backports.md)).
- Dockerfiles live under `docker/qt<N>/<os>/`. Architectures share a
  recipe where their build steps match. The final SDK image holds the
  toolchain and the installed Qt libraries.
- Every input is pinned: archives by SHA256 (`scripts/fetch/`), Git projects by
  commit, base images by digest, distribution packages by lock or snapshot date
  (the older releases, frozen, from their own archive); copied to
  OpenKaryonLab where its licence allows ([docs/sources.md](docs/sources.md)).
- The same eight test applications build against Qt 4, 5 and 6 and cover the
  public API of each (100% of the classes the kit ships, by
  `scripts/tests/check_coverage.py`).

## Licence

Longreach Qt is GPL-3.0-or-later, Copyright (C) 2026 OpenKaryon. What becomes
part of Qt - the patches, mkspecs and runtime objects - keeps Qt's own terms,
so applications can still be built under the LGPL
([licensing](docs/licensing.md)). Qt itself, OpenSSL and the other components
keep theirs. Apple's SDKs are fetched for you and never redistributed.

## Status

Version 0.3.0 is being prepared as a source-only pre-release with the
LLVM 21.1.8 migration. The latest tag is `v0.2.2`, which preserves the
previous default GCC and MinGW recipes. See the
[0.3.0 release notes](docs/releases/0.3.0.md),
[changelog](CHANGELOG.md) and [release process](docs/releasing.md).
Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
