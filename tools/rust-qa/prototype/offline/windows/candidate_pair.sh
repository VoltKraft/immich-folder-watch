#!/usr/bin/env bash
# From the restored project root, inside a disposable disconnected Linux x64 guest.
set -euo pipefail
umask 077
mode=reduced
arch=x64
if [[ ${1:-} == --regular-tar || ${1:-} == --regular-arm64-tar ]]; then
    if [[ $1 == --regular-arm64-tar ]]; then arch=arm64; fi
    mode=regular
    shift
fi
if [[ $# != 3 || $(uname -sm) != 'Linux x86_64' ]]; then
    echo 'Usage: candidate_pair.sh [--regular-tar|--regular-arm64-tar] PROJECT DOWNLOADS_OR_TAR NEW_OUTPUT' >&2
    exit 2
fi
project=$(realpath -e -- "$1")
cache=$(realpath -e -- "$2")
output=$(realpath -m -- "$3")
qa=tools/rust-qa/prototype/offline
export PATH=/host/bin:/usr/bin:/bin LC_ALL=C.UTF-8 CARGO_NET_OFFLINE=true
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
python3.13 -IB -c 'import socket; assert {name for _, name in socket.if_nameindex()} == {"lo"}'
test -z "$(git status --porcelain --ignored)"
test "$(git rev-list --count HEAD)" = 1
revision=$(git rev-parse HEAD)
sha256sum --strict -c - <<'SUMS'
84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808  /host/bin/cargo
5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0  /host/bin/rustc
7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  /inputs/llvm.tar.xz
SUMS
if [[ $arch == arm64 ]]; then
    sha256sum --strict -c - <<'SUMS'
eec5ef64f34ff96f286349a7dc0add7c946a4a69cb02a960dd6016996c600d5f  /inputs/aarch64.tar.xz
SUMS
else
    sha256sum --strict -c - <<'SUMS'
5e63b95c73bd783864b4350792c27292d67aab8e3033bf49381d0e55ef4384cf  /inputs/x86_64.tar.xz
SUMS
fi
python3.13 -IB - "$qa" "$project" "$cache" "$mode" <<'PY'
from pathlib import Path
import hashlib
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import candidate_project as project

root, cache = map(Path, sys.argv[2:4])
records = project.inspect(root)
if sys.argv[4] == 'regular':
    import candidate_receipt
    expected = candidate_receipt.linux_input_pin(project.head())
    pin = project.inputs.base.STAGED
    if (Path(sys.argv[1]) / 'kit_fixtures.py').is_file():
        import kit_fixtures
        pin = kit_fixtures.STAGED
    with cache.open('rb') as stream:
        if expected != pin or hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError('Different regular dependency TAR')
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r:') as tar:
            tar.extractall(filter='data')
else:
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        archive = scratch / 'projected.tar'
        project.inputs.reconstruct(cache, records, scratch, archive)
        with tarfile.open(archive, 'r:') as tar:
            tar.extractall(filter='data')
PY
gui=5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02
cache_dir=$gui
if [[ -f $qa/kit_fixtures.py ]]; then
    gui=adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7
    cache_dir=$gui
elif [[ $mode == reduced ]]; then
    if [[ -f $qa/kit_base64.py ]]; then
        git apply "$qa/windows/candidate-fixtures.patch"
        git apply --include=tools/rust-qa/gui/startup/vendor.py --include=tools/rust-qa/prototype/gnullvm.py "$qa/windows/fixture-recipient.patch"
    else
        # The historical observer must supply both filters to the earlier checkout.
        git apply --exclude=tools/rust-qa/prototype/build_linux.py "$qa/base64-recipient.patch"
        git apply "$qa/windows/fixture-recipient.patch"
    fi
    git apply --include=tools/rust-qa/gui/startup/vendor.py "$qa/linux-fixtures.patch"
    gui=adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7
fi
mkdir tools/rust-qa/gui/artifacts
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
python3.13 -B tools/rust-qa/workspace_sources.py x86_64-unknown-linux-gnu > /dev/null
python3.13 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
python3.13 -B tools/rust-qa/native-notice-input.py cache
sha256sum --strict -c - <<SUMS
$gui  artifacts/rust/gui-registry/$cache_dir/registry-sources.json
8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937  artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/source-manifest.json
SUMS
mkdir -- "$output"
python3.13 -IB tools/rust-qa/prototype/gnullvm.py build "$arch" "$revision" /inputs /home/runner/work/_temp/gnu-build "$output"
(cd "$output" && sha256sum prototype-{desktop,worker}/*)
