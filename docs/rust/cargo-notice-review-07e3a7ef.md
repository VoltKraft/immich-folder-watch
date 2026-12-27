# Package license evidence for 07e3a7ef

The [four private packages](candidate-artifacts.md#upload-stop-at-07e3a7ef)
use the same 271 distinct open Cargo keys across 916 target entries.
The [combined decisions](#review-of-the-last-17-keys) now cover 261 of
those keys. The matching package comparison passed. The original SPDX
still reports `NOASSERTION` for all 271. RI-AC09 remains open.

| Target | Open Cargo entries | Source decisions matched | Open runtime entries | Open executables |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 266 | 256 | 4 | 2 |
| Linux ARM64 | 265 | 255 | 4 | 2 |
| Windows x64 | 193 | 186 | 34 | 3 |
| Windows ARM64 | 192 | 185 | 34 | 3 |

Each portable package also has one open package entry. Both MSI files
have seven open file records and one open installer record each. The
[document conclusions](../../tools/rust-qa/prototype/msi/inventory.md#portable-documents-in-the-guarded-installer)
covered four documents per MSI. WiX SDK 6.0.2 operator terms still
require confirmation. Both Flatpak reimports and both MSI extractions
matched the corresponding notice and SPDX files. Five embedded font
faces matched their expected sources. The separately regenerated combined
profile inventory matched the original x64 Linux inventory byte for byte.

## Review of the last 17 keys

Seven new source selections bring the historical total to **261 of 271**.
The [offline replay](#offline-replay) authenticated all seven archive
identities, primary grants, excerpts and license choices. Two runs
produced identical reports. Replaying the previous 254 matched its
original digest. Keep the ten open originals visible in the report.

| Source evidence | Selected in this round | Still open for 07e3a7ef |
| --- | --- | --- |
| [Data and rendering](cargo-data-17.md) | const-oid, fastrand, harfrust, vello_cpu | egui-wgpu, pxfm, read-fonts, vello_common, x11rb, xkeysym |
| [Ports and fixtures](cargo-ports-17.md) | encoding_rs_io, granit-parser, petgraph | memchr, zerocopy |
| [Math](cargo-math-resolution.md#libm-remains-open-for-the-original-archive) | None | libm |
| [AT-SPI](zbus-lockstep-resolution.md) | None | zbus-lockstep |

The fastrand selection records the upstream CC BY-SA 3.0 contribution.
As for arboard and eframe, assess ShareAlike scope and compatibility
before distributing the adaptation. The petgraph comparison covers
numeric inputs. Three referenced articles were unavailable. Do not infer
permission to copy the articles or their diagrams.

The [regular kits](source-kit-trial.md) now exclude the Intel comment
and the AT-SPI graph omits the lockstep sources. These two historical
questions dropped out at `01bab378`. The [next six replacements](cargo-regular-8.md)
leave pxfm and vello_common open for the regular sources. All ten
originals remain open in this historical review. The [WiX SDK build](wix-sdk-build.md)
has separate evidence. No package is cleared for distribution.

## Review of the last 25 keys

Eight technical selections extend the previous 246. Review the
following evidence before deciding which material can be shipped.

| Evidence | Reviewed | Selected | Open |
| --- | ---: | ---: | ---: |
| [libc and the kernel contribution](cargo-libc-resolution.md) | 1 | 1 | 0 |
| [ring and libm](cargo-math-resolution.md) | 2 | 1 | 1 |
| [kurbo, naga and other data inputs](cargo-data-resolution.md) | 12 | 2 | 10 |
| [arboard, eframe, rustls, serde-saphyr and five other adaptations](cargo-ports-resolution.md) | 9 | 4 | 5 |
| [Archived lockstep source](zbus-lockstep-resolution.md) | 1 | 0 | 1 |
| Total | 25 | 8 | 17 |

1. [Upstream issue 5682](https://github.com/rust-lang/libc/issues/5682)
   covers the exact 1,412 bytes found in four versions of libc. Select
   MIT for the crate as maintained. The discussion does not explicitly
   authorize downstream sublicensing of the adapted kernel source.
   Keep the QNX binding in the original kit under separate review.
2. The [source trial](source-kit-trial.md) exercises replacing those
   helpers and omitting QNX, the five Intel comment lines in libm
   and the optional [quick-xml table](quick-xml-resolution.md).
   The historical quick-xml decision remains unchanged and is outside
   the 25-key count. Reproducing the HTML table gives no new grant.
3. Preserve the separate ShareAlike terms for the arboard X11 and
   eframe macOS adaptations. Confirm compatibility, modification and
   redistribution rights for each affected source and binary.
4. The upstream zbus-xml-match default revision still matched
   `a9503a385078a533e74b6940fd8f2825b32b91c3`. A repeat search of
   both upstream issue trackers found no explicit historical grant.
   The production graph already excludes this source. Keep all old
   kits private.

The [regular Linux check](license-build-dc7930a9.md) uses the original
crate inputs and updated notices. The [WiX alternatives](wix-alternatives.md)
leave earlier operator obligations open. No technical selection changes
the package SPDX or clears RI-AC09.

## Review of the last 41 keys

Two runs with `--review-41` matched byte for byte. Of the 41 keys left by the
[previous review](#review-of-the-last-94-keys), 16 now have a source
selection. Each row covers a distinct group. That earlier report lists the
25 remaining name and version pairs in `remainingSources`.

| Evidence | Reviewed | Selected | Open |
| --- | ---: | ---: | ---: |
| [Native sources](cargo-native-followup.md) | 7 | 4 | 3 |
| [Ports, tests and examples](cargo-ports-followup.md) | 15 | 6 | 9 |
| [Graphics, protocols and data](cargo-data-followup.md) | 16 | 4 | 12 |
| [ICU provider and quick-xml](cargo-dictionary-followup.md) | 2 | 2 | 0 |
| [Historical lockstep source](zbus-lockstep-resolution.md) | 1 | 0 | 1 |
| Total | 41 | 16 | 25 |

The [three getrandom comparisons](cargo-native-followup.md#getrandom-and-the-linux-citation)
support MIT for 0.2.17, 0.3.4 and 0.4.3. The cited Linux self-test
describes the same idea. The comparison found no copied statements
or comments. The replay checks ten compiler library records across
the four targets. None selected the optional `rdrand` backend. Check
again after feature changes. This does not establish link retention.

This earlier review flagged [libc 0.2.191](cargo-native-followup.md#libc-02191).
Five comments and four checks match a Linux kernel Rust file marked
GPL-2.0 without the syscall exception. Verify permission or replace
the affected input before distribution. Also review the historical
WHATWG grant for quick-xml. It does not expressly cover distribution.
A source selection alone cannot clear even a source kit for sharing.

The [earlier Linux x64 build](license-build-d382227f.md) includes 24 of
these 25 open sources. Keep the four original reports unchanged.

## Review of the last 94 keys

The [earlier 177 decisions](cargo-license-decisions.md) remain reproducible
as a separate report. The follow-up adds 53. It checked the original
archives and recorded terms even where evidence was insufficient to
assign a license. The separate Wayland comparison covered 196 files.
The other 88 archives contained 8,803 files with 1,913 indexed ranges.
83 compiler trees were unchanged. Five matched the reconstructed input
report. No target, archive or XML reuse counts twice in the 271 keys.

| Material | Examined | New choices | Open |
| --- | ---: | ---: | ---: |
| [Wayland and Plasma](wayland-source-decisions.md) | 6 | 6 | 0 |
| [Reconstructed sources](cargo-reconstructed-review.md) | 5 | 5 | 0 |
| [Ports and adaptations](cargo-ports-review.md) | 25 | 19 | 6 |
| [Data and graphics](cargo-data-review.md) | 26 | 8 | 18 |
| [Native and platform sources](cargo-native-review.md) | 22 | 15 | 7 |
| [Test material and inherited terms](cargo-reconstructed-review.md#further-checks-on-nine-open-sources) | 9 | 0 | 9 |
| [zbus-lockstep](zbus-lockstep-resolution.md) | 1 | 0 | 1 |
| Total | 94 | 53 | 41 |

See the individual reviews for the donor evidence and per-file scope.
The decisions are technical selections for these sources. A compound
expression can cover independent examples, documentation or graphics.
It says nothing by itself about the presence of a particular function
in a program. Keep `LicenseRef` terms with their exact texts when
preparing any future SPDX document.

## Findings that affect distribution

- The [sixth archive review](cargo-license-decisions.md#sixth-review-of-ten-archives)
  adds ten decisions. Each application build has fewer inputs than the
  shared source set. Keep the ten outstanding decisions separate from
  notice coverage and the subset of inputs with retained code.
- The [original notices](candidate-07e3a7ef-notices.md) omit specific
  credits, including Sean McArthur's 2017 MIT line for the hyper-tls
  adaptation in hyper-rustls. A missing line alone cannot establish
  which source fragments reached a binary. Keep the
  [additional source credits](../../rust/audit/notices/portable-source-credits.md)
  with the private inputs. Some cover only documentation and fixtures.
- Both [Linux editors](wayland-license-07e3a7ef.md) contain KWin blur
  descriptors. The original XML and LGPL text are present. The initial
  guide lacks a prominent notice. Check installed visibility, source
  access and recipient relinking before any distribution.
- Preserve the [GPLv3 material](cargo-ports-review.md#gpl-material-in-documentation-and-clipboard-code)
  in nom, winnow and wl-clipboard-rs. Apply the respective §13 terms
  to combinations. Check the [IETF excerpt](cargo-native-review.md#containers-and-worker-inputs)
  in http for modification limits. Do not assume compatibility for
  GPL-2.0-only code.
- The [AT-SPI backport](zbus-lockstep-resolution.md) removes the
  validators from new production builds. Existing private source kits
  still contain the original macro inputs on Windows and Linux.
- Neither [MSI](wix-license-07e3a7ef.md) embeds the former WiX Util
  action. The build operator must still establish how the precompiled
  SDK terms apply. Three compiler receipts per installer support a
  separate factual-file assessment. It does not cover the executables
  or nested notice archive.

## Replay the notice generator

On Linux x64 use Python 3.11+, Git, GNU readelf, the
[authenticated inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
and the [reviewed Cargo caches](codex-cloud.md#run-checks). Use the
current observer with the original inventory, four adjacent target
JSON files and historical font and crate inputs. Set `evidence` to
the extracted private license report root. A fresh combined profile
uses the changed AT-SPI graph. Keep it separate from the historical
inventory and keep the original workflow archives read-only.

```bash
set -euo pipefail
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
area=artifacts/rust/prototype/$revision/cloud-1219
export IFW_CREDIT_INVENTORY="${evidence:?Set the extracted report directory}/reports/07e3a7ef/inventory.json"
test -f "$IFW_CREDIT_INVENTORY"
python3 -IB -m unittest discover -s tools/rust-qa/prototype -p test_portable_notices.py -k SourceCredits
IFW_CREDIT_REPLAY="$area" python3 -IB -m unittest discover -s tools/rust-qa/prototype -p test_credit_replay.py -v
```

All eleven selection tests and the [four-target replay](../../tools/rust-qa/prototype/test_credit_replay.py)
passed. Require a completed replay without skips. The historical path
regenerated all four original notice ZIPs byte for byte. The simulation
then substituted only the current generator and notice inputs for
the notice step in a temporary directory. The generator
checked 40 archive identities on each Linux target and 31 on each Windows
target. The shared document covers the union. All targets also received
[reconstruction](../../rust/audit/notices/reconstructed-supplement.md),
[port](../../rust/audit/notices/ports-supplement.md),
[data](../../rust/audit/notices/data-supplement.md) and
[native](../../rust/audit/notices/native-supplement.md) notices,
the four `*-followup.md` and four `*-resolution.md` files in the same directory,
the [data](../../rust/audit/notices/data-17.md) and
[adaptation](../../rust/audit/notices/ports-17.md) credits and
the [GPL version 3 text](../../tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools). The manifest maps selected
inputs to sections. The SPDX comments and namespace changed. Original
notices, program records, relationships and license conclusions matched.

### Temporary Flatpak reimport

For the additional Linux x64 test keep the same shell and inputs.
Install the Flatpak and OSTree command line tools and desktop-file-utils.
Allow the normal Flatpak icon validator sandbox and provide writable
temporary storage for both the export and the OSTree checkout.

```bash
IFW_FLATPAK_CREDIT_REPLAY=1 IFW_CREDIT_REPLAY="$area" python3 -IB -m unittest discover -s tools/rust-qa/prototype -p test_credit_replay.py -v
```

Require one passing test without skips. It combines the old programs
with the simulated notices, exports a temporary bundle, imports it to
a separate repository and compares all 16 paths and bytes. This includes
`NOTICE.txt`, `GPL-3.0.txt` and `LGPL-2.1-or-later.txt` beside the ZIP.
The test uses temporary user directories and never installs the bundle.

The Cloud replay passed in a networkless, unprivileged container with
a read-only checkout and private temporary filesystems. The latest replay used
the default icon validator sandbox. The separate [Linux x64 build
and import](license-build-dc7930a9.md) passed with the same setting.
No new MSI was built.

For the next candidate, inspect the installed notice archive on both x64
systems. Verify its digest against the portable copy, follow the guide
to the credit sections and on Linux to the complete LGPL text. Repeat
the per-target file review with the new digests and check the actual
[relink materials](wayland-license-07e3a7ef.md). An old private package
cannot establish that these changes reached the installed product.

## Compiler and link observations

The [Linux x64 object capture](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50491807548)
and [archive reconstruction](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50491807592)
used the original private sources. The relink exercise changed the
editor and preserved the worker. The original archive remained intact.
The native source check and isolated [assembly replay](../../tools/rust-qa/prototype/offline/assembly-regeneration.md)
on Debian 13 reproduced all twelve x64 assembly files.

The [Windows x64 reference jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50492026539)
passed. The [link comparison](../../tools/rust-qa/prototype/offline/cargo-link-evidence.md)
matched 1,045 program rows and 274 variants. On Linux x64, 140 keys
had retained text and eleven had other retained sections only. Windows
had no ambiguous library versions. Member names were observed for 66
editor and 58 worker inputs. The capture did not contain `presser 0.3.1`
for the editor or `libc 0.2.191` for the worker. Repeat with
[offline guest Cargo output capture](../../tools/rust-qa/prototype/offline/windows/README.md).
Windows member names alone cannot prove section retention.

The [frozen dependency check](../../tools/rust-qa/prototype/offline/cargo-inventory.md)
matched all eight roles against an export of the exact candidate. Keep
the duplicate diagnostics. The 17 single-range comparisons passed.
Among the 177 keys in the remaining-tree comparison, 172 unchanged trees
matched 13,227 files and five reconstructed trees matched 303 files.
These comparisons overlap the decision table. Count a Cargo name and
version only once, including Plasma mappings.

## Offline replay

Start with the [authenticated inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
and `verified.json`. Use the tools in the [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
with private temporary storage. The private transfer includes the
following original Actions ZIPs in `checks/`.

| File | Artifact | SHA-256 |
| --- | --- | --- |
| linux.zip | 17311157885 | `94b9cb8e2c41779b3d361d5ecab0a64869b9779200ba916fc1ff51d85d8385e6` |
| rebuilt.zip | 17311791422 | `55d8741efa7f9a30831ec8e047c5d2a696fa557a019d59b7f09549410a7d515e` |
| desktop.zip | 17311722192 | `2a2efc24619e3bd3384029f778aa805fd0a25d4b969453535fe17ed38f6ee8a3` |
| worker.zip | 17311373426 | `43178eb66460886e10f0d96f18cafea5501f20333b4cfb5037a7600fa2c376c4` |

```bash
set -euo pipefail
umask 077
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
area=artifacts/rust/prototype/$revision/cloud-1219
qa=tools/rust-qa/prototype/offline
checks=$area/checks
out=$(mktemp -d "$checks/review-XXXXXXXX")
sheet=$out/notice-files.json
digest=e41a2570764769a5ccb1aae9ad689ebd9e427fd954d8987b1401f6479e024eef
python3 -IB "$qa/notice_inventory.py" --file-review --revision "$revision" "$area/verified.json" > "$sheet"
echo "$digest  $sheet" | sha256sum --strict --check -
python3 -IB "$qa/cargo_license_decisions.py" --revision "$revision" --worksheet "$sheet" --sha256 "$digest" --verified "$area/verified.json" > "$out/decisions.json"
python3 -IB "$qa/cargo_review_ledger.py" --revision "$revision" --worksheet-sha256 "$digest" "$area/verified.json" "$sheet" "$out/ledger"
python3 -IB "$qa/cargo_single_ranges.py" --revision "$revision" --worksheet-sha256 "$digest" "$area/verified.json" "$sheet" > "$out/single.json"
python3 -IB "$qa/cargo_remaining_trees.py" --revision "$revision" "$area/verified.json" "$sheet" > "$out/remaining.json"
python3 -IB "$qa/cargo_reconstructed_trees.py" --revision "$revision" "$area/verified.json" "$out/remaining.json" > "$out/rebuilt.json"
python3 -IB "$qa/cargo_link_evidence.py" --revision "$revision" \
  --worksheet "$sheet" --worksheet-sha256 "$digest" \
  --linux "$checks/linux.zip" --linux-sha256 94b9cb8e2c41779b3d361d5ecab0a64869b9779200ba916fc1ff51d85d8385e6 \
  --desktop "$checks/desktop.zip" --desktop-sha256 2a2efc24619e3bd3384029f778aa805fd0a25d4b969453535fe17ed38f6ee8a3 \
  --worker "$checks/worker.zip" --worker-sha256 43178eb66460886e10f0d96f18cafea5501f20333b4cfb5037a7600fa2c376c4 \
  "$area/verified.json" "$out/links"
python3 -IB "$qa/wayland_decisions.py" --revision "$revision" --worksheet "$sheet" --sha256 "$digest" "$area/verified.json" > "$out/wayland.json"
python3 -IB "$qa/cargo_followup.py" --worksheet "$sheet" --previous "$out/decisions.json" \
  --wayland "$out/wayland.json" --rebuilt "$out/rebuilt.json" --verified "$area/verified.json" --review-17 > "$out/summary.json"
python3 -IB - "$out/summary.json" <<'PYTHON'
import json, sys
with open(sys.argv[1]) as source:
    report = json.load(source)
assert report['total'] == 261 and len(report['remainingSources']) == 10
print(*report['remainingSources'], sep='\n')
PYTHON
sha256sum "$out"/*.json "$out/links/summary.json" "$out/ledger/ledger.json"
```

| Report | Observed SHA-256 |
| --- | --- |
| summary.json | `63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d` |
| Previous 254 decisions (use `--review-25`) | `89645853428002f53fd1b9c5ff97eaf078ed1cc3db207e2a4f0b3aaa961d8e74` |
| Previous 246 decisions (use `--review-41`) | `09fdb122aac10ea0fef2fe714b06d212d0c3990985e4fdc2f39426f79fa96cc4` |
| Previous 230 decisions (omit the review flags) | `f510eb83cc692f7f3a221704166a718c7928372662278c3fb37888fa88dd8e0d` |
| wayland.json | `e1cb774a04500a689d55df259e90788e62cf78dd3faae0df5290e39c12c49d6c` |
| decisions.json | `a8a0e2dde753d68a5dff00f9105dc61b2320a931c69ef77c3693ff2fe92f7e9b` |
| ledger/ledger.json | `98d1b836796568ba5a26b1a7bf0910b0c610edb1e60801bc261927049885d946` |
| single.json | `eec567565951d03d2cec8c09ef3d3eb951b8d52c926ce3ed54aaaec4ccea225d` |
| remaining.json | `3161892f5bd4db71b16e092a175fcdfda596d872ac7edd43340dd76c12f57463` |
| rebuilt.json | `27c5c6480ba9bd29f7f85743d1445ca328c9e62c61668e3875abdd048f0918a4` |
| links/summary.json | `664c6d5df69baaa432589d38774a54685c28c5426239c12b0538fb7128bbd8c3` |
| [Fonts](../../tools/rust-qa/prototype/offline/package-fonts.md) | `d36956123755d0465e606e42fdb246623dcc7256c217fc5a958e5cdabf24a225` |
| [Native objects](../../tools/rust-qa/prototype/offline/native-provenance.md) | `a398c64a936e90d5528a31222ccdd6ed2b6f10bfef43ed1c548fc218dd3ffc7c` |
| Assembly on this host | `b714a3a8804c3a5b1ad970d9fbde76324c3762d872e626eaf73c6a9c1057e7d4` |
| Eight-role comparison | `aa95e62cd2819b700dcf5c02ee4f3dbdfbea88ec30e5b7a1d51569a0a0554ab3` |

## Before any distribution decision

Resolve the [ten remaining sources](#review-of-the-last-17-keys).
The [ICU4X decision](cargo-data-review.md#icu4x-software-and-data)
covers the publisher's embedded comments only. It grants no general
permission to copy the standalone Unicode reports. Check each additional
credit in the [supplement](candidate-07e3a7ef-notices.md) against the
corresponding distributed source and binary material. Verify the resulting
credits in installed notices and review the executable, runtime and
installer licenses. New packages need their own checks. No supplement
or source comparison changes the original archives or authorizes release.
