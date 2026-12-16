# Experimental Qt 5.15.19 for Android API 10

The [make and build-all interface](../android-build.md) provides SDK and ready-APK
`-examples` targets. The individual PowerShell phases below remain available;
use the Android runners to launch saved APKs.

Emulator test mode requires a Windows 10+ host, PowerShell 7 and Python 3.11+.
The [host ownership and completion contract](android-artifacts.md#host-process-ownership-and-completion-receipts)
applies to new qualification; older runs without those receipts stay historical.

This SDK targets Android API 10 with ARMv7 `armeabi-v7a` or `x86`, using
upstream LLVM/Clang/LLD 21.1.8. The ARMv7 guest is Android 2.3.3; the official
x86 revision5 image actually runs Android 2.3.7. It builds shared Qt libraries and the actual QtActivity
Android platform integration. The eight applications use the existing
`tests/` sources; Android adds only a common native entry wrapper and a thin
QtActivity subclass.

The [2026-11-27 qualification snapshot](../results/android-qualification-20261127.md)
records the refreshed thirteen-case ARMv7 and fourteen-case x86 generations,
plus separate TTS8, AndroidExtras8 and whole WAV20 at each API10 native floor.
Each recorded suite has natural application exits and closed owned host trees.
Both WAV20 series retain OpenSLES teardown warnings; they do not establish
leak freedom or audible output. Exact SDK/client/runner identities and named
SKIPs are preserved in the snapshot.

Core-only API10 APK compatibility on API21 has historical evidence for the
earlier ARMv7 SDK `405212fa` and x86 SDK `9316ba8f`, as recorded in their
[ARMv7](../results/qt5-api10-armv7-qualification-20261124.md) and
[x86](../results/qt5-api10-sensor-queue-lifecycle-20261123.md) reports. The current
native-floor SDKs `f58612b1` / `0442f5f1` have no separate completed Core-only
forward run bound here. Their native-floor suite passes do not inherit that
older forward qualification. The current forward Extras controls remain FAILED:
ARMv7 stops at an observer timeout, and x86 passes functional/service checks
without proving parent exit. Capped observers are not automatically retried.

## Inputs and tools

Use Docker Desktop with Linux containers, PowerShell 7, Python 3.11+, a JDK with
`javac` and `keytool`, and an Android SDK containing platform 35, Build Tools
36.0.0 and Platform Tools. Set `ANDROID_HOME` or pass `-AndroidSdk`.

The fetcher stages the pinned Qt 5.15.19, LLVM 21.1.8 and OpenSSL 3.5.7
source archives in `downloads/`. Android inputs and their SHA256 hashes are
listed in `scripts/fetch/locks/qt5-android-api10-inputs.json`:

```powershell
./scripts/fetch/qt5-android.ps1 -AndroidSdk $env:ANDROID_HOME
```

The old AOSP NDK r7 API 9 native headers/libraries are used with an API 10
compiler target; that archive has no separate native API 10 directory.
For ARMv7, the matching Android 2.3.3 kernel is required. The later Google API 10
ARMv7 image is Android 2.3.7 and is not a substitute for this guest.
The emulator preparation script changes only the SDK 2.3.3 ramdisk ABI
properties and leaves the system image unchanged.

## Build and run in order

```powershell
./scripts/build/qt5-android.ps1 -Mode sdk -AndroidSdk $env:ANDROID_HOME
./scripts/build/qt5-android.ps1 -Mode examples -AndroidSdk $env:ANDROID_HOME
./scripts/build/qt5-android.ps1 -Mode package -AndroidSdk $env:ANDROID_HOME
./scripts/build/qt5-android.ps1 -Mode test -AndroidSdk $env:ANDROID_HOME -RunName sdk-suite-1
```

All modes accept `-OutputDirectory`, defaulting to
`artifacts/qt5-android-gingerbread/`. The default mode is `examples`: it requires
a ready matching SDK image and never rebuilds Qt implicitly. `sdk` is the only
mode that builds an SDK image. `-SdkOnly` aliases `-Mode sdk`; local SDK files
are exported during `examples`. `package` uses the saved deployments without
Docker, while `test` uses saved APKs without compilation or packaging.
The examples invocation records and runs the inspected immutable image ID.
`-SdkImage` selects another ready image or the output tag for SDK mode.

The [ARM64/x86_64 API21 profiles](qt5-android-lollipop.md) use the same Dockerfile
and phase entry point with `-Abi arm64-v8a` or `-Abi x86_64`. The original API10
floor remains the default for ARMv7. Select `-Abi x86` for the 32-bit Intel
API10 profile; all four modes support it. Its output is
`artifacts/qt5-android-gingerbread-x86/` and its default image is
`longreach-qt5-android-gingerbread-x86:llvm21`. The fetcher selects the matching
NDKr7 native archive and official x86 image. The stock legacy path runs
headlessly without acceleration using `core2duo`. Supplying an already-built
corrected classic emulator with `-Mode test -Abi x86 -Emulator /absolute/path/to/emulator-x86.exe`
selects the classic arguments, `-disable-hax` and `-cpu qemu32`, for every case.
The affected stock emulator is expected to fail the mandatory COW preflight;
test mode does not build or patch an emulator.
The x86 runtime targets i686/SSSE3 without SSE4 or AVX. Its DWARF unwinder uses
the old Bionic program-header iterator with frame-header caching disabled;
concurrent library unloading during unwinding has not been qualified.
The Docker recipe contains host tools, runtime, OpenSSL, QtBase, complete Qt
and installed SDK stages. Native source builds run offline against verified
archives with two jobs by default (`-ParallelJobs` selects another limit).
Example builds run one application at a time in a
container limited to two CPUs and 3 GiB RAM. Stop the emulator before building.
The suite boots a fresh guest per case. On x86, `atomic-cow` runs first and
must pass before strict C++23 or the normal applications. ARMv7 starts with
strict C++23. Both then run the eight normal example selftests. Qt-selftest additionally
runs an extended APK built from the same sources: stock Bionic allows only
96 DSOs per process, including the Android framework. The core and extended
profiles partition all 74 Qt check groups without deleting checks. Each
compiles only its relevant translation units so unused MOC registrations
do not retain extra libraries in the fixed loader pool. Both
retain all 25 mandatory C++23 checks. The default desktop/full selftest is
unchanged. Widgets and QML also run --gallery-selftest to verify actual
rendering and save PNG artifacts. Android APKs use hidden visibility and
collection of unused code/dependencies; only the native entry point is exported.

Installed SDK contents are exported to `sdk/`, shared libc++ to `native/`,
Android dependency deployments to `deployment/`, and signed APKs to `apk/`.
Guest release/API/ABI, stdout, stderr, exit status and logcat are saved under
`<RunName>/<profile>/` (`run/` for the standalone legacy runner default). Repeating a run archives the preceding app reports under
`previous-<id>/files/` before starting the new guest. A disposable local signing key is generated for example
APKs; API 10 uses v1 signing.

Qt's own `androiddeployqt --aux-mode` selects libraries, plugins and QML
resources. Packaging preserves its permissions and static module-initialization
classes, and uses `aapt`, D8 and the installed JDK without Gradle.
The manifest declares min/target SDK 10 even though Java is compiled against
Android 35 declarations. Native consumers can use the SDK qmake mkspec or
`/opt/qt5-android-armeabi-v7a-llvm/toolchain.cmake` with CMake inside the image.
Android application targets are shared libraries, loaded by QtActivity.

## Platform boundaries

- All native components share one `libc++_shared.so`, including exception and
  emulated TLS state. C++17/20/23 consumers use the same compiler/runtime.
- C/libc++ locale support is C/POSIX. Qt Unicode/QLocale data is separate.
  libc++ wide-character APIs and named Unicode
  locales are not provided by this profile.
- Stock API10 emulator rendering uses Qt Quick's software backend.
  This does not establish GPU rendering or real-device hardware support.
  The common gallery reports its actual renderer. With software rendering,
  its two ShaderEffect checks and particle-pixel check are explicitly SKIP:
  [Qt documents these unsupported operations](https://doc.qt.io/qt-6/qtquick-visualcanvas-adaptations-software.html).
  The API10 gate requires all 47 other named layout, control and capture checks;
  it preserves raw `47/0/3` totals and permits no additional SKIP. API21 keeps
  its graphics requirement. Historical captures retain their original results.
- QtWebEngine is excluded. Google Billing is optional: without its Java
  classes QtPurchasing uses Qt's generic backend, not real purchases.
- Later Android APIs are guarded at runtime. Android's accessibility-node
  bridge requires API 18; in-process Qt accessibility remains available.
- A separate bounded AndroidExtras diagnostic now covers context/UI dispatch,
  Intent/activity results and two native service/Binder rounds, with sixteen
  calls/callbacks and natural parent/service exits at the recorded API10 floor.
  For `QAndroidServiceConnection`, callers must ensure that callbacks cannot
  begin or remain in flight before C++ destruction starts, including the derived
  destructor. Keep the receiver alive until callbacks finish; base-destructor
  native-handle cleanup does not protect an active callback or the derived object.
  Concurrent callback/destruction and a separate asynchronous-close implementation
  are outside this support contract. Exhaustive AndroidExtras class/API coverage
  remains unqualified; the ordinary Activity suite is not its substitute.
- Passing ordinary module/value checks does not establish working camera,
  Bluetooth, NFC, sensors, GPS, audio capture or other absent guest hardware.

Build evidence, runtime results and platform limits are recorded in the
[ARMv7 SDK result report](../results/qt5-android-gingerbread-sdk-llvm21-20261117.md)
and [x86 qualification report](../results/qt5-android-gingerbread-x86-llvm21-20261121.md).

## QtActivity across Android versions

The API 10 backport retains the upstream ActionMode and Fragment callbacks
used by newer Android releases. Dalvik on API 10 can load that Activity, but
reflecting its method list also resolves signature types absent from the old
framework. Removing the newer callbacks would break forward compatibility.

`27-api10-activity-reflection.patch` adds a small `QtActivityLegacy` interface
to `QtAndroid.jar` and the Activity template. On API 10, the delegate reflects
its ten legacy `super_*` calls through that interface, whose parameter types
are all available. Callback registration filters against the running
framework's Activity or Service class. API 11 and later retain the upstream
reflection path. The shared APK Activity checks the expected bridge on API 10
and the eight retained callback signatures on API 11 and later; native startup
and example tests remain necessary to verify the full Java/native path.

## Shared build and result contract

See [Android artifacts and coverage](android-artifacts.md) for generation
receipts, packaging tools/keys, producer report inventories, CPU/ABI checks,
coverage, deadlines, ADB endpoint selection and observed process termination.
Shared host tools use the digest-pinned Ubuntu 22.04 image, dated apt snapshot
and pinned LLVM21.1.8 sources. A changed recipe needs an explicit fresh SDK;
an existing image tag does not establish source freshness.

Android fixtures are grouped under `scripts/tests/android/`; for example,
`test-qt5-android-modes.ps1` checks phase forwarding with recording stubs.
Shared runner implementations are under `scripts/run/android/`.

## Implementation notes and current evidence

The API10 QML gallery selects GIF/JPEG/SVG image plugins (PNG is built into
QtGui) to stay below Bionic's 96-DSO limit. Other APKs retain normal deployer
selection; the SDK's module set and strict C++23 checks are unchanged.
Console selftests retain `android.app.background_running=true`, a workaround
for historical suspension stalls. It disables dispatcher suspension and does
not qualify Activity pause/resume or establish the cause of those stalls.
GUI examples keep normal lifecycle handling. The AndroidExtras diagnostic
uses the core selftest APK, so its activity-result evidence retains this
workaround and does not qualify ordinary Activity suspension.

The x86 futex stub uses a kernel WAIT/WAKE trap with libc error semantics.
Patch28 uses the condition variable's matching clock. Patch29 retains sensor
queues through looper dispatch and stops polling before application teardown;
compass shares that queue ownership. SDK checks reject undefined x86 `futex`
imports and bind the API21 forward-symbol report. Pinned NDKr27 is used only
as API21 export metadata here, not as the API10 compiler/runtime.

The [sensor lifecycle result](../results/qt5-api10-sensor-queue-lifecycle-20261123.md)
records a fresh Qt5 x86 SDK, the 14/14 API10 batch and API21 compatibility runs.
API10 qualifies acceleration and compass teardown; actual compass headings
were measured on API21. That result qualifies its recorded x86 generation.
The [fresh ARMv7 result](../results/qt5-api10-armv7-qualification-20261124.md)
records a new SDK with patches28/29, all-ABI atomics, observed timed waits,
all 13 API10 smoke profiles and the current exit gates, plus one core API10
APK compatibility run on API21. Its three native sensor checks are named SKIPs:
the stock API10 ARM guest cannot open its HAL device and exposes zero sensors
through both C and Java APIs. Native sensor queues on ARM remain unqualified.
These measurements do not qualify other ABIs, Qt majors or a full API21 suite.
The [earlier sound-cache result](../results/qt5-android-gingerbread-x86-sample-cache-fix-20261122.md)
retains its [exit-evidence correction](../results/qt5-android-api10-exit-evidence-20261123.md).

Patch30 binds each speech callback to an engine identity and utterance generation,
checked when the event reaches the Qt thread. Replaced, stopped, paused or
completed utterances cannot change a newer request's state. API10 reports
Speaking after successful dispatch; API15+ retains its onStart/onDone listener.
Dispatch failures report BackendError. Host regressions execute the Java
adapter with recording Android substitutes and the native state methods with
real QtCore delivery and substituted JNI calls; they do not qualify an Android
TTS engine or audible speech. Changed SDK/APK generations need a guest refresh.

## Diagnose an API10 APK on API21

With a complete matching API10 SDK/examples/APK generation:

```powershell
./scripts/run/android-api21-suite.ps1 -QtMajor 5 -Abi x86 -Api10Compatibility -AndroidSdk $env:ANDROID_HOME
```

Use `armeabi-v7a` for the other API10 ABI. `-OutputDirectory` selects a custom
complete generation. Use a fresh `-RunName`; this route runs one core selftest
with its source API10 policy and writes a separate compatibility diagnostic.
It cannot be combined with `-CaseNames` or the WAV mode. See the
[shared diagnostic contract](android-artifacts.md#focused-diagnostics-and-script-layout).

## WAV cancellation and teardown

Patch 34 retires the previous sample on every source change, including an
empty URL. Queued notifications belong to the request that registered them.
The cache subscribes to loading changes before checking whether the loader
is idle. Both paths release the reference on the cache thread. Disconnecting
the handler marks the release as complete for already queued deliveries.
The Android audio output resets its OpenSL ES player and output mix before
deferring QObject deletion. The x86 cache shutdown patch remains separate.

Use a rebuilt SDK and extended selftest APK for the Qt5 protocol v2. Each of
the twenty fresh guests clears a pending WAV, keeps the effect alive for
750 ms and requires an empty source, Null status and no playback. The same
effect must then load and play a second local WAV. The series checks natural
exit and rejects an ignored OpenSL ES engine destruction for the application
PID, including messages after the native return. Qt6 keeps protocol v1.

For x86, point `$root` at the packaged generation, `$system` at the extracted
x86 r05 image directory and `$emulator` at the legacy emulator executable.

```powershell
./scripts/run/qt5-android-sound-cache.ps1 -Abi x86 -ArtifactRoot $root `
    -AndroidSdk $env:ANDROID_HOME -Emulator $emulator -SystemDirectory $system `
    -Kernel "$system/kernel-qemu" -Ramdisk "$system/ramdisk.img"
```

The driver writes `diagnostics/<run>/series-result.json`. This silent PCM
diagnostic checks state and termination only. It keeps `qualification=false`
and does not establish audible output or leak freedom.

On 2026-12-15, the API10 x86 r05 emulator passed all 20 protocol v2 runs
with SDK `9f8d13e66d4f` and extended APK `3e3af44d43de` (SHA256 prefixes).
The application exited naturally each time. The OpenSL ES engine refused
destruction in all 20 earlier runs and in none of the new runs. The separate
extended selftest recorded 110 passes, 0 failures and 4 skips. These results
cover Android 2.3.7 x86 only.

## Thread stack allocation

Patch22 rounds a positive Android thread-stack allocation up to the runtime
page size. `QThread::stackSize()` retains the caller's requested value; it
is not a measurement of the effective native stack allocation. Zero keeps
Qt's automatic-size path. Requests below the native minimum and rounding
that would overflow `size_t` remain errors; a failed page-size query uses
the original native request.

The existing `thread/qthread-explicit-stack` check runs one aligned and four
non-page requests on Android, with start/join and unchanged-request observations
for each. Its check count stays one; it does not measure effective allocation.

This also applies to the API21 Qt5 profiles. Host adapter tests check 32/64-bit
size arithmetic and recorded native errors; actual SDK and guest results must
be tied to a generation that includes this patch revision.

## Explicit Android TTS behavior diagnostic

`multimedia-lab --tts-behavior` runs eight real-service state checks separately
from its four-check `--selftest` smoke. Use an SDK with patch30 and matching
newly built client/APK inputs. With the same verified API10 guest media and
emulator used by the ordinary runner, for example:

```powershell
$root = (Resolve-Path artifacts/qt5-android-gingerbread-x86).Path
./scripts/run/qt5-android-gingerbread.ps1 -Abi x86 `
  -Apk "$root/apk/multimedia-lab.apk" -ArtifactRoot $root `
  -OutputDirectory "$root/diagnostics/tts-behavior" `
  -SystemDirectory $media -Emulator $emulator `
  -Kernel "$media/kernel-qemu" -Ramdisk "$media/ramdisk.img" `
  -Package org.longreachqt.examples.multimedialab `
  -ApplicationArguments '--tts-behavior' -AndroidSdk $env:ANDROID_HOME
```

Use `armeabi-v7a` and its corresponding root/media for ARMv7. The diagnostic
requires the generation-bound normal multimedia APK and explicit package;
strict/probe/batch modes and mixed arguments are rejected before launch.
Its validated stdout is hashed again after cleanup. Natural application exit,
fatal-log checks and owned host-tree closure remain independent requirements.
The result is a single-case diagnostic with `qualification=false`.

Checks cover Android readiness/voices, short completion, four repeated short
completions, stop, a bounded250ms paused observation followed by resume,
replacement and destruction/recreation of an active engine. State signals
must arrive on the QObject owner thread. Android Qt5 resume restarts the saved
utterance; sample-position continuation is not claimed. The250ms windows are
bounded observations, not proof against arbitrarily late callbacks; deterministic
host regressions separately exercise stale queued delivery and engine lifetime.

Synthesis requests volume zero, but the API10 TtsService ignores per-request
volume. These checks can produce sound; successful states do not establish
audible output. Host routing regressions now cover two live speech engines and
the legacy package-wide completion listener. SDK/APK rebuild and guest
requalification of that source fix remain separate from the recorded results.
Source/recording tests or cross-compiled component objects do not qualify an
actual Android TTS engine; fresh completed guest receipts are still required.
The [API21 diagnostic route](qt5-android-lollipop.md#explicit-tts-behavior-diagnostic)
uses the same observations with the API21 engine callback path.


### Two live engine owners

The separate common `multimedia-lab --tts-owners` mode now has a
[native API10/x86 result](../results/android-qt5-api10-x86-tts-owners-20261211.md):
5/0/0 for two initialized speech instances, three owner-local completions
without unrelated state transitions, then completion after the second
instance is destroyed. Nine current APKs were compiled and packaged from
retained SDK70e8; the SDK itself was not rebuilt.

Use the standalone command above with `-ApplicationArguments '--tts-owners'`
and a fresh output directory. It requires the generation-bound multimedia
APK/package and stays `qualification=false`. The old eight-check speech mode
is unchanged. This selected32-bit result does not qualify audible output,
arbitrarily late callbacks or other unqualified ABIs.

### Explicit main return and TTS observation limits

On API10/API21, Qt5's explicit native-main return requests Activity finish and
immediately performs Qt/JNI/thread cleanup followed by `System.exit(0)`. This is
the bounded shutdown workaround, not a normal Activity lifecycle completion:
later `onPause`/`onStop`/`onDestroy` delivery is not guaranteed. GUI pause/resume
while main is still running is a separate behavior. Host tests mock process exit;
their late `onDestroy` call checks idempotence and does not prove guest delivery.

The TTS probe checks Qt-facing state order. Below API15, `Speaking` means the
request was accepted for enqueue; API15+ uses the provider `onStart` callback.
Neither observes audio onset. Ready/Paused after stop/pause and a 250ms stable
window do not prove that native audio work stopped or exclude arbitrarily late
callbacks. Resume restarts the phrase; sample-position continuation is unqualified.

## Reusing pinned host dependencies

`-HostDependenciesImage` optionally reuses a host-only package image from the
same existing `longreach-qt4-android-donut:llvm21` compiler. Qt5 requires git,
Java17 and pkg-config; the shared Qt6 dependency image is also sufficient.
To prepare a minimal Qt5 provider while the pinned archive is available:

```powershell
docker build --platform linux/amd64 --target host-dependencies `
    -f docker/qt5/android/Dockerfile -t qt5-android-host-deps:llvm21 .
./scripts/build/qt5-android.ps1 -Mode sdk -Abi x86 `
    -HostDependenciesImage qt5-android-host-deps:llvm21 -NoCache
```

This mode records the immutable provider ID and checks compiler ancestry,
actual compiler/resource bytes, APT configuration/pins and required package
versions. It preserves a local content-specific input tag and uses the same
provider for failed-build log export. `-NoCache` rebuilds the Android runtime,
OpenSSL and Qt while keeping the matched compiler. New SDK provenance records
the actual host inputs. Reuse does not qualify SDK libraries, APKs or a guest run.

## Pinned x86 API10 runtime

The x86 suite uses official `x86-10_r05.zip`, pinned by archive SHA-256 in
`qt5-android-api10-inputs.json`. The separate
`qt5-android-api10-runtime.json` lock records the extracted system, userdata,
kernel and ramdisk member sizes and hashes. The standard suite verifies the
selected members before and after its batch, records `runtime-inputs.json`,
and binds that receipt's hash into the batch identity shared by its cases.
A changed selected member fails verification. This boundary covers these four
files; it is not an assertion that all guest state is immutable during execution.
