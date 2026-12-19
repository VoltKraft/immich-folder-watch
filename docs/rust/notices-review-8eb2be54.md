# Notice review at 8eb2be54

This [RI-AC09](../project.md#rust-acceptance-criteria) review uses the
[verified private builds at c4612411](../status.md#private-builds-and-offline-inputs-at-c4612411)
as the local control available at the time of review. The counts apply to
those two x64 payloads. Repeat the comparison for the selected candidate
and inventory both experimental targets separately. The review leaves SPDX
values and release acceptance unchanged.

## What the open conclusions represent

The [MSI inventory](../../tools/rust-qa/prototype/msi/inventory.md#scope-of-the-first-party-license-evidence)
distinguishes the installer package from the 17 SPDX file records. The
11 files with `licenseConcluded` set to `NOASSERTION` are the portable
payload, including its text files, compiler receipts and notice ZIP.
The two message records and four Rust process guard records have separate
first-party evidence. The old WiX Util binary investigation applies to
earlier installers. The portable SPDX in the x64 MSI companion matched the
one inside the Windows notice ZIP byte for byte.

| Portable x64 document | Cargo | Runtime | Executables | Package | Total open conclusions | Notice files hashed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linux | 266 | 4 | 2 | 1 | 273 | 1,809 |
| Windows | 193 | 34 | 3 | 1 | 231 | 1,521 |

The first five numeric columns count SPDX **package** records by
`licenseConcluded`. Runtime rows identify imported libraries. The counts
do not establish that their bytes were redistributed. The last column
covers all files indexed in each notice manifest.

[The SPDX generator](../../tools/rust-qa/combined-profile/sbom.py#L308-L315)
deliberately keeps aggregate conclusions open for per-file rights,
protocols and libsqlite3-sys. Every open Cargo record here has an original
archive hash, compiler tree, reviewed top-level selection and referenced
notices. Linux has 261 rows with source attributions and five further
Wayland rows with protocol records. Plasma includes both forms of evidence.
All 193 Windows rows have source attributions. Keep the
[existing XML and file evidence](rw02-combined-sbom.md#corrected-source-bound-standalone-documents)
when reviewing the aggregate decisions.

There are **271 distinct name/version keys** across both portable reviews.
Of 188 common keys, 187 manifest records match in full. All common notice
references have identical bytes. Only `ring v0.17.14` differs, in
`ringTargetSelection` alone. Its generation map has 12 Linux entries
and 24 Windows entries. A reviewer can compare the shared source evidence
once, preserving each target's actual build selections and linkage.
Matching notice records alone cannot establish equal linked code.

## Fiat and the next decisions

The original ring crate in the Windows source kit matches both x64
archive pins. Both packages retain the exact `third_party/fiat/LICENSE`.
It refers to an `AUTHORS` file. No member name in the original crate
contains `authors`, ignoring case. The other packaged authors lists
belong to unrelated dependencies.

| Input | SHA-256 |
| --- | --- |
| ring 0.17.14 crate | `a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7` |
| Fiat license | `9eacbcb81be660840c714a560a9d65ba07913db98dd4baf969f78dd499fdd60f` |
| Linux manifest | `2751b3f37c75e3c52a067a91c564cbfab46c27674d786fbcd560e35a89796d63` |
| Windows manifest | `e23765b780234263e776d0ecc642c88b2c9690a9c4bebe00b52ce9f7ee273b56` |

1. Keep the original license and record the missing reference for review.
   [The earlier Fiat check](../../tools/rust-qa/prototype/offline/fiat-sources.md#evidence-and-limits)
   records dirty ring VCS metadata. The
   [25221fec instruction comparison](../status.md#independent-reconstructions-of-25221fec)
   establishes two code contributions. Neither identifies the matching
   upstream author list. For a supplement, obtain an authenticated source
   snapshot or maintainer confirmation tying the list to these vendored
   files. Record its origin, digest and scope before including it. The
   inspected inputs cannot supply that list independently.
2. Build the reviewer worksheet from the manifest records and notice
   hashes below. Keep separate rows for different compiler trees,
   transformations, generated inputs and target-specific links. Preserve
   file-level findings, decisions and open questions alongside each
   top-level selection. Recheck the installer and portable aggregates
   against that worksheet. A nonempty notice set proves presence only.
3. [RDS-07](../rust-desktop-standard.md#rds-07-dependencies-and-licensing)
   also calls for a reviewed `cargo-deny` policy. At `8eb2be54` I found
   no tracked `deny.toml` or recorded candidate invocation in the workflows
   or Rust QA tools. Pin the tool and advisory input, review the policy,
   capture results for the actual target and feature graphs, and identify
   the owner and expiry of each exception. Keep native, font and source
   review separate from this check.

## Repeat the local comparison

Use the repository root and the already authenticated and extracted
archives for one revision. The following Python 3.11+ readback makes no
installation, network request or file changes. It assumes verified outer
archives and checks the nested records. An assertion failure or unexpected
difference requires investigation before reusing the comparison.

```sh
python3 -IB - <<'PY'
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import hashlib, io, json, tarfile

revision = "c4612411aa52b1e4f570326342305e8452f4096e"
area = Path("artifacts/rust/prototype") / revision / "local-1213"
linux = ZipFile(area / "linux/immich-folder-watch-linux-x64/third-party-notices.zip")
payload = ZipFile(area / "windows-payload-x64/immich-folder-watch-windows-x64.zip")
windows = ZipFile(io.BytesIO(payload.read("immich-folder-watch-windows-x64/third-party-notices.zip")))
companion = ZipFile(area / "private-rust-msi-x64/companion.zip")
assert companion.read("portable.spdx.json") == windows.read("portable.spdx.json")
sha = lambda data: hashlib.sha256(data).hexdigest()
pair = []
for z in (linux, windows):
    manifest = json.loads(z.read("manifest.json"))
    assert manifest["revision"] == revision
    assert len(set(z.namelist())) == len(z.namelist())
    notices = manifest["notices"]
    assert set(z.namelist()) == set(notices) | {"NOTICE.txt", "manifest.json", "portable.spdx.json"}
    assert all(sha(z.read(p)) == digest for p, digest in notices.items())
    rows = {k: v for k, v in manifest["packages"].items() if v["licenseConcluded"] == "NOASSERTION"}
    assert all(v["notices"] and set(v["notices"]) <= notices.keys() for v in rows.values())
    unknown = [p for p in json.loads(z.read("portable.spdx.json"))["packages"]
               if p["licenseConcluded"] == "NOASSERTION"]
    assert {p["name"] + " v" + p["versionInfo"] for p in unknown
            if p["SPDXID"].startswith("SPDXRef-Cargo-")} == rows.keys()
    print(sha(z.read("manifest.json")), len(notices), Counter(p["SPDXID"].split("-")[1] for p in unknown))
    pair.append(rows)
left, right = pair
shared = left.keys() & right.keys()
print(len(left.keys() | right.keys()), len(shared))
print({k: sorted(f for f in left[k].keys() | right[k].keys() if left[k].get(f) != right[k].get(f))
       for k in shared if left[k] != right[k]})
assert all(linux.read(p) == windows.read(p) for k in shared for p in left[k]["notices"])
with tarfile.open(area / "windows-x64-sources/windows-x64-sources.tar", "r:") as kit:
    member, = [m for m in kit if m.name.endswith("/ring-0.17.14.crate")]
    raw = kit.extractfile(member).read()
assert sha(raw) == left["ring v0.17.14"]["archiveSha256"] == right["ring v0.17.14"]["archiveSha256"]
with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as crate:
    grant = crate.extractfile("ring-0.17.14/third_party/fiat/LICENSE").read()
    assert all(z.read("crates/ring-0.17.14/third_party/fiat/LICENSE") == grant for z in (linux, windows))
    print(sha(raw), sha(grant), b"AUTHORS file" in grant, [n for n in crate.getnames() if "authors" in n.lower()])
PY
```
