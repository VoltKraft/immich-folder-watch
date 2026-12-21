# WiX source terms and Microsoft reference notices for the private WiX comparison

Keep these documents with the recipient's private build materials.
The [reader](../../tools/rust-qa/prototype/msi/wix_reference_terms.py)
checks reference inputs for the [three SDK routes](recipient-sdk-e2845a6c.md#choose-the-actual-source-route).
It stages the source notices and makes a separate reference ZIP
containing text files and a comparison record. It does
not alter the 26 product inputs, nine or eleven SDK inputs, SDK or MSI.

The six original NuGet packages have [different license records](wix-nuget-e2845a6c.md#reference-packs-and-client-flags).
Five include the license and third-party notices. The net472 reference
archive has 374 members and points to a changeable license URL without
the license text. Keep the full MIT text including the 2019 Microsoft
copyright. The source version below matches the publication-day text.
The two additional [MSBuild 17.3.2 references](microsoft-operator-e2845a6c.md#two-msbuild-references-in-the-linux-check)
each specify MIT and require license acceptance. Preserve their NuSpec
files and full MIT text. Their packaged notices match the source after
CRLF conversion. The [Linux SDK references](microsoft-operator-e2845a6c.md#references-from-the-linux-sdk)
have their own version of that notice. Keep all original line endings.

## Before disconnection

Check [access and service terms](wix-nuget-e2845a6c.md#service-and-package-terms)
before any acquisition. Use Bash, curl, Info-ZIP, GNU coreutils and Python 3.12
or 3.13 on the Linux preparation host. Set `area` to the absolute SDK
working directory already prepared for one route. Set `profile` to one
of the following values. Run in a separate shell so the original
checkout and working directory remain unchanged.

| Profile | Intended comparison | Reference sources |
| --- | --- | --- |
| `windows` | Preflight or native VM route only | Six packages under `area/inputs` |
| `linux-sdk` | Selected sources, managed Linux check | Six packages and both SDK 10.0.401 reference DLLs |
| `linux-packages` | Whole TAR, managed Linux check | Six packages and both MSBuild 17.3.2 packages beside `inputs` |

Obtain the reader from the LF checkout of `rewrite/rust` at
`195eb3f48435d1b28003a38d021a00258d9ab2ed`. Keep this copy separate
from the older SDK observer. Run the first block at that checkout's
root. Retain the printed directory as `reader` across disconnection.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_reference_terms.py
reader=$(mktemp -d)
cp LICENSE "$m/wix_reference_terms.py" "$reader/"
(cd "$reader" && sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
f383dd3f02e6c98b08ebc36bae950ebcdf19eff387316cafb286eb85cd8a1c91  wix_reference_terms.py
SUMS
)
printf '%s\n' "$reader"
```

Expect twelve tests and both hashes to match. Set `route=whole` for
the original TAR, `route=selected` for the selected Git originals
or `route=edited` for the [edited sources](wix-edited-texts.md).
Use `whole` only for an authorized local control. Its additional
[web fixture notices](wix-web-fixtures.md) come from the exact project
copy of Apache 2.0 and two upstream Bootstrap tags. Remain at the
reference reader checkout root. Obtain the following
original texts in a new `terms` directory alongside `inputs`.
If already held, copy the corresponding originals with these names.
The offline reader checks the actual contents in both cases. Use
regular files for the texts and packages. Symbolic links are refused.

```bash
set -euo pipefail
umask 077
mkdir "$area/terms"
raw=https://raw.githubusercontent.com
get_reference_text() {
  curl --disable --fail --silent --show-error --proto '=https' "$raw/$1" --output "$area/terms/$2"
}
get_reference_text Microsoft/dotnet/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/LICENSE framework-MIT.txt
case "$route" in
  whole)
    cp rust/audit/notices/rspirv-Apache-2.0 "$area/terms/Apache-2.0.txt"
    for v in 3.4.1 4.3.1; do
      get_reference_text "twbs/bootstrap/v$v/LICENSE" "bootstrap-$v.txt"
    done ;;
  selected|edited) ;;
  *) exit 2 ;;
esac
case "$profile" in
  windows) ;;
  linux-packages) source_id=561848881bab01749e6d8b03be2869a18ca944f7 ;;
  linux-sdk) source_id=b44cdcec4c79c50c67560876707d57d4f635fa3b ;;
  *) exit 2 ;;
