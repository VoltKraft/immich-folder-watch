#!/usr/bin/env bash
# Private offline comparison only. Never publish or execute the generated Windows files.
set -euo pipefail
umask 077
if [[ $# != 4 ]]; then
    echo 'Usage: recipient_trial.sh {x64|arm64|package} KIT HOST TRIAL_ROOT' >&2
    exit 2
fi
mode=$1
kit=$(realpath -e -- "$2")
host=$(realpath -e -- "$3")
trial=$(realpath -e -- "$4")
recipe=$(dirname "$(realpath -e -- "$0")")
mounts=(--ro-bind "$kit/filtered.tar" /inputs/filtered.tar --ro-bind "$host" /host
        --ro-bind "$recipe/recipient_build.sh" /recipe.sh)
case "$mode" in
    x64|arm64)
        for file in llvm x86_64 aarch64; do
            mounts+=(--ro-bind "$kit/$file.tar.xz" "/inputs/$file.tar.xz")
        done ;;
    package)
        mounts+=(--ro-bind "$recipe/recipient_package.py" /inputs/recipient_package.py
                 --ro-bind "$(type -P node)" /node --ro-bind "$kit/facts" /inputs/facts)
        if [[ -f $recipe/recipient_inventory.patch ]]; then
            mounts+=(--ro-bind "$recipe/recipient_inventory.patch" /inputs/recipient_inventory.patch)
        fi
        for cpu in x86_64 aarch64; do
            file="$cpu-pc-windows-msvc.tar.xz"
            mounts+=(--ro-bind "$kit/$file" "/inputs/$file")
        done
        for arch in x64 arm64; do
            mounts+=(--ro-bind "$trial/$arch/$arch" "/inputs/$arch")
        done ;;
    *) exit 2 ;;
esac
mkdir "$trial/$mode"
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin \
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
    --tmpfs /tmp --tmpfs /scratch "${mounts[@]}" --bind "$trial/$mode" /out \
    --chdir /scratch -- /bin/bash /recipe.sh "$mode"
