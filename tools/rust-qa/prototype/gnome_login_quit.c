/* Delay the return of the first portable login file's real fsync. The
 * namespace contains one editor and a fresh private XDG configuration. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

/* The editor's worker children should run without the observer. */
__attribute__((constructor))
static void scope_to_current_process(void) {
    const char *preload = getenv("LD_PRELOAD");
    if (preload && !strcmp(preload, "/login-probe.so"))
        unsetenv("LD_PRELOAD");
}

static int selected(int fd) {
    const char *config = getenv("XDG_CONFIG_HOME");
    struct stat held, expected;
    if (!config || strcmp(config, "/tmp/login-config") || fstat(fd, &held) ||
        !S_ISREG(held.st_mode) || held.st_uid != geteuid() || !held.st_size)
        return 0;
    char name[128];
    snprintf(name, sizeof(name), "/tmp/login-config/autostart/.ifw-%ld-1.tmp", (long)getpid());
    return !lstat(name, &expected) && held.st_dev == expected.st_dev && held.st_ino == expected.st_ino;
}

int fsync(int fd) {
    int result = (int)syscall(SYS_fsync, fd);
    if (result || !selected(fd))
        return result;
    int marker = open("/tmp/login-gate/flushed", O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    if (marker < 0 || close(marker))
        return -1;
    for (int attempt = 0; attempt < 3000; ++attempt) {
        if (!access("/tmp/login-gate/release", F_OK))
            return result;
        if (errno != ENOENT)
            return -1;
        usleep(10000);
    }
    errno = ETIMEDOUT;
    return -1;
}
