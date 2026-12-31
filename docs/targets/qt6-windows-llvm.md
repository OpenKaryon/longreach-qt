# Qt 6 Windows amd64 LLVM profiles

## Upstream LLVM 21.1.8 SDK

The current `docker/qt6/windows/amd64/Dockerfile` cross-builds
Qt 6.8.5 with upstream Clang/LLD and the LLVM C++ runtimes. Its MSVCRT
headers and import libraries come from the pinned mingw-w64 13.0.0 sources.
The target is Windows amd64 with a Windows 7 SP1 floor.
It builds the compact [public Longreach CRT](https://github.com/OpenKaryon/longreach-crt)
at the [locked commit](../../scripts/build/qt5-windows-xp/h5/crt-source.json).
The OS provides msvcrt.dll. Static OpenSSL 3.5.7 is the preferred TLS
backend and Schannel remains available. No Microsoft CRT is redistributed.
The ordinary examples target audits imports and link maps. It exports the
same nine common executables plus a separate h5/ evidence directory.
The sequential coordinator assembles these CRT inputs before the runtime.

Build the SDK and examples with `make qt6-win-amd64-examples
PARALLEL_JOBS=2`. For the sequential coordinator, stage the
[pinned sources](../../scripts/build/qt6-llvm-probes/inputs.json),
build the Linux amd64 LLVM SDK and run `make qt6-llvm-cross-host`.
From the repository root, with Docker idle:

```powershell
python scripts/build/qt6-llvm-sdk/run.py --target windows-amd64 --wait
```

The coordinator saves `qt6-win-amd64:llvm21` and checks C++17/20 and
required C++23 consumers in sequence. The PE import and subsystem audit
screens loader compatibility. A matching Windows host runs the console
checks and requires 25 PASS with zero FAIL/SKIP in C++23 mode. A Windows 7
SP1 runtime result requires its own guest run. The [SDK run report](../results/qt6-windows-amd64-llvm21-sdk-20261111.md)
includes both Windows guest runs.

## Historical LLVM-MinGW 19 consumer profile

The previous Windows amd64 SDK used LLVM-MinGW 20241217 / Clang
19.1.6 and libc++ with MSVCRT. The Dockerfile at commit `bd0cf0a9b86f` reuses that installed Qt
6.8.5 SDK and adds Git, Python 3, a native host compiler (for tools such as
protoc), and the pinned Kitware CMake 3.28.6 binary. Qt and LLVM are not
rebuilt or replaced. This is a historical recipe.

The SDK remains a Linux-hosted cross-compilation image that produces
native Windows PE executables; no LLVM VM or runtime compiler is needed
on the destination system.

### Build the historical profile

From the repository root, prepare the ordinary SDK and the existing pinned
CMake archive (`downloads/cmake-3.28.6-linux-x86_64.tar.gz`, SHA256
`931e3c0d546ee03ca72bb147ccd9b49e3b6252f765f66bf21b9d165519940458`):

```sh
make -j1 qt6-win-amd64 PARALLEL_JOBS=4
python scripts/fetch/fetch.py \
  https://github.com/Kitware/CMake/releases/download/v3.28.6/cmake-3.28.6-linux-x86_64.tar.gz \
  downloads/cmake-3.28.6-linux-x86_64.tar.gz \
  931e3c0d546ee03ca72bb147ccd9b49e3b6252f765f66bf21b9d165519940458
git show bd0cf0a9b86f:docker/qt6/windows/amd64/Dockerfile-llvm |
  docker build --progress=plain -f - -t qt6-win-amd64:llvm19-pilot .
```

Host build packages use the repository's Debian snapshot setup. The
compiler and Qt come from `QT6_WINDOWS_BASE_IMAGE` (default
`qt6-win-amd64`); use the recorded image identity when reproducing a run.
The Docker directory contains only Dockerfiles; helpers live in scripts/.

### Historical sequential checks

After the image build finishes:

```sh
mkdir -p artifacts/tests-qt6-win-amd64-llvm19
docker run --rm --pull never --cpus 4 --memory 8g --network none \
  --entrypoint /bin/bash \
  --mount type=bind,src="$PWD",dst=/src,readonly \
  --mount type=bind,src="$PWD/artifacts/tests-qt6-win-amd64-llvm19",dst=/out \
  qt6-win-amd64:llvm19-pilot /src/scripts/tests/qt6-win-amd64-llvm/build-suite.sh
```

This builds all eight ordinary applications and smoke-runner in C++23
mode, a separate experimental console self-test, and ordinary/experimental
QtCore-only language probes. The PE import/subsystem audit runs without
executing the cross-built programs. It screens known Windows 8+ loader
dependencies; it does not establish that an application works on Windows 7.

Then, on Windows, check the ordinary console first:

```powershell
python scripts/tests/qt6-win-amd64-llvm/run-suite.py --only qt-selftest
python scripts/tests/qt6-win-amd64-llvm/run-suite.py --only qt-selftest-experimental
```

The experimental executables use `-fexperimental-library` at compilation
and linking and `SMOKE_REQUIRE_CXX23=ON`. All 25 shared modern-C++ checks
must PASS exactly once. Missing checks and modern-section SKIP fail;
unrelated Qt API SKIP is allowed only in the complete console run.

The Windows runner explicitly selects the native `windows` platform.
The suite contains Windows OpenGL checks that the offscreen backend
cannot provide; the runner does not offer that backend. It writes Qt diagnostics
to files, stops at the first failed process/check and restores its local
process error mode afterwards. Its child-process error handling uses
[SetErrorMode](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-seterrormode);
it does not change system-wide Windows Error Reporting settings.

Calling the runner without `--only` selects the full sequential application
set, followed by the separate experimental console and language probes.
Only do that after the single-console preflight passes. Source-built
consumers must compile their C++ dependencies with the
same LLVM-MinGW toolchain and compatible C++ library settings.

See the [recorded validation](../results/qt6-win-amd64-llvm-consumer-20261108.md)
for the exact native-runtime scope and consumer checks.


## Required C++23 behavior and legacy standards

The default self-test remains compatible with C++14; feature guards retain
named SKIP for unavailable language/library features. Qt 6 itself requires
C++17 or newer. `SMOKE_REQUIRE_CXX23=ON` is an explicit required run: select
`-DCMAKE_CXX_STANDARD=23`, and supply the experimental-library flag when using
libc++ 19. LLVM 21 probes use ordinary libc++ without that flag.

Run only these checks in the full console executable with `--modern-cpp`,
then gate its log:

```sh
python scripts/tests/require-modern-cpp.py modern-required.log
```

The gate requires every manifest check once, a C++23 language record and a
consistent summary. Use `--allow-other-checks` only for a complete Qt console
log, where unrelated Qt API SKIP is expected. The required modern-only run
always requires zero SKIP. See the [expanded behavior results](../results/modern-cpp-behavior-20261110.md).

## Experimental Windows 7 x64 build with Longreach CRT

The [H5 recipe](../../docker/qt6/windows/amd64/Dockerfile-h5) uses the same
host and pinned Qt inputs as the standard amd64 build. It uses separate build
caches and the system `msvcrt.dll`. The SDK retains the MinGW-w64 13 startup,
headers and support libraries, with compiler-rt and native Windows threads.

Use the public CRT commit recorded in crt-source.json.
In a clean checkout mounted at /project with LLVM 21.1.8, run
python3 -B tools/build.py --output /output and set H5_WIN7 to
/output/h5-libs/win7-x64-mingw13.
The [link map checks](../../scripts/build/qt5-windows-xp/h5/pe/README.md)
report MinGW formatting functions separately from the compact CRT.
The toolchain defines `LR_P3_LCONV` for the 152-byte locale structure.
Both time and file offsets are 64-bit. The XP x64 kit has a different layout.
Use the regular compiler, Qt host and cross-host image tags from this guide.

```sh
docker buildx build --load --build-context h5kit="$H5_WIN7" \
    -f docker/qt6/windows/amd64/Dockerfile-h5 --target examples \
    -t qt6-win-amd64-h5:pilot .
```

Select `--target sdk` for the SDK alone. The examples stage verifies the
kit manifest, ABI tags, link map, stack probe, TLS directory and PE imports.
From `/out`, copy the four probes and `examples/` to a Windows 7 SP1 x64 VM.
Run `probe.exe probe.exe`, `cpp23.exe`, `smoke.exe` and `widgets.exe`, then
`smoke-runner.exe --release` in `examples/`. Check the C++23 log and individual
results. A successful link alone cannot establish compatibility.

### Optional H5 TLS backend for Wine

The default H5 SDK uses Schannel. Wine 8.0 does not implement
[BCryptEnumContextFunctions](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/bcrypt/bcrypt_main.c)
or server-side [Schannel AcceptSecurityContext](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/secur32/schannel.c).
With Schannel alone the cipher list is empty and the verified loopback
test times out. The Windows patches also stop enumeration at S_FALSE
in Network List Manager and read named SAPI attributes directly.

To exercise TLS in Wine, provide the same pinned
`downloads/openssl-3.5.7.tar.gz` as for Qt5 XP. Build the optional SDK
under a distinct tag. Its static OpenSSL plugin becomes Qt's preferred
backend, including when those executables run on native Windows. Both
backends remain available. No extra OpenSSL DLL is required.

```sh
docker buildx build --load --build-context h5kit="$H5_WIN7" \
    -f docker/qt6/windows/amd64/Dockerfile-h5 --target examples \
    --build-arg H5_TLS=openssl -t qt6-win-amd64-h5:wine .
```

Run the same eight programs with `smoke-runner.exe --release` in a
64-bit Wine prefix with a display and Vulkan ICD. Require a passing
`net/tls-loopback-handshake`, an OpenSSL 3.5.7 session with VerifyPeer
and the explicit fixture CA, and a passing `ssl/ciphers`. Record graphics
skips separately. Retain the native Windows 7 Schannel run as a separate
release check. See the [H5 worker lifetime test](../../scripts/tests/qt-h5-threads/README.md)
for the cleanup contract.


## Compact CRT integration contract

See the [native locale and FILE boundary](windows-crt-boundary.md) for the
installed-header requirement, process-global locale scope and CRLF tests.
The filebuf layout changed. Rebuild libc++ and its consumers together.
Run the exported boundary.exe probe and the ordinary applications.
