<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# iOS Simulator qualification: original producer bindings

The [compact snapshot](ios-qualification-20261207.json) binds the previously
recorded Simulator checkpoints to source input ledgers, SDK/kit fingerprints,
Apple SDK archive hashes, application bytes and retained runtime reports.
This is metadata recovery on 2026-12-07, with no new Simulator run.
It does not qualify the current shared HEAD or a future SDK rebuild.

| Qt | Tested Simulator | Architecture | API PASS/FAIL/SKIP | SDK scope |
| --- | --- | --- | --- | --- |
| 4.8.7 | 3.2 / 7W367a | i386, iPad family2 |359/0/135 | Fresh complete selected Qt build; research |
| 4.8.7 | 4.3 / 8F192 | i386 |359/0/135 | Fresh regression from the same floor recipes |
| 5.15.19 | 4.0 / 8A293 | i386 |506/0/103 | AVFoundation-only continuation of a clean parent; eight fresh clients |
| 5.15.19 | 4.3 / 8F192 | i386 |506/0/103 | Original clean selected SDK; predates the final AVFoundation repair |
| 6.8.5 | 5.0 / 9A334 | i386 |499/0/86 | Original clean selected SDK and retained EAGL identity |
| 5.15.19 | 17.2 / 21C62 | x86_64 |492/0/116 | Original clean selected modern SDK |
| 6.8.5 | 17.2 / 21C62 | x86_64 |485/0/99 | Separate fresh modern SDK |

Qt5/Qt6 each retain separate rendered QML 50/0/0 and GL 4/0/0 observations.
The final Qt5/4.0 control also passed silent PCM WAV playback 12/0/0.
Running its identical min4.0 executable on runtime4.3 passed 12/0/0 separately;
this is not a rebuild or qualification of the SDK4.3 API branch. The snapshot
binds that control to the same executable SHA256 as the final4.0 application.
The modern rows establish17.2 observations, not lower deployment/runtime floors.

## What the bindings mean

Each profile contains its original SDK fingerprint and image/compiler identity,
installed SDK/provider manifest hash, client input ledger hash, payload or app
manifest hash, per-application executable and bundle-file hashes, native output
and named-outcome hashes, result/archive hashes and recomputed per-app totals.
Full SDK inventories, screenshots, payloads and logs stay outside Git.

The contributing-file tree hash is SHA256 of compact UTF-8 JSON mapping relative
input paths to recorded SHA256, with sorted keys and `ensure_ascii=False`.
The evidence-summary hash uses the same canonical JSON serialization after
removing `evidence_summary_sha256`. These are content bindings, not timestamps
or substitutes for native execution.

A recorded client base commit is preserved as a base, not relabelled as the
complete producer. Published Git witnesses identify exact contributing file
versions, including explicitly recorded CRLF checkout bytes where relevant.
They do not assert whole-tree equality. Exceptions in historical SDK recipe
ledgers are visible under `unresolved_original_recipe_contributors`; the original
fingerprints remain unchanged. Current source cannot silently inherit those
old results. A complete final clean SDK4.0/4.3 rebuild remains an open gate.

The final Qt5/4.0 SDK fingerprint is `a4cf9d8f...`, derived from the clean
`af9a4ecb...` parent. Comparing all39,909 installed/provider entries confirms that
only `plugins/mediaservice/libqavfmediaplayer.a` changed. The snapshot preserves
the parent manifest, derivation receipt, actual patch/helper hashes and the
session-source replay witness. Inherited recipe metadata and applied plugin
overrides are separate layers; this is not another clean SDK build.

The original Qt6/5.0 fingerprint is also preserved. Its separate EAGL receipt
records a byte-identical complete preprocessed translation unit under the
original SDK5/Clang command, despite a changed raw SDK-version guard. Modern
Qt6 has its own fresh producer. An unused Qt6 builder-file change in the broad
Qt5/17.2 ledger is recorded explicitly instead of inventing a new Qt5 producer.

## Observation limits

Legacy rows bind the original framework/SpringBoard hashes, SDKSettings,
native main=0/PID receipt, natural PID disappearance and a three-second crash
observation. The session API does not expose an OS application exit status.
The older Qt5/4.3 SpringBoard binding is a batch provider preflight, not a
per-case hash receipt. Qt4 payloads use exact count expectations; their captured
named outcomes are hashed, without claiming a packaged named allowlist.

Modern rows bind the recorded17.2 runtime descriptor, Xcode identity, installed
application hashes and simctl/driver results. They have no legacy-style runtime
binary hash proof or exact application-main/PID exit0 receipt. Ordinary windows
were explicitly terminated after capture. No device ARM/signing, audible output,
hardware, arbitrary interaction or full lifecycle qualification is implied.
Original failures, earlier attempts and the initial forward-launch packaging
failure remain in the local archive. Metadata recovery does not erase them.

Additional exact source-file evidence is available in the
[mixed-EOL reconstruction supplement](ios-source-witness-supplement-20261207.md).
It resolves the original AVFoundation01 input in three SDK ledgers without
changing this snapshot JSON or any original producer/runtime identity.
