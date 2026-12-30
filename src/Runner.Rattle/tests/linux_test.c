// Exercise the C boundary independently of the Rattle proof assumptions.
#define _GNU_SOURCE
#include "../linux.h"

#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#ifdef RUNNER_TEST_GCOV
#include <gcov.h>
#endif
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void pause_ms(long milliseconds) {
    const struct timespec delay = {
        .tv_sec = milliseconds / 1000,
        .tv_nsec = (milliseconds % 1000) * 1000000L,
    };
    while (nanosleep(&delay, NULL) == -1 && errno == EINTR) {
    }
}

static void wait_owned_child(pid_t child, int *status) {
    pid_t waited;
    do {
        waited = waitpid(child, status, 0);
    } while (waited == -1 && errno == EINTR);
    assert(waited == child);
}

static void temp_path(const char *directory, const char *name, char *path, size_t capacity) {
    int length = snprintf(path, capacity, "%s/%s", directory, name);
    assert(length > 0 && (size_t)length < capacity);
}

static void make_temp_dir(char *path, size_t capacity) {
    assert(capacity >= 64);
    memset(path, 0, capacity);
    assert(runner_make_temp_dir((unsigned char *)path, capacity) == 0);
}

static void environment(void) {
    const unsigned char name[] = "RUNNER_FFI_TEST_VALUE";
    const unsigned char value[] = "a b=c";
    const unsigned char replacement[] = "replacement";
    const unsigned char invalid[] = "unsafe\0suffix";
    const unsigned char assignment[] = "RUNNER_FFI_TEST_VALUE=other";
    unsigned char output[sizeof replacement];

    memset(output, 0xa5, sizeof output);
    assert(runner_set_env(name, sizeof name, value, sizeof value, 1) == 0);
    assert(runner_get_env(name, sizeof name, output, 0) == sizeof value);
    assert(runner_get_env(name, sizeof name, output, sizeof value - 1) == sizeof value);
    assert(output[0] == 0xa5);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == sizeof value);
    assert(memcmp(output, value, sizeof value) == 0);
    assert(runner_get_env(NULL, 0, output, sizeof output) == 0);
    assert(runner_get_env(invalid, sizeof invalid, output, sizeof output) == 0);
    assert(runner_set_env(invalid, sizeof invalid, value, sizeof value, 1) == EINVAL);
    assert(runner_set_env(assignment, sizeof assignment, value, sizeof value, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name, invalid, sizeof invalid, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name - 1, value, sizeof value, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name, value, sizeof value - 1, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name, replacement, sizeof replacement, 0) == 0);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == sizeof value);
    assert(memcmp(output, value, sizeof value) == 0);
    assert(runner_set_env(name, sizeof name, replacement, sizeof replacement, -1) == 0);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == sizeof replacement);
    assert(memcmp(output, replacement, sizeof replacement) == 0);
    assert(runner_unset_env(invalid, sizeof invalid) == -1);
    assert(runner_unset_env(name, sizeof name) == 0);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == 0);
    assert(runner_unset_env(name, sizeof name) == 0);
}

static void temp_directories(void) {
    unsigned char buffer[64];
    struct stat metadata;

    memset(buffer, 0xa5, sizeof buffer);
    assert(runner_make_temp_dir(NULL, sizeof buffer) == EINVAL);
    assert(runner_make_temp_dir(buffer, 1) == ERANGE);
    assert(buffer[0] == 0xa5);
    assert(runner_make_temp_dir(buffer, sizeof buffer) == 0);
    assert(buffer[sizeof "/tmp/runner-rattle-XXXXXX" - 1] == '\0');
    assert(stat((const char *)buffer, &metadata) == 0 && S_ISDIR(metadata.st_mode));
    assert((metadata.st_mode & 0777) == 0700);
    assert(rmdir((const char *)buffer) == 0);
}

static int run_test_command(const unsigned char *command, size_t length, const unsigned char *log,
                            size_t log_length, uint32_t timeout, int cleanup) {
    return runner_run_argv(command, length, log, log_length, timeout, cleanup, 120, 80);
}

