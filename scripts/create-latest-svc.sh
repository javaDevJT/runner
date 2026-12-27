#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ACTIONS_RUNNER_INPUT_PAT=... ./create-latest-svc.sh \
    --scope OWNER/REPOSITORY --archive PATH_OR_HTTPS_URL --sha256 HEX [options]

Install a verified Rattle Linux x64 archive, configure it for the selected
GitHub scope, and install/start its systemd service.

Options:
  -s, --scope SCOPE          GitHub organization or OWNER/REPOSITORY
  -g, --ghe-host HOST        GHES hostname (without scheme or path)
  -a, --archive SOURCE       Local archive path or explicit HTTPS archive URL
  -c, --sha256 HEX           Expected archive SHA-256 from trusted metadata/input
  -i, --install-dir DIR      Install directory (default: ./runner)
  -n, --name NAME            Runner name (default: hostname)
  -r, --runner-group NAME    Runner group (default: server default)
  -u, --user USER            Non-root service user (default: invoking user)
  -l, --labels LIST          Comma-separated custom runner labels
  -f, --replace              Replace an existing runner with the selected name
  -d, --disable-update       Disable native runner self-update
  -h, --help                 Show this help

The archive and expected SHA-256 are required. No release is selected or
downloaded implicitly. The package marker must be rattle-linux-x64.
EOF
}

fail() {
    printf 'create-latest-svc: %s\n' "$*" >&2
    exit 1
}

take_value() {
    local option=$1
    if [[ $# -lt 2 || -z ${2-} || ${2-} == -* ]]; then
        fail "${option} requires a value"
    fi
}

runner_scope=''
ghe_host=''
archive_source=''
archive_sha256=''
install_dir="$PWD/runner"
runner_name=''
runner_group=''
svc_user=''
labels=''
replace=false
disable_update=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -s|--scope)
            take_value "$@"
            runner_scope=$2
            shift 2
            ;;
        -g|--ghe-host)
            take_value "$@"
            ghe_host=$2
            shift 2
            ;;
        -a|--archive)
            take_value "$@"
            archive_source=$2
            shift 2
            ;;
        -c|--sha256)
            take_value "$@"
            archive_sha256=$2
            shift 2
            ;;
        -i|--install-dir)
            take_value "$@"
            install_dir=$2
            shift 2
            ;;
        -n|--name)
            take_value "$@"
            runner_name=$2
            shift 2
            ;;
        -r|--runner-group)
            take_value "$@"
            runner_group=$2
            shift 2
            ;;
        -u|--user)
            take_value "$@"
            svc_user=$2
            shift 2
            ;;
        -l|--labels)
            take_value "$@"
            labels=$2
            shift 2
            ;;
        -f|--replace)
            replace=true
            shift
            ;;
        -d|--disable-update)
            disable_update=true
            shift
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
[[ -n $runner_scope ]] || fail '--scope is required'
[[ -n $archive_source ]] || fail '--archive is required'
[[ -n $archive_sha256 ]] || fail '--sha256 is required'
[[ -n ${ACTIONS_RUNNER_INPUT_PAT-} ]] || fail 'ACTIONS_RUNNER_INPUT_PAT must be set in the environment'

if [[ ! $runner_scope =~ ^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$ ]]; then
    fail 'scope must be an organization or OWNER/REPOSITORY'
fi
scope_owner=''
scope_repository=''
IFS=/ read -r scope_owner scope_repository <<< "$runner_scope"
for scope_part in "$scope_owner" "$scope_repository"; do
    [[ $scope_part != . && $scope_part != .. ]] || fail 'scope contains an invalid path segment'
done

if [[ -n $ghe_host && ! $ghe_host =~ ^[A-Za-z0-9.-]+(:[0-9]{1,5})?$ ]]; then
    fail 'GHES host must be a hostname with an optional port, without scheme or path'
fi
runner_url="https://${ghe_host:-github.com}/${runner_scope}"

archive_sha256=${archive_sha256,,}
[[ $archive_sha256 =~ ^[0-9a-f]{64}$ ]] || fail '--sha256 must contain exactly 64 hexadecimal characters'

if [[ -z $runner_name ]]; then
    runner_name=$(hostname)
fi
[[ -n $runner_name && $runner_name != *[[:cntrl:]]* ]] || fail 'runner name is empty or contains control characters'
if [[ -z $svc_user ]]; then
    svc_user=${SUDO_USER:-$(id -un)}
fi
[[ $svc_user =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]] || fail 'service user name contains unsupported characters'
service_uid=$(id -u -- "$svc_user") || fail 'service user does not exist'
[[ $service_uid =~ ^[0-9]+$ && $service_uid != 0 ]] || fail 'the service must run as a non-root user'
service_group=$(id -gn -- "$svc_user") || fail 'service user group is unavailable'

for command_name in sha256sum tar id; do
    command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done
