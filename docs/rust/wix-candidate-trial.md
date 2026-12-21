# Microsoft notice and WiX generator trials

**Private comparison at `572f750bd0701181cd770481d25fbc99145fa3c8`.**
The Linux packer added the exact 1,141-byte Microsoft MIT text to
a disposable copy of the credited 161-path managed build. NuGet packed
it twice and both normalized archives matched. The reader opened the
package and compared every original file and the additional notice
byte for byte. Counts in this document exclude NuGet metadata.

The [regular job](wix-sdk-build.md) retains its original pins. These
tests exercise the [seven edited sources](wix-edited-texts.md) only.
Keep all four source notices, the editable files and change record
together. The added MIT grant covers windows-sys material. It cannot
establish permission to redistribute other Microsoft components or
resolve earlier [operator obligations](microsoft-operator-e2845a6c.md).
The private diagnostic is incomplete on Linux. No SDK or installer
was exported. No independent recipient took part.

## Repeat the private build

Use a clean project at the revision above. Follow [edited preparation](wix-candidate-rebuild.md#prepare-only-the-edited-zip-for-the-build-guest)
and [disconnected staging](wix-candidate-rebuild.md#check-the-edited-sources-offline)
through the Bash `args` assignment. For packaging use the **full**
Linux x64 .NET 10.0.401 SDK. After the same SHA-512 check replace the
selective Linux extraction with `tar -xzf "$media/linux.tar.gz" -C "$area/linux"`.
Keep the Windows extraction, all source and reference notice checks,
the two ranges and offline environment. The compiler-only subset lacks
the NuGet packer. Allow a private temporary volume with several GiB
free. Start with a new home directory. Keep networking disabled.

```bash
set -euo pipefail
umask 077
cd "$area"
echo "d1347085c89142139ec26c860a7635207cebd5af5a6bf1908a067b69233d73d2  linux/sdk/10.0.401/NuGet.Packaging.dll" | sha256sum --strict -c -
python3 -IB "$reader/wix_candidate.py" "${args[@]}" --managed-linux "$area/linux" \
  --notice-package --edit-generator >trial.json 2>trial.log
sha256sum trial.json
```

On December 21, Python 3.12 and 3.13 produced identical reports
with SHA-256 `b57dd573e9a67bbdc4125bdd30b2defaafe6786ff741e3c40a1275b693995e1d`.
The trial used the previous authenticated support files and source
ZIP. Compare individual results when the project revision or encoding
of the pack changes.

The [reader](../../tools/rust-qa/prototype/msi/wix_candidate_trial.py)
uses different temporary directories for the package, the modified
generator and a rebuilt control. It never uses the changed generator
for packaging. The historical DTF resource remains inert. Keep the
workload verification warning and compiler warnings with the log.
Do not update workloads in this test.

| Evidence in `editedDiagnostic` | Expected result |
| --- | --- |
| `noticePackage` | 162 entries including `notices/windows-sys-MIT.txt`, no native programs or fixture binding |
| Normalized Linux package SHA-256 | `ee9f4237a30d5bfee433af75faab8a045702e299cba8276d7afe5778305a05b9` |
| Managed file map with notice | `146b43c42a8b412c2077ef20c003553c2cdd01c49cdab0a733f6c296903e4901` |
| Modified generator SHA-256 | `3233a5c51f73fb018ff4b238c47fc5bb6ad6814e94611dcb20ed003ac943008f` |
| Restored 161-path map with all three XML credits | `4a80c574abbb5ce9ae8accaf53ce87d1d50b654a801abebaea424e1553791f24` |

The [binder source](wix-sdk-build.md#private-database-generator)
normally sets the description in column 9 to null. The trial replaces
that one assignment with the string `IFW private binder trial`.
It finds the UTF-16LE string only in the expected four layout copies
of `WixToolset.Core.WindowsInstaller.dll`. Two assemblies changed,
one for net472 and one for net6.0. The remaining 24 outputs, 157
layout files, reference inputs and all five binding checks matched.
In a separate clean tree the test applied and reversed the change
before compilation. All 26 outputs and 161 paths reproduced the
control, including the second check after restoring the XML credit.
No modified code was executed. This demonstrates that source changes
reach the binaries. A recipient must still prove access and perform
their own [build and installation](recipient-record-e2845a6c.md).

## Compare the Windows records

For an authorized operator check use the original private
`IFW-f7f4dc3d-operator-review.zip` with the [two hosted receipts](wix-sdk-notices.md#results-at-f7f4dc3d).
From the trusted project root set `review`, `edited` and `trial` to
absolute paths to that ZIP, the verified edited source ZIP and
`trial.json`. Run offline. The original host and SDK reports are
validated separately. The managed package must match a subset of the
projected Windows file map.

```bash
python3 -IB - "$review" "$edited" "$trial" <<'PY'
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path('tools/rust-qa/prototype/msi').resolve()))
import private_receipts
import wix_candidate_trial as trial
import wix_sdk_comments as comments

data = Path(sys.argv[1]).read_bytes()
assert sha256(data).hexdigest() == '3516f25fb38f38978bf91e022d7fc6777abeb22763980a3fdc35f83763baed38'
with ZipFile(BytesIO(data)) as archive:
    records = []
    for name in ('full.zip', 'fixture.zip'):
        with ZipFile(BytesIO(archive.read(name))) as receipt:
            report = json.loads(receipt.read('sdk.json'))
            private_receipts.hosted_build(json.loads(receipt.read('host.json')), report)
            records.append(comments.verify(report, name == 'fixture.zip'))
full, reduced = records
private_receipts.compare_layouts(full, reduced)
assert all(trial.selector.WINDOWS_MIT not in files.values() for files in records)
with ZipFile(BytesIO(trial.selector.checked(Path(sys.argv[2]), trial.selector.EDITED))) as z:
    text = z.read(trial.MIT)
projected = trial.notice_map(reduced, text, True)
assert trial.notices.canonical(trial.sdk.audit.host_files(projected, 'x64')) == trial.notices.COMPILER
print(len(full), len(reduced), len(projected), trial.notices.canonical(projected))
if len(sys.argv) > 3:
    managed = json.loads(Path(sys.argv[3]).read_bytes())
    edits = managed['editedDiagnostic']
    observed = trial.notice_map(managed['layout'] | edits['configurations'], text, False)
    assert observed.items() <= projected.items() and len(projected.keys() - observed.keys()) == 18
    assert edits['noticePackage']['layoutSha256'] == trial.notices.canonical(observed)
    print(len(observed), trial.notices.canonical(observed))
PY
```

Expect 193 and 179 original entries, a projection of 180 for the
reduced SDK and all 162 Linux entries identical. Neither historical
map had a complete match to the MIT file. The projection preserves
the 34-file compiler. The remaining 18 entries require native code
from the authorized Windows build. The Windows NuGet archive digest
cannot be inferred from these file hashes.

## Native test still required

**Not run.** In the [disconnected licensed Windows x64 VM](wix-candidate-rebuild.md#edited-native-diagnostic)
use the same revision, edited ZIP, four source notices, `windows`
reference profile, original nine support files, tools and PowerShell
variables. Use the same short private paths. Run at the matching
LF checkout root.

```powershell
$ErrorActionPreference = 'Stop'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB "$m/wix_candidate.py" $revision $project $edited $support $dotnet --edited --build $vs --notice-package > notice.json 2> notice.log
if ($LASTEXITCODE) { throw 'Private SDK notice trial failed' }
$r = Get-Content -Raw notice.json | ConvertFrom-Json -AsHashtable
$p = $r.editedDiagnostic.noticePackage
if (!$r.sdkBuilt -or $r.revision -ne $revision -or $r.productMsiBuilt -or
    $r.sdkSha256 -ne '3bd54f93524eca9a48793e134915d63092b9dcf343b82d5cb11cdd07096a85dc' -or
    !$p.native -or $p.exported -or !$p.syntheticBindings -or $p.entries -ne 180 -or
    $p.layoutSha256 -ne '17906eb2ec7e86c6b819f914197b8fac038bcf3e686c797e82fd9ddfad2a3f0e' -or
    $p.packageSha256 -eq $r.sdkSha256 -or $p.packageSha256 -ne $p.repeatedSha256 -or
    $p.binding.compilerFiles -ne 34 -or $p.binding.installed) { throw 'Unexpected notice trial' }
Get-FileHash notice.json, notice.log
```

Require the credited 179-file control first and two identical
normalized notice packages. Require repeated inert x64 and ARM64
bindings with the same compiler, package codes and readback. Never
install these fixtures. Retain the report and log only. This extra
package cannot replace the pinned SDK used for product builds.
