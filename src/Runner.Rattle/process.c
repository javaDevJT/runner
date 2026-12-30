// Copyright (c) GitHub, Inc. All rights reserved.

#define _GNU_SOURCE

#include "linux.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

static volatile sig_atomic_t requested_stop;
static int stop_handlers_installed;

static void receive_stop(int signal_number) {
    requested_stop = signal_number;
}

int runner_listen_for_stop(void) {
    struct sigaction action = {.sa_handler = receive_stop};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTERM, &action, NULL) == -1 || sigaction(SIGINT, &action, NULL) == -1) {
        return -errno;
    }
    stop_handlers_installed = 1;
    return 0;
}

int runner_requested_stop(void) {
    return requested_stop;
}

int runner_take_stop(void) {
    int signal = requested_stop;
    requested_stop = 0;
    return signal;
}

int runner_make_temp_dir(unsigned char *buffer, size_t capacity) {
    static const char temp_pattern[] = "/tmp/runner-rattle-XXXXXX";

    if (buffer == NULL) {
        return EINVAL;
    }
    if (capacity < sizeof temp_pattern) {
        return ERANGE;
    }

    for (size_t index = 0; index < sizeof temp_pattern; index++) {
        buffer[index] = (unsigned char)temp_pattern[index];
    }

    if (mkdtemp((char *)buffer) == NULL) {
        int error = errno;
        buffer[0] = '\0';
        return error != 0 ? error : EIO;
    }

    return 0;
}

static int ends_in_nul(const unsigned char *bytes, size_t length) {
    return length != 0 && bytes != NULL && bytes[length - 1] == '\0';
}

static int terminated(const unsigned char *bytes, size_t length) {
    return ends_in_nul(bytes, length) && memchr(bytes, '\0', length - 1) == NULL;
}

// Copy while libc still owns the environment entry. The caller retries with
// the returned size when the first buffer is too small.
size_t runner_get_env(const unsigned char *name, size_t name_length,
                      unsigned char *buffer, size_t capacity) {
    if (!terminated(name, name_length)) {
        return 0;
    }
    const char *value = getenv((const char *)name);
    if (value == NULL) {
        return 0;
    }
    size_t required = strlen(value) + 1;
    if (required <= capacity) {
        memcpy(buffer, value, required);
    }
    return required;
}

int runner_unset_env(const unsigned char *name, size_t name_length) {
    return terminated(name, name_length) ? unsetenv((const char *)name) : -1;
}

int runner_set_env(const unsigned char *name, size_t name_length,
                   const unsigned char *value, size_t value_length, int overwrite) {
    if (!terminated(name, name_length) || !terminated(value, value_length)) {
        return EINVAL;
    }

    if (setenv((const char *)name, (const char *)value, overwrite != 0) == -1) {
        int error = errno;
        return error != 0 ? error : EIO;
    }

    return 0;
}

// Decode the bounded, NUL-separated argument block only for the duration of
// posix_spawn. Empty arguments are significant, including the last one.
static int command_arguments(const unsigned char *bytes, size_t length, const unsigned char ***result) {
    if (!ends_in_nul(bytes, length) || bytes[0] == '\0') {
        return -EINVAL;
    }
    size_t count = 0;
    for (size_t index = 0; index < length; index++) {
        if (bytes[index] == '\0') {
            count++;
        }
    }
    if (count >= SIZE_MAX / sizeof(**result)) {
        return -E2BIG;
    }
    const unsigned char **arguments = calloc(count + 1, sizeof(*arguments));
    if (arguments == NULL) {
        return -ENOMEM;
    }
    arguments[0] = bytes;
    size_t next = 1;
    for (size_t index = 1; index < length; index++) {
        if (bytes[index - 1] == '\0') {
            arguments[next++] = bytes + index;
        }
    }
    *result = arguments;
    return 0;
}

void runner_restart(int once) {
    char *args[] = {"./.runner-current/bin/Runner.Listener", "run", once ? "--once" : NULL, NULL};
    execv(args[0], args);
}

static int child_status(int status) {
    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        return 128 + WTERMSIG(status);
    }
    return -EIO;
}

static int wait_for_child(pid_t child, int options) {
    int status;
    pid_t waited;
    do {
        waited = waitpid(child, &status, options);
    } while (waited == -1 && errno == EINTR);

    if (waited == -1) {
        int error = errno;
        return -(error != 0 ? error : EIO);
    }
    return waited == 0 ? 256 : child_status(status);
}

struct step_limits {
    uint32_t timeout_seconds;
    int cancel_on_stop;
    uint32_t interrupt_ms;
    uint32_t terminate_ms;
};

