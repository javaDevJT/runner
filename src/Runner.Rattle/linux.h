#ifndef RUNNER_LINUX_H
#define RUNNER_LINUX_H

#include <stddef.h>
#include <stdint.h>

// Mirrors src/linux.rt. Slice lengths are bytes. Borrowed arguments remain
// valid only for the call and writable memory belongs to the caller.
int runner_listen_for_stop(void);
int runner_requested_stop(void);
int runner_take_stop(void);
int runner_make_temp_dir(unsigned char *, size_t);
size_t runner_get_env(const unsigned char *, size_t, unsigned char *, size_t);
int runner_set_env(const unsigned char *, size_t, const unsigned char *, size_t, int);
int runner_unset_env(const unsigned char *, size_t);
int runner_run_argv(const unsigned char *, size_t, const unsigned char *, size_t, uint32_t, int, uint32_t, uint32_t);
int runner_run_program(const unsigned char *, size_t, const unsigned char *, size_t);
// (-1, -1) is the job worker and starts a session. Redirected commands
// each get a new process group and remain in the caller's session.
int runner_start_worker(const unsigned char *, size_t, int, int);
int runner_adopt_descendants(void);
int runner_terminate_child(int);
int runner_check_worker(int);
// Return one only when a job session outlived the deadline and was reaped.
int runner_stop_worker(int, uint32_t, uint32_t);
void runner_restart(int);
int runner_http_curl(const unsigned char *, size_t, size_t, const unsigned char *, size_t,
                     int, unsigned char *, size_t, size_t *, int *);
void runner_http_close_response(int);

#endif
