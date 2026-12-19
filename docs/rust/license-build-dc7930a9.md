# Linux x64 package with the additional source credits

**Private regular build at `dc7930a9447a15966bf70c314f1f414f11719743`.**
This uses the original pinned libc, libm and quick-xml archives. Keep
the [reduced source trial](source-kit-trial.md) separate. Neither check
authorizes distribution. No new MSI or ARM64 package was built.

| File | Observed SHA-256 |
| --- | --- |
| Portable tar.gz | `1934b7dbc5a7122532f5180a7dc876f1822331a5bc256fa604396e720533ca13` |
| third-party-notices.zip | `5456cf6b6d0d8cf5c0abd064905a6028395dcba245778bb551d67ad07bb24093` |
| Flatpak | `81978af6859d2422ec822d2be205cac5266044d9142c0be82700f2d73433deaf` |

The 343 Cargo packages, five fonts and 457 SPDX package records matched
the build evidence. Of the 264 Cargo `NOASSERTION` records, 248 matched
the [historical decisions](cargo-notice-review-07e3a7ef.md#review-of-the-last-25-keys)
by key and archive digest. The other 16 are the historical open set
excluding zbus-lockstep. The ZIP contains 1,912 indexed notices plus
the guide, manifest and SPDX document. The four `*-resolution.md`
members matched their committed texts and their paths in `NOTICE.txt`.

The worker and Job Notebook matched [the earlier Linux build](license-build-d382227f.md)
byte for byte. Of 39,764,992 editor bytes, 57 differed. The only
differences were within the embedded 40-character revision and the
20-byte GNU build ID. Both imports checked the 16 Flatpak paths and
contents. The icon sandbox remained enabled.

## Repeat the package check

Use the [previous build commands and prerequisites](license-build-d382227f.md#rebuild-and-import-without-installing),
including a fresh output directory and this review's tools. In that
block set `rev=dc7930a9447a15966bf70c314f1f414f11719743` before building.
The observed build reused the isolated target cache and staging basename
from the earlier run. Absolute paths, environment or tool versions can
affect the outputs. Record actual digests after any rebuild.

For the additional check set `summary` to the verified `summary.json`
from the [offline replay](cargo-notice-review-07e3a7ef.md#offline-replay).
Keep the same shell in the repository root. Expect 248 source matches,
16 outstanding and no errors.

```bash
python3 -IB - "$d/portable" "$summary" <<'PYTHON'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/prototype')
from flatpak import verify_inventory as audit
from portable_sbom import RESOLUTION_CREDITS
from offline import notice_inventory
archive = Path(sys.argv[1]) / 'immich-folder-watch-linux-x64.tar.gz'
files = audit.unpack_portable(archive.read_bytes())
assert files['REVISION.txt'].strip() == b'dc7930a9447a15966bf70c314f1f414f11719743'
nested = audit.members(files[audit.NOTICE])
packages = json.loads(nested['manifest.json'])['packages']
notice_inventory.check_retired_notices(packages, nested, True)
assert len(nested) == 1915 and len(RESOLUTION_CREDITS) == 4
for path, digest in RESOLUTION_CREDITS.items():
    member = 'repository/' + path
    assert audit.sha(nested[member]) == digest and member.encode() in nested['NOTICE.txt']
report = json.loads(Path(sys.argv[2]).read_bytes())
originals = {k for k in packages if packages[k]['licenseConcluded'] == 'NOASSERTION'}
matched = originals & report['records'].keys()
assert all(packages[k]['archiveSha256'] == report['records'][k]['archiveSha256'] for k in matched)
assert originals - matched == set(report['remainingSources']) - {'zbus-lockstep v0.5.2'}
assert len(matched) == 248 and len(originals) == 264
print(len(matched), len(originals - matched))
PYTHON
```

## Native checks pending

Use a fresh private pair at one revision with isolated synthetic
profiles. Follow [Windows x64 and GNOME acceptance](candidate-checks.md)
and [installed file comparisons](license-build-d382227f.md#installed-checks-still-pending).
On Windows repeat the PowerShell ZIP loop with the following additional
checks before disposing the archive.

```powershell
foreach ($group in 'libc','math','ports','data') {
    $path = "repository/rust/audit/notices/$group-resolution.md"
    if ($zip.GetEntry($path).Length -le 0) { throw "Missing $path" }
}
```

On GNOME use the same installed `$archive` from the
[Wayland procedure](wayland-source-decisions.md#before-distribution).

```bash
set -euo pipefail
for group in libc math ports data; do
  path="repository/rust/audit/notices/$group-resolution.md"
  unzip -p "$archive" NOTICE.txt | grep -F "$path"
  unzip -p "$archive" "$path" | cmp - "${path#repository/}"
done
```

Use the corresponding checked-out sources. Expect all four guide
entries, identical notice files, visible terms and the recipient
relink check. Complete [WiX operator review](wix-license-07e3a7ef.md#resolving-the-operator-question)
and any [replacement SDK trial](wix-alternatives.md#pending-native-checks)
before changing toolchains. None of these installation, relinking or
native acceptance checks ran here.
