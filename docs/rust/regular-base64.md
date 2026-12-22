# Regular source kits and independent rebuild procedure

For products with `kit_fixtures.py` use the [14-change procedure](regular-fixtures.md).
The two controls below predate that change.

The three regular dependency sets from `2d29029e` omit the CLion image
and the promotional README entry from `base64 0.23.1`. A disconnected
Linux guest compiled the programs without the original archive. A second
project revision added a Windows recipient build from the same TAR.
Both are Cloud controls. The operator still needs a separate recipient,
current private packages and evidence of actual access.

## What to preserve

Keep the original download and earlier ZIPs private. The original
hash in the four Cargo locks, [YAML review](../../tools/rust-qa/yaml/inputs.json)
and notice record identifies the upstream work. Keep both dated changes
and the two license texts. Check the editable files against the review
before compiling. The compiler already excluded both promotional
elements. The new reader accepts the two specific inputs and reproduces
one identical tree. Regenerate worker receipts because the reader changed.

| Record | SHA-256 |
| --- | --- |
| Original crate, 93,605 bytes | `ac07cdecf99051d9a5238b80f35af32cdeba5b336e55d957b318b50137e18da5` |
| Supplied crate, 440,373 bytes | `2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b` |
| Compiler tree, 38 files | `1d1ab85ec3be094c4f0aeb79301b51a72f40f98ab8493cdc015f8e7822bce475` |
| MIT selection | `ab499c75a0f0da8e0fe83bf9ba3a27e5c39705310f07107c6c66b69958d2401c` |
| Preserved Apache text | `a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2` |
| YAML reader in both controls | `12bf19e96f2decee3933ec927c1860ea23d6f11fe9b27a8481160fc657306d4b` |

The [notice check](../../tools/rust-qa/prototype/offline/notice-inventory.md)
uses the product Git tree to select the generation. Check the Windows
x64 and both Linux source TARs, including any renamed originals. Compare
the two license texts, original hash, declared choice, MIT conclusion,
38-file tree and both transformations in every portable package. Reapplying
the new row check separately to the four authenticated `e2845a6c`
portable downloads gave the same manifest row hash in each,
`aeea8ad0b433344cd25ce199e8ae4fdfb2257d6319c41b97b18dc059f7ba648b`.
Those earlier kits still contain the original asset.

## Recover the two inputs separately

