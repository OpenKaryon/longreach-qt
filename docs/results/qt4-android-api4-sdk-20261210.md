<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Qt4/API4: installed SDK metadata and C++23 headers

A fresh Qt4.8.7/LLVM21.1.8 static SDK for Android1.6/API4 was built with
unchanged pinned archives and cached host/compiler dependencies. It contains
the configured eight modules, five plugins and18 target archives.

The recipe selects an ARMv5 header patch only for API4 quick. It removes ten
obsolete plain `register` hints, retaining every inline-asm constraint and
barrier. The installed header matches the independently checked patch result.
GNU++14 and C++23 compile/link controls against the actual installed headers
produce identical ARM objects and DSOs. The compiler matches the prior SDK.

All30 installed library metadata files, including eight pkg-config files,
were checked: no link field retains a
producer build-tree path. The earlier SDK had eight affected libtool files;
the existing normalizer now runs in this fresh producer. Exported qmake built
a real QtCore consumer. All eight existing resident JNI diagnostic/client
profiles compiled from the installed SDK, and their ELF reports and hashes
were independently checked. The SDK seal passes before and after compilation.

The [compact record](qt4-android-api4-sdk-20261210.json) binds the new image,
SDK/source manifests,356 declared input files, compiler/header hashes,
paired ARM outputs, exported-qmake proof and eight compiled profiles. Source
witnesses match the containing commit blobs, with lossless EOL restoration.
Raw artifacts and earlier failed controls remain local.

This checkpoint is compile/link only. The original SDK and its 185/0/124
native result retain their own producer identities. No emulator was built or
started, no additional visual/transport qualification was performed, and no new guest,
APK, hardware or audible qualification follows.

The SDK console emitted one BuildKit clipping marker, so a complete SDK
compiler transcript is not qualified for this producer. The full installed-
client compiler log is retained separately. Security and rejection-path
checks run only in CI.
