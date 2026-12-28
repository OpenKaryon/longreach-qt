# Qt 6.8.5 for Android API 21

The [make and build-all interface](../android-build.md) provides SDK and ready-APK
`-examples` targets. The individual PowerShell phases below remain available;
use the Android runners to launch saved APKs.

Emulator test mode requires a Windows 10+ host, PowerShell 7 and Python 3.11+.
The [host ownership and completion contract](android-artifacts.md#host-process-ownership-and-completion-receipts)
applies to new qualification; older runs without those receipts stay historical.

This experimental recipe selects ARMv7 `armeabi-v7a`, ARM64 `arm64-v8a`
or `x86`/`x86_64` on Android 5/API21. ARMv7 remains the default.
The [2026-11-27 qualification snapshot](../results/android-qualification-20261127.md)
records fresh native SDKs, eight clients/APKs and complete eleven-case suites
on all four ABIs from source `3270203a`. Each suite has 584 PASS, 0 FAIL and
53 named SKIPs, including strict C++23 25/25, real timed-wait observations,
reviewed gallery PNGs, natural app exits and owned host-tree closure.
Exact SDK/consumer identities and APK hashes are in the linked snapshot.

Separate muted TTS8 passes on ARMv7/x86. The ARM64 provider/output check fails;
x86_64 completes eight functional checks but the stock Pico64 service crashes
during shutdown. Both 64-bit TTS diagnostics remain FAILED. WAV stress and
physical/audio coverage are separate from the passing eleven-case suites.

Earlier [ARM64](../results/qt6-android-lollipop-arm64-v8a-llvm21-20261119.md),
[x86_64](../results/qt6-android-lollipop-x86_64-llvm21-20261120.md) and
[x86](../results/qt6-android-lollipop-x86-llvm21-20261120.md) reports retain their
original generations and limits. They are not renamed as fresh SDKs. New native
observations require compatible rebuilt SDKs and clients; repackaging alone
cannot add them. Current collectors also require complete producer inventories,
guest CPU policy and final process-exit evidence.

Qt and applications use upstream LLVM 21.1.8 and one shared libc++ built
from the matching LLVM sources. NDK r27 supplies platform headers, CRT,
link stubs and Android helper sources; its compiler and libc++ are not used.
Runtime verification uses the archived Android 5.0.2/LSY66K API21 image.

## Build and run

On Windows, install Docker Desktop, Python 3.11+, PowerShell 7, JDK17 or JDK21 with
`javac`/`keytool`, and Android SDK platform 35, Build Tools 36.0.0 and Platform
Tools. Select the Android SDK through `ANDROID_HOME` or `-AndroidSdk`.
The entry point has four independent modes. Its default is `examples`, which
uses a ready SDK image and never builds Qt. Select `sdk` explicitly to build
the SDK; missing images produce an error instead of an automatic rebuild.

```powershell
$abi = 'armeabi-v7a' # Or arm64-v8a / x86 / x86_64.

# Build Qt only when necessary (native host tools: make qt6-linux-amd64 first).
./scripts/build/qt6-android.ps1 -Abi $abi -Mode sdk -AndroidSdk $env:ANDROID_HOME

# Compile and deploy the eight shared examples with the existing SDK image.
./scripts/build/qt6-android.ps1 -Abi $abi -Mode examples

# Package the saved deployments; Docker and a compiler are not needed.
./scripts/build/qt6-android.ps1 -Abi $abi -Mode package -AndroidSdk $env:ANDROID_HOME

# Test the saved APKs; no compilation or packaging is performed.
./scripts/build/qt6-android.ps1 -Abi $abi -Mode test -AndroidSdk $env:ANDROID_HOME -RunName sdk-suite-1
```

| Mode | Inputs/actions | Output |
| --- | --- | --- |
| `sdk` | Fetch SDK inputs; build the Docker SDK image | SDK image and `sdk-image-id.txt` |
| `examples` (default) | Inspect an existing SDK; compile/deploy shared C++23 sources | `deployment/`, Java/runtime packaging inputs, `examples-sdk-image-id.txt` |
| `package` | Read existing deployments and Java/runtime files; run host APK tools | `apk/` and APK hashes |
| `test` | Read existing APKs; prepare emulator media; run the serial suite | Fresh run directory and reports |

`-SdkImage` selects the output image tag for `sdk`; `examples` accepts an
existing tag or immutable image ID.
The example mode validates the platform/version/compiler labels and runs the
inspected immutable image ID. It needs Docker, but no host Android SDK,
JDK, source archives or host Qt image. It never downloads inputs, builds an
image, packages APKs or starts an emulator.

The package/test modes need the existing output directory and appropriate
host Android tools. Packaging needs platform35, Build Tools36.0.0 and JDK17/21;
testing needs adb and the pinned emulator media. Test preparation fetches only
the emulator/system-image archives, without reading or downloading LLVM, Qt,
OpenSSL, NDK or Java compile inputs. The standalone runner remains available
as `scripts/run/qt6-android-suite.ps1`.

For `sdk`, `-HostImage` selects an already built Qt 6.8.5 host image; its default
is `qt6-linux-amd64-llvm21:latest`. The legacy `-SdkOnly` switch remains an
alias for `-Mode sdk` and cannot be combined with another explicit mode.

An optional `-HostDependenciesImage` reuses a host-only package layer from the
same LLVM tools image. This avoids contacting the pinned APT snapshot again;
it does not import an old Android runtime, OpenSSL, Qt SDK or host Qt SDK.
For example, prepare the dependency image while its pinned archive is available:

```powershell
docker build --platform linux/amd64 --target host-dependencies `
    -f docker/qt6/android/Dockerfile -t qt6-android-host-deps:llvm21 .
./scripts/build/qt6-android.ps1 -Mode sdk -Abi x86 `
    -HostDependenciesImage qt6-android-host-deps:llvm21 -NoCache
```

This mode requires the existing matching `longreach-qt4-android-donut:llvm21`
compiler image and the separate ready Qt host image. It records the actual
provider ID under `host-dependencies-<attempt>.json`, preserves a local input tag
bound to that ID, and checks compiler ancestry, compiler/resource bytes, APT
configuration and all 20 installed packages. A cached provider must retain the
compiler's pinned snapshot. `-NoCache` still rebuilds the Android runtime,
OpenSSL and Qt, without rebuilding that already matched compiler. Failure-log
export uses the same provider. New `platform-input-provenance.json` records its
identity, package versions, compiler/APT inputs and actual moc/qsb hashes.
Qt5 uses the same host-dependency mechanism with git/Java17/pkg-config.
Qt6 still requires its complete 20-package set, including the graphics libraries.
Selecting a dependency image does not qualify a target SDK or any emulator run.

The old implicit SDK → examples → APK chain is replaced by the explicit
commands above. The build-input hashes are unchanged in
`scripts/fetch/locks/qt6-android-api21-inputs.json`.

Choose the smallest phase needed by an edit:

- Qt/runtime/toolchain changes: `sdk`, then `examples`, `package`, `test`.
- Shared C++ example changes: `examples`, then `package`, `test`.
- APK packaging or the thin Java Activity: `package`, then `test`.
- Runner changes: `test`; documentation changes need no native build.

The example mode deliberately uses the selected ready image; it does not
check Qt patch freshness or rebuild the image to match the working tree.
Its recorded image ID identifies the SDK used for those example binaries.

For lightweight orchestration regression checks:

```powershell
./scripts/tests/android/test-qt6-android-modes.ps1
```

These checks use disposable fixtures and recording stubs for Docker,
downloads, APK tools and the emulator. They do not compile or start a guest.

The ARMv7 image is `longreach-qt6-android-lollipop:llvm21`, with prefix
`/opt/qt6-android-armeabi-v7a-llvm`. ARM64 selects
`longreach-qt6-android-lollipop-arm64-v8a:llvm21`, with prefix
`/opt/qt6-android-arm64-v8a-llvm`. The x86 tag is
`longreach-qt6-android-lollipop-x86:llvm21`, with prefix
`/opt/qt6-android-x86-llvm`. The x86_64 tag is
`longreach-qt6-android-lollipop-x86_64:llvm21`, with prefix
`/opt/qt6-android-x86_64-llvm`. All use the external CMake toolchain at
`/opt/longreach-android-api21/toolchain.cmake`. The final image includes the
compiler, runtime, host tools, target SDK, OpenSSL and Android build inputs.
The runtime, OpenSSL and Qt compilation stages run without network access.
Only provisioning the shared tools stage and fetching pinned inputs need it.
Only Dockerfile lives in `docker/qt6/android/`; helpers are under `scripts/`.

ARMv7 outputs default to `artifacts/qt6-android-lollipop/`; ARM64 defaults to
`artifacts/qt6-android-lollipop-arm64-v8a/`; x86 defaults to
`artifacts/qt6-android-lollipop-x86/`; x86_64 defaults to
`artifacts/qt6-android-lollipop-x86_64/`. Pass `-OutputDirectory`
to both wrappers to select another location. `deployment/` holds Qt-generated
dependency/QML staging; `sdk-packaging/` holds Java packaging files; `apk/`
contains locally signed v1 APKs and their SHA256 manifest. Packaging compiles
Java against API 35 and sets both the minimum and target to API 21 by default.
The certificates are development-only. Compiler/runtime provenance, module inventory, qmake
queries and API21 ELF-loader checks are exported alongside them.

For a separate Android 15 installation check on a 64-bit ABI, see
[packaging with `-TargetSdk24`](../android-build.md#reusing-native-outputs-and-running-apks).
Keep the default API 21 APKs and results separate.

The suite creates a fresh task-owned headless emulator, runs strict C++23
first, all eight ordinary examples, then Widgets and QML gallery rendering.
All 25 strict checks must pass with zero FAIL/SKIP. Ordinary hardware/platform
SKIPs remain explicit. The complete eleven-case report checks guest version,
native exit status, fatal cleanup errors and current APK hashes. Reports and
screenshots are pulled before successful APKs are uninstalled to free guest
space. A partial `-CaseNames` diagnostic never produces a complete-suite report.

Builds use two compiler jobs and one link job; example compilation is capped
at 2 CPUs / 3 GiB. Stop any existing Android emulator before compiling. Run only one
SDK build or emulator at a time. Run directories must have unique names;
the runner refuses to overwrite prior evidence. No keyboard/mouse capture is
used. ARMv7 uses pinned Windows SDK Tools 24; ARM64 uses Tools 25.2.5 with
the image's ARM64 `kernel-qemu` 3.10 and a run-owned QEMU2 AVD. x86_64 uses
Emulator 32.1.11 (build9536276), its image's `kernel-ranchu` 3.10, a Nehalem
CPU model and software CPU emulation with two guest cores. Both legacy GPU
options (`on`/`mesa`) select SwiftShader GLES for this headless x86_64 profile;
Qt Quick still uses its normal GLES backend. Vulkan and file-backed quickboot
are disabled. The selected emulator archive has an official SHA256 pin.
The x86 profile uses the same pinned emulator and software GLES with a Conroe
CPU model and one guest core. Its SSSE3 baseline needs no SSE4 or AVX. The
archived 32-bit kernel panicked during a normal two-core TCG boot; the tested
profile uses one core without disabling native threads. Boot queries have
individual/overall deadlines and detect recorded kernel panics.
No HAX installation is required. The x86_64 compiler baseline is Android's x86-64-v2 instruction set; AVX is not required.
The fetcher selects the requested ABI's pinned revision (ARM r04, Intel r05)
and emulator archive for tests. Default rendering is GLES, with no forced
Qt Quick software backend.

## Boundaries

QtWebEngine, Wayland, Vulkan, DBus, glib and ICU are excluded. Native Android
multimedia, OpenSLES, TextToSpeech and WebView are built. The Qt6 Android API21
patches guard newer Java APIs at runtime and retain modern paths on newer
systems. Shared memory and system semaphores unavailable in this profile are
guarded in the common examples. C++17 builds the SDK; example clients require
C++23 plus `-fexperimental-library`, including jthread/stop_token behavior.
This is behavior coverage, not full standard-library conformance.

Physical device cameras/audio/Bluetooth/NFC/XR remain unvalidated. Intel
validation is tracked separately in the x86 and x86_64 result reports.
API21/22 long bundled-library paths use a basename retry after
the original load fails, preserving the application native-library search path.
This target uses QtActivity and shared Qt libraries; applications
must preserve applicable Qt/libc++/platform licences when distributed.

See the [build and emulator evidence](../results/qt6-android-lollipop-armeabi-v7a-llvm21-20261118.md).


### Large files on API21

For 32-bit API21 (`armeabi-v7a` and `x86`), C++ `ifstream`/`fstream` seeking
above 2 GiB is outside the supported stdio profile. Use explicit POSIX64
operations (`open` with `O_LARGEFILE`, `lseek64`, `fstat64`, `read`/`write`)
for these offsets. Both `long` and `off_t` are 32-bit; a 64-bit
`std::streamoff` does not remove the underlying stdio limit. The native
`fseeko64` symbol was absent in all four tested API21 guests.

Standalone native checks on 2026-11-26 used the API21 libc++ SDKs produced
from source `c4cd4080af443e0c37402c57bfdb7f4e126a3b85`. Each created a sparse
file, sought to 2 GiB + 4096 bytes, and checked four-byte markers:

| ABI | POSIX64 seek/read/write | C stdio and C++ streams |
| --- | --- | --- |
| ARMv7, x86 | Passed at the tested offset | C++ stream seek failed with `EINVAL`; beyond-width `fseek`/`fseeko` calls were omitted |
| ARM64, x86_64 | Passed at the tested offset | `fseek`/`fseeko`, C++ seek/read/write and marker verification passed |

Each file occupied 4096 physical bytes and was closed/unlinked by its own
program. These standalone observations have separate native-exit and owned
emulator-exit evidence. They do not qualify arbitrary file sizes, API10
YAFFS, physical filesystems, or a new Qt APK/full-suite generation.

### Dynamic libraries and thread-local state

On API21, keep a dynamic library loaded and retain its `QLibrary` or
`QPluginLoader` owner until every thread using its code or `thread_local`
objects has finished, including its thread-local destructors. Call `unload()`
only after those threads have joined.

Qt5 and Qt6 enable Android's `RTLD_NODELETE` load flag only on API23 and
newer. `QLibrary::PreventUnloadHint` therefore does not provide the library
lifetime guarantee on API21. Load-hint interpretation is
[platform dependent](https://doc.qt.io/qt-6/qlibrary.html#loadHints-prop).
The supported API21 profile requires the loaded owner to outlive those threads.

## Shared compiler inputs

Android host tools build from the digest-pinned Ubuntu 22.04 image and the
project's dated apt snapshot. Clang/LLD 21.1.8 come from the SHA256-pinned
upstream LLVM source archive, with X86, ARM and AArch64 backends. The host
compiler builds with two jobs and one link job. The shared image is refreshed
through Docker's cache whenever SDK mode is requested; a pre-existing tag is
not a freshness check. Build its Dockerfile with the repository root as context.

These producer inputs describe the current recipe. Earlier result reports
identify the SDKs actually tested; changing the compiler recipe does not
retroactively qualify an older image as a fresh build from the new producer.

See [Android artifacts and coverage](android-artifacts.md) for completed
generations, packaging receipts, ABI/CPU and producer reports, timed-wait
coverage, process termination and ADB/host ownership. API21 diagnostic launch
options retain their [separate classification](android-artifacts.md#api21-launch-classification).
Android fixtures and shared implementations are grouped under
`scripts/tests/android/` and `scripts/run/android/` respectively.

### Stock x86_64 Activity Manager helper

For API21 x86_64, `scripts/run/android-api21-suite.ps1` accepts
`-ActivityManagerAbi x86`. This runs the stock `com.android.commands.am.Am`
through `/system/bin/app_process32` for activity launches and force-stop setup.
The guest, Qt libraries and APK ABI remain x86_64. The runner copies the helper,
checks its ELF32/x86 identity, and binds its SHA256 and actual launch arguments
to the result. The option is rejected for other guest ABIs.

This provides an explicit environment choice when the stock 64-bit AM helper
crashes. It does not repair or qualify that helper. All application exit,
scoped fatal-log, final-capture and owned process-tree checks still apply;
partial or failed runs cannot qualify the full suite. Without the option the
runner uses the guest's default `am` command.


### Explicit TTS state diagnostic

Build current native examples and APKs against the selected SDK before using
this route. The ordinary multimedia smoke checks backend/voices only; the
explicit diagnostic exercises eight real Android service state scenarios:
short/repeated completion, stop, pause stability, resume, replacement and
active-object destruction/recreation.

```powershell
./scripts/run/android-api21-suite.ps1 -QtMajor 6 -Abi arm64-v8a `
  -SpeechBehavior -RunName tts-state-check -OutputDirectory $root `
  -AndroidSdk $env:ANDROID_HOME
```

Use a unique run name and the artifact root containing that SDK's rebuilt
APKs. The route writes `tts-behavior-result.json` with `qt_major=6` and
`diagnostic=qt6-tts-behavior`, always `qualification=false`. All eight exact
state observations, natural application exit, final capture and owned-tree
closure are required. It cannot publish a full-suite qualification. Qt5
receipts cannot be relabelled as Qt6 receipts.

Synthesis is muted. These bounded state checks do not qualify audible output,
sample-position resume or arbitrary delayed callbacks. This describes the
available diagnostic; a guest PASS requires its own recorded execution.


Host regressions now keep engine initialization separate from utterance
generations: early say/synthesize report Initialization, and stop/pause cannot
fake Ready before initialization or after its failure. Initialization is
accepted once, including inline-queued and asynchronous delivery. API21 input
at or above its length limit is rejected before the provider call. Patched Java,
all eight JNI descriptors and ten production-method/Qt6 Core queue scenarios
passed on the host; a negative init-generation control failed as expected.
These source fixes require rebuilt Android SDKs/APKs and separate guest checks;
the recorded producer identities and existing ABI results are unchanged.


### Explicit WAV teardown diagnostic

With current examples/APKs, `-QtMajor 6 -SoundCacheTeardown` uses the normal
Qt6 selftest APK for one separate silent PCM WAV Ready/play100ms/stop/destroy
observation. Use a unique `-RunName` and the same `-OutputDirectory` generation.
The shared API21 runner records `qt6-sound-cache-teardown` and
`sound-cache-result.json`, always `qualification=false`; it requires the exact
protocol, natural app exit, final log capture and closed owned process tree.
Qt5 uses its own extended APK and matching Qt5 classification as before.

This route does not alter the ordinary eleven-case suite. One completed
diagnostic is not a twenty-run stress result, physical/audible audio proof,
or a guarantee of all internal native object cleanup. A series must retain
each distinct completed run and its source/SDK/APK and process identities.
The documented route alone is not a guest PASS.


### Positive plugin/TLS owner diagnostic

The Qt6 Android full selftest supports the same explicit
`-DSMOKE_ANDROID_PLUGIN_TLS_OWNER=ON` / `--plugin-tls-owner` diagnostic as the
[Qt5 core profile](qt5-android-lollipop.md#positive-plugintls-owner-diagnostic).
Its small plugin is extracted beside the app library without a Java preload
entry. Qt6 uses its [Android application context](https://doc.qt.io/qt-6.8/qnativeinterface-qandroidapplication.html#context)
to obtain `ApplicationInfo.nativeLibraryDir`; it needs no Qt5 AndroidExtras
dependency. The mode requires a valid context/application info and an absolute
native directory containing the packaged probe. Default suites keep it disabled.

The loaded owner remains alive through the worker's join and TLS destructor;
only then is the plugin object destroyed at logical unload. No live-TLS unload
or callback after unmapping is exercised. The passing Qt5 ARM64 result is not
Qt6 evidence: each Qt6 SDK/native/APK/guest combination needs its own result.

The first Qt6 ARMv7 run of source `f9b73064` failed with native return 1:
the probe was present in the audited APK but not found at the computed DSO
directory. All six checks failed before any plugin worker or TLS execution;
this is not evidence of a Qt TLS defect. The failed data and raw logs remain
retained. The corrected source `d80eadbd` was separately built and packaged
against each original `3270203a` SDK. Original producer `d80eadbd` is preserved;
reachable main commit `d80eadbd` has the identical tree
`51ca791ad429483260a9e4e2b85d5b93ab7a3f76`, establishing source equivalence
without relabelling a build. These historical diagnostics used local host
orchestration, not a public API21 suite route at those commits.
All four ABIs passed six native checks.
ARM64, x86 and x86_64 also passed the complete natural-exit/final-log/owned-tree
procedure; x86_64 uses the baseline explicit AM32 helper. ARMv7 remains overall
FAILED/DEFERRED after a host-exit observer timeout despite its functional pass
and separately observed final PID death. Missing strict exit/APK-release
receipts are not fabricated or retried. See the per-ABI
[qualification snapshot](../results/android-qualification-20261127.md).
These results do not replace the baseline full11 or qualify concurrency,
OS mapping removal, other launch profiles or physical behavior.


The shared TTS probe now requires a short provider completion on the same engine
after the input error and stop/reset. `Ready` alone is no longer called recovery
in that phase. New reports identify this explicit completion separately; old
reports keep their original eight-check scope and do not inherit the new phase.
API21 `Speaking` observes provider `onStart`, not audio onset. Stop/pause checks
measure Qt-facing state for a bounded250ms window, with no native audio-stop or
arbitrarily late callback guarantee. These probe changes need future native
SDK/APK/guest evidence; 64-bit providers remain unqualified.


Late TTS JNI events also check whether the global engine registry has already
been destroyed, before locking or reading it. Eleven host production-method
scenarios pass, including actual Qt global teardown with explicit access
tracking. A negative control without this guard fails the teardown check;
this is not Android shutdown or arbitrary concurrent-destruction qualification.
The new backport still requires a rebuilt Android SDK and separate guest checks.


### Native SDK failure logs

Qt6 SDK mode retains each attempt's configure/native and validation output in
a BuildKit cache mount and exports available failure logs to
`<OutputDirectory>/sdk-failures/<attempt>/logs`. `qt-sdk-build.log` contains full
compiler/install output; `native.log` retains preparation/configure and filtered
progress; `validation.log` is separate. Exit-code files distinguish completed
commands from interrupted output. The original build error is always retained.
An infrastructure/cache/export failure is recorded as `log-export-error.txt`;
missing logs are not reconstructed from clipped console text or called complete.

The attempt ID is a BuildKit secret, whose value does not invalidate the native
build cache. Recovery reads a separate export target on the same selected
builder, without NoCache replay. If validation reuses a completed native layer,
its original log is copied with `native-layer-reused.txt`; this is not a new
native compilation. New Qt6 inventories use schema2/required-v1 and require a
nonempty full native log. Original schema1 sealed SDKs remain readable with
their original optional-log policy and producer identities. Raw logs remain local.


The public API21 runner now exposes an explicit single-case route for a complete
saved APK generation whose common core selftest was built with
`-DSMOKE_ANDROID_PLUGIN_TLS_OWNER=ON` and packaged with its real probe plugin:

```powershell
./scripts/run/android-api21-suite.ps1 -QtMajor 6 -Abi x86 `
    -OutputDirectory <matching-artifact-root> -RunName plugin-owner-new -PluginTlsOwner
```

It uses `apk/qt-selftest.apk` / `--plugin-tls-owner` and preserves the normal
native-result, natural-process-exit, final-log and closed-owned-tree gates.
`plugin-tls-owner-result.json` is always a single-case diagnostic with
`qualification=false`. The six checks and three owner/TLS observations are
required exactly; native0 alone cannot publish success. Other diagnostic switches
and CaseNames are exclusive. Qt5 uses its native API21 ARM64/x64 profiles; Qt6
supports its four API21 ABIs. The default suites do not enable this mode or
rebuild/enable the plugin automatically.

This source/host-checked route has no new guest result. The historical matrix
above retains its local orchestration and original SDK/APK/runner identities;
it was not executed through this later route. Existing correction/observer caps
remain in force, including the deferred ARMv7 control. No live-TLS unload,
arbitrary concurrency, OS unmapping or physical behavior is newly qualified.

## Release scope: stock Pico64 TTS

The stock API21 x86_64 emulator's `com.svox.pico` service crashes during
`libttspico.so` shutdown. This is a limitation of that emulator provider
profile; the recorded crash is in the system service, not in Qt or the
Longreach patches. The fresh Qt6 state/input protocol records eight PASS,
zero FAIL and zero SKIP, including both input-length boundaries and recovery.
The complete TTS diagnostic remains FAILED with `qualification=false` because
the provider crashes during teardown. Native result zero precedes shutdown
and cannot qualify the complete run. The global fatal gate remains enabled;
Pico is not excluded. Audible output is not qualified.

See the [next release scope](../releases/next.md#scope-and-limits).
