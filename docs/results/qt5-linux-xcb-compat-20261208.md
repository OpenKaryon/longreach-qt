<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Qt5 Lucid SDK: bundled XInput link repair — 2026-12-08

A static Qt XCB client exposed a missing SDK symbol: Qt's bundled `xinput.o`
calls `xcb_str_sizeof`, while Lucid's libxcb1.5 lacks it and the compatibility
archive only exported `qt_lucid_xcb_str_sizeof`. Dependency-build renames do
not reach Qt's separately compiled bundled XInput sources.

The compatibility archive now provides both ABI names for this pure helper.
Including `xcb/xcbext.h` also gives `xcb_wait_for_reply` its correct pointer-return
declaration, required by Clang. A small link probe forces the real bundled
XInput object out of `libQt5XcbQpa.a`; the normal LLVM Linux recipe now links it
after installation, without using the separate libxcb-xinput archive.

The old image reproduces the undefined-symbol failure. The derived image links
the probe and passes seven string-length boundaries plus an empty device-list
reply under the original Lucid loader/core libraries. A downstream application's
original 159 linker inputs then relink successfully. Its separate clean
cross-build of five requested targets also exits 0; all five ELF files pass the
GLIBC 2.11 gate, with requirements through 2.9. No application workaround was
introduced. Private downstream identities, source status and full receipts
remain local; the [compact SDK result](qt5-linux-xcb-compat-20261208.json) contains
only aggregate downstream outcomes and public SDK/probe identities.

Local image: `qt5-linux-amd64-llvm21:xcb-compat-20261208`,
ID `sha256:37881745f5ab30e25fbe0274558b63aef48e96aeb96050e561b8c418f1edde31`.
Original base `d593642e44de773ca20173730383cf019f9874bed7337e65b4bf2c13d7e06d86`
and its `latest` tag remain unchanged. The Qt archive is unchanged; only the
sysroot compatibility archive was rebuilt. This is a derived repair image,
not a clean rebuild or broad qualification of the retained Qt SDK.

From the repository root, reproduce the layer against the retained base:

```sh
docker tag d593642e44de773ca20173730383cf019f9874bed7337e65b4bf2c13d7e06d86 longreach-qt5-linux-amd64-llvm21-xcb-base:d593642e44de
docker build -f docker/qt5/linux/Dockerfile-xcb-compat \
  --build-arg SDK_IMAGE=longreach-qt5-linux-amd64-llvm21-xcb-base:d593642e44de \
  -t qt5-linux-amd64-llvm21:xcb-compat-20261208 .
```

For application builds keep the same source/output mounts, toolchain and CMake
arguments, selecting this repaired SDK image. The original failed build and
image are preserved. The full ordinary SDK recipe consumes the same repaired
C source; that full SDK rebuild has not been rerun for this narrow fix.

No downstream native GUI/lifecycle, minimum-system execution or other architecture
is newly qualified. Raw logs, ELF files and full linker inputs remain local.
