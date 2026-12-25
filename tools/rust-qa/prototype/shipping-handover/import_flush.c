/* Return EIO on fsync of the selected test directory once its witness exists. */
#define _GNU_SOURCE
#include <errno.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

int fsync(int fd) {
    const char *selected = getenv("IFW_TEST_FLUSH_DIRECTORY");
    const char *witness = getenv("IFW_TEST_FLUSH_WITNESS");
    struct stat held, expected, witness_stat;
    if (selected && witness && access(witness, F_OK) == 0 &&
        (!getenv("IFW_TEST_FLUSH_NONEMPTY") ||
         (stat(witness, &witness_stat) == 0 && S_ISREG(witness_stat.st_mode) && witness_stat.st_size > 0)) &&
        stat(selected, &expected) == 0 && fstat(fd, &held) == 0 &&
        S_ISDIR(held.st_mode) && held.st_dev == expected.st_dev &&
        held.st_ino == expected.st_ino) {
        errno = EIO;
        return -1;
    }
    return (int)syscall(SYS_fsync, fd);
}
