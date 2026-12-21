#!/usr/bin/env bash
# Offline Linux x64 only. Rebuild the Windows x64 application pair without a prior Windows archive.
set -euo pipefail
umask 077
[[ $# == 4 && $(uname -sm) == 'Linux x86_64' ]] || {
    echo 'Usage: public_pair.sh KIT RUST_HOST TOOL_INPUTS NEW_OUTPUT' >&2
    exit 2
}
kit=$(realpath -e -- "$1")
host=$(realpath -e -- "$2")
tools=$(realpath -e -- "$3")
mkdir -- "$4"
out=$(realpath -e -- "$4")
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin \
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
    --tmpfs /tmp --tmpfs /scratch --ro-bind "$kit" /kit --ro-bind "$host" /host \
    --ro-bind "$tools/llvm.tar.xz" /inputs/llvm.tar.xz \
    --ro-bind "$tools/x86_64.tar.xz" /inputs/x86_64.tar.xz \
    --bind "$out" /out --chdir /scratch -- /bin/bash -euo pipefail <<'OFFLINE'
umask 077
export PATH=/host/bin:/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp CARGO_NET_OFFLINE=true
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
python3.13 -IB -c 'import socket; assert {name for _, name in socket.if_nameindex()} == {"lo"}'
sha256sum --strict -c - <<'SUMS'
84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808  /host/bin/cargo
5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0  /host/bin/rustc
e6a0cca77776ff3fcb87d1687af25a3cfd4ead02773a4b6b38de9cda4137949d  /kit/SHA256SUMS
SUMS
(cd /kit && sha256sum --strict -c SHA256SUMS)
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
git init --quiet --template= project
cd project
printf '%s\n' "$revision" > .git/shallow
git index-pack --stdin < /kit/project.pack
git checkout --quiet --detach "$revision"
git fsck --full --no-dangling
git apply /kit/base64-recipient.patch
git apply /kit/fixture-recipient.patch
git apply --include=tools/rust-qa/gui/startup/vendor.py /kit/linux-fixtures.patch
tar -xf /kit/projected.tar
mkdir tools/rust-qa/gui/artifacts
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
python3.13 -B tools/rust-qa/workspace_sources.py x86_64-unknown-linux-gnu > /dev/null
python3.13 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
python3.13 -B tools/rust-qa/native-notice-input.py cache
sha256sum --strict -c - <<'SUMS'
adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7  artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry-sources.json
8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937  artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/source-manifest.json
SUMS
python3.13 -IB tools/rust-qa/prototype/gnullvm.py build x64 "$revision" /inputs /scratch/work /out
cd /out
sha256sum --strict -c - <<'SUMS'
5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee  prototype-desktop/immich-folder-watch.exe
9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33  prototype-worker/immich-folder-watch-worker.exe
SUMS
OFFLINE
