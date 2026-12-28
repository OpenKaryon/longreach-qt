# Android generations, packaging and result coverage

Use the independent `sdk`, `examples`, `package` and `test` modes in each
target guide. Run native builds and emulator guests sequentially. Saved-APK
packaging and tests consume an existing generation and never build Qt.

## Validation snapshot 2026-12-09

The [new Qt5/API10/x86 snapshot](../results/android-qt5-api10-x86-20261209.md)
binds a rebuilt target SDK, eight common applications, all 14 required cases
and a separate eight-case TTS control. Software QML limits and preserved
failures are explicit. It is a bounded follow-up, not a replacement for the
complete Android qualification matrix; fresh Qt6 qualification remains open.

## Completed generations and ownership

Each phase holds an OS file lease on `.longreach-artifacts.lock` in its output
root. Nested phases reuse the owning handle; the file's presence alone is not
a lock. Direct package entry points and Python collectors use the same lease.

| Phase | Completion record | Bound inputs |
| --- | --- | --- |
| SDK | `sdk-report-inventory.json` | Exact producer report set and hashes |
| Export | `sdk-report-source.json` | Verified inventory and immutable SDK image |
| Examples | `examples-manifest.json` | SDK, ABI, native sources, runtime and deployments |
| Package | `apk-manifest.json` | Native generation, packaging inputs, keys and APK hashes |
| Test | Case receipts and final results | APK generation, guest/media, coverage and cleanup evidence |

Examples and package modes reserve an in-progress marker before modifying
outputs. Failure leaves the marker and prevents later consumption. Stop the
producer, verify ownership has ended, archive the failed logs/marker and rerun
the entire failed phase. Never mark a partial generation complete manually.
Old outputs missing the current receipt chain require an explicit refresh.
Saved-APK tests retain the report snapshot and image-ID files; Qt5/6 do not
need the original SDK/deployment directories for that phase.

Packaging captures Java adapters, scripts, Build Tools 36.0.0, platform 35
jar/AIDL, the actual compiler JDK and JAVA_HOME/PATH runtimes. Recursive JDK
inputs include `ct.sym`; only `src.zip` is excluded. Tool hashes use relative
labels, with host roots stored separately. Development keys are established
before capture and reused. Completion rechecks all captured inputs and keys.
A Java-only host-adapter edit can be repackaged; changing native deployments,
the runtime or the SDK's Java template/JAR requires examples mode.

Qt4 API10/21 uses schema3 native/APK receipts and twelve JNI clients.
`apk-packages.json` records each profile; the aggregate APK manifest binds it
to the native generation and packaging inputs. Embedded JNI/runtime bytes
must match. Tests use saved native files and report snapshots without a Docker
build. API4 has its own `donut-native-*`/`donut-apk-*` receipts; see the
[Donut guide](qt4-android-donut.md).

Qt4's retained source/client caches are separate from disposable run outputs.
An occupied client volume/container slot refuses a new producer. Inspect and
recover an interrupted container explicitly; do not purge its cache as part
of routine rebuilds. Installed mkspecs have their own exact export receipt and
must work independently of the retained source tree.

## SDK and packaged native metadata

SDK exports verify the exact producer inventory before replacing reports.
Qt4 uses `sdk-reports/`; Qt5/6 retain flat report paths. Previous snapshots go
to `sdk-report-history/`; identical verified snapshots retain timestamps.
Report refreshes preserve native caches, APKs and individual runs.

APK metadata requires a complete little-endian ET_DYN ELF header for the
selected class/machine. ARM additionally requires compatible EABI5/base-float
attributes. Producer reports check selected relocation/ABI metadata; those
checks do not establish full loader resolution or native execution.
API10 Qt5 producers also require API21 symbol-name availability reports.
These are static availability checks; loading the APK remains a guest test.

Current runtime recipes place LLVM's generic atomic provider once in
`libc++_shared.so`; `runtime-atomic-exports.txt` is a required producer report.
Export metadata does not qualify cross-DSO contention or static client links.
Historical SDKs lacking current reports are not backfilled automatically.

## Host inputs and build timestamps

