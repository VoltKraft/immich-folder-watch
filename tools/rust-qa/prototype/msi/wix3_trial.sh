#!/usr/bin/env bash
# Run on Debian x86_64 as an unprivileged user. Discard all compiler products on exit.
set -euo pipefail
umask 077
recipe=$(dirname "$(realpath "$0")")
inputs=$(realpath "${1:?directory with verified toolchain archives}")
stage=$(realpath "${2:?directory from wix3_sources.py}")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
(
  cd "$inputs"
  sha256sum --strict -c - <<'SUM'
cd3427e48ff697ab89292e886a9bfd213a8123db487f690270e763e510f54f89  mono.deb
SUM
  sha512sum --strict -c - <<'SUM'
51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b  dotnet.tar.gz
SUM
  mkdir "$tmp/sdk"
  tar --no-same-owner -xzf dotnet.tar.gz -C "$tmp/sdk" \
    ./dotnet ./host/fxr/10.0.12/ ./shared/Microsoft.NETCore.App/10.0.12/ \
    ./packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/ ./sdk/10.0.401/Roslyn/bincore/ \
    ./sdk/10.0.401/{System.CodeDom,System.Reflection.MetadataLoadContext}.dll \
    ./LICENSE.txt ./ThirdPartyNotices.txt
  dpkg-deb --fsys-tarfile mono.deb | tar --no-same-owner -xf - -C "$tmp" \
    ./usr/lib/mono/2.0-api/{mscorlib,System,System.Xml,System.Configuration,System.Core,System.Data,System.Windows.Forms}.dll \
    ./usr/share/doc/mono-devel/copyright
)
mounts=(--ro-bind "$tmp/sdk" /sdk --ro-bind "$tmp/usr/lib/mono/2.0-api" /mono)
for file in wix3_sources.py wix3_compare.cs wix3_build.sh; do
  mounts+=(--ro-bind "$recipe/$file" "/recipe/$file")
done
if [[ -d "$stage/comparison" ]]; then
  mounts+=(--ro-bind "$stage/comparison" /comparison)
fi
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --ro-bind /usr /usr --ro-bind /etc/ld.so.cache /etc/ld.so.cache \
  --ro-bind /etc/alternatives /etc/alternatives --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
  --tmpfs /tmp --tmpfs /work --ro-bind "$stage/sources" /src "${mounts[@]}" \
  --chdir /work /bin/bash /recipe/wix3_build.sh
