<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# iOS: isolated named results for the shared applications

New exports require a complete per-run `selftest-results.txt`. The shared
reporter writes it through a separate stream from application diagnostic logs;
`painting-lab` can select its own diagnostic file without losing outcomes.
The runner preserves raw console output and its verdict, and uses the declared
report for exact names, Qt identities, counters and the complete summary.
Missing or failed mandatory reports cannot fall back to a passing console.
Historical manifests without the new field retain their console route.

Both fresh client sets used unchanged read-only SDKs and actual original
iOS17.2/21C62, x86_64 and Xcode15.2. This was an API-only run:

| Qt | Eight-app API PASS/FAIL/SKIP | Complete isolated reports |
| --- | --- | --- |
| 5.15.19 | 495/0/114 | 8 |
| 6.8.5 | 488/0/97 | 8 |

Independent saved-byte verification checks every exact API name, actual
installed executable hash, per-launch artifact identity and file checksum.
The original independent contract includes only the two previously attributed
local IPC SKIP→PASS changes. Both the painting diagnostic log and its complete
mandatory report are retained. The first header-only painting report and its
failed native/source records remain unchanged.

A positive mocked runner flow also covers interleaved console text and an old
console-only manifest. Failure-closed report/path tests run only in CI. Separate
real Qt5Core/Qt6Core C++ fixtures exercise diagnostic-log rotation in CI.

This does not qualify QML, OpenGL, playback, full interactive UI/lifecycle,
devices, audible output or OS/main exit. The original Qt5 gray-particle QML
failure remains open; a separate unsuccessful attribution experiment is not a
backend fix. No rendering checks, thresholds, timeouts or SKIP rules changed.

See the [compact producer/native proof](ios-isolated-reports-20261210.json).
Raw logs, SDK manifests, native archives and screenshots remain local.
