# Source evidence for three binaries inside the historical WiX TAR

**The original Candle 2 binary and its license are identified. The
source for that precise build remains unconfirmed.** The other compiler
credits FireGiant and differs from all three WiX 3.11 releases checked.
The separate Symbolizer library matches WiX 3.11.1 exactly.
The [managed rebuild](wix3-library.md) now reproduces the selected
public metadata and all 13 resources without historical binaries.

This concerns the [24 historical downloads](wix-util-downloads.md)
containing the full WiX 6.0.2 TAR. These three files are outside the
[production SDK selection](wix-operator-scope.md#wix-source-acquisition).
Leave the [current MSI decisions](msi-decisions-e2845a6c.md) unchanged.

## Microsoft Candle 2

The [test added in 2021](https://github.com/wixtoolset/wix/commit/bbf6449da7dd477999b877402fea546eb0801911)
uses `Assembly1x/data/candle.exe`. In the
[CodePlex mirror](https://archive.org/download/sylirana_ms_codeplex_zips/large/wix.zip),
release 10 lists `wix2-binaries.zip` as stable. Its `candle.exe` matches
all bytes of the fixture. Its version is `2.0.5805.0`, also identified
in the [project's 2008 announcement](https://robmensching.com/blog/posts/2008/2/17/wix-toolset-on-sourceforge-marked-productionstable/).
The package's `CPL.TXT` matches the archived source verbatim and
[SPDX CPL-1.0](https://spdx.org/licenses/CPL-1.0.txt) after whitespace
normalization. Keep the original 11,666 bytes. Two source copies of
`License.rtf` match the packaged RTF. The configuration and embedded
XML also match.

The [archive reader](../../tools/rust-qa/prototype/msi/wix2_archive.py)
checks the ZIP directory and five selected records, including the Git
pack and index. We verified those records twice, without acquiring the
whole 1,241,625,352-byte mirror. The mirror preserves evidence of the
[CodePlex migration](https://robmensching.com/blog/posts/2010/6/6/wix-toolset-source-and-releases-move-to-codeplex/).
Its contents have no independent publisher attestation in this check.

* The grandparent of the archived `wix20` tip is `cdea4ab0f50f64997f87dc82168ee5ad4fa2de90`,
  labelled WiX v2.0 RTM. Its 775 paths include `inc/wixver.cs` with
  assembly version `2.0.0.0` and file version `2.0.7518.0`. The build
  imports that file through `wix.include`. The history records changes
  after Production/Stable. None of 253 distinct version blobs listed
  for the three header paths across 34 packed references contains `5805`.
* The [Software Heritage CVS snapshot](https://archive.softwareheritage.org/api/1/snapshot/c0c4ebe0911c7ceebe705a4ba090890b32bfa3af/)
  has one head. Its [two adjacent revisions](https://archive.softwareheritage.org/api/1/revision/6ab91861c458506f6f48040a79c5fa87931502d3/log/)
  are `3084d9dadd51b38701368dd077dfecba21efc908` (2007-09-21, 5606)
  and `6ab91861c458506f6f48040a79c5fa87931502d3` (2009-09-25, 7518).
  We checked both synthetic revision IDs, directories and version files.
  Both [Candle directories](https://archive.softwareheritage.org/api/1/directory/9be8095bcf3f06f433efdd108b757c95924f89d2/)
  match the CodePlex directory after CRLF to LF conversion of the seven
  text files. The icon matches unchanged. The offline reader rebuilds
  this tree ID. It does not fetch the CVS history.

Request the original source drop or a maintainer-confirmed mapping of
the 5805 release to its source, generated inputs and any changes. A
stable subdirectory alone cannot account for the whole build.

## FireGiant Candle and the Symbolizer reference

The [release comparison](../../tools/rust-qa/prototype/msi/wix_legacy.py)
reads version fields, XML, license texts and classic Windows PDBs.
The historical `Assembly/data/candle.exe` has localized version
`3.11.0.11810` and fixed version `3.11.11810.0`. Its version credit
includes FireGiant, the .NET Foundation and contributors. The XML
matches both official manifests checked. The official
[distribution credit](https://github.com/wixtoolset/wix3/blob/549a864f1fa0ff736faa1f861987de17f0230090/src/common/WixDistribution.cs)
omits FireGiant. Both official Candle PDBs include that source file.

| Official release | Same Candle bytes | Same `src/wix/deps/wix.dll` bytes | PDB document matches |
| --- | --- | --- | --- |
| [3.11.0.1701](https://github.com/wixtoolset/wix3/releases/tag/wix311rtm) | No | No | Candle 3/3, DLL 175/177 |
| [3.11.1.2318](https://github.com/wixtoolset/wix3/releases/tag/wix3111rtm) | No | Yes | Candle 3/3, DLL 175/177 |
| [3.11.2.4516](https://github.com/wixtoolset/wix3/releases/tag/wix3112rtm) | No | No | Unchecked |

For each of the first two releases we paired both debug databases
with their images by GUID and age. The reader compares 219 files with
the Git archive, allowing Windows line endings, and records hashes for
19 generator and build inputs plus the license. Each DLL has two more
compiler records for generated files absent from the debug sources.
The compiler used SHA-1 document fields. Archive pins use SHA-256.
All three binary licenses and both checked debug licenses match
[MS-RL](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/LICENSE.TXT)
with Windows line endings.

Start the DLL source review at `eb1da27165e5cbfdff664158d03b41bce01ca0da`.
Include generator sources, schemas, build instructions, notices and
any changes. Confirm which generated or other inputs are required.
Seek the actual FireGiant sources, customizations, notices and terms
for 11810 separately. An identical manifest cannot identify the binary.

### Which FireGiant inputs still need confirmation

The [static reader](../../tools/rust-qa/prototype/msi/wix_candle_metadata.cs)
compares the test compiler to all three releases above. The four
managed programs declare assembly version `3.0.0.0` and 14 methods.
Their `CandleStrings.resources` contents match exactly. However the
body of [WixDistribution.ReplacePlaceholders](https://github.com/wixtoolset/wix3/blob/549a864f1fa0ff736faa1f861987de17f0230090/src/common/WixDistribution.cs#L51-L99)
occupies **461 bytes** in the FireGiant fixture and **382 bytes**
with one common digest across all three release programs. This counts
the encoded method body including its header. The fixture alone has
a `System.IO.File` type reference. Both `wix` and `wconsole` assembly
references use token `256B3414DFA97718` there and `CE35F76FCDA82BAD`
in all three releases.

Request the corresponding distribution source or replacement,
generator settings and dependency identities for 11810 along with
the complete sources and terms. Different compilers and build flags
can change method sizes. A reference alone cannot establish behavior,
and tokens cannot verify signatures. Matching release resources or
a different credit in the file header cannot account for the observed
differences.

For a private Linux x64 repeat use the verified WiX 6 TAR and three
release ZIPs under `area` from [the archive check](#repeat-the-archive-checks),
Python 3.12 or 3.13, GNU coreutils, Bash and the pinned [Linux .NET
SDK 10.0.401](wix3-library.md#repeat-without-product-access) under
`dotnet`. Work offline from the observer root. Set `TMPDIR` to private
disposable storage. The program reads PE data without loading any of
the four images. Keep the temporary copies local.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
work=$(mktemp -d)
python3 -IB - "$m" "$area" "$work" <<'PY'
from pathlib import Path
import sys
from zipfile import ZipFile
sys.path.insert(0, sys.argv[1])
import wix_legacy as w
area, out = map(Path, sys.argv[2:])
files, _ = w.historical(area / 'wix6.tar.gz')
(out / 'firegiant.bin').write_bytes(files[w.FIREGIANT])
for tag in w.VERSIONS:
    name = tag + '.zip'
    with ZipFile(w.original(area / name, w.ARCHIVES[name])) as z:
        (out / (tag + '.bin')).write_bytes(z.read('candle.exe'))
PY
cp "$m/wix_candle_metadata.cs" "$work/reader.cs"
cd "$work"
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME="$work" DOTNET_CLI_TELEMETRY_OPTOUT=1
refs=()
for file in "$dotnet"/packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/*.dll; do
  refs+=("-r:$file")
done
"$dotnet/dotnet" "$dotnet/sdk/10.0.401/Roslyn/bincore/csc.dll" -nologo -nostdlib -noconfig \
  -target:exe -out:reader.dll "${refs[@]}" reader.cs
echo '{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.12"}}}' > reader.runtimeconfig.json
"$dotnet/dotnet" reader.dll . > comparison.txt
sha256sum comparison.txt
```

Expect `7b5aa644cf889d421aaf7ee45140f627204517f59c6a2a610ae1934f6b09a815`.
The disconnected comparison passed. Replacing any one of the four
inputs with unrelated bytes stopped the reader.

## Operator decisions before any further supply

1. For each earlier copy preserve the file hashes, agreement in force,
   access period, recipients where known, actual source and notice
   delivery, any alternative grant and evidence of corrective delivery.
   Record when an issue became known and escalate possible material
   noncompliance promptly. A missing CPL file in the TAR alone does
   not establish what else recipients received.
2. For Candle 2 retain the Microsoft 2003 notice and all other notices.
   CPL acceptance includes use and copying. Unchanged redistribution
   can make the operator a contributor. Establish the object-code terms
   actually used and check [all four CPL §3 conditions](wix-util-downloads.md#embedded-compiler-notices)
   if the operator used its own agreement. Preserve the agreement
   unchanged for source copies. Review third-party rights under §2(c)
   and commercial distribution under §4.
3. Check CPL §7 patent clauses and any material breach. Failure to cure
   within a reasonable time after awareness terminates rights. In that
   event cease use and distribution as soon as reasonably practicable.
   Obligations and downstream licenses survive. Avoid assuming a fixed
   cure window or automatic reinstatement. Obtain a recorded determination
   before resuming affected activity.
4. For each MS-RL file check §3(A), (D) and (E) independently. Provide
   recipients the file's source including changes and the complete
   license. Retain all notices and verify compatible binary terms.
   Check trademark and patent conditions under §3(B) and (C).
   Keep the old [Util, SDK and runtime review](wix-operator-e2845a6c.md#historical-util-copies)
   separate. Do not forward the unfiltered TAR as a remedy.

Byte comparisons help identify versions. Neither license specifies a
bit-identical rebuild as the legal test. The private rehearsal cannot
prove delivery to anyone or replace the [independent trial](recipient-record-e2845a6c.md).

## Repeat the archive checks

Use a disposable Linux profile, Python 3.12 or 3.13, Git with
`--no-lazy-fetch` (tested 2.56.1), curl, Bash, coreutils, 2 GiB of
private temporary space and authorization to obtain the historical
files. Run at the repository root. Keep this directory private. The
first stage uses the network. A failed fetch needs a fresh directory.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
echo "$area"
get() { curl -qfsSL --proto '=https' --retry 2 --max-filesize 60000000 -o "$area/$1" "$2"; }
get CPL.txt https://spdx.org/licenses/CPL-1.0.txt
get wix6.tar.gz https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7
for tag in wix311rtm wix3111rtm wix3112rtm; do
  release=https://github.com/wixtoolset/wix3/releases/download/$tag
  get "$tag.zip" "$release/wix311-binaries.zip"
  if [ "$tag" = wix3112rtm ]; then continue; fi
  get "$tag-dbg.zip" "$release/wix311-debug.zip"
  rev=549a864f1fa0ff736faa1f861987de17f0230090
  if [ "$tag" = wix3111rtm ]; then rev=eb1da27165e5cbfdff664158d03b41bce01ca0da; fi
  get "$tag.tar.gz" "https://codeload.github.com/wixtoolset/wix3/tar.gz/$rev"
done
python3 -IB "$m/wix2_archive.py" fetch "$area/v2"
```

Disconnect networking. Keep `area` set to the printed path. Run
this block in a subshell or a new shell from the same repository.
Expected results are three matching hashes and ten files in `inputs`.
No program from an archive is executed.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
export TMPDIR="$area"
python3 -IB "$m/wix2_archive.py" check "$area/v2" "$area/wix6.tar.gz" \
  "$area/CPL.txt" "$area/original-CPL.TXT" > "$area/wix2.json"
python3 -IB "$m/wix_legacy.py" "$area" "$area/wix6.tar.gz" \
  --prepare-generators "$area/inputs" > "$area/wix3.json"
cd "$area"
sha256sum --strict -c - <<'SUMS'
17e786ec099f2b24cd312394ffa5feab15780a88d81686241d6ee2962ab0d528  original-CPL.TXT
f2152e6bfeee55f1c474f5bfc9febc47109a8dd19efeed84f0c35f07f1874ed0  wix2.json
4f1d6ecd10b440d9f98fbf68e0e55f9a8e658c3c69925c28f2d0770f8b71255d  wix3.json
SUMS
```

## Generator check on Windows

**Not run on Windows.** The isolated Linux experiment compiled only
the selected sources with .NET SDK 10.0.401 and System.CodeDom.
There were nine warnings. Two runs produced the same output. Neither
generated file matched the compiler record, including after a CRLF
comparison. Linux SHA-256 values were
`71957e586a6c2fcfb0d6a8d5a7d4d4d042cbee9cdfdbbb6066c238d172e53e14`
for `messages.cs` and
`56ad19950183e1cc6d4589ad53024af93be2f8c0c46aae175d11e13a9a79486e`
for `wix.cs`.

Use a separate, licensed, disconnected disposable Windows VM with
.NET Framework 3.5 and PowerShell 5.1 or later. Start in the parent
of the verified `inputs` directory after reviewing the selected
source. Record the compiler and CLR versions. The script uses the
[project inputs](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/src/tools/wix/Wix.csproj)
and compares both generated files with the PDB fields. Preserve the
two SHA-256 values and any mismatch. A match closes only the two
document comparisons. No DLL build or product installation is involved.

```powershell
$ErrorActionPreference = 'Stop'
$src = (Resolve-Path .\inputs).Path
$work = Join-Path $env:TEMP ("ifw-wix3-" + [guid]::NewGuid())
$csc = (Resolve-Path "$env:WINDIR\Microsoft.NET\Framework\v3.5\csc.exe").Path
New-Item -Type Directory -Path $work -ErrorAction Stop | Out-Null
Set-Location $work
Write-Output $work
'[assembly:System.Reflection.AssemblyVersion("3.0.0.0")]' |
  Set-Content -Encoding Ascii version.cs
$m = "$src\tools\src\MsgGen"
$x = "$src\tools\src\XsdGen"
& $csc /nologo /target:exe /out:MsgGen.exe version.cs "$m\AssemblyInfo.cs" `
  "$m\GenerateMessageFiles.cs" "$m\MsgGen.cs" `
  "/resource:$m\Xsd\messages.xsd,Microsoft.Tools.MsgGen.Xsd.messages.xsd"
if ($LASTEXITCODE) { throw 'MsgGen build' }
& $csc /nologo /target:exe /out:XsdGen.exe version.cs "$x\AssemblyInfo.cs" `
  "$x\StronglyTypedClasses.cs" "$x\XsdGen.cs"
if ($LASTEXITCODE) { throw 'XsdGen build' }
.\MsgGen.exe -nologo "$src\src\tools\wix\Data\messages.xml" messages.cs `
  Microsoft.Tools.WindowsInstallerXml.Data.messages.resources
if ($LASTEXITCODE) { throw 'MsgGen' }
.\XsdGen.exe "$src\src\tools\wix\Xsd\wix.xsd" wix.cs Microsoft.Tools.WindowsInstallerXml.Serialize
if ($LASTEXITCODE) { throw 'XsdGen' }
$expected = @{
  'messages.cs' = '14c219e91acb36b1217e8708bb5a6320ac4a3b35'
  'wix.cs' = '3715b7a8e234ac803a4aac9ea6b43acdba82753e'
}
Get-FileHash messages.cs,wix.cs -Algorithm SHA256
foreach ($name in $expected.Keys) {
  if ((Get-FileHash $name -Algorithm SHA1).Hash -ne $expected[$name]) {
    throw "PDB mismatch for $name"
  }
}
```
