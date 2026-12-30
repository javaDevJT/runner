// Copyright (c) GitHub, Inc. All rights reserved.

#define _GNU_SOURCE

#include "linux.h"

#include <curl/curl.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/tcp.h>
#include <netinet/in.h>
#include <stddef.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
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

// Use the system libcurl for individual SDK requests. The only shared state
// is its function table. Each request gets an empty connection pool, so
// neither stale authentication nor an implicit retry on a reused connection
// can cross a request boundary. Rattle owns redirects, retry and time limits.
#define RUNNER_CURL_API(X) \
    X(curl_version_info) X(curl_global_init) X(curl_easy_init) X(curl_easy_cleanup) \
    X(curl_easy_setopt) X(curl_easy_getinfo) X(curl_slist_append) X(curl_slist_free_all) \
    X(curl_multi_init) X(curl_multi_add_handle) X(curl_multi_perform) X(curl_multi_poll) \
    X(curl_multi_info_read) X(curl_multi_remove_handle) X(curl_multi_cleanup)

static struct {
#define DECLARE(name) __typeof__(&name) name;
    RUNNER_CURL_API(DECLARE)
#undef DECLARE
    const curl_version_info_data *version;
} sdk;

static void load_sdk(void) {
    // The listener and worker are single-threaded. Their first request
    // initializes libcurl before it can start an asynchronous resolver.
    // Keep the CLI path usable on hosts without this ABI. Keep a successfully
    // initialized library loaded for the life of the process, including any
    // asynchronous resolver threads.
    void *library = dlopen("libcurl.so.4", RTLD_NOW | RTLD_LOCAL);
    if (!library) return;
#define RESOLVE(name) do { \
        void *symbol = dlsym(library, #name); \
        if (!symbol) { dlclose(library); return; } \
        _Static_assert(sizeof symbol == sizeof sdk.name, "function pointer width"); \
        memcpy(&sdk.name, &symbol, sizeof symbol); \
    } while (0);
    RUNNER_CURL_API(RESOLVE)
#undef RESOLVE
    if (sdk.curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) return;
    const curl_version_info_data *version = sdk.curl_version_info(CURLVERSION_FIRST);
    // A blocking resolver could delay cancellation beyond a poll deadline.
    if (version && (version->features & CURL_VERSION_ASYNCHDNS) && (version->features & CURL_VERSION_SSL)) {
        sdk.version = version;
    }
}
#undef RUNNER_CURL_API

static int sdk_available(void) {
    // Let the command-line tool handle certificate store overrides, including
    // its precedence between curl-specific and OpenSSL variables.
    const char *force_cli = getenv("ACTIONS_RUNNER_RATTLE_CURL_CLI");
    if ((force_cli && !strcmp(force_cli, "1")) || getenv("CURL_CA_BUNDLE") ||
        getenv("SSL_CERT_FILE") || getenv("SSL_CERT_DIR")) return 0;
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    return pthread_once(&once, load_sdk) == 0 && sdk.version != NULL;
}

struct sdk_response {
    int descriptor;
    int stopping;
    int error;
    int started;
    size_t remaining;
    curl_socket_t socket;
    int watching;
    uint64_t received;
};

// A partial status line can remain inside libcurl with no callbacks and
// no reported start time. Only abandon a one-job GET if a single TCP
// socket is known and it received no data since the request began.
// Extra TLS frames, racing connections or unavailable counters simply
// leave the existing four-second poll deadline in force.
static int received_bytes(int fd, uint64_t *bytes) {
    struct tcp_info info;
    socklen_t size = sizeof info;
    if (fd < 0 || getsockopt(fd, IPPROTO_TCP, TCP_INFO, &info, &size) ||
        size < offsetof(struct tcp_info, tcpi_bytes_received) + sizeof info.tcpi_bytes_received) return 0;
    *bytes = info.tcpi_bytes_received;
    return 1;
}

static int sdk_socket(void *data, curl_socket_t socket, curlsocktype purpose) {
    struct sdk_response *response = data;
    response->socket = purpose == CURLSOCKTYPE_IPCXN && response->socket == CURL_SOCKET_BAD ? socket : -2;
    response->watching = 0;
    return CURL_SOCKOPT_OK;
}