if [[ $archive_source == https://* ]]; then
    command -v curl >/dev/null 2>&1 || fail 'curl is required for an HTTPS archive source'
elif [[ $archive_source == *://* ]]; then
    fail 'archive URLs must use HTTPS'
elif [[ ! -f $archive_source || -L $archive_source ]]; then
    fail 'local archive must be an existing regular file, not a symlink'
fi

if [[ $install_dir != /* ]]; then
    install_dir="$PWD/$install_dir"
fi
# Command substitution would strip trailing newlines from the directory name.
[[ $install_dir != *[[:cntrl:]]* ]] || fail 'install directory contains characters unsupported by the systemd unit'
install_parent=$(dirname -- "$install_dir")
install_name=$(basename -- "$install_dir")
[[ -n $install_name && $install_name != . && $install_name != .. ]] || fail 'invalid install directory'
mkdir -p -- "$install_parent"
install_parent=$(cd -P -- "$install_parent" && printf '%s/' "$PWD")
install_parent=${install_parent%/}
install_dir="$install_parent/$install_name"
[[ ! -e $install_dir && ! -L $install_dir ]] || fail "refusing to overwrite an existing install directory: $install_dir"
if [[ $install_dir == *[[:cntrl:]]* || $install_dir == *' ' || $install_dir == *'$'* || $install_dir == *'%'* ||
    $install_dir == *'"'* || $install_dir == *\\* ]]; then
    fail 'install directory contains characters unsupported by the systemd unit'
fi

stage=$(mktemp -d -- "$install_parent/.${install_name}.rattle-install.XXXXXX")
cleanup() {
    if [[ -n ${stage-} && -d $stage ]]; then
        rm -rf -- "$stage"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

archive_path="$stage/package.tar.gz"
if [[ $archive_source == https://* ]]; then
    curl --fail --location --silent --show-error --proto '=https' --tlsv1.2 \
        --output "$archive_path" "$archive_source"
else
    cp -- "$archive_source" "$archive_path"
fi
actual_sha256=$(sha256sum -- "$archive_path")
actual_sha256=${actual_sha256%% *}
[[ $actual_sha256 == "$archive_sha256" ]] || fail 'archive SHA-256 does not match --sha256'

archive_members="$stage/archive-members"
tar --list --gzip --file "$archive_path" > "$archive_members" || fail 'archive is not a readable gzip tar file'
while IFS= read -r member; do
    member=${member#./}
    case $member in
        /*|..|../*|*/../*|*/..) fail 'archive contains a path that escapes its install directory' ;;
    esac
done < "$archive_members"

archive_verbose="$stage/archive-types"
tar --list --verbose --gzip --file "$archive_path" > "$archive_verbose" || fail 'archive cannot be inspected safely'
while IFS= read -r entry; do
    case ${entry:0:1} in
        -|d) ;;
        *) fail 'archive contains links or special files' ;;
    esac
done < "$archive_verbose"

package_stage="$stage/package"
mkdir -- "$package_stage"
tar --extract --gzip --file "$archive_path" --directory "$package_stage" \
    --no-same-owner --no-same-permissions
[[ -f $package_stage/.runner-package && ! -L $package_stage/.runner-package ]] || fail 'package marker is missing'
[[ $(cat -- "$package_stage/.runner-package") == rattle-linux-x64 ]] || fail 'archive is not a rattle-linux-x64 package'
for relative_path in run.sh config.sh svc.sh bin/Runner.Listener bin/Runner.Worker; do
    [[ -x $package_stage/$relative_path && ! -L $package_stage/$relative_path ]] ||
        fail "package is missing executable $relative_path"
done
listener_sha=$(sha256sum < "$package_stage/bin/Runner.Listener")
[[ $listener_sha == "$(sha256sum < "$package_stage/bin/Runner.Worker")" ]] ||
    fail 'runner executables do not match'

mv -T -n -- "$package_stage" "$install_dir"
if [[ -e $package_stage || -L $package_stage ]]; then
    fail "install directory appeared during setup; refusing to replace it: $install_dir"
fi

run_as_root() {
    if [[ $(id -u) == 0 ]]; then
        env -u ACTIONS_RUNNER_INPUT_PAT "$@"
    else
        command -v sudo >/dev/null 2>&1 || fail 'sudo is required to install the systemd service'
        sudo -- "$@"
    fi
}

run_as_service_user() {
    if [[ $(id -un) == "$svc_user" ]]; then
        "$@"
    else
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to run configuration as ${svc_user}"
        sudo --preserve-env=ACTIONS_RUNNER_INPUT_PAT --user "$svc_user" -- "$@"
    fi
}

if [[ $(id -u) != "$service_uid" ]]; then
    run_as_root chown -R -- "${svc_user}:${service_group}" "$install_dir"
fi

config_args=(configure --unattended --url "$runner_url" --name "$runner_name")
[[ -z $labels ]] || config_args+=(--labels "$labels")
[[ -z $runner_group ]] || config_args+=(--runnergroup "$runner_group")
[[ $replace == false ]] || config_args+=(--replace)
[[ $disable_update == false ]] || config_args+=(--disableupdate)

printf 'Configuring Rattle runner %s for %s as service user %s\n' "$runner_name" "$runner_scope" "$svc_user"
run_as_service_user "$install_dir/config.sh" "${config_args[@]}"
run_as_root "$install_dir/svc.sh" install "$svc_user"
run_as_root "$install_dir/svc.sh" start
printf 'Rattle runner service installed and started from %s\n' "$install_dir"
