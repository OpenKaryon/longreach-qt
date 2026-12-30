# Platforms

Every target, the oldest system it is built for (its floor), and what has
been run where. Each target's page in [targets/](targets/) says how the floor
is reached and what is switched off below the systems Qt itself supports.

The rule behind the floors: each Qt generation runs where the previous one
did. Qt 4.8 reaches Qt 3.3's systems (Windows 95, Mac OS X 10.2, Linux of
2005), Qt 5.15 reaches Qt 4.8's (Windows XP, Mac OS X 10.6, Ubuntu 10.04),
Qt 6.8 reaches Qt 5.15's (Windows 7, macOS 10.13 and 11.0 on arm64, RHEL 7).
For macOS a floor counts as reached when every Mac supported there can be
upgraded to it: Qt 5's x86_64 build stops at 10.6 because 64-bit Cocoa starts
at 10.5 and every Mac that runs 10.5 runs 10.6.

## Experimental Android targets

For Qt 4.8.7 the target floor is Android 1.6 (API 4) on 32-bit ARM
(`armeabi`). Qt 3.3 had no Android target, so the floor comes from
Necessitas. The [n0.21 Qt build script](https://github.com/KDE/android-qt/blob/n0.21/androidconfigbuild.sh)
defaults to API 4 and `armeabi`. The [n0.41 example manifest](https://github.com/KDE/android-qt/blob/d5ee4e8aee8d9db5ad3341785ddd58cf0522c28f/android/quadruplor/AndroidManifest.xml)
also declares API 4. Those settings establish the historical target.
[The LLVM 21.1.8 JNI bootstrap](results/qt4-android-donut-armeabi-llvm21-20261116.md)
ran on Android 1.6. The strict C++23 APK passed all 25 required checks
and the QtCore 4.8.7 JNI smoke test passed on the same guest.
A separate Qt Quick 1 APK passed the first-frame, tap and pause/resume
checks on that guest. The [Android build guide](targets/qt4-android-donut.md)
covers the diagnostic APKs and emulator runner.
The additional [Qt 4 x86_64/API 21 profile](targets/qt4-android-lollipop.md)
provides fourteen static modules and all eight shared examples on Android 5.
Its [qualification](results/qt4-android-lollipop-x86_64-llvm21-20261120.md)
passed all twelve emulator cases, including strict C++23 25/25 without SKIP.

For Qt 5.15.19 the selected Android floor is Android 2.3.3 (API 10),
`armeabi-v7a`. This is an explicit Android exception to the preceding
cross-generation floor rule. The
[LLVM 21.1.8 probe](results/qt5-android-gingerbread-api10-llvm21-20261117.md)
passed all 25 required C++23 checks without skips and ran a C++23 consumer
of the statically built QtCore 5.15.19. The QtCore probe uses the minimal
Android embedded profile. The subsequent
[full shared SDK](results/qt5-android-gingerbread-sdk-llvm21-20261117.md)
runs the actual QtActivity, all eight common examples, core and extended
selftest APKs, and strict C++23 25/25 without skips on the same guest.
Widgets and QML gallery rendering passed. The clean Docker recipe, isolated
SDK consumer builds and all 13 runtime profiles passed using the maintained
scripts; details and platform limits are in the linked report. The
[fresh ARMv7 result](results/qt5-api10-armv7-qualification-20261124.md)
reruns all 13 smoke profiles with current clock/sensor patches and observed
process-tree termination, and checks the core API10 APK on API21. Three named
native sensor SKIPs retain the stock guest's unavailable-hardware boundary.

For Qt 6.8.5 the experimental Android floor is Android 5/API21.
The [target guide](targets/qt6-android-lollipop.md) covers ARMv7, ARM64 and
x86_64, each with strict C++23 25/25 without SKIP. The original ARMv7 report
separates its prototype runtime suite from repository-producer build evidence;
[ARM64](results/qt6-android-lollipop-arm64-v8a-llvm21-20261119.md) and
[x86_64](results/qt6-android-lollipop-x86_64-llvm21-20261120.md) record their
own complete eleven-case installed-SDK runs. Desktop result tables below
retain their original scope.

## Results

All runs below used the kit's test suite (`tests/`, see
[testing.md](testing.md)): the applications are run with `--selftest` by
`smoke-runner`, and "8/8, 497 passed" means every application passed and 497
individual checks passed, none failed. Runs before 2026-10-10 used the
earlier layout of the suite, which built 24 applications on Qt 4 (the same
checks, split differently); the Qt 4 numbers below count those. Each result
links its record in [results/](results/); a system is listed with its latest
run.

The [2026-10-30 build and test report](results/qt5-qt6-build-and-tests-20261030.md)
records the final Qt 5/6 suites at `ea9b0aa`: all 15 targets and the
Qt 6 host tools built successfully, one target at a time. The current
Linux amd64 suites pass on Debian 13 and CentOS 7; the Windows and macOS follow-up is recorded below.

The [final Windows and macOS validation](results/windows-macos-final-20261030.md)
records the 2026-10-30 runs of the current suites, including additional
Windows XP/7/11 combinations. Results below link the latest run where
it has been repeated; built-only ARM targets retain that status.

### Qt 4.8.7

| Target | Floor | Run on | Result |
|--------|-------|--------|--------|
| `qt4-win-i386` | Windows 95 OSR2 | Windows 95 OSR2 (QEMU) | 8/8, 367 passed, 0 failed ([json](results/qt4-win-i386-win95-qemu-20261015.json)); earlier 24/24 with the 24-application suite ([json](results/qt4-win95-openssl102u-qemu-20261002.json)) |
| | | Windows 7 SP1 x64 (VMware, i386) | 8/8, 375 passed, 0 failed, 124 skipped ([json](results/qt4-win-i386-win7-vmware-20261030.json)) |
| | | Windows XP SP3 (VMware, i386) | 8/8, 370 passed, 0 failed, 129 skipped ([json](results/qt4-win-i386-xp-sp3-vmware-20261030.json)) |
| | | Windows 98 SE, NT 4.0 SP6a, 2000 (VMware) | 8/8 each, 364, 362 and 365 passed, 0 failed ([98 SE](results/qt4-win98se-vmware-20261010.json), [NT 4](results/qt4-nt4-sp6a-vmware-20261010.json), [2000](results/qt4-win2000-vmware-20261010.json)) |
| | | Windows 11 (VMware) | 8/8, 373 passed, 0 failed, 126 skipped ([json](results/qt4-win-i386-win11-vmware-20261030.json)) |
| `qt4-win-i386-llvm` | Windows 95 OSR2 | Russian Windows 95 OSR2 (QEMU) | 8/8 ordinary applications and 24/25 required C++23 checks, zero skips. The active code page cannot represent the mixed-script filename. ([result](results/qt4-win-i386-llvm21-win95-20261113.md#file-api-follow-up)) |
| | | Simplified Chinese Windows 95 OSR2 (QEMU, CP936, Winsock 2) | 8/8 ordinary applications and 25/25 required C++23 checks without skips in both runs ([result](results/qt4-win-i386-llvm21-win95-20261113.md#simplified-chinese-osr2-in-qemu)) |
| `qt4-win-amd64` | Windows XP x64 | Windows 11 (VMware) | 8/8, 371 passed, 0 failed, 126 skipped ([json](results/qt4-win-amd64-win11-vmware-20261030.json)); not yet on XP x64 |
| | | Windows 7 SP1 x64 (VMware, amd64) | 8/8, 373 passed, 0 failed, 124 skipped ([json](results/qt4-win-amd64-win7-vmware-20261030.json)) |
| `qt4-win-amd64-llvm` | Windows XP x64, app-local Visual C++ 2010 SP1 runtime | Windows XP x64 SP2 and Windows 7 SP1 x64 (VMware), Windows 11 x64 (host) | 8/8 ordinary applications and 25/25 C++23 checks without skips on each system ([result](results/qt4-win-amd64-llvm21-xp-20261113.md)) |
| `qt4-linux-i386` | Debian 3.1 Sarge (glibc 2.3.2) | Sarge, kernel 2.6.8 (QEMU) | 8/8, 361 passed, 0 failed ([json](results/qt4-linux-i386-sarge-qemu-20261013.json)); earlier 24/24 on a Sarge Xfce desktop ([json](results/qt4-sarge-desktop-20261002.json)) |
| | | Ubuntu 16.04 i386, Debian 12 i386 (containers) | 8/8, 366 passed, 0 failed ([Ubuntu](results/qt4-linux-i386-ubuntu-16.04-i386-docker-20261011.json), [Debian](results/qt4-linux-i386-debian-12-i386-docker-20261011.json)) |
| `qt4-linux-i386-llvm` | Debian 3.1 Sarge i386 (glibc 2.3.2), Pentium III | Sarge, kernel 2.6.8 (QEMU) | 8/8 ordinary applications and 25/25 C++23 checks without skips. QtScript uses the interpreter. ([result](results/qt4-linux-i386-sarge-llvm21-20261113.md)) |
| `qt4-linux-amd64` | Debian 3.1 Sarge amd64 | Debian 13 (container) | 8/8, 366 passed, 0 failed ([json](results/qt4-linux-amd64-debian-13-docker-20261011.json)); CentOS 7 and Ubuntu 24.04 before the GLX patch ([json](results/linux-forward-20261010.json)); not yet on Sarge amd64 itself |
| | | CentOS 5.11 x86_64, glibc 2.5 (QEMU) | 8/8, 362 passed, 0 failed ([json](results/qt4-linux-amd64-centos-5-qemu-20261011.json)) |
| | | Debian 4.0 etch amd64, glibc 2.3.6 (QEMU) | 8/8, 362 passed, 0 failed ([json](results/qt4-linux-amd64-debian-4-qemu-20261011.json)) |
| `qt4-linux-amd64-llvm` | Debian 3.1 Sarge amd64 (glibc 2.3.2) | Sarge amd64 port, kernel 2.6.8 (QEMU) | 8/8 ordinary applications and 25/25 C++23 checks without skips ([result](results/qt4-linux-amd64-sarge-llvm21-20261113.md)) |
| `qt4-macos-i386` | Mac OS X 10.4 Tiger (Intel) | Tiger 10.4.10 (QEMU, Core Duo) | 8/8, 364 passed, 0 failed ([json](results/qt4-macos-i386-tiger-qemu-20261015.json)); earlier 24/24 with the 24-application suite ([json](results/qt4-tiger-i386-suite-20261003.json)) |
| | | macOS 10.13.6 (VMware, i386) | 8/8, 369 passed, 0 failed, 126 skipped ([json](results/qt4-macos-i386-highsierra-vmware-20261030.json)) |
| | | OS X 10.7.5 (VMware, i386) | 8/8, 366 passed, 0 failed, 129 skipped ([json](results/qt4-macos-i386-lion-vmware-20261030.json)) |
| | | Mac OS X 10.6.3 (VMware, i386) | 8/8, 366 passed, 0 failed, 129 skipped ([json](results/qt4-macos-i386-snowleopard-vmware-20261030.json)) |
| `qt4-macos-i386-llvm` | Mac OS X 10.4 Tiger (Intel) | Tiger 10.4.10 (8R3032, QEMU, Core Duo) | 8/8 ordinary applications; standalone and SDK-linked probes each passed 25/25 required C++23 checks with zero skips ([result](results/qt4-macos-i386-tiger-llvm21-20261113.md)) |
| `qt4-macos-ppc` | Mac OS X 10.2 Jaguar (PowerPC) | Jaguar 10.2 and 10.2.8 (QEMU, G4) | 8/8 each, 361 passed, 0 failed ([10.2](results/qt4-macos-ppc-jaguar-10.2-qemu-20261014.json), [10.2.8](results/qt4-macos-ppc-jaguar-10.2.8-qemu-20261014.json)); earlier 24/24 also on an emulated G3 ([json](results/qt4-jaguar-suite-20261005.json)) |
| | | Tiger 10.4.10 (QEMU, G4) | 8/8, 363 passed, 0 failed ([json](results/qt4-macos-ppc-tiger-qemu-20261014.json)) |
| `qt4-macos-ppc-llvm` | Mac OS X 10.2 Jaguar (PowerPC) | Jaguar 10.2 (6C115, QEMU, G3) | 8/8 ordinary applications; standalone and SDK-linked probes each passed 25/25 required C++23 checks with zero skips ([result](results/qt4-macos-ppc-jaguar-llvm21-20261114.md)) |

Windows Me is expected to behave like Windows 98 SE and has not been run.

Windows CRT requirements in the dated results below describe those historical
binaries. Current [Qt5 x86/x64 recipes](targets/qt5-windows.md) and
[Qt6 x64](targets/qt6-windows-llvm.md) use compact Longreach CRT with system
MSVCRT. These recipe changes do not requalify the historical producers.

### Qt 5.15.19

| Target | Floor | Run on | Result |
|--------|-------|--------|--------|
| `qt5-win-i386`, `qt5-win-amd64` | Windows XP SP3 (i386), XP x64 SP2 (amd64) | Windows XP SP3 (VMware, i386) | 8/8, 478 passed, 0 failed, 97 skipped ([json](results/qt5-win-i386-xp-sp3-vmware-20261030.json)) |
| | | Windows 7 SP1 x64 (VMware, i386) | 8/8, 500 passed, 0 failed, 88 skipped ([json](results/qt5-win-i386-win7-vmware-20261030.json)) |
| | | Windows 11 x64 (VMware, i386) | 8/8, 498 passed, 0 failed, 90 skipped ([json](results/qt5-win-i386-win11-vmware-20261030.json)) |
| | | Windows 7 SP1 x64 (VMware, amd64) | 8/8, 500 passed, 0 failed, 88 skipped ([json](results/qt5-win-amd64-win7-vmware-20261030.json)) |
| | | Windows 11 (VMware), amd64 | 8/8, 498 passed, 0 failed, 90 skipped ([json](results/qt5-win-amd64-win11-vmware-20261030.json)) |
| `qt5-win-i386-llvm` | Windows XP SP3 | Windows XP SP3 (VMware) | 25/25 C++23, 7/7 GUI examples, app-local Visual C++ 2010 runtime ([result](results/qt5-win-i386-llvm21-xp-probe-20261112.md)) |
| `qt5-win-amd64-llvm` | Windows XP x64 SP2 | Windows 7 SP1 x64 (VMware), Windows 11 x64 | 25/25 C++23, 7/7 GUI examples, app-local Visual C++ 2010 runtime ([result](results/qt5-win-amd64-llvm21-xp-20261112.md)) |
| `qt5-win-amd64-llvm` | Windows XP x64 SP2 | Windows XP x64 SP2 (VMware) | 25/25 C++23 without skips, 8/8 ordinary applications, 504 passed and 96 optional skips ([result](results/qt5-win-amd64-llvm21-xp-20261112.md#final-run-after-the-fixes)) |
| `qt5-win-arm64` | Windows 10 on ARM | - | built, not run |
| `qt5-win-arm64-llvm` | Windows 10 on ARM | - | SDK and nine strict C++23 examples built and audited. Runtime verification deferred ([result](results/qt5-win-arm64-llvm21-20261112.md)) |
| `qt5-linux-amd64` | Ubuntu 10.04 (glibc 2.11, libxcb 1.5) | Ubuntu 10.04.4 (VMware) | 8/8, 498 passed, 0 failed ([json](results/qt5-linux-amd64-lucid-vmware-20261028.json)) |
| | | CentOS 7, Debian 13 (containers) | 8/8, 511 passed, 0 failed, 87 skipped on each ([CentOS 7](results/qt5-linux-amd64-centos-7-docker-20261030.json), [Debian 13](results/qt5-linux-amd64-debian-13-docker-20261030.json)); with GStreamer, PulseAudio, speech-dispatcher and BlueZ installed, 513 ([json](results/qt5-linux-amd64-debian-13-media-docker-20261028.json)) |
| | | Ubuntu 16.04/24.04, Fedora 44, Arch (containers) | 8/8 on each, 474-490 passed, 0 failed ([json](results/linux-forward-20261010.json)) |
| `qt5-linux-i386` | Ubuntu 10.04 i386 | Ubuntu 10.04 i386, 16.04 i386, Debian 12 i386 (containers) | 8/8, 494, 509 and 510 passed, 0 failed ([10.04](results/qt5-linux-i386-ubuntu-10.04-i386-docker-20261028.json), [16.04](results/qt5-linux-i386-ubuntu-16.04-i386-docker-20261028.json), [Debian 12](results/qt5-linux-i386-debian-12-i386-docker-20261028.json)) |
| `qt5-linux-arm64` | Ubuntu 14.04 arm64 (glibc 2.19) | stock Ubuntu 14.04 and Debian 12 arm64 (containers, emulated) | 8/8, 510 and 511 passed, 0 failed ([14.04](results/qt5-linux-arm64-ubuntu-14.04-arm64-docker-20261028.json), [Debian 12](results/qt5-linux-arm64-debian-12-arm64-docker-20261028.json)) |
| `qt5-linux-arm64-llvm` | Ubuntu 14.04 arm64 (glibc 2.19) | Ubuntu 14.04.6 arm64 (container, emulated) | 25/25 C++23, 7/7 GUI examples ([result](results/qt5-linux-arm64-llvm21-sdk-20261111.md)) |
| `qt5-linux-amd64-llvm` | Ubuntu 10.04 amd64 (glibc 2.11) | Ubuntu 10.04 amd64 in QEMU system and user modes | 25/25 C++23 on kernel 2.6.32. Quick/QML failed to load Fusion on the first boot. All seven GUI examples passed on four subsequent boots with identical binaries and GLX disabled ([result](results/qt5-linux-amd64-llvm21-lucid-20261111.md)) |
| `qt5-linux-i386-llvm` | Ubuntu 10.04 i386 (glibc 2.11) | Ubuntu 10.04 i386 in QEMU and a WSL2 chroot | 25/25 C++23 and 7/7 GUI examples on kernel 2.6.32, including rebuilt Quick/QML. Xvfb had GLX disabled ([result](results/qt5-linux-i386-llvm21-lucid-20261111.md)) |
| `qt5-macos-amd64` | Mac OS X 10.6 | 10.6.3, 10.7.5, 10.13.6 (VMware) | 10.6.3: 8/8, 494 passed, 0 failed, 87 skipped ([json](results/qt5-macos-amd64-snowleopard-vmware-20261030.json)); 10.7.5: 8/8, 496 passed, 0 failed, 85 skipped ([json](results/qt5-macos-amd64-lion-vmware-20261030.json)); 10.13.6: 8/8, 497 passed, 0 failed, 84 skipped ([json](results/qt5-macos-amd64-highsierra-vmware-20261030.json)) |
| `qt5-macos-amd64-llvm` | Mac OS X 10.6 (64-bit Intel) | Mac OS X 10.6.3 (VMware) | 25/25 C++23, 7/7 GUI examples ([result](results/qt5-macos-amd64-llvm21-snowleopard-20261112.md)) |
| `qt5-macos-i386` | Mac OS X 10.6 (32-bit Intel) | 10.6.3, 10.7.5, 10.13.6 (VMware) | 10.6.3: 8/8, 494 passed, 0 failed, 87 skipped ([json](results/qt5-macos-i386-snowleopard-vmware-20261030.json)); 10.7.5: 8/8, 496 passed, 0 failed, 85 skipped ([json](results/qt5-macos-i386-lion-vmware-20261030.json)); 10.13.6: 8/8, 497 passed, 0 failed, 84 skipped ([json](results/qt5-macos-i386-highsierra-vmware-20261030.json)) |
| `qt5-macos-i386-llvm` | Mac OS X 10.6 (32-bit Intel) | Mac OS X 10.6.3 (VMware) | 25/25 C++23, 7/7 GUI examples ([result](results/qt5-macos-i386-llvm21-snowleopard-20261112.md)) |
| `qt5-macos-arm64` | macOS 11.0 | - | built and audited, not run |
| `qt5-macos-arm64-llvm` | macOS 11.0 (Apple silicon) | - | SDK and nine strict C++23 examples built and audited. Runtime verification deferred ([result](results/qt5-macos-arm64-llvm21-20261112.md)) |

### Qt 6.8.5

With the security patches (`patches/qt6/all/05`-`28`). The rows marked
6.8.4 were run before the move and not repeated.

| Target | Floor | Run on | Result |
|--------|-------|--------|--------|
| `qt6-win-amd64` | Windows 7 SP1 | Windows 7 SP1 (VMware) | 8/8, 508 passed, 0 failed, 56 skipped ([json](results/qt6-win-amd64-win7-vmware-20261030.json)) |
| | | Windows 11 (VMware) | 8/8, 510 passed, 0 failed, 54 skipped ([json](results/qt6-win-amd64-win11-vmware-20261030.json)) |
| `qt6-win-arm64` | Windows 10 on ARM | - | built, not run |
| `qt6-linux-amd64` | RHEL/CentOS 7.6 (glibc 2.17) | CentOS 7, Debian 13 (containers) | 8/8, 528 passed, 0 failed, 51 skipped on each, QtWayland included ([CentOS 7](results/qt6-linux-amd64-centos-7-docker-20261030.json), [Debian 13](results/qt6-linux-amd64-debian-13-docker-20261030.json)) |
| | | Linux Mint 22.3 (VMware) | 6.8.4: 8/8, 510 passed, 0 failed ([json](results/qt6-linux-centos7-mint223-vmware-20261006.json)) |
| `qt6-linux-arm64` | RHEL/CentOS 7 aarch64 (glibc 2.17) | stock CentOS 7 arm64 (container, emulated) | 8/8, 528 passed, 0 failed, QtWayland included ([json](results/qt6-linux-arm64-centos-7-arm64-docker-20261027.json)); 6.8.4 also on Debian 12 arm64 ([json](results/qt6-linux-arm64-debian-12-arm64-docker-20261014.json)) |
| `qt6-macos-amd64` | macOS 10.13 | macOS 10.13.6 (VMware) | 8/8, 505 passed, 0 failed, 56 skipped ([json](results/qt6-macos-amd64-highsierra-vmware-20261030.json)) |
| `qt6-macos-arm64` | macOS 11.0 | - | built and audited, not run |

## Current systems

Windows and Linux keep old ABIs, so every Windows and Linux target is
expected to run on current releases too; the Linux suites are run on current
distributions in containers (above). macOS dropped PowerPC (10.7), 32-bit
applications (10.15) and, after macOS 27, Rosetta 2 for x86_64 applications
on Apple silicon: the Qt 4 Mac builds stop at 10.6 (PowerPC under Rosetta) and
10.14, the Qt 5 i386 build at 10.14.

The 32-bit libraries the i386 Linux builds need are still packaged by Ubuntu,
Debian and Fedora; distributions shrinking their i386 sets are the main
long-term risk there.

## Not covered yet

- Real hardware for the newest floors: Windows on ARM, Apple silicon, a
  32-bit-only Core Duo Mac, Lucid on hardware with DRI2 drivers (in VMware
  Lucid's X server reports GLX 1.2 and Qt draws in software).
- Windows Me; Windows 95 in VMware (its Tools are unstable there; Windows 95
  runs are in QEMU).
- Real audio and video output on the oldest systems.
