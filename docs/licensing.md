# Licensing the SDK and applications built with it

Longreach Qt itself - the Dockerfiles, Makefile, scripts, CMake toolchains and
the test suite - is GPL-3.0-or-later, Copyright (C) 2026 OpenKaryon
([`LICENSE`](../LICENSE)). Individual patches, runtime objects and upstream
inputs have separate source notices. Read [the licence index](../licenses/README.md)
and retain the exact notices for the chosen revisions.

## Reusable Git audit tools

The OpenKaryon-authored files scripts/audit/git_hooks.py,
scripts/audit/stop_words.py and scripts/audit/host_paths.py are
available under MIT. This grant covers their current complete contents.
Retain their copyright notices and the full
[MIT permission notice](../scripts/audit/LICENSE.MIT) when reusing them.
Other audit scripts and tests retain their existing file licences.

## Profiles

A profile selects modules. It cannot certify an executable, determine the
licence of generated code or establish redistribution rights. Some files
on client link paths carry the kit's GPL identifier. Keep distribution
review pending until the actual link inputs and applicable permissions
are documented.

| Profile | Recipe behavior |
| --- | --- |
| `lgpl-friendly` | On supported Qt5/Qt6 Linux recipes, filters the listed GPL-only Qt add-ons. Other link inputs still need review. |
| `gpl-enabled` | Includes available GPL-only Qt add-ons. |
| `commercial-qt` | Same module selection as `gpl-enabled`. An applicable agreement must be checked independently. |
| `qt4-fixed` | Metadata for the fixed desktop Qt4 recipes. No module filter is implied. |

Select the profile on a Make target with `LICENSE_PROFILE`. `lgpl-friendly`
is enforced by the Linux Qt 5/6 images; the Windows and macOS ones do not
leave the GPL-only modules out yet, so their targets refuse it rather than
build an image that carries the name:

```sh
make qt5-linux-amd64 LICENSE_PROFILE=lgpl-friendly
make qt5-linux-amd64 LICENSE_PROFILE=gpl-enabled
make qt6-linux-amd64 LICENSE_PROFILE=commercial-qt
```

For Qt5/Qt6 a non-default profile is part of the image and artifact
name, for example `qt5-linux-amd64-llvm21-lgpl-friendly` instead of
`qt5-linux-amd64-llvm21`. The [module matrix](../licenses/module-matrix.json)
records module selection and potential dependencies. The example manifests
identify the matrix digest, applicable recipe routes and whether the linked
objects have been verified.

## Link inputs to review

[The recipe inventory](../licenses/link-inputs.json) identifies source paths,
compilation steps, object names, archives and potential consumers. The
following inputs carry `GPL-3.0-or-later` in the source or generator header.

| Route | Object and archive path | Application evidence to collect |
| --- | --- | --- |
| Qt5 Lucid x86 and Trusty ARM64 | `xcb-lucid-compat.c` → `xcb-lucid-compat.o` → `libxcb-lucid-compat.a` | The XCB pkg-config line supplies the archive. Check extracted members in client maps separately from the Lucid XInput probe. |
| Qt5 Linux speech and GStreamer | `speechd-missing.c` and `gstreamer-init.c` → `extra-2.o` in `libspeechd.a` and `libgstreamer-dlopen.a` respectively | Match the archive as well as the member name for each optional backend. |
| Qt5 Linux optional libraries and Qt5/Qt6 Linux Wayland | `dlopen/stubs.py` emits assembly and C templates → `stubs.o` and `resolve.o` in each listed archive | Record generated files and selected members. Track scanner-generated Wayland tables separately. The generator's header alone does not settle terms for output. |
| Qt4 Jaguar PowerPC | `jaguar-locale.c`, `jaguar-wide-symbols.c` and `jaguar-qt-compat.c` → same-name objects directly on both driver link paths | Capture the link command and retained sections, including discarded inputs. |
| Qt4 iOS examples | `application-entry.cpp` → `recorded-main.o`, `uikit-entry.mm` → `uikit-entry.o` | The example link wrapper adds these directly. Inspect a separate client using its own entry point independently. |

Capture each final link map against the exact SDK and application hashes.
Retain input source revisions, generated files, compiler runtime libraries,
archive members, module and plugin list, notices and relinking materials.
Review any missing permission with the rights holder. No licence changes
are implied by this inventory. Desktop and iOS recipes use static Qt.
Android uses static Qt4 and shared Qt5/Qt6. Inspect actual binaries for
each route, including loaded plugins and packaged libraries.

## Current smoke applications

These are conservative **module dependencies** for separate example
executables. The example sources have their own SPDX notices. An entry
can remain GPL-enabled in the matrix when a filtered build omits the
triggering module. Only the matching link record can establish inclusion.

| Application | Potential module profile | Reason |
|---|---|---|
| `qt-selftest` | Qt 4: LGPL-friendly; Qt 5/6: GPL-enabled | Qt 5/6 link Qt Network Authorization; Qt 6 also links available GPL-only IoT/virtual-keyboard modules |
| `gl-heavy-gallery` | Qt 4: LGPL-friendly; Qt 5/6: GPL-enabled | Qt 4 uses LGPL QtOpenGL; Qt 5/6 link Qt Charts and Qt Data Visualization |
| `widgets-gallery` | LGPL-friendly | No listed GPL-only dependency |
| `graphics-gallery` | LGPL-friendly | No listed GPL-only dependency |
| `quick-qml-gallery` | Qt 4: LGPL-friendly; Qt 5/6: GPL-enabled when Qt Quick 3D is available | Its Qt Quick 3D checks link the GPL-only Qt Quick 3D when the SDK contains it; the `lgpl-friendly` build has none, so the checks are left out |
| `painting-lab` | LGPL-friendly | No listed GPL-only dependency |
| `multimedia-lab` | LGPL-friendly | Qt Multimedia and Qt TextToSpeech are LGPL options |
| `network-gui` | Qt 4: LGPL-friendly; Qt 5/6: GPL-enabled when Qt HTTP Server is available | The Qt 5/6 HTTP demonstration links Qt HTTP Server when the SDK contains it; otherwise it uses Qt Network |
| `smoke-runner` | LGPL-friendly | Starts sibling processes; it does not link their Qt modules |

Qt MQTT checks live in `qt-selftest`, which is already GPL-enabled in a full
Qt 5/6 build. Qt HTTP Server support is now present in `network-gui`; the
machine-readable matrix conservatively classifies the Qt 5/6 executable as
GPL-enabled because it can link that module in a full SDK. The
`lgpl-friendly` smoke build does not discover GPL-only modules, so its
`network-gui` uses the Qt Network fallback instead.

Filtering applies to Qt5 Linux i386/amd64/arm64 and Qt6 Linux amd64/arm64. Under
`lgpl-friendly`, Qt configure omits Charts, Data Visualization, Quick3D,
Network Authorization and Virtual Keyboard plus the corresponding Qt 6 GPL
add-ons. The smoke CMake project independently refuses to discover those
modules, removes Network Authorization from `qt-selftest`, and omits the Qt 5/6
`gl-heavy-gallery` target whose primary subjects are GPL-only. This second gate
is intentional: an SDK assembled elsewhere must not be able to bypass the
profile merely by still containing a forbidden archive.

## Commercial Qt

A `commercial-qt` profile records a module selection. Keep the Qt agreement,
third-party terms and rights to any runtime objects under separate review.
This document describes engineering evidence only.
