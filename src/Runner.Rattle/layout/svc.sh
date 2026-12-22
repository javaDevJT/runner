#!/usr/bin/env bash
set -euo pipefail

RUNNER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
SERVICE_KEY="$(printf '%s\n' "${RUNNER_ROOT}" | sha256sum)"
SERVICE_NAME="actions.runner.rattle.${SERVICE_KEY:0:16}.service"
UNIT_DIR="/etc/systemd/system"
UNIT_PATH="${UNIT_DIR}/${SERVICE_NAME}"
TEMP_UNIT=""

cleanup() {
    if [[ -n "${TEMP_UNIT}" ]]; then
        rm -f -- "${TEMP_UNIT}"
    fi
}
trap cleanup EXIT

fail() {
    printf 'Failed: %s\n' "$1" >&2
    exit 1
}

usage() {
    cat <<'EOF'
Usage: ./svc.sh <install [user] | start | stop | status | uninstall>

Install enables the service. Start it separately with ./svc.sh start.
When install is run through sudo, the invoking user is used by default.
EOF
}

require_root() {
    if [[ "$(id -u)" != "0" ]]; then
        fail "run this command with sudo or as root"
    fi
}

systemd_exec_arg() {
    local value="$1"
    local escaped='"'
    local character
    local index

    if [[ "${value}" == *[[:cntrl:]]* ]]; then
        return 1
    fi

    for ((index = 0; index < ${#value}; index++)); do
        character="${value:index:1}"
        case "${character}" in
            '\') escaped+='\\' ;;
            '"') escaped+='\"' ;;
            '$') escaped+='$$' ;;
            '%') escaped+='%%' ;;
            *) escaped+="${character}" ;;
        esac
    done

    escaped+='"'
    printf '%s' "${escaped}"
}

systemd_path_value() {
    local value="$1"

    if [[ "${value}" == *[[:cntrl:]]* || "${value}" == *'$'* || "${value}" == *'%'* ||
        "${value}" == *'"'* || "${value}" == *'\'* ]]; then
        return 1
    fi

    printf '%s' "${value// /\\x20}"
}

service_exists() {
    [[ -f "${UNIT_PATH}" ]]
}

require_installed() {
    if ! service_exists; then
        fail "service ${SERVICE_NAME} is not installed"
    fi
}

install_service() {
    local requested_user="${1:-${SUDO_USER:-}}"
    local run_as_uid
    local run_as_gid
    local escaped_root
    local escaped_start

    if [[ -z "${requested_user}" ]]; then
        fail "specify a non-root service user, for example: sudo ./svc.sh install runner"
    fi
    if [[ ! "${requested_user}" =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]]; then
        fail "service user name contains unsupported characters"
    fi
    if ! run_as_uid="$(id -u -- "${requested_user}")"; then
        fail "service user does not exist"
    fi
    if ! run_as_gid="$(id -g -- "${requested_user}")"; then
        fail "service user's primary group is unavailable"
    fi
    if [[ ! "${run_as_uid}" =~ ^[0-9]+$ || "${run_as_uid}" == "0" ]]; then
        fail "the service must run as a non-root user"
    fi
    if [[ ! -x "${RUNNER_ROOT}/run.sh" || ! -x "${RUNNER_ROOT}/bin/Runner.Listener" ]]; then
        fail "run.sh or bin/Runner.Listener is missing or not executable in ${RUNNER_ROOT}"
    fi
    if [[ ! -r "${RUNNER_ROOT}/.runner-rattle/settings.json" ]]; then
        fail "configure this runner before installing its service"
    fi
    if service_exists; then
        fail "service already exists at ${UNIT_PATH}"
    fi

    escaped_root="$(systemd_path_value "${RUNNER_ROOT}")" || fail "package path contains unsupported characters"
    escaped_start="$(systemd_exec_arg "${RUNNER_ROOT}/run.sh")" || fail "package path contains unsupported control characters"

    printf 'Creating %s for user %s (uid %s, gid %s)\n' \
        "${UNIT_PATH}" "${requested_user}" "${run_as_uid}" "${run_as_gid}"
    TEMP_UNIT="$(mktemp "${UNIT_DIR}/.${SERVICE_NAME}.XXXXXX")" || fail "failed to create temporary unit file"
    cat >"${TEMP_UNIT}" <<EOF
[Unit]
Description=GitHub Actions Rattle runner
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
ExecStart=${escaped_start}
User=${requested_user}
WorkingDirectory=${escaped_root}
Environment=ACTIONS_RUNNER_RATTLE_SERVICE=1
KillMode=process
KillSignal=SIGTERM
TimeoutStopSec=5min
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    chmod 0644 -- "${TEMP_UNIT}" || fail "failed to set unit file permissions"
    mv -- "${TEMP_UNIT}" "${UNIT_PATH}" || fail "failed to install unit file"
    TEMP_UNIT=""

    systemctl daemon-reload || fail "failed to reload systemd units"
    systemctl enable "${SERVICE_NAME}" || fail "failed to enable ${SERVICE_NAME}"
}

start_service() {
    require_installed
    systemctl start "${SERVICE_NAME}" || fail "failed to start ${SERVICE_NAME}"
    systemctl --no-pager status "${SERVICE_NAME}" || true
}

stop_service() {
    require_installed
    systemctl stop "${SERVICE_NAME}" || fail "failed to stop ${SERVICE_NAME}"
    systemctl --no-pager status "${SERVICE_NAME}" || true
}

status_service() {
    require_installed
    systemctl --no-pager status "${SERVICE_NAME}"
}

uninstall_service() {
    if ! service_exists; then
        printf 'Service %s is not installed\n' "${SERVICE_NAME}"
        return 0
    fi

    systemctl disable --now "${SERVICE_NAME}" || fail "failed to stop and disable ${SERVICE_NAME}"
    rm -f -- "${UNIT_PATH}" || fail "failed to remove ${UNIT_PATH}"
    systemctl daemon-reload || fail "failed to reload systemd units"
    systemctl reset-failed "${SERVICE_NAME}" >/dev/null 2>&1 || true
}

if [[ "$#" -lt 1 ]]; then
    usage >&2
    exit 2
fi

require_root

case "$1" in
    install)
        if [[ "$#" -gt 2 ]]; then
            usage >&2
            exit 2
        fi
        install_service "${2:-}"
        ;;
    start|stop|status|uninstall)
        if [[ "$#" -ne 1 ]]; then
            usage >&2
            exit 2
        fi
        case "$1" in
            start) start_service ;;
            stop) stop_service ;;
            status) status_service ;;
            uninstall) uninstall_service ;;
        esac
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac
