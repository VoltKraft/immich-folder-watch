# File and package decisions for the paired installers

The [supplemental assessment](candidate-artifacts.md#named-imports-at-e2845a6c)
covers the intact private MSI packages at `6860e960` and `e2845a6c`.
Each architecture has a separate SPDX 2.3 document for each build.
The applications use AGPL-3.0-only for the combined programs. The
conjunctions retain conditions on the respective software, data and
documentation portions. Keep both original companions byte for byte.
Their reported three open file fields and package field describe the
evidence at creation. Use the separate decisions alongside those records.

| Per installer | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Installed file conclusions | 12 / 12 | 12 / 12 |
| Embedded installer actions | 1 / 1 | 1 / 1 |
| Editor terms | 28 | 26 |
| Worker terms | 20 | 19 |
| Accompanying ZIP terms | 44 | 44 |
| Package terms | 46 | 47 |
| Extracted license references | 19 | 20 |
| Checked byte ranges | 1,621 | 1,618 |
| Ranges with a conclusion | 1,176 | 1,175 |
| Ranges recording detections only | 445 | 443 |

[Four source excerpts](msi-excerpt-decisions.md#source-passages) cover
the JPEG acknowledgement, ISC comment, Fontations test and pxfm appendix.
Four W3C detections now also have conclusions. Two earlier futures-channel
selections change to MIT for the introduction and BSD-2-Clause-Views for
the grant with its final disclaimer. Preserve the detected text and
existing decisions in the prior supplement. The remaining detections
identify terms in accompanying documents. They confer no blanket right
to adapt the templates. Keep the 46 factual labels per target.

The [editor](msi-editor-decision.md) has independent evidence for
the seven pxfm terms. Individual optimized constants can have several
origins. The [worker](msi-worker-decision.md) uses the linked library
selection with its native and generated portions. An optimized function
may have been eliminated. Preserve every credit and both Sun texts.
The [package decision](msi-package-decision.md) combines the twelve
installed files and the guard, excluding four companion records from
the verification code. Keep the two MinGW public-domain identifiers
with their original text. The package declaration, detection fields,
copyright evidence and conclusions have distinct meanings.

## Recheck the three payload files before a new MSI decision

The [offline comparison](../../tools/rust-qa/prototype/msi/recipient_decisions.py)
requires a separately authenticated inner portable ZIP. It does not
read a new MSI or grant permission to distribute one. For each target
use its own verified [download and installer reports](candidate-project-receipts.md#verify-both-msi-downloads-and-the-x64-recipe).
Require the [WiX source comparison](candidate-project-receipts.md#check-the-wix-source-directions)
and a [recipient comparison](recipient-outputs.md) before relying on
an actual rebuild. A source-only control can use the locally repeated
portable ZIP and the SHA-256 from its assembly record. Record which
route supplied the input. Preserve the historical supplements.

For the experimental ARM64 package use a fresh restored project,
a separate workspace and the same [regular Windows procedure](regular-base64.md#windows-x64).
Mount the pinned `aarch64.tar.xz` at `/inputs/aarch64.tar.xz` in place
of the x64 target. Invoke `candidate_pair.sh --regular-arm64-tar /early /originals.tar /out/pair`.
In the [assembly guest](recipient-outputs.md#reassemble-windows-x64-on-linux)
mount `aarch64-pc-windows-msvc.tar.xz` at `/std.tar.xz`, select
`--arch arm64` on `recipient_portable.py` and use the output basename
`immich-folder-watch-windows-arm64.zip`. Use `extra=()` for a control.
For an actual comparison use the matching ARM64 support download
and its original launcher receipt. Keep the two architectures separate.
No ARM64 execution is required.

For the following commands use an isolated Linux x64 observer, Python
3.13, Git, Bubblewrap, the pinned Rust compiler in `artifacts/rust/toolchain`
and the [prepared regular sources](regular-fixtures.md#windows-x64-checks-in-linux-guests)
including the original ring and SQLite crates, workspace vendor and
the GUI registry `adbbb532…` containing `windows_aarch64_gnullvm-0.52.6`.
The probe builds both targets. Set `inputs` to the directory containing
`llvm.tar.xz`, `x86_64.tar.xz` and `aarch64.tar.xz`. Set `transfer` to
the private directory with the [original and decision ZIPs](candidate-artifacts.md#named-imports-at-e2845a6c).
Use a full product `revision` available in Git, a fresh private `reports`
directory and absolute paths. Run the header control once per revision.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_recipient_decisions.py
bwrap --clearenv --unshare-all --new-session --die-with-parent \
  --ro-bind /usr /usr --ro-bind /etc/ld.so.cache /etc/ld.so.cache \
  --ro-bind /etc/alternatives /etc/alternatives --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --ro-bind "$PWD" /repo \
  --ro-bind "$inputs" /inputs --proc /proc --dev /dev --tmpfs /tmp \
  --tmpfs /home --dir /home/runner/work/_temp --setenv HOME /tmp \
  --setenv PATH /usr/bin:/bin --chdir /repo -- python3.13 -IB \
  "$m/worker_terms.py" --probe /inputs --without-headers "$revision" \
  > "$reports/headers.json"
sha256sum "$reports/headers.json"
```

Separately [regenerate the three GNU LLVM import libraries](recipient-inputs.md#microsoft-sources-from-git).
Keep the exact `rebuilt.json` produced without the published libraries.
Set `area` to its directory. The reader matches the selected architecture
against each actual link and the historical use of that archive.

Retain the header digest as `headers_sha256`. For each `arch` (`x64` or
`arm64`) set `portable` to the inner ZIP and `portable_sha256` to
`installers.<arch>.portableSha256` from the authenticated project
report, or the separately recorded assembly digest for a control.

```bash
python3.13 -IB "$m/recipient_decisions.py" "$transfer" "$revision" "$arch" \
  "$portable" "$portable_sha256" "$reports/headers.json" "$headers_sha256" "$area/rebuilt.json" \
  > "$reports/$arch-comparison.json"
sha256sum "$reports/$arch-comparison.json"
```

Expect matching Cargo units, both PE link receipts, the named starter,
runtime objects, six unique SQLite code spans, bindings, both RBU
controls and all retained compiled objects after removing one header
and emptying six others. Preassembled objects must match directly.
Check all original notice bytes. The two removed libloading fixtures
must be the exact historical DLLs. Verify the retained ISC text,
recreated manifest and portable SPDX including the commit time and
namespace. Require equal binary occurrence counts and valid offsets
inside unchanged stored members. Only the guide substitutes the
commit in a reviewed range. Stop on any other change. A positive
comparison does not cover unexamined code outside the ranges.

### December 22 portable controls

The Cloud control restored product `440cff1e5adaa6e3cd2c271cee0947c24748e568`
from anonymous Git twice. Both restores produced project pack
`bdfdfc196b8790e0c1d79cb742b99f4ab0f1a225c8dd63a7a7843e3d6054f672`.
Both disconnected builds used the regular 14-change TAR. The x64
build used the original reader. ARM64 used the updated observer.
The initial ARM64 trial repeated its ZIP but rejected a valid worker
link. The x64 worker has no windows-rs archive. The ARM64 worker and
both editors do. The [updated reader](../../tools/rust-qa/prototype/offline/windows/recipient_portable.py)
requires the right digest in each role.

| Check | Windows x64 | Experimental Windows ARM64 |
| --- | ---: | ---: |
| Historical ranges located | 1,621 | 1,618 |
| Changed positions | 1,175 | 1,177 |
| Detections only | 445 | 443 |
| Unchanged notice texts | 1,646 | 1,642 |
| Matched compiled worker contributions | 13 | 21 |
| Of those, changed since the historical build | 12 | 20 |
| SQLite spans in each worker | 6 | 6 |

The separate header control initially lacked the ARM64 registry.
It used a cached copy of the exact target crate after verification
of the upstream archive, file tree, both license texts and checksum
list. The control matched each changed ring object. It also matched
the historical SQLite object, default preprocessing and the positive
RBU control. It does not settle permission for the original headers.

Anonymous Git supplied 399 Microsoft source inputs. A disconnected
Linux guest without the original libraries regenerated three GNU LLVM
archives after checking 20,551 signatures in 371 libraries. The x64
and ARM64 library hashes matched the corresponding compiler inputs.
The i686 library remained outside the programs. Preserve the MIT
permission and copyright for the [import descriptions](recipient-inputs.md#microsoft-sources-from-git).
These are separate from rights to use or supply Microsoft tools, host
images and runtimes. Retain the [operator records](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).

| Private control | SHA-256 |
| --- | --- |
| x64 inner ZIP | `3a70bfe1b0315cd9d747403cb6a2ba1cefc5085a835b4ca56ceb6ab472e65117` |
| ARM64 inner ZIP | `b06536d6b26a21c7611128139c3c69aef0686c38ed8506bdbba0c0ebf0f35c6c` |
| Header comparison | `34e8ebeeadf55ce86e255185503da5fbe4adc77caa4cb319cb47c3ceb7d87237` |
| Microsoft rebuild | `218a5f939c6202934640aaede95d9d012e6a499a1ffa9b9b35979499a2ee55ea` |
| x64 report | `c81af11a11d83fd0694cda95ff2e9212b2493da024d1f149abe228a52c453780` |
| ARM64 report | `52a5249c6e177262af49d5a007d12258b3b65b9ad0df5c8b455824917e8b8f17` |

**Not performed** were the independent recipient handoff, new MSI
links, cabinet and embedded action checks or Windows execution.
All three file decisions and the package decision remain open for
each new installer. Never apply the earlier document to a new hash.

## Successor checks

Verify the [22 GitHub originals](candidate-e2845a6c.md#verify-the-transfer)
and repeat the [compiler, archive and database checks](candidate-e2845a6c.md#check-the-product-without-installing-it)
before using the decisions. Match both target programs and compiler
receipts to independent Linux links, review their standard libraries,
native inputs, sources and credits, and compare the linked editor code.
Use the exact new notices and MSI. Preserve the earlier files as controls.

The [generator](../../tools/rust-qa/prototype/msi/msi_decision.py)
checks the prior reports and application decisions, new link evidence,
source choices, verification code, two portable application identities
and notice manifest. Only the notice guide, manifest and portable SPDX
members may change. The guide substitutes the product commit. Rebuild
the manifest comparison from the three installed program and receipt
hashes. Use the new portable SPDX namespace and checksum. Preserve
unchanged notices and locate every stored byte range again. For each
program range, require the same bytes and count all occurrences,
including duplicates, before using their new positions. The x64 build
moved 1,161 ranges and the ARM64 build moved 1,160.

The [independent reader](../../tools/rust-qa/prototype/msi/check_snippets.py)
checks all thirteen member hashes against the cabinets and Binary stream,
the selections against independent term sets, and each range against
the bytes of the associated installed file. Historical checks retain
their own document digests. The new assessment applies only to these
four hashes. A changed link, database, selection or notice requires review.

## Reproduce both assessments

Use Bash, Python 3.13, Linux x64, GNU coreutils, unzip, 7z and msiinfo.
Set `transfer` to the directory holding both private QA ZIPs, the new
decision ZIP and the [original private evidence](candidate-artifacts.md#wix-database-at-6860e960)
including the review, rights, SPDX, snippet and obligation ZIPs. Verify
their outer digests first. Use the [prior prerequisites](msi-obligations-6860e960.md#reproduce-the-review)
including the pinned Rust tools, validator and schema. Set `validator`
to the Python 3.12 import directory with spdx-tools 0.8.3 and jsonschema
and `schema` to the pinned SPDX 2.3.1 schema. Run at the observer root.

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
m=tools/rust-qa/prototype/msi
work=$(mktemp -d)
unzip -q "$transfer/IFW-e2845a6c-msi-decisions.zip" -d "$work/check"
(cd "$work/check" && sha256sum --strict --check SHA256SUMS)
python3.13 -IB "$m/editor_decision.py" "$transfer" > "$work/editor.json"
python3.13 -IB "$m/worker_decision.py" "$transfer" > "$work/worker.json"
python3.13 -IB "$m/excerpt_decisions.py" "$transfer" --supporting "$work/supporting.json" > "$work/excerpts.json"
for report in editor worker excerpts supporting; do
  cmp "$work/$report.json" "$work/check/reports/$report.json"
done
for id in 6860e960 e2845a6c; do
  extra=()
  if test "$id" = e2845a6c; then extra=(--successor "$work/check/link/review.json"); fi
  python3.13 -IB "$m/msi_decision.py" "$transfer" "$work" "$work/$id" "${extra[@]}" > "$work/$id.json"
  cmp "$work/$id.json" "$work/check/reports/$id.json"
  for arch in x64 arm64; do
    cmp "$work/$id/$arch.spdx.json" "$work/check/spdx/$id/$arch.spdx.json"
  done
  PYTHONPATH="$validator" python3.12 -B "$m/check_snippets.py" --decisions "$id" \
    "$transfer/IFW-$id-private-qa.zip" "$work/$id" "$schema"
done
```

Expect byte-identical reports, documents and the counts above. The
[linked programs](msi-llvm-review.md) and [native sources](windows-rust-std.md)
require their separately provisioned compiler inputs to repeat the builds.
The included link report preserves the three original open fields as
input to the separate file assessment.

## Still open

Use the [access inventory](candidate-access-e2845a6c.md),
[Microsoft comparison](microsoft-operator-e2845a6c.md) and
[WiX assessment](wix-operator-e2845a6c.md). The [Windows recipient trial](windows-recipient-e2845a6c.md)
reproduced five x64 images. The [one-commit comparison](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
matched the x64 recipe using the reconstructed build record for the
version. Only the separate full-history control needs earlier commits.
The [MSI-only trial](recipient-record-e2845a6c.md#public-reconstruction-records)
still requires actual binding on the disconnected licensed Windows VM.

RI-AC09 remains open. No distribution is approved. Verify the actual
[operator agreements and use history](msi-operator-obligations.md#decisions-for-the-operator),
recipient reconstruction, corresponding source, applicable installation
information and any network source offer. Record authority for modified
sources and downstream obligations privately. No agreement, payment,
exemption or permission has been inferred from a successful build.

**Not run locally.** Follow the [x64 handover](candidate-e2845a6c.md)
for Windows installation, running-process refusal, upgrade, repair,
visible notices, named export, UCRT, restart and removal, and the GNOME
desktop, grants, real mounts, profile integrity and signed update tests.
Keep the [earlier controls](candidate-6860e960.md) separate. Neither
experimental ARM64 target requires runtime acceptance.

## Repeat the successor link and database comparisons

Use the [independent Windows build procedure](windows-gnullvm.md#independent-compiler-comparison-at-6860e960)
with `revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243` and an exact
product checkout. Preserve both build directories with their link maps.
Return to the observer checkout. Follow the [compiler and source checks](msi-llvm-review.md#reproduce-the-comparison)
using the new revision throughout. Omit the two historical SDK import
reports. Instead repeat the [named image checks](msi-operator-obligations.md#regular-packaging)
and [support receipt comparison](candidate-e2845a6c.md#check-the-windows-support-programs-and-spdx-generators).
Use the same baseline for the Trust transcript. Repeat the
[worker inputs and header omission](msi-worker-terms.md#reproduce-the-worker-checks)
with the new revision. Set `builds` to the parent of the two independent
build directories, `archives` to the new checked ZIP directory and
`reports` to the new report directory. Keep the work and transfer paths
from the reproduction above.

```bash
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
x64="$builds/build-x64"
arm64="$builds/build-arm64"
cp docs/rust/windows-division-notice.txt "$reports/"
python3.13 -IB "$m/windows_attributions.py" "$revision" "$archives" \
  "$x64/gnu-build" "$x64/result" "$arm64/gnu-build" "$arm64/result" > "$reports/attributions.json"
python3.13 -IB "$m/llvm_review.py" "$archives" "$revision" "$reports" > "$reports/review.json"
python3.13 -IB "$m/editor_terms.py" "$archives" "$reports/review.json" \
  --link-work "$x64/gnu-build" "$arm64/gnu-build" > "$reports/editor-links.json"
python3.13 -IB "$m/worker_portions.py" "$archives" "$reports" "$builds" \
  --revision "$revision" > "$reports/worker-portions.json"
python3.13 -IB "$m/worker_rights.py" "$archives" "$reports" "$revision" > "$reports/worker-rights.json"
python3.13 -IB "$m/msi_strings.py" "$archives" "$transfer/IFW-6860e960-private-qa.zip" \
  --named > "$reports/strings.json"
for report in review editor-links worker-portions worker-rights strings; do
  cmp "$reports/$report.json" "$work/check/link/$report.json"
done
```

Both independent worker probes reproduced 13 x64 and 21 ARM64 compiled
members without the reviewed header. Twelve and twenty compiled object
hashes respectively changed from the earlier workers. Their exact source
and generator records matched. Preassembled objects still require byte
identity. Both database passes accounted for all 234 strings and 887
references per target. After normalizing the product code and version,
the retained strings and table references matched `6860e960`. Repeat
the [earlier validation text check](wix-readback.md) with the original
reference database. Retain the prior changed-description controls.
