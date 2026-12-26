# Starting the job container and services

The worker appends one initialization step after the prepared container actions if a job container or any service exists. The job container is first. Service order and duplicate entries are preserved. The proof calls the runner's status policy for both the initial `success()` and the post-job `always()` condition.

Once the Linux entry point accepts the arguments, it registers the stop step before calling the prepare hook or checking Docker compatibility. The hook route bypasses the Docker checks in this provider. Cleanup registration alone does not imply the job will reach the cleanup step.

On the direct path a matching `:/docker/` in a line of `/proc/1/cgroup` rejects nested execution. The [cgroup scanner](../docker_cgroup/README.md) derives that observation from the rows. The [Docker probes](../docker_probe/README.md) select stdout lines and apply the [version parser](../docker_version/README.md). The API minimum at the pin is 1.35.

**The client version text has no effect on this test at the pin.** Both Docker commands run. `DockerCommandManager.DockerVersion` uses the server text for both nonempty checks and both parsing attempts. The general contract for `version` holds for every client value, including missing data. This describes the original worker, independent of any decision to enforce a stricter local requirement.