static int sdk_before_send(void *data, char *remote, char *local, int remote_port, int local_port) {
    (void)remote;
    (void)local;
    (void)remote_port;
    (void)local_port;
    struct sdk_response *response = data;
    response->watching = received_bytes(response->socket, &response->received);
    return CURL_PREREQFUNC_OK;
}

static size_t sdk_write(char *data, size_t size, size_t count, void *user) {
    struct sdk_response *response = user;
    response->started = 1;
    if (response->error) return 0;
    if (runner_http_cancelled_since_start(response->stopping)) {
        response->error = -ECANCELED;
    } else if (size != 1 || count > response->remaining) {
        response->error = -EFBIG;
    } else {
        response->error = runner_http_write_all(response->descriptor, (unsigned char *)data, count);
    }
    if (response->error) return 0;
    response->remaining -= count;
    return count;
}

static int sdk_perform(CURL *easy, int busy_worker, struct sdk_response *response,
                       unsigned char *status_text, int *curl_exit_status) {
    CURLM *multi = sdk.curl_multi_init();
    if (!multi) return -ENOMEM;
    int result = -EIO;
    if (sdk.curl_multi_add_handle(multi, easy) != CURLM_OK) goto cleanup;
    // Only a cancellation poll can end early with its worker. Its status
    // belongs to the dispatcher. If pidfds are unavailable the ordinary
    // four-second deadline still applies.
    struct curl_waitfd worker = {.fd = -1, .events = CURL_WAIT_POLLIN};
    if (busy_worker > 1) worker.fd = (int)syscall(SYS_pidfd_open, busy_worker, 0U);
    for (;;) {
        if (runner_http_cancelled_since_start(response->stopping)) {
            result = -ECANCELED;
            break;
        }
        int running;
        if (sdk.curl_multi_perform(multi, &running) != CURLM_OK) break;
        if (response->error) {
            result = response->error;
            break;
        }
        if (running == 0) {
            int left;
            CURLMsg *msg = sdk.curl_multi_info_read(multi, &left);
            if (!msg || msg->msg != CURLMSG_DONE) break;
            if (msg->data.result != CURLE_OK) {
                *curl_exit_status = (int)msg->data.result;
                break;
            }
            long code = 0;
            if ((sdk.curl_easy_getinfo)(easy, CURLINFO_RESPONSE_CODE, &code) != CURLE_OK ||
                code < 100 || code > 999) break;
            status_text[0] = (unsigned char)('0' + code / 100);
            status_text[1] = (unsigned char)('0' + code / 10 % 10);
            status_text[2] = (unsigned char)('0' + code % 10);
            result = response->descriptor;
            break;
        }
        // Service the network first on a simultaneous wakeup. Once a
        // response starts, finish processing it even after the worker exits.
        if (worker.fd >= 0 && (worker.revents || response->started)) {
            close(worker.fd);
            worker.fd = -1;
            uint64_t received;
            if ((worker.revents & CURL_WAIT_POLLIN) && !response->started && response->watching &&
                received_bytes(response->socket, &received) && received == response->received) {
                // Follow the existing empty-poll timeout path. No retry.
                *curl_exit_status = CURLE_OPERATION_TIMEDOUT;
                break;
            }
        }
        // Observe an arriving stop even if a peer never sends a byte.
        int events;
        if (sdk.curl_multi_poll(multi, &worker, worker.fd >= 0 ? 1U : 0U, 50, &events) != CURLM_OK) break;
    }
    if (worker.fd >= 0) close(worker.fd);
    sdk.curl_multi_remove_handle(multi, easy);
cleanup:
    sdk.curl_multi_cleanup(multi);
    return result;
}

