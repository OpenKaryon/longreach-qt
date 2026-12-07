<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copyright (C) 2026 OpenKaryon -->
# Qt5 common Qt3D patch: non-iOS static SDK control

The global `patches/qt5/all/29-qt3d-use-qtgui-shader-language.patch` remains
shared. The duplicate strong `QShaderLanguage::staticMetaObject` exists in a
retained Linux static SDK too, so restricting the repair to iOS would leave that
actual non-iOS linker issue. QtGui owns the private enum/metaobject declaration;
Qt3D keeps its explicit registration and uses the same QtGui definition.

A fresh complete selected Qt5.15.19 Linux x86_64 SDK was built from the public
recipe and common patch set at `7a475d8`, using retained compiler/sysroot
providers. No installed Qt library was imported from the older SDK. The build
used an isolated RAM workspace and exported its full SDK archive before client
validation. The [compact record](qt5-qt3d-shader-ownership-20261207.json) binds
source/recipe/archive/image identities, installed manifests, the common client,
actual-object controls and native output/frame hashes. Full logs stay local.

| Control | Result |
| --- | --- |
| Retained pre-patch SDK, real QtGui/Qt3D objects | Strict `ld.lld -r` rejects duplicate strong metaobject |
| Fresh common-patch SDK | QtGui definition1, Qt3D definition0; strict partial link0 |
| Common `gl-heavy-gallery`, strict complete application link | PASS, no `--allow-multiple-definition` or `muldefs` |
| Native API `--selftest` |53 PASS /0 FAIL /6 SKIP |
| Native rendered `--gallery-selftest` |4 PASS /0 FAIL /0 SKIP |

The API SKIPs name Qt6-only QColorAxis/geometry/core-aspect APIs and absent
QtGraphs/GraphsWidgets; they are explicit in JSON. Four captured frames were
inspected: Bars, Scatter, return to Bars and the real five-mesh Qt3D scene.
The runtime was Debian12/Xvfb with Mesa22.3.6 llvmpipe software OpenGL4.5.
This does not qualify Android, another ABI, a physical GPU or the older Linux
runtime floor implied by the cross-link sysroot.

The ordinary common CMake helper retains compatibility with original SDKs that
predate patch29. This control explicitly removed that permissive linker flag,
so it could not hide the repaired duplicate. The new post-install ownership gate
is also independent of common application linker flags:

```sh
python3 scripts/tests/qt5-qt3d-shader-ownership.py \
    --sdk /path/to/installed/qt5 --llvm-bindir /path/to/llvm/bin \
    --output /fresh/ownership-result
```

The gate reads actual static ELF archive members and strictly links their real
objects; it does not compile substitutes or infer ownership from patch text.
It is now appended to the Linux SDK recipe. That exact public probe was executed
against the new archived SDK libraries; appending this validation changes no Qt
source/compiler input and does not relabel the already-built SDK producer.

The first bare SDK/tools-image launch lacked `libGL.so.1`; its loader failure
remains local. Installing a separate isolated graphics runtime allowed the same
unchanged strict-linked executable to run. No Android emulator, iOS VM or separate qualification was started by this control.
