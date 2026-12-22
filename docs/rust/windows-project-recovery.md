# Windows project recovery at 95cd12f8

The December 21 Cloud trial used the single Git commit
`95cd12f87bbc78436e26034fd147682123113672`, tree
`251251f9a126a42aab95c3b96d5565c47fdba809`. The current observer
adds the commands below. The private candidate workflow stays guarded.
This is a local simulation of the six-file download. No Actions ZIP,
independent recipient account, historical access or delivery is assumed.

## Check the initial download

Use a fresh private Debian 13 x64 guest with Git, curl, Bash, coreutils,
Python 3.13, Bubblewrap, tar, xz, binutils and a host C compiler.
Allow 16 GiB RAM and an empty disposable workspace. Keep a trusted
full observer checkout on `rewrite/rust` separate from the recipient.
To simulate the producer from that checkout use the following commands.
For an actual new download use its independently verified revision,
ZIP and listing instead. Keep every replacement separate from originals.

```bash
set -euo pipefail
umask 077
observer=$PWD
qa=tools/rust-qa/prototype/offline
REVISION=95cd12f87bbc78436e26034fd147682123113672
area=$(mktemp -d)
PROJECT=$area/early
git clone --quiet --local --no-hardlinks --single-branch -b rewrite/rust \
    --no-checkout "$observer" "$area/producer"
(cd "$area/producer" && git checkout -q --detach "$REVISION" &&
    python3.13 -IB "$qa/candidate_project.py" prepare "$REVISION" "$PROJECT")
```

The local clone reproduced the same manifest. The pack SHA-256 was
`e25c009a6a9776ae675a58fca3f24416089008222469fd35814ff45003c42c46`.
The SHA-256 of SHA256SUMS was
`43b18d1d5c40215a9f6e4c3426e202e95e407eaed676bf15957492cc2dfe895f`.
Git versions may encode the same tree differently. Verify the actual
manifest and full commit. Hand only the six files and a separately
trusted revision to the authorized test guest. Follow the [packaged
instructions](../../tools/rust-qa/prototype/offline/candidate-project.md)
and retain `work` from that shell. Use the environment's HTTPS proxy
where required. The initial Cloud guest without it could not connect
to crates.io. Three fresh acquisitions using the configured proxy
each obtained all 485 remote files and one patch from the sole commit.
The disconnected reconstructions matched the 14 changes and reduced
archive pin. Python 3.12 and 3.13 agreed in the first guest.

## Verify the Microsoft and WiX inputs

