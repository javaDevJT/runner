#!/usr/bin/env bash
set -euo pipefail

script=${BASH_SOURCE[0]}
while [[ -L $script ]]; do
    directory="$(cd -P -- "$(dirname -- "$script")" && pwd)"
    script="$(readlink -- "$script")"
    if [[ $script != /* ]]; then
        script="$directory/$script"
    fi
done
cd -P -- "$(dirname -- "$script")"
listener=./bin/Runner.Listener
if [[ -L .runner-current && -x .runner-current/bin/Runner.Listener ]]; then
    listener=./.runner-current/bin/Runner.Listener
fi
case ${1-} in
    --version|--commit|--help|-h) exec "$listener" "$@" ;;
esac
exec "$listener" run "$@"
