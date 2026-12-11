# Bundled TIFF/WebP on iOS — 2026-12-11

The existing shared image checks now run with bundled static TIFF and WebP
handlers on Qt5/Qt6. The recipes select `qtimageformats`, explicitly disable
system TIFF/WebP, validate the generated feature header and every plugin object
architecture, and export the codec license/patent/attribution notices.

Five clean SDK builds and forty fresh common clients were checked against
original Apple Simulator providers. The [compact record](ios-bundled-imageformats-20261211.json)
binds each SDK, source commit, executable/report tree and independent native
proof. Full artifacts and images stay local.

| Profile | Previous API P/F/S | Fresh API P/F/S | Exact change |
| --- | --- | --- | --- |
| Qt5/iOS17.2 | 510/0/99 | 512/0/97 | TIFF and WebP SKIP → PASS |
| Qt6/iOS17.2 | 500/0/85 | 502/0/83 | TIFF and WebP SKIP → PASS |
| Qt5/iOS4.0 | 510/0/100 | 512/0/98 | TIFF and WebP SKIP → PASS |
| Qt5/iOS4.3 | 510/0/100 | 512/0/98 | TIFF and WebP SKIP → PASS |
| Qt6/iOS5.0 | 500/0/86 | 502/0/84 | TIFF and WebP SKIP → PASS |

Only the two original encode/decode/size checks change in each row: ten
SKIP-to-PASS occurrences, with every other named outcome preserved. All five
runs pass the 25 shared C++ checks with libc++ 21.1.8. Legacy runs additionally
prove main0, matching PID, natural process disappearance and the requested
framework/SpringBoard identities; OS process exit status remains unavailable.

Bundled libtiff includes QtCore types from C. The legacy Qt6 patch uses the C11
`_Static_assert` keyword in the C-only branch; it preserves the size invariant
and leaves C++ unchanged. Qt6 uses original SDK4.3 for the private runtime and
SDK5.0 for Qt modules; those inputs remain distinct.

When changing a legacy Simulator SDK, close the previous Simulator session.
The first Qt5/4.3 attempt retained a 4.0 SpringBoard and crashed before main
with 4.3 frameworks. That FAIL and all crash reports are preserved. Closing
the exact owned old session gave a valid 4.3 context and a passing run with
byte-identical SDK/apps; no Qt backend patch or SDK rebuild was needed.

This qualification is API-only. Existing QML/GL/playback/UI/lifecycle producers
and limits remain separate. The Qt5 gray-particle issue and modern playback
blocker stay open. Qt4 is unchanged, including its WebP software gap. Decoded
application PNGs do not establish native compositor or interactive UI coverage.
No Android guest, physical-device, audible, signing or installation claim is added.
