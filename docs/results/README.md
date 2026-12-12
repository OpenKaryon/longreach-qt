# Results

The [Android audit follow-up](android-fixes-20261120.md) records the
pinned source compiler and cache checks, artifact-generation regressions,
Qt4/5/6 runner validation and the Java repair. Qt5 passed thirteen cases on
API10 and API21; Qt6 passed eleven on API21. Every strict C++23 profile passed
25/25 without SKIP. The report preserves the initial API21 renderer failure
and distinguishes existing native SDKs from refreshed consumer builds.

The [Qt 4 Android x86_64/API 21 SDK run](qt4-android-lollipop-x86_64-llvm21-20261120.md)
records fourteen static modules, all eight shared applications, twelve successful
emulator cases and strict C++23 25/25 without SKIP. It also verifies the shared
APK wrapper on Android 1.6 and the retained SDK configuration cache.

The [Qt 6 macOS arm64 LLVM 21.1.8 SDK run](qt6-macos-arm64-llvm21-sdk-20261111.md)
records the static cross-build, the macOS 11.0 deployment checks and
required C++23 compilation. Execution on Apple silicon is pending.

The [Qt 6 Windows arm64 LLVM 21.1.8 SDK run](qt6-windows-arm64-llvm21-sdk-20261111.md)
records the static UCRT build and required C++23 compilation. Execution
on Windows on ARM is pending.

The [Qt 6 macOS amd64 LLVM 21.1.8 SDK run](qt6-macos-amd64-llvm21-sdk-20261111.md)
records the static cross-build, the 10.13 deployment checks and the
25/25 C++23 runs in High Sierra 10.13.6.

The [Qt 6 Windows amd64 LLVM 21.1.8 SDK run](qt6-windows-amd64-llvm21-sdk-20261111.md)
records the static cross-build and 25/25 C++23 on native Windows 11 and
in Windows 7 SP1 and Windows 11 guests.

The [Qt 6 Linux arm64 LLVM 21.1.8 SDK run](qt6-linux-arm64-llvm21-sdk-20261111.md)
records the static AArch64 build, required 25/25 C++23 runs under QEMU and
the separate stock CentOS 7 user-space check. The [SDK queue](qt6-llvm21-sdk-queue-20261111.md)
tracks the remaining targets.

The [Qt 6 Linux amd64 LLVM 21.1.8 SDK run](qt6-linux-amd64-llvm21-sdk-20261110.md)
records the complete Qt rebuild, required 25/25 C++23 checks through CMake
and qmake, the ordinary Qt console run and stock CentOS 7 execution.

The [six-target upstream LLVM 21.1.8 probes](qt6-llvm21-probes-20261110.md)
record the C++23 preflight before rebuilding the Qt SDKs.

The [Windows LLVM consumer validation](qt6-win-amd64-llvm-consumer-20261108.md)
records the SDK console/language checks and local C++20 consumer build.

The [LLVM experimental thread follow-up](qt6-linux-amd64-llvm-threads-20261108.md)
checks jthread and stop tokens in a separate mandatory experimental run.

The [Qt 6 Linux amd64 LLVM pilot](qt6-linux-amd64-llvm-20261108.md)
records the Clang/libc++ build, C++23 smoke suite and guarded language checks.

The [Qt 6 Linux amd64 RPM lock validation](qt6-linux-amd64-centos7-rpm-lock-20261104.md)
records the clean CentOS 7 build and consumer smoke test.

The [post-v0.2.0 tooling validation](tooling-fixes-20261031.md)
records the seven fixes and their scoped checks.

One record per run: what was run, where, and with what result. A runtime
record (schema 1) has the date, target, image, guest system, a summary,
per-application counts and the SHA256 of every executable it ran; a Linux
forward check (`linux-forward-*`) lists one such run per container.
[platforms.md](../platforms.md) summarises them and links each one.

Only the latest run of a target on a system is kept. The Qt 4 records dated
before 2026-10-10 predate the change of the suite from 24 applications to
eight; they count the same checks split over more executables. Files they
name are local evidence of the run: only the file name is kept, next to its
checksum.