static void arguments(void) {
    const unsigned char args[] = "/bin/sh\0-c\0test \"$#\" = 2 && test \"$1\" = 'a b' && test -z \"$2\"\0sh\0a b\0";
    const unsigned char bad_path[] = "/dev/null\0suffix";
    const unsigned char empty[] = "";
    char scratch[] = "/tmp/runner-step-XXXXXX";
    char path[sizeof scratch + 4];
    struct stat metadata;

    assert(mkdtemp(scratch) != NULL);
    temp_path(scratch, "log", path, sizeof path);
    const unsigned char *log = (const unsigned char *)path;
    /* Use a private, nonexistent path for the failed exec checks. */
    assert(run_test_command(log, strlen(path) + 1, NULL, 0, 0, 1) == -ENOENT);
    assert(runner_run_program(log, strlen(path) + 1, NULL, 0) == -ENOENT);
    assert(run_test_command(args, sizeof args, NULL, 0, 0, 0) == 0);
    assert(runner_run_program(args, sizeof args, NULL, 0) == 0);
    assert(run_test_command(NULL, 0, NULL, 0, 0, 0) == -EINVAL);
    assert(run_test_command(empty, sizeof empty, NULL, 0, 0, 0) == -EINVAL);
    assert(run_test_command(args, sizeof args - 2, NULL, 0, 0, 0) == -EINVAL);
    assert(run_test_command(args, sizeof args, bad_path, sizeof bad_path, 0, 0) == -EINVAL);
    assert(runner_run_program(args, sizeof args - 2, NULL, 0) == -EINVAL);
    assert(runner_run_program(args, sizeof args, bad_path, sizeof bad_path) == -EINVAL);
    const unsigned char output_args[] = "/bin/sh\0-c\0printf stdout; printf stderr >&2; exit 9\0";
    assert(runner_run_program(output_args, sizeof output_args, log, strlen(path) + 1) == 9);
    assert(stat(path, &metadata) == 0 && (metadata.st_mode & 0777) == 0600);
    FILE *file = fopen(path, "r");
    assert(file != NULL && fgetc(file) == 's');
    const char expected[] = "stdout";
    rewind(file);
    char got[sizeof expected] = {0};
    assert(fread(got, 1, sizeof expected - 1, file) == sizeof expected - 1);
    assert(memcmp(got, expected, sizeof expected - 1) == 0);
    assert(fgetc(file) == EOF && fclose(file) == 0);
    assert(runner_run_program(output_args, sizeof output_args, log, strlen(path) + 1) == -EEXIST);
    assert(run_test_command(output_args, sizeof output_args, log, strlen(path) + 1, 0, 0) == -EEXIST);
    assert(unlink(path) == 0 && rmdir(scratch) == 0);
}

static int background_status(int child) {
    assert(child > 1);
    int status = 256;
    for (int attempt = 0; status == 256 && attempt < 500; ++attempt) {
        pause_ms(10);
        status = runner_check_worker(child);
    }
    assert(runner_check_worker(child) == -ECHILD);
    return status;
}

static void readiness(void) {
    assert(runner_wait_ready(-1, NULL, 0, 1) == -EINVAL);
    assert(runner_wait_ready(getpid(), NULL, 0, UINT32_MAX) == -EINVAL);
    assert(runner_wait_ready(getpid(), NULL, 1, 0) == -EINVAL);

    // An unavailable pidfd must still allow stream readiness and timeouts.
    int data[2];
    assert(pipe(data) == 0);
    assert(runner_wait_ready(INT_MAX, data, 1, 1) == 0);
    assert(write(data[1], "x", 1) == 1);
    assert(runner_wait_ready(INT_MAX, data, 1, 50) == 1);
    int streams[40];
    for (size_t i = 0; i < 39; ++i) streams[i] = -1;
    streams[39] = data[0];
    assert(runner_wait_ready(INT_MAX, streams, 40, 0) == 1);
    char c;
    assert(read(data[0], &c, 1) == 1 && c == 'x');
    assert(close(data[1]) == 0);
    assert(runner_wait_ready(INT_MAX, streams + 38, 2, 0) == 1);

    // Wait for exit, then test the ready leader without relying on a wall
    // clock threshold. A sandbox without pidfds returns a timer tick.
    int child = fork();
    assert(child >= 0);
    if (child == 0) {
        _exit(19);
    }
    siginfo_t info;
    assert(waitid(P_PID, (id_t)child, &info, WEXITED | WNOWAIT) == 0);
    int pidfd = (int)syscall(SYS_pidfd_open, child, 0U);
    int supported = pidfd >= 0;
    if (supported) {
        assert(close(pidfd) == 0);
    }
    assert(runner_wait_ready(child, NULL, 0, 50) == supported);
    assert(runner_wait_ready(child, data, 1, 0) == 1 + supported);
    if (supported) {
        assert(fcntl(pidfd, F_GETFD) == -1 && errno == EBADF);
    }
    assert(runner_check_worker(child) == 19);
    assert(close(data[0]) == 0);
}

static void background_output(void) {
    const unsigned char args[] = "/bin/sh\0-c\0printf A; printf B >&2; exit 7";
    int out[2], err[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, out) == 0);
    assert(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, err) == 0);
    int child = runner_start_worker(args, sizeof args, -1, out[1], err[1]);
    assert(child > 1);
    assert(close(out[1]) == 0 && close(err[1]) == 0);
    assert(background_status(child) == 7);
    char bytes[3];
    assert(read(out[0], bytes, sizeof bytes) == 1 && bytes[0] == 'A');
    assert(read(err[0], bytes, sizeof bytes) == 1 && bytes[0] == 'B');
    assert(read(out[0], bytes, sizeof bytes) == 0 && read(err[0], bytes, sizeof bytes) == 0);
    assert(close(out[0]) == 0 && close(err[0]) == 0);

    // Helpers can still combine both descriptors in a single log.
    FILE *file = tmpfile();
    assert(file);
    int fd = fileno(file);
    assert(background_status(runner_start_worker(args, sizeof args, -1, fd, fd)) == 7);
    rewind(file);
    assert(fgetc(file) == 'A' && fgetc(file) == 'B' && fgetc(file) == EOF);
    assert(fclose(file) == 0);
    assert(runner_start_worker(args, sizeof args, -1, fd, fd) == -EBADF);
    assert(background_status(runner_start_worker(args, sizeof args, -1, -1, -1)) == 7);
}

