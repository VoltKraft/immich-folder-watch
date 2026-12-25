# Windows x64 recipient trial at e2845a6c

An isolated Linux x64 build used the original private Windows source
archive from [run 50667456759](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759).
The compiler had no network, producer checkout, pre-existing Cargo home,
build cache or Windows tooling. The trial used the archive's own
`project.pack`, `replay.py` and vendor inputs. Git restored
`e2845a6cfe4b4f342c2170cfa41317ab2933a243` with tree
`16f84090f50e5ab17ead4f1820e3765656994ac8`. Strict Git object checks
passed. The portable kit alone cannot regenerate the installer version.
The [new version provider](#single-commit-x64-installer-recipe) also
takes the authenticated x64 MSI receipt.

This was a private simulation by the project. An independent recipient
has yet to obtain the materials and repeat the work. No Windows program,
installer or fixture ran here. No source or binary was published.

To repeat the image checks with no producer transfer use the
[public reconstruction](windows-public-e2845a6c.md). The [public
installer inputs](windows-installer-public-e2845a6c.md) also supply
the matching payload and a reconstruction of the historical receipt. Keep this earlier
archive trial for the original compiler and packaging evidence.

## Cross-build from the portable kit

Use a fresh offline Linux x64 environment with Bash, Git, Python 3.13,
GNU coreutils, tar, xz, unzip and a host C compiler. Reserve space for
the extracted trees and the temporary source copy. Before disconnecting,
provide the [Rust 1.100.0 Linux x64 compiler](../../rust/toolchain-inputs.json)
at `$host` and [the two cross inputs](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter)
at `$inputs`. Use absolute paths. The two archives are `llvm.tar.xz`
and `x86_64.tar.xz`. Their SHA-256 checks run before extraction.
The [original artifact manifest](candidate-e2845a6c.sha256) identifies
the source archive and the separate reference payload. Keep the payload
outside this build.

The following commands assume a new, empty private `/scratch` and
`$archive` pointing to the original `windows-x64-sources-<revision>.zip`.
The trial ran inside Bubblewrap with `--unshare-all --clearenv`, a
temporary `/tmp` and read-only mounts for system and compiler inputs.
A local Cargo wrapper limited compilation to two jobs. The example
uses the compiler directly with the kit's default job count.

```bash
set -euo pipefail
umask 077
cd /scratch
export PATH="$host/bin:/usr/bin:/bin" HOME=/tmp LC_ALL=C.UTF-8
echo "b16603ba2c473e219dbc221ace931892968b2506608c9fc55a327ceaeca3ed9a  $archive" | sha256sum --strict -c -
unzip -q "$archive"
sha256sum --strict -c SHA256SUMS
mkdir kit
tar -xf windows-x64-sources.tar -C kit
python3.13 -IB /scratch/kit/replay.py --work /scratch/rebuild --cross-inputs "$inputs"
git -C rebuild/project fsck --strict --no-reflogs
git -C rebuild/project rev-parse HEAD HEAD^{tree}
sha256sum rebuild/{sources,pe-comparison}.json
cat rebuild/pe-comparison.json
```

The TAR SHA-256 was
`8e6120b355f0146c4c0f88efec3e4436e51b265efd8455ff254f91beafb98c39`.
Both archived compiler ZIPs passed their checks. Source preparation
verified 461 originals and eleven modified archives. The receipt
`sources.json` had SHA-256
`37cfeeb1a165f272e9a3962383d6e234e5fba0532d752fa81881960d73763147`.
Its `compiled: false` describes source preparation alone.

The rebuilt editor and worker each matched the original portable ZIP
member byte for byte and passed independent link replay. The SHA-256
of `pe-comparison.json` was
`ffdba4f394dba83bd6200dee9b560c5137d2607b64c81218f55f6aefea57ed50`. Both `identicalReceipt` values
were false. The editor's 178 input hashes matched. Its 39 objects
appeared in a different order. The worker's 61 objects also changed
order. Of its 184 input hashes only `libring-dd52fd1e0f98fbed.rlib`
differed, with twelve differing object hashes inside it.
The [path-dependent receipt rules](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter)
passed for both programs. Preserve the reference receipts for the
original package. The archived notices matched the kit's copy, SHA-256
`d695f01315a6e3aab41c3256d860d901a7aa68fda9bf0e6fef818b38c6dede05`.
This build did not regenerate the notices or assemble the portable ZIP.
The [source delivery review](source-duties-e2845a6c.md) covers the
additional checks required before making any archive available.

## Rebuild the support files

The archived README requests SDK import libraries for the starter.
That instruction applies only to earlier compiler records. The actual
`reference/starter.json` uses `generatedImportSha256`. The Git pack
contains `tools/rust-qa/prototype/msi/named_imports.py`, SHA-256
`793e2a744bf8b89dfdb07452c9f5915554cfd346835d4951b2b3ec138badac8d`,
the Rust source for both support programs, the message source and the
resource generator. Preserve the original kit and use the
[corrected starter procedure](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter).

Use the restored project above. Expose the pinned Linux toolchain as
`artifacts/rust/toolchain` under that project and set `ruststd` to the
folder containing [both Rust MSVC target archives](../../tools/rust-qa/prototype/msi/rebuild-imports.md#repeat-the-comparison).
The support check reads two metadata files per target. It cross-links
both the starter and the guard twice with generated imports. The
resource check below uses the same serializer and linker arguments
as the original Windows builder with the Linux host's Rust linker.

```bash
cd /scratch/rebuild/project
python3.13 -IB tools/rust-qa/prototype/msi/test_named_imports.py --cross-link "$ruststd"
python3.13 -IB - <<'PY'
from pathlib import Path
import runpy, subprocess, tempfile
from types import SimpleNamespace
msg = SimpleNamespace(**runpy.run_path('tools/rust-qa/platform-logs/build_message_dll.py'))
linker = Path('artifacts/rust/toolchain/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld').resolve()
with tempfile.TemporaryDirectory() as work:
    stage = Path(work)
    data = msg.resource(Path(msg.SOURCE).read_bytes())
    (stage/'Messages.res').write_bytes(data)
    command = msg.command(msg.TARGET)
    subprocess.run([linker, *command[1:]], cwd=stage, check=True)
    image = (stage/msg.DLL).read_bytes()
    print(msg.inspect(image))
    digest = msg.describe(image)['sha256']
    if digest != msg.IMAGES['x64']:
        raise SystemExit('Message DLL mismatch')
    print(msg.DLL, digest)
PY
```

Both x64 repetitions matched the starter and guard in the authenticated
support and payload archives. The message DLL contained event ID 1,
one non-executable resource section, no imports and no entry point. Its
hash matched both archives. The ARM64 support controls also linked
twice. No ARM64 runtime evidence is claimed.

| x64 image | Rebuilt SHA-256 |
| --- | --- |
| Editor | `5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee` |
| Worker | `9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33` |
| Starter | `a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7` |
| Process guard | `89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657` |
| Message DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |

## Installer history control

The [MSI version function](../../tools/rust-qa/prototype/msi/candidate.py)
requires a full checkout. In the restored checkout the first-parent
count was one. The verifier rejected that checkout with
`Use the full candidate checkout at the compiler revision`.
For a positive control we separately provided all Git objects reachable
from the exact product revision. The isolated host used a fresh
repository without a remote. The two source trees matched. The pack
passed strict object checks with 2,772 commits and 2,526 first-parent
commits. This recovered MSI version `0.2.2526`.

To repeat privately, use the [verified transfer](candidate-e2845a6c.md#verify-the-transfer)
and the two original x64 ZIPs named in the
[offline recipe](../../tools/rust-qa/prototype/msi/offline-msi.md#offline-check-with-the-source-built-sdk).
For the negative control run the Python command below from the shallow
`/scratch/rebuild/project` with absolute paths. For the positive control
create a transient pack on the authorized source host, then switch to an
isolated Linux host with only this additional private input, the payload
ZIP and verified `build.json`. Set `private` to a fresh absolute private
directory on each and keep the pack on protected storage.

```bash
# Source host, full rewrite/rust repository
set -euo pipefail
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
printf '%s\n' "$revision" | git pack-objects --stdout --revs --threads=1 > "$private/full.pack"
```

```bash
# Isolated comparison, absolute paths in private, payload and receipt
set -euo pipefail
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
git init --quiet --template= full
cd full
git index-pack --stdin < "$private/full.pack"
git -c core.autocrlf=false checkout --detach --quiet "$revision"
git fsck --strict --no-reflogs
git rev-parse HEAD^{tree}
git rev-parse --is-shallow-repository
git rev-list --first-parent --count HEAD
python3.13 -IB tools/rust-qa/prototype/msi/offline_msi_private.py "$revision" "$payload" "$receipt" \
  --payload-sha256 4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80 \
  --receipt-sha256 052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c
```

Observed `recipeMatched: true`, `rebuilt: false` and expected MSI SHA-256
`ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff`.
The verifier used the original payload. A full history pack includes
unrelated historical material. Keep it private. The history requirement
comes from this versioning implementation. For the separate [single-commit check](#single-commit-x64-installer-recipe),
use the original receipt and the standalone
source recipe carrying authenticated version metadata.

**Not run.** The [native starter](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter),
[private WiX compilation and offline MSI rebuild](../../tools/rust-qa/prototype/msi/offline-msi.md#disconnected-windows-x64-comparison)
on an independently licensed local VM and
[installed checks](candidate-e2845a6c.md#windows-x64) still require
separate evidence. Preserve the operator's own tools and records
privately. No permission to transfer tools or prior Git history follows
from a successful recipe comparison.

## Single-commit x64 installer recipe

The [separate version provider](../../tools/rust-qa/prototype/msi/recipient_msi.py)
removes the need to transfer unrelated Git history for this check.
It authenticates the one-commit pack, x64 payload and original MSI receipt
before starting Git. It checks out the exact tree, verifies that only one
commit is visible and keeps `candidate.py` intact. An early attempt to
change that file correctly failed the original recipe comparison because
its digest contributes to the package UUID.

In a separate isolated Python process the provider supplies the version
from the authenticated `build.json` to the archived builder. It independently
recomputes the product UUID, target and upgrade family and retains the
original comparison of all recipe fields, including file hashes, XML and
package UUID. This reproduces the original value. The [full history
control](#installer-history-control) independently confirms the count.
Record the provider's digest as an additional input for any repetition.
Use the normal full-history builder for new versions.

### Repeat with the original payload

Use Python 3.12 or 3.13, Git and a short new directory on a disposable
host. Keep `revision` and `area` from [transfer verification](candidate-e2845a6c.md#verify-the-transfer)
on the source host. All three source sets carry the identical Git pack.
Supply only these four files to a disconnected Linux test host for the
comparison. Use a new directory there for `private`. Check permission for
each transfer beforehand. The payload contains binaries.

```bash
set -euo pipefail
umask 077
private=$(mktemp -d)
cp tools/rust-qa/prototype/msi/recipient_msi.py "$private/"
cp "$area/rust-linux-inputs-x86_64/candidate/project.pack" "$private/"
cp "$area/archives/windows-payload-x64-$revision.zip" "$private/payload.zip"
cp "$area/private-rust-msi-x64/build.json" "$private/"
```

```bash
set -euo pipefail
umask 077
cd "$private"
echo '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40  recipient_msi.py' | sha256sum --strict -c -
python3 -IB recipient_msi.py project.pack payload.zip build.json checkout > comparison.json
echo 'bea9b5ec51339df3ce46f21b58d47f3eb08fb421df48f820eb56c71db9d73cc7  comparison.json' | sha256sum --strict -c -
git -C checkout diff --exit-code HEAD
git -C checkout rev-list --count HEAD
```

**Passed.** The Python 3.13 run in a networkless namespace with these
four files and system utilities matched the separate Python 3.12 run.
Both reported `recipeMatched=true`, `rebuilt=false` and version `0.2.2526`.
The Git count was one. Four tests per interpreter cover incorrect inputs,
identity changes, unexpected destinations and independent product codes.

### Prepare native Rust from two public files

Both MSI comparisons need the native Windows x64 compiler for the
process guard and the Rust linker for the event resource. Before
disconnecting, use the [public LF checkout](linux-public-e2845a6c.md#prepare-without-producer-access)
on Linux. Keep `area` from the first preparation block. The
[installer](../../tools/rust-qa/install-toolchain.sh) and [toolchain pins](../../rust/toolchain-inputs.json)
come from that checkout. Keep the project license with these two inputs.
The compiler distribution has separate upstream terms. Obtain Rust 1.100.0
separately. Keep this directory outside the application kit and WiX inputs.

```bash
set -euo pipefail
umask 077
(
  cd "$area/observer"
  setup="$area/rust-setup"
  mkdir "$setup"
  cp --parents LICENSE tools/rust-qa/install-toolchain.sh rust/toolchain-inputs.json "$setup/"
  cd "$setup"
  file=rust-1.100.0-x86_64-pc-windows-msvc.tar.xz
  mkdir -p artifacts/rust/toolchain-inputs
  curl -qfsSL --proto '=https' --proto-redir '=https' --retry 3 \
    "https://static.rust-lang.org/dist/2026-11-12/$file" -o "artifacts/rust/toolchain-inputs/$file"
  echo "8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec  artifacts/rust/toolchain-inputs/$file" | sha256sum --strict -c -
)
```

Copy `$area/rust-setup` unchanged to a new writable private NTFS directory
in the licensed VM, shown here as `C:\ifw\rust-setup`. Disable the guest
adapters. In Git Bash with GNU tar, xz and the Python 3.13 x64 launcher,
check all four files before running the installer. The function supplies
its `python3` command through the launcher. The installer uses the cached
archive and checks its digest again.

```bash
(
  set -euo pipefail
  cd /c/ifw/rust-setup
  sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
ba3ba2e8ea37425a217e746ba0aa3b3082e66d045c2f489b414de80cc4a9c4f0  tools/rust-qa/install-toolchain.sh
942619e0b7dc58c2e5439d5dd5f8bf4d185a25f799ba3f9010e809de8243b51c  rust/toolchain-inputs.json
8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec  artifacts/rust/toolchain-inputs/rust-1.100.0-x86_64-pc-windows-msvc.tar.xz
SUMS
  python3() { py -3.13 "$@"; }
  export -f python3
  bash tools/rust-qa/install-toolchain.sh x86_64-pc-windows-msvc
)
```

Require all four checks and a successful installation. In the PowerShell
session used for binding, set `$rust` and verify the host, commit and linker.

```powershell
$ErrorActionPreference = 'Stop'
$rust = 'C:\ifw\rust-setup\artifacts\rust\toolchain'
$version = & "$rust\bin\rustc.exe" -vV
if ($LASTEXITCODE -or $version -cnotcontains 'host: x86_64-pc-windows-msvc' -or
    $version -cnotcontains 'commit-hash: 0ef1bc386059596dada8fb65b50425aab2ea637a') { throw 'Wrong Rust compiler' }
$linker = "$rust\lib\rustlib\x86_64-pc-windows-msvc\bin\rust-lld.exe"
if ((Get-FileHash $linker).Hash -ne '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62') { throw 'Wrong Rust linker' }
```

The Linux check verified both public files, the distribution digest,
all five requested components, the installer and compiler paths and the
linker digest inside the TAR. **Windows installation and native execution
remain untested.**

### Repeat native binding without earlier commits

**Not run.** Build the original 179-file SDK once on the disconnected
Windows x64 VM using [selected inputs](wix-sdk-selected.md#local-windows-comparison),
[edited inputs](wix-edited-texts.md#native-build) or the
[whole TAR](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm).
Continue with the verified output of that route. A diagnostic SDK
with corrected configuration cannot substitute for this output.
For the [SDK supplement](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
keep the matching preview, inputs, route and build report. Leave
`$area` set to that absolute SDK directory outside the four-file
comparison folder. Complete the [two-file Rust setup](#prepare-native-rust-from-two-public-files)
including the compiler and linker checks in this session.
The separate full-history control needs earlier commits and archived
host receipts. This one-commit comparison needs neither.
The [direct CLI experiment](wix-recipient-e2845a6c.md) has a different
configuration and cannot replace that SDK. Use separate short NTFS paths
for the test inputs, Rust toolchain, new checkout and output, with enough
space for a second copy of the toolchain. Keep the same native x64
PowerShell 7.4+ session from the [Visual Studio checks](wix-vs-inputs.md#windows-guest).
The SDK builder starts its own developer prompts. Do not initialize
one in the parent session. Set `$private` to the four-file directory, `$rust` to the verified
toolchain root containing `bin/rustc.exe`. Disable all guest adapters before the trial.

```powershell
$ErrorActionPreference = 'Stop'
$sdk = (Resolve-Path (Join-Path $area 'sdk/private.nupkg')).Path
if ((Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Different SDK' }
Set-Location $private
if ((Get-FileHash recipient_msi.py).Hash -ne '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40') { throw 'Changed provider' }
py -3.13 -IB recipient_msi.py project.pack payload.zip build.json native --rebuild $rust $sdk linked
if ($LASTEXITCODE) { throw 'Native MSI reconstruction failed' }
if ((Get-FileHash linked/prototype.msi).Hash -ne 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff') { throw 'Wrong MSI' }
if ((Get-FileHash linked/build.json).Hash -ne '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c') { throw 'Wrong receipt' }
Get-FileHash linked/prototype.msi, linked/build.json
```

Retain console output including WiX diagnostics. Confirm `rebuilt=true`,
`recipeMatched=true` and `version=0.2.2526` in the final report. WiX
may write messages on the same stream, so the commands verify the
actual files against the full-history hashes. For [public MSI capture](recipient-record-e2845a6c.md#public-reconstruction-records)
keep `linked/prototype.msi` distinct from the received installer.
Keep the SDK area and native build tree available for the
[SDK comparison](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
before disposing of the VM.
The archived driver checks the compiler paths, rebuilds messages and
the guard and compares both MSI links before reporting success.
This trial starts at the payload boundary. It cannot replace a rebuild
from [filtered application sources](windows-filtered-e2845a6c.md), a
recipient access check, or native installation and rollback.
