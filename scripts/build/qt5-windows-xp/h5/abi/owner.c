// SPDX-License-Identifier: GPL-3.0-or-later
/* Freestanding adapter. Do not mix the native _locale_t declarations
   with the runtime's private locale declarations in one translation unit. */
#if defined(__i386__)
# define LR_FILE_TIME_BITS 32
#elif defined(__x86_64__)
# define LR_FILE_TIME_BITS 64
#else
# error Unsupported H5 architecture
#endif
#define LR_FILE_OFFSET_BITS 64
#include <longreach/file_contract.h>
#include <longreach/lconv.h>
#include <longreach/h5.h>
#include <longreach/stream.h>
#include <longreach/locale.h>

void h5_owner_done(void)
{
    lr_thread_shutdown();
    lr_stdio_shutdown();
    lr_locale_shutdown();
}
