# Historical WiX Util build environment

**Start the operator's search with Windows Server 2022 image
`20250825.1.0`, Visual Studio Enterprise 2022 17.14.13 and the
Windows SDK package ending in 4654.** This is a reconstruction from
public records. The actual job, compiler installation, linked files,
account agreement and redistribution authority remain unconfirmed.
This review concerns the [historical Util copies](wix-operator-e2845a6c.md#historical-util-copies)
and leaves the [e2845a6c build records](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
separate.

## What the public records establish

The [annotated tag](https://api.github.com/repos/wixtoolset/wix/git/tags/514f6947b339fa6f97e62044367ca5fa37d489d6)
identifies commit `b3f340393117094a75ea8ced77f2357e4aa095e7` at
2025-08-28 21:34:17 UTC. The [release metadata](https://api.github.com/repos/wixtoolset/wix/releases/tags/v6.0.2)
identifies asset `287286457`, `artifacts.zip`, created at 22:28:31 UTC
and published with the release at 22:46:56 UTC. Its reported digest
matches the [historical PDB reader](../../tools/rust-qa/prototype/msi/linked_inputs.py).
These timestamps leave the build start and host unverified.

- The [tag workflow](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/.github/workflows/build.yml#L21-L40)
  specifies `windows-2022` and marks version tags in `wixtoolset` as
  official signed builds. The Visual Studio configuration step is
  commented out. The [build step and artifact rules](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/.github/workflows/build.yml#L66-L108)
  call `build_official.cmd`. For signed builds they skip uploading the
  separate build logs. Public runs and check runs for this commit
  both returned zero entries on December 21, 2026. Preserve any
  non-sensitive original host and link receipts privately.
- The [Release wrapper](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/build_official.cmd#L4)
  enters [the common build](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/build_all.cmd#L6-L94).
  A preset `VCToolsVersion` or `WixSkipVsDevCmd` can bypass Visual
  Studio discovery. Otherwise `vswhere` selects a 17.x installation.
  [Native project defaults](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/Directory.Build.props#L26-L28)
  choose `v143` for static libraries and when the toolset is unspecified.
  The [VC properties](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/Directory.vcxproj.props#L13-L111)
  default the SDK to `10.0` and define `_CRT_STDIO_LEGACY_WIDE_SPECIFIERS`.
  Native Release uses `MultiThreaded` (`/MT`). The CLR override selects
  `MultiThreadedDll`. The Util action and both helper library projects
  contain no CLR override.

GitHub merged the [image update](https://github.com/actions/runner-images/pull/12895)
at 13:28:55 UTC, eight hours before the tag. The [contemporary deployment guide](https://github.com/actions/runner-images/blob/67266d9696059371d8803e3e26399549f41471fb/README.md#L180-L182)
says the main documentation updates after deployment and directs
readers to the job setup log for the actual image. Both manifests list
the x86/x64 and ARM64 C++ tools and the `10.0.26100.0` SDK directory.

| Public image inventory | Visual Studio Enterprise | Windows Software Development Kit package |
| --- | --- | --- |
| [20250825.1.0](https://github.com/actions/runner-images/blob/67266d9696059371d8803e3e26399549f41471fb/images/windows/Windows2022-Readme.md#L225-L484) | 17.14.36414.22 (17.14.13) | 10.1.26100.4654 |
| [Previous 20250817.1.0](https://github.com/actions/runner-images/blob/48f22b16b66b72fb02c67743498cab71bba4601a/images/windows/Windows2022-Readme.md#L226-L485) | 17.14.36408.4 (17.14.12) | 10.1.26100.4188 |

Microsoft's [Visual Studio history](https://learn.microsoft.com/en-us/visualstudio/releases/2022/release-history)
dates those VS builds to August 19 and 12. The [SDK release notes](https://learn.microsoft.com/en-us/windows/apps/windows-sdk/release-notes#build-100261004654)
list `10.0.26100.4654` in July and [`10.0.26100.4188`](https://learn.microsoft.com/en-us/windows/apps/windows-sdk/release-notes#build-100261004188)
in May. Preserve the package, API build and SDK directory labels
separately. Both image inventories report installed VC runtimes
`14.44.35211`. The [action symbol evidence](../../tools/rust-qa/prototype/msi/linked-inputs.md#remaining-review)
identifies **toolset** `14.44.35207`. Those labels describe different
components.

## What to check with the operator

1. Match the actual user, agreement and VM allocation against the
   [Actions supplement effective April 1, 2025](https://github.com/github/site-policy/blob/04834c006ec3b777927f3a95317bcad847f4bccb/Policies/github-terms/github-terms-for-additional-products-and-features.md#L17-L47).
   The development and testing limit and one-licensed-user condition
   already appear there. The authorized developer language covers
   Apple software. For a route based on the [Enterprise 2022 full-use terms](https://visualstudio.microsoft.com/license-terms/vs2022-ga-proenterprise/),
   check assignment, qualifying build devices, whose Azure hosting or
   dedicated use was covered, application development with the software
   and permitted build activities.
2. Recover both targets' actual library paths and hashes. For x64,
   prioritize `output.obj` at offset 188916. The [UCRT comparison](../../tools/rust-qa/prototype/msi/inventory.md#compare-the-x64-ucrt-and-count-outstanding-data)
   found differing procedure lengths, header hashes and compiler
   backends. The same SDK directory can occur across servicing updates.
   The [SDK static list](https://learn.microsoft.com/en-us/legal/windows-sdk/redist#static-lib-files)
   addresses unmodified libraries under named released SDK paths,
   including `ucrt` and `um` for these targets. Verify conditions on
   the linked result. Check the original location of
   `legacy_stdio_wide_specifiers.lib` separately.
3. For `libcmt.lib` and `libvcruntime.lib` verify the vendor's
   contemporaneous VC grant and authority for downstream MSI embedding.
   The [historical REDIST list](#the-redist-list-around-august-28)
   leaves the static VC inputs unresolved. Apply
   the [separate requirements](microsoft-operator-e2845a6c.md#which-conditions-to-verify)
   and the [WiX source checks](wix-util-sources-e2845a6c.md#match-the-historical-copies).
   Keep both action DLLs at `NOASSERTION`.

## The REDIST list around August 28

Two archived copies of Microsoft's English Visual Studio 2022 page
bracket the build. The [August 8 capture](https://web.archive.org/web/20250808184543id_/https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
and [September 9 capture](https://web.archive.org/web/20250909152138id_/https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
both identify Microsoft revision `e29d794618c1286ec6fe7f92da2b5655d605eb0f`,
dated January 22 and updated February 26, 2025. Both payloads matched
the [archive's index](https://web.archive.org/cdx/search/cdx?url=learn.microsoft.com%2Fen-us%2Fvisualstudio%2Freleases%2F2022%2Fredistribution&from=2025&to=2025&filter=statuscode:200&output=json).
Their 2,399-byte **Visual C++ Runtime Files** sections are identical,
including the heading. The same bytes appeared on the [later Microsoft page](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution#visual-c-runtime-files)
dated November 11, 2025.

Under the product license the section permits five named VC143
merge modules unmodified in an installation package, unmodified
files under `VC\Redist` with debug exclusions and, separately,
`mfcmifc80.dll` under `VC\Tools` for application-local or GAC
deployment. That last item does not extend to every file under
`VC\Tools`. Neither archived page names `libcmt.lib`,
`libvcruntime.lib`, `legacy_stdio_wide_specifiers.lib` or
`libucrt.lib`. The SDK has its own list. These archived observations
narrow the text in use around the build date. They cannot establish
the exact version incorporated into a particular contract, a separate
grant or permission for the vendor's downstream distributors.

To repeat, use the same tools as below. Keep the two historical pages
separate from the live page. A changed live section needs fresh review.

```bash
set -euo pipefail
umask 077
pages=$(mktemp -d)
url=https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution
for t in 20250808184543 20250909152138; do
  curl -fsSL "https://web.archive.org/web/${t}id_/$url" -o "$pages/$t.html"
done
curl -fsSL "$url" -o "$pages/current.html"
(cd "$pages" && sha256sum --strict -c -) <<'SUMS'
285c9de6b41193b6603be6f83560181dbc864027a69af4dc0f5a953bbadcdbd0  20250808184543.html
772421df28992254a82802c8bdbf6c487f96a2a41527d0e0eac9e9d510ee1d76  20250909152138.html
SUMS
python3 -IB - "$pages" <<'PY'
import hashlib, sys
from pathlib import Path
for page in sorted(Path(sys.argv[1]).glob('*.html')):
    raw = page.read_bytes()
    if page.name != 'current.html':
        assert b'/commit/e29d794618c1286ec6fe7f92da2b5655d605eb0f?' in raw
        for lib in (b'libcmt', b'libvcruntime', b'legacy_stdio_wide_specifiers', b'libucrt'):
            assert lib + b'.lib' not in raw.lower()
    start = raw.index(b'<h3 id="visual-c-runtime-files">')
    block = raw[start:raw.index(b'<h3 id="universal-windows-apps', start)]
    assert hashlib.sha256(block).hexdigest() == '40cc39421c1ea0a17c0e725ba2555fcb3c1601b1adc71bb778b355bf2b40d7b4'
    print(page.name, len(block))
PY
```

## The Windows SDK list around the same build

The [July 25, 2024 capture](https://web.archive.org/web/20240725124243id_/https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
and [December 18, 2025 capture](https://web.archive.org/web/20251218040837id_/https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
of the English SDK list identify different Microsoft revisions.
The later capture reports an October 30, 2024 update. Both and the
[live list](https://learn.microsoft.com/en-us/legal/windows-sdk/redist#static-lib-files)
have byte-identical **Static LIB files** sections. This brackets
August 28, 2025 with a wider gap than the Visual Studio comparison.
There is no observation of the exact agreement accepted on that date.

Subject to the applicable software terms, the text allows distribution
of unmodified `.lib` files built into the program from the following
locations in publicly released SDKs. For each of `um` and `ucrt`
under `Program Files\Windows Kits\10\Lib\<version>`, it lists `x86`,
`x64`, `arm` and `arm64`. To apply this to `libucrt.lib`, match
the actual library and path to the released kit for each target,
then verify the [SDK distribution conditions](wix-microsoft.md).
This paragraph supplies no general grant for VC toolset libraries
or for giving a recipient a loose library to rebuild with.

A [June 2025 xwin inventory](https://github.com/Jake-Shadle/xwin/blob/e9de46c9880cb5a90b7a05971ca0352f5c52be9d/tests/snapshots/deterministic__verify_deterministic.snap#L456-L463)
groups `legacy_stdio_wide_specifiers.lib` with `libcmt.lib` and
`libvcruntime.lib` under `crt/lib/x86_64`. It puts [`libucrt.lib`](https://github.com/Jake-Shadle/xwin/blob/e9de46c9880cb5a90b7a05971ca0352f5c52be9d/tests/snapshots/deterministic__verify_deterministic.snap#L7390)
under `sdk/lib/ucrt/x86_64`. The [test](https://github.com/Jake-Shadle/xwin/blob/e9de46c9880cb5a90b7a05971ca0352f5c52be9d/tests/deterministic.rs#L16-L52)
uses a [VS 2019 16.11.7 manifest](https://github.com/Jake-Shadle/xwin/blob/e9de46c9880cb5a90b7a05971ca0352f5c52be9d/tests/deterministic_manifest.json)
and rearranges paths. Start the legacy library search in VC.
Its original v143 path and ARM64 provenance remain unverified.

Repeat the SDK check with the same prerequisites. Decode any retained
gzip layer before comparing the archived pages.

```bash
set -euo pipefail
umask 077
pages=$(mktemp -d)
url=https://learn.microsoft.com/en-us/legal/windows-sdk/redist
for t in 20240725124243 20251218040837; do
  curl -fsSL "https://web.archive.org/web/${t}id_/$url" -o "$pages/$t.html"
done
curl -fsSL "$url" -o "$pages/current.html"
python3 -IB - "$pages" <<'PY'
import gzip, hashlib, sys
from pathlib import Path
for name, digest in (
    ('20240725124243', '61ced2bc460c7124aaefd41435ca2e68f9b66f2f25b8eeeef386e6a2ff06e873'),
    ('20251218040837', '367324f22d30aaa44fb4ba25d496549446025c676ec5d32c11f8f71aa2c8b722'),
    ('current', None),
):
    raw = (Path(sys.argv[1]) / (name + '.html')).read_bytes()
    if raw.startswith(b'\x1f\x8b'):
        raw = gzip.decompress(raw)
    if digest:
        assert hashlib.sha256(raw).hexdigest() == digest
    start = raw.index(b'<h3 id="static-lib-files">')
    block = raw[start:raw.index(b'<h3', start + 1)]
    assert hashlib.sha256(block).hexdigest() == '7e283eefaa095feb9e10c7f5435e1b5778afda3be751c4460f0efb923a737493'
    print(name, len(block))
PY
```

## Repeat the metadata comparison

Use Bash, curl, GNU coreutils and Python 3.11+ at the observer root.
Only public JSON and Markdown are retrieved. No release asset, vendor
binary or build log is downloaded. Keep the records outside Git.

```bash
set -euo pipefail
umask 077
d=$(mktemp -d)
api=https://api.github.com/repos
raw=https://raw.githubusercontent.com
w=$api/wixtoolset/wix
r=$api/actions/runner-images
tag=514f6947b339fa6f97e62044367ca5fa37d489d6
old=48f22b16b66b72fb02c67743498cab71bba4601a
image=67266d9696059371d8803e3e26399549f41471fb
policy=04834c006ec3b777927f3a95317bcad847f4bccb
curl -fsSL "$w/git/ref/tags/v6.0.2" -o "$d/tag.json"
curl -fsSL "$w/git/tags/$tag" -o "$d/tag-ref.json"
curl -fsSL "$w/releases/tags/v6.0.2" -o "$d/release.json"
curl -fsSL "$r/pulls/12895" -o "$d/update.json"
for rev in "$old" "$image"; do
  curl -fsSL "$raw/actions/runner-images/$rev/images/windows/Windows2022-Readme.md" -o "$d/$rev.md"
done
curl -fsSL "$raw/github/site-policy/$policy/Policies/github-terms/github-terms-for-additional-products-and-features.md" -o "$d/2025.md"
(cd "$d" && sha256sum --strict -c -) <<'SUMS'
713b6a598c4ba4f3b4d8b71bdf8c3d8727092d752c7a445d57cb81d26efd055a  48f22b16b66b72fb02c67743498cab71bba4601a.md
8aa4da3d13dc071311d2b2aeda71b1233ba53fdf98cd9392797fddafc6f80cc4  67266d9696059371d8803e3e26399549f41471fb.md
f9fa54ec07f8e537fb1fc2aa15143c8acd37752e321f55d3094ae57f5ad3f17e  2025.md
SUMS
python3 -IB - "$d" "$tag" "$image" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/prototype/msi')
from linked_inputs import ARTIFACTS, WIX_REVISION
d, tag, image = sys.argv[1:]
def load(name):
    return json.loads((Path(d) / (name + '.json')).read_bytes())
ref, obj, release, update = map(load, ['tag', 'tag-ref', 'release', 'update'])
assert ref['ref'] == 'refs/tags/v6.0.2' and ref['object']['sha'] == obj['sha'] == tag
assert obj['tag'] == release['tag_name'] == 'v6.0.2' and obj['object']['sha'] == WIX_REVISION
asset, = (a for a in release['assets'] if a['name'] == 'artifacts.zip')
assert asset['id'] == 287286457 and asset['digest'] == 'sha256:' + ARTIFACTS
assert update['base']['ref'] == 'main' and update['merge_commit_sha'] == image
times = [update['merged_at'], obj['tagger']['date'], asset['created_at'], release['published_at']]
assert times == ['2025-08-28T' + t + 'Z' for t in ('13:28:55','21:34:17','22:28:31','22:46:56')]
print(WIX_REVISION, asset['digest'], *times)
PY
```

Expect three matching text digests, the original revision, the release
digest and the four recorded UTC times. Repeating this comparison
cannot identify the actual VM or confer rights.