static void background_input(void) {
    const unsigned char args[] = "/bin/sh\0-c\0read -r line && [ \"$line\" = 'masked marker' ] && "
                                 "! read -r more && printf silent && printf silent >&2";
    int stream[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, stream) == 0);
    assert(runner_start_worker(args, sizeof args, 0, -1, -1) == -EINVAL);
    assert(runner_start_worker(args, sizeof args, -2, -1, -1) == -EINVAL);
    assert(runner_start_worker(args, sizeof args, stream[0], stream[1], stream[1]) == -EINVAL);
    int child = runner_start_worker(args, sizeof args, stream[1], -1, -1);
    assert(child > 1);
    assert(close(stream[1]) == 0);
    assert(write(stream[0], "masked marker\n", 14) == 14);
    assert(shutdown(stream[0], SHUT_WR) == 0);
    assert(background_status(child) == 0);
    char byte;
    assert(read(stream[0], &byte, 1) == 0);
    assert(close(stream[0]) == 0);
    assert(runner_start_worker(args, sizeof args, stream[1], -1, -1) == -EBADF);
}

static int read_pid_file(const char *path) {
    FILE *file = fopen(path, "r");
    if (file == NULL) {
        return -1;
    }
    long value = -1;
    int scanned = fscanf(file, "%ld", &value);
    assert(fclose(file) == 0);
    return scanned == 1 && value > 1 && value <= INT_MAX ? (int)value : -1;
}

static void reap_killed_descendant(int child) {
    int status;
    wait_owned_child((pid_t)child, &status);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
}

static int wait_for_pid_file(const char *path) {
    for (int attempt = 0; attempt < 400; ++attempt) {
        int child = read_pid_file(path);
        if (child > 1) {
            return child;
        }
        pause_ms(10);
    }
    return -1;
}

static pid_t start_stop_trigger(const char *path) {
    pid_t parent = getpid();
    pid_t trigger = fork();
    assert(trigger >= 0);
    if (trigger == 0) {
        int child = wait_for_pid_file(path);
        if (child <= 1 || getppid() != parent || kill(parent, SIGTERM) == -1) {
            _exit(1);
        }
        _exit(0);
    }
    return trigger;
}

/* Publish the descendant's own PID only after both ignored dispositions
 * are installed. A parent printing $! can race the first group signal.
 * Use a new shell because $$ in a subshell still names the outer shell. */
static const unsigned char grouped_sleep[] =
    "/bin/sh\0-c\0/bin/sh -c 'trap \"\" INT TERM; echo $$; exec /bin/sleep 30' & wait \"$!\"\0";

static void argv_lifecycle(const char *scratch) {
    char path[256];
    temp_path(scratch, "timeout.log", path, sizeof path);
    int result = run_test_command(grouped_sleep, sizeof grouped_sleep, (const unsigned char *)path,
                                 strlen(path) + 1, 1, 1);
    assert(result == 124);
    int descendant = read_pid_file(path);
    assert(descendant > 1);
    reap_killed_descendant(descendant);
    assert(unlink(path) == 0);

    temp_path(scratch, "stop.log", path, sizeof path);
    assert(runner_listen_for_stop() == 0);
    assert(runner_requested_stop() == 0);
    assert(runner_take_stop() == 0);
    pid_t trigger = start_stop_trigger(path);
    result = run_test_command(grouped_sleep, sizeof grouped_sleep, (const unsigned char *)path,
                             strlen(path) + 1, 5, 0);
    assert(result == 130);
    int status;
    wait_owned_child(trigger, &status);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    descendant = read_pid_file(path);
    assert(descendant > 1);
    reap_killed_descendant(descendant);
    assert(runner_requested_stop() == SIGTERM);
    assert(runner_take_stop() == SIGTERM);
    assert(runner_take_stop() == 0);
    assert(unlink(path) == 0);

    /* cleanup=1 leaves an already requested stop for the caller to consume. */
    const unsigned char true_args[] = "/bin/true\0";
    assert(raise(SIGINT) == 0);
    assert(run_test_command(true_args, sizeof true_args, NULL, 0, 0, 1) == 0);
    const unsigned char sleep_args[] = "/bin/sleep\0" "1";
    assert(run_test_command(sleep_args, sizeof sleep_args, NULL, 0, 0, 0) == 130);
    assert(runner_requested_stop() == SIGINT);
    assert(runner_take_stop() == SIGINT);
}

