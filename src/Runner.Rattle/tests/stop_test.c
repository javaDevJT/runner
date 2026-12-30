// Copyright (c) GitHub, Inc. All rights reserved.

#define _GNU_SOURCE

#include "../linux.h"

#include <assert.h>
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>

int __wrap_kill(pid_t process, int signal_number);
int __wrap_waitid(idtype_t type, id_t id, siginfo_t *info, int options);
pid_t __wrap_waitpid(pid_t process, int *status, int options);
int __wrap_nanosleep(const struct timespec *request, struct timespec *remaining);
int __wrap_poll(struct pollfd *fds, nfds_t count, int timeout);
int __wrap___poll_chk(struct pollfd *fds, nfds_t count, int timeout, size_t capacity);
int __wrap_clock_gettime(clockid_t clock, struct timespec *time);
pid_t __wrap_getsid(pid_t process);
int __wrap_posix_spawn(pid_t *child, const char *path, const posix_spawn_file_actions_t *actions,
                       const posix_spawnattr_t *attributes, char *const argv[], char *const envp[]);

enum { CHILD = 27182, SESSION_ID = CHILD + 1 };
static const uint64_t NS_PER_MS = UINT64_C(1000000);
static const uint64_t NS_PER_SEC = UINT64_C(1000000000);
static const uint64_t MAX_POLL_NS = UINT64_C(100000000);

typedef struct {
    int signal_number;
    uint64_t at_ns;
    int result;
} signal_call;

typedef struct {
    uint64_t now_ns;
    uint64_t exit_at_ns;
    int unowned;
    int failed_signal;
    int exit_on_signal;
    int interrupt_first_sleep;
    int interrupted_sleep_seen;
    unsigned sleep_calls;
    unsigned clock_calls;
    unsigned fail_clock_at;
    unsigned fail_sleep_at;
    unsigned waitid_calls;
    unsigned polls;
    unsigned reap_calls;
    unsigned event;
    unsigned kill_event[3];
    unsigned reap_event;
    signal_call signals[3];
    unsigned signal_count;
} fake_kernel;

static fake_kernel fake;

static void reset_kernel(uint64_t natural_exit_ns, int unowned, int failed_signal,
                         int exit_on_signal, int interrupt_first_sleep) {
    memset(&fake, 0, sizeof fake);
    fake.exit_at_ns = natural_exit_ns;
    fake.unowned = unowned;
    fake.failed_signal = failed_signal;
    fake.exit_on_signal = exit_on_signal;
    fake.interrupt_first_sleep = interrupt_first_sleep;
}

static uint64_t timespec_ns(const struct timespec *time) {
    assert(time->tv_sec >= 0);
    assert(time->tv_nsec >= 0 && time->tv_nsec < (long)NS_PER_SEC);
    return (uint64_t)time->tv_sec * NS_PER_SEC + (uint64_t)time->tv_nsec;
}

int __wrap_clock_gettime(clockid_t clock, struct timespec *time) {
    assert(clock == CLOCK_MONOTONIC);
    if (++fake.clock_calls == fake.fail_clock_at) {
        // Leave a defined but unusable result for tests that deliberately drop the check.
        *time = (struct timespec){0};
        errno = EIO;
        return -1;
    }
    time->tv_sec = (time_t)(fake.now_ns / NS_PER_SEC);
    time->tv_nsec = (long)(fake.now_ns % NS_PER_SEC);
    return 0;
}

pid_t __wrap_getsid(pid_t process) {
    assert(process == CHILD);
    return SESSION_ID;
}

int __wrap_kill(pid_t process, int signal_number) {
    assert(process == -CHILD);
    assert(signal_number == SIGINT || signal_number == SIGTERM || signal_number == SIGKILL);
    assert(fake.signal_count < sizeof fake.signals / sizeof fake.signals[0]);

    unsigned index = fake.signal_count++;
    fake.signals[index].signal_number = signal_number;
    fake.signals[index].at_ns = fake.now_ns;
    fake.kill_event[index] = ++fake.event;
    if (signal_number == fake.failed_signal) {
        fake.signals[index].result = -1;
        errno = ESRCH;
        return -1;
    }

    fake.signals[index].result = 0;
    if (signal_number == SIGKILL || signal_number == fake.exit_on_signal) {
        fake.exit_at_ns = fake.now_ns;
    }
    return 0;
}

int __wrap_waitid(idtype_t type, id_t id, siginfo_t *info, int options) {
    assert(type == P_PID);
    assert(id == (id_t)CHILD);
    assert(options == (WEXITED | WNOHANG | WNOWAIT));
    fake.waitid_calls++;
    memset(info, 0, sizeof *info);
    if (fake.unowned) {
        errno = ECHILD;
        return -1;
    }
    if (fake.now_ns >= fake.exit_at_ns) {
        info->si_pid = CHILD;
        info->si_code = CLD_KILLED;
        info->si_status = SIGKILL;
    }
    return 0;
}

