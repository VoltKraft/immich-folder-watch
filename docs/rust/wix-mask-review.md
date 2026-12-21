# WiX access mask and Windows SDK references

**Private source comparison.** Five more files or regions in both
[original selections](wix-selected-texts.md) reference Windows headers.
The [reader](../../tools/rust-qa/prototype/msi/wix_mask_review.py) at
`d680cefcdef3d6d8c828132ce53cb406c12cedfe` compares the following
37 rows. Its Microsoft reference is the same [Win32 metadata
revision](https://github.com/microsoft/win32metadata/tree/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5/generation/WinSDK/RecompiledIdlHeaders)
used for the [earlier two edits](wix-header-comments.md).

| WiX 6.0.2 source | WiX lines | Header comparison |
| --- | --- | --- |
| PatchInterop.cs | 18 | FACILITY_WIN32 uses the value in winerror.h line 66 |
| LockPermissionsSymbol.cs | 55–58, 65–69, 78–86, 99–107, 109–110 | 28 name and value matches in winnt.h. Line 105 describes a bit in a combined mask |
| dpiutil.h | 11, 14 | Both values match WinUser.h. USER_DEFAULT_SCREEN_DPI is an identical definition |
| path2utl.cpp | 35 | The fallback definition uses the value of an enum member in PathCch.h |
| thmutil.cpp | 27, 31, 35, 39 | All four values match CommCtrl.h. BS_COMMANDLINK and LWS_NOPREFIX are identical definitions |

Three lines matched byte for byte excluding line endings. For 33 others
the identifier and whitespace-separated value tokens matched after
removing the declaration or comment prefix, assignment and statement
terminator where applicable. No expression evaluation or fuzzy matching
was used. These counts refer to rows, including repeated identifiers.
The [metadata disclaimer](https://github.com/microsoft/win32metadata/blob/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5/LICENSE#L1-L4)
preserves the original header terms. An API value match alone establishes
neither protected expression nor a grant to distribute the surrounding
source. Review the retained fallback definitions separately. The
[MinGW helper](../../tools/rust-qa/prototype/msi/wix_mingw.py) selects
path2utl.cpp and dpiutil.h and omits thmutil.cpp. The original source
selection still contains all three.

## Diagram and source delivery

[LockPermissionsSymbol.cs lines 35–48](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/Symbols/LockPermissionsSymbol.cs#L35-L48)
explicitly attribute an ASCII diagram to the [Windows Server 2003 access
mask description](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2003/cc783530(v=ws.10)#access-masks).
The page labels an image with that title. This is a distinct question
from the header constants. The reference alone supplies no permission
to reproduce the illustration. We did not compare its pixels or establish
the terms of a historical copy.

The [Microsoft Learn document terms](https://learn.microsoft.com/en-us/legal/termsofuse#notice-specific-to-documents-available-on-this-website)
reviewed on December 21 (page dated May 12, 2025) give priority to
separate explicit terms. The default permission limits use and requires
notices, disallows modification and network posting and requires express
permission for graphics. Do not rely on this default for a modified
diagram in a downloadable source ZIP. Establish the applicable terms
and rights for this material or use an independently qualified omission.
This conclusion concerns reliance on that permission. It does not
establish the origin or copyright status of any individual API value.

In the initial standalone Linux trial omit the diagram and key at lines
38–48 and all 29 table rows above. Keep the source URL, heading,
header references, other attribution, XML delimiters, line endings
and all code. The earlier PatchInterop.cs edit is also active.
Both Python versions reproduced the [managed control](wix-header-comments.md#repeat-on-linux),
including 25 unchanged assemblies, 396 verified DTF messages and
33 common CLI files. This trial used the restored resource. Compiler
warnings remained. No source ZIP, product, hosted build or historical
record changed in that trial.

The subsequent [edited archive](wix-edited-texts.md) at `9d516c65`
integrates this omission alongside both earlier edits. It keeps all
eight other reviewed rows, including the three identical definitions.
Review their scope, the remaining declarations and all earlier copies
separately. Its [Windows diagnostic](wix-sdk-notices.md#hosted-comment-comparison)
recreates the historical message resource. The independent recipient
comparison and actual source delivery remain open.

## Repeat privately

Use Linux x64, Python 3.12 or 3.13, Bash, GNU coreutils, curl and
the verified LF checkout above. Set `archives` to the directory holding
`texts-originals.zip` and `cli-originals.zip` from the
[original Git acquisition](wix-selected-texts.md#acquire-selected-originals-directly-from-git).
For an authorized comparison, obtain the five reference files and the
disclaimer separately. Keep these outside all build and recipient inputs.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
headers=$(mktemp -d)
base=https://raw.githubusercontent.com/microsoft/win32metadata/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5
curl -qfsS --proto '=https' "$base/LICENSE" -o "$headers/LICENSE"
for name in shared/winerror.h um/winnt.h um/WinUser.h um/PathCch.h um/CommCtrl.h; do
  curl -qfsS --proto '=https' "$base/generation/WinSDK/RecompiledIdlHeaders/$name" -o "$headers/${name##*/}"
done
python3 -IB -m unittest discover -s "$m" -p test_wix_mask_review.py
python3 -IB "$m/wix_mask_review.py" compare "$archives" "$headers" > "$headers/constants.json"
echo "acfbd83f58c1b6df2741d531d9c78b5d8ab9d9ae944dd3ca8db1d0155c83e397  $headers/constants.json" | sha256sum --strict -c -
```

Expect three tests and the report digest above. For the separate build
stage the two scripts before disconnecting. Set `readers` to the absolute
MSI script directory at the verified revision. Prepare a fresh copy of
the [controlled DTF comparison](wix-dtf-history.md#prepare-the-controlled-comparison)
through the Linux patch and environment exports. From the same offline
stage run the following. The reference headers are unnecessary here.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
(cd "$readers" && sha256sum --strict -c -) <<'SUMS'
e2fdb80476d405d152d9c2e82e2c27adb710ef9ff31dd36dbc92cf2cc5ca9151  wix_header_trial.py
fa2b29ce904b8f0989d1a6aa1c60b4d9656f14bec75e03d44f4f970128688cfa  wix_mask_review.py
SUMS
cp "$readers"/{wix_header_trial,wix_mask_review}.py "project/$m/"
python3 -IB "project/$m/wix_mask_review.py" build managed.zip inputs windows linux Errors.txt > mask.json 2> mask.log
echo 'e44879d2e5f071c66aed132aff3fd7bdf9c286869d3080a3497514aa3026816e  mask.json' | sha256sum --strict -c -
```

Native Windows compilation, binding and recipient use of this additional
change have **not run**. Preserve actual modifications and notices for
any authorized transfer under the [separate source obligations](wix-operator-e2845a6c.md#two-different-source-obligations).

## Regenerate the remaining definitions

The [generator](../../tools/rust-qa/prototype/msi/wix_sdk_bindings.py)
obtains all eight names and values from Microsoft's published
[windows-sys 0.61.2](https://github.com/microsoft/windows-rs/tree/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/sys/src/Windows/Win32)
under the [reviewed MIT option](cargo-license-decisions.md#fifth-review-of-13-archives).
Authenticate the entire crate before reading the four Rust modules.
The generator checks for a single decimal literal at each identifier,
then emits the WiX compatibility declarations with the required types.
It reads no Microsoft SDK header. Keep the upstream WiX credits, original
header references and MS-RL. Retain the exact 1,141-byte Microsoft
permission text alongside the changes and for any applicable copies.
This use of the Rust bindings does not resolve prior transfers of SDK
header text or license any other Microsoft tool, binary or resource.

| Module under Win32 | Rust line | Input | WiX use |
| --- | ---: | --- | --- |
| System/Diagnostics/Debug | 1713 | FACILITY_WIN32 | Keep the unsigned 16-bit field in PatchInterop.cs metadata |
| UI/WindowsAndMessaging | 3506, 3656 | USER_DEFAULT_SCREEN_DPI, WM_DPICHANGED | Preserve the dpiutil.h fallbacks for both DUtil and Burn |
| UI/Shell | 4532 | PATHCCH_ALLOW_LONG_PATHS | Retain the path2utl.cpp guard. A preprocessor test cannot detect an enum member |
| UI/Controls | 349, 350, 426, 2929 | BCM_SETNOTE, BCM_SETSHIELD, BS_COMMANDLINK, LWS_NOPREFIX | Keep the four thmutil.cpp guards and the long integer type for the button style |

The reference header gates WM_DPICHANGED on WINVER at least 0x0601.
Keep the existing 0x0600 compilation target. A matching SDK on one
machine does not justify removing fallback behavior on another. Verify
the edited inputs before compiling and compare actual object pairs
and final images in the [diagnostic](wix-sdk-notices.md#hosted-comment-comparison).
