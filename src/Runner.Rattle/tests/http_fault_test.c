// Copyright (c) GitHub, Inc. All rights reserved.

// Drive the real pipes, memfds and spawn path against a local curl stand-in.
// Interrupt individual calls at the ABI boundary without racing a timer.
#define _GNU_SOURCE

#include "../linux.h"

#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

__typeof__(read) __real_read, __wrap_read;
__typeof__(write) __real_write, __wrap_write;
__typeof__(lseek) __real_lseek, __wrap_lseek;
__typeof__(memfd_create) __real_memfd_create, __wrap_memfd_create;
__typeof__(posix_spawn_file_actions_init) __real_posix_spawn_file_actions_init, __wrap_posix_spawn_file_actions_init;
__typeof__(posix_spawn_file_actions_adddup2) __real_posix_spawn_file_actions_adddup2, __wrap_posix_spawn_file_actions_adddup2;

enum fault {
    NONE, SPAWN_INIT, SPAWN_REDIRECT, NO_RESPONSE_FILE, CANCEL_BEFORE_READ, SEEK_CONFIG, SEEK_BODY,
    WRITE_CONFIG, WRITE_BODY, WRITE_RESPONSE, ZERO_WRITE, INTERRUPT_WRITE,
    READ_RESPONSE, READ_STATUS, INTERRUPT_READ, INTERRUPT_STATUS,
    CANCEL_RESPONSE, CANCEL_STATUS, CANCEL_BEFORE_STATUS
};
static enum fault pending;
static int files, status_phase;
static int library_attempts;

void *__wrap_dlopen(const char *name, int flags);
void *__wrap_dlopen(const char *name, int flags) {
    (void)flags;
    assert(strcmp(name, "libcurl.so.4") == 0);
    library_attempts++;
    return NULL;
}

static int take(enum fault fault) {
    if (pending != fault) {
        return 0;
    }
    pending = NONE;
    return 1;
}

int __wrap_posix_spawn_file_actions_init(posix_spawn_file_actions_t *actions) {
    return take(SPAWN_INIT) ? ENOMEM : __real_posix_spawn_file_actions_init(actions);
}

int __wrap_posix_spawn_file_actions_adddup2(posix_spawn_file_actions_t *actions, int source, int target) {
    if (target == STDOUT_FILENO && take(SPAWN_REDIRECT)) {
        return EBADF;
    }
    return __real_posix_spawn_file_actions_adddup2(actions, source, target);
}

int __wrap_memfd_create(const char *name, unsigned flags) {
    if (++files == 3) {
        if (take(NO_RESPONSE_FILE)) {
            errno = ENOMEM;
            return -1;
        }
        if (take(CANCEL_BEFORE_READ)) {
            assert(raise(SIGINT) == 0);
        }
    }
    return __real_memfd_create(name, flags);
}

off_t __wrap_lseek(int fd, off_t offset, int whence) {
    if (take(files == 1 ? SEEK_CONFIG : SEEK_BODY)) {
        errno = ESPIPE;
        return -1;
    }
    return __real_lseek(fd, offset, whence);
}

ssize_t __wrap_write(int fd, const void *bytes, size_t size) {
    if (take(files == 1 ? WRITE_CONFIG : files == 2 ? WRITE_BODY : WRITE_RESPONSE)) {
        errno = ENOSPC;
        return -1;
    }
    if (take(ZERO_WRITE)) {
        return 0;
    }
    if (take(INTERRUPT_WRITE)) {
        errno = EINTR;
        return -1;
    }
    // Force partial writes on every successful exchange.
    return __real_write(fd, bytes, size > 2 ? 2 : size);
}

ssize_t __wrap_read(int fd, void *bytes, size_t size) {
    if (take(status_phase ? READ_STATUS : READ_RESPONSE)) {
        errno = EIO;
        return -1;
    }
    if (take(status_phase ? CANCEL_STATUS : CANCEL_RESPONSE)) {
        assert(raise(SIGINT) == 0);
        errno = EINTR;
        return -1;
    }
    if (take(status_phase ? INTERRUPT_STATUS : INTERRUPT_READ)) {
        errno = EINTR;
        return -1;
    }
    ssize_t n = __real_read(fd, bytes, size > 2 ? 2 : size);
    if (n == 0 && !status_phase) {
        status_phase = 1;
        if (take(CANCEL_BEFORE_STATUS)) {
            assert(raise(SIGINT) == 0);
        }
    }
    return n;
}

static int descriptors(void) {
    DIR *dir = opendir("/proc/self/fd");
    assert(dir != NULL);
    int count = 0;
    errno = 0;
    while (readdir(dir) != NULL) {
        ++count;
    }
    assert(errno == 0 && closedir(dir) == 0);
    return count;
}

static void request(enum fault fault, int error, int code) {
    static const unsigned char config[] = "config\n", body[] = "body\n";
    unsigned char status[4] = {0};
    int exit_code = -1;
    size_t length = 99;
    files = status_phase = 0;
    pending = fault;
    int fd = runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, body, sizeof body - 1, 1,
                              status, sizeof status, &length, &exit_code);
    assert(pending == NONE && exit_code == code);
    if (error) {
        assert(fd == -error && length == 0);
    } else {
        unsigned char reply[6] = {0};
        assert(fd >= 0 && length == 3 && memcmp(status, "202", 3) == 0);
        assert(pread(fd, reply, sizeof reply, 0) == 5 && memcmp(reply, "reply", 5) == 0);
        runner_http_close_response(fd);
    }
    assert(waitpid(-1, NULL, WNOHANG) == -1 && errno == ECHILD);
}

