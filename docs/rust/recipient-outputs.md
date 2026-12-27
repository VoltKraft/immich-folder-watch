# Compare the five x64 recipient outputs

Use the [complete verified import](candidate-project-receipts.md#verify-a-new-private-candidate)
from **one** authorized private product revision, including
`--project-report` and `--notebook-report`. Use the updated observers
in this checkout. Keep both original listings, all 23 ZIPs, the manifest
and the three JSON reports. Authenticate the full revision and the
SHA-256 of `projects.json` separately. Repeat the import if an older
report lacks `consumer-compiler.json` or `portableSha256`. The pinned
[historical observer](recipient-record-e2845a6c.md) remains specific to
`e2845a6c`.

The [reader](../../tools/rust-qa/prototype/offline/recipient_outputs.py)
compares the program bytes inside the original downloads. Only the
Windows payload's **inner** ZIP is a portable product. The outer
`payloadSha256` includes the guard, event messages and build records.
Keep that original download for binding.

| Rebuilt file | Authenticated value in `projects.json` |
| --- | --- |
| Linux portable TAR | Linux x64 source hashes, `portable/immich-folder-watch-linux-x64.tar.gz` |
| Flatpak | Linux x64 source hashes, `flatpak/immich-folder-watch.flatpak` |
| Job Notebook | Linux x64 source hashes, `job-notebook` |
| Windows portable ZIP | `installers.x64.portableSha256` |
| Windows installer | `installers.x64.msiSha256` |

The Linux x64 hashes are under `sources.rust-linux-inputs-x86_64.sha256`.
The import checks the Notebook compiler against the same executable
and workflow run. The MSI reader checks the inner ZIP against the
MSI and repeat package receipts. The x64 and experimental ARM64
installers retain separate records. Only successful package builds
are required for both ARM64 platforms.

## Reassemble Windows x64 on Linux

In a fresh private Linux x64 environment use Bash, Git, Python 3.13,
Bubblewrap, the pinned Rust host, LLVM-MinGW and the two different
Windows target archives. Prepare the [regular 14-change TAR and
Windows build](regular-fixtures.md#windows-x64-checks-in-linux-guests).
Run the [regular guest block](regular-base64.md#windows-x64) to
populate `$work/project` and `$work/out/pair`. Retain the generated
registry and GUI inputs in the checkout. The pair must contain just
the editor, worker and their two records. Reserve writable temporary
space and use a local filesystem supporting hard links.

Separately obtain `x86_64-pc-windows-msvc.tar.xz` under `$std` from
the [pinned support inputs](windows-support-recovery.md#repeat-twelve-links-without-windows-tools).
Use a separate preparation tree. This target provides only Rust metadata
for the starter. The two applications use the GNU LLVM target.

For a real candidate set `area` to the verified import directory and
keep `archives` set to the original ZIP directory. The extra receipt
must be the original from the same product. The following commands
use the host and guest paths from the regular build. Leave the guest
offline.

```bash
set -euo pipefail
umask 077
test "$revision" = "$REVISION"
support="$archives/windows-support-x64-$REVISION.zip"
python3 -IB - "$area/verified.json" "$support" <<'PYTHON'
import hashlib, json, pathlib, sys
verified, support = map(pathlib.Path, sys.argv[1:])
row = json.loads(verified.read_bytes())['windows-support-x64']
with support.open('rb') as stream:
    if row['archive'] != support.name or hashlib.file_digest(stream, 'sha256').hexdigest() != row['sha256']:
        raise ValueError('Different support archive')
PYTHON
receipt="$work/out/original-launcher.json"
test ! -e "$receipt"
unzip -p "$support" prototype-worker/launcher-compiler.json > "$receipt"
extra=(--launcher-receipt /out/original-launcher.json)
```

For a source-only control without a private download skip that block
and set `extra=()`. Keep the two cases distinct. Continue with new
output paths and a checkout containing the updated readers.

```bash
set -euo pipefail
umask 077
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home --tmpfs /scratch \
    --ro-bind "$host" /host --ro-bind "$std/x86_64-pc-windows-msvc.tar.xz" /std.tar.xz \
    --bind "$work/project" /scratch/project --bind "$work/out" /out \
    --setenv HOME /tmp --setenv PATH /host/bin:/usr/bin:/bin --setenv LC_ALL C.UTF-8 \
    --setenv CARGO_NET_OFFLINE true --chdir /scratch/project \
    -- /bin/bash -euo pipefail -s -- "$REVISION" "${extra[@]}" <<'GUEST'
rev=$1
shift
test "$(git rev-parse HEAD)" = "$rev"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
ln -s /host artifacts/rust/toolchain
review=artifacts/rust/combined-profile/runs/candidate
python3.13 -B tools/rust-qa/combined-profile/run.py --output "$review"
python3.13 -IB tools/rust-qa/prototype/offline/windows/recipient_portable.py \
    "$rev" /out/pair /host /std.tar.xz "$review/inventory.json" \
    /out/immich-folder-watch-windows-x64.zip "$@" > /out/portable-check.json
GUEST
```

The [assembly reader](../../tools/rust-qa/prototype/offline/windows/recipient_portable.py)
links the starter twice with named OS imports and authenticates the
Linux Rust tools and MSVC target archive. For the new revision it
reconstructs the Windows compiler metadata. All other record fields
must reproduce the original native reference after substituting its
revision. Expect `nativeBuilt=false` and `reconstructedNativeReceipt=true`.
Require `launcherReceiptMatched=true` for a real candidate. Neither a
reconstructed record nor the resulting ZIP proves native compilation.
Keep the control ZIP private.

The two assembled ZIPs must agree byte for byte. Before retaining a ZIP
the reader verifies the three programs, their compiler records, the
notice manifest, selected grants, runtime terms and embedded data. Keep
the full generated inventory directory, including the target graph,
and the prepared GUI cache. A lone `inventory.json` is insufficient.
Record the actual Microsoft imports separately from static runtime
objects. The [MinGW terms](mingw-rights.md#runtime-terms-for-the-four-af03720d-files)
cover only that component. No installer or cabinet is inspected here.

## Rebuild the two installer DLLs

For the independent x64 procedure start with the regular build and
portable ZIP above. Reserve at least 512 MiB of free working space
on the portable output filesystem in addition to the compiler
directories. On the same offline Linux guest run the following block
from the same host shell. Use the verified Rust host and target
archive from the starter step. Keep the source checkout read-only
and use a fresh output directory.

```bash
set -euo pipefail
umask 077
test ! -e "$work/out/local-inputs"
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home --tmpfs /scratch \
    --ro-bind "$host" /host --ro-bind "$std/x86_64-pc-windows-msvc.tar.xz" /std.tar.xz \
    --ro-bind "$work/project" /scratch/project --bind "$work/out" /out \
    --setenv HOME /tmp --setenv PATH /host/bin:/usr/bin:/bin --setenv LC_ALL C.UTF-8 \
    --chdir /scratch/project -- python3.13 -IB \
    tools/rust-qa/prototype/offline/windows/recipient_support.py \
    "$REVISION" /host /std.tar.xz /out/local-inputs > "$work/out/support-check.json"
cp "$work/out/immich-folder-watch-windows-x64.zip" "$work/out/local-inputs/"
(cd "$work/out/local-inputs" && sha256sum *.zip message-resource/* process-guard/*)
```

The [reader](../../tools/rust-qa/prototype/offline/windows/recipient_support.py)
links the process guard with named imports and generates the event
resource from `Messages.mc`. It uses no Microsoft SDK import libraries
or Windows resource compiler. Require two matching links for each DLL,
`reconstructedNativeReceipts=true` and `nativeBuilt=false`. The
Windows records use the original metadata format, including the hosted
linker path. A changed path or tool requires review.

Use exactly these five files for the [offline recipe comparison](candidate-project-receipts.md#offline-x64-comparison)
and [licensed Windows binding](candidate-project-receipts.md#disconnected-windows-x64-binding).
Copy the directory beside the three verified handoff files only when
permitted. Keep logs, support report, and application build evidence
outside it. Require the exact five hashes in `localInputs`. The
operator still needs every original download, including the outer ZIP
and its `windows-package.json`. The local binder verifies the rebuilt
files against the imported report without copying the hosted ZIP.

### Experimental ARM64 support on Linux

Use the [ARM64 portable procedure](msi-decisions-e2845a6c.md#recheck-the-three-payload-files-before-a-new-msi-decision)
in a separate guest with the same product revision. For the DLL block
above mount `aarch64-pc-windows-msvc.tar.xz` at `/std.tar.xz`, add
`--arch arm64` to `recipient_support.py` and copy only
`immich-folder-watch-windows-arm64.zip` beside its four outputs.
Keep x64 as the default. Check `target=aarch64-pc-windows-msvc` and
`experimental=true` in the ARM64 report. Both DLLs must match their
target-specific image hashes on two Linux links.

The ARM64 message record uses the [archived event reference](../../tools/rust-qa/prototype/offline/windows/recipient_package.py).
The guard reference is reconstructed from the named imports, pinned
image and compiler metadata at `e2845a6c`. Keep the Linux report with
the reconstructed records. No Windows program runs during these checks.
The [x64 binding comparison](candidate-project-receipts.md#disconnected-windows-x64-binding)
remains x64 only. The experimental target still needs its own successful
MSI build on an authorized Windows host.

## Compare Windows imports and WiX binary inputs

Use the operator's offline Linux x64 guest with GNU binutils for PE
x86-64 at `/usr/bin/objdump`, Python 3.13 and the [pinned original
WiX TAR](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
at `wix_tar`. Keep this archive outside the recipient build. Compare
only authorized local copies. Use the five files and the two original
Linux reports above. Authenticate their SHA-256 values independently
from the build logs as `portable_pin` and `support_pin`.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline/windows
test ! -e "$area/pe.json"
python3.13 -IB "$qa/recipient_pe.py" "$REVISION" "$work/out/local-inputs" "$wix_tar" \
    --portable "$work/out/portable-check.json" "$portable_pin" \
    --support "$work/out/support-check.json" "$support_pin" > "$area/pe.json"
sha256sum "$area/pe.json"
```

The [reader](../../tools/rust-qa/prototype/offline/windows/recipient_pe.py)
compares the import names with the compiler records. Review any delay
imports, changed dependencies or direct runtime DLL requirement. It
also checks the portable ZIP, its entries, the unpacked notices, both
DLLs and their records for the exact bytes of four Microsoft Merge DLLs
and two validation databases from WiX. No programs are executed.

On December 22, 2026 a single-commit acquisition of `4e5c443e` and
a disconnected cross-build produced the following results. Both
assemblies gave portable SHA-256
`eacb1d001df3e533decf5313015b39bb5a230f25a56a88f3263d170bdb6f5ace`.
Python 3.12 and 3.13 produced identical PE report SHA-256
`bc4ea3695aa748138edb2eaeab560d57fb874f307a5b2691387a5c9a612636b8`.

| Local file | Imported DLL names | Of which api-ms-win-crt contracts |
| --- | ---: | ---: |
| Editor | 29 | 10 |
| Worker | 25 | 12 |
| Starter | 2 | 0 |
| Process guard | 2 | 0 |
| Event messages | 0 | 0 |

No complete reference file matched, including in the 1,649 notice
entries. The portable ZIP contained no runtime DLL. The Windows CRT
contracts refer to OS services. The link maps separately retained
nine and seven objects from the MinGW `libmsvcrt.a` for the editor
and worker. Review the [static terms](mingw-rights.md) and actual
host grants separately. The check cannot exclude transformed or
partial copies, further nesting, dynamic loading or installer additions.

The one-commit reader reproduced the full-history `0.2.2738` recipe.
Changing any one of the five files failed the comparison. A second
control used an inert MSI placeholder and a synthetic binding made
from a preview and historical SDK metadata. Both Python versions
rejected a different guard, numeric success value and contradictory
WiX record. No new MSI, recipient access or Windows use was demonstrated.

## Compare the rebuilt files

**Pending for a real private pair.** Use the [Linux recovery and relink
commands](regular-fixtures.md#linux-x64-build-and-relinking) and the [disconnected Windows
binding](candidate-project-receipts.md#disconnected-windows-x64-binding).
Keep the original Linux results before modifying any source. Preserve
the original binding report, comparison and private logs. In a separate
private offline Linux x64 guest use Python 3.13, Git, Flatpak, OSTree
and binutils. The observer checkout must contain the authenticated
product commit and its Git tree. Use `/usr/bin` tools and a private
writable `/tmp`. Retain the hashes and mismatch output before retrying.

Set `projects` and `report_sha256` to the authenticated report path and
digest. Set `linux_results` to the original build directory containing
`portable/` and `flatpak/`. Set `portable` to the locally reassembled
Windows ZIP and `linked` to the private Windows results directory with
`prototype.msi` and `build.json`. Move files between systems only if
authorized. Do not copy SDKs or operator credentials.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/recipient_outputs.py" "$REVISION" "$projects" \
    --report-sha256 "$report_sha256" --linux "$linux_results" \
    --portable "$portable" --linked "$linked" > "$area/outputs.json"
```

One or more of `--linux`, `--portable` and `--linked` may be used
separately where the files reside. Only a check of all five programs
can return `allFiveFilesMatched=true`. Expect three additional receipts
for Flatpak, Notebook and MSI. Linux comparison reimports the verified
bundle, rejects critical diagnostics, checks the application tree,
runtime policy, ELF imports, licenses and SPDX inventory without
installing it. Windows checks do not run any executable.

An original file copied into a result directory will also match.
Retain acquisition evidence, source hashes, commands, local changes,
failed attempts and actual rebuild, relink and installation logs from
the independent recipient. Keep `accessVerified`,
`independentRecipientVerified` and `distributionApproved` false.
Resolve [source access and operator rights](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
and [desktop acceptance](candidate-checks.md) separately.

## Verify the returned Windows binding

**Not run on a new native build.** After the [licensed Windows
binding](candidate-project-receipts.md#disconnected-windows-x64-binding)
use the same offline observer and pins as above. Authenticate
`recipient_sha256` separately from the received files against the
original VM record. Set `subset_sha256` to the effective
`sourceSha256` from the [independently verified WiX subset](recipient-inputs.md#wix-subset-and-build-record).
Compression can affect this hash. The upstream TAR hash identifies
different bytes. Use lowercase SHA-256 values.

Keep the five rebuilt files in `local_inputs` in their original layout.
Keep the unchanged `recipient.json` with the linked MSI and build record.
Set `native` to the original `native.json`. Where copies are restricted,
perform the comparison in an authorized environment and retain only
permitted evidence. Keep the SDK on the licensed VM.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
portable="$local_inputs/immich-folder-watch-windows-x64.zip"
test ! -e "$area/binding.json"
python3.13 -IB "$qa/recipient_outputs.py" "$REVISION" "$projects" \
    --report-sha256 "$report_sha256" --portable "$portable" --linked "$linked" \
    --binding "$native" "$recipient_sha256" "$subset_sha256" > "$area/binding.json"
```

Require `binding.bindingRecordMatched=true`, the same five input
hashes, the two product hashes and the exact native comparison hash.
The [observer](../../tools/rust-qa/prototype/msi/recipient_binding.py)
checks the builder and version provider against Git and repeats the
179-file SDK record comparison. For the current native route it
also compares the [retained notice record](wix-candidate-rebuild.md#verify-the-retained-windows-notices).
The Windows reader alone checks
the actual SDK, so expect `sdkBytesCheckedByObserver=false`.
Adding `--linux "$linux_results"` before redirection also checks the
other three products. Without it expect `allFiveFilesMatched=false`.
Keep the separate recipient access, local build and host evidence.
A matching report can be constructed from known hashes alone.

## Installer input control at 32a3361f

The December 22 Linux guest fetched
`32a3361f72bb5002ea38f804480e0eb20bdf6e95` without Git credentials.
It reproduced the 486 inputs and the same 14-change regular TAR as
`58ce4644`. The first run exhausted output space during packaging.
A fresh acquisition and offline build with temporary assembly space
reproduced the four application outputs from that first run. The two
portable assemblies matched. The documented DLL command reproduced
both DLLs and both reconstructed records. The observers were supplied
separately from these product sources.

| Local x64 input | SHA-256 |
| --- | --- |
| Portable ZIP | `71fd8411eb2ba7d60a5e8eafdcaa7b1c4657b9c667ab2d7e06d7de32d4e44244` |
| Process guard DLL | `89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657` |
| Process guard record | `7046c43afe9986d6d6f028886b973472341d0e335e08e4f4c8182ab9f5cecab2` |
| Event message DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |
| Event message record | `7b5f1303debde4a3059df856b1ad0b6f80d9f3d0241030a2ea538572ef8cd6ab` |

The full-history builder calculated version `0.2.2736`. A separate
clean one-commit checkout reproduced its recipe and package code
`{A1E2976C-3B5B-51AA-82BB-92218C5A83DF}`. Changing any one of the
five files stopped the comparison. **This used synthetic project and
build receipts with an all-zero placeholder MSI digest.** There was
no original outer payload and no binding. Never use those receipts
to authenticate a delivery.

For `e2845a6c` two fresh links of each helper matched the original
bytes. The guard and message files with the original portable ZIP
reproduced the actual version `0.2.2526` recipe. The two archived
SDK and host records passed inspection. Both installer staging and
verification commands accepted the original four linked files with
synthetic source references in disposable directories. These references
prove no source availability. Each target rejected ten
changes covering empty records, unreviewed fields, a changed generator,
binder, SDK or host, an SDK file digest in the product and a malformed
raw pack digest. No helper ran on Windows.

The first test run exhausted temporary space. A new guest with separate
temporary filesystems passed. Across both Python versions the general
runs skipped four pxfm checks that passed with explicit inputs and
eight checks needing retained `7dd1ec5`, `6a25a83` or `9b4e8e5`
files. Three Windows guest checks lacked `6dc70469` or `589014bd`
returns. PowerShell 7.7.1 parsed the native block only.

## December 22 control at 58ce4644

The Windows cross-build used an anonymous one-commit checkout of
`58ce464455a57ef9a420ba4ee3dae79e4ff7b931` and an offline guest.
The 485 downloaded inputs and the tracked patch reproduced the regular
TAR below. The Linux build and repeat packaging used locally staged
inputs with that digest. The new observers were supplied separately.
No private workflow ran.

The first inventory command after the Windows build failed because
its destination was outside `artifacts/rust/combined-profile/runs`.
Partial caches also failed to supply the full graph and GUI registry.
Two fresh packaging environments regenerated the four graphs in the
correct directory. Each reused the same four newly compiled application
files, linked the starter twice and assembled the ZIP twice. All four
archives matched. The second run also checked the extracted license
evidence against a separate read of the first archive.

| Local result | SHA-256 |
| --- | --- |
| Regular TAR, 486 inputs and 14 modifications | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Windows x64 portable, 11 files | `3e55ed242c42395ed1b80406e259014c107b2f3759b0ce9aff830e5625c1288c` |
| Nested notice ZIP | `d5006cecfb5fee62f659494958fcf4ddb0ad87f96a3b0d16812ed874d622e179` |
| Linux x64 portable TAR | `2176b7c65607be44d8547d8d389ccd64fb6ce91882a2df32bcac827aa05fccd6` |
| Flatpak | `f2bd90b41a67811766efea4e2e725c9b91d1c2c2ac675b3b450767ac3764983b` |
| Job Notebook | `53582c8aa5cdaaa322cb5a19af1241f9af0899afca7f8c91a24bfc306dcda17e` |
| Modified Wayland editor | `3892cba80ee07c892353b4cdf8d3afc7a25ba327140296eecf7e484fd2d3d04a` |
| Modified Wayland Notebook | `c24b1dad1b4cae756be25f3bc7d57ed12f78487f31299cc51afc4e822c99f20a` |

The Flatpak import verified 343 Cargo packages, 1,937 notices and five
fonts. Both modified programs contained `ifw_local_relink`. Preserve
the original binaries for the file comparison. The modified versions
test whether a recipient can change and relink the component.

### Microsoft and runtime evidence

Only the editor selected the [windows-rs import library](recipient-inputs.md)
with digest `7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465`.
Retain its MIT terms. The ten editor and twelve worker CRT import
names identify runtime dependencies. They cannot establish the origin
of static code or authorize shipping a Microsoft DLL.

| Link inputs | Editor | Worker |
| --- | ---: | ---: |
| MinGW startup and runtime objects including `crt2.o` | 34 | 31 |
| LLVM libunwind objects | 5 | 5 |
| SQLite objects | 0 | 1 |
| ring objects | 0 | 24 |

Keep the five [MinGW terms](mingw-rights.md#runtime-terms-for-the-four-af03720d-files)
and the LLVM exception with the applicable notices. The reader also
matched the five editor fonts, worker dictionary and 187 selected
notice texts. Identifying the RFC 7932 dictionary or a notice text
does not settle all reproduction rights. This trial changes no
`NOASSERTION` for either MSI, its editor, worker or notice archive.
It does not cover historical MSVC tools or WiX use.

### Scope of the historical comparisons

For `e2845a6c` the two fresh starter links and reconstructed compiler
record matched the original support ZIP. The Linux comparison passed
using the original three files and receipts from the 22-download
import, with a locally computed report digest. This tests the reader
only. No separately authenticated replacement report, original native
starter record for `58ce4644`, new MSI or independent recipient was
available. The five-file comparison against **new private downloads**
remains unperformed.
