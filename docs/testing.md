# Testing

## The suite

`tests/` holds eight applications and a runner, one directory each, listed in
`tests/expected-apps.txt`. The Qt 4, 5 and 6 desktop targets build all of them:

| Application | What it checks |
|-------------|----------------|
| `qt-selftest` | the non-visual modules: core, I/O, serialization, images, networking (TLS loopback included), SQL, XML, scripting, concurrency, sensors, serial, Bluetooth, positioning, D-Bus and the rest |
| `widgets-gallery` | widgets, item views, dialogs, tray, clipboard, styles, accessibility; on Qt 4 also Qt3Support and the Qt 4-only API |
| `graphics-gallery` | QPainter, images, a shaped window, animations, SVG |
| `painting-lab` | raster, text, alpha, print preview |
| `multimedia-lab` | Qt 5/6 player, camera and audio; Qt 4's low-level audio and video classes |
| `gl-heavy-gallery` | Qt3D, Charts and DataVisualization on Qt 5/6; QtOpenGL on Qt 4 |
| `quick-qml-gallery` | QML and Qt Quick 2 on Qt 5/6; QtDeclarative (Quick 1) on Qt 4 |
| `network-gui` | TCP, UDP, HTTP, SSL, WebSockets where present |
| `smoke-runner` | runs the others with `--selftest` and writes `smoke-report.txt` |

Each application has `--selftest`: it runs its checks, prints `PASS`, `FAIL`
or `SKIP` per check and a summary line, and exits non-zero on a failure. A
check that needs something the system does not have (a camera, a printer, a
newer OS) reports SKIP. `smoke-runner [--timeout=N] [--reverse] [--only=APP]
[--gui]` runs them in turn; it fails on a non-zero exit, a crash, a timeout or
a FAIL line. Messages that are expected noise on minimal systems are listed
in [expected-smoke-warnings.md](expected-smoke-warnings.md).

Qt 5 and Qt 6 build the suite with CMake (`scripts/build/tests.sh`; the
configure step fails if an application of `expected-apps.txt` cannot be
built, unless the licence profile leaves it out). Qt 4 builds it with qmake
from `<app>/<app>.pro` (`scripts/build/qt4-tests.sh`, which checks the same
list). Where a module is newer than Qt 4 the application uses the
period-equivalent one, so every generation produces the same names.

The Qt 5 SDK images and qt4-win-amd64 build the suite in their final stage,
which proves the installed SDK stands on its own; the other Qt 4 targets build
it in `make <target>-examples`. That target puts the
binaries in `artifacts/tests-<image>/` for every target, with a
`manifest.json`, except Qt 4 macOS: application bundles in a tar.gz with
`build-inputs.json` and `macho-audit.json`.

## C++ language and library checks

`qt-selftest` includes 16 named checks for C++14, C++17, C++20 and C++23.
They exercise generic lambdas, structured bindings, folds, optional values,
string views, concepts, spans, ranges, threads, stop tokens/callbacks, formatting, constant
evaluation, expected values, byteswapping, range conversion and printing.
The language mode, feature-test macros and header availability decide
which code is compiled. An unavailable facility produces a named SKIP.

For a CMake suite build, `-DCMAKE_CXX_STANDARD=23` selects C++23.
Without an explicit setting, the existing default is retained and Qt
can raise it to the version it requires. Qt 4's qmake build keeps C++14.
Selecting a newer mode requires a compiler that accepts that language
mode; unavailable library facilities still produce SKIP. [toolchains.md](toolchains.md) lists the current compilers.

The Linux amd64 [LLVM pilot script](../scripts/tests/qt6-linux-amd64-llvm/run-suite.sh)
also builds and runs the complete console `qt-selftest` separately with
`-fexperimental-library` at compile and link time. This exposes libc++ 19's
experimental `std::jthread` and `std::stop_token`. Both named checks must
report PASS in that run: a SKIP fails the script. The ordinary run retains
its original flags and SKIP behaviour. No Qt/LLVM rebuild is needed.

## Mobile smoke tests

On Qt 4 Android 1.6, separate APKs exercise QtCore, the strict C++23 suite and
shared application tests. The JNI adapter calls the same `qt-selftest`,
Graphics Gallery, Network GUI and Painting Lab entry points used by the
desktop suite. The host runs each APK sequentially and retrieves the
report from app-private storage. Follow the
[build and run guide](targets/qt4-android-donut.md) and see the
[Android 1.6 example results](results/qt4-android-donut-examples-20261117.md).

The mobile graphics smoke test uses a small scene from the gallery. On
Qt 4, [MobileSmoke.qml](../tests/quick-qml-gallery/qml_qt4/MobileSmoke.qml)
loads from the gallery's resources and uses the same switch component as
its Controls page. The test checks the first rendered frame, a tap
delivered through the native app, and a redraw with preserved state
after the app resumes. The runner also opens the full shared gallery
in a launcher Activity and taps through to the second Controls page.

Qt 5 Android 2.3.3 uses the actual QtActivity and shared Qt SDK. Its
[build and run guide](targets/qt5-android-gingerbread.md) covers all eight
common applications, strict C++23 checks in both selftest profiles and
Widgets/QML gallery rendering. The core and extended selftest APKs partition
the existing Qt check groups to fit Gingerbread's 96-DSO process limit;
the desktop/full profile still runs their union. All 25 C++23 checks are
mandatory with zero skips in both Android profiles. These runs use the
headless emulator serially and save reports and PNGs in app-private storage.
See the [original SDK results](results/qt5-android-gingerbread-sdk-llvm21-20261117.md)
and the [fresh ARMv7 result](results/qt5-api10-armv7-qualification-20261124.md)
with all 13 smoke profiles, clean observed exits and explicit native sensor limits.

