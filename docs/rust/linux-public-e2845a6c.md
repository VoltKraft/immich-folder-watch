# Linux x64 reconstruction from public inputs at e2845a6c

**The reduced Linux source TAR and one-commit Git pack were
reconstructed without the private QA ZIP.** This removes a dependency
on expiring Actions artifacts for this build. The [historical
procedure](linux-fixtures-e2845a6c.md) remains available to compare
original inputs, host versions and access records separately.

## Source checks

On December 21, 2026 the Cloud trial started with an empty cache,
anonymous HTTPS and the ordinary proxy. All 485 downloads matched.
The 486th input was the [archived egui patch](../../tools/rust-qa/gui/upstream/pr-8828.diff)
in the product commit. Retain that file because GitHub can change
abbreviated object IDs in a generated diff. The four locks, GUI text
review and realtime record identify 472 registry files, thirteen GUI
inputs and one hyper-util archive. The [reader](../../tools/rust-qa/prototype/offline/public_inputs.py)
checks the full list of URLs, paths and hashes before fetching and
rechecks the files offline before transforming them.

The eleven regular transformations, the [base64 filter](base64-projection-e2845a6c.md)
and the [two fixture removals](linux-fixtures-e2845a6c.md) reproduced
the same 111,902,720-byte TAR. The other 472 members retained their
input hashes. The acquisition directory still contains the original
promotional material and prebuilt test files. Keep it private and out
of the recipient build. Never execute those fixtures.

A separate Cloud agent fetched only the product commit anonymously.
With Git 2.47.3 and 2.56.1 the 13,631,160-byte pack matched. A new
checkout verified 3,581 Git objects and 3,315 tracked files. Python
3.12 and 3.13 reproduced the same eight-file manifest and stage report.
The local package list from the 2026-12-20 runner was only a reference
for comparison. The generated recipe omits the historical list and its
comparison. It retains `native-observed.txt` from the new machine,
all expected build outputs and the relink checks. The archived recipe
and its nine-file trial are unchanged.

