# Qt 5.15.19 for Windows

| Target | Image | Floor | Toolchain |
|--------|-------|-------|-----------|
| `make qt5-win-i386` | `qt5-win-i386-llvm21` | Windows XP SP3 | Clang 21.1.8, compact Longreach CRT, system MSVCRT |
| `make qt5-win-amd64` | `qt5-win-amd64-llvm21` | Windows XP x64 SP2 | same |
| `make qt5-win-arm64` | `qt5-win-arm64` | Windows 10 on ARM | LLVM-MinGW 20241217 (UCRT, clang 19) |

`make qt5-win-i386-examples` copies the test suite
built in the image to `artifacts/tests-<image>/`.

## Windows XP

`patches/qt5/windows` 05-17 lower Qt to the XP API level and resolve every
Vista and Windows 7 API Qt calls at run time: the file dialog (IFileDialog on
Vista and later, the legacy dialog on XP), touch (WM_TOUCH from Windows 7),
the tray icon (NOTIFYICON v4 or the v3 callbacks), DPI, DWM, the Vista style,
`GetTickCount64`, `CancelIoEx`, interface enumeration without the LUID APIs,
QProcess pipes, QCollator's numeric mode. One binary runs on XP through
Windows 11 and takes the modern path on the newer systems.

The toolchain is chosen for XP too: MinGW-w64 runtime v5 (newer runtimes
import Vista-only CRT functions), OpenSSL 3.5.7 built with `no-async` and
`_WIN32_WINNT=0x0501` (no fiber APIs), desktop OpenGL (`-opengl desktop`;
ANGLE's D3D11 path does not exist on XP), and `-static-runtime`, so
applications need no MinGW DLLs.

The arm64 target applies the same patches; on Windows 10 every runtime check
finds the newer API. It uses Schannel instead of OpenSSL and disables Qt
Quick's D3D12 backend (its shaders need Microsoft's `fxc`) and the MapboxGL
geoservices plugin (clang 19 rejects the boost and rapidjson it vendors).

## i386 with LLVM 21.1.8

