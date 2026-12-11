<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Current Qt5 API10/x86 selected software cases — 2026-12-11

All thirteen selected cases satisfy their named coverage gates on stock
Android2.3.7/API10/x86. The same eight common applications total **428/0/88**
API PASS/FAIL/SKIP. The two strict modes each require all 25 shared C++23
checks, LLVM21.1.8/libc++210108 and language mode 202302.

| Case | PASS | FAIL | SKIP |
| --- | ---: | ---: | ---: |
| atomic-cow | 3 | 0 | 0 |
| strict-cxx23 | 25 | 0 | 0 |
| qt-selftest | 215 | 0 | 61 |
| widgets-gallery | 91 | 0 | 5 |
| graphics-gallery | 32 | 0 | 0 |
| painting-lab | 17 | 0 | 0 |
| multimedia-lab | 4 | 0 | 0 |
| gl-heavy-gallery | 38 | 0 | 8 |
| quick-qml-gallery | 24 | 0 | 14 |
| network-gui | 7 | 0 | 0 |
| strict-cxx23-extended | 25 | 0 | 0 |
| widgets-gallery-render | 17 | 0 | 0 |
| quick-qml-gallery-render | 47 | 0 | 3 |

The [compact record](android-qt5-api10-x86-current13-20261211.json) binds
per-case stdout, receipts, APKs and matched native PIDs. Every application
returns main0 and disappears naturally. The owned emulator is stopped
separately after each case; each host process tree is confirmed empty.
All seven original stock media files remain unchanged. The existing classic
emulator binary was reused without rebuilding it.

These are the nine fresh APKs used by the earlier
[two-owner speech check](android-qt5-api10-x86-tts-owners-20261211.md).
All 284 client/runner witnesses still match published source
`87ec6cd3adeda60e9a04ca768b0b671a3fe5fc9f`; the raw client build started
from `c51854c8e1b402fa5cba9238708e162d7c8d59c1`.
The retained SDK is
`sha256:70e8f8b40b2cc76a76a2eb922defdbdf75dd0493af6e1b37f2a63844a3ad8c55`,
original source `a39cc396d5aa0eeb2d48802cf46742cb7a373a5e`.
It was not rebuilt or assigned a new source identity by these runs.

The standard API10 full suite also executes `qt-selftest-extended` with
`NativeSensorFixture`. That controlled sensor/compass case is explicitly
excluded here under the recorded validation scope. The extended APK ran
only its strict C++23 mode. This is a selected13 checkpoint, not full14
qualification. Each case used the existing standalone
`scripts/run/qt5-android-gingerbread.ps1` runner with a shared batch receipt.
The saved verifier checked these existing case receipts without invoking
the full14 collector or replaying a guest.

Widgets and QML render checks save application-generated captures; the PNGs
were decoded independently and remain local with the APKs, logs and complete
manifests. QML uses the explicit software backend: 47 ordinary checks pass,
while the two shader operations and particle pixels remain three named
unsupported operations. DataVisualization still reports an ES 1.0 context
where ES 2.0 is required. This does not qualify real GLES Qt3D/DataVisualization,
native compositor capture, interactive UI, audible output, physical devices
or another ABI/profile. No unqualified 64-bit TTS, sensor/compass, observer/forward
or API4 transport/visual investigation was repeated.
