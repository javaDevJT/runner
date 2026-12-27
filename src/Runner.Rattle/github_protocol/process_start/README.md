# Process startup on Linux

The invoker launches the specified executable directly, with redirections for all three standard streams. The two output streams share any explicit encoding. The option tuple follows UseShellExecute, CreateNoWindow, stdin, stderr, stdout, stderr encoding and stdout encoding. It records what the invoker requests without assuming a platform effect for every property.

The Linux path copies the caller's environment into the start map. It forces the exact key `GITHUB_ACTIONS` to `true` after that copy. It assigns `CI=true` only when the exact key is absent from the resulting map and a separate lookup in the process environment returns null. Empty values still count as present.

After launch the invoker skips priority adjustment for the listener's worker process. For ordinary children it uses the parsed `PIPELINE_JOB_OOMSCOREADJ` override from the start map when in range, otherwise 500. It tries to write the decimal value to `/proc/{pid}/oom_score_adj` if that file exists. A failed write is informational. The model receives the signed parse result, file presence and write outcome. It does not assume a particular kernel permission, process lifetime or successful adjustment.
