<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Reproducible legacy Qt5/Qt6 iOS SDK recipes

These experimental recipes build the complete selected static SDK and the same
eight common applications. Qt5 accepts original SDK4.0/i386 (research) or
SDK4.3/i386 (default); Qt6 uses original
SDK5.0/i386. Their native checkpoints are documented in
[Qt5 legacy examples](ios-legacy-examples.md) and [Qt6 legacy GUI](ios-qt6-legacy-gui.md).
On 2026-12-05, fresh complete selected SDKs and all eight installed clients passed
for Qt4/4.3, Qt5/4.3 and Qt6/5.0, plus modern Qt5/Qt6 SDK17.2 profiles with the
legacy backports enabled. New native legacy payloads repeated API 359/0/135,
506/0/103 and 499/0/86; Qt5/Qt6 separately passed QML 50/0/0 and GL 4/0/0.
Negative Qt identity, original framework/SpringBoard identities and23 ordinary
GUI scenes were checked. Fresh modern17.2 native regression repeated
Qt5 API 492/0/116 and Qt6 API 485/0/99, separate QML 50/0/0 and GL 4/0/0 each,
negative identity and eight ordinary scenes per generation. All named statuses
matched their previous baselines; installed executable hashes were verified.
The SDK5 producer retains its original identity: promoting the EAGL channel
reporting guard to newer SDKs produced a byte-identical complete preprocessed
QIOSContext translation unit with the original SDK5/Clang compile command.
Its raw patch hash changed; this equivalence is separate evidence, not a relabel
of that original clean SDK build. The modern Qt6 profile was rebuilt fresh.
These are Simulator checkpoints, not device or earlier-floor qualification.

On 2026-12-06, a fresh complete selected Qt5 SDK and all eight common clients
also passed on original Simulator 4.0/8A293: API 506/0/103, QML 50/0/0 and GL 4/0/0.
All 23 captured images were reviewed; original runtime identities, named checks,
natural termination and negative identity passed. The subsequent AVFoundation
repair rebuilt only that plugin from the checked clean SDK state, then rebuilt
all eight common clients. API/QML/GL retained their results; the shared optional
WAV playback check passed 12/0/0. This continuation is not another clean SDK build.
See the [4.0 checkpoint, media fix and limits](ios-legacy-examples.md).

## Original inputs and toolchains

Keep the original Apple SDK archives immutable. Supply the selected original Simulator4.0/4.3
and, for Qt6, Simulator5.0 archives from licensed Xcode installations. Collect
the original Snow host providers with the [existing Qt4 collector](ios-qt4.md).
The recipe checks archive/provider hashes and constructs a separate link sysroot.
For Qt5 it builds the shared static libc++21/libc++abi against the selected SDK;
Qt6 retains SDK4.3 for that runtime and builds Qt against its actual SDK5.0.
New Qt sources and object/install trees are extracted
in separate named Docker volumes. No previously installed Qt SDK is imported.

The downloads directory needs the pinned Qt archive, LLVM21.1.8 and
OpenSSL3.5.7. Libraries use C++17 and applications C++23. Build or select the
patched compiler/cctools image described in the Qt4 guide. For Qt6, prepare the
matching Linux6.8.5 host-tool image, then combine the tools:

```sh
make qt4-ios-simulator-toolchain LICENSE_PROFILE=gpl-enabled
python3 scripts/build/ios-legacy-toolchain.py
```

`--legacy-image`, `--host-image` and `--image` override ready toolchain images;
their actual Docker IDs are recorded. The image installs the Linux GL/EGL/XCB
loader dependencies needed by host qsb from its base distribution repositories.
The same image serves legacy i386 and modern x86_64 Qt6 iOS builds; target
SDK/app containers remain offline. The image assembly uses the shared build
lock and retains its log. It supplies compiler/linker and Linux host tools only.

If an existing matching Qt6 host-tool image already has its GL/EGL/XCB
loader dependencies, reuse it offline with an ARM-enabled compiler image:

```sh
python3 scripts/build/ios-legacy-toolchain.py \
  --legacy-image YOUR_ARM_COMPILER_IMAGE \
  --ready-host-image YOUR_MATCHING_QT6_HOST_IMAGE \
  --image qt6-ios-arm-llvm21:offline \
  --output /local/toolchain-evidence
```

This explicit mode uses `Dockerfile.ready` and `--network none`, retaining the
host tools and loader providers while copying the selected compiler/cctools.
Choose an output tag distinct from both input tags. The build checks ARM,
AArch64 and X86 backends and executes the host `qsb --version`/linker checks.
Actual base image IDs, Dockerfile hash and the build log are retained.
This prepares tools; SDK and application qualification remain separate stages.
The original `--host-image` route and its command are unchanged.

## Build the SDK and installed clients

