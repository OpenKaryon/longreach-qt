<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Qt5 / iOS4.3: separate clean API-branch requalification

The [compact record](ios-qt5-ios43-clean-20261207.json) binds a new complete
selected Qt5.15.19 SDK4.3 and eight new common clients to source `9c6c49cfb2fd4a3ee2e210efcd81d2a1b7db91d6`.
SDK fingerprint: `5ec097d29cad84507c4bcd2a0ebb933e4163920180a16d9c9420d57279e00834`.

| Native suite | PASS/FAIL/SKIP |
| --- | --- |
| Eight common applications, API |507/0/103 |
| QML gallery window |50/0/0 |
| OpenGL/DataVisualization/Qt3D render |4/0/0 |
| Common silent WAV load/cancel/replace/error-recovery/EOS mode |12/0/0 |

This is the separate **SDK4.3 compilation/API branch**, including its AVAsset
playable and AVPlayerItem duration paths. It is not the earlier min4.0 binary
forwarded to runtime4.3. The [clean SDK4.0 record](ios-qt5-ios40-clean-20261207.md)
remains a distinct producer with its own inputs and native run.

The unmodified public coordinator built SDK and clients with no bind-overridden
recipes; both stages exited0 and all `43557` installed/provider entries
matched before/after client compilation. All67 SDK and217 client contributors
have exact public Git/explicit EOL witnesses. SDK/runtime state archives,
application bytes and all independently expected named results are hash-bound.
Both split audio construction/volume checks PASS; no SKIP limit was loosened.

Genuine Simulator4.3/8F192 on Snow Leopard10.6.8/Xcode3.2.6 passed exact native
main0/PID, natural disappearance, original framework/SpringBoard hashes, no
timeout/collector kill or observed crash reports, plus wrong-Qt-identity rejection.
The old session API has no OS application exit status; crash reports are observed
for3 seconds. PNG artifacts were decoded/hash-bound and four representative
QML, compact Widgets, text and Qt3D frames visually inspected.

Both final clean Qt5 SDK4.0/SDK4.3 rebuild gates are now confirmed. Original
producer IDs, plugin-only continuation history and failures remain unchanged.
Raw SDKs/manifests, binaries, logs, images and the HTML report stay local.
Qt6 new-source/mobile requalification, Android regressions, physical/audible
audio, device/ARM/signing and complete UI/lifecycle support remain open.
