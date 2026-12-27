/* Hold the first real directory sync after the test photo becomes visible. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>

int fsync(int fd) {
    static atomic_flag held = ATOMIC_FLAG_INIT;
    int (*sync_file)(int) = dlsym(RTLD_NEXT, "fsync");
    if (!sync_file)
        _exit(96);
    int result = sync_file(fd);
    int saved = errno;
    struct stat dir, media, photo;
    const char *path = getenv("IFW_QA_MEDIA");
    const char *channel = getenv("IFW_QA_CHANNEL");
    if (!result && path && channel && !fstat(fd, &dir) && S_ISDIR(dir.st_mode)
        && !stat(path, &media) && dir.st_dev == media.st_dev && dir.st_ino == media.st_ino
        && !fstatat(fd, "published.jpg", &photo, AT_SYMLINK_NOFOLLOW) && S_ISREG(photo.st_mode)
        && !atomic_flag_test_and_set(&held)) {
        struct pollfd gate = {.fd = atoi(channel), .events = POLLIN};
        char reply;
        if (write(gate.fd, "P", 1) != 1 || poll(&gate, 1, 15000) != 1
            || read(gate.fd, &reply, 1) != 1 || reply != 'R')
            _exit(97);
    }
    errno = saved;
    return result;
}
