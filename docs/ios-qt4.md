<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Experimental Qt4 on the legacy iOS Simulator

## Unsigned ARM preparation

An explicit device profile now builds an original ARM SDK and exports the
same common applications as unsigned `.app` bundles. A clean ARMv7/iOS3.2
SDK and all eight apps have compile/link/package evidence; current i386
clients also pass API 370/0/129 on original Simulator3.2 and4.3 using retained
SDKs. See the [result and limits](results/ios-qt4-arm-preparation-20261211.md).
The default remains `--target-platform simulator --architecture i386`.

For the selected research ARMv7/iPad-family3.2 profile, supply an unchanged,
licensed original `iPhoneOS3.2.sdk` archive and its own SHA256. Omit Simulator
host-provider inputs. With the pinned source downloads and built toolchain:

```sh
python scripts/build/ios-qt4/run.py --stage all \
  --target-platform device --architecture armv7 --sdk-version 3.2 \
  --sdk-archive /path/to/original-iPhoneOS3.2-sdk.tar.xz \
  --sdk-sha256 YOUR_ORIGINAL_SDK_ARCHIVE_SHA256 \
  --storage ram --memory-gb 16 --jobs 6 \
  --output /path/to/fresh-armv7-sdk --cache-salt YOUR_FRESH_ATTEMPT
```

The CLI also selects ARMv6 and SDK4.3, but those full Qt profiles are not
qualified by the selected ARMv7/3.2 build. Device exports carry no Simulator
runner or signature. Physical loading, API/UI/audio/hardware/lifecycle,
signing and installation require their own qualification.

## AudioQueue output follow-up

Clean Qt4 SDKs and all eight common clients pass API **370/0/129** on
original iOS 3.2/7W367a and 4.3/8F192. The same `multimedia-lab` also passes
the separate silent output mode **8/0/0** on both. See the
[AudioQueue result](results/ios-qt4-audioqueue-20261210.md) for source, SDK,
installed executable and original runtime bindings. Earlier results below
retain their original binaries and counts.

The built-in output backend links AVFoundation and AudioToolbox. It supports
pull/push PCM, pause/resume, stop/reset and synchronous queue disposal before
releasing callback storage. A failed start notifies `stateChanged` even if
already stopped. Audio input remains unavailable. Native streaming currently
qualifies one second of silent 44.1 kHz stereo 16-bit PCM, active stop/reset,
in-flight destruction and unsupported-format error notification. Advertised
additional formats, audible output, device hardware and full lifecycle remain
separate qualification work.

The ordinary `payload.json` still selects the eight common selftests. Each
new export also writes `audio-output.json`, selecting the same multimedia
bundle with `--selftest-audio-output`. Run the additional mode from the
exported directory with the existing collector:

```sh
python guest-run.py audio-output.json
```

Keep its reports separate from the ordinary API batch. The output mode has
eight named checks and records actual progress and error observations; it
does not play a tone or exercise microphone input. Current Qt5/Qt6 builds
compile and link the same common mode, without new native qualification.

## Static TLS recipe follow-up

Fresh SDK `d150cc05` and the same eight common clients, source `d320b89`,
passed **365/0/134** on original3.2/7W367a after the explicit manifest correction
and bounded network return grace. The first collector failure stays preserved.
See the [TLS native result](results/ios-qt4-tls32-20261210.md) for all producer
identities and limits. A [separate fresh4.3 TLS regression](results/ios-qt4-tls43-20261210.md)
with SDK `d07611c5` and fresh source `4e245e2` clients also passed 365/0/134;
all8 main/PID/natural exit, original providers and installed binaries verified.

New SDK builds use the pinned OpenSSL3.5.7 source and compiler-rt generic atomics
through the shared legacy i386 TLS helper. QtNetwork links them statically;
its installed PRL must preserve all three library dependencies. The SDK manifest
includes the real TLS archives, headers, licenses and Qt PRLs, and clients record
their actual TLS library hashes. Use a fresh `--cache-salt` and output directory
for a clean qualification; an old no-SSL SDK is a different producer.

