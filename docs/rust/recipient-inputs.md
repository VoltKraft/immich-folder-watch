# Recipient inputs and the private WiX handoff

The December 22, 2026 Cloud control used
`8d59f0158a3bb8efb1c46a037a8acec38e123cfd` on `rewrite/rust`.
Use the matching product checkout and readers throughout. The new
recipient can obtain the Microsoft import sources without acquiring
the eight published libraries or any WiX files. The WiX comparison
can likewise use a selected source tree without the full upstream
TAR. The regular Windows producer still downloads the full WiX TAR.
Keep that download and the operator's caches private.

These are two separate acquisition checks. For an actual delivery
[authenticate the complete private downloads](candidate-project-receipts.md#verify-a-new-private-candidate)
and use the recipient's account to check the source route. For a public
control [restore just the product commit](../../tools/rust-qa/prototype/offline/candidate-project.md#separate-public-availability-test).
Use the independently verified full `REVISION`, not the current tip of
a moving branch. Start in the restored project root. Retain the six
project files in `PROJECT` with their verified pack hash.

For a new x64 trial [check the acquired files together](candidate-project-receipts.md#check-the-retrieved-installer-sources)
with the original project and installer recipe. Preserve the standalone
rebuild output and keep the operator TAR away from the recipient.

## Microsoft sources from Git

Use a fresh private Debian 13 x64 guest, Python 3.13, Bash, coreutils
and Git with partial fetch and `--no-lazy-fetch` support. Git 2.47.3
worked here. Allow HTTPS to GitHub without credentials or alternate
object stores. Use a private filesystem supporting hard links and a
new output path.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
w=tools/rust-qa/prototype/offline/windows
python3.13 -IB "$w/git_imports.py" "$area/sources.tar" > "$area/microsoft.json"
echo "eb6b8f174f2ae0c49b54e54bd991c6a6997f7dbc9d94b3de0a956b354026fbda  $area/sources.tar" |
    sha256sum --strict -c -
```

The [reader](../../tools/rust-qa/prototype/offline/windows/git_imports.py)
requires one upstream commit, initially without blobs. It authenticates
the entire tree listing and the 399 selected paths before requesting
their contents. After fetching, it checks the exact object set and
the SHA-256 manifest. The common 396 files include the WinMD inputs,
metadata reader, generators, C baselines and both license texts.
The other three are the GNU generator, its manifest and README. The
generated `source-sha256.txt` covers the common files. The TAR digest
covers the entire selection. Stop on any unexpected object or digest.

In a second disconnected guest use only the reconstruction inputs
in [the tool list](windows-imports-e2845a6c.md#repeat-without-the-original-libraries).
Set `llvm` to the absolute pinned LLVM-MinGW archive. Keep the published
libraries, operator archives and Cargo caches outside this guest.

```bash
set -euo pipefail
w=tools/rust-qa/prototype/offline/windows
python3.13 -IB "$w/recipient_imports.py" rebuild "$llvm" "$area/sources.tar" > "$area/rebuilt.json"
sha256sum "$area/rebuilt.json"
```

The control matched 20,551 signatures across 371 libraries and
regenerated all three GNU LLVM archives byte for byte. The result
SHA-256 was `218a5f939c6202934640aaede95d9d012e6a499a1ffa9b9b35979499a2ee55ea`.
The i686 library is a source input only. No target programs ran here.

Separately, on an authorized operator host run the [full upstream
comparison](regular-fixtures.md#microsoft-import-sources-and-permissions).
Use separate output paths. At this revision 485 anonymous downloads
and a tracked patch reproduced both 486-input TAR checks. The eight
registry libraries and both original texts matched Microsoft. The
operator's export had the exact digest above. Five of the eight libraries
were compared only. The operator report SHA-256 was
`0d1e9b0fd0069aa3ed83e14c452fe225d456128020e86c3b9893f7277cc04fca`.
The scan found no entire copy of any of the four Merge DLLs and two
validation databases in 3,687 project files and four expanded streams.
This leaves partial copies, deeper compression, generated outputs and
previous transfers for separate review.

## WiX subset and build record

In a fresh private guest [obtain the original Git text selection](wix-candidate-rebuild.md#prepare-a-clean-project-and-editable-sources)
and [verify the separate icon](wix-candidate-rebuild.md#rebuild-in-a-disconnected-linux-guest).
Use the two original files before any local edits. Set `area`, `reader`
and `icon` as in those instructions. Disconnect networking and run the
following block. Copies in `pair` must be single regular files.

```bash
set -euo pipefail
umask 077
mkdir "$area/pair"
cp "$area/inputs/texts-originals.zip" "$area/pair/"
cp "$icon" "$area/pair/stub.ico"
python3.13 -IB "$reader/wix_recipient_subset.py" "$area/pair" "$area/subset" > "$area/created.json"
python3.13 -IB "$reader/wix_recipient_subset.py" --verify "$area/pair" "$area/subset" > "$area/verified.json"
cmp "$area/created.json" "$area/verified.json"
```

The [subset reader](../../tools/rust-qa/prototype/msi/wix_recipient_subset.py)
checks 1,028 original texts, recreates the historical DTF resource
from 396 messages and includes the icon. It verifies all 1,029 paths
and file hashes, then independently recreates the compressed archive on
readback. This TAR is comparison material only. Never load the damaged
DTF resource. Retain the editable texts and modifications separately.
The original reference digest and the actual subset digest have distinct
meanings. Compression can vary across environments. Compare each build
in its own interpreter and compression environment.

After [the preview and managed build](wix-candidate-rebuild.md#rebuild-in-a-disconnected-linux-guest),
use the independently authenticated SHA-256 of `project.pack` as
`packSha256`. For this anonymous control the two separate acquisitions
agreed on `f2ecabbccd84b36ed412c59510201ef0664de672d1e7be4100ce91989276ee2c`.
For an actual candidate use the value in the authenticated `projects.json`
under `sources.windows-project-sources.sha256.project.pack`, where
`project.pack` is a single key. Set `tree` from the same authenticated
report's top-level `tree`. For a public control use `git rev-parse
"$REVISION^{tree}"` in the verified checkout. Keep the original build
reports byte for byte. Run this with the updated reader and matching
checkout. Historical checks use their original command syntax.

```bash
for kind in preview managed; do
    python3.13 -IB "$reader/wix_recipient_subset.py" --verify "$area/pair" "$area/subset" \
        --match "$kind" "$area/$kind.json" "$REVISION" "$tree" "$packSha256" \
        > "$area/match-$kind.json"
done
```

The current check binds the effective source digest to the revision,
tree, project pack, original reference, unedited inputs and comparison
report. Supply the intended mode explicitly. It checks the complete
preview, input set, adaptations and both manifests. Managed mode also
requires the Linux compiler and reference record, patch and full layout. It
does not authenticate the producer or grant build rights. In the
Cloud run Python 3.12 and 3.13 agreed on the subset. The managed build
used Python 3.13, verified Windows .NET SDKs, the retained Linux SDK,
support packages, notices and pinned icon. It matched 161 paths,
26 assemblies and five binding checks. Existing compiler warnings
remain in the log. Both authenticated [historical product
records](candidate-e2845a6c.md#verify-the-transfer) agreed with the 161
paths including the 113 staged files. Only the 18 paths for
`wixnative.exe` and `burn.exe` remained outside this comparison.
The verifier rejected both original SDK receipts when checked against
the different effective TAR. A managed-only attempt to export an SDK failed as
required and left no package.

| Control at `8d59f015` | SHA-256 |
| --- | --- |
| Effective source TAR | `02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb` |
| Subset receipt | `1910b53f8afcf7ef5f4cffc1d93bba2f00d57ca4aa4153e080dcf25b12007e59` |
| Preview | `aa1d2c5e2a0b5e6c7a46a506e7fe1a509092218860c7e7c62e3f19bb54e3fd46` |
| Managed report | `66cc5d0ad9b2bf01650f4bceacd9505e823ff3e600caad110999ca79fa6d6a21` |
| Matched managed report | `c07fa5d4524d009b28a029b4bca7fe40934f030ab0b4b982a628c0b1717dbdde` |

## Complete comparison at 13cff805

The earlier checker could accept the correct input TAR with an empty
managed layout, missing support packages or changed approval flags.
Do not rely on its match summary. Verify the original report with the
updated reader. For new evidence use the same revision for the source
tree, comparison and binding. A successful match verifies file contents.
Keep the recipient's identity, acquisition history and build logs
separately. A copy of another person's valid report can also match.

Two anonymous one-commit fetches of
`13cff805b5c445cc9ca8d4e1d96b4f7bb5756644` agreed on all six project
files and tree `e0f776d18e39b91db3752486279f9e64de142741`.
The first supplied a clean checkout for WiX. The second recovered
485 downloads plus the tracked patch and repeated both 486-input
checks offline. The Microsoft operator comparison agreed with the
earlier eight import libraries, notices and source TAR. The four
expanded streams and all 3,688 files passed the limited whole-file
check for four merge DLLs and two validation databases. This does
not assess generated products or the right to supply any tool.

| Private control | SHA-256 |
| --- | --- |
| Project pack | `2fd613c96997a36d2a78e2698f3440ca249d5250612d261051733d846b6c8e7f` |
| Microsoft and WiX operator report | `05692af4c0859f18fce57807ba8bab2582199e3263a55aebb9fd32d1fc2c34b8` |
| WiX preview | `76ddf471e0f30b537ec2638959335b3c8b3dc3981ee0f8343ff2045d34b42eb1` |
| Linux managed build | `4dbef4620cc6eebf4b5b9ac603562e00df7b1d35b97fe3291410e263a5de2ac3` |
| Matched preview | `e1c957641b9576950b224e774b4d7a4b880f20033f8983e66bcc4799149c16a3` |
| Matched managed build | `3cf3da68cd9cec791e6df8a7a36083708ca20710e3a1b1a9609b2bcb9bdac588` |

The same subset digest and all 161 managed paths matched. Only the
revision, tree and project pack changed in the two original comparison
reports from `8d59f015`. Both reference notice profiles passed. Keep
the twelve CS0108, CS1701, SYSLIB0012 and SYSLIB0021 warnings. Export
of a managed-only SDK failed as required.

The new reader rejected ten invalid preview comparisons and thirteen
invalid managed comparisons. They covered swapped modes, removed
inputs, changed manifests, missing outputs, false claims and different
trees. The [SDK receipt check](../../tools/rust-qa/prototype/offline/recipient_sdk.py)
accepted both authenticated `e2845a6c` SDK receipts under their own
full TAR identity. It rejected each with an incomplete x64 helper,
malformed raw pack hashes or the subset identity. The check allows
two variable raw NuGet pack hashes after validating their format. It
compares the effective source separately before checking the remaining
normalized receipt. No historical project hash is used for a new MSI.

For the next native trial retain `recipient.json` with the original
comparison and build logs. Recheck the independently authenticated
`projects.json` hash, MSI and build hashes, and the original WiX report
digest as in the [binding commands](candidate-project-receipts.md#disconnected-windows-x64-binding).
Use [the five local inputs](recipient-outputs.md#rebuild-the-two-installer-dlls)
and require `usedLocalInputs=true` for this trial. The original
download remains a separate control. Neither result establishes who
built the files or whether the source route remained available.

## From the two application links to the ZIP

[Reassemble the Windows portable archive](recipient-outputs.md#reassemble-windows-x64-on-linux)
with two fresh starter links and the matching notice inventory.
Compare the original Linux products and the separate Windows ZIP and
MSI against the [same project report](recipient-outputs.md#compare-the-rebuilt-files).
Use the private SDK only for the native installer step.

## Remaining native and operator evidence

**Not performed.** Use the [new native command](wix-candidate-rebuild.md#native-comparison-still-required)
on the licensed disconnected Windows x64 VM. The earlier diagnostic
deleted its temporary package before the next step. Now the unedited
native build can preserve the pinned 179-file archive at a new path.
Require the other 18 native paths, both synthetic binding checks and
the native receipt. The subset verifier rechecks the native compiler
and package records and the saved SDK digest with `--sdk`. Pass this
exact file to [both x64 product links](candidate-project-receipts.md#disconnected-windows-x64-binding).
Keep the original producer reference used for MSI identity alongside
the effective local TAR hash. The two hashes are not interchangeable.

Complete the [six operator steps](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
In particular preserve the Microsoft MIT notice, disclaimer, alternative
Apache text, WinMD README and editable tools. Check each host, user,
VM, automation entitlement, linked file, redistribution grant and
applicable REDIST list independently. Obtain the actual historical
WiX entity, user, dates, revenue basis and support evidence. For WiX
code supplied to others preserve the actual sources, full MS-RL and
credits. Review third-party terms for the icon, headers and DTF inputs.

For network downloads provide equivalent source access at no extra
charge with clear directions alongside the program. Preserve the actual
modifications, dependencies, generator, build and installation scripts,
relink materials and any required installation information. Record
availability throughout the applicable period and address historical
gaps. The new acquisition procedures are reproducibility checks. They
cannot establish prior access, operator rights or independent acceptance.
A separate recipient must still acquire, edit, rebuild, relink, install
and document results with their own authorized tools and account.
