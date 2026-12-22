#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
listener=./bin/Runner.Listener
if [[ -L .runner-current && -x .runner-current/bin/Runner.Listener ]]; then
    listener=./.runner-current/bin/Runner.Listener
fi
case ${1-} in
    --check) shift; exec "$listener" check "$@" ;;
    check|--help|-h|--version|--commit) exec "$listener" "$@" ;;
esac
if [[ $EUID == 0 && -z ${RUNNER_ALLOW_RUNASROOT-} ]]; then
    printf 'Configure, migrate, or remove the runner as its service user.\n' >&2
    exit 1
fi
case ${1-} in
    remove|configure|migrate) exec "$listener" "$@" ;;
    *) exec "$listener" configure "$@" ;;
esac