int __wrap_posix_spawn(pid_t *child, const char *path, const posix_spawn_file_actions_t *actions,
                       const posix_spawnattr_t *attributes, char *const argv[], char *const envp[]) {
    assert(actions && attributes && envp);
    assert(strcmp(path, "/test-step") == 0 && argv[0] == path && argv[1] == NULL);
    short flags;
    pid_t group;
    assert(posix_spawnattr_getflags(attributes, &flags) == 0 && (flags & POSIX_SPAWN_SETPGROUP));
    assert(posix_spawnattr_getpgroup(attributes, &group) == 0 && group == 0);
    *child = CHILD;
    return 0;
}

pid_t __wrap_waitpid(pid_t process, int *status, int options) {
    assert(process == CHILD);
    if (options == WNOHANG) {
        assert(++fake.polls < 100 && !fake.reap_calls);
        if (fake.now_ns < fake.exit_at_ns) {
            return 0;
        }
        fake.reap_calls++;
        *status = 7 << 8;
        return CHILD;
    }
    assert(options == 0);
    assert(fake.reap_calls == 0);
    assert(fake.signal_count != 0);
    assert(fake.signals[fake.signal_count - 1].signal_number == SIGKILL);
    fake.reap_calls++;
    fake.reap_event = ++fake.event;
    *status = SIGKILL;
    return CHILD;
}

// Only the step wait uses poll. Charge it to the same fake monotonic clock
// as signal grace waits, including interruptions and injected errors.
int __wrap_poll(struct pollfd *fds, nfds_t count, int timeout) {
    assert(count == 1 && fds[0].events == POLLIN && timeout == 50);
    struct timespec pause = {.tv_nsec = timeout * 1000000L};
    return __wrap_nanosleep(&pause, NULL);
}

// Fortified glibc can redirect an optimized poll call to this symbol.
int __wrap___poll_chk(struct pollfd *fds, nfds_t count, int timeout, size_t capacity) {
    assert(count <= capacity / sizeof *fds);
    return __wrap_poll(fds, count, timeout);
}

int __wrap_nanosleep(const struct timespec *request, struct timespec *remaining) {
    uint64_t duration_ns = timespec_ns(request);
    assert(duration_ns > 0 && duration_ns <= MAX_POLL_NS);
    if (++fake.sleep_calls == fake.fail_sleep_at) {
        errno = EINVAL;
        return -1;
    }

    if (fake.interrupt_first_sleep && !fake.interrupted_sleep_seen) {
        uint64_t elapsed_ns = duration_ns / 4;
        assert(elapsed_ns > 0 && elapsed_ns < duration_ns);
        fake.now_ns += elapsed_ns;
        fake.interrupted_sleep_seen = 1;
        if (remaining != NULL) {
            uint64_t rest_ns = duration_ns - elapsed_ns;
            remaining->tv_sec = (time_t)(rest_ns / NS_PER_SEC);
            remaining->tv_nsec = (long)(rest_ns % NS_PER_SEC);
        }
        errno = EINTR;
        return -1;
    }

    fake.now_ns += duration_ns;
    if (remaining != NULL) {
        remaining->tv_sec = 0;
        remaining->tv_nsec = 0;
    }
    return 0;
}

static void assert_signal(unsigned index, int signal_number, uint64_t at_ms, int result) {
    assert(index < fake.signal_count);
    assert(fake.signals[index].signal_number == signal_number);
    assert(fake.signals[index].at_ns == at_ms * NS_PER_MS);
    assert(fake.signals[index].result == result);
}

static void test_grace_periods_and_interrupted_sleep(void) {
    reset_kernel(UINT64_MAX, 0, 0, 0, 1);
    runner_stop_worker(CHILD, 7500, 2500);

    assert(fake.signal_count == 3);
    assert_signal(0, SIGINT, 0, 0);
    assert_signal(1, SIGTERM, 7500, 0);
    assert_signal(2, SIGKILL, 10000, 0);
    assert(fake.interrupted_sleep_seen);
    assert(fake.sleep_calls > 0);
    assert(fake.reap_calls == 1);
    assert(fake.kill_event[2] < fake.reap_event);
}