The [2026-10-30 Qt 5/6 build and test report](qt5-qt6-build-and-tests-20261030.md)
records all 15 target builds plus the Qt 6 host tools, and the current
Linux amd64 runtime evidence at source commit `ea9b0aa`.
The [release provenance table](../releases/0.2.0.md#build-provenance)
maps the original build IDs to identical trees after the history cleanup.

The [final Windows and macOS report](windows-macos-final-20261030.md)
links every completed follow-up run, including combinations added
since the baseline table below.

| File | Target | System |
|------|--------|--------|
| `qt4-win-i386-win95-qemu-20261015.json` | Qt 4 Windows i386 | Windows 95 OSR2 (QEMU) |
| `qt4-win95-openssl102u-qemu-20261002.json` | Qt 4 Windows i386 | Windows 95 OSR2 (QEMU), 24-application suite |
| `qt4-win98se-vmware-20261010.json`, `qt4-nt4-sp6a-vmware-20261010.json`, `qt4-win2000-vmware-20261010.json` | Qt 4 Windows i386 | Windows 98 SE, NT 4.0 SP6a, 2000 (VMware) |
| `qt4-win-i386-win11-vmware-20261030.json`, `qt4-win-amd64-win11-vmware-20261030.json` | Qt 4 Windows i386, amd64 | Windows 11 (VMware) |
| `qt4-linux-i386-sarge-qemu-20261013.json` | Qt 4 Linux i386 | Debian 3.1 Sarge (QEMU) |
| `qt4-sarge-public-sdk-qemu-20261002.json`, `qt4-sarge-desktop-20261002.json` | Qt 4 Linux i386 | Debian 3.1 Sarge (QEMU, desktop) |
| `qt4-macos-i386-tiger-qemu-20261015.json` | Qt 4 macOS i386 | Mac OS X 10.4.10 (QEMU, Core Duo) |
| `qt4-tiger-i386-suite-20261003.json` | Qt 4 macOS i386 | Mac OS X 10.4.10 (QEMU), 24-application suite |
| `qt4-macos-ppc-jaguar-10.2-qemu-20261014.json`, `qt4-macos-ppc-jaguar-10.2.8-qemu-20261014.json`, `qt4-macos-ppc-tiger-qemu-20261014.json` | Qt 4 macOS PowerPC | Mac OS X 10.2, 10.2.8 and 10.4.10 (QEMU, G4) |
| `qt4-jaguar-suite-20261005.json` | Qt 4 macOS PowerPC | Mac OS X 10.2 and 10.2.8 (QEMU, G3) |
| `qt4-linux-amd64-centos-5-qemu-20261011.json` | Qt 4 Linux amd64 | CentOS 5.11 x86_64 (QEMU) |
| `qt4-linux-amd64-debian-4-qemu-20261011.json` | Qt 4 Linux amd64 | Debian 4.0 etch amd64 (QEMU) |
| `qt4-linux-amd64-debian-13-docker-20261011.json` | Qt 4 Linux amd64 | Debian 13 (container) |
| `qt4-linux-i386-{ubuntu-16.04-i386,debian-12-i386}-docker-20261011.json` | Qt 4 Linux i386 | Ubuntu 16.04 i386, Debian 12 i386 (containers) |
| `linux-forward-20261010.json` | Qt 4 and Qt 5 Linux amd64 and i386 | CentOS 7, current distributions, 32-bit Ubuntu 16.04 and Debian 12 (containers) |
| `qt5-win-i386-xp-sp3-vmware-20261030.json` | Qt 5 Windows i386 | Windows XP SP3 (VMware) |
| `qt5-win-amd64-win11-vmware-20261030.json` | Qt 5 Windows amd64 | Windows 11 (VMware) |
| `qt5-linux-amd64-lucid-vmware-20261028.json` | Qt 5 Linux amd64 | Ubuntu 10.04.4 (VMware) |
| `qt5-linux-amd64-{centos-7,debian-13}-docker-20261030.json` | Qt 5 Linux amd64 | CentOS 7, Debian 13 (containers) |
| `qt5-linux-amd64-debian-13-media-docker-20261028.json` | Qt 5 Linux amd64 | Debian 13 with the media libraries (container; earlier build) |
| `qt5-linux-i386-{ubuntu-10.04-i386,ubuntu-16.04-i386,debian-12-i386}-docker-20261028.json` | Qt 5 Linux i386 | Ubuntu 10.04 i386, Ubuntu 16.04 i386, Debian 12 i386 (containers) |
| `qt5-linux-arm64-{ubuntu-14.04-arm64,debian-12-arm64}-docker-20261028.json` | Qt 5 Linux arm64 | Ubuntu 14.04 arm64, Debian 12 arm64 (containers, emulated) |
| `qt5-macos-amd64-snowleopard-vmware-20261030.json` | Qt 5 macOS amd64 | 10.6.3 (VMware) |
| `qt5-macos-amd64-lion-vmware-20261030.json` | Qt 5 macOS amd64 | 10.7.5 (VMware) |
| `qt5-macos-amd64-highsierra-vmware-20261030.json` | Qt 5 macOS amd64 | 10.13.6 (VMware) |
| `qt5-macos-i386-snowleopard-vmware-20261030.json` | Qt 5 macOS i386 | 10.6.3 (VMware) |
| `qt5-macos-i386-lion-vmware-20261030.json` | Qt 5 macOS i386 | 10.7.5 (VMware) |
| `qt5-macos-i386-highsierra-vmware-20261030.json` | Qt 5 macOS i386 | 10.13.6 (VMware) |
| `qt6-win-amd64-win7-vmware-20261030.json`, `qt6-win-amd64-win11-vmware-20261030.json` | Qt 6 Windows amd64 | Windows 7 SP1 (VMware); Windows 11 (VMware) |
| `qt6-linux-amd64-{centos-7,debian-13}-docker-20261030.json` | Qt 6 Linux amd64 | CentOS 7, Debian 13 (containers) |
| `qt6-linux-centos7-mint223-vmware-20261006.json` | Qt 6 Linux amd64 | Linux Mint 22.3 (VMware) |
| `qt6-linux-arm64-{centos-7-arm64,debian-12-arm64}-docker-20261014.json` | Qt 6 Linux arm64 | CentOS 7 aarch64, Debian 12 arm64 (containers, emulated) |
| `qt6-macos-amd64-highsierra-vmware-20261030.json` | Qt 6 macOS x86_64 | macOS 10.13.6 (VMware) |

The [2026-11-10 modern-C++ follow-up](modern-cpp-behavior-20261110.md) records
the shared 25-check required C++23 run, six LLVM 21 target builds, Qt SDK
integration and legacy-standard compatibility. Historical 16-check results
remain unchanged.

## Historical commit identities

CI runs and result records dated before 2026-12-12 were produced on the commit
IDs listed in [commit-map-20261212.tsv](commit-map-20261212.tsv). Its two columns
map the original post-v0.3.0 history to the rewritten source commits. The
[supplemental source map](source-map-20261212.tsv) resolves two historical
producers from retired branches: one has identical implementation files on
main; the other is retained as a provenance parent without changing main's
implementation. These mappings do not describe new SDK builds or native runs.

Content hashes, original Git tree/blob IDs, image identities and native results
remain the recorded inputs. A rewritten commit can have a different whole-tree
ID because its documentation changed; implementation files of every recorded
producer remain byte-identical. CI head IDs continue to identify the original
runs, and the maps do not replace their statuses or artifacts.

The [original iOS snapshot](ios-qualification-20261207.json) is a hash-bound
LF/CRLF baseline consumed by the native-expectation tests. Its bytes and original
source IDs are intentionally unchanged; use the maps to resolve those IDs.
The original `docs/ios-examples.md` input hash in the modern libc++ record also
refers to its historical version, before the final documentation update.