static void worker_lifecycle(const char *scratch) {
    int enabled = 0;
    assert(prctl(PR_GET_CHILD_SUBREAPER, &enabled, 0L, 0L, 0L) == 0);
    assert(enabled == 0);
    assert(runner_adopt_descendants() == 0);
    enabled = 0;
    assert(prctl(PR_GET_CHILD_SUBREAPER, &enabled, 0L, 0L, 0L) == 0 && enabled == 1);
    assert(runner_adopt_descendants() == 0);
    assert(runner_terminate_child(-1) == -EINVAL);
    assert(runner_terminate_child(0) == -EINVAL);
    assert(runner_terminate_child(1) == -EINVAL);
    assert(runner_terminate_child(getpid()) == -ECHILD);
    assert(runner_terminate_child(INT_MAX) == -ESRCH);
    runner_stop_worker(-1, 7500, 2500);
    runner_stop_worker(0, 7500, 2500);
    runner_stop_worker(1, 7500, 2500);
    assert(runner_check_worker(-1) == -EINVAL);
    assert(runner_check_worker(0) == -EINVAL);
    assert(runner_check_worker(getpid()) == -ECHILD);

    pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        alarm(5);
        for (;;) {
            pause();
        }
    }
    assert(runner_terminate_child(child) == 0);
    int status;
    wait_owned_child(child, &status);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);

    child = fork();
    assert(child >= 0);
    if (child == 0) {
        _exit(17);
    }
    siginfo_t child_info = {0};
    assert(waitid(P_PID, (id_t)child, &child_info, WEXITED | WNOWAIT) == 0);
    assert(child_info.si_pid == child);
    assert(runner_terminate_child(child) == 0);
    errno = 0;
    assert(waitpid(child, &status, WNOHANG) == -1 && errno == ECHILD);

    child = fork();
    assert(child >= 0);
    if (child == 0) {
        (void)raise(SIGTERM);
        _exit(0);
    }
    int worker_status = 256;
    for (int attempt = 0; worker_status == 256 && attempt < 100; ++attempt) {
        pause_ms(10);
        worker_status = runner_check_worker(child);
    }
    assert(worker_status == 128 + SIGTERM);

    char path[256];
    temp_path(scratch, "stopped-worker.log", path, sizeof path);
    int log_fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    assert(log_fd > STDERR_FILENO);
    int worker = runner_start_worker(grouped_sleep, sizeof grouped_sleep, -1, log_fd, log_fd);
    assert(close(log_fd) == 0);
    assert(worker > 1);
    int descendant = wait_for_pid_file(path);
    assert(descendant > 1);
    runner_stop_worker(worker, 7500, 2500);
    assert(runner_check_worker(worker) == -ECHILD);
    reap_killed_descendant(descendant);
    assert(unlink(path) == 0);

    assert(runner_start_worker(NULL, 0, -1, -1, -1) == -EINVAL);
    assert(runner_start_worker((const unsigned char *)"", 1, -1, -1, -1) == -EINVAL);
    const unsigned char short_args[] = "/bin/true";
    assert(runner_start_worker(short_args, sizeof short_args - 1, -1, -1, -1) == -EINVAL);
    assert(runner_start_worker(short_args, sizeof short_args, -1, 0, 1) == -EINVAL);
    assert(runner_start_worker(short_args, sizeof short_args, -1, -1, 3) == -EINVAL);
    assert(runner_start_worker(short_args, sizeof short_args, -1, 3, -1) == -EINVAL);
    assert(runner_start_worker(short_args, sizeof short_args, -1, -2, -2) == -EINVAL);
    temp_path(scratch, "missing-executable", path, sizeof path);
    assert(runner_start_worker((const unsigned char *)path, strlen(path) + 1, -1, -1, -1) == -ENOENT);
}

static void restart_child(const char *directory, int once, int expected_status) {
    pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        if (chdir(directory) == -1) {
            _exit(126);
        }
        runner_restart(once);
        assert(errno == ENOENT);
#ifdef RUNNER_TEST_GCOV
        // A missing listener returns here. _exit bypasses gcov's exit handler.
        __gcov_dump();
#endif
        _exit(127);
    }
    int status;
    wait_owned_child(child, &status);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == expected_status);
}