The standard Android LLVM tools image is produced by
`docker/qt4/android/Dockerfile`, which applies the default apt snapshot
`20261019T000000Z`. Qt5/Qt6 `host-dependencies` stages inherit that image's
apt sources through `compiler-base`; their later `apt-get update/install`
uses the inherited snapshot. `APT_SNAPSHOT=none` explicitly selects live
sources when producing the tools image. A custom tools image must be checked
separately. Producer image identities and package inventories still describe
the actual inputs; a snapshot date alone is not a complete binary build seal.

The shared OpenSSL helper used by Qt5 Android, and Qt6 Android's separate
OpenSSL helper, default `SOURCE_DATE_EPOCH` to the extracted source archive's
`Configure` timestamp. A caller-supplied nonnegative integer is preserved,
including zero; invalid values stop before Configure. OpenSSL uses this value
for its embedded build date. This removes that wall-clock timestamp input;
it does not establish bit-for-bit reproducibility of the complete SDK or
change historical producer hashes. Existing SDKs require an explicit rebuild
to incorporate the helper changes.

## Qt5 SDK native build logs

New Qt5 SDK producers preserve complete Qt configure, QtBase build/install
and remaining-module build/install output in `qt-sdk-build.log`, independently
of BuildKit console clipping. Validation output and each phase exit code are
recorded separately. Logs from reused native layers are retained and labelled;
a report-only update does not claim that cached Qt code was rebuilt.

The public SDK entry point creates an attempt ID as a BuildKit secret. The
ABI-specific cache retains phase logs after a failed RUN. On failure it exports
`sdk-failures/<attempt>/logs/` through the independent `sdk-failure-reports`
target, without replaying native compilation or propagating `--no-cache`.
The original build error remains authoritative if log export also fails.
A failure before the Qt stages may have no native log to export.

Direct Docker builds must also supply `--secret id=longreach-sdk-log-id,src=<file>`
with a fresh attempt ID for each invocation; the Qt build stages require this
secret. For failure export, pass that same ID as `QT_BUILD_LOG_ID` to the
`sdk-failure-reports` target. There is no shared `manual` producer fallback.
Inherited logs and exit codes always come from the selected cached build layers;
an old attempt directory cannot override their bytes. Restarted phases discard
only their own and later phase bookkeeping before recording new output.

Attempt directories in `longreach-qt5-sdk-<ABI>` are retained deliberately,
including failed attempts, and have no automatic size limit or expiry. Each
actual build attempt can add several MiB. Successful images seal the native
transcript in their producer reports; failed attempts require the independent
export above. Archive exported logs and verify their hashes before manually
removing a specific attempt. Do not clear the whole builder cache to manage
these logs, or remove a failed attempt before its export is confirmed.

Successful SDK images seal the nonempty combined log in schema2 producer
reports; examples mode exports it with the other SDK reports. Original schema1
SDKs remain readable. Missing historical compiler output cannot be reconstructed
or retroactively added to an old sealed SDK.

## Qualification gates

[`android-baselines.json`](../../scripts/run/android/android-baselines.json)
defines per-Qt/API/ABI PASS floors, permitted SKIPs and required named results.
Runners and final collectors apply the same policy. Outcomes must be unique
and agree with their summary. Review actual platform reports before changing
a baseline; extra passing checks do not replace a required capability.

| Profile | Complete suite |
| --- | --- |
| Qt4 API10/21 installed SDK | 12 cases, including Android input/lifecycle instrumentation |
| Qt5 API10 ARMv7 / x86 | 13 / 14 cases; x86 starts with `atomic-cow` |
| Qt5 API21 | 13 cases, including core/extended and both galleries |
| Qt6 API21 | 11 cases, including both galleries |

API4 retains its smaller matrix and intentional multimedia/OpenGL omissions.
Strict C++23 independently requires all 25 named checks, exactly 25 PASS,
zero FAIL and zero SKIP. Ordinary device/platform SKIPs remain explicit.
The Qt5 API10 ARMv7 extended policy binds its three native sensor outcomes
to an independent Android C API inventory. A nonzero inventory requires all
three PASS results. Only an observed `count=0` permits their named SKIPs;
missing, negative or ambiguous inventory evidence fails. Those SKIPs do not
qualify native sensor queues. Other SKIP names and the 106 ordinary PASS floor
remain enforced, and the collector records native sensor coverage separately.
Qt5/6 also require the four timed mutex/semaphore results and observations:
wakeups wait at least 100ms, timeouts at least 150ms, each below 4500ms, with
an unavailable resource before arming and a joined worker. At most three
fast-path setup retries are allowed. These observations do not trace syscalls.
The core selftest floors are Qt5 API10 ARMv7=213, Qt5 API10 x86=215,
Qt5 API21=212 and Qt6=296 (x86=297). Qt5 API10 x86 additionally requires the
named Core/Xml compatibility results and permits at most 61 SKIPs.
Changing those native checks requires examples mode, not merely repackaging.

