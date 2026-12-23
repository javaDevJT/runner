// Copyright (c) GitHub, Inc. All rights reserved.

#define _GNU_SOURCE

#include "linux.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;

#ifndef MFD_CLOEXEC
#define MFD_CLOEXEC 0x0001U
#endif

#define RUNNER_HTTP_DEFAULT_RESPONSE_BYTES (64U * 1024U * 1024U)
#define RUNNER_HTTP_ARCHIVE_RESPONSE_BYTES (65U * 1024U * 1024U)
#define RUNNER_HTTP_MAX_RESPONSE_BYTES (128U * 1024U * 1024U)

static int runner_http_create_memfd(const char *name) {
    int descriptor = memfd_create(name, MFD_CLOEXEC);
    return descriptor == -1 ? -(errno != 0 ? errno : EIO) : descriptor;
}

static int runner_http_write_all(int descriptor, const unsigned char *data, size_t length) {
    size_t offset = 0;
    while (offset < length) {
        size_t remaining = length - offset;
        size_t chunk = remaining > 1024U * 1024U ? 1024U * 1024U : remaining;
        ssize_t written = write(descriptor, data + offset, chunk);
        if (written == -1) {
            if (errno == EINTR) {
                continue;
            }
            return -(errno != 0 ? errno : EIO);
        }
        if (written == 0) {
            return -EIO;
        }
        offset += (size_t)written;
    }
    return 0;
}

static int runner_http_duplicate_for_child(int descriptor) {
    int duplicate = fcntl(descriptor, F_DUPFD_CLOEXEC, 10);
    return duplicate == -1 ? -(errno != 0 ? errno : EIO) : duplicate;
}

static void runner_http_close(int *descriptor) {
    if (*descriptor >= 0) {
        close(*descriptor);
        *descriptor = -1;
    }
}

static int runner_http_wait(pid_t child, int *status) {
    pid_t waited;
    do {
        waited = waitpid(child, status, 0);
    } while (waited == -1 && errno == EINTR);
    return waited == -1 ? -(errno != 0 ? errno : EIO) : 0;
}

static int runner_http_cancelled_since_start(int stop_requested_at_start) {
    return !stop_requested_at_start && runner_requested_stop() != 0;
}

static int runner_http_read_response(
    int descriptor,
    int destination,
    size_t maximum_length,
    int stop_requested_at_start) {
    size_t length = 0;
    unsigned char chunk[16384];

    for (;;) {
        if (runner_http_cancelled_since_start(stop_requested_at_start)) {
            return -ECANCELED;
        }
        ssize_t amount = read(descriptor, chunk, sizeof chunk);
        if (amount == -1) {
            if (errno == EINTR) {
                if (runner_http_cancelled_since_start(stop_requested_at_start)) {
                    return -ECANCELED;
                }
                continue;
            }
            return -(errno != 0 ? errno : EIO);
        }
        if (amount == 0) {
            break;
        }

        size_t count = (size_t)amount;
        if (count > maximum_length - length) {
            return -EFBIG;
        }
        int error = runner_http_write_all(destination, chunk, count);
        if (error != 0) {
            return error;
        }
        length += count;
    }
    return 0;
}

static int runner_http_read_status(
    int descriptor,
    unsigned char *status_text,
    size_t status_capacity,
    size_t *status_length,
    int stop_requested_at_start) {
    size_t length = 0;
    unsigned char chunk[16];
    for (;;) {
        if (runner_http_cancelled_since_start(stop_requested_at_start)) {
            return -ECANCELED;
        }
        ssize_t amount = read(descriptor, chunk, sizeof chunk);
        if (amount == -1) {
            if (errno == EINTR) {
                if (runner_http_cancelled_since_start(stop_requested_at_start)) {
                    return -ECANCELED;
                }
                continue;
            }
            return -(errno != 0 ? errno : EIO);
        }
        if (amount == 0) {
            break;
        }
        size_t count = (size_t)amount;
        if (count > status_capacity - length) {
            return -EIO;
        }
        memcpy(status_text + length, chunk, count);
        length += count;
    }
    *status_length = length;
    return 0;
}

