<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Modern iOS local IPC: explicit per-launch socket directory

Actual common Qt5/Qt6 applications on original iOS17.2/21C62 measured a
201-byte Unix-socket address against a104-byte sockaddr_un capacity. The real
QLocalServer backend rejects this address with Name error; QtRO host binding
also skips. A Qt6 TMPDIR override did not change Foundation's temp directory;
that failed control is preserved.

The Simulator runner now creates an owned mode0700 directory for each launch
and records it in the result. Shared tests use its explicit socket addresses
through LONGREACH_LOCAL_SOCKET_DIR. Local sockets remain local sockets;
Foundation's temp root and all check/time limits stay unchanged. Without this
fixture the shared applications keep ordinary platform naming.

Each pair below uses the same fixed executable and retained read-only SDK:

| Common application | Original unscoped runner | Explicit socket fixture |
| --- | --- | --- |
| Qt5.15.19 qt-selftest |274/0/87, address201bytes |276/0/85, address71bytes |
| Qt6.8.5 qt-selftest |248/0/86, address201bytes |250/0/84, address71bytes |

Independent saved-byte verification confirms exactly two named changes:
net/localsocket and remoteobjects/host-node-registry SKIP→PASS. All other
named outcomes stay unchanged. Real local payload exchange, QtRO host binding,
runtime/compiled identities and actual installed executable hashes are checked.
See the [compact producer/native record](ios-modern-local-ipc-20261210.json).

A positive functional runner fixture also covers two applications and
open-after: each receives a distinct owned directory and artifact identity,
with caller environment preserved. Raw logs, SDK manifests and archives are local.

These are source-attribution controls for one application per Qt version.
Fresh full8/API/QML/GL regression is still pending. No new SDK, full QtRO
replication, OS application exit status, playback, device, audible output or
full interactive UI/lifecycle qualification is claimed. Original observations,
the ignored-TMPDIR failure and earlier full8 checkpoints remain unchanged.
