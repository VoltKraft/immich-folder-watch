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
SUMS
# Only these two private input sets have been reviewed. Authenticate the TAR
# before extraction and bind each variant to its own pair of source records.
kit_hash=$(sha256sum /inputs/filtered.tar | cut -d' ' -f1)
case "$kit_hash" in
    da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a)
        worker=04c83efc1ddbbf5caee4b4cab0bb50d49bbd422090ae215c416c9f69cad5122f
        sources=d0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81 ;;
    d4cd07858d5a425c27dfa4950544e6f4ab282f308b7cf476e2e8ca8be721a4b9)
        worker=824b282a5e7410b18fa07926621ce515257dbdb61612db9bb541ab99e4c8ba58
        sources=677f3b153a483d6840158c83f43d8dc542473a9c71aa526ff4b92fd2389205b4 ;;
    *) echo "Unexpected Windows source TAR" >&2; exit 1 ;;
esac
echo "Windows source TAR $kit_hash"
mkdir kit
tar -xf /inputs/filtered.tar -C kit
python3.13 -IB kit/replay.py --work /scratch/rebuild
git -C rebuild/project fsck --strict --no-reflogs
printf '%s  rebuild/worker-sources.json\n%s  rebuild/sources.json\n' "$worker" "$sources" | sha256sum --strict -c -
cd rebuild/project
[[ $(git rev-parse HEAD) == "$revision" && $(git rev-list --count HEAD) == 1 ]]
if [[ $mode == package ]]; then
    if [[ -f /scratch/kit/recipient-vendor.json ]]; then
        echo 'dd82a11e80a49694b783d100849b6a2c8bb6478f3bd230d970b04de3e9871ac2  /inputs/recipient_inventory.patch' | sha256sum --strict -c -
        git apply /inputs/recipient_inventory.patch
    fi
    ln -s /host artifacts/rust/toolchain
    export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
    python3.13 -B tools/rust-qa/native-notice-input.py cache
    review=artifacts/rust/combined-profile/runs/candidate
    python3.13 -B tools/rust-qa/combined-profile/run.py --output "$review"
    if [[ -f /scratch/kit/recipient-vendor.json ]]; then
        echo "d64631b3ce4e9cd1b1ddc1f2b88472e2115e6d91826c2095ca5659f3f8f56db4  $review/recipient-trees.json" | sha256sum --strict -c -
        cp "$review/recipient-trees.json" /out/
    fi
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
