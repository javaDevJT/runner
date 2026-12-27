#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ACTIONS_RUNNER_INPUT_PAT=... ./remove-svc.sh [--runner-dir DIR] [--user USER]

Stop and uninstall the systemd service, then remove this configured Rattle
runner from its saved GitHub scope. The package directory is left in place.

Options:
  -r, --runner-dir DIR  Configured Rattle install directory (default: ./runner)
  -u, --user USER       Service user (default: settings owner)
  -h, --help            Show this help
EOF
}

fail() {
    printf 'remove-svc: %s\n' "$*" >&2
    exit 1
}

runner_dir="$PWD/runner"
svc_user=''
while [[ $# -gt 0 ]]; do
    case $1 in
        -r|--runner-dir)
            if [[ $# -lt 2 || -z ${2-} ]]; then
                fail "$1 requires a directory"
            fi
            runner_dir=$2
            shift 2
            ;;
        -u|--user)
            if [[ $# -lt 2 || -z ${2-} ]]; then
                fail "$1 requires a user name"
            fi
            svc_user=$2
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "unknown option: $1"
            ;;
    esac
done

[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || fail 'only Linux x64 is supported'
[[ -n ${ACTIONS_RUNNER_INPUT_PAT-} ]] || fail 'ACTIONS_RUNNER_INPUT_PAT must be set in the environment'
command -v id >/dev/null 2>&1 || fail 'id is required'
command -v stat >/dev/null 2>&1 || fail 'stat is required'

if [[ $runner_dir != /* ]]; then
    runner_dir="$PWD/$runner_dir"
fi
[[ -d $runner_dir && ! -L $runner_dir ]] || fail "runner directory does not exist or is a symlink: $runner_dir"
runner_dir=$(cd -- "$runner_dir" && pwd -P)
[[ -f $runner_dir/.runner-package && ! -L $runner_dir/.runner-package ]] || fail 'package marker is missing'
[[ $(cat -- "$runner_dir/.runner-package") == rattle-linux-x64 ]] || fail 'directory is not a rattle-linux-x64 package'
for relative_path in config.sh svc.sh bin/Runner.Listener; do
    [[ -x $runner_dir/$relative_path && ! -L $runner_dir/$relative_path ]] ||
        fail "package is missing executable $relative_path"
done
settings="$runner_dir/.runner-rattle/settings.json"
[[ -r $settings && ! -L $settings ]] || fail 'runner is not configured or settings are not a regular file'

if [[ -z $svc_user ]]; then
    svc_user=$(stat -c '%U' -- "$settings") || fail 'cannot determine service user from runner settings'
fi
[[ $svc_user =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]] || fail 'service user name contains unsupported characters'
service_uid=$(id -u -- "$svc_user") || fail 'service user does not exist'
[[ $service_uid =~ ^[0-9]+$ && $service_uid != 0 ]] || fail 'the service must run as a non-root user'

run_as_root() {
    if [[ $(id -u) == 0 ]]; then
        env -u ACTIONS_RUNNER_INPUT_PAT "$@"
    else
        command -v sudo >/dev/null 2>&1 || fail 'sudo is required to uninstall the systemd service'
        sudo -- "$@"
    fi
}

run_as_service_user() {
    if [[ $(id -un) == "$svc_user" ]]; then
        "$@"
    else
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to remove runner configuration as ${svc_user}"
        sudo --preserve-env=ACTIONS_RUNNER_INPUT_PAT --user "$svc_user" -- "$@"
    fi
}

printf 'Removing Rattle service and runner registration from %s\n' "$runner_dir"
run_as_root "$runner_dir/svc.sh" uninstall
run_as_service_user "$runner_dir/config.sh" remove
printf 'Service and registration removed; package files remain in %s\n' "$runner_dir"
