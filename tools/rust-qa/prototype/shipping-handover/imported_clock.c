/* Advance only the disposable worker's wall clock by one hour. */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

int clock_gettime(clockid_t id, struct timespec *value) {
    int result = (int)syscall(SYS_clock_gettime, id, value);
    if (result == 0 && id == CLOCK_REALTIME) {
        struct stat target, running;
        if (!stat("/worker", &target) && !stat("/proc/self/exe", &running)
            && target.st_dev == running.st_dev && target.st_ino == running.st_ino) {
            value->tv_sec += 3600;
        }
    }
    return result;
}
