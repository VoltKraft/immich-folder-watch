/* Stop the designated worker after a real directory flush or hard link. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static int same(const struct stat *a, const struct stat *b) {
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino;
}

static int selected(int fd, const char *staged, const char *published) {
    const char *target = getenv("IFW_QA_WORKER");
    const char *directory = getenv("IFW_QA_DIRECTORY");
    const char *cut = getenv("IFW_QA_CUT");
    struct stat wanted, running, root, held, member;
    if (!target || !directory || !cut || fstat(fd, &held) || !S_ISDIR(held.st_mode)
        || stat(target, &wanted) || stat("/proc/self/exe", &running) || !same(&wanted, &running)
        || lstat(directory, &root) || !S_ISDIR(root.st_mode)) {
        return 0;
    }
    if (staged) {
        struct stat parent, original;
        int snapshot = !strcmp(cut, "snapshot-links");
        return (snapshot || !strcmp(cut, "manifest-links"))
            && !strcmp(staged, snapshot ? "snapshot.partial" : "recovery.partial")
            && !strcmp(published, snapshot ? "snapshot.db" : "recovery.manifest")
            && !fstatat(fd, "..", &parent, AT_SYMLINK_NOFOLLOW) && same(&root, &parent)
            && !fstatat(fd, staged, &original, AT_SYMLINK_NOFOLLOW)
            && !fstatat(fd, published, &member, AT_SYMLINK_NOFOLLOW)
            && S_ISREG(member.st_mode) && member.st_nlink == 2 && same(&original, &member)
            && (snapshot ? member.st_size > 0 : member.st_size == 132);
    }
    if (!strcmp(cut, "reserved")) {
        if (!same(&root, &held) ||
            fstatat(fd, "import-mapping-checkpoint-v1.json", &member, AT_SYMLINK_NOFOLLOW)) {
            return 0;
        }
    } else if (!strcmp(cut, "snapshot")) {
        struct stat parent, other;
        if (fstatat(fd, "..", &parent, AT_SYMLINK_NOFOLLOW) || !same(&root, &parent)
            || fstatat(fd, "snapshot.db", &member, AT_SYMLINK_NOFOLLOW)
            || !fstatat(fd, "config.yaml", &other, AT_SYMLINK_NOFOLLOW) || errno != ENOENT
            || !fstatat(fd, "recovery.manifest", &other, AT_SYMLINK_NOFOLLOW) || errno != ENOENT) {
            return 0;
        }
    } else if (!strcmp(cut, "sealed")) {
        struct stat parent;
        if (fstatat(fd, "..", &parent, AT_SYMLINK_NOFOLLOW) || !same(&root, &parent)
            || fstatat(fd, "recovery.manifest", &member, AT_SYMLINK_NOFOLLOW)
            || member.st_size != 132) {
            return 0;
        }
    } else {
        return 0;
    }
    return S_ISREG(member.st_mode) && member.st_nlink == 1 && member.st_size > 0;
}

static void stop_worker(void) {
    if (raise(SIGSTOP) != 0) {
        _exit(125);
    }
    /* Resuming this private process is never part of the trial. */
    _exit(126);
}

int fsync(int fd) {
    int result = (int)syscall(SYS_fsync, fd);
    int saved = errno;
    if (result == 0 && selected(fd, NULL, NULL)) {
        stop_worker();
    }
    errno = saved;
    return result;
}

int linkat(int oldfd, const char *old, int newfd, const char *new, int flags) {
    int result = (int)syscall(SYS_linkat, oldfd, old, newfd, new, flags);
    int saved = errno;
    if (result == 0 && oldfd == newfd) {
        const char *from = strrchr(old, '/');
        const char *to = strrchr(new, '/');
        char path[PATH_MAX];
        if (from && to && from - old == to - new && (size_t)(to - new) < sizeof(path)
            && !memcmp(old, new, to - new)) {
            memcpy(path, new, to - new);
            path[to - new] = '\0';
            int fd = openat(newfd, path, O_DIRECTORY | O_NOFOLLOW | O_PATH | O_CLOEXEC);
            if (fd >= 0) {
                int stop = selected(fd, from + 1, to + 1);
                close(fd);
                if (stop) {
                    stop_worker();
                }
            }
        }
    }
    errno = saved;
    return result;
}
