<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Current common clients on iOS17.2 — 2026-12-08

The [compact record](ios-modern-20261208.json) binds sixteen freshly built
common applications to public source `e8b1d8ad4b8af720157b6b0dbefa3ce898e30d2b`,
their original retained SDKs, installed executable hashes and new native results.

| Profile | Eight apps API PASS/FAIL/SKIP | QML | GL/Qt3D | Ordinary windows |
| --- | --- | --- | --- | --- |
| Qt5.15.19 / x86_64 / Simulator17.2 |493/0/116 |50/0/0 |4/0/0 |8 captured/reviewed |
| Qt6.8.5 / x86_64 / Simulator17.2 |486/0/99 |50/0/0 |4/0/0 |8 captured/reviewed |

Each generation has 209 exact Git/explicit EOL client-input witnesses. The
read-only SDK manifests matched before and after compilation; no new modern SDK
build is claimed. Original SDK fingerprints remain `91afb9577d665bf96c8ecee9f578370747ceb3eeac0beb1a9755b3a4216e2257`
and `27541819b3d2e0f116c8c4901c1fadfbde1632dab910b6387d70af27fc2536f7`.

Independent named contracts were recovered from the original hash-bound native
receipts, with the explicit independent audio split. All other names/statuses remain
unchanged. Qt5 input/output construction and volume PASS; Qt6 output PASS and
absent input SKIP. The localhost VerifyPeer handshake PASS is included.
Wrong-Qt-identity controls reject the wrong version without a launcher timeout.

The existing iPhoneSE3 on original runtime 17.2/21C62 was used under macOS 13.7.8,
Xcode 15.2 and console user qt. The new results include 65 decoded/hash-verified
PNGs; all 16 ordinary-window screenshots were visually inspected. Controls,
charts and Qt3D meshes are visible. Long diagnostic status-bar captions can be
clipped in portrait; tab overflow uses scroll arrows. This is selected-window
and named-probe coverage, not complete interaction/lifecycle coverage.

Modern evidence retains its precise boundary: recorded simctl runtime identity,
driver/launcher success and installed binary hashes, without legacy-style
framework/SpringBoard digest or native application-main/PID OS exit0 proof.
Ordinary windows were explicitly terminated after screenshot capture.

SSH/SFTP delivered the existing payloads. Saved-result-only HTTP recovery
completed slow SFTP archive downloads with matching hashes; apps were not rerun.
Raw manifests, apps, archives, logs, images and the HTML report remain local.
Historical producer IDs/results and the unrelated Linux Qt6 WAV failure remain
unchanged. No physical/audio hardware, ARM/signing, new Qt6 WAV playback, other
minimum OS or Android qualification is inferred.
