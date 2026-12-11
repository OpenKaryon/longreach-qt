// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Original unwind providers remain unchanged; declare the existing SJLJ API.
#ifndef LONGREACH_LEGACY_DARWIN_ARM_UNWIND_H
#define LONGREACH_LEGACY_DARWIN_ARM_UNWIND_H
#include_next <unwind.h>
#if defined(__APPLE__) && defined(__arm__) && defined(__USING_SJLJ_EXCEPTIONS__)
// Clang groups this common cleanup API with unavailable Darwin ARM DWARF
// entry points. Original SDK3.2/4.0 libgcc ARMv6/v7 slices export it for SJLJ.
#ifdef __cplusplus
extern "C" {
#endif
void _Unwind_DeleteException(_Unwind_Exception *);
#ifdef __cplusplus
}
#endif
#endif
#endif
