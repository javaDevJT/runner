// Copyright (c) GitHub, Inc. All rights reserved.

// Inject kernel and libc errors that cannot be scheduled reliably with real
// processes. No PID in this test is passed to a real signal or wait operation.
#define _GNU_SOURCE
#include "../linux.h"

#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <spawn.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

__typeof__(sigaction) __wrap_sigaction;
__typeof__(mkdtemp) __wrap_mkdtemp;
__typeof__(calloc) __wrap_calloc, __real_calloc;
__typeof__(posix_spawnattr_init) __wrap_posix_spawnattr_init;
__typeof__(posix_spawn_file_actions_init) __wrap_posix_spawn_file_actions_init;
__typeof__(opendir) __wrap_opendir, __real_opendir;
__typeof__(waitpid) __wrap_waitpid;
__typeof__(waitid) __wrap_waitid;
__typeof__(getsid) __wrap_getsid;
__typeof__(kill) __wrap_kill;
__typeof__(syscall) __wrap_syscall;

static int reject_signal, temp_error, reject_allocation;

int __wrap_sigaction(int number, const struct sigaction *action, struct sigaction *old) {
    assert(action != NULL && old == NULL);
    if (number != reject_signal) return 0;
    errno = EPERM;
    return -1;
}

char *__wrap_mkdtemp(char *path) {
    assert(strcmp(path, "/tmp/runner-rattle-XXXXXX") == 0);
    errno = temp_error;
    return NULL;
}

void *__wrap_calloc(size_t count, size_t size) {
    if (!reject_allocation) return __real_calloc(count, size);
    reject_allocation = 0;
    errno = ENOMEM;
    return NULL;
}

int __wrap_posix_spawnattr_init(posix_spawnattr_t *attributes) {
    (void)attributes;
    errno = EIO;
    return ENOMEM;
}

int __wrap_posix_spawn_file_actions_init(posix_spawn_file_actions_t *actions) {
    (void)actions;
    errno = EIO;
    return EMFILE;
}

static void check_setup_failures(void) {
    reject_signal = SIGTERM;
    assert(runner_listen_for_stop() == -EPERM);
    reject_signal = SIGINT;
    assert(runner_listen_for_stop() == -EPERM);

    unsigned char path[64];
    temp_error = ENOSPC;
    assert(runner_make_temp_dir(path, sizeof path) == ENOSPC && path[0] == '\0');
    temp_error = 0;
    assert(runner_make_temp_dir(path, sizeof path) == EIO && path[0] == '\0');

    // Give the errno channel a different value from each POSIX return code.
    static const unsigned char cmd[] = "/dev/null/not-a-program";
    reject_allocation = 1;
    assert(runner_run_program(cmd, sizeof cmd, NULL, 0) == -ENOMEM);
    assert(!reject_allocation);
    assert(runner_run_program(cmd, sizeof cmd, NULL, 0) == -EMFILE);
    assert(runner_run_argv(cmd, sizeof cmd, NULL, 0, 1, 0, 0, 0) == -EMFILE);
    assert(runner_start_worker(cmd, sizeof cmd, -1, -1, -1) == -ENOMEM);
}

// Redirect /proc to a private directory containing synthetic entries.
// Real descriptors make missed closes and a second open before close observable.
enum { LEADER = 900000000, MEMBER = INT_MAX };
enum scenario { DENIED, VANISHED, MOVED, STABLE, NOT_OURS, STOPPED, EXITED, SIGNAL_FAILED };
static struct {
    enum scenario scenario;
    int group_kills, reaps, lookups, opens, sends;
    int fd;
} trace;

DIR *__wrap_opendir(const char *path) {
    assert(strcmp(path, "/proc") == 0 && trace.group_kills == 1 && trace.reaps == 0);
    if (trace.scenario != DENIED) return __real_opendir(".");
    errno = EACCES;
    return NULL;
}

pid_t __wrap_getsid(pid_t pid) {
    if (pid == LEADER) return LEADER;
    assert((pid == MEMBER || pid == 2) && trace.reaps == 0);
    ++trace.lookups;
    if (pid == 2) return 2;
    return trace.scenario == MOVED && trace.lookups > 1 ? MEMBER : LEADER;
}

int __wrap_waitid(idtype_t type, id_t pid, siginfo_t *info, int flags) {
    assert(type == P_PID && pid == LEADER && flags == (WEXITED | WNOHANG | WNOWAIT));
    info->si_pid = 0;
    return 0;
}

