// Exercise the C boundary independently of the Rattle proof assumptions.
#define _POSIX_C_SOURCE 200809L
#include "../linux.h"

#include <assert.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void environment(void) {
    const unsigned char name[] = "RUNNER_FFI_TEST_VALUE";
    const unsigned char value[] = "a b=c";
    const unsigned char invalid[] = "unsafe\0suffix";
    unsigned char output[sizeof value] = {0xa5};

    assert(runner_set_env(name, sizeof name, value, sizeof value, 1) == 0);
    assert(runner_get_env(name, sizeof name, output, 0) == sizeof value);
    assert(runner_get_env(name, sizeof name, output, sizeof output - 1) == sizeof value);
    assert(output[0] == 0xa5);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == sizeof value);
    assert(memcmp(output, value, sizeof output) == 0);
    assert(runner_set_env(invalid, sizeof invalid, value, sizeof value, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name, invalid, sizeof invalid, 1) == EINVAL);
    assert(runner_set_env(name, sizeof name - 1, value, sizeof value, 1) == EINVAL);
    assert(runner_unset_env(name, sizeof name) == 0);
    assert(runner_get_env(name, sizeof name, output, sizeof output) == 0);
}

static void arguments(void) {
    const unsigned char args[] = "/bin/sh\0-c\0test \"$#\" = 2 && test \"$1\" = 'a b' && test -z \"$2\"\0sh\0a b\0";
    const unsigned char bad_path[] = "/dev/null\0suffix";
    assert(runner_run_argv(args, sizeof args, NULL, 0, 0, 0) == 0);
    assert(runner_run_program(args, sizeof args, NULL, 0) == 0);
    assert(runner_run_argv(args, sizeof args - 2, NULL, 0, 0, 0) == -EINVAL);
    assert(runner_run_program(args, sizeof args, bad_path, sizeof bad_path) == -EINVAL);
    assert(runner_start_worker(NULL, 0, NULL, 0) == -EINVAL);
    assert(runner_start_worker((const unsigned char *)"", 1, NULL, 0) == -EINVAL);
    assert(runner_start_worker(args, sizeof args, bad_path, sizeof bad_path) == -EINVAL);
    assert(runner_check_worker(-1) == -EINVAL);
}

static void background_output(void) {
    const unsigned char args[] = "/bin/sh\0-c\0printf A; printf B >&2; exit 7";
    char scratch[] = "/tmp/runner-step-XXXXXX";
    assert(mkdtemp(scratch) != NULL);
    char path[sizeof scratch + 4];
    snprintf(path, sizeof path, "%s/log", scratch);
    const unsigned char *log = (const unsigned char *)path;
    int child = runner_start_worker(args, sizeof args, log, strlen(path) + 1);
    assert(child > 1);
    int status = 256;
    for (int attempt = 0; status == 256 && attempt < 500; ++attempt) {
        const struct timespec delay = {.tv_nsec = 10000000};
        nanosleep(&delay, NULL);
        status = runner_check_worker(child);
    }
    assert(status == 7);
    /* A second invocation must not clobber an existing step log. */
    assert(runner_start_worker(args, sizeof args, log, strlen(path) + 1) == -EEXIST);
    FILE *file = fopen(path, "r");
    assert(file && fgetc(file) == 'A' && fgetc(file) == 'B' && fgetc(file) == EOF);
    assert(fclose(file) == 0 && unlink(path) == 0 && rmdir(scratch) == 0);
}

static void descendant_cleanup(void) {
    assert(runner_adopt_descendants() == 0);
    assert(runner_terminate_child(-1) == -EINVAL);
    assert(runner_terminate_child(0) == -EINVAL);
    assert(runner_terminate_child(1) == -EINVAL);
    assert(runner_terminate_child(getpid()) == -ECHILD);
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
    assert(waitpid(child, &status, 0) == child);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
}

static void http_inputs(void) {
    unsigned char status[4] = {0};
    int code = 0;
    size_t length = 0;
    const unsigned char config[] = "silent\n";
    assert(runner_http_curl(config, sizeof config - 1, 0, NULL, 0, 0,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, 64U << 20, NULL, 1, 1,
                            status, sizeof status, &length, &code) == -EINVAL);
    assert(runner_http_curl(config, sizeof config - 1, 128U << 20, NULL, 0, 0,
                            status, 0, &length, &code) == -EINVAL);
}

int main(void) {
    unsigned char temp[64] = {0};
    assert(runner_make_temp_dir(temp, 1) == ERANGE);
    assert(runner_make_temp_dir(temp, sizeof temp) == 0);
    assert(rmdir((const char *)temp) == 0);
    environment();
    arguments();
    background_output();
    descendant_cleanup();
    http_inputs();
    assert(runner_listen_for_stop() == 0);
    assert(raise(SIGTERM) == 0);
    assert(runner_requested_stop() == SIGTERM);
    assert(runner_take_stop() == SIGTERM);
    assert(runner_requested_stop() == 0);
    puts("Linux native boundary tests passed");
    return 0;
}
