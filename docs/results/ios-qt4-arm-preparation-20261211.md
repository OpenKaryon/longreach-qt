<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Qt4 ARM preparation and Simulator regression — 2026-12-11

The public Qt4 recipes now select either the existing i386 Simulator profile
or an explicit ARMv6/v7 device SDK. One clean **ARMv7/iOS3.2** SDK and the same
eight common applications compile, link and export unsigned `.app` bundles.
This selected research profile uses iPad family 2 and original SDK3.2 providers;
no ARM executable was run, signed or installed on a device.

The [compact record](ios-qt4-arm-preparation-20261211.json) binds the actual
SDK, current clients, original SDK providers and independent saved-artifact
proofs to source `c81cd59112580f5dc2927a002578ea915254152b`.
Full SDKs, source archives, manifests, logs and images stay local.

| Work | Confirmed result |
| --- | --- |
| Clean ARMv7 SDK3.2 | 14 Qt modules; static OpenSSL3.5.7 and LLVM21 runtime; 35 archives / 3200 ARM objects |
| Original SDK | All 2241 files and 72 symlinks preserved; no Snow host providers |
| Same eight ARM applications | Correct CPU/minimum3.2/SDK3.2, unsigned bundles; all 4663 strong imports resolve in original SDK providers |
| Current i386 clients / Simulator3.2 | 370 PASS / 0 FAIL / 129 SKIP; zero named changes |
| Current i386 clients / Simulator4.3 | 370 PASS / 0 FAIL / 129 SKIP; zero named changes |

The SDK fingerprint is `44847a1cbf4c4b6f8efc4f52528c26534059355be8ff8bd733c610f921cef8b6`.
ARM applications contain no dynamic libc++/libstdc++ dependency, weak imports,
dynamic-lookup imports or code signature. SDK export availability is a link
check; it does not prove loading or behavior on a physical OS.

Clang's Darwin ARM unwind header hid `_Unwind_DeleteException`, although the
original libgcc ARM slices export it for SJLJ. The compatibility header adds
only that declaration. No replacement function or provider was introduced.
The ARM atomic patch removes 17 obsolete `register` hints. Original C++14,
patched C++14 and patched C++23 produce identical machine objects on ARMv6/v7;
IR differs only in recorded inline-assembly source coordinates. Four common
expected values now use `qreal`, preserving values and assertion names while
allowing Qt4's ARM float configuration.

Independent runtime-only profiles cover SDK3.2/4.0 × ARMv6/v7, with C++14/23
linking and 230 reconstructed canonical LLVM source inputs per profile.
They do not qualify four Qt SDKs. The selected full SDK's four runtime
artifacts are byte-identical to its independently reconstructed ARMv7/3.2
reference; both producer identities remain separate. Earlier noexec,
missing-declaration, register and mixed-qreal failures are preserved.

The two Simulator regressions rebuild all sixteen current clients against
retained sealed SDKs `a0045f75` and `901b354a`, published with source `e4cd6fd7`.
Those SDKs were not rebuilt or relabelled. Their original runtime frameworks,
SpringBoard and actual installed executable hashes were verified. All apps
returned main0 and disappeared without a collector kill; OS exit status is
unavailable. The 18 decoded API PNGs do not establish interactive UI coverage.
Previous focused AudioQueue/QML/GL results retain their original producers.

Other complete ARM Qt4/Qt5/Qt6 SDK/application profiles, modern ARM64, device
loader/API/UI/hardware/audio/lifecycle, signing and installation remain open.
No Android runtime qualification or recorded validation scope changes here.
