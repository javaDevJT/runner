#!/usr/bin/env bash
set -euo pipefail

runner=${1:?Pass the path to the built Rattle runner}
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
workspace="$root/work space"
mkdir -p -- "$workspace/first bin" "$workspace/second bin"

printf '#!/bin/sh\nprintf "first\\n"\n' > "$workspace/first bin/example-command"
printf '#!/bin/sh\nprintf "second\\n"\n' > "$workspace/second bin/example-command"
chmod +x "$workspace/first bin/example-command" "$workspace/second bin/example-command"

cat > "$workspace/prepare step.sh" <<'SCRIPT'
[[ "$GITHUB_ACTIONS" == true && "$GITHUB_WORKSPACE" == "$PWD" && "$CI" == custom ]]
printf 'SIMPLE=one=two\nMULTILINE<<END\nα\n\nβ\nEND\n' >> "$GITHUB_ENV"
printf 'node_options=ignored\nGITHUB_WORKSPACE=ignored\n' >> "$GITHUB_ENV"
printf 'GITHUB_ACTIONS=false\nGITHUB_OUTPUT=ignored\nRUNNER_OS=wrong\n' >> "$GITHUB_ENV"
printf 'GITHUB_EXAMPLE=alpha\nRUNNER_EXAMPLE=beta\n' >> "$GITHUB_ENV"
printf '%s\r\n%s\n%s\n' "$PWD/first bin" "$PWD/second bin" "$PWD/first bin" >> "$GITHUB_PATH"
printf 'value<<DELIMITER==\nline 1\nline 2\nDELIMITER==\n' >> "$GITHUB_OUTPUT"
printf '%s\n' "$GITHUB_ENV" > command-file-location
SCRIPT

cat > "$workspace/-verify.sh" <<'SCRIPT'
[[ "$SIMPLE" == 'one=two' && "$MULTILINE" == $'α\n\nβ' ]]
[[ ! -v node_options && "$GITHUB_WORKSPACE" == "$PWD" ]]
[[ "$GITHUB_ACTIONS" == true && "$GITHUB_OUTPUT" != ignored && "${RUNNER_OS:-}" != wrong ]]
[[ "$GITHUB_EXAMPLE" == alpha && "$RUNNER_EXAMPLE" == beta ]]
[[ "$(example-command)" == first ]]
[[ ! -s "$GITHUB_ENV" && ! -s "$GITHUB_PATH" && ! -s "$GITHUB_OUTPUT" ]]
printf 'ok=verified\n' >> "$GITHUB_OUTPUT"
SCRIPT

CI=custom env -u node_options "$runner" run --workspace "$workspace" --outputs "$root/outputs" -- \
    'prepare step.sh' '-verify.sh' 2> "$root/log"
grep -Fq 'NODE_OPTIONS' "$root/log"
printf 'value<<DELIMITER==\nline 1\nline 2\nDELIMITER==\n' | diff - "$root/outputs/1.output"
printf 'ok=verified\n' | diff - "$root/outputs/2.output"
[[ ! -e "$(cat "$workspace/command-file-location")" ]]

printf 'exit 27\n' > "$workspace/fail.sh"
printf 'touch unexpectedly-ran\n' > "$workspace/must-skip.sh"
status=0
"$runner" run --workspace "$workspace" fail.sh must-skip.sh || status=$?
[[ "$status" == 27 && ! -e "$workspace/unexpectedly-ran" ]]

printf 'false\ntouch unexpectedly-ran\n' > "$workspace/errexit.sh"
status=0
"$runner" run --workspace "$workspace" errexit.sh must-skip.sh || status=$?
[[ "$status" == 1 && ! -e "$workspace/unexpectedly-ran" ]]

printf 'kill -TERM "$$"\n' > "$workspace/signal.sh"
status=0
"$runner" run --workspace "$workspace" signal.sh must-skip.sh || status=$?
[[ "$status" == 143 && ! -e "$workspace/unexpectedly-ran" ]]

mkdir "$root/sh-only"
ln -s "$(command -v sh)" "$root/sh-only/sh"
printf 'printf "fallback worked\\n"\n' > "$workspace/fallback.sh"
[[ "$(PATH="$root/sh-only" "$runner" run --workspace "$workspace" fallback.sh)" == 'fallback worked' ]]

printf 'printf "PATH=/no-shell-directory\\n" >> "$GITHUB_ENV"\n' > "$workspace/set-path.sh"
printf '[[ "$PATH" == /no-shell-directory ]]\n' > "$workspace/check-path.sh"
"$runner" run --workspace "$workspace" set-path.sh check-path.sh

printf 'printf "unterminated<<DELIMITER\\nvalue\\n" >> "$GITHUB_OUTPUT"\n' > "$workspace/bad-output.sh"
status=0
"$runner" run --workspace "$workspace" bad-output.sh must-skip.sh 2> "$root/log" || status=$?
[[ "$status" == 1 && ! -e "$workspace/unexpectedly-ran" ]]
grep -Fq 'step 1 GITHUB_OUTPUT' "$root/log"
printf 'exit 27\n' >> "$workspace/bad-output.sh"
status=0
"$runner" run --workspace "$workspace" bad-output.sh must-skip.sh 2> "$root/log" || status=$?
[[ "$status" == 27 && ! -e "$workspace/unexpectedly-ran" ]]
grep -Fq 'step 1 GITHUB_OUTPUT' "$root/log"

# A command file replaced by a symlink must not provide data to later steps.
cat > "$workspace/substitute.sh" <<'SCRIPT'
printf 'INJECTED=from-link\n' > "$PWD/sentinel"
rm -- "$GITHUB_ENV"
ln -s "$PWD/sentinel" "$GITHUB_ENV"
SCRIPT
printf '[[ -z "$INJECTED" ]]\n' > "$workspace/check-substitution.sh"
INJECTED= "$runner" run --workspace "$workspace" substitute.sh check-substitution.sh

# A link planted at the next step's command path must not truncate its target.
cat > "$workspace/plant-link.sh" <<'SCRIPT'
ln -s "$PWD/sentinel" "$(dirname -- "$GITHUB_ENV")/2.env"
SCRIPT
status=0
"$runner" run --workspace "$workspace" plant-link.sh must-skip.sh 2> "$root/log" || status=$?
[[ "$status" != 0 && ! -e "$workspace/unexpectedly-ran" ]]
grep -Fq 'create GITHUB_ENV' "$root/log"
[[ $(cat "$workspace/sentinel") == 'INJECTED=from-link' ]]

# A step may replace the whole command directory before the reader runs.
cat > "$workspace/substitute-directory.sh" <<'SCRIPT'
commands=$(dirname -- "$GITHUB_ENV")
[[ "${commands##*/}" == _runner_file_commands ]]
mkdir "$PWD/replacement"
printf 'INJECTED=from-parent\n' > "$PWD/replacement/1.env"
mv -- "$commands" "$commands.saved"
ln -s "$PWD/replacement" "$commands"
SCRIPT
status=0
"$runner" run --workspace "$workspace" substitute-directory.sh must-skip.sh 2> "$root/log" || status=$?
[[ "$status" != 0 && ! -e "$workspace/unexpectedly-ran" && ! -e "$workspace/replacement/2.env" ]]
grep -Fq 'open worker scratch subdirectory' "$root/log"
[[ $(cat "$workspace/replacement/1.env") == 'INJECTED=from-parent' ]]

"$runner" --help | grep -q '^Usage:'
printf 'Rattle runner smoke tests passed.\n'
