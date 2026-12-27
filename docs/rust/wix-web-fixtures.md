# Web application samples in the historical WiX TAR

**Keep the full TAR private.** Include these findings in the review of
the [24 historical copies](wix-burn-fixtures.md). The WiX 6.0.2 archive
contains two example projects under [TestData](https://github.com/wixtoolset/wix/tree/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData).
Neither project occurs in the [selected originals](wix-sdk-selected.md).
These are source archive findings. No change to the two MSI conclusions
follows from the samples. Prefer the selected inputs for a new build.

## Microsoft terms differ by file and channel

- [jquery.validate-vsdoc.js](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/test/wix/TestData/CsprojWebApplicationNetFx/Scripts/jquery.validate-vsdoc.js#L1-L22)
  is a design-time IntelliSense file. Its header explicitly refers to
  Microsoft ASP.NET Model View Controller **3**, reserves other rights
  and calls the other notices informational. The sample references MVC
  **5.2.7** and jQuery.Validation 1.17.0. The latter NuGet archive
  reproduces all three validation scripts after line-ending conversion.
  Its NuSpec says `requireLicenseAcceptance=false`. Neither that flag
  nor the adjacent MIT notice resolves the MVC 3 grant. The
  [two MVC 3 texts](wix-mvc3.md#what-the-operator-needs-to-verify)
  describe JavaScript in the licensee's ASP.NET programs. Confirm the
  actual acquisition and authority for the later file in this archive.
  The separate `jquery-3.4.1.intellisense.js` matches the jQuery 3.4.1
  package's `Tools` entry. Do not apply the vsdoc header to it by analogy.
- Both unminified copies of Microsoft.jQuery.Unobtrusive.Validation
  match the [3.2.11 source](https://github.com/aspnet/jquery-validation-unobtrusive/blob/74e6ccc7933ac224bdbef84b8dfff6d7ec19f286/src/jquery.validate.unobtrusive.js)
  after the version substitution. The npm archive reproduces the
  minified file too. The header identifies the .NET Foundation and
  Apache 2.0. The included 575-byte license file links to the terms.
  The tag has no separate NOTICE. Preserve all credits, complete
  [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0.txt), any
  applicable notices and modification statements. The later [MIT
  change](https://github.com/aspnet/jquery-validation-unobtrusive/commit/e341d847f447d408037332b697522e20fc32a6e0)
  makes the current default branch a poor substitute for release evidence.
- The [3.2.11 NuSpec](https://api.nuget.org/v3-flatcontainer/microsoft.jquery.unobtrusive.validation/3.2.11/microsoft.jquery.unobtrusive.validation.nuspec)
  and the tagged NuSpec both require acceptance and refer to a Microsoft
  .NET Library EULA. On December 21, 2026 the URL redirected to
  [Windows web documentation](https://learn.microsoft.com/en-us/windows/web/).
  [Compare the two projects separately](wix-web-channels.md).
  Fx declares that NuGet dependency. All ten retained Core library
  files match an ASP.NET Core template. Verify the actual channel,
  dated terms and any [service obligations](wix-nuget-e2845a6c.md#service-and-package-terms).
  Neither match establishes the sample author's acquisition history.
  This check read metadata only for the Microsoft package.

## Additional notices

Keep the original files. The [source notice check](wix-reference-terms.md#source-notices-before-use)
also retains the complete Apache 2.0 text and two Bootstrap MIT licenses
for the whole-TAR control. The Core Bootstrap notice ends in 2018 on
both copyright lines. The matched [4.3.1 license](https://github.com/twbs/bootstrap/blob/v4.3.1/LICENSE)
ends in 2019. Retain the [3.4.1 license](https://github.com/twbs/bootstrap/blob/v3.4.1/LICENSE)
with the Fx files too. Respect the separate [Glyphicons conditions](https://github.com/twbs/bootstrap/blob/v3.4.1/docs/_includes/components/glyphicons.html).
Keep the Core jQuery Validation MIT license and the Castle Apache credit
in `additional-methods.js`. Check the [Modernizr 2.8.3](https://github.com/Modernizr/Modernizr/tree/d6bb30c0f12ebb3ddd01e90b0bf435e1c34e6f11)
and embedded HTML5 Shiv terms separately. The supplemental texts do
not resolve those rights, the MVC 3 question or earlier delivery.

## Repeat privately

Use Linux x64 with Python 3.12 or 3.13, Bash and GNU coreutils. After
checking acquisition rights, set `web` to a private directory holding
these originals. The two NuGet inputs here are for comparison only.
Never install the files or run package scripts. Keep them off the
recipient and product media.

| Local file | Original |
| --- | --- |
| `validation.nupkg` | [jQuery.Validation 1.17.0](https://api.nuget.org/v3-flatcontainer/jquery.validation/1.17.0/jquery.validation.1.17.0.nupkg) |
| `jquery.nupkg` | [jQuery 3.4.1](https://api.nuget.org/v3-flatcontainer/jquery/3.4.1/jquery.3.4.1.nupkg) |
| `tag.tar.gz` | [Unobtrusive Validation tag](https://codeload.github.com/aspnet/jquery-validation-unobtrusive/tar.gz/refs/tags/v3.2.11) |
| `release.tgz` | [npm 3.2.11](https://registry.npmjs.org/jquery-validation-unobtrusive/-/jquery-validation-unobtrusive-3.2.11.tgz) |
| `microsoft.nuspec` | [NuSpec 3.2.11](https://api.nuget.org/v3-flatcontainer/microsoft.jquery.unobtrusive.validation/3.2.11/microsoft.jquery.unobtrusive.validation.nuspec) |
| `bootstrap-3.4.1.tgz` | [npm 3.4.1](https://registry.npmjs.org/bootstrap/-/bootstrap-3.4.1.tgz) |
| `bootstrap-4.3.1.tgz` | [npm 4.3.1](https://registry.npmjs.org/bootstrap/-/bootstrap-4.3.1.tgz) |

Disconnect. Set `wix` to the operator's original TAR, `selected` to
`texts-originals.zip` and `notices` to the full control's
`source-notices`. Use absolute paths. Stop on a changed archive,
including a regenerated GitHub TAR, and review its member identities.

```bash
set -euo pipefail
cd "$web"
sha256sum --strict -c - <<'SUMS'
d4145b5072a9480ad03de68bb9f4256ae1da40062c5f191cb4734786cb7487e4  validation.nupkg
ad823b6f520935301e4a62edab0334d32bce93db7896afc0fe26439b0c3510ed  jquery.nupkg
73df79e68647a02d626641f33cb84c033a6cc0c958b4d999f30d6e082b16229c  tag.tar.gz
3f467de0eeb749801ab8f957ff848f860abc44df1eb8cb07ada9776f6235472c  release.tgz
c69b5bbec0fde74e8fea9eb4493aea15be47a04203cc4cf71a2eb23380eb1142  microsoft.nuspec
990c17dbc1560f3262b6a5404c6ed01ff5a58487b8f553663a284c37fb8ec5cc  bootstrap-3.4.1.tgz
b109c069bbb7cee57c3ddffb65d8481db5fe7e428b6d9b1ca502119a0429bd16  bootstrap-4.3.1.tgz
SUMS
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $wix" | sha256sum --strict -c -
echo "4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162  $selected" | sha256sum --strict -c -
python3 -IB - "$wix" "$selected" "$notices" <<'PY'
from pathlib import Path
import sys, tarfile
from zipfile import ZipFile

wix, selected, notices = map(Path, sys.argv[1:])
prefix = 'src/test/wix/TestData/CsprojWebApplicationNet'
with ZipFile(selected) as z:
    assert not any(n.startswith(prefix) for n in z.namelist())
with tarfile.open(wix) as t:
    files = {m.name.split(prefix, 1)[1]: t.extractfile(m).read()
             for m in t if m.isfile() and prefix in m.name}

def lf(raw):
    return raw.replace(b'\r\n', b'\n')

fx = 'Fx/Scripts/'
core = 'Core/wwwroot/lib/'
with ZipFile('validation.nupkg') as z:
    for suffix in ('-vsdoc.js', '.js', '.min.js'):
        name = 'jquery.validate' + suffix
        assert lf(z.read('Content/Scripts/' + name)) == files[fx + name]
    assert b'Model View Controller 3' in files[fx + 'jquery.validate-vsdoc.js']
with ZipFile('jquery.nupkg') as z:
    name = 'jquery-3.4.1.intellisense.js'
    assert lf(z.read('Tools/' + name)) == files[fx + name]
name = 'jquery.validate.unobtrusive.js'
base = core + 'jquery-validation-unobtrusive/'
with tarfile.open('tag.tar.gz') as t:
    assert t.pax_headers['comment'] == '74e6ccc7933ac224bdbef84b8dfff6d7ec19f286'
    assert not any(Path(m.name).stem.lower() == 'notice' for m in t)
    root = 'jquery-validation-unobtrusive-3.2.11/'
    src = t.extractfile(root + 'src/' + name).read()
    assert src.replace(b'@version <placeholder>', b'@version v3.2.11') == files[base + name] == files[fx + name]
    assert t.extractfile(root + 'LICENSE.txt').read() == files[base + 'LICENSE.txt']
    spec = t.extractfile(root + 'Microsoft.jQuery.Unobtrusive.Validation.nuspec').read()
    for data in (spec, Path('microsoft.nuspec').read_bytes()):
        assert b'<requireLicenseAcceptance>true' in data and b'net_library_eula_ENU.htm' in data
with tarfile.open('release.tgz') as t:
    for script in (name, 'jquery.validate.unobtrusive.min.js'):
        assert lf(t.extractfile('package/dist/' + script).read()) == files[fx + script]
for version, paths in [('3.4.1', ['css/bootstrap.css', 'css/bootstrap-theme.css', 'js/bootstrap.js',
                                   'js/bootstrap.min.js', 'fonts/glyphicons-halflings-regular.svg']),
                       ('4.3.1', ['css/bootstrap.css', 'js/bootstrap.js'])]:
    with tarfile.open('bootstrap-' + version + '.tgz') as t:
        license_text = lf(t.extractfile('package/LICENSE').read())
        assert license_text == (notices / ('bootstrap-' + version + '.txt')).read_bytes()
        for path in paths:
            dest = 'Fx/' + path.replace('css/', 'Content/').replace('js/', 'Scripts/')
            if version == '4.3.1':
                dest = core + 'bootstrap/dist/' + path
            assert lf(t.extractfile('package/dist/' + path).read()) == files[dest]
print('Web fixture comparisons passed')
PY
```

Expect nine archive and metadata checks and the final success message.
These checks do not run the web projects or establish user acceptance.