// The process group already exists. Preserve the polling error across shutdown
// and reap the child before reporting the failure.
static int fail_step_wait(pid_t child, struct step_limits limits) {
    int error = errno;
    runner_stop_worker(child, limits.interrupt_ms, limits.terminate_ms);
    return -(error != 0 ? error : EIO);
}

// Only observe readiness. The supervising loop still owns the status, signal
// order and deadline. A short-lived pidfd also wakes us when an inherited
// output socket outlives the leader. Where pidfd_open is unavailable, poll
// ignores its negative fd and the same bounded timer still runs.
int runner_wait_ready(int child, const int *streams, size_t count, uint32_t timeout_ms) {
    if (child <= 1 || timeout_ms > INT_MAX || (count && !streams) || count >= INT_MAX) {
        return -EINVAL;
    }
    // The default ten background steps plus a foreground step fit on
    // the stack. Keep larger configured pools fair as well.
    struct pollfd local[33];
    struct pollfd *watched = count < sizeof local / sizeof *local ? local : calloc(count + 1, sizeof *watched);
    if (!watched) return -ENOMEM;
    int process = (int)syscall(SYS_pidfd_open, child, 0U);
    watched[0] = (struct pollfd){.fd = process, .events = POLLIN};
    for (size_t i = 0; i < count; ++i) {
        watched[i + 1] = (struct pollfd){.fd = streams[i], .events = POLLIN};
    }
    int result = poll(watched, count + 1, (int)timeout_ms);
    int error = errno;
    if (watched != local) free(watched);
    if (process >= 0) {
        close(process);
    }
    if (result < 0) {
        return error == EINTR ? 0 : -error;
    }
    return result;
}

static int wait_for_step(pid_t child, struct step_limits limits) {
    const uint32_t timeout_seconds = limits.timeout_seconds;
    struct timespec started;
    if (timeout_seconds && clock_gettime(CLOCK_MONOTONIC, &started) != 0) {
        return fail_step_wait(child, limits);
    }
    for (;;) {
        int status = wait_for_child(child, WNOHANG);
        if (status != 256) {
            return status;
        }
        int interrupted = limits.cancel_on_stop && requested_stop != 0;
        int expired = 0;
        if (timeout_seconds && !interrupted) {
            struct timespec now;
            if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
                return fail_step_wait(child, limits);
            }
            time_t elapsed = now.tv_sec - started.tv_sec;
            expired = elapsed > timeout_seconds ||
                      (elapsed == timeout_seconds && now.tv_nsec >= started.tv_nsec);
        }
        if (interrupted || expired) {
            runner_stop_worker(child, limits.interrupt_ms, limits.terminate_ms);
            return interrupted ? 130 : 124;
        }
        int ready = runner_wait_ready(child, NULL, 0, 50);
        if (ready < 0) {
            errno = -ready;
            return fail_step_wait(child, limits);
        }
    }
}

static int run_argv(const unsigned char *const *arguments, const unsigned char *log, struct step_limits limits) {
    if (arguments == NULL || arguments[0] == NULL) {
        return -EINVAL;
    }

    pid_t child;
    char *const *command = (char *const *)arguments;
    /* Local interactive runs still use the terminal's foreground group.
       A worker with signal handlers must also supervise a child with no log
       or deadline, otherwise an untimed Docker command can block shutdown. */
    if (log == NULL && limits.timeout_seconds == 0 && (!limits.cancel_on_stop || !stop_handlers_installed)) {
        int error = posix_spawn(&child, command[0], NULL, NULL, command, environ);
        return error == 0 ? wait_for_child(child, 0) : -error;
    }
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (error != 0) {
        return -error;
    }
    if (log != NULL) {
        error = posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, (const char *)log, O_WRONLY | O_CREAT | O_EXCL, 0600);
        if (error == 0) {
            error = posix_spawn_file_actions_adddup2(&actions, STDOUT_FILENO, STDERR_FILENO);
        }
    }
    posix_spawnattr_t attributes;
    int attributes_initialized = 0;
    if (error == 0) {
        error = posix_spawnattr_init(&attributes);
        attributes_initialized = error == 0;
    }
    if (error == 0) {
        error = posix_spawnattr_setflags(&attributes, POSIX_SPAWN_SETPGROUP);
    }
    if (error == 0) {
        error = posix_spawnattr_setpgroup(&attributes, 0);
    }
    if (error == 0) {
        error = posix_spawn(&child, command[0], &actions, &attributes, command, environ);
    }
    if (attributes_initialized) {
        posix_spawnattr_destroy(&attributes);
    }
    posix_spawn_file_actions_destroy(&actions);
    return error == 0 ? wait_for_step(child, limits) : -error;
}