pid_t __wrap_waitpid(pid_t pid, int *status, int options) {
    if (pid == LEADER) {
        assert(options == 0 && trace.group_kills == 1);
        ++trace.reaps;
        *status = SIGKILL;
        return LEADER;
    }
    assert(pid == MEMBER && options == WNOHANG && trace.fd >= 0);
    if (trace.scenario == NOT_OURS) {
        errno = ECHILD;
        return -1;
    }
    if (trace.scenario == EXITED || trace.scenario == STOPPED) {
        // Linux can report a traced stop even without WUNTRACED.
        *status = trace.scenario == STOPPED ? (SIGSTOP << 8) | 0x7f : 0;
        return MEMBER;
    }
    return 0;
}

int __wrap_kill(pid_t target, int sig) {
    assert(target == -LEADER && sig == SIGKILL);
    ++trace.group_kills;
    return 0;
}

static void require_closed(void) {
    if (trace.fd >= 0) assert(fcntl(trace.fd, F_GETFD) == -1 && errno == EBADF);
}

long __wrap_syscall(long number, ...) {
    va_list args;
    va_start(args, number);
    int target = va_arg(args, int);
    if (number == SYS_pidfd_open) {
        assert(target == MEMBER && va_arg(args, unsigned) == 0);
        va_end(args);
        ++trace.opens;
        if (trace.scenario == VANISHED) {
            errno = ESRCH;
            return -1;
        }
        require_closed();
        trace.fd = open("/dev/null", O_RDONLY | O_CLOEXEC);
        assert(trace.fd >= 0);
        return trace.fd;
    }
    assert(number == SYS_pidfd_send_signal && target == trace.fd && target >= 0);
    assert(va_arg(args, int) == SIGKILL && va_arg(args, void *) == NULL && va_arg(args, unsigned) == 0);
    va_end(args);
    assert(fcntl(target, F_GETFD) >= 0 && trace.reaps == 0);
    assert(++trace.sends <= 2);
    if (trace.scenario == STABLE) return 0;
    errno = EPERM;
    return -1;
}

static void session(enum scenario scenario, int lookups, int opens, int sends) {
    memset(&trace, 0, sizeof trace);
    trace.scenario = scenario;
    trace.fd = -1;
    assert(runner_stop_worker(LEADER, 0, 0) == 1);
    assert(trace.group_kills == 1 && trace.reaps == 1);
    assert(trace.lookups == lookups && trace.opens == opens && trace.sends == sends);
    require_closed();
}

static void adopted(enum scenario scenario, int result, int sends) {
    memset(&trace, 0, sizeof trace);
    trace.scenario = scenario;
    trace.fd = -1;
    assert(runner_terminate_child(MEMBER) == result);
    assert(trace.group_kills == 0 && trace.opens == 1 && trace.sends == sends);
    require_closed();
}

int main(int argc, char **argv) {
    assert(argc == 2 && chdir(argv[1]) == 0);
    // Only the canonical PID 2 should reach the session check. It belongs
    // to another session, so this pass must never open or signal a pidfd.
    const char *entries[] = {
        "0", "1", "2", "02", "+2", " 2", "-2", "2 ", "2x", "900000000",
        "2147483648", "4294967298", "18446744073709551618",
    };
    for (size_t i = 0; i < sizeof entries / sizeof entries[0]; ++i) {
        assert(close(open(entries[i], O_WRONLY | O_CREAT | O_EXCL, 0600)) == 0);
    }
    session(STABLE, 1, 0, 0);
    for (size_t i = 0; i < sizeof entries / sizeof entries[0]; ++i) {
        assert(unlink(entries[i]) == 0);
    }

    char name[32];
    assert(snprintf(name, sizeof name, "%d", MEMBER) > 0);
    assert(close(open(name, O_WRONLY | O_CREAT | O_EXCL, 0600)) == 0);
    check_setup_failures();
    session(DENIED, 0, 0, 0);
    session(VANISHED, 1, 1, 0);
    session(MOVED, 2, 1, 0);
    session(SIGNAL_FAILED, 2, 1, 1);
    session(STABLE, 4, 2, 2);
    adopted(VANISHED, -ESRCH, 0);
    adopted(NOT_OURS, -ECHILD, 0);
    adopted(STOPPED, -EIO, 0);
    adopted(EXITED, 0, 0);
    adopted(SIGNAL_FAILED, -EPERM, 1);
    adopted(STABLE, 0, 1);
    assert(unlink(name) == 0);
    return 0;
}
