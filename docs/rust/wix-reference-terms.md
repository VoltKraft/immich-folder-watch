# Microsoft reference notices for the private WiX comparison

Keep these documents with the recipient's private build materials.
The [reader](../../tools/rust-qa/prototype/msi/wix_reference_terms.py)
checks reference inputs for the [two SDK routes](recipient-sdk-e2845a6c.md#choose-the-actual-source-route).
It makes a separate ZIP of text files and a comparison record. It does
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
before any acquisition. Use Bash, curl, GNU coreutils and Python 3.12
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
`c45fe3f85ac97a477eb1fc73762ea007d294a8c9`. Keep this copy separate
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
92a7aaef62faf6fd23fa85aca3202ec80462093f4e6ea62c6581776a45ebb79f  wix_reference_terms.py
SUMS
)
printf '%s\n' "$reader"
````

Expect five tests and both hashes to match. Obtain the following
original texts in a new `terms` directory alongside `inputs`.
If already held, copy the corresponding originals with these names.
The offline reader checks the actual contents in both cases.

```bash
set -euo pipefail
umask 077
mkdir "$area/terms"
raw=https://raw.githubusercontent.com
get_reference_text() {
  curl --disable --fail --silent --show-error --proto '=https' "$raw/$1" --output "$area/terms/$2"
}
get_reference_text Microsoft/dotnet/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/LICENSE framework-MIT.txt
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
