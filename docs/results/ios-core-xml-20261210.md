# Core/Xml checks on Qt4 and Qt5 — 2026-12-10

SAX, QRegExp, QTextCodec, QLinkedList and QStringRef already exist in Qt4/Qt5
Core/Xml. A Qt6 compatibility-module guard hid two shared checks on those
versions. The version-aware guard now runs the original bodies; Qt6 still
requires its optional module. Literal construction is portable to Qt4. Names,
literal values and functional assertions are preserved.

Each row below uses eight fresh common clients and a retained sealed SDK.
There was no new SDK build. The [compact record](ios-core-xml-20261210.json)
binds source inputs, SDK manifests, compiled executables, actual reports and
native receipts; full evidence remains local.

| Profile | Previous API P/F/S | Fresh API P/F/S | Exact named changes |
| --- | --- | --- | --- |
| Qt4/iOS3.2 | 365/0/134 | 367/0/132 | Two Core/Xml SKIP → PASS |
| Qt4/iOS4.3 | 365/0/134 | 367/0/132 | Two Core/Xml SKIP → PASS |
| Qt5/iOS4.0 | 508/0/102 | 510/0/100 | Two Core/Xml SKIP → PASS |
| Qt5/iOS4.3 | 508/0/102 | 510/0/100 | Two Core/Xml SKIP → PASS |
| Qt5/iOS17.2 | 508/0/101 | 510/0/99 | Two Core/Xml SKIP → PASS |
| Qt6/iOS17.2 | 500/0/85 | 500/0/85 | Unchanged Qt6 regression |

The five affected profiles have exactly ten SKIP-to-PASS occurrences. Every
other named result is unchanged. The retained Qt6/iOS5.0 producer remains
[500/0/86](ios-qt6-ios50-clean-20261207.md); it was not rerun here.

The four legacy runs verify original framework/SpringBoard identities, main0,
matching PID, natural process disappearance and all eight installed executable
hashes. The two modern runs independently verify complete isolated reports,
exact named outcomes/Qt versions and installed hashes. Six positive inventory
regressions passed; security and preflight-rejection suites remain CI-only.

Current client-stage inputs have 251 Git witnesses per legacy profile; modern
SDK/client inputs have 275 Qt5 and 262 Qt6 witnesses. Old SDK records remain
separate, including the Qt4/3.2 exporter changed after its SDK was built.

This is API-only. QML, OpenGL, playback, ordinary UI, lifecycle and OS application
exit status retain their existing limits and producers. Decoded application
PNGs do not qualify the native compositor. The Qt5 gray-particle failure and
modern playback blocker remain open. No Android guest, physical-device, audible
output, signing or installation qualification is added.
