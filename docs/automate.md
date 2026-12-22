# Automate native Rattle runner services

These examples install and remove the Linux x64 Rattle runner as a systemd service. They require a Linux x64 host with systemd and sudo access; they do not work in containers without systemd.

## Select a trusted release

Use the versioned Rattle Linux x64 archive and its SHA-256 from release metadata you trust. The installer requires the archive source and expected checksum explicitly, verifies the checksum, then checks that `.runner-package` contains exactly `rattle-linux-x64` before running `config.sh` or `svc.sh`.

The scripts never choose the latest upstream C# runner release. Do not calculate the expected hash from an untrusted archive and treat that as release verification.

## Provide the PAT

Export a PAT with runner management access limited to the chosen GitHub scope. The native `config.sh` configure and remove operations read it from `ACTIONS_RUNNER_INPUT_PAT`; the install/remove scripts do not put the PAT in command arguments or print it.

Read the value without echoing it:

```bash
read -r -s -p 'Runner management PAT: ' ACTIONS_RUNNER_INPUT_PAT
printf '\n'
export ACTIONS_RUNNER_INPUT_PAT
```

When starting either script with sudo, preserve only this variable:

```bash
sudo --preserve-env=ACTIONS_RUNNER_INPUT_PAT ./scripts/create-latest-svc.sh ...
```

The install script defaults the service user to the user who invoked sudo, or to the current user when sudo is not involved. The service user must be an existing non-root account.

## Install and start

Set the archive path and replace the SHA placeholder with the expected 64-character digest from trusted release metadata:

```bash
RATTLE_ARCHIVE=/srv/releases/actions-runner-linux-x64-2.339.0.tar.gz
RATTLE_SHA256=replace-with-the-trusted-64-character-sha256

sudo --preserve-env=ACTIONS_RUNNER_INPUT_PAT ./scripts/create-latest-svc.sh \
  --scope myorg/myrepo \
  --archive "$RATTLE_ARCHIVE" \
  --sha256 "$RATTLE_SHA256" \
  --name linux-runner-01 \
  --user runner \
  --runner-group Default \
  --labels linux-x64,rattle
```

For an organization runner, use `--scope myorg`. For GitHub Enterprise Server, also pass `--ghe-host ghe.example.com` without a scheme or path. The runner name defaults to the machine hostname; the service user defaults as described above. `--replace` replaces a same-name registration, and `--disable-update` disables native self-update.

The script installs into `./runner` by default. Use `--install-dir /path/to/runner` to choose another location. It verifies the archive SHA-256 and package marker before configuration, configures through the packaged `config.sh`, then calls the packaged `svc.sh install` and `svc.sh start` commands.

## Stop, uninstall, and unregister

The remove script uses the configured runner’s saved scope and identifier. It uninstalls the systemd service, removes the runner registration through `config.sh remove`, and leaves package files on disk:

```bash
sudo --preserve-env=ACTIONS_RUNNER_INPUT_PAT ./scripts/remove-svc.sh \
  --runner-dir ./runner
```

Pass `--user runner` if the service user cannot be inferred from the settings file. Remove the package directory separately after confirming that its contents are no longer needed.

## Delete an offline registration

The separate `scripts/delete.sh` helper remains unchanged. It deletes a GitHub registration by scope and runner name after verifying that the runner is offline; it does not operate on a local service or package. It continues to read `RUNNER_CFG_PAT`:

```bash
export RUNNER_CFG_PAT=yourPAT
./scripts/delete.sh myorg/myrepo linux-runner-01
```
