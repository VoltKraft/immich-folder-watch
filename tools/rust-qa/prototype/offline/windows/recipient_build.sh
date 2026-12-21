#!/usr/bin/env bash
# Private e2845a6c trial. Use a fresh, disconnected Linux x64 namespace per command.
set -euo pipefail
umask 077
case "${1:-}" in
    x64|arm64|package) mode=$1 ;;
    *) exit 2 ;;
esac
[[ $# == 1 && $(uname -sm) == 'Linux x86_64' && -z $(ls -A /scratch) ]]
export PATH=/host/bin:/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/tmp CARGO_NET_OFFLINE=true
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
cd /scratch
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
python3.13 -IB -c 'import socket; assert {name for _, name in socket.if_nameindex()} == {"lo"}'
sha256sum --strict -c - <<'SUMS'
84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808  /host/bin/cargo
5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0  /host/bin/rustc
da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a  /inputs/filtered.tar
SUMS
mkdir kit
tar -xf /inputs/filtered.tar -C kit
python3.13 -IB kit/replay.py --work /scratch/rebuild
git -C rebuild/project fsck --strict --no-reflogs
sha256sum --strict -c - <<'SUMS'
04c83efc1ddbbf5caee4b4cab0bb50d49bbd422090ae215c416c9f69cad5122f  rebuild/worker-sources.json
d0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81  rebuild/sources.json
SUMS
cd rebuild/project
[[ $(git rev-parse HEAD) == "$revision" && $(git rev-list --count HEAD) == 1 ]]
if [[ $mode == package ]]; then
    ln -s /host artifacts/rust/toolchain
    export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
    python3.13 -B tools/rust-qa/native-notice-input.py cache
    review=artifacts/rust/combined-profile/runs/candidate
    python3.13 -B tools/rust-qa/combined-profile/run.py --output "$review"
    echo "f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2  $review/inventory.json" | sha256sum --strict -c -
    python3.13 -IB /inputs/recipient_package.py
else
    # The archived builder derives PATH from the directory of cargo.
    mkdir /tmp/wrapper
    printf '%s\n' '#!/bin/sh' 'export CARGO_BUILD_JOBS=2' 'exec /host/bin/cargo "$@"' > /tmp/wrapper/cargo
    chmod +x /tmp/wrapper/cargo
    ln -s /host/bin/rustc /tmp/wrapper/rustc
    export PATH="/tmp/wrapper:$PATH"
    mkdir "/out/$mode"
    python3.13 -IB tools/rust-qa/prototype/gnullvm.py build "$mode" "$revision" /inputs /scratch/work "/out/$mode"
fi
