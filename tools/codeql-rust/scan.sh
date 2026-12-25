#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
    echo "Usage: bash tools/codeql-rust/scan.sh BUNDLE TARGET NEW_DIRECTORY PR_HEAD_SHA" >&2
    exit 2
fi
bundle=$(realpath "$1")
target=$2
work=$(realpath -m "$3")
revision=$4
case "$target" in
    x86_64-unknown-linux-gnu|x86_64-pc-windows-msvc) analysis_ram=6000 ;;
    *) echo "Unsupported analysis target $target" >&2; exit 2 ;;
esac
root=$(git rev-parse --show-toplevel)
if [[ ! $revision =~ ^[0-9a-f]{40}$ || $(git rev-parse HEAD) != "$revision" ]]; then
    echo "The checkout must match the requested PR head" >&2
    exit 1
fi
python3 -B -m unittest discover -s "$root/tools/codeql-rust"
mkdir "$work"
mkdir "$work/source" "$work/results"
out="$work/results"
export RUSTUP_TOOLCHAIN=1.99.0
export CARGO_HOME="${CARGO_HOME:-$work/cargo-home}"
digest=141e6eb4e99c8498a1258e282e6f7b59c747b4b1a7eabc7cbf7d1aa92792edf0
printf '%s  %s\n' "$digest" "$bundle" | sha256sum --check | tee "$out/bundle-check.txt"
tar --zstd -xf "$bundle" -C "$work"
cli="$work/codeql/codeql"
"$cli" version --format=json > "$out/codeql-version.json"
rustc -vV > "$out/analysis-rustc.txt"
grep -Fx 'commit-hash: b940084d7eb6a299eb4bfeb8e34901bc051e7ac4' "$out/analysis-rustc.txt"
python3 -B "$root/tools/rust-qa/workspace_sources.py" "$target" --fetch --output "$out/workspace-sources.json" > "$out/source-preparation.log"
git archive --format=tar "$revision" rust tools/rust-qa/yaml/{Cargo.toml,Cargo.lock,src} \
    tools/rust-qa/gui/src/tray-icon.argb \
    packaging/flatpak/icons/512x512/apps/io.github.voltkraft.immich-folder-watch.png | tar -x -C "$work/source"
python3 -B "$root/tools/codeql-rust/stage.py" "$work/source" "$target" --fetch > "$out/desktop-sources.json"
cd "$work/source"
export CARGO_NET_OFFLINE=true
"$cli" database create "$work/db" --language=rust --build-mode=none --source-root="$work/source" \
    --extractor-option="cargo_target=$target" --threads=2 --ram=3000 --common-caches="$work/cache" 2>&1 | tee "$out/extraction.log"
"$cli" database analyze "$work/db" codeql/rust-queries@0.1.47:codeql-suites/rust-security-extended.qls \
    --format=sarifv2.1.0 --output="$out/results.sarif" --sarif-add-baseline-file-info \
    --print-diagnostics-summary --no-download --threads=2 --ram="$analysis_ram" --common-caches="$work/cache" 2>&1 | tee "$out/analysis.log"
"$cli" query run "$root/tools/codeql-rust/coverage.ql" --database="$work/db" --output="$work/coverage.bqrs" \
    --threads=2 --ram=3000 --common-caches="$work/cache" --no-default-compilation-cache
"$cli" bqrs decode "$work/coverage.bqrs" --format=csv --output="$out/coverage.csv"
# The consistency diagnostic reports a count without source locations.
# Keep its witnesses alongside the unmodified SARIF in the failed run.
if jq -e 'any(.runs[].invocations[].toolExecutionNotifications[];
    .descriptor.id == "rust/diagnostics/type-inference-consistency-counts" and
    .level == "error" and .message.text == "Non-unique certain type information")' "$out/results.sarif" >/dev/null; then
    "$cli" query run "$root/tools/codeql-rust/non_unique.ql" --database="$work/db" --output="$work/non-unique.bqrs" \
        --threads=2 --ram="$analysis_ram" --common-caches="$work/cache" --no-default-compilation-cache
    "$cli" bqrs decode "$work/non-unique.bqrs" --format=csv --output="$out/non-unique.csv"
fi
python3 "$root/tools/codeql-rust/verify.py" "$work" "$revision" "$target" "$digest"
