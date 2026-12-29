<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Experimental iOS Simulator application bundles

Original SDK/client/runtime identities and coverage limits are bound in the
[compact qualification snapshot](results/ios-qualification-20261207.md).
Historical checkpoints do not qualify the current shared HEAD.

## Modern C++ runtime

New SDK builds compile pinned LLVM21.1.8 libc++ and libc++abi for the Simulator
deployment target before compiling Qt. All target C++ code uses the installed
runtime headers and private static library; Apple SDK providers stay unchanged.
The static library includes its ABI implementation and hides its definitions
from system frameworks. Compiler-rt supplies the original availability helper.
The SDK fingerprint includes the runtime recipe and source archive checksum;
its installed-file manifest covers headers, libraries and license texts.

A separate native control runs the unchanged 25 shared C++ checks with SDK
libc++16 and own libc++21. That control does not qualify a rebuilt Qt SDK or
the eight common application bundles. Those need their own fresh build and
native checks. Historical SDKs and their recorded SKIP outcomes remain intact.

The common Qt5 Qt3D metaobject repair also has a [fresh non-iOS SDK and strict
link/render control](results/qt5-qt3d-shader-ownership-20261207.md).

## Isolated named-result reports

New exports declare `selftest-results.txt` as their required `result_artifact`.
The runner enables the shared reporter's `LONGREACH_SELFTEST_REPORT` option and
collects that file from the unique per-launch artifact directory. Its complete
Qt identity, named outcomes and summary drive the verdict. The original console
output and console verdict remain in the receipt, including interleaved warnings.
The mandatory report stream stays open when an application rotates its diagnostic log.
Missing, incomplete or failed declared reports cannot fall back to a passing
console. Historical manifests without this field retain their console route.

This changes collection of results, not checks, timeouts, SKIP rules or renderer
selection. The earlier Qt5 run with gray particles retains its pixel FAIL.
The later color check below applies only to the rebuilt gallery.
Channel qualification requires current-client reports, exact names and actual installed hashes.
Both modern Qt5/Qt6 API-only controls pass; see the [isolated-report proof](results/ios-isolated-reports-20261210.md).

## Local IPC fixture — 2026-12-10

Same-binary Qt5/Qt6 controls on original iOS17.2/21C62 identify the long
Foundation temporary path as the cause of local socket and QtRO binding skips.
The runner now supplies a short owned socket directory per launch; both named
checks pass with real local transport. See the [source attribution and native
controls](results/ios-modern-local-ipc-20261210.md). This covers one common
application per Qt version; fresh full-eight API/QML/GL regression remains open.
Retained SDK identities and historical checkpoints below stay unchanged.

## Clean recipe qualification — 2026-12-05

Fresh Qt5/Qt6 SDK17.2 builds with the same legacy backports repeated API 492/0/116 and 485/0/99, separate QML 50/0/0 and GL 4/0/0 each, negative identity and eight ordinary GUI scenes each.
See the [clean SDK/client recipes and scope](ios-legacy-build.md).
Earlier checkpoints below refer to their original binaries and retain their
coverage limits. This does not qualify device ARM/signing, hardware, earlier
research floors or full lifecycle behavior.

The iOS recipes package the existing applications from `tests/` as static,
flat `.app` bundles. Android, desktop and iOS use the same application sources,
UI and selftests. Platform integration lives in the common build helpers and
capability guards. There is no separate collection of iOS demonstrations.

Qt5.15.19 and Qt6.8.5 build the same eight common applications with LLVM21.1.8,
x86_64 Simulator and SDK17.2: `qt-selftest`, `widgets-gallery`,
`graphics-gallery`, `painting-lab`, `multimedia-lab`, `gl-heavy-gallery`,
`quick-qml-gallery` and `network-gui`. All16 bundles have passed compilation,
strict Apple linking, packaging and actual Mach-O/plist identity checks.
Both application stages consumed their installed SDK read-only. Qt5 reused a
recorded SDK cache including an earlier Qt3D component rebuild. Qt6 used a
derived prototype SDK: only the installed UIKit plugin changed for the raster
backing-store fallback below. This is native application evidence against
those recorded SDKs, not a clean rebuild of both complete SDKs.

