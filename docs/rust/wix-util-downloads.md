# What the 50 early Windows installer downloads contained

**All 26 intermediate ZIPs contained an MSI with the WiX 6.0.2 Util
action and a build receipt only.** The 24 final ZIPs included the same
MSI and receipt bytes as their respective links, plus a companion.
Each companion included the entire WiX TAR, including a test compiler
whose manifest names the Common Public License 1.0. A separate
`CPL.TXT` file is missing from that TAR. Keep these archives private.

This comparison covers both architectures in [Windows candidate runs
1–13](wix-operator-e2845a6c.md#timing-of-the-first-13-windows-runs).
It excludes later Rust guard packages, local builds and the shipping
product. GitHub reported a public repository at retrieval on December
21, 2026. The operator still needs to determine which parties had
access, the applicable terms and what they actually received. Do not
infer 50 recipients or a proven violation from these 50 downloads.

## Evidence by copy

| Listing | Verified content | Operator follow-up |
| --- | --- | --- |
| Run 1, both intermediate links | Two different MSIs, two Util images, no listed final counterpart | Establish how the sources and license were provided for these copies. Keep the [local reconstruction](../status.md#native-build-results-and-repeat-checks-at-4137b47b) separate |
| Runs 2–13, both intermediate links | 24 MSIs, each with the same Util digest as run 1 for its architecture. No companion in any link ZIP | Determine who could receive the links, including before the corresponding final ZIP appeared. Identify the exact source and terms available at that time |
| Runs 2–13, both final archives | 24 distinct companion ZIPs. Each includes the same WiX TAR, MS-RL and binary terms. Runs 4–13 additionally include valid inner checksums | Verify delivery and rights for both the installer and the files within the TAR. Preserve the historical SPDX documents and any separate agreements |

All 50 MSI streams matched the [original image hashes](../../tools/rust-qa/prototype/msi/linked-inputs.md#observed-in-the-upstream-artifacts).
The 24 installer SPDX documents related each Util image to the original
WiX source via `GENERATED_FROM`. Each declared MS-RL for that source,
with `NOASSERTION` conclusions for the action and source. Preserve those
limits. Resolve [MSVC and SDK rights](microsoft-operator-e2845a6c.md#historical-util-runtime-rights)
for the original action. Distinguish distribution of the action under
[MS-RL](wix-operator-e2845a6c.md#two-different-source-obligations) from
the [operator's use of the vendor SDK](wix-operator-history.md).

### Embedded compiler notices

Each original source TAR includes four merge DLLs and two validation
databases. This makes **144 file occurrences** across the 24 companions,
with six distinct hashes. Apply the [Microsoft file review](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
to these copies. The databases contain executable code. The six files
are only a subset of the [prebuilt material](wix-operator-scope.md#wix-source-acquisition).

Each also includes [Microsoft update KB2937592](wix-update.md).
Track the 24 copies separately from the six files per TAR above.

Each TAR includes the [Microsoft validation databases](wix-cub.md).
Include their seven DLLs and six VBScript entries in the permissions
review. Neither database is needed by the 179-file SDK.

Each TAR also includes **both** test compilers below. Their
[integration tests](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/test/WixToolsetTest.CoreIntegration/AssemblyFixture.cs#L15-L161)
use the files as .NET assembly inputs. The old binaries are in
`src/wix/test/WixToolsetTest.CoreIntegration/TestData/`. The offsets
are zero-based in the respective file. The manifest assembly identity
is not a file version.

| Relative path | Binary SHA-256 | Embedded XML manifest |
| --- | --- | --- |
| `Assembly1x/data/candle.exe` | `64aac37c984858755689ae83b514ee591e8bdd2ed85fe050334873fb3af47a73` | Offset 21,832, length 1,009. Microsoft copyright, Common Public License 1.0, retain notices, see `CPL.TXT` |
| `Assembly/data/candle.exe` | `37d76de9e12d1db940a40875170e6232f8665da543ba3f20790e13581c99d1db` | Offset 21,516, length 730. .NET Foundation and contributors, Microsoft Reciprocal License, see `LICENSE.TXT` |

The [CPL-1.0 text](https://spdx.org/licenses/CPL-1.0.txt) retrieved
separately had SHA-256
`e69850a9db726a625c1afae04aca704fa332ed25ce3ac9f222044d49d72a08a3`.
No regular file among 4,620 in the TAR had the name `CPL.TXT`, ignoring
case. The separate copy is a review reference. The two manifests alone
cannot establish the complete terms, a matching source version or past
compliance. Resolve both compilers independently.
The [archive comparison](wix-candle-sources.md) recovered the exact
binary and original CPL text for Candle 2 and identified the separate
Symbolizer DLL. Both compiler source versions still need confirmation.

1. For the Microsoft-marked compiler verify the actual grant, original
   copyright and notices. Under CPL §3, if distributing object code
   under one's own agreement, check all four requirements. Disclaim
   warranties and exclude liability for all contributors, identify
   differing provisions as the distributor's alone and state how to
   obtain the program source reasonably from that contributor.
   For source provision apply the CPL and include the agreement with
   each source copy. Preserve notices and identify original contributions.
   Check §4 separately for a commercial product offering, including the
   scope, exceptions and conditions of the defense and indemnity clause.
2. For the second compiler verify the exact corresponding version and
   any changes, and check MS-RL notice, license and source delivery.
   The WiX 6 tree and test invocation alone do not identify the historical
   source for either compiler. Obtain the matching source or other
   applicable grants and record the appropriate remedy with the rights
   holder or counsel. Resolve earlier access before any further supply.
3. Keep the [245 historical Util texts](wix-util-sources-e2845a6c.md)
   and other required inputs separate from the historical full TAR.
   Both Candle files were excluded from the [179-file product SDK](wix-operator-scope.md#wix-source-acquisition).
   There is no evidence here to add CPL to the current MSI conclusions.

## Actions inside the historical test packages

The [offline comparison](../../tools/rust-qa/prototype/msi/wix_fixture_actions.py)
found four more action images inside the pinned WiX 6.0.2 TAR. The
[24 verified copies](#evidence-by-copy) therefore carried 96 occurrences
of these four files. They are distinct from the two WiX 6 Util images in
the outer installers. None of the four containers was selected for the
[product SDK](wix-operator-scope.md#wix-source-acquisition).

| Test input in the TAR | Extracted action | Reference and result |
| --- | --- | --- |
| `Module401.msm` | `fwca.dll` 4.0.1.0 | Exact [Firewall 4.0.1](https://www.nuget.org/packages/WixToolset.Firewall.wixext/4.0.1) x86 action. The binary and NuSpec identify [6e6eb478](https://github.com/wixtoolset/wix/tree/6e6eb47812742cfb61a1c3328ba662ec2886a4e2/src/ext/Firewall/ca) |
| `Firewall4.msi` | `fwca.dll` 4.0.6.0 | Exact [Firewall 4.0.6](https://www.nuget.org/packages/WixToolset.Firewall.wixext/4.0.6) x86 action. Both identify [73c89738](https://github.com/wixtoolset/wix/tree/73c897383236ddbbbc6ba257634013c1269ceec2/src/ext/Firewall/ca) |
| `test.wixout` | `wixca.dll` 3.11.1.2318 | Exact member 2 of the Util extension cabinet in [WiX 3.11.1](https://github.com/wixtoolset/wix3/releases/tag/wix3111rtm). Start at [eb1da271](https://github.com/wixtoolset/wix3/tree/eb1da27165e5cbfdff664158d03b41bce01ca0da/src/ext/ca/wixca/dll) |
| `ui.msi` | `uica.dll` 3.11.100.17619 | Credits FireGiant. Differs from member 6 of the WiX 3.11.1 UI extension. Confirm the actual source, changes, notices and grant independently of [FireGiant Candle](wix-candle-sources.md#firegiant-candle-and-the-symbolizer-reference) |

Both Firewall packages declare MS-RL. The three matching release trees
carry the same root MS-RL text as WiX 6. Preserve the applicable license,
notices, source and changes for each distributed file under the
[MS-RL terms](wix-operator-e2845a6c.md#two-different-source-obligations).
The three project files name two, two and seventeen C++ inputs. The
WiX 3 project spells `OsInfo.cpp` as `osinfo.cpp`. The report preserves
both spellings. Retain headers, generators, libraries including WcaUtil
and the build instructions too. Investigate third-party contributions
and applicable [Microsoft permissions](microsoft-operator-e2845a6c.md#which-conditions-to-verify)
for each native build. No compilation, complete source audit, rights
clearance or prior source delivery is established by these matches.
The [debug records](wix-action-documents.md) identify 147 source
entries across these three actions, including their common code.

The [separate UI comparison](wix-candle-sources.md#firegiant-distribution-comparison)
traces all six graphics and three credit strings. Verify actual rights
for those assets. Review [Burn and CustomActionFail](wix-burn-fixtures.md)
separately, especially the debug runtime evidence in the test engine.

### Repeat the nested comparison

Use Linux, a private temporary directory, Bash, Python 3.12 or 3.13,
curl, GNU coreutils and 7-Zip 25.01 with Compound and Cab support.
Allow 300 MiB. Keep the historical inputs private. With authorization
to retrieve the files, obtain `wix6.tar.gz`, `wix3111rtm.zip` and
`wix3111rtm.tar.gz` as in the [compiler comparison](wix-candle-sources.md#repeat-the-archive-checks).
Set `area` to their directory. Only these three files are needed from
that comparison. From the observer root fetch the two earlier releases.

```bash
set -euo pipefail
umask 077
for version in 4.0.1 4.0.6; do
  name=wixtoolset.firewall.wixext
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-filesize 8000000 --retry 2 \
    "https://api.nuget.org/v3-flatcontainer/$name/$version/$name.$version.nupkg" -o "$area/$version.nupkg"
done
for rev in 6e6eb47812742cfb61a1c3328ba662ec2886a4e2 73c897383236ddbbbc6ba257634013c1269ceec2; do
  curl -qfsSL --proto '=https' --max-filesize 35000000 --retry 2 \
    "https://codeload.github.com/wixtoolset/wix/tar.gz/$rev" -o "$area/$rev.tar.gz"
done
```

Disconnect. The reader verifies the seven input digests before opening
their respective archives. It requests Compound streams explicitly
because automatic cabinet selection can hide a separate action stream.

```bash
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_fixture_actions.py
python3 -IB "$m/wix_fixture_actions.py" "$area" > "$area/actions.json"
echo "70e9669441a9cb83ea84f48c10c1b8bf9833aecb2715fa94a51c7d540bfd674f  $area/actions.json" | sha256sum --strict -c -
```

Python 3.12 and 3.13 passed six synthetic tests each and returned the
same report. Expect three exact matches, one UI mismatch, and false
values for delivery verification and distribution approval.

## Recheck privately

Use a disposable Linux account, Linux msitools `msiinfo` 0.106, Bash,
GNU coreutils, Python 3.12 or 3.13, and 2 GiB private space. Verify the
[original private inventory](candidate-access-e2845a6c.md#private-evidence-archive)
first. Set `review` to its directory and `downloads` to the retained
original ZIPs named by decimal artifact ID, such as `16621469332.zip`.
The inventory identifies the 50 IDs by workflow `windows`, run numbers
1–13 and names beginning `windows-linked-` or `private-rust-msi-`.
Use an authorized private copy. If any ZIP is unavailable, record the
missing ID. The report alone cannot reconstruct it.

Disconnect the machine. Use the observer checkout and a fresh output.
No WiX, Windows, installer launch or vendor package restore is needed.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
result=$(mktemp -d)
export TMPDIR="$result"
msiinfo --version
python3 -IB -m unittest discover -s "$m" -p test_util_downloads.py
python3 -IB "$m/util_downloads.py" "$review/candidate-access.json" "$downloads" > "$result/report.json"
echo "486cd390430486f5a620dc331fb10c632f58a11b579b369e3355ed57d21d15b3  $result/report.json" | sha256sum --strict -c -
```

Both interpreters passed six synthetic controls and produced identical
reports for 1,362,341,832 original ZIP bytes. The [reader](../../tools/rust-qa/prototype/msi/util_downloads.py)
checks each original digest before reading any members. It authenticates
all 24 TAR copies, examines one in detail and reports the 13 MZ files
and two validation databases. The remaining embedded formats and
[other archives](wix-operator-scope.md#wix-source-acquisition) require
their own review. No archived script or Windows program was executed.
