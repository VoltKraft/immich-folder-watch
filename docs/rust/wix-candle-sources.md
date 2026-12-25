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

The [FireGiant comparison](#firegiant-distribution-comparison)
now accounts for the selected distribution methods in isolation.
Confirm the corresponding distribution source or replacement,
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

## FireGiant distribution comparison

**A public source file accounts for the three methods of the
distribution class in the historical Candle comparison.** The
[FireGiant fork](https://github.com/firegiant/wix3/commit/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7)
also supplies the three historical UI credit strings and six
graphics. Keep this source lead separate from a complete mapping of
either 3.11 build. No historical Windows program ran.

### What matched

* We inspected 14 public branch tips on December 21. Only
  `c4485f10` had both the FireGiant header and the
  [file existence check](https://github.com/firegiant/wix3/blob/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/src/common/WixDistribution.cs#L53-L68).
  Neither of the two tips defaulting to 3.11 had both.
  The public class looks beside the assembly for `wixver.dll`
  and reads copyright and version fields if available.
* Roslyn from .NET SDK 10.0.401 compiled the single unmodified
  `WixDistribution.cs` against the .NET Framework 2.0 reference
  assemblies. The [metadata reader](../../tools/rust-qa/prototype/msi/wix_distribution.cs)
  compared 178 instruction records and three method headers. All
  matched the historical compiler in this comparison. The method body
  sizes were 461, 78 and 52 bytes for `ReplacePlaceholders`,
  `TryGetAttribute` and the static initializer. The WiX 3.11.1 source
  failed the same comparison as expected. A separate trial with
  .NET 10 references gave 467 bytes for the first method and emitted
  an extra null operand and inequality call.
* The reader compares opcodes, branch and numeric operands, literal
  strings and selected names in place of metadata tokens. It resolves
  the type arguments on the five generic calls. It does not compare
  all signatures, local types, assembly identities, exception regions,
  machine behavior or whole binaries. The generated library stays private.
* The [source comparison](../../tools/rust-qa/prototype/msi/wix_distribution.py)
  checked the [UI action](wix-util-downloads.md#actions-inside-the-historical-test-packages)
  against the company, product and exact copyright strings from
  [WixDistribution.h](https://github.com/firegiant/wix3/blob/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/src/common/WixDistribution.h#L8-L10).
  The two bitmaps and four icons in `ui.msi` match the
  [fork's files](https://github.com/firegiant/wix3/tree/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/src/ext/UIExtension/wixlib/Bitmaps)
  and WiX 3.11.1 byte for byte. The eight UI action project files
  and `src/common/wix.rc` also agree between these source trees.
  The action differs from the UI extension in all three official WiX
  3.11 packages checked. The [code and dialog comparison](wix-ui-history.md)
  distinguishes the two FireGiant version strings and identifies
  placeholder text. Graphical asset rights still need review.

### Limits and operator follow-up

The [version defaults](https://github.com/firegiant/wix3/blob/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/tools/WixBuild.Version.targets#L7-L10)
are 3.14, and the [Candle parser](https://github.com/firegiant/wix3/blob/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/src/tools/candle/candle.cs#L413-L416)
includes an `arm64` argument absent as a UTF-16LE literal from
the old executable. Both historical Git blobs can be traced to
commits before the fork commit date of March 19, 2024, including
[Candle on April 30, 2021](https://github.com/wixtoolset/wix/commit/8cf0427984a88b0b3ddfb2061e5be721afffe82e)
and [the UI installer on February 28, 2024 UTC](https://github.com/wixtoolset/wix/commit/b62127f2f458d15ca22ff2a5398f5ed80c72a6a6).
An earlier author date cannot identify the release tree.

For Candle 3.11.0.11810 confirm the actual distribution class,
version helper, project, generated files and dependency versions.
For UI 3.11.100.17619 obtain the build-specific changes, resource
inputs and linker records. The [UI project](https://github.com/firegiant/wix3/blob/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7/src/ext/UIExtension/ca/uica.vcxproj)
lists `msi.lib`, `shlwapi.lib`, `dutil.lib` and `wcautil.lib`.
The DUtil and WcaUtil source trees differ between the fork and 3.11.1.
Verify the actual Windows tool rights independently. Preserve MS-RL,
all notices, modifications and the evidence of source delivery for each
applicable file. Do not offer the fork as a verified complete replacement.

### Repeat on Linux

Use a private Linux x64 account, Bash, Python 3.12 or 3.13, GNU coreutils,
7-Zip 25.01, curl and 500 MiB free in addition to the installed
[Linux .NET SDK](wix3-library.md#repeat-without-product-access) 10.0.401.
Set `dotnet` to its absolute root and `area` to the private directory
holding `wix6.tar.gz` and `wix3111rtm.tar.gz` from the
[earlier comparison](#repeat-the-archive-checks). With authorization
to obtain the inputs, add the two files below. The
[reference package](https://www.nuget.org/packages/Microsoft.NETFramework.ReferenceAssemblies.net20/1.0.3)
links to [Microsoft's MIT license](https://github.com/Microsoft/dotnet/blob/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/LICENSE).
Use it only for this local compilation. The two references are not
bundled in the product or in the review evidence.

```bash
set -euo pipefail
umask 077
rev=c4485f107e6a4e85c98c4fc62fbebdc383f22ed7
package=microsoft.netframework.referenceassemblies.net20
curl -qfsSL --proto '=https' --max-filesize 60000000 --retry 2 \
  "https://codeload.github.com/firegiant/wix3/tar.gz/$rev" -o "$area/firegiant.tar.gz"
curl -qfsSL --proto '=https' --max-filesize 23000000 \
  "https://api.nuget.org/v3-flatcontainer/$package/1.0.3/$package.1.0.3.nupkg" -o "$area/net20.nupkg"
```

Disconnect. From the observer root check the four pinned archives,
compile the two isolated source files and run only the metadata reader.

```bash
set -euo pipefail
umask 077
m=$PWD/tools/rust-qa/prototype/msi
work=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_wix_distribution.py
python3 -IB "$m/wix_distribution.py" "$area" "$work/comparison" >"$work/inputs.json"
echo "00d6394db40741ed0d96ab8e5e31e309c7831bed9858dc59fd92c2d09babbc29  $work/inputs.json" | sha256sum --strict -c -
(
  cd "$work/comparison"
  export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME="$work" DOTNET_CLI_TELEMETRY_OPTOUT=1
  compiler=("$dotnet/dotnet" "$dotnet/sdk/10.0.401/Roslyn/bincore/csc.dll" -nologo -noconfig -nostdlib)
  for name in control WixDistribution; do
    "${compiler[@]}" -target:library -optimize+ -r:mscorlib.dll -r:System.dll -out:"$name.dll" "$name.cs"
  done
  refs=()
  for path in "$dotnet"/packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/*.dll; do refs+=("-r:$path"); done
  "${compiler[@]}" -target:exe -out:reader.dll "${refs[@]}" "$m/wix_distribution.cs"
  echo '{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.12"}}}' > reader.runtimeconfig.json
  "$dotnet/dotnet" reader.dll candle.bin WixDistribution.dll | tee "$work/result.txt"
  grep -Fxq '181 203c68a8cf84ad9df0834a24b7fb677e691cd6f1e01862423a152b26dc8a5aa9' "$work/result.txt"
  if "$dotnet/dotnet" reader.dll candle.bin control.dll 2>"$work/control.txt"; then exit 1; fi
  grep -Fx 'Distribution trace differs' "$work/control.txt"
)
```

Expect four passing tests, the input digest, the pinned trace and the
intentional control rejection. Both Python versions reproduced the input
report. The disconnected run also reproduced the prior four-action
comparison. Native UI compilation, full Candle compilation and past
delivery verification remain open.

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
