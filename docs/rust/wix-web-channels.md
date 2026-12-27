# Microsoft validation scripts in the WiX test projects

These findings concern the [two samples in the historical WiX TAR](wix-web-fixtures.md)
and its 24 earlier copies. Neither sample is needed for the [selected
WiX build](wix-sdk-selected.md). Keep the TAR private. No web program
or JavaScript ran. The two MSI assessments are unchanged.

## Evidence for each sample

The [WiX integration test change](https://github.com/wixtoolset/wix/commit/a63024bb9c9bf431ab20b5653ae605503147aeec)
introduced both samples in December 2021.

- **Fx** declares [Microsoft.jQuery.Unobtrusive.Validation 3.2.11 for net472](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData/CsprojWebApplicationNetFx/packages.config#L12).
  The [project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData/CsprojWebApplicationNetFx/CsprojWebApplicationNetFx.csproj#L146-L169)
  includes both script forms as content and lists `packages.config`.
  Check package restore records and the terms shown to the actual
  acquirer. The declaration alone cannot prove installation or consent.
- **Core** targets [net6.0](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData/CsprojWebApplicationNetCore/CsprojWebApplicationNetCore.csproj)
  without that package reference. All ten retained files below
  `wwwroot/lib` match the same paths in the [ASP.NET Core 5.0.0
  Razor Pages template](https://github.com/dotnet/aspnetcore/tree/371a26f07b23ad77c636332c2dfc0cbd1d8137ba/src/ProjectTemplates/Web.ProjectTemplates/content/RazorPagesWeb-CSharp/wwwroot/lib)
  byte for byte. This gives a public source for the ten files.
  The template's [third-party notices](https://github.com/dotnet/aspnetcore/blob/371a26f07b23ad77c636332c2dfc0cbd1d8137ba/src/ProjectTemplates/THIRD-PARTY-NOTICES#L107-L195)
  include the three MIT texts for Bootstrap, jQuery and jQuery Validation,
  including the earlier 2018 Bootstrap years. Keep the [additional
  Bootstrap notice](wix-web-fixtures.md#additional-notices) too.
  Retain the separate Unobtrusive Validation credit and the full
  [Apache 2.0 terms](https://github.com/dotnet/aspnetcore/blob/371a26f07b23ad77c636332c2dfc0cbd1d8137ba/LICENSE.txt).
  Check the actual template source and any applicable tool terms.

The tagged [3.2.11 build](https://github.com/aspnet/jquery-validation-unobtrusive/blob/74e6ccc7933ac224bdbef84b8dfff6d7ec19f286/build.msbuild#L16-L28)
runs Gulp once, then packs for npm and NuGet. The [npm manifest](https://github.com/aspnet/jquery-validation-unobtrusive/blob/74e6ccc7933ac224bdbef84b8dfff6d7ec19f286/package.json#L21-L26)
and [NuSpec](https://github.com/aspnet/jquery-validation-unobtrusive/blob/74e6ccc7933ac224bdbef84b8dfff6d7ec19f286/Microsoft.jQuery.Unobtrusive.Validation.nuspec#L10-L26)
select the same two generated scripts. This explains why identical
bytes cannot distinguish channels. The npm archive also contains the
Core license text after line-ending conversion. The NuSpec file list
only selects scripts. This review did not download the Microsoft package.

## Terms to verify

The [npm link correction](https://github.com/aspnet/jquery-validation-unobtrusive/issues/93#issuecomment-429133865)
and the [NuGet license question](https://github.com/aspnet/jquery-validation-unobtrusive/issues/140)
address different metadata. On December 21, 2026 the npm link led to
the current branch. The 3.2.11 and 3.2.12 NuSpecs both require acceptance
and point to the retired [WebPI service](https://github.com/dotnet/core/issues/10008#issuecomment-3133274386).
A [suggested replacement](https://github.com/dotnet/core/issues/10008#issuecomment-3379244900)
is Microsoft's [.NET Library text](https://dotnet.microsoft.com/en-us/dotnet_library_license.htm).
Use it for comparison only. A [2023 quotation](https://github.com/aspnet/AspNetWebStack/issues/377#issuecomment-1382720920)
of the WebPI address already differs in the link in section 4(b).

If the applicable terms match that comparison, sections 1–3 cover
development and testing, separate third-party terms and distribution
of object code in the licensee's applications. Check the prohibition
on standalone distribution, protective downstream terms, indemnity
and its exception, trademark limits and restrictions on imposing an
excluded license. Those clauses alone cannot establish permission
to convey JavaScript source in a WiX TAR. Obtain the dated grant for
the actual channel and check any additional obligations on prior copies.

The [upstream resolution](https://github.com/dotnet/aspnetcore/issues/34785#issuecomment-1162256422)
included a [new release in July 2022](https://github.com/dotnet/aspnetcore/issues/34785#issuecomment-1190853567).
The 4.0.0 NuSpec links to MIT and sets acceptance to false. Its npm
archive contains MIT terms while both script headers still say Apache
2.0. After converting CRLF to LF and excluding only the leading version
and license headers, the 19,106 remaining bytes of the unminified script
match 3.2.11. The minified bodies differ. Keep the original notices and
version when reviewing past copies. The later metadata cannot establish
earlier NuGet rights.

## Compare the public originals

On Linux x64 use Bash, GNU coreutils and Python 3.12 or 3.13. After
verifying permitted access, run this online without the private archives.
It reads public texts and an npm archive in memory. Stop on a changed
input and review the original, particularly the mutable Microsoft page.

```bash
set -euo pipefail
python3 -IB - <<'PY'
from hashlib import sha256
from urllib.request import urlopen
import io, json, tarfile

def get(url, expected=None):
    with urlopen(url, timeout=45) as response:
        data = response.read()
    if expected:
        assert sha256(data).hexdigest() == expected, url
    return data

base = 'https://raw.githubusercontent.com/dotnet/aspnetcore/371a26f07b23ad77c636332c2dfc0cbd1d8137ba/'
get(base + 'LICENSE.txt', 'c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4')
templates = base + 'src/ProjectTemplates/'
notices = get(templates + 'THIRD-PARTY-NOTICES', '0159823cefa47a9f8d2daa3ea916355d9fec259a187f004a87f889b770ef8ccc')
root = templates + 'Web.ProjectTemplates/content/RazorPagesWeb-CSharp/'
paths = [
    'bootstrap/LICENSE', 'bootstrap/dist/css/bootstrap.css', 'bootstrap/dist/js/bootstrap.js',
    'jquery/LICENSE.txt', 'jquery/dist/jquery.js', 'jquery-validation/LICENSE.md',
    'jquery-validation/dist/additional-methods.js', 'jquery-validation/dist/jquery.validate.js',
    'jquery-validation-unobtrusive/LICENSE.txt',
    'jquery-validation-unobtrusive/jquery.validate.unobtrusive.js',
]
files = {}
for name in paths:
    path = 'wwwroot/lib/' + name
    data = get(root + path)
    if '/LICENSE' in name and 'unobtrusive' not in name:
        assert data.strip() in notices
    files[path] = sha256(data).hexdigest()
print(len(files), sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest())

nuget = 'https://api.nuget.org/v3-flatcontainer/microsoft.jquery.unobtrusive.validation/'
for version, pin in [
    ('3.2.12', '026e1b60bfedfa9577b50f072271d4a7d6fc1a040281acc674b5208c5270822f'),
    ('4.0.0', '5f61e7c4f0938f756db080db7853a12cccb416e38e9572491fd6d22bab347694'),
]:
    spec = get(nuget + version + '/microsoft.jquery.unobtrusive.validation.nuspec', pin)
    for line in spec.splitlines():
        if b'LicenseAcceptance' in line or b'licenseUrl' in line:
            print(line.decode().strip())
get('https://dotnet.microsoft.com/en-us/dotnet_library_license.htm',
    '0f69be2c8ac44c3980047664c3347ff22cba5842dc9d8b0a88a4f0914645a780')
release = get('https://registry.npmjs.org/jquery-validation-unobtrusive/-/jquery-validation-unobtrusive-4.0.0.tgz',
              '9a22556c3aa49f984a9b87f90f5f52578b8921744fcf0c26ba9a4a102882ffb1')
with tarfile.open(fileobj=io.BytesIO(release)) as t:
    assert b'The MIT License' in t.extractfile('package/LICENSE.txt').read()
    for suffix in ('.js', '.min.js'):
        raw = t.extractfile('package/dist/jquery.validate.unobtrusive' + suffix).read()
        *header, body = raw.replace(b'\r\n', b'\n').split(b'\n', 7)
        assert b'Apache License, Version 2.0' in b'\n'.join(header) and header[-1] == b' */'
        print(suffix, len(body), sha256(body).hexdigest())
PY
```

## Compare the historical copies

Disconnect. Use the absolute `web` directory and full `wix` TAR from
the [historical sample check](wix-web-fixtures.md#repeat-privately).
This block uses the 3.2.11 tag, npm release and Microsoft metadata.

```bash
set -euo pipefail
cd "$web"
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $wix" | sha256sum --strict -c -
sha256sum --strict -c - <<'SUMS'
73df79e68647a02d626641f33cb84c033a6cc0c958b4d999f30d6e082b16229c  tag.tar.gz
3f467de0eeb749801ab8f957ff848f860abc44df1eb8cb07ada9776f6235472c  release.tgz
c69b5bbec0fde74e8fea9eb4493aea15be47a04203cc4cf71a2eb23380eb1142  microsoft.nuspec
SUMS
python3 -IB - "$wix" <<'PY'
from hashlib import sha256
from pathlib import Path
import json, sys, tarfile

prefix = 'src/test/wix/TestData/CsprojWebApplicationNet'
with tarfile.open(sys.argv[1]) as t:
    samples = {m.name.split(prefix, 1)[1]: t.extractfile(m).read()
               for m in t if m.isfile() and prefix in m.name}
package = b'Microsoft.jQuery.Unobtrusive.Validation'
assert package + b'" version="3.2.11" targetFramework="net472"' in samples['Fx/packages.config']
fx = samples['Fx/CsprojWebApplicationNetFx.csproj']
assert b'<None Include="packages.config"' in fx
assert package not in samples['Core/CsprojWebApplicationNetCore.csproj']
files = {k.removeprefix('Core/'): sha256(v).hexdigest()
         for k, v in samples.items() if k.startswith('Core/wwwroot/lib/')}
print(len(files), sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest())

core = 'Core/wwwroot/lib/jquery-validation-unobtrusive/'
with tarfile.open('tag.tar.gz') as tag, tarfile.open('release.tgz') as npm:
    root = 'jquery-validation-unobtrusive-3.2.11/'
    build = tag.extractfile(root + 'build.msbuild').read()
    assert build.index(b'bin\\gulp') < build.index(b'npm pack') < build.index(b'nuget pack')
    spec = tag.extractfile(root + package.decode() + '.nuspec').read()
    for data in (spec, Path('microsoft.nuspec').read_bytes()):
        assert b'<requireLicenseAcceptance>true' in data and b'net_library_eula_ENU.htm' in data
    manifest = json.load(tag.extractfile(root + 'package.json'))
    assert manifest == json.load(npm.extractfile('package/package.json'))
    assert manifest['license'] == 'https://aka.ms/jqueryunobtrusivelicense'
    assert npm.extractfile('package/LICENSE.txt').read().replace(b'\r\n', b'\n') == samples[core + 'LICENSE.txt']
    for suffix in ('.js', '.min.js'):
        name = 'jquery.validate.unobtrusive' + suffix
        assert 'dist/' + name in manifest['files']
        assert b'<file src="dist\\' + name.encode() + b'" target="Content\\Scripts"' in spec
        assert b'<Content Include="Scripts\\' + name.encode() + b'"' in fx
        text = npm.extractfile('package/dist/' + name).read().replace(b'\r\n', b'\n')
        assert text == samples['Fx/Scripts/' + name]
        if suffix == '.js':
            src = tag.extractfile(root + 'src/' + name).read()
            assert src.replace(b'@version <placeholder>', b'@version v3.2.11') == text == samples[core + name]
        *header, body = text.split(b'\n', 4)
        assert header[-1] == b'// @version v3.2.11'
        print(suffix, len(body), sha256(body).hexdigest())
PY
```

Both file inventories must report ten entries and SHA-256
`3be9dc50e04ace01c96fbd572ab733e0b894ab32d94b2b68606fcbb238871c5f`.
Each hashes the compact sorted JSON map from exact relative paths to
file SHA-256 values. Expect the two NuSpec settings described above
in version order, four successful historical digest checks and the
following SHA-256 values for the script bodies.

| Body | Bytes | SHA-256 |
| --- | ---: | --- |
| Unminified, both versions | 19,106 | `febb200ff21296b21b8eebd275facbc14ef8b31cd02c4aeac301ff44b32da839` |
| Minified, 3.2.11 | 5,607 | `29e87ecf7a0dadfa0a866bd400e9de1a04ac75a1b60b858509492a8c8fe0df94` |
| Minified, 4.0.0 | 5,545 | `7384e7c1aaeef006e5525f2cb0cf9b07c9390c8d0b83152b799b11a012c404c3` |
