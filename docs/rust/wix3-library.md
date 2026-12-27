# Rebuilding the historical Symbolizer library

**The managed WiX 3.11.1 library builds from 268 texts without any
archived executable, DLL, installer message table or PDB.** All 13
managed resources match the original library byte for byte. The
selected public metadata also matches. The rebuilt DLL differs from
the original. This was an isolated Cloud rehearsal. It cannot establish
source delivery or a build by an independent recipient.

## Which copy is covered

The [historical TAR](wix-util-downloads.md) in 24 downloads included
`src/wix/deps/wix.dll`. This matches the x86 library from the
[official WiX 3.11.1 release](https://github.com/wixtoolset/wix3/releases/tag/wix3111rtm)
with SHA-256 `397c87587bcdf3febba1d24e74183ff5d428fc6240955cccf0f2a3b82ed1b197`.
The [two Candle fixtures](wix-candle-sources.md) require separate
decisions. The current 179-file SDK excludes Symbolizer.

The historical [debug ZIP project](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/src/Setup/Zip/debug.zipproj#L19-L52)
collected sources and PDBs. The [generator targets](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/tools/WixBuild.Tools.targets#L388-L476)
put `messages.cs` and `wix.cs` in the intermediate directory.
The inspected x86 DLL PDB had checksums but no embedded texts or
source-server mapping for them. The project also [declined retroactive
v3 NuGet packages](https://github.com/wixtoolset/issues/issues/4633#issuecomment-361766387).
The trial rebuilds both generators and FlattenXml directly.

| Original assembly | Matching compiler documents | Matching public metadata rows |
| --- | ---: | ---: |
| wix.dll | 175 of 177 | 8,995 |
| Microsoft.Deployment.Resources.dll | 11 of 11 | 194 |
| Microsoft.Deployment.WindowsInstaller.dll | 40 of 40 | 1,141 |

The [observer](../../tools/rust-qa/prototype/msi/wix3_sources.py)
verifies all three PDB identities and compares 255 selected files
under `src/` with their debug copies after converting LF to CRLF.
The remaining 12 tool files and the original license retain Git bytes.
The two generated documents still differ from their PDB records.
Keep the [Windows generator check](wix-candle-sources.md#generator-check-on-windows)
open if exact historical reconstruction is required.

The [metadata reader](../../tools/rust-qa/prototype/msi/wix3_compare.cs)
uses MetadataLoadContext. It compares sorted exported type names and
declared public member descriptions including the declaring type and
member kind. It hashes each managed resource by name. It never invokes
the original assemblies. Method bodies, nonpublic members, attributes,
constant values, signatures for strong naming and native behavior are
outside this comparison. No Windows runtime, native `winterop.dll`,
signing key, native version resource or installer is needed for this
managed trial. Do not substitute any output for a shipping library.

## Source and license decisions

* For any authorized MS-RL source delivery, preserve the actual source,
  complete license, changes, notices and build instructions. Include
  the generator sources and data. Check the [operator conditions](wix-candle-sources.md#operator-decisions-before-any-further-supply)
  for each prior delivery. A hash list alone cannot satisfy a source
  obligation. Record original and corrective delivery separately.
* The [library project](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/src/tools/wix/Wix.csproj#L272-L274)
  references DTF. The trial builds both DTF projects with Roslyn
  `-refonly`. These references cannot serve as runtime implementations.
  The [separate WindowsInstaller project](https://github.com/wixtoolset/wix3/blob/eb1da27165e5cbfdff664158d03b41bce01ca0da/src/DTF/Libraries/WindowsInstaller/WindowsInstaller.csproj#L62-L69)
  embeds `Errors.resources`. Neither it nor `Errors.txt` is needed
  for the managed trial. The original `wix.dll` lists no such resource.
* Both error files already existed with the same bytes at
  [WiX 3.8](https://github.com/wixtoolset/wix3/tree/78e21a063e1fee79b15ad52255b37cda35eb8f81/src/DTF/Libraries/WindowsInstaller),
  3.11.1 and 6.0.2. The [documented overlap](wix-operator-e2845a6c.md#what-the-text-selection-establishes)
  with [Microsoft's reference](https://github.com/MicrosoftDocs/win32/blob/0429c54fb4497d87419dcf3a0b8778698a056997/desktop-src/Msi/windows-installer-error-messages.md)
  does not establish the rights to earlier copies. Account separately
  for the texts and binary in the full TAR. Omitting them here cannot
  remedy earlier access or validate runtime error handling.
* Obtain tools independently. Keep the [Debian package notice](https://metadata.ftp-master.debian.org/changelogs/main/m/mono/mono_6.12.0.199+dfsg-6_copyright)
  and [.NET SDK notices](wix-net10-e2845a6c.md#inputs-and-obligations)
  with the respective tools. The trial reads seven Mono reference
  assemblies and uses the Linux SDK locally. It grants no permission
  to transfer those tools, the upstream archives or the trial outputs.
  Keep the project license with the recipe and MS-RL with WiX.

## Repeat without product access

Use a disposable Debian 13 x86_64 account with Bash, Python 3.12 or
3.13, curl, GNU tar and coreutils, diffutils, dpkg-deb, xz, Bubblewrap,
unprivileged user namespaces and about 2 GiB of private temporary space
on an executable filesystem. Use an LF checkout for the recipe.
Obtain the [upstream revision](https://github.com/wixtoolset/wix3/tree/eb1da27165e5cbfdff664158d03b41bce01ca0da)
and tools on an authorized acquisition host. The Debian package hash
was verified against the signed trixie amd64 index. No package
installation, restore or system profile is required.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
echo "$area"
cp "$m"/wix3_{trial.sh,build.sh,compare.cs,sources.py} "$area/"
cp LICENSE "$area/project.LICENSE"
cd "$area"
sha256sum --strict -c - <<'SUM'
7eea2fd3da83ebe27c6010ee950d9a004c55e166979d41c26ce750511dfb1fed  wix3_trial.sh
6f0af1496eb65b2cc6f6d6cc88f56d4610b6e80eff89e9d6734335dfbc6393a1  wix3_build.sh
b3ab81c5ab6cc19e83698acf626f4fa252f69dee1da153dc5c52dc170d350d01  wix3_compare.cs
02b2b50440dfd5f6cf8eea0ea996beaf3ed0533a8380cb04782a71ea243d6337  wix3_sources.py
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  project.LICENSE
SUM
get() { curl -qfsSL --proto '=https' --retry 2 -o "$1" "$2"; }
get wix3111rtm.tar.gz https://codeload.github.com/wixtoolset/wix3/tar.gz/eb1da27165e5cbfdff664158d03b41bce01ca0da
get mono.deb https://deb.debian.org/debian/pool/main/m/mono/mono-devel_6.12.0.199+dfsg-6_all.deb
get dotnet.tar.gz https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-linux-x64.tar.gz
```

Disconnect networking. In the printed directory prepare the selected
texts, then run the trial. Reuse the second command alone for the
reduced test with just `stage/sources`, the four recipe files,
`project.LICENSE` and the two tool archives. A changed source, even
with recomputed checksums, must stop this reference comparison.

```bash
set -euo pipefail
umask 077
python3 -IB wix3_sources.py . stage
bash wix3_trial.sh . stage > trial.log 2>&1
grep -E 'output/|rebuilt.txt' trial.log
```

Expect `sources 268` with manifest SHA-256
`2a22348aca09120c496de996dbfdddc434dfd365b8ca22a3068affffa7bc33bd`,
then `rebuilt.txt: OK`. The generated DLL digest was
`e0b4e6ac7ba8325b28cab73cd1570ecd522c328400f9bbc2bb6da770078725d7`.
The 16-row report digest was
`38d23f267682ad4db8ef86a2c30e84e48d63a4a1143ec4b646b9dc55620ad3f9`.
Record all diagnostics separately. The 71 obsolete API warnings varied
in order. The build discards compiler products at exit.

## Compare with the original release

Observer only. From the repository root set `area` to the directory
with the two verified tool archives and the [historical inputs](wix-candle-sources.md#repeat-the-archive-checks)
named `wix6.tar.gz`, `wix3111rtm.tar.gz`, `wix3111rtm.zip` and
`wix3111rtm-dbg.zip`. Keep originals outside recipient materials.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB "$m/wix3_sources.py" "$area" "$area/observer" --wix6 "$area/wix6.tar.gz"
bash "$m/wix3_trial.sh" "$area" "$area/observer" > "$area/observer.log" 2>&1
tail -2 "$area/observer.log"
```

Expect the same source manifest, a separate three-DLL comparison
manifest and `Original metadata and resources matched`. The first
trial misread Linux absolute paths as FlattenXml switches. Relative
paths fixed that. Three string resources initially differed. Restoring
Windows value line endings and the CLR 2 reader version in the
generated tables matched all three. The other ten resources matched
directly. A separate user namespace exposed an extraction error for
foreign owner IDs. The [wrapper](../../tools/rust-qa/prototype/msi/wix3_trial.sh)
now retains the extracting user's ownership.

**Still untested** are historical Windows execution, installation and
a genuinely independent [recipient trial](recipient-record-e2845a6c.md).
Keep this historical check separate from acceptance of the current
Windows and GNOME packages.