// The Rattle encoder rejects embedded NULs and supplies a terminator for
// each of method, URL and zero or more complete header lines.
static int sdk_request(const unsigned char *fields, size_t length, uint32_t timeout,
                       int busy_worker, const unsigned char *body, size_t body_length, int has_body,
                       struct sdk_response *response, unsigned char *status_text, int *curl_exit_status) {
    if (!fields || !length || fields[length-1] || !timeout || timeout > 86400 ||
        body_length > LONG_MAX) return -EINVAL;
    const char *method = (const char *)fields;
    const char *url = method + strlen(method) + 1;
    const char *end = method + length;
    if (!*method || url == end || !*url) return -EINVAL;
    if (busy_worker && (busy_worker <= 1 || strcmp(method, "GET") || has_body)) return -EINVAL;
    int tls = strncasecmp(url, "https://", 8) == 0;
    if (!tls && strncasecmp(url, "http://", 7)) return -EINVAL;

    int result = -ENOMEM;
    struct curl_slist *headers = NULL;
    CURL *easy = sdk.curl_easy_init();
    if (!easy) return -ENOMEM;
    for (const char *line = url + strlen(url) + 1; line < end; line += strlen(line) + 1) {
        struct curl_slist *next = sdk.curl_slist_append(headers, line);
        if (!next) goto cleanup;
        headers = next;
    }
    result = -EIO;
    char agent[128];
    snprintf(agent, sizeof agent, "curl/%s", sdk.version->version);
#define SET(option, value) do { \
        if ((sdk.curl_easy_setopt)(easy, option, value) != CURLE_OK) goto cleanup; \
    } while (0)
    SET(CURLOPT_URL, url);
    // The runner ignores SIGPIPE at startup. Leave all of its signal
    // dispositions intact. Async DNS is required above for timed lookups.
    SET(CURLOPT_NOSIGNAL, 1L);
    SET(CURLOPT_CUSTOMREQUEST, method);
    SET(CURLOPT_USERAGENT, agent);
    SET(CURLOPT_NOPROXY, tls ? "localhost,127.0.0.1,::1" : "*");
    SET(CURLOPT_HEADER, 1L);
    SET(CURLOPT_SUPPRESS_CONNECT_HEADERS, 1L);
    SET(CURLOPT_HTTPHEADER, headers);
    SET(CURLOPT_TIMEOUT, (long)timeout);
    SET(CURLOPT_CONNECTTIMEOUT, timeout < 30 ? (long)timeout : 30L);
    SET(CURLOPT_WRITEFUNCTION, sdk_write);
    SET(CURLOPT_WRITEDATA, response);
    if (busy_worker && sdk.version->version_num >= 0x075000) {
        response->socket = CURL_SOCKET_BAD;
        SET(CURLOPT_SOCKOPTFUNCTION, sdk_socket);
        SET(CURLOPT_SOCKOPTDATA, response);
        SET(CURLOPT_PREREQFUNCTION, sdk_before_send);
        SET(CURLOPT_PREREQDATA, response);
    }
    if (has_body) {
        SET(CURLOPT_POSTFIELDSIZE, (long)body_length);
        SET(CURLOPT_POSTFIELDS, body_length ? (const char *)body : "");
    }
#undef SET

    result = runner_http_create_memfd("rattle-http-response");
    if (result < 0) goto cleanup;
    response->descriptor = result;
    result = sdk_perform(easy, busy_worker, response, status_text, curl_exit_status);
    if (result < 0) close(response->descriptor);
cleanup:
    sdk.curl_easy_cleanup(easy);
    sdk.curl_slist_free_all(headers);
    return result;
}

int runner_http_curl(
    const unsigned char *config,
    size_t config_length,
    const unsigned char *sdk_fields,
    size_t sdk_length,
    uint32_t timeout_seconds,
    int busy_worker,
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
    int stop_requested_at_start = runner_requested_stop() != 0;
    if (sdk_length != 0 && sdk_available()) {
        if (status_capacity < 3 || maximum_response_bytes != RUNNER_HTTP_ARCHIVE_RESPONSE_BYTES) return -EINVAL;
        struct sdk_response response = {.stopping = stop_requested_at_start, .remaining = maximum_response_bytes};
        int fd = sdk_request(sdk_fields, sdk_length, timeout_seconds, busy_worker, body, body_length, has_body,
                             &response, status_text, curl_exit_status);
        if (fd >= 0) *status_length = 3;
        // Never repeat a failed or ambiguous exchange through the CLI.
        return fd;
    }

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
