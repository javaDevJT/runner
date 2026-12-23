// Copyright (c) GitHub, Inc. All rights reserved.

#define _GNU_SOURCE

#include "linux.h"

#include <errno.h>
#include <fcntl.h>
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

static void receive_stop(int signal_number) {
    requested_stop = signal_number;
}

int runner_listen_for_stop(void) {
    struct sigaction action = {.sa_handler = receive_stop};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTERM, &action, NULL) == -1 || sigaction(SIGINT, &action, NULL) == -1) {
        return -errno;
    }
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

static int wait_for_step(pid_t child, uint32_t timeout_seconds, int cancel_on_stop) {
    struct timespec started;
    clock_gettime(CLOCK_MONOTONIC, &started);
    for (;;) {
        int status = wait_for_child(child, WNOHANG);
        if (status != 256) {
            return status;
        }
        struct timespec now;
        clock_gettime(CLOCK_MONOTONIC, &now);
        int expired = timeout_seconds != 0 &&
            (now.tv_sec - started.tv_sec > timeout_seconds ||
             (now.tv_sec - started.tv_sec == timeout_seconds && now.tv_nsec >= started.tv_nsec));
        int interrupted = cancel_on_stop && requested_stop != 0;
        if (interrupted || expired) {
            kill(-child, SIGINT);
            struct timespec grace = {.tv_nsec = 500000000};
            nanosleep(&grace, NULL);
            kill(-child, SIGKILL);
            wait_for_child(child, 0);
            return interrupted ? 130 : 124;
        }
        struct timespec pause = {.tv_nsec = 50000000};
        nanosleep(&pause, NULL);
    }
}

static int run_argv(const unsigned char *const *arguments, const unsigned char *log, uint32_t timeout_seconds,
                    int cancel_on_stop) {
    if (arguments == NULL || arguments[0] == NULL) {
        return -EINVAL;
    }

    pid_t child;
    char *const *command = (char *const *)arguments;
    if (log == NULL && timeout_seconds == 0) {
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
    return error == 0 ? wait_for_step(child, timeout_seconds, cancel_on_stop) : -error;
}

int runner_run_argv(const unsigned char *bytes, size_t length, const unsigned char *log,
                    size_t log_length, uint32_t timeout_seconds, int cleanup) {
    if (log_length != 0 && !terminated(log, log_length)) {
        return -EINVAL;
    }
    const unsigned char **arguments;
    int result = command_arguments(bytes, length, &arguments);
    if (result != 0) {
        return result;
    }
    result = run_argv(arguments, log_length == 0 ? NULL : log, timeout_seconds, !cleanup);
    free(arguments);
    return result;
}

static int start_program(const unsigned char *const *arguments, const unsigned char *output,
                         int out_fd, int err_fd, const posix_spawnattr_t *attributes, pid_t *child) {
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (error != 0) {
        return -error;
    }
    error = posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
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
    status = start_program(arguments, output_length == 0 ? NULL : output, -1, -1, NULL, &child);
    free(arguments);
    return status == 0 ? wait_for_child(child, 0) : status;
}

int runner_start_worker(const unsigned char *bytes, size_t length, int out_fd, int err_fd) {
    if (!(out_fd == -1 && err_fd == -1) && (out_fd <= STDERR_FILENO || err_fd <= STDERR_FILENO)) {
        return -EINVAL;
    }
    posix_spawnattr_t attributes;
    int error = posix_spawnattr_init(&attributes);
    if (error != 0) {
        return -error;
    }
    error = posix_spawnattr_setflags(&attributes, POSIX_SPAWN_SETPGROUP);
    if (error == 0) {
        error = posix_spawnattr_setpgroup(&attributes, 0);
    }
    pid_t child;
    const unsigned char **arguments;
    int status = error != 0 ? -error : command_arguments(bytes, length, &arguments);
    if (status == 0) {
        status = start_program(arguments, NULL, out_fd, err_fd, &attributes, &child);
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

void runner_stop_worker(int child) {
    if (child <= 1) {
        return;
    }
    const int stop_signals[] = {SIGINT, SIGTERM};
    for (size_t step = 0; step < sizeof stop_signals / sizeof stop_signals[0]; step++) {
        kill(-child, stop_signals[step]);
        int attempts = step == 0 ? 60 : 20;
        for (int attempt = 0; attempt < attempts; attempt++) {
            siginfo_t status = {0};
            if (waitid(P_PID, (id_t)child, &status, WEXITED | WNOHANG | WNOWAIT) == 0 && status.si_pid != 0) {
                // Keep the group ID reserved until we have signaled the remaining descendants.
                kill(-child, SIGKILL);
                wait_for_child(child, 0);
                return;
            }
            struct timespec pause = {.tv_nsec = 100000000};
            nanosleep(&pause, NULL);
        }
    }
    kill(-child, SIGKILL);
    wait_for_child(child, 0);
}
