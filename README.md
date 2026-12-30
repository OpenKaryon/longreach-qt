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

The 12 Android and eight iOS profiles use the same eight common applications.
Android uses static Qt4 and shared Qt5/Qt6 with QtActivity. iOS uses static
Qt and flat `.app` bundles.

| Qt | Android minimum API by ABI | iOS Simulator checkpoints | Unsigned device preparation |
| --- | --- | --- | --- |
| 4.8.7 | API4 `armeabi` (resident diagnostics), API10 `x86`, API21 `arm64-v8a` and `x86_64` | 3.2 i386 (research) | 3.2 ARMv7 |
| 5.15.19 | API10 `armeabi-v7a` and `x86`, API21 `arm64-v8a` and `x86_64` | 4.0 i386 (research), 17.2 x86_64 | 4.0 ARMv7 |
| 6.8.5 | API21 `armeabi-v7a`, `x86`, `arm64-v8a` and `x86_64` | 5.0 i386, 17.2 x86_64 | 5.0 ARMv7 |

The [41-profile release matrix](docs/releases/next.md) includes 12 Android
SDKs. The [six additional APK sets](docs/releases/android-packages.csv)
for x86_64 and ARM64 keep minimum API 21 and use target 24. The default
APKs retain targets 4, 10 or 21. Android 15 rejected target 21 in ordinary
installs. Separate target 24 tests succeeded on x86_64. All use local
debug signatures. Store distribution, physical devices, audible output
and signed iOS packages remain unqualified.

On iOS 17.2 both Qt5 and Qt6 galleries passed 50/50 rendering checks in
follow-up Simulator runs. A Qt5 TLS timeout remains under investigation.
See [Android builds](docs/android-build.md),
[Qt4 iOS](docs/ios-qt4.md), [legacy iOS](docs/ios-legacy-build.md) and
[modern Simulator](docs/ios-examples.md) for the recipes.

## Quick start

You need Docker, GNU make and Python 3.11 or newer
([details](docs/getting-started.md)).

```sh
make qt5-win-amd64            # the SDK: toolchain and static Qt
make qt5-win-amd64-examples   # the SDK if needed, then the test applications
```

Desktop `<target>-examples` exports the suite to `artifacts/tests-<image>/`.
The command above writes `artifacts/tests-qt5-win-amd64-llvm21/`. Current
[Qt 5 Windows x86/x64 recipes](docs/targets/qt5-windows.md) and
[Qt 6 Windows x64](docs/targets/qt6-windows-llvm.md) use the compact Longreach
CRT over the system `msvcrt.dll`; no Visual C++ runtime installation is needed.
Qt 4 Windows x64 still requires the
[64-bit Visual C++ 2010 runtime](docs/targets/qt4-windows.md#windows-xp-x64-sp2).
Older archived binaries retain the dependencies recorded in their manifests.
The default suite includes eight applications. Linux Qt 5 and 6 builds
with `LICENSE_PROFILE=lgpl-friendly` omit `gl-heavy-gallery`.
See [testing](docs/testing.md) for the automated runner.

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

Longreach Qt is GPL-3.0-or-later, Copyright (C) 2026 OpenKaryon.
The reusable Git audit tools have an [MIT exception](docs/licensing.md#reusable-git-audit-tools).
Qt, OpenSSL and other inputs carry their respective terms. A module profile
alone cannot establish which runtime objects an application links. Review
[licensing and link inputs](docs/licensing.md) before distribution.
Apple SDKs are supplied locally and excluded from releases.

## Status

The latest tag is [v0.3.0](docs/releases/0.3.0.md), a source-only
pre-release published on 2026-11-16. The `v0.2.2` tag preserves the earlier
GCC and MinGW recipes. Work since v0.3.0 is [unreleased](CHANGELOG.md#unreleased).
See the [next release matrix](docs/releases/next.md),
[release process](docs/releasing.md) and [contribution guide](CONTRIBUTING.md).