Guest CPU receipts bind `/proc/cpuinfo` and the baseline decision. Every x86
processor needs SSSE3; x86_64 additionally needs cx16, lahf_lm, pni, popcnt,
sse4_1 and sse4_2. AVX is not required. Kernel flags are metadata, not an
instruction-execution probe. ARM evidence carries no x86 feature claim.

## Standalone API10 case state

`scripts/run/qt5-android-gingerbread.ps1` owns both the artifact root and case
directory. Use `-ArtifactRoot` for custom layouts and keep case outputs
separate from APK/media/SDK/script inputs and the artifact root itself.
Each attempt reserves an ID-bound pending marker, then archives the complete
prior attempt under `previous-<id>/`. Failed preflight preserves prior bytes;
interrupted history is retained for recovery. No automatic history purge runs.

Suites create a fresh `batch-receipt.json` binding the SDK, APK manifest,
ABI/API and emulator hash. Case receipts bind that batch, APK/stdout hashes,
power policy and attempt identity; collectors reject pending or mixed batches.
APK/manifest bytes are rechecked across installation, execution and cleanup.
A standalone case or `RuntimeProbe` has `qualification=false` and cannot be
merged into a qualified suite. A new failed collection clears old aggregate
results while preserving individual attempts.

## Observed process termination

Qt5 API10 and Qt5/6 API21 require a native zero return marker followed by a
matching application start/death PID pair and two logcat/ps observations of
absence. Restarts, debuggerd crashes, fatal errors or forced app termination
fail the case. `process-exit.json` binds the observed logs/PID; collectors
recheck it. This is observed termination, not an OS exit-status capture.

API10 starts a file-backed logcat capture before the case marker and Activity
launch. Its ADB client joins the emulator's existing Windows job. A readiness
marker and a fresh fence for every snapshot preserve and bind records beyond
the kernel ring's retention. Capture ownership and snapshot hashes are checked
again after the whole job exits; missing markers, stalled capture and late
fatal records still fail qualification.

API21 additionally retains post-release raw/scoped logs per case before the
next log reset, plus an owner-bound `final-logcat-capture.json`. Selected and
WAV runs use the same final-capture checks. API10 completes its receipt only
after final logs and owned-emulator shutdown. Historical reports missing this
chain remain historical; see the [old exit-evidence correction](../results/qt5-android-api10-exit-evidence-20261123.md)
and [later measured sensor result](../results/qt5-api10-sensor-queue-lifecycle-20261123.md).

## Resident Qt4 case release and final capture

Qt4 ProbeActivity records JNI return while remaining resident. Runners then
force-stop/uninstall the package and capture raw/scoped logs before the next
profile resets logcat. Case hashes and the final owner-bound capture preserve
that observation and reject fatal cleanup. Instrumentation has its own bounded
completion check. This establishes resident-JNI cleanup, not natural JVM/native
destructor exit. Selected-profile runs retain evidence without a full aggregate.

## API21 launch classification

`emulator-launch.json` records argv/effective GPU; `run-options.json` records
application options. Cases bind both and the canonical app/APK pairing.
Plugin debugging, `-QtQuickBackend software` and `-Gpu mesa` are diagnostics:
even a complete passing run has `qualification=false`. An explicit x86
Activity Manager helper on an x86_64 guest preserves the measured full-suite
counts but adds an `activity-manager-abi-workaround` qualification condition,
including the helper ELF SHA256. JSON and rendered tables state that default
AM64 and general AM32 reliability are unqualified. Intel `on` and `mesa`
both use SwiftShader GLES, but the nondefault request keeps its diagnostic
classification. API10's software Qt Quick baseline remains ordinary there.

### Single-core Binder diagnostic

