<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Two live Qt5 speech owners on API10/x86 — 2026-12-11

The same common `multimedia-lab` application now has a separate `--tts-owners`
mode. On stock Android2.3.7/API10/x86 it passes **5/0/0** with two initialized
QTextToSpeech instances, correct owner-local completions and no state
transitions on the unrelated instance. The first instance also completes a
new request after destruction of the second, most recently registered owner.

| Named check | Result |
| --- | --- |
| owners/ready | Both engines Ready with voices on their owner threads |
| owners/first | First completes; second has no state transitions |
| owners/second | Second completes; first has no state transitions |
| owners/first-again | First completes again while both remain alive |
| owners/after-second-destroy | Second QPointer becomes null; first subsequently completes |

On legacy API10 the service retains a package-wide completion listener. The
scenario initializes the first instance before creating the second and sends
each instance its own first request, exercising ownership as well as request
generation. The original SDK's engine-identity fix remains a retained producer;
this adds real-service coverage rather than replacing that SDK.

The [compact record](android-qt5-api10-x86-tts-owners-20261211.json) binds all
284 current client/runner/protocol source witnesses to
`87ec6cd3adeda60e9a04ca768b0b671a3fe5fc9f`. The retained SDK is
`sha256:70e8f8b40b2cc76a76a2eb922defdbdf75dd0493af6e1b37f2a63844a3ad8c55`,
original source `a39cc396d5aa0eeb2d48802cf46742cb7a373a5e`; it was not rebuilt.
All eight common clients plus the extended selftest compile/package as nine
fresh APKs. Only the owner diagnostic received this new native run.

The first current-client build exposed an old Bionic header prerequisite:
`sys/un.h` needs `sys/socket.h` for `sa_family_t`. The shared Unix test now
includes that prerequisite. The failed build and its full log remain local;
no SDK header, typedef shim or provider was substituted. A saved verifier's
summary-whitespace correction likewise reused the completed native records.

The strict standalone runner requires the generation-bound multimedia APK,
exact arguments, all five names, owner/state order and unchanged stdout hashes.
The app returns main0 and its matched PID disappears naturally. The supervised
emulator is then stopped separately through owned-job cleanup; its host tree
is confirmed empty. All seven original stock media files remain unchanged.
The existing classic emulator binary was reused without rebuilding it.

Use the existing API10 standalone invocation with `-ApplicationArguments
'--tts-owners'` and a fresh output directory. The old eight-check
`--tts-behavior` body and its historical results remain unchanged. Protocol
and preflight/rejection regressions run in CI; raw APKs, logs, source witnesses,
media and complete manifests stay local.

API10 `Speaking` means accepted enqueue. Requested zero volume can be ignored
by the legacy provider. This checks bounded callbacks and four completions,
not audible output, audio onset/cancellation, arbitrarily late callbacks,
complete lifecycle or full API/UI coverage. No 64-bit qualification,
sensor/compass/observer/forward qualification or physical-device result is added.