The [shared XP Dockerfile](../../docker/qt5/windows/Dockerfile) uses
upstream Clang, LLD, compiler-rt and libc++. It takes
MinGW-w64 v5 headers and support from pinned sources and builds
static OpenSSL 3.5.7. The compact compatibility kit comes from
[public Longreach CRT](https://github.com/OpenKaryon/longreach-crt)
at the exact commit in [crt-source.json](../../scripts/build/qt5-windows-xp/h5/crt-source.json).
The build verifies its kit manifest and all installed file hashes.
It retains startup and selected MinGW compatibility functions. Prepare
`longreach-llvm:21.1.8-compiler` using the
[LLVM compiler instructions](qt5-linux.md#amd64-with-llvm-2118), then run
one build at a time.

```sh
make qt5-win-i386-examples PARALLEL_JOBS=4
```

`make qt5-win-i386` builds the SDK alone. The SDK installs to
`/opt/qt5-win-i386-llvm` in `qt5-win-i386-llvm21`. The examples go to
`artifacts/tests-qt5-win-i386-llvm21/`. The current recipe imports the OS
copy of msvcrt.dll. Do not distribute that DLL or add VC100 to the suite.
The export keeps the same nine common executables. Its h5/ directory
contains the audited ABI, Core, Widgets and C++23 probes, source identity,
link maps and kit manifest. Their hashes are in h5/SHA256SUMS.

The [build and run record](../results/qt5-win-i386-llvm21-xp-probe-20261112.md)
describes the C++23 and GUI results and the experimental filesystem limits.


## amd64 with LLVM 21.1.8

The amd64 profile shares the XP recipe and uses the 64-bit MinGW-w64 v5
sysroot and static OpenSSL build for AMD64. The example binaries
target subsystem 5.2 and use system msvcrt.dll with the separate t64o64,
88-byte-lconv compact kit. No VC100 runtime is supplied.

```sh
make qt5-win-amd64-examples PARALLEL_JOBS=3
```

Use `make qt5-win-amd64` for the SDK alone. Both targets use
`qt5-win-amd64-llvm21`, with the SDK in `/opt/qt5-win-amd64-llvm`.
The [build and run record](../results/qt5-win-amd64-llvm21-xp-20261112.md)
documents the runtime results on Windows 7, Windows 11 and Windows XP x64 SP2.
XP x64 SP2 passed all 25 required C++23 checks without skips and all eight
ordinary applications. The guest's OpenGL 1.1 driver skipped the Qt 5 scene
graph renderer check because it lacks the required graphics features.

The [AMD64 migration record](../results/qt5-win-amd64-llvm-migration-20261115.json)
records the fresh SDK and repeat guest run, including the PE 5.2
audit, both QtScript regressions and the strict C++23 results.

## arm64 with LLVM 21.1.8

Stage `qt6-win-arm64:llvm21-toolchain` as described in the
[Windows ARM64 toolchain build](../results/qt6-windows-arm64-llvm21-sdk-20261111.md#reproduce).

```sh
make qt5-win-arm64-llvm-examples PARALLEL_JOBS=3
```

`make qt5-win-arm64-llvm` builds the SDK alone. Both targets use `qt5-win-arm64:llvm21`
and install Qt to `/opt/qt5-win-arm64-llvm`. The Qt 5 ARM64 build retains Schannel
and its existing module set. The
[build record](../results/qt5-win-arm64-llvm21-20261112.md) lists the
compiled examples and the deferred Windows on ARM runtime checks.

## Historical results

The rebuilt i386 LLVM SDK passed all eight ordinary applications on Windows
XP SP3 in VMware, with 503 checks passed and 97 optional checks skipped.
The separate C++23 run passed all 25 required checks with zero skips. The
[migration record](../results/qt5-win-i386-llvm-migration-20261115.json)
includes executable hashes and per-application results. Windows ARM64
runtime validation remains deferred.

## Reproducing the earlier isolated H5 pilots

The [isolated H5 recipe](../../docker/qt5/windows/Dockerfile-h5) still accepts
a verified local named build context for historical reproduction.
The normal recipe above fetches and builds the pinned public CRT. H5 targets the OS copy of
`msvcrt.dll`. Do not distribute that DLL or add a VC100 runtime to the test
directory. This profile retains MinGW-w64 headers, startup, winpthreads and
selected compatibility sources. Clang targets i686 with SSE2 or x86-64.
Compiler-rt provides the stack probe. Host tools such as qmake still use the
Linux host compiler.

Supply the normal LLVM 21.1.8 compiler image and the pinned Qt, LLVM and
OpenSSL archives used by the regular Windows build. Place the MinGW-w64
5.0.3 source archive in `downloads/mingw-5.0.3.tar.gz` (SHA-256
`6102b5f9a1a3dbd622bca4aaa4d0c7e13c7921a76a86280b8c76129681b8e171`).
Use the public CRT commit from crt-source.json for both normal and named-context
builds. In a clean checkout mounted at /project with LLVM 21.1.8, run
python3 -B tools/build.py --output /output. Set H5_X86 and H5_X64 to
/output/h5-libs/xp-x86 and /output/h5-libs/xp-x64 respectively.
For XP x64 also run python3 -B tools/wcsnlen.py --output /output --target xp-x64.
Copy /output/wcsnlen/xp-x64/longreach-h5-wcsnlen.lib into the XP x64 kit.
The archive hash must match crt-source.json. Earlier private experiment
commits are not needed to build these public kits.
The earlier full H5 pilot fails the
[link map checks](../../scripts/build/qt5-windows-xp/h5/pe/README.md).

Each kit must contain
`libraries.json`, `link.rsp`, `lib/`, `include/` and `LICENSE`.
[The verifier](../../scripts/build/qt5-windows-xp/h5/abi/inspect_h5.py)
checks the manifest digest, inputs, link order and ABI.

```sh
docker buildx build --load --build-context h5kit="$H5_X86" \
    -f docker/qt5/windows/Dockerfile-h5 --target examples \
    -t qt5-win-i386-h5:pilot .

docker buildx build --load --build-context h5kit="$H5_X64" \
    --build-arg H5_ARCH=amd64 -f docker/qt5/windows/Dockerfile-h5 \
    --target examples -t qt5-win-amd64-h5:pilot .
```

Select `--target sdk` for the SDK alone. The examples stage writes the probes,
link maps, imports and application suite to `/out`. Run `probe.exe probe.exe`
from that directory on the guest, followed by `smoke.exe`, `widgets.exe` and
`cpp23.exe`. Each must exit with zero. Verify all C++23 results with
`scripts/tests/require-modern-cpp.py`. Run `smoke-runner.exe --release` in
`examples/` and keep its summary and skip counts. Check the actual guest
even when the static audit succeeds. XP lacks some newer exports and the
audit cannot resolve dynamically loaded procedures.

Both targets use 64-bit file offsets and MinGW 5. The i386 target uses
32-bit time, 48-byte `lconv` and PE 5.1. The amd64 target uses 64-bit time,
88-byte `lconv` and PE 5.2. Do not mix the kits. The probes
show explicit worker cleanup and shutdown after joining workers. This
experiment does not qualify arbitrary plugin lifetimes, other Windows
profiles or redistributable packages.

The Windows patches skip empty font foundries and query SAPI voice
attributes by name. Check widgets-gallery and multimedia-lab on both XP
and Wine. See the [H5 worker lifetime test](../../scripts/tests/qt-h5-threads/README.md)
for locale restoration, detach and owner shutdown.

## Limits

- On XP, QtDataVisualization's Surface view stays a placeholder when the
  OpenGL driver lacks the features it needs (Bars and Scatter work), and
  separate native Qt Quick windows are disabled in the gallery where they
  destabilise the old WGL path; their API checks still run.
- No QtWebEngine on any target.


## Compact CRT integration contract

See the [native locale and FILE boundary](windows-crt-boundary.md) for the
installed-header requirement, process-global locale scope and CRLF tests.
The filebuf layout changed. Rebuild libc++ and its consumers together.
Run the exported boundary.exe probe and the ordinary applications.
