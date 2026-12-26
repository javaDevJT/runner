#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

# Check the reviewed Rattle types against the header included by both C implementations.
python3 -B tests/native_signatures.py | "${CC:-cc}" -std=c11 -Wall -Wextra -Wpedantic \
    -Werror -Wstrict-prototypes -x c -fsyntax-only -

"${CC:-cc}" -std=c11 -Wall -Wextra -Wpedantic -Werror -Wmissing-prototypes \
    -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all \
    -O1 -g process.c http_process.c tests/linux_test.c -o "$scratch/linux_test"
"$scratch/linux_test"

# Keep the coverage build separate so the sanitizer binary uses its normal
# optimization flags. A fresh directory prevents old counts from leaking in.
(
    source_dir=$(pwd -P)
    cd "$scratch"
    unset GCOV_PREFIX GCOV_PREFIX_STRIP
    gcc -std=c11 -Wall -Wextra -Wpedantic -Werror -Wmissing-prototypes \
        -O0 --coverage -fprofile-update=atomic -DRUNNER_TEST_GCOV -c \
        "$source_dir/process.c" "$source_dir/http_process.c" "$source_dir/tests/linux_test.c"
    gcc --coverage process.o http_process.o linux_test.o -o linux_coverage
    ./linux_coverage
    gcov --json-format process.o http_process.o
    python3 -B "$source_dir/tests/native_coverage.py"
)

"${CC:-cc}" -std=c11 -Wall -Wextra -Wpedantic -Werror -Wmissing-prototypes \
    -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all \
    -O1 -g process.c tests/stop_test.c \
    -Wl,--wrap=kill -Wl,--wrap=waitid -Wl,--wrap=waitpid \
    -Wl,--wrap=nanosleep -Wl,--wrap=clock_gettime -Wl,--wrap=getsid \
    -o "$scratch/stop_test"
"$scratch/stop_test"

"${CC:-cc}" -std=c11 -Wall -Wextra -Wpedantic -Werror -Wmissing-prototypes \
    -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all \
    -O1 -g process.c tests/forced_stop_test.c -o "$scratch/forced_stop_test"
"$scratch/forced_stop_test"

mkdir "$scratch/stage"
printf 'fixture\n' > "$scratch/stage/package"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -czf "$scratch/expected.tar.gz" -C "$scratch/stage" .
bash package_archive.sh "$scratch/stage" "$scratch/archive.tar.gz"
cmp "$scratch/expected.tar.gz" "$scratch/archive.tar.gz"

# Keep the original diagnostic and the status of each program on failure.
if bash package_archive.sh "$scratch/missing" "$scratch/broken.tar.gz" 2>"$scratch/read-error"; then
    exit 1
fi
grep -Eq 'Runner archive failed \(tar [1-9][0-9]*, gzip 0\)' "$scratch/read-error"
if bash package_archive.sh "$scratch/stage" /dev/full 2>"$scratch/write-error"; then
    exit 1
fi
grep -Eq 'Runner archive failed \(tar [0-9]+, gzip [1-9][0-9]*\)' "$scratch/write-error"
grep -q 'gzip:' "$scratch/write-error"
