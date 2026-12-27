# Public project recovery and MSI source access

**Technical rehearsal on December 21, 2026.** The public repository
served the same single commit to two isolated guests. Neither used an
Actions token, a prior checkout, a project pack from the producer or a
Cargo cache. Both used the Cloud HTTPS proxy. These were operator tests.
No independent person received a new package or confirmed access.
The [private Windows job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50923196785)
was skipped on the public repository. Keep the visibility guards.

## Reproduce the source check

In a fresh private Linux x64 guest with Git, Bash, curl, coreutils,
Python 3.13 and the verified toolchain, set
`REVISION=dabdd611a9be3c4d24b3ca26bad938a9846f15e5`. Follow the
[separate public test](../../tools/rust-qa/prototype/offline/candidate-project.md#separate-public-availability-test)
then the restore and fetch block in that guide. Keep `PROJECT` and
`work` set. From the restored checkout disconnect the network and run

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/offline
mkdir "$work/results"
python3.13 -IB "$qa/candidate_linux.py" "$REVISION" "$PROJECT" \
    "$work/downloads" "$work/results/originals.tar"
python3.13 -IB "$qa/candidate_project.py" verify "$PROJECT" "$work/downloads"
```

Repeat the [two MSVC notice builds](notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
in fresh restored copies with these same inputs. Use the bundled
readers and omit the historical copy from `$OBSERVER`. Separately run the
[operator check](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
and [WiX selection and managed build](wix-candidate-rebuild.md#recheck-at-the-recovery-commit)
with the revision above. The full operator TAR stays out of the guest.
Use the recipe and workflow at this commit. Its reviewed Windows workflow
SHA-256 is `ac4ca0ff73b5b7d85840b939a7a20be8092c614d4de4f4d7e159a1334b10fb2f`.
The previous workflow digest failed the WiX test after the new source
attachments were added. The updated pin covers both steps and the
extended final manifest. The binder and product inputs are unchanged.

The producer and both guests agreed on all six project files. Each
restored tree was `4ffb09e19ae39ec680fad67e134f8e6452461b9a`. The
first guest obtained 485 HTTPS inputs and one tracked patch. The
second independently fetched 1,025 distinct WiX blobs covering
1,028 paths and the separate .NET Standard MIT text. The managed
comparison used existing verified SDK media, six packages and the
icon. The operator independently checked the original WiX TAR and
windows-rs archive. This exercise did not test a fresh acquisition
of the SDKs or establish entitlement to use or pass on those tools.

| File or result | SHA-256 |
| --- | --- |
| project.pack | `f0ba3e5c97a89d20e23225237987236d96380101731d8bf6f50faf4c8aa2d8f4` |
| SHA256SUMS | `ab947437942a0ba7570a21817782bb77c28a56bdbb3fa651c426b45697b4538c` |
| inputs.json | `168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d` |
| Regular TAR, 11 changes | `c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b` |
| Separate reduced TAR, 14 changes | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| MSVC desktop, 931 notices and five fonts | `4fc912ac586b41e1778658000083b47f0ba737bf5676193e91cddf185a948b02` |
| MSVC Notebook, 897 notices | `a4a0746d17516982219c1ba866a795c4516acf0e1f932c0696c94461535b6ec6` |
| Microsoft and WiX operator report | `ec7e015e643f40a844f718509310830013e70469bcc245a5f403fe3dde64ed0e` |
| WiX preview, 113 paths | `81d7ff55bf7dd81e116e1ffc48cd50d4bbbf79f7b09ca0c46683b962fad2e033` |
| Managed report, 161 paths | `36f0566c04162281a3a4e8a05db48200df196e46af34b2b9eba0717a92a66c6e` |

The two WiX reference reports matched the prior Windows and Linux
profiles byte for byte. Only revision, tree and pack changed from the
`9694c2ee` preview and managed reports. All 26 managed outputs and
five binding checks agreed. CS0108, CS1701, SYSLIB0012 and SYSLIB0021
remain. The original source selection still restores the configuration
credit only in the selection. Keep the edited diagnostic separate.

## What the installer check establishes

The full observer counted 2,715 first-parent commits. The x64 version
provider reproduced the regular installer identity at `0.2.2715`.
This number and the pack digest above apply only to this revision.
For a real candidate follow [both MSI download checks](candidate-project-receipts.md#verify-both-msi-downloads-and-the-x64-recipe).
The historical control used the original `e2845a6c` payload and build
record, a disposable checkout, a synthetic mapping to the new report
and the known first-parent count 2,526. The Windows recipe reproduced
package code `{5CE53848-6490-5382-83DF-8884ADF9CAC0}` on Linux.
No historical artifact was rewritten. Keep its original version
provider for the [historical record](recipient-record-e2845a6c.md).

A second networkless control verified the original SHA-256 values for
all four [historical MSI downloads](candidate-e2845a6c.sha256), both
intermediate and final on both targets. The original host, SDK, build
and installer files agreed across stages. Each original final manifest
matched all five entries. Disposable copies passed staging, inventory
preflight and ZIP readback with synthetic source references and the
two new attachments. The references were local fixtures. There was no
early project upload on that run.

Synthetic tests covered altered source IDs, changed notices, mismatched
build numbers and digests, missing files and the two upload stages on
both targets. Python 3.12 and 3.13 each ran 604 offline tests with
six skips, 837 MSI tests and 11 pxfm checks. The Windows helper suite
ran 304 with three skips. All 39 workflow tests passed including
PowerShell. The new Windows command block passed a syntax check only.

## Decisions before granting access

* **Microsoft.** The eight windows-rs import libraries and both texts
  matched. Apply the MIT selection to these inputs. Across 3,673 tracked files, no file matched
  any of the four complete Merge DLLs or two validation databases. This does not exclude embedded portions.
  Keep all six out of the recipient selection. Five belong only to the
  diagnostic SDK. Check each [host and redistribution grant](microsoft-operator-e2845a6c.md#which-conditions-to-verify)
  for Windows, .NET, Visual Studio, historical Util, Burn and separate
  MSVC test programs. Record licensee, user, machine, automation rights,
  applicable date, channel, exact files and supporting terms privately.
* **WiX.** Preserve evidence of actual independent compilation for
  the 179-file route. Document earlier binary use against [WiX 6 terms](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
  including date, user, project, revenue basis and applicable agreement.
  For distributed files containing WiX code supply the matching source,
  MS-RL and credits. Include the actual modified generator, scripts
  and required inputs in the Corresponding Source review separately.
* **Access.** Account for every [historical copy](operator-inventory.md),
  including failed jobs. Record the recipient, permissions, source and
  binary availability periods, evidence of retrieval, missing materials
  and any corrective action. For [download delivery](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
  keep complete corresponding sources equally accessible at no extra
  charge. Preserve the editable changes and installation instructions.
  Supply Linux relink materials at the same place. Resolve the
  [promotional asset and other acquisition-only files](source-duties-e2845a6c.md#what-the-actual-archives-supply)
  before delivery. A direct artifact URL expires. Recheck access and
  maintain the source route throughout the required period.
* **Not performed.** No new paired private downloads, 18 native WiX
  paths, native double binding, new per-file or MSI license assessments,
  independent recipient builds or [Windows and GNOME acceptance](candidate-checks.md).
  Require the [corrected product](recovery-9694c2ee.md) on one reviewed
  revision. ARM64 remains experimental with package checks only.