Use a fresh private Debian 13 x64 guest with Git, Bash, Python 3.13,
curl, coreutils, tar, xz, Bubblewrap, a C compiler and binutils. Keep
the temporary filesystem executable. Run each build separately with
16 GiB RAM and adequate space for the source, compiler and output trees.
Verify a real product with [the authenticated 23 downloads](candidate-project-receipts.md#verify-a-new-private-candidate).
Record the trusted full commit. For the Windows control only set
`REVISION=7057f31f4c8d7e74690373e0f9b65070550b204c`. Use the
[separate public test](../../tools/rust-qa/prototype/offline/candidate-project.md#separate-public-availability-test)
then [restore one project tree](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
through `fetch`. Disconnect external networking. Stay in the same shell
at `$work/project`.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/candidate_linux.py" "$REVISION" "$PROJECT" \
    "$work/downloads" "$work/originals.tar"
echo "ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e  $work/originals.tar" |
    sha256sum --strict -c -
python3.13 -IB "$qa/candidate_project.py" verify "$PROJECT" "$work/downloads"
```

An anonymous fetch recovered tree `a3cf509f851b451060114a4470113fd5e2dca293`,
485 upstream downloads and one tracked patch. The offline checks gave
two distinct results.

- The regular 111,575,040-byte TAR has 460 original and twelve modified
  registry archives, 13 GUI inputs and one realtime input. For both
  Linux layouts expect `pathsSha256`
  `0fef472f2bcbc31760cc89d40b8a4c1419e9ad49454d4cb2056073de7a170a3b`.
  For the Windows x64 assessment cache expect
  `69d57951e8746003647c95bb20d12cc83acfa23f7645b5ad198af22fb65c76c5`.
  Both path maps matched staged files at `2d29029e`. The early plan
  alone covers acquisition. The importer derives both maps independently
  and checks the actual private ZIPs against them.
- The separate trial changes 14 archives, including libloading and
  wit-bindgen. Expect `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.
  The two test DLLs and four fixtures it excludes remain in the regular
  sources. Review [the remaining prebuilt files](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives)
  separately. Keep the acquisition cache outside delivery.

## Windows x64

Provision the [pinned tools](windows-public-e2845a6c.md#prepare-the-tools)
independently. Set `host` and `std` to their absolute directories. Use
a fresh restored project at `7057f31f` or a reviewed successor. This
command modifies the disposable checkout and admits only the regular
TAR as dependency input.

```bash
mkdir "$work/out"
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home --tmpfs /scratch \
    --ro-bind "$PROJECT" /early --ro-bind "$work/originals.tar" /originals.tar \
    --ro-bind "$host" /host --ro-bind "$std/llvm.tar.xz" /inputs/llvm.tar.xz \
    --ro-bind "$std/x86_64.tar.xz" /inputs/x86_64.tar.xz \
    --bind "$work/project" /scratch/project --bind "$work/out" /out \
    --setenv HOME /tmp --setenv PATH /usr/bin:/bin --chdir /scratch/project \
    -- /bin/bash tools/rust-qa/prototype/offline/windows/candidate_pair.sh \
    --regular-tar /early /originals.tar /out/pair
```

Use another empty checkout and output directory for the [14-change
rebuild](windows-project-recovery.md#rebuild-two-windows-x64-applications).
Use the same revision and tools. Expect zero missing inputs. Compare
the two programs and compiler records separately. A modified TAR or a
different workflow digest must stop the regular trial before extraction.
The older fixture patch failed against the new YAML reader. The updated
[guest](../../tools/rust-qa/prototype/offline/windows/candidate_pair.sh)
uses a dedicated fixture patch on current readers and preserves the
older route for historical products.

Both offline guests produced byte-identical editor and worker images
at `7057f31f`. The editor receipt records the selected registry digest.
Keep its two distinct versions. Do not substitute the reduced receipt
for a regular build.

| Windows x64 result | SHA-256 |
| --- | --- |
| Editor, both builds | `903ab37116577c4120ab406a13da56c6f146731a9a78760039727b0335b06a64` |
| Worker, both builds | `c56b979cce31da68833068f7960909f7541ab4a175172c16125540ad67c606b3` |
| Worker receipt, both builds | `331e1ae595e203c8cb7ea300663c8632bff0f9e5d69a5afc7faf2486f405043c` |
| Regular editor receipt | `1a167d7016af3f38d081cf4d11910e7ea1ec927c8b43e57329b34a8d3cb7fb7c` |
| Reduced editor receipt | `d236a2fb8ba694c3b898cc6de724a67715c7fcc2c0511e5c42d233d9f2a480e8` |

The regular guest also regenerated both vendor archives and replayed
the source stage with actual desktop and worker receipts and a synthetic
starter record. It accepted 460 originals and twelve modifications.
The replay itself compiled nothing. No Windows program ran.

## Linux x64

Use `REVISION=2d29029e55ef8bef927eeb3224e9a9cfa027bee2` for this control.
Use the same regular TAR recovery above and the [Linux prerequisites](linux-recovery-9694c2ee.md#recover-the-regular-inputs).
In a new offline guest with the clean restored checkout mounted at
`/work`, the verified regular TAR at `/originals.tar`, host tools at
`/host` and an empty `/results`, run the following commands.

```bash
cd /work
echo 'ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e  /originals.tar' |
    sha256sum --strict -c -
tar -xf /originals.tar
ln -s /host artifacts/rust/toolchain
mkdir -p tools/rust-qa/gui/artifacts
OBSERVER=$PWD/tools/rust-qa/prototype/offline
```

Follow [build and verification](linux-recovery-9694c2ee.md#build-and-check-the-actual-archives)
and [relink both GUIs](linux-recovery-9694c2ee.md#relink-the-two-gui-programs)
with this revision and observer. Use the new hashes below. The Cloud
guest used a locally staged TAR with the same digest as the later public
reconstruction. It authenticated 472 registry archives without fetching,
reproduced the four-graph inventory and built the portable package and
Flatpak. The existing egui and hyper-util warnings remain. Both modified
programs contained the synthetic request. The check matched 290 editor
and 286 Notebook compiler units. Keep the original and modified builds
separate. Packaging timestamps and toolchains can affect archive hashes.

| Local result | SHA-256 |
| --- | --- |
| Portable TAR | `25e8fff002aac5ba0da8626ff9c1fdf51cb4b7e96ccaed7574c7901a3b6c0648` |
| Flatpak | `a81446164e4a3f3a05170e989df69f44dd5646686b9934be6107e2c1ea870ed7` |
| Relinked editor | `68b8f2484324ac03a1e600c7305c31854c7a110161ab99fc6594502331d60d98` |
| Relinked Notebook | `6410f7587aca753848d972d43200873186767cd82e9e2232388a946283cbc938` |

## Microsoft and WiX evidence

Use an authorized observer checkout at `cd4d7cca` or a reviewed descendant
with the product commit available locally. Follow [Microsoft and WiX
input preparation](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
using the `7057f31f` control above. Keep the two upstream TARs private.
Run from the observer repository with a fresh output directory and
the six verified project files in `PROJECT`. Set `downloads` to the
verified registry cache and `wix` to the original WiX 6.0.2 TAR.
Use absolute paths. Leave the guest offline after acquisition.

```bash
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/windows/candidate_terms.py" "$REVISION" "$PROJECT" \
    "$downloads" "$area/windows-rs.tar.gz" "$wix" >"$area/expanded.json"
sha256sum "$area/expanded.json"
```

At this product revision the two project packs from the separately
prepared local and anonymous checkouts were identical. The offline
comparison used the local project pack and retained pinned vendor
inputs. The expanded report SHA-256 was
`4edd95fafd2ea7a8df62277084b71ef3ceb1c6a0e7cd33cf186efddee1ff83e1`.
The previous reader at `7057f31f` gave
`930b26b882d197438c8a47ec0b66b67ddab30b8cdf525e6bd7750698561dd0bb`.
All fields outside `expandedStreams` matched. Use the original reader
for historical report hashes.

- The eight windows-rs 0.52.6 import libraries, MIT and Apache texts
  matched Microsoft. The MIT selection covers only those imports.
  Retain their source and notices. Verify separate rights for any
  Microsoft code included by the actual link, including older links
  and separate MSVC applications. Follow [the operator decisions](msi-operator-obligations.md#decisions-for-the-operator)
  for provider, license, user and VM records and any applicable REDIST
  list, downstream conditions and AGPL compatibility.
- The MS-RL matched. None of the 3,679 Git blobs or four expanded
  streams (19,261,440 bytes) contained an entire unmodified Merge DLL
  or validation database from the six in WiX. The check examines the
  raw bytes and one layer of the two XZ frames, gzip source TAR and
  zlib FAT image. Partial copies, transformed code, deeper compression,
  build output and historical downloads require separate review.
- Preserve the [179-file independent build record](wix-candidate-rebuild.md#source-and-redistribution-decisions).
  Keep the 193-file diagnostic SDK, full upstream TAR and proprietary
  tools out of the recipient selection. For any supplied WiX code check
  the matching sources, full MS-RL and notices. Resolve the operator's
  earlier prebuilt use by entity, dates, revenue and support terms.
  The source build cannot settle those historical facts.

## Outstanding delivery and local checks

Follow the [six operator and recipient steps](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
using one new corrected product commit. Preserve the editable changes,
dependency sources, modified generator, build and installation scripts,
notices and relinking materials. With network downloads provide equivalent
access to Corresponding Source at no extra charge. Test availability
through the recipient's account, retain evidence for the entire applicable
period and address earlier gaps. A Git fetch or an expiring Actions
listing cannot establish that delivery.

**Not performed here.** An independent person must provision tools,
retrieve the exact materials, edit, rebuild, relink, install and record
the results. Obtain the actual [private downloads](candidate-project-receipts.md#verify-a-new-private-candidate),
check [18 native WiX paths](wix-candidate-rebuild.md#native-comparison-still-required),
[bind twice on Windows x64](candidate-project-receipts.md#disconnected-windows-x64-binding)
and reassess both MSIs and installed notices. Run the [Windows x64 and
GNOME procedures](candidate-checks.md) with isolated test profiles
and synthetic data. ARM64 remains experimental with package builds only.
No current private run, native acceptance, operator clearance or release
approval follows from these controls.
