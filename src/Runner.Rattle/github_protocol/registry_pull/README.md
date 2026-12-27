# Login, pull and config cleanup

The original Linux runner attempts a registry login only for a complete [credential pair](../registry_image/README.md). It creates a fresh `.docker_` directory in the runner temporary directory. The Docker command receives the username and a password-stdin flag. The password goes to the subprocess over standard input. A login failure prevents the pull.

Both login and pull allow up to three calls. The first two returned nonzero codes trigger a warning and a delay of at least one second and less than ten seconds. A thrown command bypasses that retry. A successful login on its third attempt leaves all three pull attempts available.

The logout helper deletes the configuration directory recursively when it is nonempty and still exists. It runs after a normally completed pull loop, including three failed pulls, before the final failure check. A deletion exception therefore wins over an exhausted pull. Login failures and thrown pulls skip this helper. The proof describes calls to this particular helper, with no assumption about later runner cleanup.

The [local reader](../../src/job_containers.rt) prepares a restricted Docker config file directly and attempts removal on both pull paths. Its stop checks and retry delays also differ. The source contracts keep these differences visible. They assume command outcomes, directory observations and successful warning and delay operations. A `Pending` observation is an entered command with no observed return.