For Qt5 or Qt6 on API 21 x86_64, use a separate run name and keep the
same APKs, GPU and Activity Manager helper as in the two-core comparison.

```powershell
./scripts/run/qt6-android-suite.ps1 -Abi x86_64 -SingleCore -RunName binder-one
```

The Qt5 wrapper accepts the same options. The launcher retains Nehalem,
sets `hw.cpu.ncore=1` and records `single_core=true` in both launch files.
The runner checks that only CPU 0 is visible in `/proc/cpuinfo`. The full
collector checks the AVD and guest evidence again and reports
`qualification=false` even if every case passes. A clean run helps isolate
intermittent Binder crashes in the guest's `am` and `pm` processes.
The default stays at two cores. Older launch files omit the flag.

### Aggregate result fields

A completed Qt5/Qt6 API21 `final-results.json` separates passing the required
checks from qualifying the recorded launch mode:

| Field | Meaning |
| --- | --- |
| `all_required_passed` | Every required case passed the collector's checks for the current APKs, evidence and baseline. Permitted named SKIPs may remain; this field alone does not establish qualification. |
| `qualification` | The successfully collected run qualifies for its recorded launch profile. Consumers must require `true` for a qualification claim and preserve any explicit `qualification_conditions`. This does not qualify physical hardware behavior. |
| `diagnostic_reasons` | Reasons the launch is classified as diagnostic instead of qualifying. A qualifying aggregate has an empty list; a diagnostic aggregate records the applicable reasons. |

`all_required_passed: true` together with `qualification: false` and nonempty
`diagnostic_reasons` is a normal result for a fully passing diagnostic run.
It means the required checks passed in that diagnostic mode; it is not a
qualification of the ordinary launch profile. Consumers must not substitute
`all_required_passed` or collector exit code zero for `qualification`.
Missing or failed collections do not constitute a completed passing aggregate.
Other Android collectors and historical report schemas have their own scope;
absence of these fields must not be interpreted as implicit qualification.

`emulator-media.json` and `emulator-identity.json` bind pinned archives,
prepared frontend/backend dependencies, kernel, ramdisk, system, initial
userdata, argv and CPU configuration. QEMU2 AVD inputs are snapshotted before
launch. Immutable media are checked again after cleanup; guest data remain
writable. Extraction caches verify their archive/recipe/file inventory and
preserve old or interrupted staging for explicit recovery.

## Host process ownership and completion receipts

Emulator runners require Windows 10+, PowerShell 7 and Python 3.11+.
The supervisor starts the frontend inside a Windows Job Object and owns its
descendants. Parent death and cleanup terminate that owned tree, including
engines surviving frontend exit. A bounded grace precedes forced host shutdown;
this host policy remains separate from application natural-exit checks.

`host-process-request.json`, `host-process-owner.json` and
`host-process-exit.json` bind argv, original owner, empty final tree and closed
logs. `emulator.pid` is the frontend; `emulator-supervisor.pid` is the retained
supervisor. Collectors require matching emulator invocation and root-lease
lifetime. The supervisor retains a duplicate lease until shutdown completes.
Old receipts must not be reconstructed as evidence of a new run.

Backend `windows-job-startup-v2` also holds a non-waiting Global Windows mutex
until the owned tree exits. This coordinates Longreach emulator trees across
checkouts, not unmanaged programs or SDK producers. Read-only emulator process
preflight checks producers and runners without stopping unrelated software.
Use the suite/raw runner for lifecycle management; a caller using the starter's
`-PassThru` must keep its PowerShell owner alive for the guest lifetime.

## ADB endpoint and command deadlines

To select a separate local ADB endpoint, set both variables in the invoking
PowerShell process (choose a free port):

```powershell
$env:ADB_SERVER_SOCKET = 'tcp:localhost:5048'
$env:ANDROID_ADB_SERVER_PORT = '5048'
./scripts/build/qt5-android.ps1 -Mode test -Abi x86 -RunName suite-1
```

Socket-only or port-only settings also work; conflicting choices fail. The
request freezes a loopback endpoint for frontend and explicitly addressed
clients. Ambient environment changes cannot redirect an active bound run.
The scripts do not own or automatically stop the shared ADB daemon. Automatic
private-server lifecycle and exclusive device discovery remain unimplemented.