## Native Simulator checkpoint — 2026-12-03

On x86_64 iOS17.2, all eight shared applications passed their native API suites:

| Application | Qt5 PASS/FAIL/SKIP | Qt6 PASS/FAIL/SKIP |
|---|---:|---:|
| qt-selftest | 273/0/87 | 247/0/86 |
| widgets-gallery | 87/0/9 | 92/0/4 |
| graphics-gallery | 32/0/0 | 32/0/0 |
| painting-lab | 12/0/4 | 17/0/0 |
| multimedia-lab | 4/0/0 | 4/0/0 |
| gl-heavy-gallery | 53/0/6 | 55/0/4 |
| quick-qml-gallery | 24/0/10 | 31/0/5 |
| network-gui | 7/0/0 | 7/0/0 |
| **Total** | **492/0/116** | **485/0/99** |

Separate `--gallery-selftest` runs passed 50/0/0 for each version, visiting all
fourteen actual QML pages and saving fourteen native window images. The checks
cover navigation/page bounds, visible table delegates and their Boolean values,
nonuniform page content, real shader colors and particle pixels. A negative
control rejected an otherwise successful application when its expected Qt
version was deliberately wrong. After the last Qt3D depth-format fix, only the
changed GL application was rebuilt and rerun for both versions; its counts in
the table remained unchanged. The other seven applications retained their
full-run evidence.

All seven GUI applications were also opened normally. Manual observations
include fitted Widgets buttons/Apply, raster scenes, Cyrillic/CJK text, local
TCP echo, QML text input/backspace, popup open/close and StackView navigation.
Charts, all three DataVisualization pages and the five-mesh Qt3D scene render
inside their pages with working tab navigation. One QML Home/return cycle per
version retained the selected page/state. These observations do not qualify
every control, native dialog, gesture or lifecycle transition.

The fixes remain in the common examples and platform integration:

- UIKit raster windows in Qt6 select an OpenGL ES backing store if Metal has
  no device. ES exposure waits for application activation. Metal-capable hosts
  retain Metal; explicit Metal surfaces are unchanged.
- Native GL pages are created on first visibility with the real top-level
  parent. Embedded windows use their container rectangle; ES capability gates
  are separate from desktop GL gates. Portrait camera fitting and natural-size
  text keep the Qt3D catalogue readable. Qt3D's global depth/stencil format is
  retained until its asynchronous render context is created; restoring the
  earlier default could omit depth and let the floor cover meshes.
- Qt6's OpenGL gallery defaults Qt3D to its OpenGL renderer as well as an OpenGL
  window API, respecting an explicit `QT3D_RENDERER` override. The RHI/OpenGL
  renderer crashed on this software Simulator host; that SDK backend remains
  unqualified.
- The common QML shell and pages reflow in narrow windows. TableView uses real
  column delegates; particles use their actual texture. Qt6 shader packages
  are compiled by the matching host `qsb`, without adding a target ShaderTools
  requirement to existing Android SDKs.

Qt5's batching path can report ShaderEffect Error with an empty log even while
the linked effect draws. Its render check preserves that status observation
and requires an empty log plus actual green/blue gradient bands and yellow
source-texture pixels; a magenta error fallback cannot pass. Qt6 also requires
non-error diagnostics. This does not claim to fix Qt5's status bookkeeping.

Named SKIPs remain missing capabilities, not implemented features. No physical
device, ARM64/signing, camera/microphone recording or audible output was
qualified. Full background/resume/termination coverage and earlier OS floors
remain open. Build deployment targets do not establish the lowest working OS.
The earlier [QtCore controls](ios-qtcore.md) have separate native11/11 results
for both versions; [Qt4](ios-qt4.md) has separate common-app results on iOS4.3.
Shared Widgets/audio changes also passed a focused Qt4 regression of two apps
(254 PASS/0 FAIL/129 SKIP); this was not a new full eight-app Qt4 run.
No new Android runtime qualification is claimed by this followup.