static void restart(const char *scratch) {
    char current[256];
    char bin[256];
    char listener[256];
    temp_path(scratch, ".runner-current", current, sizeof current);
    temp_path(current, "bin", bin, sizeof bin);
    temp_path(bin, "Runner.Listener", listener, sizeof listener);
    assert(mkdir(current, 0700) == 0);
    assert(mkdir(bin, 0700) == 0);
    FILE *file = fopen(listener, "w");
    assert(file != NULL);
    const char script[] =
        "#!/bin/sh\n"
        "if [ \"$#\" = 2 ] && [ \"$1\" = run ] && [ \"$2\" = --once ]; then exit 41; fi\n"
        "if [ \"$#\" = 1 ] && [ \"$1\" = run ]; then exit 42; fi\n"
        "exit 43\n";
    assert(fwrite(script, 1, sizeof script - 1, file) == sizeof script - 1);
    assert(fclose(file) == 0 && chmod(listener, 0700) == 0);
    restart_child(scratch, 1, 41);
    restart_child(scratch, 0, 42);
    assert(unlink(listener) == 0);
    restart_child(scratch, 1, 127);
    assert(rmdir(bin) == 0 && rmdir(current) == 0);
}

static int contains_bytes(const unsigned char *buffer, size_t length,
                          const unsigned char *needle, size_t needle_length) {
    if (needle_length == 0) {
        return 1;
    }
    if (needle_length > length) {
        return 0;
    }
    for (size_t index = 0; index <= length - needle_length; ++index) {
        if (memcmp(buffer + index, needle, needle_length) == 0) {
            return 1;
        }
    }
    return 0;
}

static int send_all(int descriptor, const unsigned char *bytes, size_t length) {
    size_t offset = 0;
    while (offset < length) {
        ssize_t sent = send(descriptor, bytes + offset, length - offset, MSG_NOSIGNAL);
        if (sent == -1) {
            return 0; // The bounded-response client may intentionally close early.
        }
        if (sent == 0) {
            return 0;
        }
        offset += (size_t)sent;
    }
    return 1;
}

enum { DROP_REPLY = -1, STOP_DURING_REPLY = -2, HANG = -3 };

static void serve_http_once(int listener, int status_code, const unsigned char *response,
                            size_t response_length, const unsigned char *expected_request_body,
                            size_t expected_request_body_length) {
    alarm(20);
    int client = accept(listener, NULL, NULL);
    if (client == -1) {
        _exit(31);
    }
    struct timeval send_timeout = {.tv_sec = 1, .tv_usec = 0};
    (void)setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &send_timeout, sizeof send_timeout);
    unsigned char request[8192];
    size_t request_length = 0;
    static const unsigned char header_end[] = "\r\n\r\n";
    int received_expected = 0;
    while (request_length < sizeof request && !received_expected) {
        ssize_t amount = recv(client, request + request_length, sizeof request - request_length, 0);
        if (amount <= 0) {
            break;
        }
        request_length += (size_t)amount;
        int headers_complete = contains_bytes(request, request_length, header_end, sizeof header_end - 1);
        int body_complete = expected_request_body_length == 0 ||
            contains_bytes(request, request_length, expected_request_body, expected_request_body_length);
        received_expected = headers_complete && body_complete;
    }
    if (!received_expected) {
        _exit(32);
    }
    if (status_code == DROP_REPLY) _exit(0);
    if (status_code == STOP_DURING_REPLY || status_code == HANG) {
        if (status_code == STOP_DURING_REPLY && kill(getppid(), SIGINT) < 0) _exit(34);
        for (;;) pause();
    }
    char header[160];
    int header_length = snprintf(header, sizeof header,
                                 "HTTP/1.1 %d Test\r\nContent-Length: %zu\r\nConnection: close\r\n\r\n",
                                 status_code, response_length);
    if (header_length <= 0 || (size_t)header_length >= sizeof header ||
        !send_all(client, (const unsigned char *)header, (size_t)header_length)) {
        _exit(33);
    }
    if (response != NULL) {
        (void)send_all(client, response, response_length);
    } else {
        unsigned char zeros[16384] = {0};
        size_t remaining = response_length;
        while (remaining > 0) {
            size_t chunk = remaining < sizeof zeros ? remaining : sizeof zeros;
            if (!send_all(client, zeros, chunk)) {
                break;
            }
            remaining -= chunk;
        }
    }
    (void)close(client);
    (void)close(listener);
    _exit(0);
}

static int local_listener(unsigned short *port) {
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    assert(listener >= 0);
    int flags = fcntl(listener, F_GETFD);
    assert(flags >= 0 && fcntl(listener, F_SETFD, flags | FD_CLOEXEC) == 0);
    struct sockaddr_in address = {
        .sin_family = AF_INET,
        .sin_addr.s_addr = htonl(INADDR_LOOPBACK),
        .sin_port = 0,
    };
    assert(bind(listener, (const struct sockaddr *)&address, sizeof address) == 0);
    assert(listen(listener, 1) == 0);
    socklen_t address_length = sizeof address;
    assert(getsockname(listener, (struct sockaddr *)&address, &address_length) == 0);
    *port = ntohs(address.sin_port);
    return listener;
}

