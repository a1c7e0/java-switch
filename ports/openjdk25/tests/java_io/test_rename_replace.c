/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "horizon_rename_replace.h"

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif

static int g_fail_on_call = 0;
static int g_rename_calls = 0;

static int horizon_mock_rename(const char *from, const char *to) {
    struct stat st;
    g_rename_calls++;
    if (g_fail_on_call != 0 && g_rename_calls == g_fail_on_call) {
        errno = EIO;
        return -1;
    }
    if (stat(to, &st) == 0) {
        errno = EEXIST;
        return -1;
    }
    return rename(from, to);
}

static void write_file(const char *path, const char *content) {
    FILE *f = fopen(path, "wb");
    assert(f != NULL);
    assert(fwrite(content, 1, strlen(content), f) == strlen(content));
    assert(fclose(f) == 0);
}

static void read_file(const char *path, char *buf, size_t cap) {
    FILE *f = fopen(path, "rb");
    assert(f != NULL);
    size_t n = fread(buf, 1, cap - 1, f);
    assert(fclose(f) == 0);
    buf[n] = '\0';
}

int main(int argc, char **argv) {
    assert(argc == 2);
    const char *dir = argv[1];
    char src[PATH_MAX], dst[PATH_MAX], sub[PATH_MAX], buf[128];

    snprintf(src, sizeof(src), "%s/src.tmp", dir);
    snprintf(dst, sizeof(dst), "%s/dst.txt", dir);
    snprintf(sub, sizeof(sub), "%s/dir_target", dir);

    /* 1. Direct rename when destination is absent. */
    write_file(src, "v1");
    g_fail_on_call = 0;
    g_rename_calls = 0;
    assert(horizon_rename_replace_with(src, dst, horizon_mock_rename) == 0);
    read_file(dst, buf, sizeof(buf));
    assert(strcmp(buf, "v1") == 0);
    assert(access(src, F_OK) != 0);

    /* 2. Replace existing regular file despite EEXIST from Horizon fsdev. */
    write_file(src, "v2-replaced");
    g_fail_on_call = 0;
    g_rename_calls = 0;
    assert(horizon_rename_replace_with(src, dst, horizon_mock_rename) == 0);
    assert(g_rename_calls == 3);
    read_file(dst, buf, sizeof(buf));
    assert(strcmp(buf, "v2-replaced") == 0);
    assert(access(src, F_OK) != 0);

    /* 3a. Failure while moving dst -> backup preserves dst intact. */
    write_file(src, "v3-failed");
    g_fail_on_call = 2;
    g_rename_calls = 0;
    assert(horizon_rename_replace_with(src, dst, horizon_mock_rename) == -1);
    assert(errno == EIO);
    read_file(dst, buf, sizeof(buf));
    assert(strcmp(buf, "v2-replaced") == 0);

    /* 3b. Failure while moving src -> dst restores backup -> dst intact. */
    g_fail_on_call = 3;
    g_rename_calls = 0;
    assert(horizon_rename_replace_with(src, dst, horizon_mock_rename) == -1);
    assert(errno == EIO);
    read_file(dst, buf, sizeof(buf));
    assert(strcmp(buf, "v2-replaced") == 0);
    assert(access(src, F_OK) == 0);
    assert(unlink(src) == 0);

    /* 4. Refusing to overwrite a directory preserves both directory and source. */
    assert(mkdir(sub, 0755) == 0);
    write_file(src, "cannot-replace-dir");
    g_fail_on_call = 0;
    g_rename_calls = 0;
    assert(horizon_rename_replace_with(src, sub, horizon_mock_rename) == -1);
    assert(errno == EISDIR);
    struct stat st;
    assert(stat(sub, &st) == 0 && S_ISDIR(st.st_mode));
    assert(unlink(src) == 0);
    assert(rmdir(sub) == 0);

    /* 5. Missing source preserves destination and returns ENOENT. */
    assert(horizon_rename_replace_with(src, dst, horizon_mock_rename) == -1);
    assert(errno == ENOENT);
    read_file(dst, buf, sizeof(buf));
    assert(strcmp(buf, "v2-replaced") == 0);
    assert(unlink(dst) == 0);

    puts("Horizon rename_replace host test: PASS");
    return 0;
}
