#!/usr/bin/env bash
# Run the remaining Linux cases from the ordinary test build without host state.
set -euo pipefail

if [[ ( $# != 2 && $# != 3 ) || $EUID == 0 ]]; then
    echo "Usage as an ordinary user: bash $0 WORKER_LIB_TEST JOB_NOTEBOOK_TEST [PACKAGED_WORKER]" >&2
    exit 2
fi
worker_test=$(realpath -e "$1")
notebook_test=$(realpath -e "$2")
test -x "$worker_test" && test -x "$notebook_test" || exit 2
sha256sum "$worker_test" "$notebook_test"

run_private_test() {
    local expected=$1 binary=$2
    shift 2
    local output
    output=$(bwrap --unshare-all --die-with-parent --new-session --clearenv \
        --setenv PATH /usr/bin --setenv HOME /home/test --setenv TMPDIR /tmp/p \
        --setenv LIBMOUNT_FORCE_MOUNT2 always \
        --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
        --symlink usr/lib64 /lib64 --ro-bind /etc /etc --proc /proc --dev /dev \
        --tmpfs /tmp --tmpfs /run --perms 0700 --dir /tmp/p --perms 0700 --dir /home/test \
        --ro-bind "$binary" /test --chdir /tmp/p /test "$@" --nocapture) || {
        printf '%s\n' "$output" >&2
        return 1
    }
    printf '%s\n' "$output"
    grep -Fq "test result: ok. $expected passed; 0 failed; 0 ignored;" <<< "$output"
}

run_private_test 4 "$worker_test" linux_legacy::tests::
run_private_test 1 "$notebook_test" --ignored --exact \
    profile::tests::bind_mounts_are_refused_at_admission_and_on_later_file_operations

if [[ $# == 3 ]]; then
    worker=$(realpath -e "$3")
    drivers=$(realpath -e "$(dirname "$0")/../rust-qa/prototype")
    test -x "$worker" || exit 2
    sha256sum "$worker"
    bwrap --unshare-all --die-with-parent --new-session --clearenv \
        --setenv PATH /usr/bin --setenv HOME /tmp --setenv TMPDIR /tmp --setenv LANG C.UTF-8 \
        --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
        --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run \
        --ro-bind "$drivers" /drivers --ro-bind "$worker" /inputs/worker --chdir /tmp python3 -IB - <<'PY'
import json
from pathlib import Path
import sys

sys.path.insert(0, '/drivers')
import upload_new_in_place as flat
import upload_new_recursive as deep

result = {'flat': flat.trial(Path('/tmp/flat'), shipping=False, expect_older=False)}
for count in (256, 1024):
    result[str(count)] = deep.trial(Path('/tmp') / str(count), shipping=False, previous=False, count=count)
result['boundaries'] = flat.boundaries.run(Path('/inputs/worker'), Path('/tmp/boundaries'))
print(json.dumps(result, indent=2))
PY
fi
