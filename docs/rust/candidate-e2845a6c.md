# Private x64 acceptance at e2845a6c

**Historical control only.** This product predates the [WAL and
upload fixes](recovery-9694c2ee.md). Its package identifiers and
commands below are specific to this historical trial. Keep all
results separate from the next candidate.

Use `e2845a6cfe4b4f342c2170cfa41317ab2933a243` for the four private
packages and a current `rewrite/rust` checkout for the observers. Record
both commits. Use `6860e960` for both x64 upgrades and explicitly
identified historical comparisons. Exclude `162a2286`. Both Linux and Windows
used an outdated test recipe for the revision-qualified MSI
inventory. Exclude `c8d37c87`, `56a25007`, `e21ffcf5` and `df6299b1`
as well. Never install a fixture, intermediate link or package from
an incomplete run.

Read the [correction to the packaged source directions](source-duties-e2845a6c.md#correction-to-the-packaged-source-directions)
before reconstructing `e2845a6c`. Keep the original guides intact.

Check [actual access and previous uploads](candidate-access-e2845a6c.md)
before transferring data. The QA archive contains test programs and
acquisition inputs. Keep it separate from any recipient source delivery.
Follow the [filtered preparation](source-duties-e2845a6c.md#stage-the-filtered-inputs-together),
[Windows](windows-recipient-e2845a6c.md) and [Linux](linux-recipient-e2845a6c.md)
rebuild instructions for this product.

**Local status — not run.** Both Windows x64 and GNOME x64 require
native evidence. ARM64 is experimental with package builds only.
Use disposable accounts, isolated test profiles, synthetic media and
a private test instance of Immich 3.4.2. Keep the originals and failed
attempts. Record the OS, versions, input hashes, commands and evidence
without account secrets. Keep all media private. Check
[host and tool rights](wix-host-rights.md) before provisioning.

Use MSI `0.2.2526` on x64, ProductCode
`{A47BC22C-DF79-5202-9C06-FBFCF36AE8DD}`. Its direct predecessor
is `0.2.2518`. The four x64 inputs under `previous` suffice for the
direct upgrade trials.

Preserve both original SPDX companions. Repeat the [separate assessment](msi-decisions-e2845a6c.md)
for each new installer hash. Use the [prior license decision](msi-package-decision.md)
only within its stated scope. Compare the editor, worker, installed
archive, support programs and installer against their own inputs.
Repeat the [installed notice inspection](msi-notice-obligations.md#operator-checks)
on Windows x64 after installation and repair. Keep the
[operator checks](msi-operator-obligations.md) separate from the
package assessment. These private trials do not authorize distribution.

## Verify the transfer

Use Bash, Git with full history, Python 3.13, GNU coreutils, tar, jq and
unzip on a Linux host. Start at the observer checkout root with a new
private directory. Set `transfer` to the path of
`IFW-e2845a6c-private-qa.zip`. It should contain the 22 original
[package archives](candidate-e2845a6c.sha256) in `archives`, the
[Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456696)
in `extra` and both package listings in `checks`.
Keep the [division notice](windows-division-notice.txt)
as a reference and preserve the Apache credit for ARM64. Both x64
generations carry the indexed BSD notice inside the installed archive. If fetching the listings
separately, use GitHub CLI with read access before the archives expire.

```bash
set -euo pipefail
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
test "$(git branch --show-current)" = rewrite/rust
git merge-base --is-ancestor "$revision" HEAD
git rev-parse HEAD
controls=artifacts/rust/prototype
area=$controls/$revision/cloud-50667456778
test ! -e "$area"
echo "30439a05c06c14941f9eb3b329af3eb25344e02a55a3e286b74d4d3b589c3983  $transfer" | sha256sum --strict --check -
mkdir -p "$area"
unzip -q "$transfer" -d "$area"
(cd "$area" && sha256sum --strict --check SHA256SUMS)
cmp docs/rust/windows-division-notice.txt "$area/windows-division-notice.txt"
echo "98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c  $area/windows-division-notice.txt" | sha256sum --strict --check -
results=$(mktemp -d "$area/checks/native-XXXXXXXX")
list="$PWD/docs/rust/candidate-e2845a6c.sha256"
(cd "$area/archives" && sha256sum --strict --check "$list")
for run in 50667456778 50667456759; do
  if ! test -f "$area/checks/$run.json"; then
    gh api "repos/VoltKraft/immich-folder-watch/actions/runs/$run/artifacts?per_page=100" > "$area/checks/$run.json"
  fi
done
qa=tools/rust-qa/prototype
python3 -IB "$qa/offline/candidate_receipt.py" "$revision" "$area/archives" \
  "$area/checks/50667456778.json" "$area/checks/50667456759.json" > "$results/verified.json"
echo "b59d3d6fee8210a8ff173421a82721d8e1e2cfcd83e9d51ee0f69acb68df609c  $results/verified.json" | sha256sum --strict --check -
if test -f "$area/verified.json"; then
  cmp "$area/verified.json" "$results/verified.json"
else
  cp "$results/verified.json" "$area/verified.json"
fi
while read -r digest file; do
  dest="$area/${file%-$revision.zip}"
  mkdir "$dest"
  unzip -q "$area/archives/$file" -d "$dest"
done < "$list"
for dir in private-rust-msi-x64 private-rust-msi-arm64-experimental windows-x64-sources; do
  (cd "$area/$dir" && sha256sum --strict --check SHA256SUMS)
done
workspace_zip="$area/extra/rust-workspace-windows-x64-$revision.zip"
actions_sha256=e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e
echo "$actions_sha256  $workspace_zip" | sha256sum --strict --check -
```

All lines must pass. Preserve the verified inputs unchanged. Repeat the
[MSI and notice comparison](#check-the-product-without-installing-it)
before native use. Allow space for the extracted sources and a full
checkout. No previous archive or partial rerun substitutes for a missing
file.

## Check the product without installing it

Use `msitools`, 7-Zip, binutils and system-installed OSTree and Flatpak.
The inventory checks use `/usr/bin:/bin`. The transfer already includes
both original SDK receipt ZIPs from [0e3c3fb4](wix-sdk-build.md#private-database-generator)
under `extra`. Each contains `host.json` and `sdk.json`. These are records only. Use the
current observer for the cross-checks, and a separate full package
checkout for code that derives its version from Git history.

```bash
sdk=0e3c3fb4a07c7b9aac311472f0f172167e0dcf85
full="$area/full"
fixture="$area/fixture"
for layout in full fixture; do
  archive="$area/extra/rust-wix-sdk-$layout-$sdk.zip"
  digest=7c105b5c3a456adc4def7232137bd26a40794c259b5bb5c926fd19151bb08ba3
  if test "$layout" = fixture; then
    digest=38b5d7113d6f9f6fc06ab8c3674a7eaff17021e2d919f85a50bf2d6aa4cbfb88
  fi
  echo "$digest  $archive" | sha256sum --strict --check -
  mkdir "$area/$layout"
  unzip -q "$archive" -d "$area/$layout"
done
m=$qa/msi
python3 -IB "$m/private_receipts.py" "$full/sdk.json" "$fixture/sdk.json" \
  --products "$area" "$revision" > "$results/products.json"
python3 -B "$qa/offline/windows/candidate_inputs.py" --revision "$revision" \
  --verified "$area/verified.json" --verify-compiler --output "$results/restore"
python3 -IB "$qa/offline/package_fonts.py" --revision "$revision" "$area/archives" > "$results/fonts.json"
python3 -IB "$qa/offline/notice_inventory.py" --file-review --revision "$revision" \
  "$area/verified.json" > "$results/notices.json"
python3 -IB "$qa/flatpak/verify_inventory.py" "$area/archives" --revision "$revision" > "$results/tree.json"
git clone --no-checkout --single-branch --branch rewrite/rust . "$results/recipe"
git -C "$results/recipe" checkout --detach "$revision"
(
  area="$PWD/$area"
  results="$PWD/$results"
  cd "$results/recipe"
  for arch in x64 arm64; do
    final="private-rust-msi-$arch"
    if test "$arch" = arm64; then final+=-experimental; fi
    pkg="$area/$final"
    payload="$area/windows-payload-$arch"
    python3 -B "$m/inventory.py" "$pkg/prototype.msi" "$pkg/build.json" \
      "$payload/immich-folder-watch-windows-$arch.zip" "$results/$arch.zip" \
      --process-guard --event-compiler "$payload/message-resource/compiler.json"
    cmp "$results/$arch.zip" "$pkg/companion.zip"
  done
  pkg="$area/private-rust-msi-x64"
  python3 -IB "$m/offline_msi_private.py" "$revision" \
    "$area/archives/windows-payload-x64-$revision.zip" "$pkg/build.json" \
    --payload-sha256 "$(jq -er '."windows-payload-x64".sha256' "$area/verified.json")" \
    --receipt-sha256 "$(awk '$2=="build.json" {print $1}' "$pkg/SHA256SUMS")"
)
sha256sum "$results"/{products,fonts,notices,tree}.json
```

Expect byte-identical companions, all three native executable and receipt
pairs per target, two reconstructed sets of twelve installed files and
the two embedded guards. The last JSON must report `recipeMatched=true`
and `rebuilt=false`. Compare the four digests with the [package record](candidate-artifacts.md).
Bind the [native objects](mingw-rights.md) and
[standard libraries](windows-rust-std.md) to these compiler archives.
Preserve the [notice worksheet](msi-notice-terms.md#llvm-mingw-candidates)
and compare all 94 Rust texts inside each installed archive. Check the
indexed BSD notice in the x64 payload against the separate reference.
The MSI cabinet must contain this same archive. The ARM64 and Linux
notice ZIPs must omit the x64-specific member.

```bash
credit=repository/docs/rust/windows-division-notice.txt
for arch in x64 arm64; do
  name=immich-folder-watch-windows-$arch
  zip="$results/$arch-notices.zip"
  unzip -p "$area/windows-payload-$arch/$name.zip" "$name/third-party-notices.zip" > "$zip"
  unzip -Z1 "$zip" > "$results/$arch-members.txt"
  unzip -p "$zip" NOTICE.txt > "$results/$arch-index.txt"
  unzip -p "$zip" manifest.json > "$results/$arch-manifest.json"
  if [[ "$arch" = x64 ]]; then
    test "$(grep -Fxc "$credit" "$results/$arch-members.txt")" = 1
    test "$(grep -Fxc "$credit" "$results/$arch-index.txt")" = 1
    unzip -p "$zip" "$credit" | cmp - "$area/windows-division-notice.txt"
    jq -e --arg key "$credit" '.notices[$key] ==
      "98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c"' "$results/$arch-manifest.json"
  else
    if grep -Fxq "$credit" "$results/$arch-members.txt" "$results/$arch-index.txt"; then exit 1; fi
    jq -e --arg key "$credit" '.notices | has($key) | not' "$results/$arch-manifest.json"
  fi
done
```

### Check the Windows support programs and SPDX generators

Check the [WiX database](wix-readback.md#repeat-the-comparison) on both new
installers. Require 106 validation rows, no populated descriptions,
no residual matches and the project summary comment on each target.
Record a separate comparison for the predecessor. Use the exact
product checkout for the following checks.

```bash
(
  area="$PWD/$area"
  cd "$results/recipe"
  python3 -IB - "$area" "$revision" <<'PYTHON'
import hashlib, json, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path("tools/rust-qa/prototype/msi").resolve()))
import candidate, named_imports
area, revision = Path(sys.argv[1]), sys.argv[2]
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
builder = digest(Path(named_imports.__file__))
message = candidate.MESSAGE
for arch in ("x64", "arm64"):
    root = area / ("windows-support-" + arch)
    for folder, name, record in (
        ("prototype-worker", named_imports.STARTER, "launcher-compiler.json"),
        ("process-guard", named_imports.GUARD, "compiler.json"),
    ):
        facts = json.loads((root / folder / record).read_bytes())
        assert facts["revision"] == revision and facts["importBuilderSha256"] == builder
        assert facts["generatedImportSha256"] and "sdkImportLibrarySha256" not in facts
        assert digest(root / folder / name) == named_imports.IMAGES[name][arch]
    resource = root / "message-resource"
    event = json.loads((resource / "compiler.json").read_bytes())
    assert event["revision"] == revision and event["resource"] == message["RESOURCE"]
    command = message["command"]
    assert event["commands"] == [command(event["target"])]
    assert set(event["tools"]) == {"rust-lld.exe"}
    assert not {"windowsSdkVersion", "vcToolsVersion"} & event.keys()
    assert digest(resource / candidate.build.EVENT_DLL) == message["IMAGES"][arch]
    pkg = "private-rust-msi-" + arch + ("-experimental" if arch == "arm64" else "")
    with zipfile.ZipFile(area / pkg / "companion.zip") as archive:
        for filename, tool in (("installer", "IFW-MSI-inventory"),
                               ("portable", "immich-folder-watch-portable-sbom")):
            doc = json.loads(archive.read(filename + ".spdx.json"))
            assert doc["creationInfo"]["creators"] == ["Tool: " + tool + "-" + revision]
    print(arch, "support programs and SPDX generators matched")
PYTHON
)
```

Require a match for each architecture. The starter and process guard
use project import definitions. The Event Log DLL retains the previous
image with a project-generated 100-byte resource. These checks cover
the three product links. Review Windows hosting, WiX and the
[earlier tool use](wix-operator-history.md) independently.

### Reconcile the modified archives

The two Linux inputs contain the same combined profile inventory.
Keep `candidate/SHA256SUMS` alongside the source inputs, portable
archive, bundle and receipt. Restore the [regular decision worksheet](cargo-regular-2.md#reproduce-the-review)
to evaluate the source decisions independently. With the verified
archives above, run the following comparison in the observer checkout.

```bash
inv=combined-profile/runs/candidate/inventory.json
cmp "$area/rust-linux-inputs-x86_64/$inv" "$area/rust-linux-inputs-aarch64-experimental/$inv"
python3 -IB - "$results/notices.json" "$area/rust-linux-inputs-x86_64/$inv" <<'PYTHON'
import json, sys
from pathlib import Path
audit = json.loads(Path(sys.argv[1]).read_bytes())
inventory = json.loads(Path(sys.argv[2]).read_bytes())
assert audit["revision"] == "e2845a6cfe4b4f342c2170cfa41317ab2933a243"
all_targets = {"linux-x64", "linux-arm64", "windows-x64", "windows-arm64"}
assert set(audit["targets"]) == all_targets
source = {row["name"] + " v" + row["version"]: row for row in inventory["packages"] if row.get("sourceProjection")}
records = audit["fileReview"]
assert "zbus-lockstep v0.5.2" not in records
assert len(source) == 11 and set(source) == {k for k, v in records.items() if v.get("sourceProjection")}
for key, package in source.items():
    record = records[key]
    assert record["conclusion"] == "NOASSERTION" and record["selected"] == package["selected"], key
    assert record["archiveSha256"] == package["archiveSha256"], key
    assert record["sourceProjection"] == package["sourceProjection"], key
    assert record["compilerTree"]["compilerTreeSha256"] == package["compilerTree"]["compilerTreeSha256"], key
    targets = {"linux-x64", "linux-arm64"} if package["name"] in ("xkeysym", "x11rb", "quick-xml") else all_targets
    assert set(record["targets"]) == targets, key
    for name, digest in package.get("supplementalNotices", {}).items():
        assert record["notices"]["repository/" + name] == digest, (key, name)
print(len(records), len(source), sum(len(records[k]["targets"]) for k in source))
PYTHON
```

Expect `269 11 38`. The file review contains 269 distinct Cargo keys
with unresolved SPDX conclusions, including all eleven modified inputs.
Across four builds those eleven have 38 package occurrences. The eight
common inputs and three Linux-only inputs match the reviewed source
archives, compiled trees and additional notices. A source worksheet
decision alone does not close the downstream license review.

### Check both Job Notebook graphs

From the observer root, keep the verified transfer layout and prepare
the [offline compiler and GUI registry](codex-cloud.md#prepare-the-environment).
Use the same graph inputs as the product. This check uses Cargo metadata
on Linux. It does not run either desktop.

```bash
(
  export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
  registry="$PWD/artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry/src/reviewed"
  for os in linux windows; do
    target=x86_64-unknown-linux-gnu
    program=job-notebook
    receipt=consumer-compiler.json
    if test "$os" = windows; then
      target=x86_64-pc-windows-msvc
      program=job-notebook.exe
      receipt=compiler.json
    fi
    folder="$area/desktop-consumer-$os-x64"
    graph="$results/notebook-$os.json"
    python3 -IB tools/rust-qa/desktop-consumer/graph.py "$target" --registry "$registry" > "$graph"
    jq -e --arg rev "$revision" --slurpfile actual "$graph" \
      '.revision == $rev and .dependencies == $actual[0]' "$folder/$receipt"
    printf '%s  %s\n' "$(jq -er .executableSha256 "$folder/$receipt")" "$folder/$program" | sha256sum --strict -c -
    jq '.packages' "$graph"
  done
)
```

Expect 253 packages for Linux and 162 for Windows. Both independent
programs use the same five first-party crates. Keep the [GNOME
coexistence test](../../tools/rust-qa/desktop-consumer/README.md)
and Windows snapshot trial separate from this check.

## Windows x64

Use the [local VM guide](../../tools/rust-qa/windows-local/README.md)
with KVM on healthy encrypted storage, one guest at a time, the required
host memory reserve, Python 3.13 with Pillow, dosfstools and mtools.
Use the pinned Windows Server 2025 x64 Desktop Experience ISO, embedded
Python ZIP and a separately licensed VC++ installer for historical
MSVC controls only. Set `windows_iso`,
`python_zip` and `vc_redist_x64` to those verified files. Use a standard
account for desktop actions. Keep the two known damaged storage chains
out of the trial. Preserve COM1 evidence after shutdown.

For the private upgrade use the verified [0.2.2518 predecessor](candidate-artifacts.md#wix-database-at-6860e960)
under `previous` in the transfer. Check its original archive before
extracting. Each test requires a fresh evidence path.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
driver="$vm/install.py"
product_zip="$area/windows-payload-x64/immich-folder-watch-windows-x64.zip"
package_receipt="$area/windows-payload-x64/windows-package.json"
notebook_compiler_output="$area/desktop-consumer-windows-x64"
windows_package="$product_zip"
windows_receipt="$package_receipt"
old="$area/predecessor"
previous=private-rust-msi-x64-6860e9607a6d1a4e52ca5ead4f8699ad35b927c0.zip
previous_list="$PWD/docs/rust/candidate-6860e960.sha256"
(cd "$area/previous" && grep -F "  $previous" "$previous_list" | sha256sum --strict --check -)
mkdir "$old"
unzip -q "$area/previous/$previous" -d "$old"
(cd "$old" && sha256sum --strict --check SHA256SUMS)
new="$area/private-rust-msi-x64"
```

Run the [Job Notebook input check](../../tools/rust-qa/windows-local/desktop-connection/README.md#job-notebook-on-a-separate-cold-desktop)
before creating a VM. Require `e2845a6c`, the original portable ZIP and
the expected Job Notebook digest. Historical replay supports older
revisions. Keep them out of this trial.

```bash
# First use a clean VM without the older installer or the VC redistributable.
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" \
  "$results/clean-ucrt" --trial three-folders --storage encrypted-local --system-ucrt
# Complete the three-folder checks and shut down before starting the upgrade VM.
msi_evidence="$results/upgrade"
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$msi_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --prototype-ucrt-inputs "$old/prototype.msi" "$old/build.json" \
    "$new/prototype.msi" "$new/build.json"
python3 -IB "$vm/prototype_msi_disc.py" "$msi_evidence"
```

- For [the clean launch](../../tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop)
  start the [three-folder peer](candidate-checks.md#current-windows-procedure)
  in a second terminal with the absolute path of `$results/clean-ucrt` as
  `new_evidence`. Skip the alternative setup that creates `$results/clean`.
  Check explicit and default profile selection, both sibling files, six
  synthetic transfers and normal shutdown. Check system UCRT loading in
  the editor and watcher, matching pre/post hashes and absent Visual C++
  redistributable registration. Test the missing sibling warning on a
  second disposable copy. Use the `0caf8165` MSVC ZIP from `extra` only for the historical
  [runtime control](../../tools/rust-qa/windows-local/desktop-connection/README.md#archived-msvc-starter).
- Follow the [observer steps](candidate-checks.md#repeat-the-private-msi-upgrade).
  Only a live editor or watcher should cause refusal. Require an unchanged
  worker, files, shortcut and history after refusal, clean upgrade after
  Quit, both repairs and all twelve installed files. Require the system UCRT
  throughout with no VC redistributable installed. Check the Rust runtime
  credits, the IETF reference, the ABNF grant, both division credits, MinGW, LLVM,
  pxfm and Vello credits, Start menu, Event Viewer, three unique
  uploads and intact profiles after removal. Confirm that the guard
  resolves `MsiSetPropertyW` by name and that Event Viewer renders
  the event text without a missing-description warning. Repeat the [installed comparison](candidate-checks.md#verify-the-windows-installation)
  after upgrade and repair. Exercise interrupted installation, rollback
  and a process starting between the check and replacement.
- Use separate VMs for the [portable login and standalone 0.1.4 control](candidate-checks.md#current-windows-procedure)
  and the [disconnected x64 rebuild](../../tools/rust-qa/prototype/msi/offline-msi.md#disconnected-windows-x64-comparison).
  Set `new_evidence="$results/portable-login"` and
  use its absolute path in the peer terminal. Use step 2 of the linked
  procedure with `driver` from above. Step 3 also needs the archived
  standalone MSI and its `build.json` outside this transfer.
  Verify the [native compiler replay](../../tools/rust-qa/prototype/offline/windows/README.md)
  and [retained library inputs](mingw-rights.md).
  Report differing files and digests before considering a rebuild a match.

Use the [historical peer from `ebfbe9f5`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393/artifacts/16956025900) under `extra` and clock control from
`8fb49b5` as in the [control setup](candidate-07e3a7ef-parity.md#windows-x64).
Keep the current payload and matching x64 workspace. Prepare the guest
and controls as in the [NTFS procedure](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md).

```bash
peer="$area/extra/windows-payload-x64-ebfbe9f5d7c3e378711365d47216f0a448ed8cdc.zip"
echo "e813cfb20badcaa613a648345aeb04ec06522108f440238712ac90e0ace821c1  $peer" | sha256sum --strict --check -
mkdir "$area/peer"
unzip -q "$peer" -d "$area/peer"
export IFW_NTFS_PEER_CONTROL="$area/peer"
new_evidence="$results/ntfs"
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$product_zip" \
  "$package_receipt" "$new_evidence" --storage encrypted-local --guest-ram-mib 4096 \
  --trial ntfs-unlink --unlink-workspace "$workspace_zip" "$actions_sha256"
```

After shutdown run the [NTFS replay](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
with these variables and require 19 verified tests. Select the cold
snapshot cases according to clock availability below before starting.

```bash
cases=(session-end clock-notifications album-names desktop-consumer)
inputs=("$product_zip" "$package_receipt" "$results/windows-desktop")
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" "${inputs[@]}" \
  "${cases[@]}" --controls "$controls" --ram 3072
python3 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" "${cases[@]}" \
  --controls "$controls" --ram 3072
```

**If the archived clock ZIP is unavailable**, the batch preflight cannot
start all four cases. For the other three use
`cases=(session-end album-names desktop-consumer)` in both commands.
Record clock recovery as pending. Later run `cases=(clock-notifications)`
with the original ZIP and a new output directory. Never substitute another
worker. Before that trial verify the local archive.

```bash
clock="$controls/8fb49b5/windows-x64/immich-folder-watch-windows-x64.zip"
echo "661688650e68b26be2d30aebe3ce58711df73f438f2b723ba2e2492c0a3dff02  $clock" | sha256sum --strict -c -
```

Only the confirmed final unlink may trash an asset. Include junctions,
surviving hard links, case changes, pending deletion and replacement.
Expect successful sign-out recovery, a single late upload, correct time
recovery and independent application settings. Run the separate
[18 cold trials](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
with `windows_package=$product_zip`, `windows_receipt=$package_receipt`
and `new_evidence="$results/mixed"`, including both 320,000-row histories
and all interrupted saves. Six of the 18 cases need additional archived
inputs outside the transfer. The same guide gives the command for the
other twelve. Report each omitted trial as **not run**.
Run the [new device loss diagnostic](device-recovery-e2845a6c.md)
in a separate guest. The fixture at `2507487f` is limited to its old control. Repeat [WPF return, retired service import, SMB,
IME and RDP](../../tools/rust-qa/windows-local/desktop-connection/README.md)
and [writer exclusion](rw02-cross-session.md) in separate clean guests.

## GNOME x64

Use a fresh GNOME Wayland test account with Shell 51, Mutter, PipeWire,
WirePlumber, AT-SPI, GObject bindings and Pillow for `/usr/bin/python3`,
unprivileged user namespaces, Bubblewrap, `/dev/fuse`, Flatpak, OSTree,
Documents, Nautilus, journald and D-Bus monitoring. Install the signed
Freedesktop Platform and GL.default extension system-wide under
`/var/lib/flatpak`. The `menu-repair` trial needs local Docker with
Compose and the [private Immich 3.4.2 images](../../tools/rust-qa/prototype/immich_server.py).
Run the trials in separate fresh test sessions. Preserve failures and
record missing prerequisites. For [recipient builds](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction)
use the verified recipient inputs instead of the two QA paths below.

```bash
portable_tar="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
mkdir "$results/linux"
for ref in org.freedesktop.Platform org.freedesktop.Platform.GL.default; do
  flatpak --system info --show-location "runtime/$ref/x86_64/26.08"
done
tar -xzf "$portable_tar" -C "$results/linux"
package="$results/linux/immich-folder-watch-linux-x64"
(cd "$package" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$package/REVISION.txt")" = "$revision"
fp=$qa/flatpak
worker="$package/immich-folder-watch-worker"
python3 -IB "$qa/editor_stop_boundary.py" "$worker" > "$results/stop.json"
python3 -B "$qa/editor_disconnect.py" "$worker" > "$results/disconnect.json"
/usr/bin/python3 -B "$qa/gnome_desktop.py" --exe "$package/immich-folder-watch" \
  --output "$results/gnome-desktop" --check-autostart --check-chooser --check-tray
/usr/bin/python3 -B "$qa/gnome_release_link.py" --exe "$package/immich-folder-watch" \
  --output "$results/release-link"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-tray --output "$results/installed-tray" "$bundle"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode menu-repair --output "$results/menu" \
  --receipt-sha256 33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8 "$bundle"
for delay in 0 2; do
  /usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-logs --logs-delay "$delay" \
    --output "$results/logs-$delay" "$bundle"
done
```

Require four stop and four disconnect recoveries, one late arrival,
stable IDs and zero duplicate uploads. Check autostart, chooser, hidden
tray operation, activation, restored menu entries and the correct log
directory, URI, portal response and journal PID at both delays.
Check the [installed notices and source inputs](cargo-regular-2.md#remaining-local-checks)
and [Wayland relink](wayland-source-decisions.md). Repeat file locks,
interrupted saves, stale grants and preservation of originals on native
and Documents mounts.

Follow the [GNOME checks for this revision](candidate-checks.md#gnome-at-e2845a6c)
for login, logout, mount and [signed transition](candidate-checks.md#signed-update-at-e2845a6c)
prerequisites. Keep both previous Linux ZIPs from `previous` for the
upgrade. Use `login_case=test_named_candidate`. Build the first
helper at `502e6057fc67d4fb94c0b2039b33dd76f6da858b` for the
`6860e960` predecessor and the separately reviewed successor helper
for `e2845a6c`. Verify both before the signed transition.
Repeat the Job Notebook regression
after preparing the [offline sources](codex-cloud.md). From the root
of the product checkout, with a private temporary directory, run

```bash
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
registry="$PWD/artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry/src/reviewed"
CARGO_TARGET_DIR="$PWD/artifacts/rust/codex-cloud/desktop" cargo test --frozen \
  --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml \
  --config 'source.crates-io.replace-with="reviewed-gui"' \
  --config "source.reviewed-gui.directory=\"$registry\"" \
  profile::tests::bind_mounts_are_refused_at_admission_and_on_later_file_operations -- --ignored --exact
```

Expect one passing test in an independent mount namespace. Require
refusal of the changed mount both at admission and after opening.

## Both x64 systems

Repeat the [two-way exchange](candidate-checks.md#both-x64-desktops)
and [full parity matrix](acceptance.md#parity-at-e2845a6c)
with this pair. Include WAL recovery, exhausted storage, malformed and
changed donors, both database casing rules, migration refusal before
registration, original file comparison and a second restart. Retain
failures, timing misses, the last confirmed state and replay results.

## Conditional observer checks

The seven historical notice checks, saved recovery controls and disk
trials below remain **not run in Cloud**. Use `area` from the verified
transfer for the current inventory. A stale local default inventory
correctly caused eight failures. With the verified inventory all 25
available notice checks passed. Use the existing synthetic
`f6ca516c` recovery evidence under `artifacts/rust/prototype/f6ca516cc64acf0c6591f03946548c9c3cc12851/local-1215`
and the verified 3.0.4 legacy x64 MSI in `artifacts/rust/legacy-installer-inputs/v3.0.4`
for the six saved recovery checks. Use only a healthy, isolated Btrfs QA
host with a local Btrfs temporary directory, qemu-img and qemu-io for
the two encrypted snapshot tests. Restore the original reviewed offline
inventory and both x64 notice ZIPs in
`artifacts/rust/combined-profile/qualified-notices-7517e3b/first`
for the seven historical notice checks. Keep the two original connector
revisions available.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
python3.13 -B -m unittest discover -s "$vm" -p test_verify_guided_recovery.py -v
IFW_ENCRYPTED_SNAPSHOT_TEST=1 python3.13 -B -m unittest discover -s "$vm" -p test_encrypted_snapshot.py -v
export IFW_CURRENT_INVENTORY="$area/rust-linux-inputs-x86_64/combined-profile/runs/candidate/inventory.json"
echo "f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2  $IFW_CURRENT_INVENTORY" | sha256sum --strict -c -
python3.13 -B tools/rust-qa/prototype/test_portable_notices.py -v
```

Require the applicable controls to run without skips. The recovery
reader must reject changed receipts, the disk tests must preserve the
source snapshot, and the historical notices must match the original
source associations. Keep these records separate from product acceptance.
