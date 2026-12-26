// A post-job command has its own process group inside the worker session.
// Use real spawns, including the same redirected descriptors as a step.
#define _GNU_SOURCE
#include "../linux.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static void exit_on_interrupt(int signal_number) {
    (void)signal_number;
    _exit(0);
}

// Every test process also has an independent deadline for startup failures.
static void idle(void) {
    for (;;) {
        pause();
    }
}

static int run_worker(int ready, int graceful) {
    if (signal(SIGINT, graceful ? exit_on_interrupt : SIG_IGN) == SIG_ERR ||
        signal(SIGTERM, SIG_IGN) == SIG_ERR) {
        return 1;
    }
    const unsigned char args[] = "/proc/self/exe\0--command";
    if (runner_start_worker(args, sizeof args, -1, ready, ready) <= 1) {
        return 1;
    }
    close(ready);
    idle();
    return 1;
}

static int run_command(void) {
    pid_t pid = getpid();
    if (signal(SIGINT, SIG_IGN) == SIG_ERR || signal(SIGTERM, SIG_IGN) == SIG_ERR ||
        signal(SIGUSR1, SIG_DFL) == SIG_ERR || write(STDOUT_FILENO, &pid, sizeof pid) != sizeof pid) {
        return 1;
    }
    idle();
    return 1;
}

static pid_t wait_child(pid_t pid, int *status, int options) {
    pid_t result;
    do {
        result = waitpid(pid, status, options);
    } while (result < 0 && errno == EINTR);
    return result;
}

static void clean_child(pid_t pid) {
    int status;
    if (pid > 1 && wait_child(pid, &status, WNOHANG) == 0) {
        (void)kill(pid, SIGKILL);
        (void)wait_child(pid, &status, 0);
    }
}

static int exercise(int graceful) {
    pid_t worker = -1, command = -1;
    int ready[2] = {-1, -1};
    int status, result = 1;
    const char *failure = "test setup failed";
    pid_t sibling = fork();
    if (sibling < 0) {
        return 1;
    }
    if (sibling == 0) {
        alarm(15);
        idle();
        _exit(1);
    }
    if (pipe2(ready, O_CLOEXEC) != 0 || fcntl(ready[1], F_SETFD, 0) != 0) {
        goto done;
    }
    char args[96];
    int length = snprintf(args, sizeof args, "/proc/self/exe%c%s%c%d", 0,
                          graceful ? "--graceful" : "--stuck", 0, ready[1]);
    if (length <= 0 || (size_t)length >= sizeof args) {
        goto done;
    }
    worker = runner_start_worker((const unsigned char *)args, (size_t)length + 1, -1, -1, -1);
    close(ready[1]);
    ready[1] = -1;
    struct pollfd reader = {.fd = ready[0], .events = POLLIN};
    failure = "post-job command failed to start in a separate group";
    if (worker <= 1 || poll(&reader, 1, 5000) != 1 ||
        read(ready[0], &command, sizeof command) != sizeof command ||
        command <= 1 || command == worker || command == sibling ||
        getpgid(command) != command || getsid(command) != getsid(worker)) {
        goto done;
    }

    failure = "wrong watchdog recovery decision";
    if (runner_stop_worker(worker, graceful ? 2000 : 150, 150) != !graceful) {
        goto done;
    }
    failure = "worker was not reaped";
    if (wait_child(worker, &status, WNOHANG) != -1 || errno != ECHILD) {
        goto done;
    }
    failure = graceful ? "graceful stop killed a deliberately detached command"
                       : "stuck post-job command survived worker stop";
    // A pending SIGKILL need not have taken effect yet. After graceful
    // shutdown, require the command to exit from the test's own signal.
    if (graceful && (wait_child(command, &status, WNOHANG) != 0 || kill(command, SIGUSR1) != 0)) {
        goto done;
    }
    pid_t child = 0;
    for (int i = 0; i < 100 && child == 0; ++i) {
        child = wait_child(command, &status, WNOHANG);
        if (child == 0) {
            (void)poll(NULL, 0, 10);
        }
    }
    if (child != command || !WIFSIGNALED(status) || WTERMSIG(status) != (graceful ? SIGUSR1 : SIGKILL)) {
        goto done;
    }
    failure = "unrelated sibling was stopped";
    if (wait_child(sibling, &status, WNOHANG) == 0) {
        result = 0;
    }

done:
    if (result) {
        fprintf(stderr, "forced_stop_test: %s\n", failure);
    }
    if (ready[0] >= 0) close(ready[0]);
    if (ready[1] >= 0) close(ready[1]);
    clean_child(worker);
    clean_child(command);
    clean_child(sibling);
    return result;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--command") == 0) {
        alarm(15);
        return run_command();
    }
    if (argc == 3) {
        alarm(15);
        return run_worker(atoi(argv[2]), strcmp(argv[1], "--graceful") == 0);
    }
    return argc != 1 || runner_adopt_descendants() != 0 || exercise(0) || exercise(1);
}
