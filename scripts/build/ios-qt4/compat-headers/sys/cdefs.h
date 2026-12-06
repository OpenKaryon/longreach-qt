// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef LONGREACH_IOS32_UNIFIED_ABI_CDEFS_H
#define LONGREACH_IOS32_UNIFIED_ABI_CDEFS_H
#include_next <sys/cdefs.h>
#if defined(__APPLE__) && defined(__i386__) && \
    defined(__ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__) && \
    __ENVIRONMENT_IPHONE_OS_VERSION_MIN_REQUIRED__ < 40000
// SDK3.2 forces UNIX conformance and 64-bit inode TYPES, but still decorates
// declarations with desktop ABI names. Its original Simulator shim marks all
// UNIX2003/INODE64/1050 variants unavailable. iOS exposes the unified names.
// Keep the original type/feature macros; change only symbol-name suffixes.
#undef __DARWIN_SUF_UNIX03
#define __DARWIN_SUF_UNIX03
#undef __DARWIN_SUF_UNIX03_SET
#define __DARWIN_SUF_UNIX03_SET 0
#undef __DARWIN_SUF_64_BIT_INO_T
#define __DARWIN_SUF_64_BIT_INO_T
#undef __DARWIN_SUF_1050
#define __DARWIN_SUF_1050
#endif
#endif
