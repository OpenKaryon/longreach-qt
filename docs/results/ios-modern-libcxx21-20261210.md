<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Modern iOS Simulator: libc++21 integration

Clean Qt5 and Qt6 SDKs with a private static LLVM21 libc++/ABI passed the API
checks in the same eight common applications on iOS17.2 (21C62), x86_64,
Xcode15.2. The original Apple SDK providers and compiler were unchanged.

| SDK | Previous API | New API | C++ SKIP → PASS |
| --- | --- | --- | --- |
| Qt5 | 495 / 0 / 114 | 508 / 0 / 101 | 13 |
| Qt6 | 488 / 0 / 97 | 500 / 0 / 85 | 12 |

API totals are PASS / FAIL / SKIP. All 25 shared C++ checks pass. Qt6 already
passed the filesystem check at its minimum16; its transition count is12.
Each application has an independently checked mandatory report, exact named
outcomes, Qt identity and installed executable hash. The report also records
libc++ header version 210108 and C++ language level 202302.

The recipe pins LLVM21.1.8 sources and builds hermetic static libc++/ABI against
the original Simulator SDK, retaining the OS unwinder. It builds availability
support before Qt configuration and exports complete phase logs. The shared
application export includes the libc++, libc++abi and libc license texts. Executables have
no direct dynamic C++ runtime dependency; this does not describe the internals
of Apple frameworks.

This checkpoint covers API checks only. It does not requalify QML, OpenGL,
playback, ordinary UI, lifecycle or OS exit behavior. The original Qt5 gray
particle failure remains open. Physical devices, signing and audible output
are outside this task.

The adjacent compact JSON binds the SDK fingerprints, compiler/runtime hashes,
compiled source snapshots, per-application results and native archive hashes.
All declared source inputs match this source group's Git blobs, including lossless EOL
restoration. Qt5's SDK was built before two app-only license/identity edits;
its SDK contributor bytes did not change. Raw artifacts and historical failures
remain local. Security and rejection-path checks run in CI only.