Use the same visual and lifecycle checks when an iOS target is available.
Packaging, launching the app and retrieving its report belong to each
platform's runner.

## Coverage

`scripts/tests/check_coverage.py` compares the Qt classes the suite references
with each version's public API (`scripts/tests/qt-api-classes*.txt`,
regenerated from a Qt source tree by `make regen-db`). Only sources a
version's build compiles count for it, and API no Longreach Qt target can reach
(Qt for Embedded Linux, Symbian and Windows CE on Qt 4, QNX transports,
Android, internal Wayland plugin classes) leaves the denominator with a stated
reason. Today all three generations are at 100%:

```sh
python scripts/tests/check_coverage.py          # per module, all three
python scripts/tests/check_coverage.py --gate   # CI: fails below 95% on the worst
```

## Running on a target

`scripts/run/run.py` copies a suite to a machine, checks it by SHA256, runs
`smoke-runner`, fetches the logs and writes a result in the format of
[results/](results/):

```sh
python scripts/run/run.py --suite artifacts/tests-qt5-linux-amd64-llvm21 --host docker:centos-7
python scripts/run/run.py --suite artifacts/tests-qt4-win-i386-llvm21 --host windows-xp --json docs/results/<name>.json
```

`docker:<distro>` hosts are built in: a stock container of CentOS 7,
Ubuntu 16.04, 18.04 or 24.04, Debian 13, Fedora or Arch, 32-bit Ubuntu 16.04
or Debian 12, or arm64 CentOS 7, Ubuntu 14.04, 16.04 or Debian 12 under
emulation, with the
libraries a desktop has and Xvfb. `qemu:<distro>` boots an old
distribution's userland in QEMU under a current kernel, for systems a
container host cannot run (64-bit glibc before 2.14 needs the vsyscall page,
which current kernels leave out): `qemu:centos-5-x86_64`, `qemu:debian-4-amd64`. Other hosts are described in
`scripts/run/hosts.local.json` (copy `scripts/run/hosts.example.json`; the file
is not tracked): `ssh` for Linux and macOS machines, `vmware` (vmrun) for
Linux and Windows guests, `virtualbox` for Linux guests (VBoxManage).
SSH, VMware and VirtualBox create a fresh subdirectory under the configured
guest `dir` for each run. On Unix, use an absolute path (default
`/tmp/qtkit-run`). Existing files in the parent directory are preserved.
A previous report cannot be accepted after a launch failure. Completed guest run
directories can be removed when their logs are no longer needed.
A guest password is read
from the environment variable the host names, or asked for; it is never
written down.

`scripts/tests/linux-forward-check.py` runs the Linux suites on every
distribution at once and writes `docs/results/linux-forward-<date>-<run-id>.json`.
Each invocation uses a fresh log tree and requires every expected application,
a successful runner exit and a complete dependency check.

The old systems themselves (Windows 95, Mac OS X 10.2, Debian Sarge) were
installed and driven with tools that are specific to one lab and are not part
of Longreach Qt; [platforms](platforms.md) records what was run where.

## Tooling regressions

```sh
python3 -m unittest discover -s scripts/tests -p test_tooling.py
```

These lightweight checks use temporary files and mocked backend commands;
they start no builds, containers or guests. They cover source archives,
consumer build settings, fresh VMware reports, VirtualBox arguments and
the package configuration for the Linux forward matrix.

## CI

`.github/workflows/repository-checks.yml` checks every push: Python syntax,
the lightweight tooling regressions above,
the coverage gate, the licence matrix, and `scripts/audit/repo_scan.py
--spdx` (an SPDX line in every source file; no host paths, e-mail addresses,
private keys, passwords or torrent links). Building the SDKs takes hours per
target and is not part of CI.

The [Qt 6 API21 Android suite](targets/qt6-android-lollipop.md) runs strict
C++23 (25/25, no SKIP), all eight ordinary APKs, Widgets and QML rendering
sequentially on Android 5.0.2/ARMv7. Its eleven-case collector binds reports
to the current APK hashes and rejects fatal errors during native cleanup.

## Desktop release evidence

Use a fresh export from a clean checkout and a new output directory. For example,

    python scripts/run/run.py --release --suite artifacts/tests-qt5-linux-amd64-llvm21 --host <configured-guest> --out <new-directory>

The runner derives the target from manifest.json. The SDK and examples receipts
must identify the same clean Git revision and the full immutable image IDs.
An examples image must identify the SDK used to build it. Older unlabelled
images remain diagnostic inputs. Preserve the export manifest, SHA256SUMS,
smoke-checksums.log, smoke-report.txt, runner-exit.txt, smoke-release.txt,
smoke-cpp23.log and result.json together. The guest verifies the files before
launch. Windows VMware and the Qt 4 legacy Mac bundles over SSH use host
readback. The latter returns the unpacked files for SHA256 comparison before
launch, so stock Jaguar and Tiger need no guest SHA256 utility. Other SSH
targets need sha256sum or shasum. Docker results record the resolved local
image ID and available repository digests in guest.container. Package
repositories used inside that image can still change.

The separate Qt 4 Sarge QEMU suite writes sarge-evidence.json after a
successful full run. Retain qemu.log, cxx23.log, elf-audit.json and the
export manifest with it. The receipt binds their hashes and the executable
inventory. A missing manifest leaves the run unbound. This diagnostic
receipt cannot substitute for a --release result.

The release run requires all
profile applications and 25 modern C++ checks. Qt 4 uses the strict C++23
companion. Run gallery probes separately with a single supported application
and --app-arg=--gallery-selftest. The child saves and decodes a PNG. A valid
artifact marker confirms the I/O path only. Inspect image quality separately.
