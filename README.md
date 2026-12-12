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

The latest [Qt5/API10/x86 selected software checkpoint](docs/results/android-qt5-api10-x86-current13-20261211.md)
runs all eight common API apps, two strict C++23 modes, atomic COW and two
render modes. It explicitly excludes the separate controlled sensor case;
the retained SDK and full14 qualification remain separate.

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

Qualification belongs to a named source/SDK/client/runtime producer. The
profile table records retained boundaries; each linked result states its
coverage and source binding. The latest iOS checkpoints are:

| Profile | Eight-app API PASS/FAIL/SKIP | Separately qualified modes |
| --- | --- | --- |
| Qt4 / 3.2 and 4.3 | 370/0/129 each | [Current API regression and unsigned ARMv7 preparation](docs/results/ios-qt4-arm-preparation-20261211.md); [silent AudioQueue checks (8/0/0)](docs/results/ios-qt4-audioqueue-20261210.md); earlier [ICO API check](docs/results/ios-qt4-ico-20261210.md); [Core/Xml checks](docs/results/ios-core-xml-20261210.md); earlier [TLS 3.2](docs/results/ios-qt4-tls32-20261210.md), [TLS 4.3 and captured scenes](docs/results/ios-qt4-tls43-20261210.md) |
| Qt5 / 4.0 and 4.3 | 512/0/98 each | [Current bundled TIFF/WebP API](docs/results/ios-bundled-imageformats-20261211.md); [Current Core/Xml API checks](docs/results/ios-core-xml-20261210.md); earlier [QML 50/0/0, GL 4/0/0, WAV 12/0/0 and volume information](docs/results/ios-qt5-storageinfo-20261210.md) |
| Qt6 / 5.0 | 502/0/84 | [Current bundled TIFF/WebP API](docs/results/ios-bundled-imageformats-20261211.md); [QML 50/0/0 and GL 4/0/0](docs/results/ios-qt6-ios50-clean-20261207.md); playback open |
| Qt5 / 17.2 | 512/0/97 | [Current bundled TIFF/WebP API](docs/results/ios-bundled-imageformats-20261211.md); [Current Core/Xml API-only regression](docs/results/ios-core-xml-20261210.md), retained [libc++21 SDK](docs/results/ios-modern-libcxx21-20261210.md) |
| Qt6 / 17.2 | 502/0/83 | [Current bundled TIFF/WebP API](docs/results/ios-bundled-imageformats-20261211.md); [Current Core/Xml API-only regression](docs/results/ios-core-xml-20261210.md), retained [libc++21 SDK](docs/results/ios-modern-libcxx21-20261210.md) |

The modern runtime checkpoint passes all 25 shared C++ checks. It independently
binds complete isolated reports, exact named outcomes and installed executable
hashes. QML, OpenGL, playback, ordinary UI and lifecycle retain their separate
producers. The later Qt5 gray-particle result remains a QML failure
(49/1/0, one cyan pixel); its cause is open. The separate Qt6 QML 50/0/0 and
GL 4/0/0 checkpoint is retained. The [local IPC](docs/results/ios-modern-local-ipc-20261210.md)
and [isolated report](docs/results/ios-isolated-reports-20261210.md) records
explain their exact changes and preserve earlier failures.

The [legacy collector context preflight](docs/results/ios-legacy-runtime-context-20261211.md)
checks the active SpringBoard before each launch. Positive checks on 3.2 and
4.3 reuse retained Qt4 clients/SDKs; wrong-context rejection fixtures run in CI.

Selected unsigned ARMv7 package preparation covers
[Qt4/iOS3.2](docs/results/ios-qt4-arm-preparation-20261211.md),
[Qt5/iOS4.0](docs/results/ios-qt5-arm-preparation-20261211.md) and
[Qt6/iOS5.0](docs/results/ios-qt6-arm-preparation-20261211.md): clean selected
SDKs, the same eight common apps and original-provider audits. Other complete
device ABI profiles and physical-device qualification remain open.

Modern Simulator playback, Qt4 audio input, interactive CJK/IME/touch/rotation,
background/resume and complete lifecycle coverage remain open. Captured GUI
scenes and pixel probes establish their stated scopes. Device ABI preparation,
signing/install, physical hardware and audible output remain separate; no
physical-device qualification is claimed. Controlled emulator sensor inputs
can exercise software delivery and queue teardown; they do not establish
physical sensor accuracy, calibration or real-device coverage. Historical
producer reports and raw local artifacts are retained.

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
separate 25/25 requirement. The newer [Qt6/API21/x86 checkpoint](docs/results/android-qt6-api21-x86-20261210.md)
has a fresh target SDK, eight clients, all eleven native cases passing, API 543/0/53,
QML 50/0/0 and a separate boundary-v2 TTS diagnostic. Its qualification and
audible-output limits stay explicit. Other Android profiles retain their own
producer bindings and recorded coverage limits; new iOS builds do not
refresh Android runtime evidence.

The [Qt5/API21/x86_64 GLES checkpoint](docs/results/android-qt5-api21-x86_64-gles-20261211.md)
adds a clean SDK, eight rebuilt clients and four actual DataVisualization/Qt3D
captures with natural application exit after a cached-name lifetime fix.
It is one selected SwiftShader case with an explicit AM32 helper; the complete
API suite, native embedding and other profiles retain their separate limits.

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
