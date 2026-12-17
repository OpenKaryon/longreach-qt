# Licences

Check individual SPDX headers for exact expressions. These are selected examples.

| Licence | Applies to |
|---------|------------|
| GPL-3.0-or-later (`../LICENSE`) | The kit itself: Dockerfiles, the Makefile, scripts, CMake toolchains, the test suite |
| LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Selected Qt 5 and Qt 6 sources in `patches/qt5`, `patches/qt6`, Qt 5 mkspecs, the runtime objects linked into Qt 5 applications (`scripts/build/qt5-android/compat.c`) |
| LGPL-2.1-only OR GPL-3.0-only | Selected Qt 4 sources in `patches/qt4`, Qt 4 mkspecs, the Windows 95 runtime object, the Android 1.6 atomics (`scripts/build/qt4-android/armv5-compat.c`) |
| LGPL-2.1-only OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Runtime objects linked into Qt 4, Qt 5 and Qt 6 Android applications alike (`scripts/build/qt4-android/crt-donut.c`, `tmpfile-donut.c`) |
| GPL-3.0-or-later WITH GCC-exception-3.1 | The header added to the Jaguar PowerPC libgcc |

Some runtime sources and generators also carry the kit's GPL identifier.
Review [link inputs](link-inputs.json) and the [engineering notes](../docs/licensing.md).
The module matrix does not identify the actual objects in a client.

## Text index

[spdx-texts.json](spdx-texts.json) records SHA256 digests and the pinned
[SPDX License List data](https://github.com/spdx/license-list-data/tree/8a04f0303d95c4f932210b118588c662665bd383/text)
source for the added reference texts. Run
`python3 scripts/licenses/check_texts.py` from a checkout to verify the
digests and coverage of SPDX expressions in sources and patches.

The `-or-later` entries reuse the corresponding base version text.
Preserve the complete expression and version choice in each source notice.
`WITH` refers to a separate exception text. `LicenseRef-Qt-Commercial`
refers to an applicable Qt agreement, which is not included here. Keep
upstream copyright statements and source-specific terms alongside these
generic reference texts.

[Module metadata](module-matrix.json) is read by `scripts/licenses/report.py`.
It describes potential Qt module dependencies only.

Copyright (C) 2026 OpenKaryon.