static pid_t start_http_server(int status_code, const unsigned char *response,
                               size_t response_length, const unsigned char *request_body,
                               size_t request_body_length, unsigned short *port) {
    int listener = local_listener(port);
    pid_t server = fork();
    assert(server >= 0);
    if (server == 0) {
        serve_http_once(listener, status_code, response, response_length, request_body,
                        request_body_length);
    }
    assert(close(listener) == 0);
    return server;
}

static void finish_http_server(pid_t server, int must_finish) {
    int status;
    pid_t waited = 0;
    for (int attempt = 0; attempt < (must_finish ? 100 : 1) && waited == 0; ++attempt) {
        do {
            waited = waitpid(server, &status, WNOHANG);
        } while (waited == -1 && errno == EINTR);
        if (waited == 0 && must_finish) {
            pause_ms(10);
        }
    }
    assert(waited == 0 || waited == server);
    if (waited == 0) {
        assert(!must_finish);
        assert(kill(server, SIGKILL) == 0);
        wait_owned_child(server, &status);
        if (WIFSIGNALED(status)) {
            assert(WTERMSIG(status) == SIGKILL);
            return;
        }
        /* The server can finish between the WNOHANG observation and
         * delivery of SIGKILL. Even then, reject any server-side error. */
    }
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
}

static int http_exchange(int status_code, const unsigned char *response, size_t response_length,
                         const unsigned char *request_body, size_t request_body_length, int has_body,
                         size_t maximum_response_bytes, unsigned char *status_text,
                         size_t status_capacity, size_t *status_length, int *curl_exit_status) {
    unsigned short port;
    pid_t server = start_http_server(status_code, response, response_length, request_body,
                                     request_body_length, &port);
    char config[512];
    int config_length = snprintf(config, sizeof config,
                                 "url = \"http://127.0.0.1:%u/\"\n"
                                 "request = \"POST\"\n"
                                 "%s"
                                 "output = \"/proc/self/fd/4\"\n"
                                 "write-out = \"%%{http_code}\"\n"
                                 "noproxy = \"*\"\n"
                                 "max-time = 5\n",
                                 port, has_body ? "data-binary = \"@/proc/self/fd/3\"\n" : "");
    assert(config_length > 0 && (size_t)config_length < sizeof config);
    int result = runner_http_curl((const unsigned char *)config, (size_t)config_length, NULL, 0, 0, 0,
                                  maximum_response_bytes, request_body, request_body_length,
                                  has_body, status_text, status_capacity, status_length,
                                  curl_exit_status);
    finish_http_server(server, result >= 0);
    return result;
}

static void assert_response_bytes(int descriptor, const unsigned char *expected, size_t length) {
    assert(lseek(descriptor, 0, SEEK_SET) == 0);
    unsigned char buffer[128];
    size_t offset = 0;
    while (offset < length) {
        ssize_t amount = read(descriptor, buffer + offset, sizeof buffer - offset);
        assert(amount > 0);
        offset += (size_t)amount;
    }
    assert(memcmp(buffer, expected, length) == 0);
    unsigned char extra;
    assert(read(descriptor, &extra, 1) == 0);
}

static void http_inputs(void) {
    unsigned char status[8];
    memset(status, 0xa5, sizeof status);
    int code = 91;
    size_t length = 92;
    const unsigned char config[] = "silent\n";
    const unsigned char bad_body[] = {1, 2};
    assert(runner_http_curl(NULL, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, 0, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 0, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, (64U << 20) - 1, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, (65U << 20) + 1, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, (128U << 20) + 1, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 1, 1,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, bad_body, sizeof bad_body, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, -1,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            NULL, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            status, 0, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            status, sizeof status, NULL, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                            status, sizeof status, &length, NULL) == -EINVAL);
    assert(length == 92 && code == 91 && status[0] == 0xa5);
}