static void exhaust_descriptors(void) {
    // Fill the low fd holes first. The four child duplicates start at fd 10.
    int reserved[11], free_slots[10], n = 0;
    do {
        reserved[n] = open("/dev/null", O_RDONLY | O_CLOEXEC);
        assert(reserved[n] >= 0);
        ++n;
    } while (reserved[n - 1] < 10);
    // Inherited descriptors can leave gaps even after fd 10.
    for (int i = 0; i < 10; ++i) {
        free_slots[i] = open("/dev/null", O_RDONLY | O_CLOEXEC);
        assert(free_slots[i] >= 0);
    }
    for (int i = 0; i < 10; ++i) {
        assert(close(free_slots[i]) == 0);
    }
    struct rlimit original;
    assert(getrlimit(RLIMIT_NOFILE, &original) == 0);
    int before = descriptors();
    // Two input files, two pipes, then four duplicates. Each failure must
    // release the entire prefix before the next request is attempted.
    for (int free_fds = 0; free_fds < 10; ++free_fds) {
        struct rlimit limit = original;
        limit.rlim_cur = (rlim_t)free_slots[free_fds];
        assert(setrlimit(RLIMIT_NOFILE, &limit) == 0);
        request(NONE, EMFILE, 0);
        assert(setrlimit(RLIMIT_NOFILE, &original) == 0);
        assert(descriptors() == before);
    }
    while (n) {
        assert(close(reserved[--n]) == 0);
    }
}

static void sdk_fallback(void) {
    static const unsigned char config[] = "config\n", body[] = "body\n";
    static const unsigned char args[] = "PUT\0http://localhost/";
    unsigned char status[4];
    size_t length;
    int code;
    int fd = runner_http_curl(config, sizeof config - 1, args, sizeof args, 5, 0, 65U << 20,
                              body, sizeof body - 1, 1, status, sizeof status, &length, &code);
    assert(fd >= 0 && length == 3 && !memcmp(status, "202", 3) && code == 0);
    runner_http_close_response(fd);
}

int main(int argc, char **argv) {
    assert(argc == 3 && runner_listen_for_stop() == 0);
    alarm(45);
    int before = descriptors();
    assert(setenv("PATH", argv[1], 1) == 0);
    assert(unsetenv("SSL_CERT_DIR") == 0 && unsetenv("SSL_CERT_FILE") == 0);
    assert(setenv("CURL_CA_BUNDLE", "/custom/ca", 1) == 0);
    sdk_fallback();
    assert(library_attempts == 0);
    assert(unsetenv("CURL_CA_BUNDLE") == 0);
    assert(setenv("ACTIONS_RUNNER_RATTLE_CURL_CLI", "1", 1) == 0);
    sdk_fallback();
    assert(library_attempts == 0);
    assert(unsetenv("ACTIONS_RUNNER_RATTLE_CURL_CLI") == 0);
    sdk_fallback();
    sdk_fallback();
    assert(library_attempts == 1 && descriptors() == before);
    exhaust_descriptors();
    assert(setenv("PATH", argv[2], 1) == 0);
    request(NONE, ENOENT, 0);
    assert(setenv("PATH", argv[1], 1) == 0);
    assert(setenv("CURL_STOP", "1", 1) == 0);
    request(NONE, EIO, 128 + SIGKILL);
    assert(unsetenv("CURL_STOP") == 0);
    // With automatic child reaping a successful transfer still lacks an
    // exit status. Never hand a response descriptor to the caller in this case.
    assert(signal(SIGCHLD, SIG_IGN) != SIG_ERR);
    request(NONE, ECHILD, 0);
    assert(signal(SIGCHLD, SIG_DFL) != SIG_ERR);
    const struct { enum fault fault; int error; } cases[] = {
        {SPAWN_INIT, ENOMEM}, {SPAWN_REDIRECT, EBADF},
        {NO_RESPONSE_FILE, ENOMEM}, {SEEK_CONFIG, ESPIPE}, {SEEK_BODY, ESPIPE},
        {WRITE_CONFIG, ENOSPC}, {WRITE_BODY, ENOSPC}, {WRITE_RESPONSE, ENOSPC},
        {ZERO_WRITE, EIO}, {INTERRUPT_WRITE, 0}, {READ_RESPONSE, EIO}, {READ_STATUS, EIO},
        {INTERRUPT_READ, 0}, {INTERRUPT_STATUS, 0}, {CANCEL_BEFORE_READ, ECANCELED},
        {CANCEL_RESPONSE, ECANCELED}, {CANCEL_BEFORE_STATUS, ECANCELED}, {CANCEL_STATUS, ECANCELED}
    };
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        request(cases[i].fault, cases[i].error, 0);
        assert(descriptors() == before);
        // A stop already pending at entry must allow the final reporting request.
        request(NONE, 0, 0);
        assert(runner_take_stop() == (cases[i].error == ECANCELED ? SIGINT : 0));
        assert(descriptors() == before);
    }
    return 0;
}
