# Embedded fonts in the private x64 packages

[package_fonts.py](package_fonts.py) checks the original five font files in
the editors distributed by the x64 Flatpak and MSI. It runs offline on
Linux without installing or launching the products. This supplements
[the Flatpak inventory](../flatpak/inventory.md) and
[the MSI inventory](../msi/inventory.md) for RI-AC09.

## New private imports

**Pending on original new downloads.** In an isolated offline Linux
x64 observer with Python 3.13, the tools below and the product Git
objects, first complete the [candidate import](../../../../docs/rust/candidate-project-receipts.md#verify-a-new-private-candidate).
Keep its original `verified.json` and authenticate its SHA-256 separately
as `verified_sha256`. Keep the WiX subset report in a separate directory.
Set `revision` to the full product commit. Use the four original x64
program ZIPs listed below and `rust-linux-inputs-x86_64-<revision>.zip`
from the same import. Retain the original archives and the two listings.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
test ! -e "$area/package-fonts.json"
python3.13 -IB "$qa/package_fonts.py" --revision "$revision" \
    --verified "$area/verified.json" --verified-sha256 "$verified_sha256" \
    "$archives" > "$area/package-fonts.json"
sha256sum "$area/package-fonts.json"
```

Expect the 23 download identities to match, five original ZIP digests
in `archives` and both editors to match all five source fonts and
their OFL notices. The reader obtains the three fallback files from
`candidate/originals.tar` without installing them or using a local
font cache. Verify the Linux source pointers during the full import.
These comparisons establish the font evidence only. Retain the
other file and package decisions separately.

## Historical replay


Use Python 3.11 or later, Git, Flatpak, OSTree, GNU readelf, `msiinfo`
from msitools and `7z` on PATH. The Git objects for the product revision
and the three original fallback files in
`tools/rust-qa/gui/artifacts/fonts/` must already be present. The verifier
uses the [reviewed replay pins](../../../tests/linux_replay_pins.py) and
the corresponding checksum manifest in `docs/rust/`. Use the exact
40-character revision of the archived candidate. Never generate
those pins from the files being tested.

Run in the repository root with the four original Actions ZIPs in the
archives directory. They have the prefixes `rust-portable-x86_64`,
`rust-flatpak-x86_64`, `windows-payload-x64` and `private-rust-msi-x64`.
The suffix is `-<revision>.zip` in each case.

```sh
set -eu
qa=tools/rust-qa/prototype/offline
revision=df8cb56f1ab5c7d5709d3ae00c2622cc06fcc269
area=artifacts/rust/prototype/$revision/local-1213
python3 -IB -m unittest discover -s "$qa" -p test_package_fonts.py
python3 -IB "$qa/package_fonts.py" --revision "$revision" "$area/archives"
```

On the Fedora 45 QA host, use the already reviewed local msitools
extraction for the last command. Limit its library and executable paths
to this invocation. Choose a new receipt name for each run.

```sh
tools="$PWD/artifacts/rust/qa-msiinfo/fedora45"
(cd "$tools" && sha256sum --check tools.sha256)
PATH="$tools/extracted/usr/bin:/usr/bin:/bin" LD_LIBRARY_PATH="$tools/extracted/usr/lib64" \
  python3 -IB "$qa/package_fonts.py" --revision "$revision" "$area/archives" \
  > "$area/checks/package-fonts-01.json"
sha256sum "$area/checks/package-fonts-01.json"
```

## Evidence

The verifier binds both portable inputs and both installers to the
archive checksums. The existing Flatpak verifier reimports the bundle
into a new private OSTree repository and checks its contents against the
portable tarball. The MSI reader compares all cabinet entries with the
portable ZIP and event resource. The new check also follows the MSI
companion's installed file hashes and external SPDX reference to the
portable document inside the installed notice archive.

Two fonts and both OFL texts come from the selected Git commit. The
three fallback fonts must match the source digests and sizes at that
revision. The [base](../../../../rust/audit/gui-inputs.json) and
[fallback](../../../../rust/audit/gui-text-inputs.json) records identify
the original sources. The verifier reads each font's name table to
compare version, copyright and trademark information with the portable
manifest. It compares both notice texts byte for byte and checks the
font SPDX records, their editor relationships, and each program's hash
against the corresponding compiler receipt.

Each original must occur exactly once in a readable, non-writable,
file-backed ELF load segment or PE section of the editor. The PE reader
also rejects discardable sections and padding. No full reviewed font may
occur in either worker or the Windows starter. The
[negative controls](test_package_fonts.py) exercise substituted files,
unmapped or writable data, incorrect owners, mismatched source records,
changed notice texts, archive pins and installer references.

Two runs on `df8cb56f1ab5c7d5709d3ae00c2622cc06fcc269` produced identical
JSON with SHA-256
`48f8bd18c240ddd13d06b7002bf9d0ae98501e00016361a3584ad522e4be27b4`,
including the final newline. All five originals appeared once in ELF
load segment 2 and once in PE section `.rdata`. Neither worker nor the
starter contained a full copy.

This observation covers those five exact byte sequences. It does not
identify other fonts, subsets or compressed data, prove runtime use,
resolve other linked objects, establish redistribution rights or change
any license conclusion.
