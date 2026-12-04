// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Packaging glue: preserve the existing application's main and record its return.
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#ifdef LONGREACH_NO_MAIN_ARGS
int longreachAppMain(void);
#else
int longreachAppMain(int argc, char **argv);
#endif

int main(int argc, char **argv)
{
    // Legacy Simulator sessions may inherit a previous launch environment.
    // Per-launch arguments take precedence before QApplication reads its paths.
    const struct { const char *prefix; const char *name; } parameters[] = {
        {"--longreach-native-result=", "LONGREACH_NATIVE_RESULT"},
        {"--longreach-artifact-run=", "LONGREACH_ARTIFACT_RUN"},
        {"--longreach-temp-dir=", "TMPDIR"}
    };
    int returnGraceMs = 0;
    int remaining = 0;
    for (int i = 0; i < argc; ++i) {
        const char gracePrefix[] = "--longreach-return-grace-ms=";
        if (strncmp(argv[i], gracePrefix, sizeof(gracePrefix) - 1) == 0) {
            const char *value = argv[i] + sizeof(gracePrefix) - 1;
            char *end = nullptr;
            errno = 0;
            const long grace = strtol(value, &end, 10);
            if (errno || end == value || *end || grace < 0 || grace > 5000)
                return 2;
            returnGraceMs = int(grace);
            continue;
        }
        bool consumed = false;
        for (size_t j = 0; j < sizeof(parameters) / sizeof(parameters[0]); ++j) {
            size_t length = strlen(parameters[j].prefix);
            if (strncmp(argv[i], parameters[j].prefix, length) == 0) {
                if (setenv(parameters[j].name, argv[i] + length, 1) != 0)
                    return 2;
                consumed = true;
                break;
            }
        }
        if (!consumed)
            argv[remaining++] = argv[i];
    }
    argc = remaining;
    argv[argc] = nullptr;
#ifdef LONGREACH_NO_MAIN_ARGS
    (void)argc;
    (void)argv;
    int result = longreachAppMain();
#else
    int result = longreachAppMain(argc, argv);
#endif
    // Give the old Simulator time to report launch before a very short selftest
    // exits. This opt-in runner grace changes neither checks nor their result.
    if (returnGraceMs) {
        timespec delay = {returnGraceMs / 1000, (returnGraceMs % 1000) * 1000000L};
        timespec left;
        while (nanosleep(&delay, &left) != 0) {
            if (errno != EINTR) {
                fprintf(stderr, "NATIVE_REPORT_FAILED: return grace failed\n");
                return 2;
            }
            delay = left;
        }
    }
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
    int length = snprintf(text, sizeof(text), "{\"application_main_return\":%d,\"pid\":%ld,\"return_grace_ms\":%d}\n", result, (long)getpid(), returnGraceMs);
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
