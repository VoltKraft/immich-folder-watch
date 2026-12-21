# Rebuilding the five Windows x64 images from public inputs

For product `e2845a6cfe4b4f342c2170cfa41317ab2933a243` the Linux
source preparation also supplies the Windows application sources.
**All five x64 images matched the [original image digests](windows-recipient-e2845a6c.md#rebuild-the-support-files).**
The December 21 Cloud build had no previous Windows source kit,
compiler receipt, payload, MSI or Windows installation. No target
program ran. The [x64 installer procedure](windows-installer-public-e2845a6c.md)
extends this check through packaging without an original QA archive.
For both architectures keep the separate [payload checks](windows-payloads-e2845a6c.md).

## Prepare the tools

Use a new disposable Debian 13 x64 account, Python 3.13, Bash,
Bubblewrap with unprivileged namespaces, Git, GNU coreutils, curl,
tar, xz, unzip, binutils and a C compiler. Allow 16 GiB of memory
and enough temporary space for both application builds. Use private
absolute paths without spaces. Run [the first preparation block](linux-public-e2845a6c.md#prepare-without-producer-access)
with a verified review commit containing [public_pair.sh](../../tools/rust-qa/prototype/offline/windows/public_pair.sh).
Keep `area` and `qa` in that shell. While still online obtain the
[Rust distribution and targets](../../rust/toolchain-inputs.json)
and [LLVM-MinGW](../../tools/rust-qa/prototype/gnullvm-inputs.json).

```bash
set -euo pipefail
umask 077
cd "$area/observer"
bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu
host=$PWD/artifacts/rust/toolchain
kit=$area/kit
std=$area/targets
python3 -IB tools/rust-qa/prototype/gnullvm.py fetch x64 "$std"
dist=https://static.rust-lang.org/dist/2026-11-12
for cpu in x86_64 aarch64; do
    target=$cpu-pc-windows-msvc
    curl -q -fsSL --proto '=https' --proto-redir '=https' --retry 3 \
       "$dist/rust-std-1.100.0-$target.tar.xz" -o "$std/$target.tar.xz"
done
(cd "$std" && sha256sum --strict -c - <<'SUMS'
685fe68603036a9726d42ddc287ea8d15a42b50e538018efdd1b4a39dd427fd6  aarch64-pc-windows-msvc.tar.xz
24ad2f28791e08a573b9c7df5efa3ace884eecd1fa7e7f5b62c65f4b49bb4532  x86_64-pc-windows-msvc.tar.xz
5e63b95c73bd783864b4350792c27292d67aab8e3033bf49381d0e55ef4384cf  x86_64.tar.xz
7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz
SUMS
)
```

The Cloud build used already provisioned tools. A separate anonymous
download verified all five archives. Of 98 regular files in `bin`
and `lib`, 92 matched the existing host installation byte for byte.
Only the installation log and five component manifests differed. The
support trial repeated with the fresh tools produced identical results.

Disconnect and run the second preparation block from the Linux guide.
Keep the eight verified files and their manifest separate from the raw
downloads. Use an empty home and the verified host installation. The
builds mount specific inputs read-only and use new temporary filesystems.

## Build the editor and worker

```bash
cd "$area/observer"
bash tools/rust-qa/prototype/offline/windows/public_pair.sh \
  "$kit" "$host" "$std" "$area/pair"
(cd "$area/pair" && sha256sum prototype-{desktop,worker}/*)
```

The script checks the manifest pin before reading any archive. It
restores one Git revision and applies the reduced source readers,
including the Windows compiler change. The two source records must
match before compilation. The [regular compiler](../../tools/rust-qa/prototype/gnullvm.py)
checks both links again, including imports, retained inputs and the
relinked images. Stop at any mismatch. Use a new output path for
every attempt. Keep the new records separate from packaging records.

| File in the new output | SHA-256 |
| --- | --- |
| `prototype-desktop/compiler.json` | `5c8e977e8ab6606f5b476831cc8aa39e175045d41d8023a144fe5828d7212a00` |
| `prototype-desktop/immich-folder-watch.exe` | `5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee` |
| `prototype-worker/build.json` | `02cde23f0ebc8ab5070327da14e7488ea94909d7edd54e074bd15783b9dacfc5` |
| `prototype-worker/immich-folder-watch-worker.exe` | `9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33` |

The two image digests are mandatory. The JSON hashes above identify
the earlier `e14886e9` observer with `/scratch/work`. The current
launcher uses the [original hosted path](windows-installer-public-e2845a6c.md#what-changed-in-the-application-build).
Use its new record hashes for current runs. After the build we checked all five output hashes against
[compiler archive 17383142075](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17383142075)
using the private inventory. Both applications passed the original
[normalized comparison](windows-payloads-e2845a6c.md#what-is-reproducible)
with the [reduced registry check](windows-fixtures-e2845a6c.md).
All 395 editor imports and 274 worker imports matched, including
96 and 57 UCRT imports respectively.

Both object lists changed order. All 178 editor inputs and 39 object
hashes agreed. The editor recorded the reduced registry digest.
Of 184 worker inputs only `libring-dd52fd1e0f98fbed.rlib` differed.
Twelve of 61 object hashes differed, all in that library. The object
names, owning archives and mapped byte counts matched throughout.
Those differences were observed in the earlier path control. Using
the original work path reproduced all intermediate hashes and both
object lists. Preserve both sets of records.

## Check the support files separately

Use the same shell and the same absolute paths. This block needs
only the Git pack, host compiler and two Rust target archives.
The [metadata reader](../../tools/rust-qa/prototype/msi/rebuild_imports.py)
extracts `core` and `compiler_builtins` metadata and checks the Rust
license. The project generates named imports. The message DLL uses
the project serializer and the Rust linker. The temporary outputs
disappear when the namespace exits.

```bash
set -euo pipefail
umask 077
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
  --tmpfs /tmp --tmpfs /work --ro-bind "$kit/project.pack" /project.pack \
  --ro-bind "$host" /work/artifacts/rust/toolchain \
  --ro-bind "$std/x86_64-pc-windows-msvc.tar.xz" /std/x86_64-pc-windows-msvc.tar.xz \
  --ro-bind "$std/aarch64-pc-windows-msvc.tar.xz" /std/aarch64-pc-windows-msvc.tar.xz \
  --setenv HOME /tmp --setenv PATH /usr/bin:/bin --setenv LANG C.UTF-8 \
  --chdir /work -- /bin/bash -euo pipefail <<'OFFLINE'
echo 'c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  /project.pack' | sha256sum --strict -c -
rev=e2845a6cfe4b4f342c2170cfa41317ab2933a243
git init --quiet --template=
echo "$rev" > .git/shallow
git index-pack --stdin < /project.pack
git checkout --quiet --detach "$rev"
git fsck --full --no-dangling
python3.13 -IB tools/rust-qa/prototype/msi/test_named_imports.py --cross-link /std
python3.13 -IB - <<'PY'
from pathlib import Path
import runpy, subprocess, tempfile
msg = runpy.run_path('tools/rust-qa/platform-logs/build_message_dll.py')
linker = Path('artifacts/rust/toolchain/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld').resolve()
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'Messages.res').write_bytes(msg['resource'](Path(msg['SOURCE']).read_bytes()))
    subprocess.run([linker, *msg['command'](msg['TARGET'])[1:]], cwd=folder, check=True)
    data = (folder / msg['DLL']).read_bytes()
    print(msg['inspect'](data))
    value = msg['describe'](data)['sha256']
    assert value == msg['IMAGES']['x64']
    print(msg['DLL'], value)
PY
OFFLINE
```

Expect identical first and second builds of the starter and guard on
both targets. The x64 message resource has no imports or entry point,
language 1033 and message ID 1. ARM64 remains experimental.

| Target and file | SHA-256 |
| --- | --- |
| x64 `Start-Immich-Folder-Watch.exe` | `a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7` |
| x64 `process-guard.dll` | `89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657` |
| arm64 `Start-Immich-Folder-Watch.exe` | `26beb2d3699ce1afd084b5892c7817d3e4901110abb289c2b42414e065864824` |
| arm64 `process-guard.dll` | `1b979007911649f233ae30d73dbdfc55afaf54906539c42f63b07735b1a534e4` |
| x64 `ImmichFolderWatchMessages.dll` | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |

## Compare the dependency archives

As a separate control run this after the [Linux trial](linux-public-e2845a6c.md#disconnected-ubuntu-vm)
in its restored product directory. Allow 512 MiB for a temporary TAR.
The Debian check reproduced all 8,017 worker and 20,838 desktop entries
of the [reduced Windows variant](windows-fixtures-e2845a6c.md).

```bash
cd "$HOME/trial"
python3 -IB - <<'PY'
from pathlib import Path
import sys, tempfile, tarfile
sys.path.insert(0, 'tools/rust-qa/prototype/offline')
import kit
root = Path('artifacts/rust')
desktop = root / 'gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
worker = root / 'workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937'
assert kit.digest(desktop / 'registry-sources.json') == 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
assert kit.digest(worker / 'source-manifest.json') == worker.name
for name, folder, expected in (
    ('worker', worker / 'vendor', 'e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43'),
    ('desktop', desktop / 'registry/src/reviewed', '5386750a87a5c09946bc50a85b48f513e7f90c524347c0c73bdf397f37177318')):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / (name + '-vendor.tar')
        kit.archive(folder, path)
        with tarfile.open(path, mode='r:') as archive:
            members = archive.getnames()
        print(name, len(members), path.stat().st_size, kit.digest(path), flush=True)
        assert kit.digest(path) == expected
PY
```

## What this establishes

The [Microsoft product review](microsoft-operator-e2845a6c.md#windows-product)
now has a second build path for these five images without Visual Studio,
the Windows SDK or WiX. Keep the MinGW, Rust and Windows binding notices,
the reviewed link inputs and the system UCRT checks. This result grants
no rights over historical Microsoft tools or test programs. WiX still
has its own [operator evidence](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
and source requirements.

**Not run in this trial** were MSI binding, external recipient delivery,
the [modified build](windows-modifications-e2845a6c.md) and the [local
Windows x64 tests](candidate-e2845a6c.md#windows-x64). Record actual
access dates, conditions, costs, assistance, failures and the installed
result independently. Preserve the exact sources and instructions
under the [source delivery procedure](source-duties-e2845a6c.md).
