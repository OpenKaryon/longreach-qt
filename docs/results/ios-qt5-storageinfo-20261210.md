<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Qt5 legacy volume information: fresh SDK regressions — 2026-12-10

The [compact record](ios-qt5-storageinfo-20261210.json) binds two complete new
SDKs and the same eight common applications to public source `41c51c035fc368e7d26d56794e9b51d3b08f2e6e`.
Each build retained its original Simulator SDK, full compiler-phase logs and
exact Git/explicit EOL source witnesses. The installed/provider manifests matched
before and after client compilation.

| Profile | Eight apps API PASS/FAIL/SKIP | QML | OpenGL/Qt3D | WAV |
| --- | --- | --- | --- | --- |
| Qt5.15.19 / Simulator4.0 |508/0/102 |50/0/0 |4/0/0 |12/0/0 |
| Qt5.15.19 / Simulator4.3 |508/0/102 |50/0/0 |4/0/0 |12/0/0 |

`io/storageinfo` now passes with actual volume information. Its independently
declared SKIP-to-PASS change is the only API inventory delta; the old 507/0/103
results and original baseline remain unchanged. Each profile has 11 independently
verified native cases, requested original framework/SpringBoard identities,
main0/PID correspondence and natural process exit. Application OS exit status
remains unavailable in this legacy collector.

Each profile has 23 decoded/hash-verified PNGs and five selected visual reviews:
Widgets pages, the translucent shaped ellipse, Quick controls, DataVisualization
bars and Qt3D meshes. Dense tab/table captions can truncate; these captures do
not close interactive CJK/IME/touch/rotation/background or full lifecycle work.

The first iOS4.0 attempt failed in SpringBoard/AppSupport/AddressBook before
launching Qt. That failure and the complete original Simulator userdata were
preserved. Fresh userdata allowed the same binaries/timeouts/contracts to pass;
the precise SQLite failure is unresolved, and no SQLite/SDK binary was patched.

No device, signing/install, audible or physical-GPU qualification is inferred.
Raw SDKs, inputs, logs, manifests and PNGs remain local; this record contains
only identities, counters, binding evidence and coverage limits.