int runner_run_argv(const unsigned char *bytes, size_t length, const unsigned char *log,
                    size_t log_length, uint32_t timeout_seconds, int cleanup,
                   uint32_t interrupt_ms, uint32_t terminate_ms) {
    if (log_length != 0 && !terminated(log, log_length)) {
        return -EINVAL;
    }
    const unsigned char **arguments;
    int result = command_arguments(bytes, length, &arguments);
    if (result != 0) {
        return result;
    }
    struct step_limits limits = {timeout_seconds, !cleanup, interrupt_ms, terminate_ms};
    result = run_argv(arguments, log_length == 0 ? NULL : log, limits);
    free(arguments);
    return result;
}

static int start_program(const unsigned char *const *arguments, const unsigned char *output,
                         int in_fd, int out_fd, int err_fd, const posix_spawnattr_t *attributes, pid_t *child) {
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (error != 0) {
        return -error;
    }
    if (in_fd >= 0) {
        error = posix_spawn_file_actions_adddup2(&actions, in_fd, STDIN_FILENO);
        if (error == 0) error = posix_spawn_file_actions_addclose(&actions, in_fd);
    } else {
        error = posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
    }
    if (error == 0 && out_fd >= 0) {
        // The parent owns these descriptors. Duplicate only in the spawned
        // process. No child may keep the original socket or log handles.
        error = posix_spawn_file_actions_adddup2(&actions, out_fd, STDOUT_FILENO);
        if (error == 0) error = posix_spawn_file_actions_adddup2(&actions, err_fd, STDERR_FILENO);
        if (error == 0) error = posix_spawn_file_actions_addclose(&actions, out_fd);
        if (error == 0 && err_fd != out_fd) error = posix_spawn_file_actions_addclose(&actions, err_fd);
    } else if (error == 0) {
        const char *destination = output != NULL ? (const char *)output : "/dev/null";
        int flags = output != NULL ? O_WRONLY | O_CREAT | O_EXCL : O_WRONLY;
        error = posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, destination, flags, 0600);
        // Keep helper diagnostics out of machine-readable output.
        if (error == 0) {
            error = posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
        }
    }

    if (error == 0) {
        error = posix_spawn(child, (const char *)arguments[0], &actions, attributes, (char *const *)arguments, environ);
    }
    posix_spawn_file_actions_destroy(&actions);
    return -error;
}

int runner_run_program(const unsigned char *bytes, size_t length, const unsigned char *output, size_t output_length) {
    if (output_length != 0 && !terminated(output, output_length)) {
        return -EINVAL;
    }
    const unsigned char **arguments;
    int status = command_arguments(bytes, length, &arguments);
    if (status != 0) {
        return status;
    }
    pid_t child;
    status = start_program(arguments, output_length == 0 ? NULL : output, -1, -1, -1, NULL, &child);
    free(arguments);
    return status == 0 ? wait_for_child(child, 0) : status;
}

int runner_start_worker(const unsigned char *bytes, size_t length, int in_fd, int out_fd, int err_fd) {
    // The console helper only consumes a private stream. Ordinary commands
    // only produce output. Never overwrite a descriptor before copying it.
    int discard_output = out_fd == -1 && err_fd == -1;
    if ((in_fd != -1 && (in_fd <= STDERR_FILENO || !discard_output)) ||
        (!discard_output && (out_fd <= STDERR_FILENO || err_fd <= STDERR_FILENO))) {
        return -EINVAL;
    }
    posix_spawnattr_t attributes;
    int error = posix_spawnattr_init(&attributes);
    if (error != 0) {
        return -error;
    }
    // Only the job worker has no redirects. Give it a separate session.
    // Helpers inherit that session and get distinct process groups.
    int worker = in_fd == -1 && discard_output;
    error = posix_spawnattr_setflags(&attributes, worker ? POSIX_SPAWN_SETSID : POSIX_SPAWN_SETPGROUP);
    if (error == 0 && !worker) {
        error = posix_spawnattr_setpgroup(&attributes, 0);
    }
    pid_t child;
    const unsigned char **arguments;
    int status = error != 0 ? -error : command_arguments(bytes, length, &arguments);
    if (status == 0) {
        status = start_program(arguments, NULL, in_fd, out_fd, err_fd, &attributes, &child);
        free(arguments);
    }
    posix_spawnattr_destroy(&attributes);
    return status == 0 ? child : status;
}

int runner_adopt_descendants(void) {
    // Only the short-lived job worker enables subreaping. The listener and
    // subsequent jobs never become candidates for this worker's cleanup.
    return prctl(PR_SET_CHILD_SUBREAPER, 1L, 0L, 0L, 0L) == 0 ? 0 : -errno;
}

