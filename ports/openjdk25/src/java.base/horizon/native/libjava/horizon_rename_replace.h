/* SPDX-License-Identifier: GPL-2.0-only WITH Classpath-exception-2.0 */
/* Copyright (c) 2026, Java Switch contributors. All rights reserved. */
#ifndef HORIZON_RENAME_REPLACE_H
#define HORIZON_RENAME_REPLACE_H

#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif

/* Horizon fsdev_rename (libnx fsFsRenameFile) fails with EEXIST whenever the
 * destination already exists, breaking POSIX replace semantics expected by
 * java.io.File.renameTo and java.nio.file.Files.move(..., REPLACE_EXISTING).
 * Stage the old regular destination to a temporary backup name, move the new
 * file into place, and restore the backup if the replacement rename fails. */
static inline int horizon_rename_replace_with(
    const char *from, const char *to,
    int (*rename_fn)(const char *, const char *)) {
    if (from == NULL || to == NULL || rename_fn == NULL) {
        errno = EINVAL;
        return -1;
    }
    if (rename_fn(from, to) == 0) {
        return 0;
    }
    int rename_err = errno;
    if (rename_err != EEXIST || strcmp(from, to) == 0) {
        errno = rename_err;
        return -1;
    }

    struct stat from_st;
    if (stat(from, &from_st) != 0) {
        return -1;
    }
    if (!S_ISREG(from_st.st_mode)) {
        errno = rename_err;
        return -1;
    }

    struct stat to_st;
    if (stat(to, &to_st) != 0) {
        if (errno == ENOENT) {
            return rename_fn(from, to);
        }
        errno = rename_err;
        return -1;
    }
    if (S_ISDIR(to_st.st_mode)) {
        errno = EISDIR;
        return -1;
    }
    if (!S_ISREG(to_st.st_mode)) {
        errno = rename_err;
        return -1;
    }

    char backup[PATH_MAX + 1];
    size_t to_len = strlen(to);
    if (to_len + 16 >= sizeof(backup)) {
        errno = ENAMETOOLONG;
        return -1;
    }

    int found = 0;
    for (unsigned attempt = 0; attempt < 64; ++attempt) {
        int written = snprintf(backup, sizeof(backup), "%s.jsbak.%u", to, attempt);
        if (written < 0 || (size_t)written >= sizeof(backup)) {
            errno = ENAMETOOLONG;
            return -1;
        }
        struct stat bak_st;
        if (stat(backup, &bak_st) != 0 && errno == ENOENT) {
            found = 1;
            break;
        }
    }
    if (!found) {
        errno = EEXIST;
        return -1;
    }

    if (rename_fn(to, backup) != 0) {
        return -1;
    }
    if (rename_fn(from, to) == 0) {
        (void)unlink(backup);
        return 0;
    }
    int err = errno;
    (void)rename_fn(backup, to);
    errno = err;
    return -1;
}

static inline int horizon_rename_replace(const char *from, const char *to) {
    return horizon_rename_replace_with(from, to, rename);
}

#endif
