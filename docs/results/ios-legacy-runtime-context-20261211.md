<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Legacy Simulator context preflight — 2026-12-11

The legacy native collector now checks the current user's active SpringBoard
before every application. An idle guest may boot the requested runtime. One
active service must have the requested canonical executable path and binary
hash. A different or duplicate context saves a partial failed result before
launching another application, with a message to close the previous context.
The collector does not stop or change sessions during this check.

This addresses the previously retained mixed-context Qt5/4.3 attempt: its
frameworks came from 4.3 while the active SpringBoard still belonged to 4.0.
That failed producer and its pre-main crashes remain separate from the later
successful producer. Existing post-launch loaded-framework, SpringBoard,
main-return, PID-disappearance and crash checks remain in place.

The new Python2.6 collector was run with the same eight retained Qt4 clients
and original-provider SDKs on both positive native profiles:

| Simulator | API PASS/FAIL/SKIP | Idle snapshots | Matching active snapshots |
| --- | --- | ---: | ---: |
| 3.2 | 370/0/129 | 1 | 7 |
| 4.3 | 370/0/129 | 1 | 7 |

Both profiles preserve every named outcome. All 16 installed executable hashes
match their retained client bundles; all 16 applications return main0 and their
matched PIDs disappear naturally. Eighteen API PNGs decode independently and
remain local. Each verified own Simulator context was closed before switching
runtimes. Original user data was preserved by hashed directory rename.

The [compact record](ios-legacy-runtime-context-20261211.json) binds the
collector to `8672061de079a78512cf8a56265cd4fc1e28bbf9`, separately from retained
client publication `c81cd59112580f5dc2927a002578ea915254152b` and SDK publication
`e4cd6fd7fdae9713280829d3c9a1347d133b9309`. No SDK or application was rebuilt
for this collector check. Complete manifests, raw results, source witnesses,
installed paths and images stay local.

Wrong-runtime, duplicate-service, unavailable-process-list, changed-file and
partial-result rejection fixtures run in CI only. Exact source CI
[48712947364](https://github.com/OpenKaryon/longreach-qt/actions/runs/48712947364)
passed. No deliberate wrong-context experiment ran in the native guest.

This is a pre-launch snapshot of current-user active services. It does not
lock other processes out of changing the context after the snapshot, or prove
the absence of cached state when no SpringBoard is active. It adds no new
Qt5/Qt6 backend, interactive UI, playback, complete lifecycle, signing or
physical-device qualification.
