# Job artifact declarations

The last two [file command extensions](../command_files/README.md) expose `GITHUB_ARTIFACTS` and `GITHUB_ARTIFACTS_LIST`. Both paths are created before a step. The job variable `actions_runner_allow_artifacts_file` accepts Boolean text, while the untrimmed process override `ACTIONS_RUNNER_ALLOW_ARTIFACTS_FILE` also accepts `1` and `$true`. The capture and list handlers check the flag separately.

Only the list file is prepopulated, using earlier declarations. Population errors produce a trace warning and path setup continues. Creation precedes that error handler. Writes to the list are ignored when files are processed. The declaration file may contain up to 1 MiB. A processing exception records a failed command result and the file manager continues to later extensions. The [step outcome](../job_outcomes/README.md) also depends on cancellation and continue-on-error.

These extensions record job-local artifact identities. The [built-in artifact plugin](../artifacts/README.md) has separate transfer and association calls.
