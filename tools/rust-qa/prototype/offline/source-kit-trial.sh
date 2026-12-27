#!/usr/bin/env bash
# Private offline source trial. Use only after the normal Cloud input checks.
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home" CARGO_NET_OFFLINE=true
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_BUILD_JOBS=3
qa=tools/rust-qa/prototype/offline
base=$PWD/artifacts/rust
gui=$base/gui-registry/6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac/registry
worker=$base/workspace-sources/e254e358221d4d1b10b59d963b6ff58f6d6b1365f9988ae6fe828efd1515dde6/vendor
d=$(mktemp -d)
echo "Private source trial directory $d"
export CARGO_TARGET_DIR="$d/target"
python3 -IB "$qa/source_kit_trial.py" "$gui/cache/reviewed" "$d/reduced" > "$d/receipt.json"
for role in worker desktop; do
    registry=$worker
    if [[ $role == desktop ]]; then registry=$gui/src/reviewed; fi
    mkdir "$d/$role"
    for src in "$registry"/*; do
        name=${src##*/}
        if [[ -d "$d/reduced/$name" ]]; then src=$d/reduced/$name; fi
        ln -s "$src" "$d/$role/$name"
    done
done
worker_args=(--frozen --config "source.reviewed-workspace.directory=\"$d/worker\"")
desktop_args=(--frozen --manifest-path rust/desktop/Cargo.toml --config 'source.crates-io.replace-with="trial"' --config "source.trial.directory=\"$d/desktop\"")
(cd rust && cargo check "${worker_args[@]}" --workspace --all-targets --message-format=json > "$d/worker.jsonl")
cargo check "${desktop_args[@]}" --all-targets --message-format=json > "$d/desktop.jsonl"
python3 -IB - "$d" <<'PYTHON'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
for role in ('worker', 'desktop'):
    expected = {'libc-0.2.191': ['default', 'std']}
    if role == 'desktop':
        expected.update({'libm-0.2.16': ['arch', 'default'], 'quick-xml-0.41.0': ['default']})
    for line in (root / (role + '.jsonl')).read_text().splitlines():
        item = json.loads(line)
        if item['reason'] != 'compiler-artifact' or item['target']['kind'] != ['lib']:
            continue
        path = Path(item['manifest_path']).resolve()
        name = path.parent.name
        if name in expected:
            assert path == root / 'reduced' / name / 'Cargo.toml'
            assert not item['fresh'] and item['features'] == expected.pop(name)
    assert not expected
PYTHON
cargo test "${desktop_args[@]}" -- --test-threads=2
(cd rust && CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER="env TMPDIR=/dev/shm" \
    cargo test "${worker_args[@]}" -p immich-folder-watch --lib -- --test-threads=1 --skip linux_legacy::tests::)
cargo test --frozen --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml \
    --config 'source.crates-io.replace-with="trial"' --config "source.trial.directory=\"$d/desktop\""
