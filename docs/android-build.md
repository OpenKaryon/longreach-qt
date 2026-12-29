# Android through make and build-all

Each installed Android SDK has two make targets: the SDK itself and
`-examples`, which builds applications with a ready SDK and packages APKs.
Execution currently requires Windows, PowerShell 7, Python 3.11+, GNU make
and Docker with BuildKit. Set `ANDROID_HOME`, or pass
`ANDROID_SDK="C:/path/to/Android SDK"`. Packaging also needs the host JDK and
Android Build Tools described in the target guides.

`make help`, `make -n` and `build-all.py --list` do not build anything and
work without Android tools.

## Target matrix

| Qt | make architecture | Android ABI | API |
| --- | --- | --- | --- |
| 4 | `arm` | `armeabi` | 4 |
| 4 | `i386` | `x86` | 10 |
| 4 | `amd64` | `x86_64` | 21 |
| 4 | `arm64` | `arm64-v8a` | 21 |
| 5 | `armv7` | `armeabi-v7a` | 10 |
| 5 | `i386` | `x86` | 10 |
| 5 | `amd64` | `x86_64` | 21 |
| 5 | `arm64` | `arm64-v8a` | 21 |
| 6 | `armv7` | `armeabi-v7a` | 21 |
| 6 | `i386` | `x86` | 21 |
| 6 | `amd64` | `x86_64` | 21 |
| 6 | `arm64` | `arm64-v8a` | 21 |

Use these architecture names in make and build-all. ABI spellings belong
to the existing PowerShell `-Abi` parameter; they do not create make aliases.
The registry is `scripts/build/android_targets.py`.

The [Qt6/API21/x86 native checkpoint](results/android-qt6-api21-x86-20261210.md)
binds a fresh target SDK and eight rebuilt common apps to a complete11-case
run and a separate TTS boundary-v2 diagnostic. Other profiles remain separate.

```sh
make qt4-android-arm64                  # SDK only
make qt4-android-arm64-examples         # applications and ready APKs
```

Android has no `build-...`, `-package` or `-test` make aliases. Unlike
desktop examples, Android `-examples` requires a ready SDK and never builds
it implicitly. It runs the existing native examples phase, then packaging;
a failed native phase stops before packaging, and a packaging failure
fails the target. Existing generation, ABI and provenance checks remain.
It never launches an emulator.

Qt 6 SDK mode prepares its default native Linux host SDK using the existing
incremental make target. Selecting `ANDROID_HOST_IMAGE` requires that custom
host image to exist already. Examples mode never prepares a host SDK.
Direct PowerShell SDK mode retains its existing ready-host requirement.

Qt 4 API4 uses the configured static/raster installed SDK described in its
[target guide](targets/qt4-android-donut.md), including its explicit module and
resident-JNI limits. Prepare the pinned API4 input directory as that guide
requires; `ANDROID_INPUT` can select it for either SDK or examples mode.
`qt4-android-arm` uses image `longreach-qt4-android-donut-armeabi:llvm21` and
`artifacts/qt4-android-donut-sdk`, preserving the producer's existing defaults.

The original Qt 4 API4/`armeabi` recipe remains available separately as
`make qt4-android-arm-legacy`. It builds native probes and packages APKs
together, using the original downloaded inputs. It is not an installed SDK
and stays outside build-all; see its [own guide](targets/qt4-android-donut.md).

## Reusing native outputs and running APKs

The existing `scripts/build/qt<N>-android.ps1` interfaces remain available
for the individual `sdk`, `examples` (native-only), `package` and `test`
modes. For example, package already-built Qt 4 ARM64 applications without
recompiling them:

```powershell
./scripts/build/qt4-android.ps1 -Abi arm64-v8a -Mode package
```

The Android 15 x86_64 emulator rejected the default target 21 APKs during
ordinary installation. Compiling against API 35 does not change the APK
target. The additional variant keeps minSdkVersion 21 and uses targetSdkVersion 24.

