<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Qt6 ARMv7/iOS 5.0 unsigned package preparation

A clean selected Qt6 6.8.5 SDK and the same eight common applications compile,
link and export unsigned ARMv7 bundles against original iPhoneOS5.0.
[Source adbb3af](https://github.com/OpenKaryon/longreach-qt/commit/adbb3af568cc9ec4421adea6790d41ec6f8aefe2) and
[CI 48754732064](https://github.com/OpenKaryon/longreach-qt/actions/runs/48754732064) passed.
See the [legacy recipes](../ios-legacy-build.md) and
[compact record](ios-qt6-arm-preparation-20261211.json) for exact identities.

| Check | Observed result |
| --- | --- |
| Complete selected SDK | QtBase + 19 modules; 243 static Qt archives / 4875 ARMv7 objects |
| LLVM21 runtime | 78 ARMv7 objects, including real half conversions |
| Installed target tree | 12617 regular files match the saved SDK manifest |
| Same eight applications | ARMv7, minimum 5.0 / SDK 5.0, families 1/2, no code signature |
| Original-provider availability | All 6883 strong imports resolve; 0 missing / weak / dynamic-lookup imports |
| Original Apple inputs | 2490 files / 54 symlinks unchanged; no Snow host providers |

The runtime patch selects libc++'s existing directory-iterator implementation
below iOS 8, where this SDK lacks `openat` and related APIs. Real pthread TLS
cleanup follows pinned LLVM21 native-TLV floors: iOS 8 for 64-bit targets,
iOS 9 for 32-bit devices and iOS 10 for 32-bit Simulators. Sixteen valid compiler
target profiles check the policy; eleven existing selections and the
implementation bodies are unchanged. The early ARM C++23 control links real
filesystem operations, nontrivial TLS destruction registration and half
storage conversions. It does not execute the ARM program or qualify TLS lifetime.

Qt reads the stable 16-byte Mach-O version-command layout without depending
on the original SDK's `reserved` field name. UIKit SDKs missing `if_types.h`
use six numeric ABI facts checked against
[historical Apple XNU](https://github.com/apple-oss-distributions/xnu/blob/xnu-1699.24.8/bsd/net/if_types.h).
No Apple header or provider was copied into the SDK. Actual QtCore/Network ARM
translation units and the existing C++23 ARMv7 `qYieldCpu` control passed;
the pristine yield header retained its expected compiler error.

Original filesystem, Mach-O field-name and missing-header failures remain
archived. Development restores helped diagnose them; the final SDK and all
eight clients above were rebuilt from fresh RAM workspaces through the recipes.
Security, leak, SPDX and preflight-rejection suites run only in CI.

Sources were frozen on 36f2d35 plus this candidate group. All 301 inputs bind
to adbb3af: 299 literal Git blobs and two exact reversible inherited mixed-CRLF
maps. Original raw producer IDs are preserved. Full logs, SDK/app archives,
source snapshots and manifests remain outside Git.

This establishes selected ARMv7/SDK5.0 preparation only. Signing, installation,
target execution, native API/UI/media/hardware, audible output and physical
qualification were not performed. Other complete device ABI profiles remain
open. A saved-state audit confirms the retained Simulator5 SDK builds its
runtime for i386/iOS4.3, whose policy is unchanged in the compiler matrix;
no new native regression is claimed. Broader playback/UI/lifecycle work remains
open, with original Simulator producer bindings preserved.