Ordinary ADB requests have 15s budgets, `am`/`pm` 30s and transfers/install/remove
180s. Classic x86 API10 APK push allows 600s and records elapsed time in
`apk-push.json`. Native diagnostic probes use 180s. Execution and output drain
share a budget; client timeout cleanup allows one additional second. Boot,
process-exit and final-log queries have their own shorter deadlines.

For an already-built corrected classic x86 frontend, pass
`-Emulator /absolute/path/to/emulator-x86.exe` to Qt5 test mode. Adjacent BIOS
files must exist. The suite uses classic arguments and requires the COW case;
it never builds or patches an emulator. Other ABIs/modes reject the override.

## Focused diagnostics and script layout

The shared API21 runner supports `-QtMajor 5 -Api10Compatibility -Abi x86`
(or `armeabi-v7a`) for one ready API10 core APK on an API21 guest. It preserves
the API10 policy and writes `api10-on-api21-result.json`, always a diagnostic.
`-QtMajor 5 -SoundCacheTeardown` instead selects the extended WAV diagnostic
and `sound-cache-result.json`. These routes use normal generation/exit/final-log
checks; neither replaces a full suite or qualifies untested ABIs.

The standalone Qt6 probe consumes five separately built inputs under `probe/`:
`cxx23-probe`, `libc++_shared.so`, `atomic-probe` and two atomic worker DSOs.
Remote mkdir/chmod success and each input hash are recorded. Its cross-DSO
output must identify the common provider, two workers, 24-byte handoff and one
zero exit. Source fixtures alone do not qualify compilation or guest contention.

Public entry points stay under `scripts/run/`; shared Android implementations
live under `scripts/run/android/`, target build helpers under `scripts/build/`,
and Android fixtures under `scripts/tests/android/`. CI lists the corresponding
fixtures. Build recipes and reusable checks stay public; local working diaries
and raw lab protocols live in the private test lab, as for other targets.
Historical result reports identify their tested SDKs and never qualify changed
producer recipes, current source or other ABIs by implication.


API10 packaging additionally checks all nine native application deployments
against direct DT_NEEDED providers and the sealed API21 platform export context.
This requires a new SDK report format and an explicit SDK/examples refresh;
packaging does not download an NDK or implicitly rebuild a historical SDK.
The checker's reusable implementation is under `scripts/build/android-api21/`.

Qt5 SDK validation runs the source-bound clock and sensor callback probes;
API10 x86 also runs the futex and wait4/PIC probes. CI discovers Android test
modules and PowerShell fixtures, and runs the freestanding futex probe with its
host compiler. These host checks do not qualify an Android SDK/guest by themselves.
The owned-host `frontend_signaled` field means a signaled Windows process handle
after wait, not a delivered shutdown signal; the receipt states its passive
grace/Job-termination policy explicitly.

## Independent audio coverage

New Qt5/Qt6 selftests emit `multimedia/default-audio-routes` and separate
`audioinput-construct` / `audiooutput-construct` outcomes. Both outcomes must
match the observed route inventory. The reported totals retain both checks.
For comparison with the historical one-check coverage floor, the Android gate
removes the additional slot: one PASS when either route exists, otherwise
one SKIP. This preserves the old PASS floor and SKIP ceiling for the remaining
checks. An extra audio PASS cannot compensate for a lost ordinary PASS; two
unavailable routes do not permit another unrelated SKIP. Historical combined
reports keep their original policy.

## Qt6 TTS input boundaries

The common `multimedia-lab --tts-behavior` diagnostic keeps its eight-case
summary. Its Qt6 compound input-error check now tries both the exact Android
speech input limit and one character above it. Each must emit one Input error
and independently reset to Ready with an empty error string. A subsequent
short utterance must reach Speaking and then Ready on the same engine.
These observations describe errors, adapter resets and provider completion;
they do not establish audible output or exclude arbitrarily late callbacks.

New transcripts identify `input_boundary_contract=2` and both ordered
`boundary=at-limit` / `boundary=above-limit` attempts. The collector records
validated `input_boundary_evidence`; it is null for historical transcripts
without the marker, which do not qualify the two boundaries. For a fresh
boundary qualification, new Qt6 `-SpeechBehavior` runs require this contract
automatically. The collector independently requires the same contract whenever
it creates or replaces a Qt6 receipt, including direct standalone invocation.
New receipts record `input_boundary_policy=required-v2`. Qt5 retains its own
protocol.