### Two packages from one build

The release scheduler enables `ANDROID_PACKAGE_PAIR=1` for the six
`amd64` and `arm64` profiles. This produces **18 Android APK sets
from 12 SDKs**. Direct make and ordinary batch builds keep the existing
defaults. With a ready SDK, use this command for one pair.

```powershell
make qt6-android-amd64-examples ANDROID_PACKAGE_PAIR=1
```

If the default examples and target 21 APKs are already complete, skip
make and run the first command below. After either route, use `--check`
to revalidate both sets. Use `--root` for a custom primary output.

```powershell
python -B scripts/build/android_pair.py --target qt6-android-amd64
python -B scripts/build/android_pair.py --target qt6-android-amd64 --check
```

The second directory appends `-target24` to the primary output name.
Start with that path absent. Each attempt writes a separate
working directory ending in `-target24.partial-<id>`.
A failed attempt stays there for inspection. Only a verified pair is
renamed to the final path. Existing final sets are preserved.
The packager copies the
verified example inputs and SDK receipts, then invokes `-Mode package -TargetSdk24` without rebuilding Qt. It checks every signed APK with
aapt, compares the complete APK inventory, generation, SDK identity,
packaging inputs and each native library by SHA-256. The alternate
directory contains `apk-pair.json` with both APK hash lists and signing
input identities. Local debug keys can differ. Use clean installations
and keep the keys private.

### Compare one target 24 generation across Android versions

Keep the normal target 21 API 21 run separate. Run the full API 21
suite again against the sibling directory. The following example uses
the 32-bit Activity Manager helper on the x86_64 guest. For Qt5 change
`-QtMajor` and the paths. For Qt4 use
`./scripts/run/qt4-android-api21-suite.ps1 -Abi x86_64` with the same
output and run name options, omitting the helper.

```powershell
$base = './artifacts/qt6-android-lollipop-x86_64'
./scripts/run/android-api21-suite.ps1 -QtMajor 6 -Abi x86_64 -ActivityManagerAbi x86 -OutputDirectory "${base}-target24" -RunName control-24
```

After the control has finished, start a clean, disposable English API 35
x86_64 AVD. Substitute its serial, exact AVD name, expected SurfaceFlinger
renderer (`NVIDIA` or `SwiftShader`) and a new evidence directory.

```powershell
python -B scripts/run/android/api35.py --target qt6-android-amd64 --root $base --serial emulator-5554 --avd api35-clean --renderer SwiftShader --output ./artifacts/qt6-api35-run1
```

The runner checks the control report, APK and stdout hashes, and the
emulator identity. Each case uses ordinary install and removes its own
test app afterwards. Existing packages stop the run. The runner can
acknowledge the app's old-target notice and decline runtime permissions
for the test apps. It never grants permissions. Keep other work off this
AVD. Save `api35.json`, scoped logs and gallery captures outside Git.

Qt4 runs eight resident suites plus strict C++23. Bootstrap, Core and
the interactive Quick probe remain in the 12-case API 21 control.
Qt5 runs 13 cases and Qt6 runs 11, including natural process exit and
both galleries. Before uninstall, the runner links Activity Manager
launch and death events to a clean Zygote exit for the same PID and
checks the process list. Qt4 requires the original PID to remain alive.
The comparison preserves named outcomes except for
the documented Qt5 Vulkan improvement and the specific Qt5/6 speech
skip below. It records those changes. The ARM64 pair has an API 21
control only. Record results in the [package index](releases/android-packages.csv).
The API 35 comparison always retains `qualification=false`.

Record the exact APK hashes for each installation and launch. The 64-bit
packagers read the minimum and target from each signed APK with aapt and
store the common pair in `apk-manifest.json` under `apk_sdk`. A mixed set
cannot finish packaging. The API21 collectors preserve the case outcomes
but set `qualification` to false for target 24 and for older manifests
without recorded SDK levels. The target 24 option does not establish store
compatibility or replace testing the default APKs. For comparisons between
API 21 and 35, match each APK by SHA-256 and compare named results and
process outcomes. A matching total can hide a change from PASS to SKIP.
For example, the Qt5 Vulkan check passed on API 35 while its speech backend
check changed to SKIP, leaving the total number of passes unchanged.

