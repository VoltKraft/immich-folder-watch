# Linux x64 package check after the license review

**Private Cloud build at `d382227f8d48116541c52e765ef52633146334cc`.**
The local release build covered the editor, worker and separate Job
Notebook. Keep the [original four packages](candidate-07e3a7ef-parity.md)
as independent evidence. This build has no matching Windows installer.

| Checked file | Observed SHA-256 |
| --- | --- |
| Linux x64 portable archive | `fb2b4f51ebe57381d0dba920c6b1cf4fbbe68f66808770e8e0677f2d458f8cdf` |
| Portable third-party-notices.zip | `935a3723e364b775dc5a64427eeb6b3a1bb7f074a2f0a17d3aade0d2901a0e10` |
| Flatpak | `f9dd21660e3fd693fe9b3ac28f67c60d9b07b5325d59aa90a1dc30c03749c0b2` |

The 343 Cargo packages and five fonts matched the compiler and asset
records. The ZIP has 1,908 indexed notices plus three metadata files and the SPDX document has 457
package records. Of 264 Cargo keys with `NOASSERTION`, 240 match
[historical source selections](cargo-notice-review-07e3a7ef.md#review-of-the-last-41-keys).
The other 24 are the historical open list excluding zbus-lockstep.
Do not extrapolate these counts to the other three targets.

The [AT-SPI change](zbus-lockstep-resolution.md) reduced each Linux
desktop graph from 240 to 237 packages. Each Windows graph stayed at
142. Staging both new source kits checked 472 crates per kit, down
from 475. The GUI registry has 382 crates. Frozen metadata passed on
all four targets. The original MIT notice and transformation record
are present. AccessKit remains enabled.

## Rebuild and import without installing

Use a private Debian 13 x64 environment with Bash, Python 3.13,
[Cloud build inputs](codex-cloud.md#run-checks), Rust 1.100.0,
GNU readelf, Flatpak, OSTree, desktop-file-utils and permission for
the normal nested icon sandbox. Run from the repository root with
the review tools and cached sources for this graph. Keep `/tmp`
writable and use a disposable home with no existing profiles.
The staging basename below was reused across three isolated builds.
It does not select the revision. The last build reused the private
target cache. Treat the hashes above as observations from that host.

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
rev=d382227f8d48116541c52e765ef52633146334cc
qa=tools/rust-qa/prototype
d=$(mktemp -d)
review=artifacts/rust/combined-profile/runs/license-$(basename "$d")
python3.13 -B tools/rust-qa/combined-profile/run.py --output "$review"
export IFW_CURRENT_INVENTORY="$review/inventory.json"
python3.13 -B "$qa/build_linux.py" "$rev" --arch x86_64 --consumer --jobs 3 \
  --replay-stage ifw-prototype-build-66b4c200 --notices "$IFW_CURRENT_INVENTORY" \
  --target-dir "$d/target" --output "$d/portable"
archive=$d/portable/immich-folder-watch-linux-x64.tar.gz
sha256sum "$archive"
python3.13 -B "$qa/flatpak/build.py" --arch x86_64 --revision "$rev" \
  --archive "$archive" --sha256 "$(sha256sum "$archive" | cut -d' ' -f1)" \
  --notices "$IFW_CURRENT_INVENTORY" --output "$d/result"
python3.13 -IB - "$rev" "$d/portable" "$d/result" <<'PYTHON'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/prototype')
from flatpak import verify_inventory as audit
from offline import notice_inventory
revision, payload, output = sys.argv[1:]
payload, output = Path(payload), Path(output)
raw = (payload / 'immich-folder-watch-linux-x64.tar.gz').read_bytes()
result = audit.verify_payload(revision, raw, (output / 'build.json').read_bytes(),
                              (output / 'immich-folder-watch.flatpak').read_bytes())
files = audit.unpack_portable(raw)
nested = audit.members(files[audit.NOTICE])
packages = json.loads(nested['manifest.json'])['packages']
notice_inventory.check_retired_notices(packages, nested, True)
assert len(result['files']) == 16
assert 'accesskit_unix v0.24.1' in packages
assert all('repository/rust/audit/notices/' + group + '-followup.md' in nested
           for group in ('data', 'dictionary', 'native', 'ports'))
print(json.dumps(result, indent=2, sort_keys=True))
PYTHON
```

Both the builder import and a separate readback passed in an isolated
networkless environment with default icon validation. Expect all 16
paths and their contents, permissions, ELF imports, compiler records
and notices to match. The local readback checks consistency. For
hosted artifacts authenticate the external digests separately before
using the [original verification procedure](candidate-checks.md).

## Installed checks still pending

Require a fresh, authenticated pair at one revision. Keep both systems
isolated and use synthetic files only. Do not mix the above Flatpak
with the old MSI. Windows and Linux ARM64 remain build-only experiments.

- **Windows x64**. Complete the [operator decision and native WiX
  build](wix-license-07e3a7ef.md#independent-compilation-for-future-builds)
  before qualifying a replacement SDK. Follow the [x64 installation
  checks](candidate-checks.md) on a clean test VM. Set `$portable` to
  the extracted, verified Windows payload directory. In x64 PowerShell
  after installation run the following checks.

```powershell
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$installed = Join-Path $env:ProgramFiles 'Immich Folder Watch Rust Prototype'
foreach ($name in 'REVISION.txt','third-party-notices.zip') {
    $expected = (Get-FileHash -Algorithm SHA256 (Join-Path $portable $name)).Hash
    if ((Get-FileHash -Algorithm SHA256 (Join-Path $installed $name)).Hash -ne $expected) {
        throw "Installed file differs - $name"
    }
}
$zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $installed 'third-party-notices.zip'))
try {
    foreach ($group in 'native','ports','dictionary','data') {
        $path = "repository/rust/audit/notices/$group-followup.md"
        if ($zip.GetEntry($path).Length -le 0) { throw "Missing $path" }
    }
} finally { $zip.Dispose() }
```

  Expect no errors. Open `NOTICE.txt` from the installed ZIP, follow
  the references and check the credits are legible.
- **GNOME x64**. Run the [installed notice and recipient checks](wayland-source-decisions.md#before-distribution)
  and the [native acceptance run](candidate-checks.md). Verify the
  KWin credit, complete GPL and LGPL texts and modified editor relink.
  With desktop accessibility enabled, open the editor and use Orca
  to confirm focus movement and accessible names for the job controls.
  Record the session, package digest and results. Neither installation,
  screen-reader use nor recipient relinking ran for this build.
