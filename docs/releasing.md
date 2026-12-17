# Releasing

## Versions

`MAJOR.MINOR.PATCH`. Until 1.0 a minor version may change target names,
image layouts and patch numbering; a patch version only fixes. The Qt versions
built (4.8.7, 5.15.19, 6.8.5) are part of a release's description, not of its
number: moving to a newer Qt 5.15 or 6.8 patch release is a minor version.

## What a release contains

- [0.1.0](releases/0.1.0.md) was the first source-only version, tagged `v0.1.0`.
- `v0.2.0` through `v0.2.2` are source tags.
- [0.3.0](releases/0.3.0.md) was published as source-only pre-release `v0.3.0` on 2026-11-16.
  Prebuilt SDK images are deferred.
- Later: prebuilt Windows and Linux SDK images for the targets whose results
  are recorded for that release. macOS SDK images will not be published -
  they contain Apple's SDK, which may not be redistributed; build them
  yourself.

## Checklist

1. Select the clean recipe commit. Record the pinned inputs, fresh build
   namespace and external tools used by each route. Verify downloads.
2. Fill the [release matrix](releases/next.md) from new build, audit and
   runtime evidence. Keep historical runs separate. Desktop and Android
   use `build-all` where supported. iOS has separate coordinators.
3. Check all 41 definitions with `python3 scripts/build/release_matrix.py`.
   Inspect the linked reports for actual test coverage, unresolved failures
   and omissions. Document build-only rows and untested environments.
4. Review the licence inventory and final link maps. Run the coverage and
   SPDX checks in CI. Update the changelog and agree the version and scope.
5. After release approval, tag the selected revision, publish the tag
   and create the release with its exact validation limits.

## 0.3.0 record

[Published notes](releases/0.3.0.md) and [migration results](releases/0.3.0-migration.md)
preserve the 17 migrated SDKs, 20 platform runs and four deferred ARM64
profiles at that pre-release.

## 0.2.0 preparation

Historical notes from before the `v0.2.0` tag. The selected scope is a source-only pre-release. The
[candidate notes](releases/0.2.0.md) describe its new validation and
remaining gaps. This is a locally prepared candidate, not a published
version; README and CHANGELOG retain that distinction.

- [x] Qt 6 version change selects minor version 0.2.0.
- [x] Record all 22 final Windows/macOS runs and current Qt 5/6 Linux
  amd64 results, with executable SHA256 values.
- [x] Keep ARM, PowerPC, older-floor gaps and NT4 investigation explicit.
- [x] Prepare CHANGELOG and source-only release notes.
- [ ] A fresh full build from empty downloads remains unverified by
  this preparation; previous cached builds are identified in the notes.
- [ ] Resolve the remaining runtime gaps or explicitly accept them as
  pre-release limitations at publication review.
- [ ] Set the release date, tag `v0.2.0`, push and publish only after
  separate authorization.

The local delivery consists of a Git source archive, release notes, a
preflight report, a provenance manifest and SHA256SUMS. Packaging verifies
archive contents against the candidate commit and excludes local
downloads, build outputs, test artifacts and host configuration.

## Updates

Security fixes in OpenSSL 3 are picked up by moving `OPENSSL_VERSION` and its
SHA256; OpenSSL 1.0.2u (every Qt 4 target but win-amd64) receives none, which is why it
is used only where nothing newer runs. Newer Qt patch releases are adopted
when the patch series still apply and the suite passes on every floor.

## Isolated build procedure

Use a fresh checkout with empty local build and artifacts roots. Prepare an
exclusive, empty Docker engine and its matching context-backed builder.
Keep the verified download directory and local Apple inputs separate. Do
not import a cache, prebuilt SDK, ready-host image, old volume or app state.

Run the whole build sequence in one invocation of
`python scripts/build/fresh_run.py --context CONTEXT -- COMMAND ARG...`.
COMMAND is the operator's build driver, for example `make build-all-examples`
for the desktop and Android portion alone. For all platforms use a single
driver which runs that portion and the following iOS stages in order, inherits
the environment, stops on any error and selects new output paths. The wrapper
only inspects the selected engine before starting. It does not prepare, delete
or repair any resources. Missing inventory or nonzero image, container, volume
or build cache counts stop the run. Do not share that engine with other jobs.

- Build the compiler (`build-qt6-llvm-compiler`), the Qt4 macOS i386 SDK
  and the Qt5 and Qt6 macOS amd64 host SDKs in the same run. The bulk
  desktop build supplies these prerequisites. Record the full image IDs.
- `make qt4-ios-simulator-toolchain` combines the compiler and Qt4 macOS
  i386. This produces the parent for Qt4 and Qt5 legacy profiles.
- `python scripts/build/ios-legacy-toolchain.py` combines that parent and
  Qt6 macOS amd64. Qt6 uses this toolchain for both legacy and modern SDKs.
  Qt5 modern uses the Qt5 macOS amd64 host image.
- Run SDK then examples for each [iOS profile](releases/next.md#ios).
  Pass the original SDK hashes, host providers and explicit versions.
  Preserve the 4.3 input for Qt6 5.0. Enable the legacy patch series on
  modern Simulator controls. Keep the three unsigned ARM outputs separate.

The run receipt in `build/fresh-run.json` records the initial conditions.
The coordinator generates one namespace for BuildKit cache mounts, the
sequential LLVM volumes and all iOS stages. Reuse within that run supports
shared dependencies and reading compiler logs. A new invocation needs a
fresh environment. `--no-cache` alone only skips Docker layer reuse.
The receipt cannot establish qualification. Verify every output and runtime
report against the [matrix](releases/matrix.csv).