Another agent retrieved the [published instructions](https://github.com/VoltKraft/immich-folder-watch/blob/042ab4eb19f3387bae5b09b7792b4563d55167d0/docs/rust/linux-public-e2845a6c.md)
and both commits anonymously into a fresh directory. The agent
repeated acquisition with Python 3.12 and staged with 3.13 in a
namespace with only loopback. An independent read of all TAR members,
their changes and the restored Git object set agreed. There was no
login or fee prompt. Both agents used the same Cloud infrastructure.
Provider costs and availability to actual recipients remain unknown.

## Build observations

The Debian 13 x64 control used empty build directories and no network.
Only the reconstructed pack, reduced sources, patches, installed
toolchain, host tools and Debian comparison driver were supplied.
The inventory, source trees, portable package, imported Flatpak,
Job Notebook and modified link matched the [Debian references](linux-fixtures-e2845a6c.md#comparison-with-retained-programs).
All 290 compiler units matched. The Wayland change affected the editor
alone. In a later [comparison](recipient-record-e2845a6c.md) the
observer accepted the six reduced input hashes and rejected all three
Debian outputs against the authenticated Ubuntu ZIPs as expected.
The private transfer was used only after the builds for this comparison.

The [Ubuntu 24.04 job at 042ab4eb](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50723895039/job/156522168786)
reconstructed the inputs anonymously. The offline checks passed for
the reduced source records, notice inventory, portable archive, Flatpak
and build record, Job Notebook and modified Wayland link. The modified
editor and XML passed readback. GitHub listed no uploaded artifacts.

Flatpak again logged three GLib and OSTree critical diagnostics during
import on Ubuntu. The import returned success and the [builder](../../tools/rust-qa/prototype/flatpak/build.py)
verified the imported commit, metadata and files. Preserve those
diagnostics with the [earlier observation](linux-fixtures-e2845a6c.md#comparison-with-retained-programs).
The [importer comparison](#importer-comparison) isolated the difference.
Repeat the [three-file check](#check-a-rebuilt-flatpak-without-the-actions-archives)
before verifying installation and launch on the intended desktop.

## Prepare without producer access

Use a disposable Linux x64 account, private home, LF files, Bash, Git,
curl, Python 3.12 or 3.13 and coreutils. Allow 1 GiB for preparation
plus the Rust toolchain and build space. Set `observer` to the full
review commit from [draft 46](https://github.com/VoltKraft/immich-folder-watch/pull/46)
that includes the [public reconstruction job](../../.github/workflows/rust-linux-public-replay.yaml).
For the five [recipient comparisons](recipient-record-e2845a6c.md#public-reconstruction-records)
and strict Flatpak import use `d5bf5ceaab7a69d464d5cd0e4a97841bb3cbb0a2`.
Check its identity independently. Start in a new private directory.
The first block uses the network. No authentication or package manager
is needed for the project inputs.

```bash
set -euo pipefail
umask 077
area=$PWD
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
product=e2845a6cfe4b4f342c2170cfa41317ab2933a243
git init --quiet --template= -b rewrite/rust observer
cd observer
for revision in "$observer" "$product"; do
  git -c credential.helper= -c http.extraHeader= -c http.followRedirects=false fetch \
    --no-tags --no-recurse-submodules --depth=1 https://github.com/VoltKraft/immich-folder-watch.git "$revision"
  test "$(git rev-parse FETCH_HEAD)" = "$revision"
done
git checkout --quiet --detach "$observer"
git fsck --full --no-dangling "$product" "$observer"
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/public_inputs.py" "$area/originals" --fetch > "$area/inputs.json"
echo "168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d  $area/inputs.json" | sha256sum --strict -c -
```

Keep the same shell. Disconnect and use a new `kit` path.
A changed or missing input must stop the reconstruction.

```bash
python3 -IB "$qa/public_inputs.py" "$area/originals" --stage "$area/kit" > "$area/stage.json"
cd "$area"
echo 'd1dd85c15bc5c65e366c98b0ec3afbd2f2c0fa3a4ba624bfc1a4f110d7f172bc  stage.json' | sha256sum --strict -c -
cd kit
echo 'e6a0cca77776ff3fcb87d1687af25a3cfd4ead02773a4b6b38de9cda4137949d  SHA256SUMS' | sha256sum --strict -c -
sha256sum --strict -c SHA256SUMS
bash -n rebuild_public.sh
```

## Disconnected Ubuntu VM

**Local trial pending.** Use the [Ubuntu 24.04 x64 prerequisites](linux-recipient-e2845a6c.md#repeat-without-actions)
including unprivileged Bubblewrap and room for both desktop target
directories. Independently verify [Rust 1.100.0](../../rust/toolchain-inputs.json).
Set `kit` to the absolute path of the verified eight files and
`SHA256SUMS`, and `rust` to the absolute path of the Rust TAR.XZ.
Use a fresh offline account without the observer, originals or previous
builds. Do not run the hosted provisioning helper on a local machine.

```bash
set -euo pipefail
umask 077
(cd "$kit" && echo 'e6a0cca77776ff3fcb87d1687af25a3cfd4ead02773a4b6b38de9cda4137949d  SHA256SUMS' |
  sha256sum --strict -c - && sha256sum --strict -c SHA256SUMS)
mkdir "$HOME/trial"
cd "$HOME/trial"
bash "$kit/rebuild_public.sh" "$kit" "$rust"
out="$PWD/artifacts/rust/candidate"
sha256sum "$out"/{portable/*.tar.gz,flatpak/*.flatpak,flatpak/build.json,portable/job-notebook,relink.json,modified/*}
```

Expect the [Ubuntu package and modified Wayland results](linux-recipient-e2845a6c.md#standalone-filtered-reconstruction)
and all [reduced source receipts](linux-fixtures-e2845a6c.md#recipient-procedure).
Keep `native-observed.txt` and any mismatch. The public kit omits the
historical package list. After the build, follow the [GNOME handoff](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction)
for the original packages and the changed editor. Keep the review
checkout off the build VM. Record dates, access, costs, permissions
and assistance separately.

### Check a rebuilt Flatpak without the Actions archives

Keep the original Ubuntu build and its logs. An extra offline import
can run directly on the [three reconstructed files](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction)
in `portable` and `flatpak`. Use the Linux x64 host prepared for GNOME,
or a separate disposable Linux x64 account with Python 3.12 or 3.13,
Git, binutils, OSTree and Flatpak 1.16.6 on `/usr/bin:/bin`. No desktop
or network is needed for this comparison. Keep the export toolchain
unchanged. Set `out` to the absolute output root. Use the LF observer
checkout at `d5bf5ceaab7a69d464d5cd0e4a97841bb3cbb0a2` with the product
commit available. Set `observer_dir` to its absolute path.

```bash
set -euo pipefail
umask 077
(
  cd "$observer_dir"
  revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
  git cat-file -e "$revision^{commit}"
  check=$(mktemp -d)
  printf '%s\n' "$check"
  PATH=/usr/bin:/bin flatpak --version
  PATH=/usr/bin:/bin ostree --version
  python3 -IB tools/rust-qa/prototype/flatpak/verify_inventory.py \
    --revision "$revision" --rebuilt "$out" > "$check/tree.json" 2> "$check/import.log"
  echo "c1c40e0d9fef1d302ec2de72d8e69f8314a1355624b444e6e94857443d0f066d  $check/tree.json" | sha256sum --strict -c -
)
```

The [reader](../../tools/rust-qa/prototype/flatpak/verify_inventory.py)
checks all three pinned hashes before unpacking. It rejects a critical
diagnostic even if the importer exits successfully. Preserve `import.log`
on failure and repeat the same inputs on a corrected importer. Require
the expected commit, OSTree integrity check, 16 file hashes, 1,937
original notices and five fonts. This is separate from installing the
bundle, checking signatures and running the [GNOME trial](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction).

### Importer comparison

We imported the original `e2845a6c` x64 bundle in fresh offline
namespaces. This used the original package as a control for the
three-file reader. No new application build or recipient was involved.

| Flatpak | libostree | With and without `--no-update-summary` | Additional strict check |
| --- | --- | --- | --- |
| 1.14.6 | 2024.5 and 2025.2 | Three critical diagnostics per import | Rejected both |
| 1.16.6 | 2024.5 and 2025.2 | No critical diagnostics | Both inventories matched |

All eight ordinary imports produced the same ref, tree listing and
commit `36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525`.
All eight passed `ostree fsck`. The Ubuntu 24.04 and Debian 13 packages
were tested in combinations on the same Linux host.

[Flatpak 1.14.6](https://github.com/flatpak/flatpak/blob/1.14.6/app/flatpak-builtins-build-import-bundle.c#L159-L164)
passes a null remote name on local import. Its [collection ID lookup](https://github.com/flatpak/flatpak/blob/1.14.6/common/flatpak-utils.c#L6785-L6794)
still requests the remote option. [OSTree](https://github.com/ostreedev/ostree/blob/v2024.5/src/libostree/ostree-repo.c#L925-L995)
then reports the null string, missing remote name and missing error.
[Flatpak's upstream correction](https://github.com/flatpak/flatpak/pull/6074)
guards this case. The [1.16.6 code](https://github.com/flatpak/flatpak/blob/1.16.6/common/flatpak-repo-utils.c#L3860-L3866)
skips that lookup when the remote is absent.

## Remaining responsibilities

This procedure demonstrates technical retrieval in one environment.
It cannot establish [equivalent source access](source-duties-e2845a6c.md#who-could-obtain-a-copy)
for earlier copies or guarantee continued upstream availability.
Preserve the exact corresponding sources, notices, changes and build
and installation scripts for any authorized delivery. Review the
[SQLite generators](sqlite-recipient-e2845a6c.md), [Notebook notices](notebook-recipient-e2845a6c.md)
and [public recipient records](recipient-record-e2845a6c.md#public-reconstruction-records) separately.
The [Windows x64 build](windows-public-e2845a6c.md) used the same
inputs for all five images. Retain the separate [packaging records](windows-payloads-e2845a6c.md).
This Linux check cannot resolve Microsoft entitlement or prior WiX use.