The Qt6 example Activity sets `QT_ANDROID_NO_EXIT_CALL` before Qt starts.
After native main returns, QtActivity waits for the Qt thread and calls
`System.exit()`. Calling C `exit()` from the Qt thread can run ART finalizers
while other runtime threads still hold locks. On API 35 this aborted Network
GUI after all seven checks passed. Require the native result file, the
test report, a clean log and confirmed process exit. The Java exit code
alone cannot establish success.

For API 35 x86_64, record the renderer reported by SurfaceFlinger alongside
the emulator GPU option. Compare the same gallery APK on each renderer.
The emulator can report SwiftShader even when started with `-gpu swangle`.
The API21 runner options below apply only to their pinned emulator versions.

For a controlled Qt6 gallery comparison on Android 15 x86_64 with
Emulator 37.1.11, use a fresh AVD per run. Keep the APK, system image,
screen geometry, CPU count and RAM unchanged. Compare `-gpu swiftshader`
with `-gpu swiftshader -feature -GLESDynamicVersion`. The latter requested
OpenGL ES 2.0 in the guest. Confirm the effective version using
`adb -s <serial> shell dumpsys SurfaceFlinger` and inspect the first
OpenGL ES version in the GLES line. The underlying translator can
advertise a different version in parentheses.

Qt 6.8.5 uses fixed-index primitive restart on OpenGL ES 3.0. With
`Android Emulator OpenGL ES Translator (Google SwiftShader)` and
`OpenGL ES 3.0 (OpenGL ES 3.0 SwiftShader 4.0.0.1)`, this dropped triangles
from the header and Canvas. Both shader checks failed (pages 08 and 09).
Android patch 19 disables that feature in the GLES backend and its QRhi
capability report for this exact renderer and version. Other drivers keep
Qt's original settings.

On API 35 x86_64 the target 24 gallery went from 48/50 to 50/50 with
SwiftShader ES 3.0 after rebuilding QtGui. Check both shader outputs,
particles and all 14 screenshots with the release APK. The header should
have no diagonal gaps. A pass with ES 2.0 alone does not cover ES 3.0.

Android patch 20 disables tracked vertex arrays that the next graphics
pipeline no longer uses. The GLES encoder can otherwise read stale buffers
even when the active shader ignores them. Qt tracks locations 0 through
15. When a slot is disabled, the backend invalidates its cached vertex
buffer binding so returning to the earlier pipeline re-enables that slot.
It also disables the remaining tracked arrays at the end of a submission.

Run `python3 scripts/tests/android/test_android_gles.py` with g++ available
to check both patch bodies on the host. For the emulator run, record the
actual renderer, check the gallery frames and inspect the GLES encoder
log for out-of-bounds vertex reads. Confirm the application and emulator
exit status separately. A clean host run cannot establish emulator stability.

Run saved APKs through the existing runners, independently of make:

```powershell
./scripts/run/qt4-android-api21-suite.ps1 -Abi arm64-v8a -RunName arm64-run-1
./scripts/run/qt5-android-suite.ps1 -Abi x86 -RunName intel-run-1 -Emulator 'C:/path/to/ready/emulator-x86.exe'
./scripts/run/qt6-android-suite.ps1 -Abi x86_64 -RunName intel-run-1
```

