// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Packaging glue: preserve the existing application's main and record its return.
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#ifdef LONGREACH_NO_MAIN_ARGS
int longreachAppMain(void);
#else
int longreachAppMain(int argc, char **argv);
#endif

int main(int argc, char **argv)
{
#ifdef LONGREACH_NO_MAIN_ARGS
    (void)argc;
    (void)argv;
    int result = longreachAppMain();
#else
    int result = longreachAppMain(argc, argv);
#endif
    const char *path = getenv("LONGREACH_NATIVE_RESULT");
    if (!path || !*path) {
        fprintf(stderr, "NATIVE_REPORT_FAILED: result path is missing\n");
        return 2;
    }
    int descriptor = open(path, O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (descriptor < 0) {
        fprintf(stderr, "NATIVE_REPORT_FAILED: cannot create a fresh result, errno=%d path=%s\n", errno, path);
        return 2;
    }
    char text[128];
    int length = snprintf(text, sizeof(text), "{\"application_main_return\":%d,\"pid\":%ld}\n", result, (long)getpid());
    int good = length > 0 && (size_t)length < sizeof(text);
    size_t written = 0;
    while (good && written < (size_t)length) {
        ssize_t count = write(descriptor, text + written, (size_t)length - written);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { good = 0; break; }
        written += (size_t)count;
    }
    if (fsync(descriptor) != 0) good = 0;
    if (close(descriptor) != 0) good = 0;
    if (!good) {
        fprintf(stderr, "NATIVE_REPORT_FAILED: result could not be flushed\n");
        return 2;
    }
    printf("NATIVE_MAIN_RETURN: %d pid=%ld\n", result, (long)getpid());
    fflush(stdout);
    return result;
}