static void http_lifecycle(void) {
    const unsigned char payload[] = {'p', 0, 'y', 't'};
    const unsigned char reply[] = "local";
    unsigned char status[8] = {0};
    size_t status_length = 99;
    int code = 99;
    int descriptor = http_exchange(201, reply, sizeof reply - 1, payload, sizeof payload, 1,
                                   64U << 20, status, sizeof status, &status_length, &code);
    assert(descriptor >= 0 && code == 0);
    assert(status_length == 3 && memcmp(status, "201", 3) == 0);
    assert_response_bytes(descriptor, reply, sizeof reply - 1);
    runner_http_close_response(descriptor);
    errno = 0;
    assert(fcntl(descriptor, F_GETFD) == -1 && errno == EBADF);
    runner_http_close_response(-1);

    const unsigned char short_reply[] = "ok";
    memset(status, 0xa5, sizeof status);
    status_length = 99;
    code = 99;
    descriptor = http_exchange(404, short_reply, sizeof short_reply - 1, NULL, 0, 0,
                               128U << 20, status, sizeof status, &status_length, &code);
    assert(descriptor >= 0 && code == 0 && status_length == 3);
    assert(memcmp(status, "404", 3) == 0);
    assert_response_bytes(descriptor, short_reply, sizeof short_reply - 1);
    runner_http_close_response(descriptor);

    descriptor = http_exchange(204, NULL, 0, NULL, 0, 0, 65U << 20,
                               status, sizeof status, &status_length, &code);
    assert(descriptor >= 0 && code == 0 && status_length == 3);
    assert(memcmp(status, "204", 3) == 0);
    assert_response_bytes(descriptor, (const unsigned char *)"", 0);
    runner_http_close_response(descriptor);

    status_length = 99;
    code = 99;
    int result = http_exchange(200, short_reply, sizeof short_reply - 1, NULL, 0, 0,
                               64U << 20, status, 2, &status_length, &code);
    assert(result == -EIO && code == 0 && status_length == 0);

    unsigned char empty_status[8] = {0};
    status_length = 0;
    code = 0;
    const unsigned char accepted_empty_body[] = "HTTP";
    descriptor = http_exchange(200, accepted_empty_body, sizeof accepted_empty_body - 1,
                               NULL, 0, 1, 64U << 20, empty_status, sizeof empty_status,
                               &status_length, &code);
    assert(descriptor >= 0 && status_length == 3 && memcmp(empty_status, "200", 3) == 0);
    assert_response_bytes(descriptor, accepted_empty_body, sizeof accepted_empty_body - 1);
    runner_http_close_response(descriptor);

    const unsigned char invalid_config[] = "not-a-real-curl-option = 1\n";
    status_length = 77;
    code = 77;
    result = runner_http_curl(invalid_config, sizeof invalid_config - 1, NULL, 0, 0, 0, 64U << 20, NULL, 0, 0,
                              status, sizeof status, &status_length, &code);
    assert(result == -EIO && code > 0 && status_length == 0);

    status_length = 77;
    code = 77;
    result = http_exchange(200, NULL, (64U << 20) + 1, NULL, 0, 0,
                           64U << 20, status, sizeof status, &status_length, &code);
    assert(result == -EFBIG && code == 0 && status_length == 0);
}

// An invalid CLI option makes an unintended fallback visible, including
// after a failed upload. The response limit includes headers.
static void sdk_exchange(int status_code, int error, int expected_code) {
    const unsigned char payload[] = {'p', 0, 'y', 't'};
    const unsigned char reply[] = "local";
    size_t length = error == EFBIG ? (65U << 20) : sizeof reply - 1;
    unsigned short port;
    pid_t server = start_http_server(status_code, error == EFBIG ? NULL : reply,
                                     length, payload, sizeof payload, &port);
    char fields[160];
    int size = snprintf(fields, sizeof fields, "PUT%chttp://127.0.0.1:%u/upload%cContent-Type: %cX-Trace: sdk",
                         0, port, 0, 0);
    assert(size > 0 && (size_t)size < sizeof fields);
    const unsigned char invalid[] = "not-an-option\n";
    int code = 99;
    unsigned char status[4];
    size_t used = 99;
    int fd = runner_http_curl(invalid, sizeof invalid - 1, (const unsigned char *)fields, (size_t)size + 1,
                              status_code == HANG ? 1 : 5, 0, 65U << 20, payload, sizeof payload, 1,
                              status, sizeof status, &used, &code);
    finish_http_server(server, error == 0 || status_code == DROP_REPLY);
    assert(code == expected_code);
    if (error) {
        assert(fd == -error && used == 0);
    } else {
        assert(fd >= 0 && used == 3 && memcmp(status, "409", 3) == 0);
        const unsigned char expected[] = "HTTP/1.1 409 Test\r\nContent-Length: 5\r\nConnection: close\r\n\r\nlocal";
        assert_response_bytes(fd, expected, sizeof expected - 1);
        runner_http_close_response(fd);
    }
}