```sh
python3 scripts/build/ios-legacy/run.py qt5 --stage all --sdk43 /inputs/Simulator4.3.tar.xz --host-archive /inputs/snow-host-inputs.tar.bz2 --host-manifest /inputs/snow-host-inputs.json --cache-salt clean-001
python3 scripts/build/ios-legacy/run.py qt6 --stage all --sdk43 /inputs/Simulator4.3.tar.xz --sdk50 /inputs/Simulator5.0.tar.xz --host-archive /inputs/snow-host-inputs.tar.bz2 --host-manifest /inputs/snow-host-inputs.json --cache-salt clean-001
```

For Qt5/4.0, use `--sdk-version 4.0 --sdk-archive /inputs/Simulator4.0.tar.xz
--sdk-sha256 <original-archive-sha256>`. The archive must include its original
SDKSettings and runtime metadata; the recipe never synthesizes these files.
`--sdk-archive`/`--sdk-sha256` are aliases for the older `--sdk43` options.
In Qt6 these inputs still mean SDK4.3 for the shared runtime; SDK5.0 remains
the Qt compilation and application deployment target. Selecting a lower
deployment target alone does not qualify it on the native Simulator.

Use the archive's explicit `--sdk43-sha256`/`--sdk50-sha256` if its packaging
differs from the qualified archives. `--stage sdk` and `--stage examples` split
the phases; preserve all inputs and `--cache-salt` between them. A new salt
selects fresh source, runtime, Qt object and install caches. `--image` selects a
ready toolchain, `--jobs` bounds compilation, and `--apps` selects common app
names. Full qualification uses all eight. Successful and failed containers,
volumes and logs are retained. The examples phase mounts both SDK/runtime
volumes read-only and verifies them before and after compilation.

`--storage ram --output /local/artifacts` instead uses fresh executable tmpfs
workspaces with a 28 GiB container limit by default (`--memory-gb` overrides it).
Both successful and failed SDK stages save separate runtime and Qt workspace
archives outside Git. The examples stage verifies their SHA256 values before
restoring them, then checks the installed SDK/providers before and after use.
Keep the output directory and all original inputs between split stages.
LLVM source is omitted from saved client state; its license notices are retained.

Make exposes `qt5-ios-legacy-simulator` and `qt6-ios-legacy-simulator`, plus their
`-examples` targets. Set `IOS_LEGACY_SDK43`, `IOS_LEGACY_HOST_ARCHIVE`,
`IOS_LEGACY_HOST_MANIFEST`, and `IOS_LEGACY_SDK50` for Qt6. Use
`IOS_LEGACY_CACHE_SALT`, `IOS_LEGACY_IMAGE`, `IOS_JOBS` and `IOS_APPS` as needed.
Set `IOS_LEGACY_NATIVE_SDK_PATH`, `IOS_LEGACY_NATIVE_DEVELOPER_DIRECTORY`
and `IOS_LEGACY_APPLICATION_DATA_VERSION` when the Mac layout differs from
the native defaults. `IOS_LEGACY_VERSION`, `IOS_LEGACY_STORAGE` and
`IOS_LEGACY_OUTPUT` select the new coordinator options. These profiles remain
outside `build-all`.

## Unsigned ARM package preparation

The same coordinator can select an original device SDK with
`--target-platform device` and an explicit ARM architecture. This mode builds
static libraries and the same common `.app` bundles without signing or target
execution. It does not export a Simulator runner, expected native results or
focused playback/UI payloads. Supply the original `iPhoneOS` archive and its
explicit SHA256; omit Snow host providers and the separate Simulator5.0 input.
For example, the selected Qt5 ARMv7/SDK4.0 recipe is:

```sh
python3 scripts/build/ios-legacy/run.py qt5 --stage all \
  --target-platform device --architecture armv7 --sdk-version 4.0 \
  --sdk-archive /inputs/original-iPhoneOS4.0-sdk.tar.xz \
  --sdk-sha256 YOUR_ORIGINAL_SDK_ARCHIVE_SHA256 \
  --image YOUR_ARM_ENABLED_TOOLCHAIN_IMAGE \
  --storage ram --memory-gb 24 --jobs 3 \
  --output /local/fresh-qt5-armv7 --cache-salt YOUR_FRESH_ATTEMPT
```

Qt5 also accepts original SDK4.3 and explicit ARMv6 preparation; Qt6 accepts
ARMv7 with original device SDK5.0. In Qt6 device mode that SDK supplies both
runtime and Qt compilation inputs, rather than the Simulator4.3/5.0 pair.
An accepted profile is not evidence that a complete SDK or application has
built or run on that CPU/OS. ARMv6 graphics capability and physical OS/CPU
availability require their own qualification.

The original SDK files and symlinks remain unchanged and no Snow host providers
are imported. Exports verify the selected ARM subtype, minimum OS/SDK version,
system-library load paths and absence of a code signature; executable hashes,
undefined-symbol listings and SDK/source manifests accompany the bundles.
Actual deployed symbol availability needs a separate original-provider audit.
Compile/link/package evidence does not establish signing, installation,
physical loading, API/UI/media behavior or hardware support.

