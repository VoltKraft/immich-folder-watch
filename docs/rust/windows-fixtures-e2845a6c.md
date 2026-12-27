# Windows rebuild without six prebuilt files at e2845a6c

**Use this private variant for the next Windows source review.** It
removes both [libloading test DLLs](libloading-e2845a6c.md) and four
[wit-bindgen files](wit-bindgen-e2845a6c.md) from the two registry
archives and the desktop vendor tree. It preserves the dependency
sources, licenses and lock identities. This avoids having to supply
these six files in this particular layout.

A [separate Linux rebuild](linux-fixtures-e2845a6c.md) omits one copy
of each file. Use the [joint split](source-duties-e2845a6c.md#prepare-the-reduced-trial-directories)
to prepare both trials together. Earlier downloads and original
source archives still require separate review. Neither this trial nor the [base64
projection](windows-filtered-e2845a6c.md) changes a published artifact,
a production workflow or a license grant. The remaining
[source obligations](source-duties-e2845a6c.md) include external tools,
other prebuilt files, the source of the modified WiX tool, historical
access and independent recipient evidence.

## Prepare a fresh private trial

On the operator's Linux x64 host, start at the observer root. First
[stage the base64 projection](windows-filtered-e2845a6c.md#stage-the-private-input)
and keep `trial`, `area` and `revision`. Allow another 3 GiB of private
space, use a filesystem with hard links and Python 3.12 or 3.13, then
disconnect. Only the operator needs the original files for this step.

```bash
set -euo pipefail
umask 077
offline=tools/rust-qa/prototype/offline
win=$offline/windows
python3 -IB -m unittest discover -s "$offline" -p test_fixture_archives.py
python3 -IB -m unittest discover -s "$win" -p test_fixture_sources.py
python3 -IB -m unittest discover -s "$win" -p test_recipient_package.py
filtered=$(realpath -e "$trial")/reduced.tar
python3 -IB "$win/fixture_sources.py" "$trial/filtered.tar" "$filtered" > "$trial/reduction.json"
echo "d4cd07858d5a425c27dfa4950544e6f4ab282f308b7cf476e2e8ca8be721a4b9  $filtered" | sha256sum --strict -c -
```

Keep `filtered` set to **reduced.tar** when following the [seven-record
selection](windows-payloads-e2845a6c.md#select-the-seven-additional-records).
The destination name `kit/filtered.tar` is common to both variants.
Include `recipient_inventory.patch` from the same observer. Authenticate
the script copies and the checksum list independently. Never transfer
the producer checkout, original archives, a test profile or any
operator-only evidence with this layout.

Use [the same host and tool versions](windows-payloads-e2845a6c.md#rebuild-and-compare)
and run `x64`, `arm64` and `package` in separate offline environments.
Keep the application outputs, the three logs and the two sets of
compiler records. The package phase also exports `recipient-trees.json`.
Require both ZIP digests in that procedure and check the new catalog
and both new editor reports.

```bash
set -euo pipefail
cd "$trial"
echo 'd64631b3ce4e9cd1b1ddc1f2b88472e2115e6d91826c2095ca5659f3f8f56db4  package/recipient-trees.json' | sha256sum --strict -c -
python3 -IB - <<'PY'
import json
from pathlib import Path
for arch in ('x64', 'arm64'):
    report = Path(arch) / arch / 'prototype-desktop/compiler.json'
    if json.loads(report.read_bytes())['registryReceiptSha256'] != 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7':
        raise SystemExit('Wrong editor source tree for ' + arch)
    print(arch, 'reduced editor source tree verified')
PY
```

## What the archive contains

The [projection](../../tools/rust-qa/prototype/offline/windows/fixture_sources.py)
accepts just the base64-filtered TAR. The [archive checks](../../tools/rust-qa/prototype/offline/windows/fixture_archives.py)
require the three original digests, six file digests and both Cargo
checksum maps. The dated `fixtureRemoval` record in `kit.json` describes
the changes, exclusions and before/after hashes. The 502 manifest
entries include 486 external inputs. Among the 472 registry archives,
458 are originals and 14 are projections. The original catalogs and
compiler records remain separate from `recipient-vendor.json`.

| Input | Original files | Remaining files | SHA-256 after removal |
| --- | ---: | ---: | --- |
| libloading 0.8.9 | 25 | 23 | `4f06b19588878c9163d2d59674bedcb14b5f82728c4999f364032849ae425661` |
| wit-bindgen 0.57.1 | 42 | 38 | `a5cb12cb6f294bab7deb574cc2a0e2b3ed2f7818b29adedc0134e27407cd0ad0` |
| Desktop vendor including 382 checksum maps | 20,844 | 20,838 | `5386750a87a5c09946bc50a85b48f513e7f90c524347c0c73bdf397f37177318` |

Both Python versions produced identical TARs. The retained files
matched byte for byte except for the two affected checksum maps. The
worker vendor did not contain these fixtures. The worker's source
record changes because the YAML reader authenticates both replacement
archives. As in the previous trial, the recipe permits exactly one
pinned reader digest substitution. The desktop compiler still uses
the original directory **path** for Rust path stability. The new
compiler record must name the actual reduced registry digest.

This is a Windows build layout. The dependency's ordinal DLL tests,
the wasm target and WASI documentation examples need excluded inputs.
No such test or target was run. Preserve these limitations in any
subsequently authorized delivery.

## Reconstruct the historical notices

The first combined check stopped at the ARM64 Windows GUI comparison.
The original GUI report enumerates DLL names even for the unlinked
tests. The [packaging patch](../../tools/rust-qa/prototype/offline/windows/recipient_inventory.patch)
requires an empty native list for this crate and absence of both file
paths from its verified checksum map. It restores only their names
and hashes for comparison with the historical reports. The
[recipient patch](../../tools/rust-qa/prototype/offline/windows/fixture-recipient.patch)
saves the fresh trees before using the two historical counts and tree
hashes for the original notice inventory. Both the actual trees and
the reconstructed inventory must pass their distinct digest checks.

The second check passed all four Cargo profiles with no downloads.
The original `inventory.json` digest was
`f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2`.
Use these historical notices only for the historical product comparison.
A new package needs its own accurate notice and source records.

## Results on December 21, 2026

**Both Windows payload ZIPs matched byte for byte without the six
fixtures.** All ten images, the notices, both portable archives and
the two original MSI recipes matched. Both outer files also passed
`cmp` against the verified Actions archives. The [separate x64
provider](windows-payloads-e2845a6c.md#check-the-x64-installer-handoff)
accepted the rebuilt payload with its original pins. No MSI was bound.

The application runs used the launcher with a measurement copy of
the recipe to collect the new source hashes. The packaging run used
the checked recipe with the measured pins. Its two source records
matched both application runs. The four fresh compiler reports differ
from the originals. In addition to the [link comparison
rules](windows-payloads-e2845a6c.md#what-is-reproducible), the editor
reports require the new vendor hash in place of the old one.
The old registry hash is rejected for a fresh reduced editor build.
The packaged reports remain the original records.

The [private record trial](recipient-record-e2845a6c.md) used the
newly rebuilt portable x64 ZIP and the separate original. The observer
received just those two files, the reduced TAR, seven records and
the trial log. A second disconnected namespace verified the resulting
record against the original Actions ZIP and its inventory. The same
operator ran both sides. The file comparison passed for `17382778345`.
Access, independence and distribution approval remain unverified.

Private evidence `IFW-e2845a6c-reduced-evidence.zip` has SHA-256
`0d63fd4d1d7af2973cc85399da1f29cadeeb83d77d989a2b2f1bffdb5b62b9b1`.
All 23 entries passed readback. The archive contains only metadata
and logs. Preserve it separately from any source offer.

**Not run** were independent acquisition or reconstruction, native
Windows binding, execution and installed notice review. Follow the
[local Windows commands](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
on an authorized offline VM with the 179-file SDK. Keep native
[Windows and GNOME acceptance](candidate-e2845a6c.md) separate.
