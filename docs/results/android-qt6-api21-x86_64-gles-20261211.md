# Qt6 Android API21/x86_64: SDK and common GLES gallery

The clean SDK built all eight common applications and eight APKs. The selected
gallery produced **4 PASS, 0 FAIL, 0 SKIP**, with natural application exit and
no fatal final-log entry. The [source group](https://github.com/OpenKaryon/longreach-qt/commit/25fdf943b2e04dfb423b3759939c37a621bfe095) passed its exact [CI](https://github.com/OpenKaryon/longreach-qt/actions/runs/48811925699).

SDK: sha256:713c1b3f3a825a973c55cbc3718aa8c8683f525f2881a3ac609cdc238282d352. Qt6.8.5, LLVM21.1.8,
Android5.0.2/API21 x86_64, SwiftShader, unchanged **1024 MiB** guest RAM.
An explicit x86 Activity Manager helper launches the x86_64 application.
The target runtime, Qt and clients were rebuilt without the target cache;
immutable compiler, host dependencies and Qt host tools were reused.
The complete native Qt log is retained locally (8,670,492 bytes,
no clipping markers). There are 21 producer reports,
137 Qt library inventory entries and 290 selected
ELF metadata checks; these are build checks.

## Preserved failure and correction

The original SDK produced three DataVisualization frames, then the guest killed
the application for OOM during Qt3D. There was no fourth frame, final summary or
natural exit. That FAIL, its original SDK and logs remain unchanged.

A separate native OpenGL ES2 provider control returned 16 texture units without
error, but querying unsupported GL_MAX_IMAGE_UNITS overwrote initialized zero
with -59 and reported GL_INVALID_ENUM. A memory-only diagnostic observed one
large allocation; the exact failed Qt3D callsite value was not sampled.
The common capability patch keeps zero image units for unsupported contexts
and queries only ES3.1+, desktop GL4.2+, or desktop ARB_shader_image_load_store.
CI compiled the pinned real initialization body for 45 original and 45 patched
controls, including supported limits; it did not exercise a GPU.

The actual selected patch state changed from 47 to 48, adding common patch31.
All 221 declared application build inputs match the original failed run.
The changed module is **OpenGLRendererPlugin**; its SDK bytes match the actual
APK entry and its hash differs from the original SDK. The main Qt3DRender library
is separately bound and unchanged. The scene requests the opengl renderer;
late plugin memory maps and the whole SDK binary delta were not captured.

## Rendering and shutdown

| Capture | Dimensions | Independently decoded coloured pixels |
| --- | --- | --- |
| gl-bars | 320 x 300 | 12201 |
| gl-scatter | 320 x 300 | 2958 |
| gl-bars-return | 320 x 300 | 12201 |
| gl-qt3d | 796 x 335 | 5427 |

All four renderer PNGs were decoded independently and directly viewed.
Natural application exit, the final log and owned host process-tree cleanup
were checked separately. Host frontend exit was 1,
forced cleanup true, with 0 active owned
processes. This records the cleanup policy, not a natural emulator-exit claim.
All 1303 captured Docker context source files bind to the published source:
1244 literal Git blobs and 59
exact reversible line-ending views. This is not a direct-contributor count.

## Boundaries

This selected software renderer result does not qualify the full default API
suite, native window embedding, label legibility, interaction, rotation,
lifecycle, other profiles, physical hardware or audible audio/TTS.
unqualified 64-bit speech/audio cases were not run. SDKs, APKs, manifests, full logs
and PNGs remain local. The compact [JSON](android-qt6-api21-x86_64-gles-20261211.json) records identities and limits.
