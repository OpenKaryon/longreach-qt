# Getting started

## Host requirements

- Docker with BuildKit (Docker Desktop on Windows or macOS, Docker Engine on
  Linux), able to run `linux/amd64` containers; `linux/386` and `linux/arm64`
  targets run under the emulation Docker Desktop ships, or binfmt/QEMU on Linux.
- GNU make and Python 3.11 or newer on the host. On Windows the Makefile works
  from Git Bash with make installed.
- Disk: about 30 GB free for one target (a Qt source tree, its build tree and
  the Docker layers), 400 GB or more to build every target. Memory: 16 GB;
  linking the large Qt modules can take more than 1 GB per compiler job, so
  cap the jobs with `PARALLEL_JOBS` on smaller machines.
- Network access for the first build of each target: the inputs are fetched
  once into `downloads/` and checked against their pinned SHA256.

Source archives work without a `.git` directory. Incremental build
fingerprints use Git inventory in a checkout and the shipped files in
an archive, excluding local build/download outputs and cache files.

## Building an SDK

```sh
make qt5-linux-amd64
```

builds `qt5-linux-amd64-llvm21` with the compiler and static Qt under
`/opt/qt5-linux-amd64-llvm`. Run `make qt5-linux-amd64-examples` to build
and export the examples to `artifacts/tests-qt5-linux-amd64-llvm21/`.
The names of every target are on the
[target pages](targets/); `make -n <target>` shows what it would do. The
Makefile holds the shared settings; each generation's inputs, images and
targets are in `mk/qt4.mk`, `mk/qt5.mk` and `mk/qt6.mk`.
Android is integrated through `mk/android.mk`: see the
[Android target matrix and phase settings](android-build.md). For example,
`make qt4-android-arm64` builds the SDK and
`make qt4-android-arm64-examples` consumes that ready SDK and packages APKs.
Android has only this pair of make targets; use the Android runners for
execution. Android currently requires Windows and PowerShell 7; the old
API4 ARM recipe remains
the separate `qt4-android-arm-legacy` combined build/package target.