## Native execution and evidence

The exported directory contains bundles, actual Mach-O identities, SDK/source
manifests, licenses and the shared native collector. App counts are pinned to
the previous native baseline; changes fail instead of silently updating it.
Configure the native Mac paths with `--native-sdk-path`,
`--native-developer-directory` and `--application-data-version` when exporting.
The application data directory follows the selected Simulator runtime by
default (4.0 or 4.3 for Qt5, 5.0 for Qt6). The Xcode 3.2.6 session framework
and the Qt6 build input from SDK 4.3 do not select this directory. The
original framework and SpringBoard hashes remain mandatory for 5.0.

Before changing the requested runtime, quit the existing Simulator session.
On the Snow/Xcode3.2.6 lab host, start the original Simulator UI without
launching its default session; let the collector select its requested SDK:

```sh
osascript -e 'tell application "/Developer/Platforms/iPhoneSimulator.platform/Developer/Applications/iPhone Simulator.app" to quit'
open -a "/Developer/Platforms/iPhoneSimulator.platform/Developer/Applications/iPhone Simulator.app" --args -SessionOnLaunch NO -currentSDKRoot /Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator4.3.sdk
```

This keeps the host framework's4.3 data-directory layout for the custom SDK4.0
and SDK5.0 profiles. Do not select the unregistered custom SDK path through the UI's
`currentSDKRoot`: it can create an unversioned application directory. The
requested runtime remains the selected4.0 or5.0; actual loaded frameworks and
SpringBoard must still identify that original SDK. An already running compositor must
not be reused for the other runtime.

Transfer the complete export to the Mac. Flat bundles copied through Windows
can lose Unix executable permissions; restore them before launching:

```sh
for app in *.app; do chmod u+x "$app/${app%.app}"; done
python guest-run.py
```

This changes permission bits only; payload content hashes remain unchanged.
Preserve the bits when transferring via tar. Keep each result directory.
Use the existing negative-identity control and separate
QML/GL rendered suites. Observe ordinary windows and lifecycle separately.
OS exit status remains unavailable from this old Apple session API. Clean build
and strict link success alone do not add runtime/device/hardware qualification.
Raw results, screenshots and logs remain local artifacts outside Git.

## Modern cross-SDK regression

The modern coordinator accepts `--legacy-backports` to compile the same Core,
GUI and module patch series with the original SDK17.2. Use `--cache-salt`
for a fresh SDK/app tree and the same options for both stages. This exercises
the newer API branches of the guarded backports. Default modern recipes leave
the legacy series disabled. The Make options are `IOS_LEGACY_BACKPORTS=1`
and `IOS_CACHE_SALT=<fresh-id>`.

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

## Legacy Qt5 volume properties

The iOS4 core series falls back to original BSD `statfs` mount data when
CoreFoundation omits the volume URL/capacity properties. It preserves the
canonical input until the mount lookup succeeds, uses the real mountpoint
and capacities, and retains valid CF capacity values. A failed BSD refresh
clears stale capacities; when only CF supplies available space, the original
CF-only free-space estimate is preserved. The guarded branch is
limited to iOS deployment targets below5.0; newer iOS/macOS code is unchanged.

Standalone source controls using original iOS4.0 and4.3 frameworks reproduce
the retained SDK4.0 QtCore's invalid storage object. A real mount query succeeds
for the same existing default temporary path; replacing only the storage object
makes QStorageInfo valid with the same mountpoint and total size on both runtimes.
The receipt SHA256 is
`a499e89ee2203e00005296430840f2f218e175942c50d4ec053e8f20bdd3c793`.
Raw control logs remain local; this is source attribution, not a fresh SDK,
interactive Simulator or eight-application qualification.

The common iOS check now fails an invalid temporary-volume result. New Qt5
legacy payloads independently require `io/storageinfo` PASS and API 508/0/102;
the original saved baseline stays unchanged. The [fresh two-profile regression](results/ios-qt5-storageinfo-20261210.md)
now qualifies complete new SDK4.0 and4.3 builds with the same eight applications:
each passes API 508/0/102, QML 50/0/0, GL 4/0/0 and WAV 12/0/0 on its original
Simulator runtime. The compact record binds SDK/compiler/source/app/native
identities, full phase logs and image review. Physical-device, audible,
application OS exit-code and full interactive UI/lifecycle coverage remain open.

## Qt 5 file audio on iOS 4

The legacy AVFoundation backend applies gain to the audio tracks of each
local file using AVAudioMix. The [Apple playback note](https://developer.apple.com/library/archive/qa/qa1716/_index.html)
describes the older item-level approach. The system volume and streamed
media are outside this feature. The playback probe checks the availability
signals on WAV, clear and reload, and the reported controls. Its silent PCM
fixture cannot verify audible gain. Run a non-silent local clip separately
on hardware before making audio-output claims.