// Release a child only after the Busy GET reaches this socket. Only an
// idle one-job poll may disconnect. Preserve both partial replies and the
// next message on a persistent listener, even if it arrives after exit.
enum poll_reply { IDLE, FIRST_BYTE, HEADERS, AFTER_EXIT };
static void sdk_busy_poll(enum poll_reply mode) {
    int gate[2];
    assert(pipe(gate) == 0);
    pid_t worker = fork();
    assert(worker >= 0);
    if (worker == 0) {
        close(gate[1]);
        char go;
        _exit(read(gate[0], &go, 1) == 1 ? 19 : 20);
    }
    close(gate[0]);
    int pidfd = (int)syscall(SYS_pidfd_open, worker, 0U);
    if (pidfd < 0) {
        close(gate[1]);
        int status;
        wait_owned_child(worker, &status);
        return; // This host uses the original timeout.
    }
    unsigned short port;
    int listener = local_listener(&port);
    const unsigned char reply[] = "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello";
    pid_t server = fork();
    assert(server >= 0);
    if (server == 0) {
        alarm(10);
        int client = accept(listener, NULL, NULL);
        unsigned char request[1024];
        size_t used = 0;
        while (!contains_bytes(request, used, (const unsigned char *)"\r\n\r\n", 4)) {
            ssize_t count = recv(client, request + used, sizeof request - used, 0);
            if (count <= 0) _exit(41);
            used += (size_t)count;
        }
        size_t sent = mode == FIRST_BYTE ? 1 : mode == HEADERS ? sizeof reply - 6 : 0;
        if (sent && !send_all(client, reply, sent)) _exit(42);
        if (write(gate[1], "x", 1) != 1) _exit(43);
        struct pollfd wait = {.fd = pidfd, .events = POLLIN};
        if (poll(&wait, 1, 3000) != 1) _exit(44);
        if (mode != IDLE) {
            pause_ms(75);
            if (!send_all(client, reply + sent, sizeof reply - 1 - sent)) _exit(45);
        } else {
            wait.fd = client;
            if (poll(&wait, 1, 3000) != 1 || recv(client, request, sizeof request, 0) != 0) _exit(46);
        }
        _exit(0);
    }
    close(gate[1]);
    close(pidfd);
    close(listener);
    char fields[96];
    int length = snprintf(fields, sizeof fields, "GET%chttp://127.0.0.1:%u/poll", 0, port);
    assert(length > 0 && (size_t)length < sizeof fields);
    unsigned char status[3];
    size_t used;
    int code;
    const unsigned char invalid[] = "not-an-option\n";
    int fd = runner_http_curl(invalid, sizeof invalid - 1, (const unsigned char *)fields, (size_t)length + 1,
                              6, mode == AFTER_EXIT ? 0 : worker, 65U << 20, NULL, 0, 0,
                              status, sizeof status, &used, &code);
    finish_http_server(server, 1);
    assert(runner_check_worker(worker) == 19);
    if (mode != IDLE) {
        assert(fd >= 0 && code == 0 && used == 3 && memcmp(status, "200", 3) == 0);
        assert_response_bytes(fd, reply, sizeof reply - 1);
        runner_http_close_response(fd);
    } else {
        assert(fd == -EIO && code == 28 && used == 0);
    }
}

static void sdk_lifecycle(void) {
    assert(unsetenv("ACTIONS_RUNNER_RATTLE_CURL_CLI") == 0);
    struct sigaction saved[3], after;
    int signals[] = {SIGINT, SIGTERM, SIGPIPE};
    assert(signal(SIGPIPE, SIG_IGN) != SIG_ERR);
    for (size_t i = 0; i < 3; ++i) assert(sigaction(signals[i], NULL, &saved[i]) == 0);
    assert(unsetenv("CURL_CA_BUNDLE") == 0 && unsetenv("SSL_CERT_DIR") == 0 && unsetenv("SSL_CERT_FILE") == 0);
    assert(setenv("http_proxy", "http://127.0.0.1:1", 1) == 0 && unsetenv("no_proxy") == 0);
    unsigned char status[4];
    size_t used;
    int code;
    const unsigned char config[] = "silent\n";
    const unsigned char args[] = "PUT\0http://localhost/\0X-Test: a";
    assert(runner_http_curl(config, sizeof config - 1, args, sizeof args - 1, 5, 0, 65U << 20, NULL, 0, 0,
                            status, sizeof status, &used, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, args, sizeof args, 0, 0, 65U << 20, NULL, 0, 0,
                            status, sizeof status, &used, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, args, sizeof args, 5, 0, 64U << 20, NULL, 0, 0,
                            status, sizeof status, &used, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, args, sizeof args, 5, 42, 65U << 20, NULL, 0, 0,
                            status, sizeof status, &used, &code) == -EINVAL);
    sdk_busy_poll(IDLE);
    sdk_busy_poll(FIRST_BYTE);
    sdk_busy_poll(HEADERS);
    sdk_busy_poll(AFTER_EXIT);
    sdk_exchange(409, 0, 0);
    sdk_exchange(200, EFBIG, 0);
    sdk_exchange(DROP_REPLY, EIO, 52);
    sdk_exchange(HANG, EIO, 28);
    sdk_exchange(STOP_DURING_REPLY, ECANCELED, 0);
    // A pending stop must permit final reporting.
    sdk_exchange(409, 0, 0);
    assert(runner_take_stop() == SIGINT);
    for (size_t i = 0; i < 3; ++i) {
        assert(sigaction(signals[i], NULL, &after) == 0);
        assert(after.sa_handler == saved[i].sa_handler);
    }
}

int main(void) {
    char scratch[64];
    make_temp_dir(scratch, sizeof scratch);
    temp_directories();
    environment();
    arguments();
    readiness();
    background_output();
    background_input();
    worker_lifecycle(scratch);
    argv_lifecycle(scratch);
    restart(scratch);
    http_inputs();
    http_lifecycle();
    sdk_lifecycle();
    assert(rmdir(scratch) == 0);
    puts("Linux native boundary tests passed");
    return 0;
}
