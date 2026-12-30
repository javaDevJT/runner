# Linux x64 prerequisites

Use a glibc-based x86-64 Linux host. The release workflow builds the package on Ubuntu 24.04. Set up a dedicated user with permission to write to the installation and work directories.

The [package tests](../../src/Runner.Rattle/tests/smoke.sh) use `readelf` from GNU binutils to check the listener and worker against Ubuntu 22.04’s glibc 2.35. They reject newer symbol versions and named ABI requirements such as `GLIBC_ABI_DT_RELR`. Before switching hosts or replacing an installation, run `./bin/Runner.Listener --version` and `./bin/Runner.Worker --version` from the extracted package on the target host.

Install Bash, curl, OpenSSL, GNU tar, GNU coreutils and your distribution's CA certificates. Install Git for checkout steps and other workflow tools as needed. When artifact declarations are enabled, `/usr/bin/sha256sum` reads open files through the runner's procfs file descriptors.

For SDK requests, the listener and worker can use the host's `libcurl.so.4` directly. This requires `curl_multi_poll`, asynchronous DNS and TLS support. Keep curl installed for downloads and fallback. Set `ACTIONS_RUNNER_RATTLE_CURL_CLI=1` in the listener's environment to force the command-line client, for example when using a custom curl build. `CURL_CA_BUNDLE`, `SSL_CERT_FILE` or `SSL_CERT_DIR` also select the command-line client so that it applies the configured certificate store.

For [detached process cleanup](../runner-rattle.md#process-cleanup), use Linux 5.3 or newer with procfs and `CONFIG_PROC_CHILDREN`. Container policies must allow `prctl(PR_SET_CHILD_SUBREAPER)`, `pidfd_open` and `pidfd_send_signal`.

The package bundles Node.js 24 for JavaScript actions on glibc hosts and in Alpine job containers. Workflows that install newer Node.js versions can also need `libatomic.so.1`. Install `libatomic1` on Debian or Ubuntu and `libatomic` on Fedora.

Docker actions, job containers, and service containers use the Docker CLI and require the runner account to have access to a Docker daemon. A systemd host can use the packaged service commands.

See the [Rattle runner guide](../runner-rattle.md) for package installation and local verification.