## Build the SDK, then the shared applications

Use the ready LLVM21 macOS host images, pinned Qt archives and a complete SDK
from a licensed Xcode 15.2 installation described in [ios-qtcore.md](ios-qtcore.md#inputs).
The normal pinned `llvm-project-21.1.8.src.tar.xz` archive is also required
(SHA256 `4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142`).
The recipe builds its unmodified compiler-rt availability helper for iOS
Simulator, preserving real runtime version checks. Apple SDKs, Xcode and
runtimes are not distributed here. Build containers run
offline with read-only inputs. Only the `gpl-enabled` license profile is
implemented. These experimental targets are outside `build-all`.

For the first four applications, run the SDK and examples stages sequentially:

```sh
make qt6-ios-simulator IOS_PROFILE=qml IOS_SDK=/path/iphonesim-sdk.tar.xz IOS_SDK_SHA256=<sha256>
make qt6-ios-simulator-examples IOS_PROFILE=qml IOS_APPS=graphics-gallery,painting-lab,network-gui,quick-qml-gallery IOS_SDK=/path/iphonesim-sdk.tar.xz IOS_SDK_SHA256=<sha256>
```

Use `qt5-ios-simulator` and `qt5-ios-simulator-examples` for Qt5. Both stages
must use matching profile, SDK, image and recipe inputs. `IOS_JOBS=3` is the
default; `IOS_IMAGE` selects a ready image. The direct coordinator also accepts
external downloads and an output directory:

```sh
python scripts/build/ios-examples/run.py qt5 --profile qml --apps graphics-gallery,painting-lab,network-gui,quick-qml-gallery --downloads /path/downloads --sdk-archive /path/iphonesim-sdk.tar.xz --sdk-sha256 <sha256> --output /path/output
```

The direct default stage is `all`; `--stage sdk` and `--stage examples` split
the phases. A named Docker volume retains each SDK's build objects and installed
libraries. The examples stage mounts that SDK read-only and uses a separate
volume. Fingerprints cover source and SDK archive hashes, image identity,
recipes, common Qt patches and application sources. A changed input selects a
different cache. Failed containers and logs are retained; successful containers
are removed after export. The coordinator shares the project's SDK build lock.

Use `full` for `widgets-gallery`, which also exercises MultimediaWidgets.
Profiles stage module coverage: `widgets` adds SVG (and Qt6 StateMachine/Scxml),
`qml` adds QML/Quick/Controls, and `full` requests the remaining suite modules.
`full` is the default and supplies the modules for the common suite. A profile name alone
does not promise that every upstream module supports iOS. `IOS_APPS` explicitly
selects existing apps; omitting it requests all eight. Upstream excludes SerialPort on UIKit in both generations and SerialBus
in Qt6. Qt5 SerialBus can retain CAN/Modbus TCP without its serial RTU feature.
Qt5 also excludes QPrinter/PrintSupport on UIKit. The shared painting/widgets
applications retain their raster, text and QtGui PDF writer checks, with named
SKIPs for missing printer/dialog/preview APIs. These applications are still built.
The shared checks report unavailable capabilities by name. Other missing
required modules remain configure errors. Android/desktop module requirements
are unchanged. `smoke-runner` is desktop-only: the host launches
installed mobile applications. These build profiles do not introduce different
application sources.

The export is `artifacts/ios-simulator/<generation>/<fingerprint>/examples.tar`,
or the selected output directory. It contains `.app` bundles, `apps.json`,
executable SHA256 values, actual Mach-O metadata, build logs and the native
runner. The compiler uses the original SDK's libc++ and an explicit Simulator
platform. Qt5 targets iOS12.0 and Qt6 targets iOS16.0 at build time; runtime
coverage must be recorded independently. Qt5 deployment12 uses the older
`LC_VERSION_MIN_IPHONEOS` load command; its x86_64 architecture and Simulator
bundle platform identify the Simulator ABI. Qt6 uses `LC_BUILD_VERSION` with
an explicit Simulator platform. The exporter records the actual command.
Libraries use C++17 and applications
request C++23; this does not qualify the entire C++23 standard library.

## Run on a Mac

Transfer and extract the archive on a Mac with Xcode 15.2 and the iOS17.2
runtime. Obtain the UUID of an available x86_64 Simulator with
`xcrun simctl list devices available`. Python3.9+ can run:

```sh
python3 ios-simulator.py --manifest ./apps.json --device <uuid> --output ./native-run-001 --open-after graphics-gallery
```

The runner checks bundle IDs and executable hashes, boots only the selected
device, installs each app and launches its existing `--selftest`. An explicit
`Data Migration Failed` line from `simctl bootstatus` stops the run before
installation, even if Xcode returns zero. Check the saved boot transcript and
confirm that SpringBoard is ready before retrying. An already booted Simulator
can still be displaying the startup screen.

The `launch.exit_code` field records the status of `simctl`. A separate OS
observation is needed to establish the application's own exit status.
A native PASS requires a successful launcher result, one complete summary, matching PASS/FAIL/SKIP
counts, the expected compiled and runtime Qt versions, no failed checks, and any
required image artifacts. Named SKIPs remain visible in the report. Timeouts
are failures; only the selected app is terminated. `--timeout` changes the
per-app limit (default240 seconds). `--env KEY=VALUE` passes an explicit
application setting through `SIMCTL_CHILD_`; record such settings with results.

Every launch gets a fresh `LONGREACH_ARTIFACT_RUN` identifier. Shared artifact
helpers use writable app-private `Documents/longreach/<run-id>` on iOS, leaving
earlier results intact. The runner copies artifacts and their hashes into a
fresh output directory, saves per-app reports and `results.json`, and refuses
to overwrite an existing report directory. Bundle permission descriptions
identify the existing examples' uses of camera, microphone, Bluetooth,
location, motion, NFC, photos and local networking; they do not grant permissions.

`--open-after` requests a normal launch for visual checks after selftests.
Observe actual Simulator rendering, navigation/input and background/resume
separately: a successful launch request or an offscreen image is insufficient
proof of those behaviors. Both profiles configure QML without JIT. Record the actual runtime graphics
backend and any explicit environment choices with native evidence. Unsupported hardware and unavailable APIs must
report explicit capabilities rather than fabricated results. Shut down the
selected Simulator when finished with `xcrun simctl shutdown <uuid>`.


## Check the QML window separately

Use the original `apps.json` from the Qt5 or Qt6 x86_64 Simulator export
and a fresh output directory. With an earlier export that declares
`selftest-results.txt`, use the current runner from `scripts/run/`.

```sh
python3 ios-simulator.py --manifest ./apps.json --device <uuid> --output ./qml-run-001 --qml-gallery
```

This mode selects only `quick-qml-gallery` and passes `--gallery-selftest`.
The original manifest hash and executable identity stay in the report.
A successful render run requires 50 named passes, graphics rendering,
both shader outputs, more than three cyan particle pixels, and all 14
nonempty captures from `quick-gallery.png` through `quick-gallery-13.png`.
Inspect page 09 alongside the `gallery` measurements in the probe.
The ordinary API run still reports each native texture interface separately.
A graphics renderer alone does not identify OpenGL or Metal.

In a newly built Qt6 mobile example, the API run records
`OBSERVE: scenegraph/texture-probe/<requested>` for each compiled backend.
The probe records the renderer during scene graph initialization and again
when painting. A later window can reuse a scene graph without another
initialization signal. Compare `observed` with the requested API, then inspect `complete`,
`handle`, `error` and `result`. An uninitialized scene graph or a different
active renderer cannot demonstrate that the requested API works. A result
of 77 remains a SKIP. Check the original named result for backends that
were not compiled into the SDK.

For a manual check, `--open-after quick-qml-gallery` leaves the app running.
With a matching new Qt5/6 x86_64 gallery and runner, request a separate
interactive journal as well. Use a terminal and a fresh output directory.

```sh
python3 ios-simulator.py --manifest ./apps.json --device <uuid> --output ./qml-run-002 \
  --qml-gallery --open-after quick-qml-gallery --trace-lifecycle
```

Start in portrait on Controls. After the render check the runner opens a new
visual session and waits for Enter. Pause for a second after each step.

1. Select TableView, confirm Alpha is checked, then uncheck it.
2. Rotate to landscape in both directions, returning to portrait each time.
3. Go Home and resume from the app switcher. Check the same tab is selected
   and Alpha is still unchecked. Check it again and press Enter in the terminal.

The journal records changes sampled every 150 ms and application state signals.
The runner checks the launch PID, run ID, event order, reported screen orientations,
window geometry, tab, checkbox and suspended-to-active transition. Losing focus
alone does not qualify. A missing, incomplete or capped journal fails the check.
Inspect `lifecycle` in `results.json` alongside `gallery-lifecycle.jsonl`.
Record any clipping and input issues separately. The journal cannot establish
pixel correctness or the source of the interaction. The app stays open.

### Gallery rotation check on Simulator 17.2

In the shared Qt5/6 example, only the page viewport should fill the split
axis. When the navigation frame also requested the free height, the viewport
could collapse on rotation even though the selected tab and checkbox state
survived. Check that the table remains visible at each step, including the
first landscape frame. Static portrait captures alone missed this regression.

On 2026-12-28 the rebuilt x86_64 galleries ran on an iPhone SE (3rd generation)
Simulator, iOS 17.2 (21C62), Xcode 15.2. Both passed 50 render checks with
14 frames and colored particles. XCTest exercised both rotations, Home,
resume and a second edit of Alpha. The journal verified the same PID and
run ID across the interaction. The separate API counts were 24/0/10 for Qt5
and 30/0/6 for Qt6 (PASS/FAIL/SKIP). Qt6 confirmed an OpenGL handle.
The Metal request observed OpenGL and returned 77. The Simulator's default
Metal device was nil. This checkpoint covers only the gallery.

For the separate Qt6/original SDK5.0 experiment, see
[Qt6 legacy GUI and the same eight common examples](ios-qt6-legacy-gui.md).

The [shared-application controls](results/ios-common-regressions-20261207.md)
record fresh Qt4/Qt5/Qt6 desktop clients, independent audio-direction checks and
the remaining Android/iOS native qualification gates.

The [clean Qt5/iOS4.0 checkpoint](results/ios-qt5-ios40-clean-20261207.md)
now confirms a complete final SDK build, eight new shared apps and native
API 507/0/103, QML 50/0/0, GL 4/0/0 and WAV 12/0/0 with exact producer bindings.

The [separate clean Qt5/SDK4.3 branch](results/ios-qt5-ios43-clean-20261207.md)
now passes API 507/0/103, QML 50/0/0, GL 4/0/0 and WAV 12/0/0 with new SDK/client
identities; this is distinct from forwarding the SDK4.0 binary to runtime4.3.

The [clean Qt6/iOS5.0 checkpoint](results/ios-qt6-ios50-clean-20261207.md)
now binds a fresh complete selected SDK and eight current common apps to
native API 500/0/86, QML 50/0/0 and GL 4/0/0. Available audio output PASS and
absent input SKIP are separate; this is not a Qt6 WAV playback qualification.

The [current-client Simulator17.2 regression](results/ios-modern-20261208.md)
now passes Qt5 API 493/0/116 and Qt6 API 486/0/99, each QML 50/0/0 and GL 4/0/0.
Both retained SDK identities, new source/binary/native records and 16 reviewed
ordinary captures are bound explicitly; raw images/logs stay local.
