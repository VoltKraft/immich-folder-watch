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
The separate Debian import did not log them. Verify installation and
launch on the intended desktop.

## Prepare without producer access

Use a disposable Linux x64 account, private home, LF files, Bash, Git,
curl, Python 3.12 or 3.13 and coreutils. Allow 1 GiB for preparation
plus the Rust toolchain and build space. Set `observer` to the full
review commit from [draft 46](https://github.com/VoltKraft/immich-folder-watch/pull/46)
that includes the [public reconstruction job](../../.github/workflows/rust-linux-public-replay.yaml).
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