The common positive TLS exchange, SSL availability/value types, cipher inventory,
certificate and public-key parsing must pass on both original3.2 and4.3 before this
follow-up is qualified. Independent named expectations retain both old native
witnesses and declare every new TLS outcome explicitly. Certificate and hostname
rejection are named CI-only SKIP outcomes in the local lab; the dedicated
[CI helper regression](tls-loopback-fixture.md#qt4-certificate-and-hostname-rejection)
executes those checks separately. No system trust-store or device claim follows.
The historical 359/0/135 results below used no SSL and remain unchanged.

## Research floor 3.2 and 4.3 regression

The public recipes now build a completely fresh selected SDK and all eight
common applications for original Simulator 3.2/7W367a (iPad family 2), with a
fresh 4.3/8F192 regression (iPhone family 1). Each native matrix passed
**359 PASS, 0 FAIL, 135 SKIP**, including the independently retained named checks,
main/PID/natural termination, original framework/SpringBoard identities and
rejection of a deliberately wrong expected Qt version. All 18 captured images
were reviewed locally; QML rounded controls/popup backgrounds, OpenGL, shaped
windows and ordinary captured widget/painting paths showed no new regression.

Both builds used the same public recipe hashes and a real source-built Clang
backport, without local recipe overrides, old Qt/runtime objects or LLVM IR
rewriting. The 3.2 floor remains research: Simulator i386 only, with no claim
for device ARM/signing, hardware, every interaction or full lifecycle behavior.
OS process exit status remains unavailable; recorded main return, matching PID,
natural termination and bounded crash observation are the measured contract.
Raw logs, complete manifests and screenshots stay outside Git.

## Clean recipe qualification — 2026-12-05

A fresh complete selected Qt4 SDK and all eight common clients repeated API 359/0/135, negative identity, original Apple runtime identities and seven ordinary GUI windows on Simulator4.3.
See the [clean SDK/client recipes and scope](ios-legacy-build.md).
Earlier checkpoints below refer to their original binaries and retain their
coverage limits. That earlier checkpoint did not qualify the new 3.2 floor;
its later clean qualification is recorded above. Device ARM/signing, hardware
and full lifecycle behavior remain unqualified.

Qt4.8.7's original UIKit/QPA backend can build and run the same eight common
`tests/` applications used on Android. LLVM21.1.8 compiles C++23 applications
for i386 iOS4.3 Simulator; a patched static libc++21/libc++abi provides the
legacy Darwin runtime and explicit pthread-backed emulated TLS. The C++23
probe passed 25 checks natively. This is a separate profile from the
[Qt5/Qt6 recipes](ios-examples.md).

The public recipes built a fresh14-module SDK and the same eight
installed-SDK clients. All eight executables passed a complete native run on Mac OS X10.6.8,
Xcode3.2.6 and Apple's iOS4.3/8F192 Simulator:

| Common application | PASS | FAIL | SKIP |
| --- | ---: | ---: | ---: |
| qt-selftest |115|0|119|
| widgets-gallery |139|0|10|
| graphics-gallery |32|0|0|
| painting-lab |17|0|0|
| multimedia-lab |9|0|3|
| gl-heavy-gallery |13|0|1|
| quick-qml-gallery |32|0|0|
| network-gui |2|0|2|

The final total is359 PASS,0 FAIL and135 explicit SKIP.
All Android Qt4 baseline PASS checks stayed PASS.486 of489 baseline names
and statuses were identical; two SKIPs became PASS (accessibility and the
QtScript debugger), and an unavailable accessibility placeholder was replaced
by two real successful checks. Four additional shared checks (compact QML popup, compact controls in Widgets
and QML, and native CJK glyph fallback) bring the final matrix to494 named checks.
Nine generated PNGs, GLES triangle/shader output and PDF/print preview were retained. Native pointer input exposed a
local/global coordinate bug; the corrected backend selected the exact QML
Canvas and Popups rows. Audio-device, pbuffer, SSL and later-generation APIs
remain explicitly skipped. Portable PDF and Qt print dialogs do not establish
AirPrint or hardware-printer support.

Each selftest recorded its real main return0 with the matching session PID,
then disappeared without a collector kill. The old Apple session framework
does not expose an OS exit code: the runner records UNKNOWN. Its specific
application-quit Code1 is retained in the log and accepted only alongside the
fresh main/PID/lifecycle checks. Other framework errors and timeouts fail.

## Inputs and toolchain

Use a licensed Snow Leopard/Xcode3.2.6 installation and original
`iPhoneSimulator4.3.sdk`. Apple SDKs, host libraries, Xcode and runtimes are
not distributed here. Keep the original SDK archive unchanged: its absolute
host-library symlinks are resolved only in a derived sysroot using original
providers collected on that host. Tiger target libraries are never linked
into iOS applications.

The regular downloads directory must contain these pinned source archives:

| Archive | SHA256 |
| --- | --- |
| qt-everywhere-opensource-src-4.8.7.tar.gz | `e2882295097e47fe089f8ac741a95fef47e0a73a3f3cdf21b56990638f626ea0` |
| llvm-project-21.1.8.src.tar.xz | `4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142` |
| openssl-3.5.7.tar.gz | `a8c0d28a529ca480f9f36cf5792e2cd21984552a3c8e4aa11a24aa31aeac98e8` |

The SDK archive is an xz tar with `iPhoneSimulator4.3.sdk/` at its root. The
qualified original archive hash was
`d1ef27d945f5a24c6482342c2b5683e6aa63b3b8cc926f2d6614a17ffb1319c4`.
Supply the actual digest explicitly if packaging it again. On the native host,
collect the required original providers into a fresh output directory:

```sh
python collect-host-inputs.py /path/fresh-host-inputs
```

The collector is `scripts/build/ios-qt4/collect-host-inputs.py`, compatible with
Snow Leopard Python2.6. It reads OS libraries and SDK symlink targets, follows
their library dependencies and writes `snow-host-inputs.tar.bz2` plus a SHA256
manifest. Transfer both files to the build host through your normal lab
transport. It makes no network/settings changes.

The toolchain Dockerfile uses the ready `longreach-llvm:21.1.8-compiler` and
`qt4-macos-i386-llvm21:latest` images from the existing recipes for Linux host
tools and cctools ld64-450.3. It replaces LLVM with the iOS emulated-TLS build;
its source/build cache is isolated from macOS caches and keyed by the compiler
patches and base-image identity. LLVM's ld64.lld does not support this i386 link; the original strict
cctools linker resolves all target symbols. No undefined-symbol bypass is used.

```sh
make qt4-ios-simulator-toolchain LICENSE_PROFILE=gpl-enabled
```

## SDK and installed clients

The direct coordinator makes the inputs explicit (Python3 and Docker required):

```sh
python scripts/build/ios-qt4/run.py --stage all --downloads /path/downloads --sdk-archive /path/iphonesim-sdk.tar.xz --sdk-sha256 <sha256> --host-archive /path/snow-host-inputs.tar.bz2 --host-manifest /path/snow-host-inputs.json
```

`--sdk-version 3.2` selects the original SDK3.2 and matching deployment target;
the default remains 4.3. The 3.2 profile selects iPad family 2 and records the
original runtime build and framework/SpringBoard hashes. Set
`--native-sdk-path /absolute/path/iPhoneSimulator3.2.sdk` when the native copy
is outside `/Developer`. The application data directory defaults to the selected Simulator version
(3.2 or 4.3). For a different Mac layout, pass `--application-data-version`
or set `IOS4_APPLICATION_DATA_VERSION`.

For limited Docker disk space, `--storage ram --output /local/artifacts`
builds in an executable RAM filesystem (28 GiB container limit by default).
It preserves build state, including failures, under the explicit output path;
`--stage examples` restores the SHA-checked state and verifies the installed
SDK before and after building all eight clients. RAM state includes the
original input SDK and stays local. Use `--memory-gb` to set the limit.
No previous Qt object or target runtime is needed for a fresh SDK stage.

`--stage sdk` and `--stage examples` split the phases. The Make equivalents
are `qt4-ios-simulator` and `qt4-ios-simulator-examples`, with
`LICENSE_PROFILE=gpl-enabled`, `IOS4_DOWNLOADS`, `IOS4_SDK`, `IOS4_SDK_SHA256`,
`IOS4_HOST_ARCHIVE` and `IOS4_HOST_MANIFEST`. `IOS4_IMAGE`/`--image` selects a
ready toolchain, `IOS_JOBS`/`--jobs` bounds concurrency, and `IOS_APPS`/`--apps`
selects existing common app names. These targets remain outside `build-all`.
Make also accepts `IOS4_VERSION`, `IOS4_STORAGE`, `IOS4_OUTPUT` and
`IOS4_NATIVE_SDK_PATH` for the corresponding coordinator options.

The SDK builds all44 common Qt4 patches, the shared QPA Qt3Support fix, the
XmlPatterns/JavaScriptCore compiler fixes, and the explicit iOS patch series.
It builds14 static modules, real UIKit integration, image/QML plugins and
Clang host qmake/moc/rcc/uic. Portable printing remains enabled. Application
sources, UI and checks stay under the existing `tests/`; packaging glue starts
UIKit, then calls the unchanged shared main and records its return.

Containers run offline with read-only source/SDK inputs. In volume mode, input
hashes and the image identity select a named SDK volume, mounted read-only for
the examples stage. Both storage modes verify installed headers/libraries/tools
before and after use, and use a separate application workspace. Failed containers, logs and earlier
outputs are preserved. `--cache-salt` can select a fresh cache explicitly;
use the same value for both stages. The coordinator shares the project build
lock. Do not mix the QPA plugin/libraries with an older SDK: the private QPA
interface gains a default-framebuffer query and requires a complete rebuild.

The export under `artifacts/ios-qt4/<fingerprint>/examples-<run>/` contains the
flat `.app` bundles, `payload.json`, actual Mach-O identities, build/source/SDK
hashes, native launcher/collector and applicable licenses. It contains no Apple
SDK files. A deployment target is an input, not proof of native compatibility.

The 3.2 backports preserve original SDK bytes and type layouts. An external
`sys/cdefs.h` overlay selects the unified iOS symbols because the original 3.2
runtime rejects desktop UNIX2003/INODE64/1050 variants. The paired libc++
allocation fallback covers missing pre4.0 `posix_memalign`; QtCore guards the
later thread-name API, and UIKit falls back to one-point/one-pixel scaling.
The actual Clang frontend emits the required legacy Objective-C vtable symbol;
no LLVM IR rewriting is used. Frontend and C/Objective-C++ ABI controls run
before the SDK build. UIKit allocates stencil after making its own context
current. QtOpenGL uses internal RGBA for early Apple's IMG BGRA upload path;
the common QML popup check verifies its real painted background color.

## Native execution and boundaries

Transfer the complete exported directory to the licensed native host and run:

```sh
for app in *.app; do chmod u+x "$app/${app%.app}"; done
python guest-run.py
```

A flat bundle copied through Windows can lose Unix executable permissions.
The command restores the executable bit on each known application binary;
its content hashes remain unchanged. Preserve these modes when using tar.

The Python2.6 collector verifies every payload file, compiles its own launcher
against the installed Apple framework and launches each common app with its
ordinary selftest argument. Per-app fresh artifact identifiers prevent sandbox
ambiguity. It requires a complete summary, expected counts, matching compiled
and runtime Qt identities, a fresh main-return record with matching PID,
natural disappearance, no timeout/forced termination and every required PNG.
An optional native functional control is available when `network-gui` was
exported: `python check-rejected-identity.py`. It runs that same app with a
deliberately wrong expected Qt version and requires the collector to reject it
even though its real main/summary/PID checks succeed. This control passed on
the qualified host.

Failures remain in the report. Following apps run after a failure only when
the failed app has demonstrably disappeared. Main return and OS exit status are
separate fields. Original launcher API declarations retain the iossim MIT
license under `scripts/run/ios-legacy/iossim-reference/`.

The ordinary galleries also exposed visual failures that selftests had not
covered. UIKit now embeds native GL views in their real parent, synchronizes
child geometry before presenting, and supplies a stable native window ID.
The ordinary GL app and its test construct the same final window hierarchy;
a lost context on an advertised OpenGL backend fails instead of being skipped.
Two onscreen frames confirmed the animated triangle below the visible header.
The native ID also fixes the backing-store crash during QScrollArea movement.

The common Widgets pages reflow horizontal groups at phone width, permit
vertical scrolling and keep tab navigation reachable. A regression check
actually scrolls to Apply and verifies its bounds. Painter scenes scale to the
available width. The common Qt4 QML scene gives compact pages the full width,
wraps action controls, scrolls tall content vertically and anchors its modal to
the visible window. The same fourteen pages remain reachable through scrollable
navigation. No separate mobile application was added. Existing shader pixel
assertions remain enabled.

CoreText preserves its preferred fallback order and appends the actual registered
font families when the desktop fallback plist is unavailable. The shared CJK
check requires glyphs for 世界 on iOS; an ordinary Painting Lab screenshot also
confirmed both characters. No font binary or hardcoded CJK family is bundled.
This verifies the sample, not every Unicode script or locale.

The SDK containing the child-window and font fixes was built from fresh inputs.
The subsequent native-ID fix was built in a separate derived SDK volume with
the parent mounted read-only. Installed-file comparison found only the UIKit
plugin changed; compiler/runtime hashes remained identical. All eight final
clients were rebuilt against that read-only installed SDK.

Manual checks confirmed exact page selection, opening/dismissing the compact
modal, numeric entry/backspace, keyboard appearance/dismissal, navigation drag
and advancing position/rotation/colour animation. Full gesture and background/
resume qualification remains separate. Manual sessions closed through Quit Simulator do not
prove a natural Qt menu exit. Physical devices, signing, ARM, hardware audio,
camera/sensors/connectivity remain unqualified. The separate clean 3.2 research
checkpoint above extends this older 4.3 result; untested earlier versions
remain unqualified. Qt3 had no
official iOS port from which to inherit an official floor. Do not infer device
support or complete platform support from this Simulator profile. Existing
Android coverage limits and unqualified hardware remain unchanged.
