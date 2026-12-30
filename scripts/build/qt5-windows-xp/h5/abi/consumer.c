// SPDX-License-Identifier: GPL-3.0-or-later
/* Read-only check. The caller supplies an existing file with an ASCII path. */
#ifdef H5_OPENSSL
# include <openssl/ssl.h>
# if OPENSSL_VERSION_MAJOR != 3 || OPENSSL_VERSION_MINOR != 5 || OPENSSL_VERSION_PATCH != 7
#  error Expected OpenSSL 3.5.7
# endif
/* Keep a relocation into libssl without creating a TLS session. */
static __typeof__(&SSL_CTX_get_options) volatile ssl_api = &SSL_CTX_get_options;
#endif
#include "contract.h"

static __attribute__((noinline)) int touch_stack(unsigned n)
{
    volatile unsigned char pages[12288];
    unsigned i = n % sizeof pages;
    pages[i] = 17;
    return pages[i];
}

int h5_check_file(const char *path, long long expected)
{
    struct stat s;
    struct lr_stat64 wide;
    time_t sample = 86400;
    struct tm local;
    if (touch_stack((unsigned)expected) != 17) return 11;
    if (localtime_s(&local, &sample)) return 12;
    if (stat(path, &s) || lr_u8stat64(path, &wide)) return 13;
    if (s.st_size != expected || wide.st_size != expected) return 14;
#ifdef LONGREACH_COMPACT_STREAM_H
    // The test input is an existing small executable with an ASCII path.
    // Use the owning CRT for open/close and release the adapter's view first.
    FILE *stream = fopen(path, "rb");
    if (!stream) return 15;
    int bad = lr_stream_use_native_position(stream) || fseeko(stream, 0, SEEK_END)
        || ftello(stream) != expected;
    lr_stream_forget(stream);
    if (fclose(stream) || bad) return 16;
#else
    lr_stream *stream = lr_u8fopen(path, "rb");
    if (!stream) return 15;
    int bad = lr_fseeki64(stream, 0, SEEK_END) || lr_ftelli64(stream) != expected;
    if (lr_fclose(stream) || bad) return 16;
#endif
#ifdef H5_OPENSSL
    if (!ssl_api || OpenSSL_version_num() != OPENSSL_VERSION_NUMBER) return 17;
#endif
    return 0;
}
