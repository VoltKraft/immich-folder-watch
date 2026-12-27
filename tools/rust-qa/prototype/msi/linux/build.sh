#!/usr/bin/env bash
# Build one private product from a full clean checkout on Linux x86-64.
set -euo pipefail
umask 077
if [[ $# != 7 || $3 != --offline || ( $1 != x64 && $1 != arm64 ) ]]; then
    echo 'Usage: build.sh ARCH NEW_WORK_DIRECTORY --offline ORIGINALS_TAR RUST_CACHE LLVM_INPUTS WRITER_CARGO_HOME' >&2
    exit 2
fi
arch=$1
work=$(realpath -m -- "$2")
llvm=$(realpath -e -- "$6")
if [[ $(uname -sm) != 'Linux x86_64' || "$work" =~ [[:space:],] || "$work" == "$PWD"/* ]]; then
    echo 'Use Linux x86-64 and an external work path without spaces or commas' >&2
    exit 2
fi
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1 CARGO_NET_OFFLINE=true
test "$(git rev-parse --show-toplevel)" = "$PWD"
test "$(git rev-parse --is-shallow-repository)" = false
test -z "$(git status --porcelain --ignored)"
for tool in python3 zip 7z msiinfo; do
    command -v "$tool" >/dev/null
done
mkdir -- "$work"
revision=$(git rev-parse HEAD)
qa=tools/rust-qa
proto=$qa/prototype
msi=$proto/msi
python3 -IB "$msi/linux/cache.py" "$arch" "$revision" "$4" "$5" "$7" "$work/writer-cache"
bash "$qa/install-toolchain.sh" x86_64-unknown-linux-gnu
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
CARGO_HOME="$work/writer-cache" CARGO_TARGET_DIR="$work/writer" \
    cargo build --release --frozen --manifest-path tools/rust-msi/Cargo.toml
writer="$work/writer/release/ifw-msi"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
compiled="$work/compiled"
python3 -IB "$msi/linux_support.py" "$arch" "$revision" "$compiled" > "$work/linux-support.json"

mkdir -p "$qa/gui/artifacts"
python3 -B "$qa/workspace_sources.py" x86_64-unknown-linux-gnu \
    --output "$compiled/prototype-worker/sources.json" > /dev/null
python3 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
python3 -B "$qa/native-notice-input.py" cache
inventory=artifacts/rust/combined-profile/runs/candidate
python3 -B "$qa/combined-profile/run.py" --output "$inventory"
python3 -IB "$proto/gnullvm.py" build "$arch" "$revision" "$llvm" "$work/gnu-build" "$compiled"
for role in desktop worker; do
    zip -qj "$work/$role.zip" "$compiled/prototype-$role/"*
done
for directory in payload repeat; do
    python3 -B "$proto/package.py" "windows-$arch" --desktop "$work/desktop.zip" --worker "$work/worker.zip" \
        --notices "$inventory/inventory.json" --output "$work/$directory"
done
package="immich-folder-watch-windows-$arch.zip"
cmp "$work/payload/$package" "$work/repeat/$package"
cp -r "$compiled"/{message-resource,process-guard} "$work/payload/"
if [[ $arch == x64 ]]; then
    python3 -B "$proto/offline/windows/kit.py" --candidate-revision "$revision" \
        --desktop "$work/desktop.zip" --worker "$work/worker.zip" --repeat-package "$work/repeat/$package" \
        --package "$work/payload/$package" --output "$work/windows-x64-sources.tar"
    tar -xOf "$work/windows-x64-sources.tar" reference/portable-package.json > "$work/payload/windows-package.json"
fi
driver=(python3 -IB "$msi/linux.py" "$arch" "$revision" "$work/payload" "$writer" "$work/linked")
"${driver[@]}"
"${driver[@]}" --verify
(cd "$work/linked" && sha256sum --strict --check SHA256SUMS)
