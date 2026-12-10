# Qt4 iOS AudioQueue output — 2026-12-10

Qt4 now has a built-in iOS output backend. It links AVFoundation/AudioToolbox,
supports pull and push PCM, and keeps callback state independent of QObjects.
Stop/dispose waits before releasing callback storage. Audio input is unchanged.

The same common `multimedia-lab` adds `--selftest-audio-output`; no separate
platform application was added. Its eight checks cover route, one second of
pull/push data, pause/resume, active stop, active reset, in-flight destruction
and failed-start notification. Stops retain a stable processed counter;
reset clears it to zero. Actual counters and error observations are retained.

| Original Simulator | Previous API P/F/S | Fresh API P/F/S | Audio P/F/S |
| --- | --- | --- | --- |
| Qt4/iOS3.2 /7W367a | 368/0/131 | 370/0/129 | 8/0/0 |
| Qt4/iOS4.3 /8F192 | 368/0/131 | 370/0/129 | 8/0/0 |

Each row uses a clean runtime/Qt SDK and eight freshly built common apps.
Exactly `multimedia4/audio-device-info` and `multimedia4/audio-output-construct`
change SKIP → PASS; every other API name/outcome is unchanged. RAM builds save
their complete state archives locally. SDK seals match before and after the
client stage. All 309 declared SDK/client source witnesses per profile map to
the frozen Git sources with explicit lossless EOL serialization where needed.

The error check first reproduced 7/1/0: an unsupported format returned
`OpenError`/Stopped without `stateChanged`. Both failed-start paths now notify
even when already stopped. The unchanged check passes after the backend fix;
its original failure remains archived. Earlier prototype and observer failures
also remain separate records.

The [compact record](ios-qt4-audioqueue-20261210.json) binds SDK/compiler/source,
actual backend sources and GNU++98/legacy Objective-C compilation, installed
executables, reports, original frameworks/SpringBoard and saved native results.
All nine invocations per profile returned main 0 and disappeared naturally.
Application OS exit status is unavailable. Raw logs, SDK state, manifests and
screenshots remain local.

The current same-source Qt5/Qt6 multimedia app also compiles and links with
their retained modern SDKs. Those are compile-only checks. Modern Simulator
playback, ordinary UI/lifecycle, microphone/device ABI/runtime and audible
output retain their separate limits. The stream check uses silent 44.1 kHz
stereo 16-bit PCM; other advertised formats are not a native format matrix.
Nine selected positive metadata regressions pass; security/rejection tests
remain in CI.