In an authorized observer environment use the checked early directory,
matching product revision and downloaded inputs. Set `downloads` to the
absolute path of the recipient's private `$work/downloads` or the
eight matching verified crate files. Set `wix` to the absolute path
of the already authorized [WiX source TAR](wix-operator-e2845a6c.md#what-the-text-selection-establishes).
Keep this full upstream archive out of the build guest and the download.
Obtain the Microsoft source in a separate preparation step.

```bash
cd "$observer"
curl -q -fsSL --proto '=https' --proto-redir '=https' --max-filesize 83886080 \
    https://codeload.github.com/microsoft/windows-rs/tar.gz/db06b51c2ebb743efb544d40e3064efa49f28d38 \
    -o "$area/windows-rs.tar.gz"
python3.13 -IB "$qa/windows/candidate_terms.py" "$REVISION" "$PROJECT" \
    "$downloads" "$area/windows-rs.tar.gz" "$wix" >"$area/terms.json"
sha256sum "$area/terms.json"
```

The [reader](../../tools/rust-qa/prototype/offline/windows/candidate_terms.py)
produced SHA-256 `788c866850ee9c7190b6cfb31e7f7ee4f57679caf5dd577ecb88da49c98d6fee`
with Python 3.13 and the local registry, then with Python 3.12 and
eight fresh crate downloads. The plan authenticates those exact inputs.

- All eight import libraries, target paths, Microsoft Git references,
  MIT and Apache texts matched the [windows-rs source](windows-imports-e2845a6c.md).
  Preserve both texts and the editable sources. Apply that MIT choice
  only to these imports. Preserve the [ring generators and notices](ring-recipient-e2845a6c.md)
  separately for the 17 objects in the reduced dependencies.
- The project's MS-RL matched WiX 6.0.2. The workflow pins that revision
  and source digest. No standalone blob among 3,626 paths matched any
  of the four upstream Merge DLLs or two validation databases or began
  with MZ. The source TAR contains all six. Distinguish those from the
  five files staged by the full SDK and the direct binder's omission.
  The .NET setup project references the vendor SDK and Util. Reading the
  project tree does not perform that restore. Keep actual use records.
- The 27 files with NUL bytes include 20 PNGs, two fonts, two compressed
  reference frames, an icon, a [formatter source and test image](../../tools/rust-qa/storage-faults/windows-image/NOTICE.md).
  Check licenses and test data separately. A direct blob comparison
  cannot detect every nested, partial or transformed copy.

For any transfer check [operator access](operator-inventory.md),
[prior vendor use](wix-operator-history.md), [host and runtime grants](microsoft-operator-e2845a6c.md)
and [complete corresponding sources](source-duties-e2845a6c.md).
The project pack cannot establish those rights or supply all tools and
modified dependencies. Verify recipient access throughout the required
period and retain proof of notice, installation and relinking.

## Rebuild two Windows x64 applications

On a separate authorized host prepare the [pinned compiler tools](windows-public-e2845a6c.md#prepare-the-tools).
Only the host installation and two GNU LLVM archives enter this trial.
In the restored recipient shell set `host`, `std` and `observer` to
absolute trusted paths. Use the unmodified checkout from the first
step, without other files or prior builds. The [guest script](../../tools/rust-qa/prototype/offline/windows/candidate_pair.sh)
modifies that disposable checkout. Preserve the original pack and downloads.

```bash
guest=$observer/tools/rust-qa/prototype/offline/windows/candidate_pair.sh
mkdir "$work/out"
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home --tmpfs /scratch \
    --ro-bind "$PROJECT" /early --ro-bind "$work/downloads" /downloads \
    --ro-bind "$host" /host --ro-bind "$guest" /pair.sh \
    --ro-bind "$std/llvm.tar.xz" /inputs/llvm.tar.xz \
    --ro-bind "$std/x86_64.tar.xz" /inputs/x86_64.tar.xz \
    --bind "$work/project" /scratch/project --bind "$work/out" /out \
    --setenv HOME /tmp --setenv PATH /usr/bin:/bin --chdir /scratch/project \
    -- /bin/bash /pair.sh /early /downloads /out/pair
```

Expect no additional registry acquisitions, both source manifest checks,
two compiler receipts and two relink checks. Two fresh disconnected Cloud builds used the
same guest script with pre-provisioned compiler tools. The first wrote
temporary outputs inside the guest. The second used the command above.
Both application hashes and both compiler record hashes matched across
builds. All four relink checks passed. Keep the original receipts and each result
separate. No instruction here installs or runs a Windows program.

For this trial only, compare the following four results. Use the actual
producer records for any later candidate. These hashes do not identify
the frozen `e2845a6c` programs or a new MSI.

```bash
(cd "$work/out/pair" && sha256sum --strict -c - <<'SUMS'
c678911aaa19a293a5001339848a6612c3f39043fbbf16440f2a03eb2c392943  prototype-desktop/compiler.json
f0b541856ee53493c39ee5296245e2af1f85f310a5c8e5596880f3ed414f8514  prototype-desktop/immich-folder-watch.exe
6f92febe17df4e46f4d7d9077d0eb018b8dc5e4eebc71540934a77af4c4b07ba  prototype-worker/build.json
0a3193573388b68235e9f546bcf935c5261d1c4fd7d04804bfce9c5c3885854a  prototype-worker/immich-folder-watch-worker.exe
SUMS
)
```

The remaining independent test needs an authorized recipient with
its own access, tool acquisition and isolated build host. Record
download and source availability, exact program comparisons and
the ability to make, rebuild and install a change. Check the actual
MSI, notices after repair and [Windows and GNOME acceptance](candidate-checks.md)
separately. No native run, independent third-party action, signed
operator statement or private hosted candidate was observed here.

## Current Windows package

For current deliveries follow the [regular source and portable
procedure](recipient-outputs.md#reassemble-windows-x64-on-linux).
Use the two newly compiled programs and the starter source from that
product. Preserve the generated inventory, graph and GUI registry.
A successful pair build alone does not check the delivered ZIP.

## Regression checks

The updated receipt reader also reproduced the original
[22-archive receipt](candidate-e2845a6c.md#verify-the-transfer)
from the retained Actions metadata and 735,609,093 archive bytes.
Its JSON SHA-256 remained
`b59d3d6fee8210a8ff173421a82721d8e1e2cfcd83e9d51ee0f69acb68df609c`.
This checks compatibility only. The new 23-archive layout has synthetic
tests for time bounds, names, partial sets and tampering.

```bash
cd "$observer"
qa=tools/rust-qa/prototype/offline
python3.13 -IB -m unittest discover -s "$qa" -p test_candidate_project.py
python3.13 -IB -m unittest discover -s "$qa" -p test_candidate_receipt.py
python3.13 -IB -m unittest discover -s "$qa/windows" -p test_candidate_pair.py
python3.13 -IB -m unittest discover -s "$qa/windows" -p test_candidate_terms.py
```
