# Microsoft MVC 3 terms in the WiX web sample

**The two Microsoft texts have been located. Authority to convey the
later design-time file in a WiX source archive remains unverified.**
This concerns the [historical TAR copies](wix-web-fixtures.md). The
selected Git originals omit the entire Fx sample. No change to the
two installer assessments follows from this comparison.

## What the operator needs to verify

The [original MVC 3 installer](https://download.microsoft.com/download/3/4/A/34A8A203-BD4B-44A2-AF8B-CA2CFCB311CC/AspNetMVC3Setup.exe)
and [Tools Update](https://www.microsoft.com/en-us/download/details.aspx?id=1491)
both contain an English `1033/eula.rtf`. Read the MVC 3 section in each
multi-product text and retain the applicable version privately. On
December 21, 2026 the following points agreed.

- Section 1 permits modifying, copying, distributing or deploying
  included JavaScript files “as part of your ASP.NET programs”.
  Determine which version and actual grant cover the later file,
  whose ASP.NET program was supplied, and how the use fits that grant.
  Presence inside a sample in a third-party source archive does not
  establish those conditions.
- Section 2(a) separately addresses `System.Web.Mvc.dll` object code
  and its distribution requirements. That provision cannot supply
  permission for a standalone design-time script. Section 3 describes
  third-party notices for code licensed by Microsoft as informational.
- Section 4 reserves other rights, restricts publication for copying
  and transfer to others, and recognizes applicable law. Section 5
  permits one backup for reinstallation. Keep both original installers,
  their payloads and the QA copies private. For prior access, establish
  the actual parties, channel, versions, dates, terms and notices
  supplied. Record any separate grant or necessary remedy with the
  [operator evidence](candidate-access-e2845a6c.md#private-operator-worksheet).

## Which code matches

The [WiX sample project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData/CsprojWebApplicationNetFx/CsprojWebApplicationNetFx.csproj#L138-L147)
marks `jquery.validate-vsdoc.js` as `None`. Its bundle configuration
uses a wildcard. No ASP.NET program was built or executed. The source
TAR contains the file regardless of runtime inclusion.

| Original | Comment version | Removed XML comment lines | Compared body bytes |
| --- | --- | ---: | ---: |
| MVC 3 Visual Studio application template | 1.7 | 115 | 36,718 |
| Tools Update jQuery.Validation 1.8.0 | 1.8 | 115 | 37,082 |
| WiX Fx sample from jQuery.Validation 1.17.0 | 1.17.0 | 107 | 37,082 |

All three carry the same six-line Microsoft notice. Starting at
`(function`, after CRLF normalization and omission of `///` lines,
the latter two bodies matched exactly. The original template differed.
This explains why the earlier terms matter. The complete scripts have
different hashes, credits and documentation. Keep the original notices,
including Jörn Zaefferer's credits. The [upstream 1.8.0 source](https://github.com/jquery-validation/jquery-validation/blob/5ad20a9b07832ac58cdc974f6f2293f40a6b532a/jquery.validate.js)
identifies MIT/GPL options for its own code. Verify rights to the
Microsoft-specific additions separately. This comparison does not
identify the actual channel used for any historical copy.

## Repeat without running the installers

After verifying authority, use the original media above and the
[Tools Update installer](https://download.microsoft.com/download/f/3/1/f31ef055-3c46-4e35-ab7b-3261a303a3b6/AspNetMVC3ToolsUpdateSetup.exe).
Set `original` and `update` to their absolute paths. Set `wix` to the
operator's full WiX TAR and `selected` to `texts-originals.zip`.
Disconnect. Use Linux x64 with Bash, GNU coreutils, 7-Zip 25.01 with
MSI support, Info-ZIP and Python 3.12 or 3.13. No Windows runtime,
administrative privileges, installation or license prompt is needed.

```bash
set -euo pipefail
umask 077
echo "c9cf83d03d596d096cd1246e63fbf0fd8037d0272e3db48d3232b8d6f0336c9c  $original" | sha256sum --strict -c -
echo "94639ec5b464d47c16953a8caf53ad00fb48918b15e4af578e8118ce626be731  $update" | sha256sum --strict -c -
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $wix" | sha256sum --strict -c -
echo "4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162  $selected" | sha256sum --strict -c -
review=$(mktemp -d)
cd "$review"
for version in original update; do
  7z x -so "${!version}" 1033/eula.rtf > "$version.rtf"
  7z x -so "${!version}" aspnetmvc3vs2010tools.msi > "$version.msi"
done
sha256sum --strict -c - <<'SUMS'
2bed81707231941ea6d2da9e4beb5307b4107828536984d2593807e4be4fac1c  original.rtf
ebde7fe4c3abf1cf433c57ea0ef8c120ac0c44df4066f82b6da3685e5660805b  update.rtf
b56bbb96ddbc8dadbccc0248d26851c9b59984f0889e34c5ac1e7090792a0c70  original.msi
9e03ebfad113283a9807d07d3325b2bd54667820994b9502b6953f268a166578  update.msi
SUMS
7z x -so "$review/original.msi" VisualStudio_MvcWebApplicationProjectTemplatev3.0.cshtml.zip > original.zip
7z x -so "$review/update.msi" jQuery.Validation.1.8.0.nupkg > update.zip
sha256sum --strict -c - <<'SUMS'
b9f463d1439f0ef05539e0204c242fb5b6aed8d3d550479a779646123eec4b50  original.zip
eaf602fbb0cc35fe5ef78a201ce943a9841bd6be89680048fb92b40c81ab9420  update.zip
SUMS
unzip -p original.zip Scripts/jquery.validate-vsdoc.js > original.js
unzip -p update.zip Content/Scripts/jquery.validate-vsdoc.js > update.js
sha256sum --strict -c - <<'SUMS'
8aec159b7bfe44793f3d670841fb79b26f7146bef2c4400ead6b813b679fb319  original.js
49954882cbff63dcc42a9543eac17aae2fe20816ce928d0e762aa535683dc9c7  update.js
SUMS
python3 -IB - "$review" "$wix" "$selected" <<'PY'
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import sys,tarfile
root, wix, selected = map(Path, sys.argv[1:])
prefix = 'src/test/wix/TestData/CsprojWebApplicationNetFx/'
with ZipFile(selected) as z:
    assert not any(n.startswith(prefix) for n in z.namelist())
with tarfile.open(wix) as t:
    files = {m.name.split(prefix)[1]: t.extractfile(m).read() for m in t if m.isfile() and prefix in m.name}
js = files['Scripts/jquery.validate-vsdoc.js']
assert sha256(js).hexdigest() == 'b630522418d9c7b7c209eb747703df3bfb92c3385da9d1d574636ed8c053c629'
assert b'<None Include="Scripts\\jquery.validate-vsdoc.js"' in files['CsprojWebApplicationNetFx.csproj']
assert b'jquery.validate*' in files['App_Start/BundleConfig.cs']
def compare(raw):
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    note = '\n'.join(text.splitlines()[10:16]).encode()
    assert sha256(note).hexdigest() == '84b879c29ef076e3398df001fbe856fdd4b10e5b762332bbf77b53cf0ca2bcbf'
    lines = text[text.index('(function'):].splitlines(keepends=True)
    body = ''.join(line for line in lines if not line.lstrip().startswith('///')).encode()
    print(text.splitlines()[6], len(lines) - len(body.splitlines()), len(body), sha256(body).hexdigest())
    return body
for version in ('original', 'update'):
    text = (root / (version + '.rtf')).read_bytes()
    assert b'distribute or deploy any .js files contained in the software as part of your ASP.NET programs' in text
    assert b'transfer the software or this agreement to any third party' in text
first = compare((root / 'original.js').read_bytes())
second = compare((root / 'update.js').read_bytes())
assert first != second == compare(js)
assert sha256(second).hexdigest() == 'd50396101f5931b2f421dbe831755544eb9bec3181c15ebc93f08ddeb65df67d'
PY
```

Expect twelve successful digest checks and the three rows above.
The comparison reads text and archives only. Retain the observations
privately. No acceptance, account entitlement or earlier delivery was
tested.
