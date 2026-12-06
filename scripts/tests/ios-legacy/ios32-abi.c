// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifdef SIGNAL_FIRST
#include <signal.h>
#endif
#include <pthread.h>
#include <signal.h>
#ifdef __OBJC__
#include <CoreFoundation/CoreFoundation.h>
#endif
#include <sys/stat.h>
#include <stddef.h>
#include <dirent.h>
const unsigned abi_layout[] = {
    sizeof(struct stat), offsetof(struct stat, st_ino),
    sizeof(struct dirent), offsetof(struct dirent, d_ino),
    sizeof(pthread_cond_t), sizeof(pthread_mutex_t),
    __DARWIN_UNIX03, __DARWIN_64_BIT_INO_T, __DARWIN_VERS_1050
};
int initialize_condition(pthread_cond_t *condition)
{
    return pthread_cond_init(condition, 0);
}
int inspect_path(const char *path, struct stat *value)
{
    return stat(path, value);
}
