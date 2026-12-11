# Qt5 Android API21/x86_64: SDK and common GLES gallery

The clean SDK built all eight common applications and nine APKs. The selected
`gl-heavy-gallery --gallery-selftest` case produced **4 PASS, 0 FAIL, 0 SKIP**
and its application process exited naturally without a fatal log entry.
The [source group](https://github.com/OpenKaryon/longreach-qt/commit/9c3658c2be776d441e55c25ac725987f226683e8) passed its exact [CI run](https://github.com/OpenKaryon/longreach-qt/actions/runs/48772278216).

SDK: `sha256:5ac0c88e5f65beca92fa0925cd67e41eb295098fd87127b7fa10fb262d0c180c`. Qt5.15.19, LLVM21.1.8, Android5.0.2/API21 x86_64.
The immutable compiler and pinned host dependencies were reused. The target
runtime, Qt and clients were rebuilt; the complete Qt native build log is
retained locally (37,892,188 bytes).

## Rendering and shutdown

| Capture | Dimensions | Independently decoded coloured pixels |
| --- | --- | --- |
| `gl-bars` | 320 x 300 | 12201 |
| `gl-scatter` | 320 x 300 | 2958 |
| `gl-bars-return` | 320 x 300 | 12201 |
| `gl-qt3d` | 796 x 354 | 6079 |

The original SDK produced the same four named PASS results and valid frames,
then crashed in `StringToIntCache` destruction. Its overall FAIL is retained.
The common Qt3D patch gives interned names owned UTF-16 storage. The CI control
uses the pinned real Qt3D implementation and checks borrowed buffers and an
actually unloaded literal provider. The corrected library has a different
hash, and its SDK bytes match the actual library embedded in the tested APK.
Application build inputs are identical to the original failed run.
All491 captured contributing files bind to the published source:453 literal
byte matches and38 explicitly recorded, reversible line-ending maps.
The full rebuild also changed QtNetwork's binary. Its source inputs are
unchanged, and embedded OpenSSL build timestamps differ; the compact result
records both changed Qt library hashes. This is not a QtNetwork runtime test
or a claim that only one SDK binary changed.

The collector accepts the common reporter's plain PASS names and decodes each
complete PNG independently. Optional native statistics must match when present.
Natural application exit, the final log and owned host process-tree cleanup
were checked separately. Host frontend exit was `1`,
forced cleanup `true`, with zero active owned processes;
this is the recorded cleanup policy, not a natural emulator-exit claim.

## Boundaries

This is one selected renderer case using SwiftShader and the explicit AM32
Activity Manager helper for an x86_64 application. It does not qualify the
complete default API suite, native embedding, label legibility, interactive UI,
rotation, lifecycle, other profiles, physical hardware or audible audio/TTS.
Renderer PNGs, SDKs, APKs and full logs remain local. The compact companion
[JSON](android-qt5-api21-x86_64-gles-20261211.json) records identities and the preserved original failure.
