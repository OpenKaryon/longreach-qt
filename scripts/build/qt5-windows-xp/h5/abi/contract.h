// SPDX-License-Identifier: GPL-3.0-or-later
/* Compile after the consumer's ordinary dependency headers. */
#ifndef PORTABLE_H5_CONTRACT_H
#define PORTABLE_H5_CONTRACT_H

#include <stdio.h>
#include <time.h>
#include <wchar.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/utime.h>
#include <io.h>
#include <locale.h>

#if !defined(__MINGW32__) || !defined(__clang__) || defined(_MSC_VER)
# error Use Clang targeting the MinGW-w64 GNU ABI
#endif
#if defined(__MINGW_USE_VC2005_COMPAT) || defined(_UCRT)
# error Mixed runtime profile
#endif
#if defined(H5_MINGW13)
# if !defined(__x86_64__) || defined(H5_XP_X64) || !defined(LR_P3_LCONV) || __MINGW64_VERSION_MAJOR != 13
#  error H5 MinGW 13 requires the separate Win7 x64 wide locale kit
# endif
#elif defined(LR_P3_LCONV) || __MINGW64_VERSION_MAJOR != 5
# error Expected the MinGW 5 locale layout
#endif
#if _FILE_OFFSET_BITS != 64
# error Define _FILE_OFFSET_BITS=64 before all SDK headers
#endif
#if defined(__i386__)
# if !defined(_USE_32BIT_TIME_T) || WINVER != 0x0501 || _WIN32_WINNT != 0x0501
#  error H5 i686 requires time32 and XP 5.01
# endif
#elif defined(__x86_64__)
# if defined(H5_XP_X64)
#  define H5_OS 0x0502
# else
#  define H5_OS 0x0601
# endif
# if defined(_USE_32BIT_TIME_T) || WINVER != H5_OS || _WIN32_WINNT != H5_OS
#  error H5 x64 requires time64 and the selected XP x64 or Windows 7 ABI
# endif
#else
# error Unsupported H5 architecture
#endif

#include <longreach/gnu_abi.h>
#include <longreach/gnu_lconv.h>
#include <longreach/h5.h>
#include <longreach/stream.h>

#ifdef __cplusplus
# define H5_ASSERT(expr) static_assert(expr, #expr)
#else
# define H5_ASSERT(expr) _Static_assert(expr, #expr)
#endif
#ifdef H5_MINGW13
H5_ASSERT(sizeof(struct lconv) == 152);
#else
H5_ASSERT(sizeof(struct lconv) == (sizeof(void *) == 4 ? 48 : 88));
#endif
H5_ASSERT(sizeof(time_t) == sizeof(void *));
H5_ASSERT(sizeof(off_t) == 8 && sizeof(fpos_t) == 8);
H5_ASSERT(sizeof(struct tm) == sizeof(struct lr_tm));
H5_ASSERT(sizeof(struct stat) == (sizeof(void *) == 4 ? 48 : 56));
H5_ASSERT(sizeof(struct _stat) == (sizeof(void *) == 4 ? 36 : 48));
H5_ASSERT(sizeof(((struct _stat *)0)->st_size) == 4);
H5_ASSERT(sizeof(long double) == (sizeof(void *) == 4 ? 12 : 16));
H5_ASSERT(sizeof(ftello((FILE *)0)) == 8);
H5_ASSERT(sizeof(lseek(0, 0, 0)) == 8);
#undef H5_ASSERT

#endif
