<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# API4 SDK: complete compiler logs — 2026-12-11

A fresh API4/armeabi target SDK and all eight existing resident clients now
compile and link with the durable logging recipes. Every one of the **16
native/install phase transcripts** has matching bytes, SHA256, command status,
capture status and original attempt identity. All statuses are zero.
The [compact record](android-api4-full-logs-20261211.json) binds the SDK,
clients, actual phase metadata and 361 source/Git/EOL witnesses to
`3c1f982332ae0da7476161ff268d0c297a3cfef5`.

| Check | Result |
| --- | --- |
| New SDK | `sha256:10f2a65297e9b2ee8b8f8a5b233b55e53feac969322a4063ffeb6d3d59d7710e` |
| Native and installation aggregate logs | 3,813,024 bytes, complete |
| Required phase logs | 16; every command/capture exit0 |
| Fresh attempt | `2781163fcc7a415eb00958bd0482cea3`; all native/install origins match |
| BuildKit console clipping | One clipped line; saved compiler logs remain complete |
| Resident clients | bootstrap, core, graphics, network, painting, quick, selftest, strict: all eight ARM ELF32 shared objects verified |
| Installed SDK seal after clients | Positive read-only verification exit0 |

The earlier logging change accidentally left four leading `+` patch markers
before Docker RUN shell commands. Removing those markers restores the native
and installation routes. A functional regression executes both actual RUN
shell bodies with a valid attempt and records the expensive endpoints.
The clean build additionally verifies the real compiler/install route.

The public SDK command used two workers and explicit target-stage cache
filtering. Host/bootstrap LLVM layers remain a separate retained producer:

```powershell
pwsh -NoProfile -File scripts/build/qt4-android/api4.ps1 -Mode sdk `
  -SdkImage YOUR_NEW_API4_IMAGE -InputDirectory "$PWD/path/to/pinned-api4-inputs" `
  -OutputDirectory "$PWD/path/to/fresh-output" -ParallelJobs 2 `
  -DockerBuildFlagsJson '["--no-cache-filter","api4-built,api4-export,api4-sdk"]'
```

Run the existing `-Mode examples` route against that same installed SDK to
compile the eight resident/JNI profiles. These are not eight Simulator bundles
or a new full Android guest suite. The same-image seal and all exported client
hashes were checked after compilation.

The native aggregate includes nested phase output, so summing all individual
phase file sizes counts that output twice. The compact record keeps aggregate
and overlapping totals separate. A saved-only counter clarification also
distinguishes the two clipping phrases in one console line; no build was
repeated for that postprocessing correction.

Old SDK `f8b93443`, its clipped console, original producer IDs and all failures
remain preserved. Missing old console bytes were not reconstructed. Raw logs,
SDKs, source witnesses and manifests stay local. No APK packaging, classic
emulator rebuild/start, guest/visual/audio/TTS/hardware/audible result is added;
all recorded coverage limits remain unchanged. Security tests run in CI.