static void test_failed_send_skips_grace_wait(void) {
    reset_kernel(UINT64_MAX, 0, SIGINT, SIGTERM, 0);
    runner_stop_worker(CHILD, 7500, 2500);

    assert(fake.signal_count == 3);
    assert_signal(0, SIGINT, 0, -1);
    assert_signal(1, SIGTERM, 0, 0);
    assert_signal(2, SIGKILL, 0, 0);
    assert(fake.sleep_calls == 0);
    assert(fake.reap_calls == 1);
    assert(fake.kill_event[2] < fake.reap_event);
}

static void test_exit_during_grace_cleans_group_before_reap(void) {
    reset_kernel(UINT64_C(2750) * NS_PER_MS, 0, 0, 0, 0);
    runner_stop_worker(CHILD, 7500, 2500);

    assert(fake.signal_count == 2);
    assert_signal(0, SIGINT, 0, 0);
    assert_signal(1, SIGKILL, 2800, 0);
    assert(fake.reap_calls == 1);
    assert(fake.kill_event[1] < fake.reap_event);
}

static void test_timer_error(unsigned clock_call, unsigned sleep_call, uint64_t spent_ms) {
    reset_kernel(UINT64_MAX, 0, 0, 0, 0);
    fake.fail_clock_at = clock_call;
    fake.fail_sleep_at = sleep_call;
    runner_stop_worker(CHILD, 7500, 2500);

    // A broken wait must still allow the next signal its full grace period.
    assert(fake.signal_count == 3 && fake.reap_calls == 1);
    assert_signal(0, SIGINT, 0, 0);
    assert_signal(1, SIGTERM, spent_ms, 0);
    assert_signal(2, SIGKILL, spent_ms + 2500, 0);
    assert(fake.kill_event[2] < fake.reap_event);
}

static int run_supervised_step(uint32_t timeout_seconds) {
    static const unsigned char step[] = "/test-step";
    static const unsigned char log[] = "/test-output";
    return runner_run_argv(step, sizeof step, log, sizeof log, timeout_seconds, 0, 2, 3);
}

static void test_poll_error(unsigned clock_call, unsigned sleep_call, int error, uint64_t spent_ms) {
    reset_kernel(UINT64_MAX, 0, 0, 0, 0);
    fake.fail_clock_at = clock_call;
    fake.fail_sleep_at = sleep_call;
    assert(run_supervised_step(1) == -error);
    assert(fake.signal_count == 3 && fake.reap_calls == 1);
    assert_signal(0, SIGINT, spent_ms, 0);
    assert_signal(1, SIGTERM, spent_ms + 2, 0);
    assert_signal(2, SIGKILL, spent_ms + 5, 0);
    assert(fake.kill_event[2] < fake.reap_event);
}

static void test_step_deadlines(void) {
    // A failed SIGINT during cleanup must not replace the original EIO with ESRCH.
    reset_kernel(UINT64_MAX, 0, 0, 0, 0);
    fake.fail_clock_at = 2;
    fake.failed_signal = SIGINT;
    assert(run_supervised_step(1) == -EIO);
    assert_signal(0, SIGINT, 0, -1);
    assert_signal(1, SIGTERM, 0, 0);
    assert(fake.reap_calls == 1);

    // A step without a deadline still has to observe stop requests.
    reset_kernel(50 * NS_PER_MS, 0, 0, 0, 1);
    fake.fail_clock_at = 1;
    assert(run_supervised_step(0) == 7);
    assert(fake.interrupted_sleep_seen && fake.clock_calls == 0);
    assert(fake.reap_calls == 1 && fake.signal_count == 0);

    reset_kernel(NS_PER_SEC, 0, 0, 0, 0);
    assert(run_supervised_step(1) == 7);
    assert(fake.reap_calls == 1 && fake.signal_count == 0);

    reset_kernel(UINT64_MAX, 0, 0, 0, 0);
    assert(run_supervised_step(1) == 124);
    assert_signal(0, SIGINT, 1000, 0);
    assert(fake.reap_calls == 1);
}

static void test_unowned_child_is_not_signaled(void) {
    reset_kernel(UINT64_MAX, 1, 0, 0, 0);
    runner_stop_worker(CHILD, 7500, 2500);

    assert(fake.waitid_calls == 1);
    assert(fake.signal_count == 0);
    assert(fake.sleep_calls == 0);
    assert(fake.reap_calls == 0);
}

int main(void) {
    test_grace_periods_and_interrupted_sleep();
    test_failed_send_skips_grace_wait();
    test_exit_during_grace_cleans_group_before_reap();
    test_timer_error(1, 0, 0);
    test_timer_error(3, 0, 100);
    test_timer_error(0, 2, 100);
    test_poll_error(1, 0, EIO, 0);
    test_poll_error(3, 0, EIO, 50);
    test_poll_error(0, 2, EINVAL, 50);
    test_step_deadlines();
    test_unowned_child_is_not_signaled();
    return 0;
}