int runner_terminate_child(int child) {
    if (child <= 1) {
        return -EINVAL;
    }
    // Pin the identity first. A numeric PID from a /proc snapshot must
    // never be used as a signal target after it has been recycled.
    int descriptor = (int)syscall(SYS_pidfd_open, child, 0U);
    if (descriptor == -1) {
        return -errno;
    }
    // waitpid with WNOHANG succeeds only for our own children. An exited
    // child is reaped here, so only an owned, live child gets a signal.
    int status = wait_for_child(child, WNOHANG);
    int result = status < 0 ? status : 0;
    if (status == 256 && syscall(SYS_pidfd_send_signal, descriptor, SIGKILL, NULL, 0U) == -1) {
        result = -errno;
    }
    close(descriptor);
    return result;
}

int runner_check_worker(int child) {
    return child > 0 ? wait_for_child(child, WNOHANG) : -EINVAL;
}

// Observe without reaping. Even after exit the child reserves the group ID
// until we have sent the last signal to any surviving group members.
static int child_exited(int child) {
    siginfo_t status = {0};
    int result;
    do {
        result = waitid(P_PID, (id_t)child, &status, WEXITED | WNOHANG | WNOWAIT);
    } while (result < 0 && errno == EINTR);
    return result < 0 ? -1 : status.si_pid != 0;
}

static int signal_and_wait(int child, int signal_number, uint32_t grace_ms) {
    if (grace_ms == 0 || kill(-child, signal_number) != 0) {
        return child_exited(child);
    }
    struct timespec started;
    if (clock_gettime(CLOCK_MONOTONIC, &started) != 0) {
        return child_exited(child);
    }
    const int64_t budget_ns = (int64_t)grace_ms * 1000000;
    for (;;) {
        int exited = child_exited(child);
        if (exited != 0) {
            return exited;
        }
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
            return 0;
        }
        int64_t elapsed_ns = (now.tv_sec - started.tv_sec) * INT64_C(1000000000)
                           + now.tv_nsec - started.tv_nsec;
        if (elapsed_ns >= budget_ns) {
            return 0;
        }
        int64_t left = budget_ns - elapsed_ns;
        struct timespec delay = {.tv_nsec = left < 100000000 ? left : 100000000};
        if (nanosleep(&delay, NULL) != 0 && errno != EINTR) {
            return 0;
        }
    }
}

// procfs lists PIDs as canonical decimal names. Parsing only those digits
// also avoids the GLIBC_2.38 dependency of strtol with recent GNU headers.
static pid_t proc_pid(const char *name) {
    if (*name == '0') return 0;
    int pid = 0;
    for (; *name; ++name) {
        int digit = *name - '0';
        if (digit < 0 || digit > 9 || pid > (INT_MAX - digit) / 10) return 0;
        pid = pid * 10 + digit;
    }
    return (pid_t)pid;
}

// The worker owns a new session. Each cleanup command can own a different
// process group inside it, so killing just the worker's group can leave a
// hung command running. Keep the leader unreaped until the sweep is over.
// It reserves the session ID, and processes outside a session cannot join it.
static void stop_session_members(pid_t leader) {
    DIR *tasks = opendir("/proc");
    if (tasks == NULL) {
        return;
    }
    // One additional pass covers children forked while the first pass ran.
    // Never keep cancellation open waiting for an empty process table.
    for (int pass = 0; pass < 2; ++pass) {
        int signaled = 0;
        struct dirent *entry;
        while ((entry = readdir(tasks)) != NULL) {
            pid_t member = proc_pid(entry->d_name);
            if (member <= 1 || member == leader || getsid(member) != leader) {
                continue;
            }
            // A member can exit while its PID is being inspected. Pin the
            // process first and then confirm membership again. Never signal
            // an unpinned numeric PID from a /proc directory entry.
            int descriptor = (int)syscall(SYS_pidfd_open, member, 0U);
            if (descriptor == -1) {
                continue;
            }
            if (getsid(member) == leader &&
                syscall(SYS_pidfd_send_signal, descriptor, SIGKILL, NULL, 0U) == 0) {
                signaled = 1;
            }
            close(descriptor);
        }
        if (!signaled) {
            break;
        }
        rewinddir(tasks);
    }
    closedir(tasks);
}

int runner_stop_worker(int child, uint32_t interrupt_ms, uint32_t terminate_ms) {
    if (child <= 1) {
        return 0;
    }
    int exited = child_exited(child);
    if (exited == 0) {
        exited = signal_and_wait(child, SIGINT, interrupt_ms);
    }
    if (exited == 0) {
        exited = signal_and_wait(child, SIGTERM, terminate_ms);
    }
    if (exited < 0) {
        return 0;
    }
    // Graceful exits leave the worker's normal process.clean decision intact.
    int forced_session = exited == 0 && getsid(child) == child;
    kill(-child, SIGKILL);
    if (forced_session) {
        stop_session_members(child);
    }
    int status = wait_for_child(child, 0);
    return forced_session && status >= 0;
}