int runner_http_curl(
    const unsigned char *config,
    size_t config_length,
    size_t maximum_response_bytes,
    const unsigned char *body,
    size_t body_length,
    int has_body,
    unsigned char *status_text,
    size_t status_capacity,
    size_t *status_length,
    int *curl_exit_status) {
    if (config == NULL || config_length == 0 ||
        (maximum_response_bytes != RUNNER_HTTP_DEFAULT_RESPONSE_BYTES &&
         maximum_response_bytes != RUNNER_HTTP_ARCHIVE_RESPONSE_BYTES &&
         maximum_response_bytes != RUNNER_HTTP_MAX_RESPONSE_BYTES) ||
        (body_length != 0 && body == NULL) || (has_body != 0 && has_body != 1) ||
        (has_body == 0 && body_length != 0) ||
        status_text == NULL || status_capacity == 0 || status_length == NULL || curl_exit_status == NULL) {
        return -EINVAL;
    }
    *status_length = 0;
    *curl_exit_status = 0;

    int config_fd = -1;
    int body_fd = -1;
    int response_pipe[2] = {-1, -1};
    int status_pipe[2] = {-1, -1};
    int config_child_fd = -1;
    int body_child_fd = -1;
    int response_child_fd = -1;
    int status_child_fd = -1;
    posix_spawn_file_actions_t actions;
    int actions_initialized = 0;
    pid_t child = -1;
    int child_running = 0;
    int child_status = 0;
    int response_fd = -1;
    int result;
    int stop_requested_at_start = runner_requested_stop() != 0;

    config_fd = runner_http_create_memfd("rattle-http-config");
    if (config_fd < 0) {
        result = config_fd;
        config_fd = -1;
        goto cleanup;
    }
    result = runner_http_write_all(config_fd, config, config_length);
    if (result != 0) {
        goto cleanup;
    }
    if (lseek(config_fd, 0, SEEK_SET) == (off_t)-1) {
        result = -(errno != 0 ? errno : EIO);
        goto cleanup;
    }

    if (has_body != 0) {
        body_fd = runner_http_create_memfd("rattle-http-body");
        if (body_fd < 0) {
            result = body_fd;
            body_fd = -1;
            goto cleanup;
        }
        result = runner_http_write_all(body_fd, body, body_length);
        if (result != 0) {
            goto cleanup;
        }
        if (lseek(body_fd, 0, SEEK_SET) == (off_t)-1) {
            result = -(errno != 0 ? errno : EIO);
            goto cleanup;
        }
    }

    if (pipe2(response_pipe, O_CLOEXEC) == -1 || pipe2(status_pipe, O_CLOEXEC) == -1) {
        result = -(errno != 0 ? errno : EIO);
        goto cleanup;
    }

    config_child_fd = runner_http_duplicate_for_child(config_fd);
    if (config_child_fd < 0) {
        result = config_child_fd;
        config_child_fd = -1;
        goto cleanup;
    }
    if (has_body != 0) {
        body_child_fd = runner_http_duplicate_for_child(body_fd);
        if (body_child_fd < 0) {
            result = body_child_fd;
            body_child_fd = -1;
            goto cleanup;
        }
    }
    response_child_fd = runner_http_duplicate_for_child(response_pipe[1]);
    if (response_child_fd < 0) {
        result = response_child_fd;
        response_child_fd = -1;
        goto cleanup;
    }
    status_child_fd = runner_http_duplicate_for_child(status_pipe[1]);
    if (status_child_fd < 0) {
        result = status_child_fd;
        status_child_fd = -1;
        goto cleanup;
    }

    int spawn_error = posix_spawn_file_actions_init(&actions);
    if (spawn_error != 0) {
        result = -spawn_error;
        goto cleanup;
    }
    actions_initialized = 1;
    spawn_error = posix_spawn_file_actions_adddup2(&actions, config_child_fd, STDIN_FILENO);
    if (spawn_error == 0) {
        spawn_error = posix_spawn_file_actions_adddup2(&actions, status_child_fd, STDOUT_FILENO);
    }
    if (spawn_error == 0) {
        spawn_error = posix_spawn_file_actions_adddup2(&actions, response_child_fd, 4);
    }
    if (spawn_error == 0 && has_body != 0) {
        spawn_error = posix_spawn_file_actions_adddup2(&actions, body_child_fd, 3);
    }
    if (spawn_error == 0) {
        spawn_error = posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
    }
    if (spawn_error != 0) {
        result = -spawn_error;
        goto cleanup;
    }

    char *arguments[] = {"curl", "--disable", "--silent", "--config", "-", NULL};
    spawn_error = posix_spawnp(&child, "curl", &actions, NULL, arguments, environ);
    if (spawn_error != 0) {
        result = -spawn_error;
        goto cleanup;
    }
    child_running = 1;

    runner_http_close(&config_fd);
    runner_http_close(&body_fd);
    runner_http_close(&response_pipe[1]);
    runner_http_close(&status_pipe[1]);
    runner_http_close(&config_child_fd);
    runner_http_close(&body_child_fd);
    runner_http_close(&response_child_fd);
    runner_http_close(&status_child_fd);

    // Bound the response as it arrives. Only a descriptor crosses the ABI.
    response_fd = runner_http_create_memfd("rattle-http-response");
    if (response_fd < 0) {
        result = response_fd;
        goto cleanup;
    }
    result = runner_http_read_response(
        response_pipe[0],
        response_fd,
        maximum_response_bytes,
        stop_requested_at_start);
    runner_http_close(&response_pipe[0]);
    if (result != 0) {
        (void)kill(child, SIGKILL);
        (void)runner_http_wait(child, &child_status);
        child_running = 0;
        goto cleanup;
    }

    result = runner_http_wait(child, &child_status);
    child_running = 0;
    if (result != 0) {
        goto cleanup;
    }
    if (!WIFEXITED(child_status)) {
        *curl_exit_status = WIFSIGNALED(child_status) ? 128 + WTERMSIG(child_status) : 1;
        result = -EIO;
        goto cleanup;
    }
    if (WEXITSTATUS(child_status) != 0) {
        *curl_exit_status = WEXITSTATUS(child_status);
        result = -EIO;
        goto cleanup;
    }

    result = runner_http_read_status(
        status_pipe[0],
        status_text,
        status_capacity,
        status_length,
        stop_requested_at_start);
    runner_http_close(&status_pipe[0]);
    if (result != 0) {
        goto cleanup;
    }

    result = response_fd;
    response_fd = -1;

cleanup:
    if (child_running) {
        (void)kill(child, SIGKILL);
        (void)runner_http_wait(child, &child_status);
    }
    if (actions_initialized) {
        (void)posix_spawn_file_actions_destroy(&actions);
    }
    runner_http_close(&config_fd);
    runner_http_close(&body_fd);
    runner_http_close(&response_pipe[0]);
    runner_http_close(&response_pipe[1]);
    runner_http_close(&status_pipe[0]);
    runner_http_close(&status_pipe[1]);
    runner_http_close(&config_child_fd);
    runner_http_close(&body_child_fd);
    runner_http_close(&response_child_fd);
    runner_http_close(&status_child_fd);
    runner_http_close(&response_fd);
    return result;
}

void runner_http_close_response(int descriptor) {
    runner_http_close(&descriptor);
}