Historical Qt6 evidence without both boundaries can be inspected with:

```sh
python3 scripts/run/android/android-api21-tts.py --root <artifacts> \
    --run <run> --abi <abi> --qt-major 6 --historical
```

This mode checks the recorded evidence under the artifact lease
and leaves existing receipts and case files unchanged. It does not publish a
new receipt. Versioned boundary observations, when present, are still validated.
The Python `validate(..., historical=True)` API provides the same inspection;
`collect()` always applies the current receipt policy.

To validate a standalone Qt6 transcript, require the new contract explicitly:

```sh
python3 scripts/tests/android/require-android-tts.py selftest.stdout --require-input-boundaries
```

Host transcript checks do not qualify a rebuilt SDK/APK or an Android guest.

## Qt5 AndroidExtras behavior

Build the current core `qt-selftest` APK before running this explicit diagnostic.
Its normal smoke counters stay separate. The core APK includes AndroidExtras,
a result Activity and a QtService in the `:longreach_extras` process; the
extended APK does not provide this diagnostic. The core APK retains
`android.app.background_running=true`; its activity-result observations
therefore include that suspension workaround. They do not qualify the same
callback/lifecycle behavior with ordinary Activity suspension enabled.

For API10, use the ordinary `qt5-android-gingerbread.ps1` guest/media arguments,
the generation-bound `apk/qt-selftest.apk`, and package
`org.longreachqt.examples.qtselftest`. Set
`-ApplicationArguments '--android-extras'`, choose a fresh output directory,
and omit `-CaseName`, `-BatchReceipt`, strict/probe and sensor-fixture options.
The APK manifest binding is mandatory. For API21, with `$root` pointing to the
completed target generation:

```powershell
./scripts/run/android-api21-suite.ps1 -QtMajor 5 -Abi arm64-v8a -OutputDirectory $root -AndroidExtrasBehavior -RunName extras-arm64-01
```

The eight checks exercise context/UI dispatch, Intent byte/variant values,
Activity result, cross-process service binding, Parcel/Binder echoes, reverse
Binder callbacks, unbind/destruction and restart in a new service process.
Two processes perform sixteen echo requests and sixteen reverse callbacks.
Each service waits while the host records its live PID, command and birth
identity; after unbind the host requires matching natural-death logs and two
absent-process snapshots before acknowledging completion. Service native0 and
onDestroy files remain separate requirements. A client transcript alone is
insufficient, and a failed observation never releases a success ACK.

The shared observer/evidence verifier lives under `scripts/run/android/`.
`extras-services.json` binds the two host observations; pulled
`files/extras-service-<pid>/` directories preserve the native service reports.
API21 publishes `android-extras-result.json` inside the run. Both entry points
keep `qualification=false`; full suites, controlled Activity metadata A/B,
permissions, physical devices and hardware behavior are separate qualifications.

## Explicit history retention

Android packaging keeps earlier APKs until an explicit maintenance command is
run. Preview APK history retention for an existing SDK/client artifact root:

```powershell
./scripts/build/android-api21/cleanup-history.ps1 -OutputDirectory $root -Keep 2
```

Add `-Apply` to remove the listed older entries. Retention is per application;
current APK contents remain protected. The command holds the artifact lease,
keeps manifests/current APKs/SDKs and leaves unrecognised files alone. It handles
content-hash directories and legacy UUID-named APKs in the known history folders.

For retained Qt4 API10/API21 legacy source backups in the BuildKit SDK cache:

```powershell
./scripts/build/android-api21/cleanup-history.ps1 -OutputDirectory $root `
  -Qt4CacheAbi x86_64 -Keep 2
```

This previews only matching `.legacy-<uuid>` Qt4 trees. It uses the SDK's exact
cache ID with `sharing=locked`, so it waits for an active producer rather than
removing its files. Referenced legacy backups remain protected. Add `-Apply`
after inspecting the list. The cache and its installed/current build trees are
retained; no image or volume pruning occurs. `-ToolsImage` selects the existing
Android LLVM host-tools image. API4 source directories are outside this cache
maintenance command's scope.
