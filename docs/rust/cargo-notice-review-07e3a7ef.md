# Package license evidence for 07e3a7ef

The [four private packages](candidate-artifacts.md#upload-stop-at-07e3a7ef)
use the same 271 distinct open Cargo keys across 916 target entries.
The [source decisions](cargo-license-decisions.md) now cover 177 of
those keys. The matching package comparison passed. The original SPDX
still reports `NOASSERTION` for all 271. RI-AC09 remains open.

| Target | Open Cargo entries | Source decisions matched | Open runtime entries | Open executables |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 266 | 172 | 4 | 2 |
| Linux ARM64 | 265 | 171 | 4 | 2 |
| Windows x64 | 193 | 125 | 34 | 3 |
| Windows ARM64 | 192 | 124 | 34 | 3 |

Each portable package also has one open package entry. Both MSI files
have seven open file records and one open installer record each. The
[document conclusions](../../tools/rust-qa/prototype/msi/inventory.md#portable-documents-in-the-guarded-installer)
covered four documents per MSI. WiX SDK 6.0.2 operator terms still
require confirmation. Both Flatpak reimports and both MSI extractions
matched the corresponding notice and SPDX files. Five embedded font
faces matched their expected sources. The separately regenerated combined
profile inventory matched the original x64 Linux inventory byte for byte.

## Findings that affect distribution

- The [sixth archive review](cargo-license-decisions.md#sixth-review-of-ten-archives)
  adds ten decisions. Each application build has fewer inputs than the
  shared source set. Keep the 94 outstanding decisions separate from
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
- Neither [MSI](wix-license-07e3a7ef.md) embeds the former WiX Util
  action. The build operator must still establish how the precompiled
  SDK terms apply. Three compiler receipts per installer support a
  separate factual-file assessment. It does not cover the executables
  or nested notice archive.

## Replay the notice generator

On Linux x64 use Python 3.11+, Git, GNU readelf, the
[authenticated inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
and the [reviewed Cargo caches](codex-cloud.md#run-checks). Use the
current observer checkout with the same lockfiles. The private test
also needs the [combined inventory](../../.github/workflows/rust-candidate-linux.yaml)
and font assets. Use a fresh output directory when regenerating them.
Keep the original workflow archives read-only.

```bash
set -euo pipefail
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
area=artifacts/rust/prototype/$revision/cloud-1219
review=artifacts/rust/combined-profile/runs/candidate
if [[ ! -f $review/inventory.json ]]; then
  python3 -B tools/rust-qa/combined-profile/run.py --output "$review"
fi
python3 -IB -m unittest discover -s tools/rust-qa/prototype -p test_portable_notices.py -k SourceCredits
IFW_CREDIT_REPLAY="$area" python3 -IB -m unittest discover -s tools/rust-qa/prototype -p test_credit_replay.py -v
```

All five selection tests and the [four-target replay](../../tools/rust-qa/prototype/test_credit_replay.py)
passed. Require a completed replay without skips. The historical path
regenerated all four original notice ZIPs byte for byte. The simulation
then substituted only the current notice generator source and credit
document for the notice step in a temporary directory. The generator
checked 40 archive identities on each Linux target and 31 on each Windows
target. The shared document covers the union. The manifest maps selected
inputs to sections. The SPDX comments and namespace changed. Original
notices, program records, relationships and license conclusions matched.

**No new installers or portable packages were built for this comparison.**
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
python3 -IB "$qa/cargo_license_decisions.py" --revision "$revision" --worksheet "$sheet" --sha256 "$digest" > "$out/decisions.json"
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
sha256sum "$out"/*.json "$out/links/summary.json" "$out/ledger/ledger.json"
```

| Report | Observed SHA-256 |
| --- | --- |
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

Resolve the [94 remaining sources](cargo-license-decisions.md#evidence-still-needed-for-94-source-decisions),
including the UAX #44 terms and inherited data. Check each additional
credit in the [supplement](candidate-07e3a7ef-notices.md) against the
corresponding distributed source and binary material. Verify the resulting
credits in installed notices and review the executable, runtime and
installer licenses. New packages need their own checks. No supplement
or source comparison changes the original archives or authorizes release.