For API 21 x86_64, the Qt5 and Qt6 runners also accept
[`-SingleCore` for Binder diagnostics](targets/android-artifacts.md#single-core-binder-diagnostic).
Use a distinct run name. The default uses two cores.

Runners accept Android ABI names from the table. Pass `-OutputDirectory`
when using a custom application output directory. Qt 4 uses `-Profiles`
for subsets; Qt 5/6 case selection and renderer diagnostics depend on the
selected runner/profile, as documented in the target guides. Subsets do
not qualify a complete suite. Use a new `-RunName` to preserve old evidence.

The recorded Qt 5 API10 x86 14/14 result used an already corrected classic
emulator. Select that existing executable with the runner's `-Emulator`
option to repeat that setup; it does not qualify the affected stock emulator.
No make target builds or patches an emulator.

### Optional GLES gallery rendering

The default `gl-heavy-gallery --selftest` case checks module APIs. To exercise
DataVisualization Bars, Scatter, Bars return and Qt3D rendering, select the
existing application's `--gallery-selftest` through the API21 runner:

```powershell
./scripts/run/android-api21-suite.ps1 -QtMajor 5 -Abi x86_64 -CaseNames gl-heavy-gui -Gpu on -RunName gl-render-1 -OutputDirectory "$PWD/path/to/completed/applications"
```

This opt-in case is supported by native API21 SDK profiles: Qt5 ARM64/x86_64
and Qt6 ARMv7/ARM64/x86/x86_64. It leaves the default suite unchanged and does
not qualify a complete suite. For x86/x86_64, `-Gpu on` selects SwiftShader;
these are software renderer results, not physical GPU qualification. Use
`-ActivityManagerAbi x86` only when required by the existing x86_64 guest's
Activity Manager helper; the application and APK ABI remain x86_64.

For Qt6 API21 ARMv7 and ARM64, `-Gpu swiftshader` selects the pinned
SDK Tools 25.2.5 emulator with software GLES. Leave the Qt Quick backend
at its default so the shader and particle pixel checks still run.
This diagnostic does not qualify the default GPU route or a physical GPU.

On Windows the launcher binds the emulator's EGL, GLES 1 and GLES 2
libraries from the verified Tools 25.2.5 kit for this option only.
The classic ARMv7 engine uses `lib/gles_swiftshader` and ARM64 uses
`lib64/gles_swiftshader`. The launcher restores the caller's environment
after starting the emulator. On ARMv7, the emulator banner and
`hw.gpu.mode` both reported SwiftShader even when the host NVIDIA driver
crashed. For diagnosis, check the loaded modules in the emulator process
against the prepared media inventory.

```powershell
./scripts/run/qt6-android-suite.ps1 -Abi armeabi-v7a -Gpu swiftshader -CaseNames qml-gui -RunName particles-1
```

The shared gallery's opt-in selftest enables Qt3D backend capability logs,
including the renderer's cached image-unit limit. Ordinary API selftests and
interactive gallery launches retain their default logging.

The collector requires exactly four named PASS results, no FAIL or SKIP, and
four complete PNGs with independently decoded dimensions and coloured geometry.
Ordinary SmokeReporter PASS lines contain only check names; optional native
statistics, when present, must also match the captured dimensions. Their hashes are bound to the case receipt alongside the native
report, exact APK, guest CPU and natural process exit. Renderer captures do
not establish that native window embedding, layout or interaction is correct;
those need separate screen inspection and UI checks. Raw PNGs remain local.

Qt6's common Qt3D image-unit capability patch avoids querying
`GL_MAX_IMAGE_UNITS` on ES2/ES3.0 and legacy desktop GL. Unsupported contexts
retain zero image units; supported core/ARB contexts retain their actual limits.
The pinned initialization-function control runs in CI with a recording provider;
it is separate from target rendering. Rebuild the installed SDK before rebuilding
the applications to use this patch. A source/CI result alone does not qualify
the gallery or change a recorded native FAIL.

## Batch builds

```sh
make build-all BUILD_ALL_ARGS="--only qt4-android-arm64"
make build-all-examples BUILD_ALL_ARGS="--only *-android-*"
python scripts/build/build-all.py --list --only '*-android-i386'
```

`build-all` includes the twelve installed-SDK profiles. `--only` and `--skip`
match their canonical names. SDK-only mode invokes each bare SDK target;
batch examples explicitly schedule SDK then `-examples`, producing APKs.
A failed step fails that target. Guests are never launched. Batch logs and summaries default to
`build/build-all-<timestamp>-<id>/`. Each profile keeps its APKs and reports under
`artifacts/qt<N>-android-.../`.
Image tags, installed prefixes and previous result records are unchanged.
API4 SDK repeats verify and reuse a matching installed generation; forced or
changed-source rebuilds preserve old metadata and failed attempts under
`sdk-attempts/`. A previous failed SDK attempt no longer blocks the fixed
artifact directory used by make and build-all.

Android jobs run alone even with `--jobs` / `BUILD_ALL_JOBS` greater than
one, protecting shared host tools; desktop parallelism is retained.
Standalone make commands participate in the machine build lock, in addition
to the Android artifact locks. Stop an emulator before compiling.

On non-Windows hosts, execution skips Android with an explanation; selecting
only Android fails before provisioning. Listing still shows all profiles.
Android currently supports only `LICENSE_PROFILE=gpl-enabled`; direct
targets reject other profiles and build-all excludes them with an explanation.
Qt versions remain pinned to their existing patch series.

## Pinned Windows host tools

Windows packaging and ADB clients use the profile in
[`android-windows-host-tools.json`](../scripts/fetch/locks/android-windows-host-tools.json):
Build Tools36.0.0, platform-tools37.0.1 and Eclipse Temurin21.0.11+10 x64.
The profile records versioned official archive URLs, archive SHA256 and the
expected347 installed runtime/compiler files. SDK-generated `package.xml`
and the JDK source archive are outside that executable input set.

Install/extract those releases into the selected Android SDK and JDK homes.
Set both `JAVA_HOME` and the compiler/runtime entries on `PATH` accordingly;
every actual selected JDK home must match the profile. On Windows, Java
launchers must be the pinned JDK `bin/java.exe` or `bin/javac.exe`: arbitrary
launcher wrappers are refused before execution. Portable non-Windows provenance
still records launcher-selected homes. No command silently installs, updates or
replaces host tools; archive URLs/hashes are installation provenance, not an
automatic provisioning recipe.
Packaging refuses different JDK/Build Tools/platform-tools bytes even when
version text or directory names match. The profile itself is bound to APK
provenance. Docker's Linux SDK compiler JDK is a separate pinned build input.

Windows Java launchers/homes are verified before the first settings/version
command; packaging's SDK inputs are checked before Java discovery. Expected
payload hashes and unexpected loadable siblings are checked in the selected
JDK, Build Tools and platform-tools roots; other SDK versions are separate.
Boot queries, the shared ADB constructor, direct exit queries and owned log
capture check the pinned ADB bundle in-process, including its companion DLLs,
before launching a client. These are input preflight checks, not a sandbox or
a guarantee against concurrent external mutation of the host tool installation.
The existing command/output deadlines and owned-process cleanup remain.
This version/content precondition does not qualify a guest or replace its
functional tests. To change a supported host release, update the archive
and file identities together and repeat the affected qualification.

## Make settings

| Variable | Meaning |
| --- | --- |
| `POWERSHELL` | PowerShell 7 executable; default `pwsh`. Paths with spaces are supported. |
| `ANDROID_SDK` | Host Android SDK; defaults to `ANDROID_HOME`. |
| `ANDROID_PARALLEL_JOBS` | Android compiler jobs; default 2 for the existing two-CPU / 3-GiB containers. Batch CLI: `--android-make-jobs`. |
| `NO_CACHE=1` | Disable reusable Docker image layers in SDK mode, including shared tools. BuildKit cache mounts retain source/object caches. Explicit SDK mode always invokes Docker, including with `FORCE=1`. |
| `DOCKER_BUILD_FLAGS` | Extra SDK Docker arguments, parsed as shell words and forwarded as an array. |
| `ANDROID_OUTPUT` | Override the existing output directory for an individual invocation; both native and APK stages use it. |
| `ANDROID_SDK_IMAGE` | Select a ready SDK in examples mode, or its output tag in SDK mode. |
| `ANDROID_HOST_IMAGE` | Custom ready host SDK for Qt 6 SDK mode; suppresses default host preparation. |
| `ANDROID_INPUT` | Pinned API4 inputs for installed SDK/examples or the original legacy recipe. |

Output/image overrides are for one profile at a time; do not point several
batch profiles at the same output or SDK tag. Runner options are passed
directly to runners, without additional make variables. The API4 legacy
recipe does not accept SDK build overrides.

## Tooling checks

`scripts/tests/android/test_android_make.py` checks the two-target contract, absence
of aliases, unchanged SDK identities, batch ordering, host prerequisites,
argument preservation, native-to-APK ordering and failure propagation.
It uses read-only make queries and disposable PowerShell recording fixtures.
The Qt 4/5/6 mode fixtures continue to cover the individual script phases.
No SDK build, Docker run, download, guest, security suite or repository
scanner is required by these ordinary tooling checks.

The `Repository checks` GitHub Actions workflow runs functional tooling
checks on pushes and pull requests, including Android Python discovery,
PowerShell fixtures and the host x86 futex probe. Changes to scripts,
patches and Dockerfiles should use this workflow without `[skip ci]`.
The same automatic workflow checks tracked files for accidental developer
paths, private keys and other leaks, and verifies SPDX headers. These
standard publication checks stay enabled on pushes and pull requests.


## Retained Android build caches

`NO_CACHE=1` rebuilds image layers; it does not clear BuildKit cache mounts.
Qt4 retains source/object caches separately. A new source recipe refreshes its
owned inputs; an unmanifested legacy tree is archived intact beside the new
tree before migration. Old temporary source directories and historical APKs
are preserved. New preparation stages live outside the persistent cache mount.

For an intentional cold rebuild, use a separate Docker builder/cache namespace
and output directory. Keep the existing builder and its caches for recovery;
pruning cache mounts is a separate destructive maintenance operation.
Compiler job counts are supplied through an optional BuildKit secret, default 2,
and are not persisted in SDK image ENV or its cache key. Examples still receive
`PARALLEL_JOBS` as a container execution option.

Docker provenance attestations can still create a different manifest/index ID
on a cache hit even when runtime layers and configuration are identical. The
job-count change fixes compiler-layer invalidation; it does not promise that
attestation-bearing image IDs are stable across separate build invocations.

## Archived inputs and Windows junctions

Windows can read archives through junctions and file symlinks, while BuildKit
may omit those entries from its build context. Qt4 API10/API21 and Qt5/Qt6
SDK modes accept
`-BuildContextDirectory` to materialize a new context as ordinary files.
Qt4 API4 retains its separate original-input workflow.
Choose a disk with room for the selected source archives, set `SDK_WORK_ROOT`
to a directory there, and use a fresh child path:

```powershell
$context = Join-Path $env:SDK_WORK_ROOT 'qt6-sdk-context-01'
./scripts/build/qt6-android.ps1 -Mode sdk -Abi x86_64 -BuildContextDirectory $context
```

The helper copies working source files from a Git checkout (including new
files that are not ignored) and only the pinned SDK archives for
that Qt/ABI, including API10 forward-symbol inputs. Emulator media is excluded.
It preserves source bytes, checks archive hashes and records a local receipt.
The copied tree is checked against the checkout and locks before and after the
SDK build. Compiler bootstrap, SDK build and failure-log export use the same
context and Dockerfile. Existing context paths are not overwritten or deleted;
retain a failed attempt and choose a new path for a changed attempt.

This option belongs to `sdk` mode; examples, packaging and emulator execution
continue to consume their existing inputs. A copied context is build input,
not SDK, application or native qualification evidence.
