#!/usr/bin/env bash
# Compile the Windows applications on Linux. Only host tools run here.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../../../.."
root=$PWD
case "${3:-both}" in
    x64) arches=(x86_64) ;;
    arm64) arches=(aarch64) ;;
    both) arches=(x86_64 aarch64) ;;
    *) exit 2 ;;
esac
case "${5:-product}" in
    product) roles=(worker desktop) ;;
    notebook|workspace|upgrade) [[ $3 == x64 ]] || exit 2; roles=("$5") ;;
    *) exit 2 ;;
esac
export PATH="$root/artifacts/rust/toolchain/bin:$PATH"
host=$(dirname "$(command -v cargo)")
root=${4:-$root}
if [[ ${roles[0]} == upgrade ]]; then
    host="$root/artifacts/rust/toolchain/bin"
fi
inputs=$(realpath "${1:?Supply the checked input directory}")
work=$(realpath "${2:?Supply an empty private work directory}")
if [[ "$work" =~ [[:space:],] || -n "$(ls -A "$work")" ]]; then
    echo 'Expected an empty, space-free work directory without commas' >&2
    exit 1
fi
cd "$inputs"
echo '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz' | sha256sum --strict -c -
for arch in "${arches[@]}"; do
    case "$arch" in
        x86_64) pin=5e63b95c73bd783864b4350792c27292d67aab8e3033bf49381d0e55ef4384cf ;;
        aarch64) pin=eec5ef64f34ff96f286349a7dc0add7c946a4a69cb02a960dd6016996c600d5f ;;
    esac
    echo "$pin  $arch.tar.xz" | sha256sum --strict -c -
done
mkdir "$work"/{home,llvm,sysroot}
tar -xJf llvm.tar.xz --strip-components=1 -C "$work/llvm"
for arch in "${arches[@]}"; do
    tar -xJf "$arch.tar.xz" --strip-components=2 -C "$work/sysroot" --wildcards '*/rust-std-*/lib/rustlib/*'
done
export PATH="$host:/usr/bin:/bin:$work/llvm/bin"
export HOME="$work/home" CARGO_HOME="$work/home/cargo" CARGO_TARGET_DIR="$work/target"
export CARGO_BUILD_JOBS=4 CARGO_NET_OFFLINE=true
registry="$root/artifacts/rust/gui-registry/adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7/registry/src/reviewed"
for arch in "${arches[@]}"; do
    target=$arch-pc-windows-gnullvm
    key=${target//-/_}
    cc="$work/llvm/bin/$arch-w64-mingw32-clang"
    export "CC_$key=$cc" "AR_$key=$work/llvm/bin/$arch-w64-mingw32-ar"
    export "CARGO_TARGET_${key^^}_LINKER=$cc"
    flags="--sysroot=$work/sysroot -Cdebuginfo=0 --remap-path-prefix=$root=/ifw/source --remap-path-prefix=$work/target=/ifw/cargo-target"
    if [[ ${roles[0]} == workspace ]]; then
        cd "$root"
        # Build tests and the release snapshot reader. No test programs run on the host.
        exec env -i PATH="$PATH" HOME="$HOME" LC_ALL=C.UTF-8 CARGO_NET_OFFLINE=true \
            CARGO_HOME="$CARGO_HOME" CARGO_TARGET_DIR="$CARGO_TARGET_DIR" CARGO_BUILD_JOBS=2 \
            CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 \
            "CC_$key=$cc" "AR_$key=$work/llvm/bin/$arch-w64-mingw32-ar" \
            "CARGO_TARGET_${key^^}_LINKER=$cc" \
            "CARGO_TARGET_${key^^}_RUSTFLAGS=$flags -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none" \
            "${CROSS_PYTHON:-python3}" -IB tools/rust-qa/windows-local/workspace.py build-llvm "$inputs" "$work"
    fi
    for role in "${roles[@]}"; do
        out="$work/$arch-$role"
        if [[ $role == notebook ]]; then
            out="$work"
            export CARGO_BUILD_JOBS=2
        else
            mkdir "$out"
        fi
        export "CARGO_TARGET_${key^^}_RUSTFLAGS=$flags"
        args=(--frozen --target "$target" --release --message-format=json-render-diagnostics)
        cd "$root"
        if [[ $role == upgrade ]]; then
            export CARGO_BUILD_JOBS=2
            cd rust
            args+=(-p immich-folder-watch --bin immich-folder-watch-upgrade)
        elif [[ $role == worker ]]; then
            cd rust
            args+=(-p immich-folder-watch --bin immich-folder-watch-worker)
            if [[ $arch == aarch64 ]]; then
                # The worker vendor only carries metadata for this target. Keep the lock,
                # SQLite flags and reviewed patches, adding just the full GUI copy.
                vendor="$root/artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/vendor"
                extra=windows_aarch64_gnullvm-0.52.6
                export "CARGO_TARGET_${key^^}_RUSTFLAGS=$flags --remap-path-prefix=$work/vendor=/ifw/vendor"
                mkdir "$work/vendor"
                for dir in "$vendor"/*; do
                    [[ ${dir##*/} != "$extra" ]] || dir="$registry/$extra"
                    ln -s "$dir" "$work/vendor/"
                done
                args+=(--config "source.reviewed-workspace.directory=\"$work/vendor\"")
            fi
        else
            if [[ $role == notebook ]]; then
                python3 -IB tools/rust-qa/desktop-consumer/graph.py "$target" --registry "$registry" > "$out/graph.json"
                args+=(--manifest-path tools/rust-qa/desktop-consumer/Cargo.toml --bin job-notebook)
            else
                args+=(--manifest-path rust/desktop/Cargo.toml --bin immich-folder-watch)
            fi
            args+=(--config 'source.crates-io.replace-with="reviewed-gui"'
                   --config "source.reviewed-gui.directory=\"$registry\"")
        fi
        echo "Compiling $role for $target"
        cargo rustc "${args[@]}" -- \
            "-Clink-arg=-Wl,--reproduce=$out/link.tar,-Map,$out/link.map" -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none \
            -Clink-arg=-Wl,--verbose > "$out/cargo.jsonl" 2> "$out/compile.log" || {
                tail -30 "$out/compile.log" >&2
                exit 1
            }
        test -s "$out/link.tar" && test -s "$out/link.map" || exit 1
    done
done