esac
if [ "$profile" != windows ]; then
  get_reference_text "dotnet/msbuild/$source_id/LICENSE" msbuild-MIT.txt
  get_reference_text "dotnet/msbuild/$source_id/THIRDPARTYNOTICES.txt" msbuild-notices.txt
fi
```

## Source notices before use

After disconnecting, once the SDK inputs are staged, run this once in
the reference shell. Keep all originals. Never move the operator's TAR
to a recipient. For the edited comparison keep the original ZIP on
the separate preparation host.

```bash
set -euo pipefail
umask 077
python3 -IB "$reader/wix_reference_terms.py" "$route" "$area"
(cd "$area" && sha256sum LICENSE source-notices/*)
```

Expect three files under `source-notices` for `selected`, four for `edited` and six for
`whole`. All preserve WiX `LICENSE.TXT`, `OSMFEULA.txt` and the complete
SimpleJson notice. The reader combines the Outercurve header with the
permission and warranty text from the authenticated NETStandard.Library
2.0.3 package. It compares the separate notice and any embedded edited copy or
checks the two additional header copies in the full TAR. Only `edited`
adds the [Microsoft MIT notice](wix-mask-review.md#regenerate-the-remaining-definitions)
from `notices/windows-sys-MIT.txt`. Keep the 1,141 bytes unchanged
under `source-notices/windows-sys-MIT.txt`. Only `whole` adds the Apache and Bootstrap texts. The separate root `LICENSE` covers
the project. Keep these files beside `inputs` during the authorized
local test, including in the guest. The [recipient observer](recipient-sdk-e2845a6c.md)
checks them again. Original headers and any change history remain
necessary. These checks establish neither acceptance nor transfer rights.

## Windows support and notices

After disconnection and preparation of the two ranges, run this block
once for **every** profile in the reference shell. Set `route=whole`
for the full TAR or `route=selected` or `route=edited` with the absolute `media` directory
for selected files. Use the same `area` as before. Keep these four
originals beside the reference material, outside the ZIP and `inputs`.
The [Windows SDK terms](wix-microsoft.md#windows-net-and-nuget) are
distinct from the MIT reference text. Retaining them does not authorize
transfer of the archives, DLLs or tools.

```bash
set -euo pipefail
umask 077
case "$route" in
  whole) media=$area ;;
  selected|edited) : "${media:?}" ;;
  *) exit 2 ;;
esac
(cd "$media" && sha512sum --strict -c - <<'SUMS'
c027cb47b264a13e529f8c7f3ba33ac91152b56749c8681fede1d6cd48723ae1e5f04a43bac1302ee81e35a5383f3e169654e5bb7c1d331dc11cce5a95052e32  sdk6.zip
24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430  sdk10.zip
SUMS
)
mkdir "$area/terms/6.0.428" "$area/terms/10.0.401"
unzip -q "$media/sdk6.zip" LICENSE.txt ThirdPartyNotices.txt -d "$area/terms/6.0.428"
unzip -q "$media/sdk10.zip" LICENSE.txt ThirdPartyNotices.txt -d "$area/terms/10.0.401"
(cd "$area/terms" && sha256sum --strict -c - <<'SUMS'
7f6839a61ce892b79c6549e2dc5a81fdbd240a0b260f8881216b45b7fda8b45d  6.0.428/LICENSE.txt
d5db0ed54363e40717ae09e746dec99ad5b09223cc1273bb870703176dd226b7  6.0.428/ThirdPartyNotices.txt
7f6839a61ce892b79c6549e2dc5a81fdbd240a0b260f8881216b45b7fda8b45d  10.0.401/LICENSE.txt
deb4427a295e1ed474b0d81c5a0d972c1b550b9a715cda939cdfa9236b1b418f  10.0.401/ThirdPartyNotices.txt
SUMS
)
```

Only for `profile=windows`, use the same shell to extract the 30
support DLLs read by the [SDK preview](../../tools/rust-qa/prototype/msi/wix_sdk_offline.py).
Leave them on the private preparation host. The Windows VM uses its
own authorized installations. Managed trials use the larger extraction
in their respective build recipes instead.

```bash
test "$profile" = windows
mkdir "$area/windows"
six=(sdk/6.0.428/{NuGet.{Common,Configuration,Credentials,Frameworks,Packaging,Packaging.Core,Protocol,Versioning},Newtonsoft.Json,System.Security.Cryptography.{Pkcs,ProtectedData}}.dll)
ten=(sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472/{NuGet.{Versioning,Packaging,Protocol,Credentials,Frameworks,Configuration,Common},System.{Memory,Runtime.CompilerServices.Unsafe,Buffers,Numerics.Vectors,Text.Encodings.Web,Text.Json,Threading.Tasks.Extensions,Collections.Immutable,Reflection.Metadata,IO.Pipelines},Newtonsoft.Json,Microsoft.Bcl.AsyncInterfaces}.dll)
unzip -q "$media/sdk6.zip" "${six[@]}" -d "$area/windows"
unzip -q "$media/sdk10.zip" "${ten[@]}" -d "$area/windows"
test "$(find "$area/windows" -type f | wc -l)" -eq 30
```

## After disconnection

Use the original verified NuGet archives. For either Linux comparison,
first extract the Linux SDK as documented for the [selected](wix-sdk-selected.md#disconnected-linux-build)
or [whole TAR](wix-sdk-offline-e2845a6c.md#repeat-the-linux-managed-comparison)
route, including its license and third-party notices. Run this check
before starting the managed compiler. The `windows` profile needs no
Linux SDK files. It covers the common packages only. Verify Windows
and Visual Studio terms separately.

```bash
set -euo pipefail
umask 077
python3 -IB "$reader/wix_reference_terms.py" "$profile" "$area"
unzip -tq "$area/reference-terms-$profile.zip"
case "$profile" in
  windows) digest=a7db1a43b643ca740672d7b1d702e8e162799ee1eb1be140ec1c2ef116debee3 ;;
  linux-sdk) digest=c78c37c2c42cb412256e622bdf1ef4025bb94a4d22edba459b8a10b8cd17847d ;;
  linux-packages) digest=256631faa9994f8d8314a4ce31ab5e2a2c8d8656006a0d5154fdda19178877e2 ;;
  *) exit 2 ;;
esac
(cd "$area" && echo "$digest  reference-terms-$profile.zip" | sha256sum --strict -c -)
```

The disconnected checks with both Python versions produced these exact
ZIPs. The count includes `comparison.json`. Preserve the original ZIP
privately. An existing output is refused.

| Profile | Files | ZIP SHA-256 |
| --- | ---: | --- |
| `windows` | 18 | `a7db1a43b643ca740672d7b1d702e8e162799ee1eb1be140ec1c2ef116debee3` |
| `linux-sdk` | 22 | `c78c37c2c42cb412256e622bdf1ef4025bb94a4d22edba459b8a10b8cd17847d` |
| `linux-packages` | 26 | `256631faa9994f8d8314a4ce31ab5e2a2c8d8656006a0d5154fdda19178877e2` |

The [private review](delayed-assessments.md#private-verification)
retains only the three `comparison.json` records for this check. With
`review735` from that procedure, compare the appropriate file using
`unzip -p "$area/reference-terms-$profile.zip" comparison.json | cmp - "$review735/$profile/comparison.json"`.
Require equality as well as the ZIP digest above.

No DLL or NuGet archive goes into the notice ZIP. All external texts
were acquired anonymously. The checks used previously authenticated
packages and the official Linux SDK. They establish neither the
recipient's access to the originals nor consent, compiler entitlement
or permission to transfer the tools. Keep the [WiX and project source
obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
and [Windows host evidence](wix-host-rights.md) separate. A build-only
reference does not by itself impose an additional MSI notice requirement.

## Regression checks

Run the synthetic checks from the checkout containing these instructions
on Linux with the tools above. The four tests substitute fixture digests
and verify extraction on both routes, including rejection of altered
media, a changed notice, missing DLLs and an occupied destination.

```bash
python3 -IB -m unittest discover -s tools/rust-qa/prototype/msi -p test_wix_windows_media.py
```