For desktop targets, `make <target>-examples` (`make qt5-win-i386-examples`) builds the SDK only
when one of its own inputs changed, and then builds the test applications
into `artifacts/tests-<image>/`. The image is labelled with a fingerprint of
what its `docker build` uses: the Dockerfile, the build arguments, the
files it copies (its own patch folders, scripts, downloads) and, for the
Qt 6 cross targets, the qt6-host image. A macOS patch rebuilds the macOS
images only; edits elsewhere in the Makefile or in `scripts/build/` that do
not reach a build rebuild nothing (`python scripts/build/ensure-image.py
--image I --target T --print` shows a target's fingerprint).
`make build-<target>` does the first half alone. `FORCE=1` rebuilds the
image anyway, `NO_CACHE=1` rebuilds it without the Docker cache.

`make build-all-examples` prepares every SDK and its applications
(`make build-all`: SDKs alone) after asking whether to
start (`YES=1` does not ask). Up to `BUILD_ALL_JOBS` targets build at once:
no more than Docker's memory holds at about 2 GB per compiler job
(`PARALLEL_JOBS` 6 makes 12 GB a build, so a 31 GB Docker VM runs two), one
start every five minutes and only while 12 GB is free. The failed ones are
built again one at a time, and the logs and a summary go to
`build/build-all-<time>/`. One build runs on a machine at a time: a second
`make build-all` or `make build-<target>` started next to one stops with an
error, so several targets at once are one build-all with `BUILD_ALL_JOBS`.
A plain `make <target>` stops in the same way, but does not keep a build
started after it out.
`BUILD_ALL_ARGS` passes more options to `scripts/build/build-all.py`
(`--only`, `--skip`, `--min-free-gb`, `--gb-per-job`, `--start-gap`, `--retries`; see its
`--help`).

Useful variables:

Android uses `ANDROID_PARALLEL_JOBS=2` rather than the desktop default of six,
and runs alone in batch builds. Its `-examples` target never builds an SDK
implicitly; batch examples explicitly schedule SDK then applications and APK
packaging. Individual script phases remain available for reusing outputs.
Existing SDK tags and output paths are kept.

| Variable | Default | |
|----------|---------|---|
| `PARALLEL_JOBS` | 6 | compiler jobs inside the build |
| `LICENSE_PROFILE` | `gpl-enabled` | `lgpl-friendly` leaves out the GPL-only Qt modules, on the Linux Qt 5/6 targets ([licensing](licensing.md)); another profile is added to the image name (`qt5-linux-amd64-llvm21-lgpl-friendly`) |
| `QT4_VERSION` | 4.8.7 | fixed by the Qt 4 SDK recipes |
| `QT5_VERSION`, `QT6_VERSION` | 5.15.19, 6.8.5 | another version also needs its `*_SHA256` (and patches that apply to it) |
| `QT5_MACOS_TARGET_AMD64` | 10.6 | a higher Qt 5 macOS deployment target leaves out the static OpenSSL and libc++ the old systems need |
| `QT6_SOURCE` | | a Qt 6 source archive of your own, for LTS releases not yet public |

## Using an SDK

Run your build inside the image, with your sources mounted:

```sh
make qt5-win-i386
docker run --rm -v "$PWD:/src" -w /src qt5-win-i386-llvm21 \
    'mkdir -p build && cd build && qmake ../app.pro && make -j8'
```

The Qt 5 Windows x86 and x64 images use `bash -c`. Pass the shell command
as one argument. To use the same invocation across SDKs, select the shell
explicitly with `docker run --rm --entrypoint /bin/bash … IMAGE -c '…'`.

Qt 4 and Qt 5 SDKs carry qmake (configured for the target: `qmake` in the
image cross-compiles); Qt 5 and Qt 6 SDKs work with CMake through the
toolchain files under `cmake/`. `scripts/build/qt6-build-project.py` builds a
CMake project against a Qt 6 image. Its `--jobs N` limits both SDK
preparation and the application build. Use an empty output directory
for each invocation. Linux ELF executables and macOS bundles are exported
from nested CMake directories as well as the root. Missing applications
and duplicate export names stop the export.

Qt libraries and the selected plugins are linked statically. Applications
still depend on the target system libraries. Current
[Qt 5 Windows i386/amd64](targets/qt5-windows.md) and
[Qt 6 Windows amd64](targets/qt6-windows-llvm.md) recipes use compact Longreach
CRT with the OS copy of `msvcrt.dll`, without an extra Visual C++ runtime.
Do not redistribute the system DLL.
The [Qt 4 Windows x64 SDK](targets/qt4-windows.md#windows-xp-x64-sp2)
still requires the 64-bit Visual C++ 2010 runtime (`msvcr100.dll`), supplied
separately before launching the tests. Earlier archived SDKs keep the
runtime requirements recorded in their original manifests.

For smaller binaries, consider `-Wl,--gc-sections` on Linux and Windows
and `-Wl,-dead_strip` on macOS. Check the resulting dependencies against
the target's minimum system.

## Images and tags

Image tags can differ from make targets. For example, `make qt4-win-i386`
produces `qt4-win-i386-llvm21`. A non-default license profile on Linux
can add a further suffix, as in `qt5-linux-i386-llvm21-lgpl-friendly`.
Use `python scripts/build/build-all.py --list` to see the output directories.
The published 0.3.0 pre-release contains source only.
[releasing.md](releasing.md) describes the scope of future SDK publication.

## Cleaning up

`downloads/` holds every fetched input and can be deleted; it is refilled on
the next build. `make prune-cache` drops the Docker build cache and dangling
images, `make clean` removes `build/` and `artifacts/`. `make image-sizes` lists the kit's images and their
sizes.
