# Burn icon in the WiX SDK and historical downloads

**The icon came from the WiX source tree.** The historical trail
supports project-level licensing. It does not identify the artist or
establish an independent right to supply the artwork on its own.
Keep the [current terms](../../tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt),
historical notices and actual source together. Check the contributor
grant, any artwork exception and trademark rights before supplying
the icon or a covered executable. MS-RL §3(B) grants no trademark
rights. Public access alone cannot settle these questions.

## What the records show

| Record in the [CodePlex archive](wix-candle-sources.md#microsoft-candle-2) | Observation |
| --- | --- |
| `fc0f8c7e` on 2010-10-23 | First addition found for the exact icon. The parent lacked the path. The same change added resource `1 ICON "stub.ico"` to the Microsoft-credited `stub.rc` under CPL 1.0. Lines 571–572 of `history.txt` mention splash screen and custom icon support for SFBUG 3073007 and 3073030. |
| `06635401` on 2012-08-14 | The commit message records completion of the Outercurve assignment. The resource script names Outercurve and MS-RL. The root license still names Microsoft. The icon bytes stayed unchanged. |
| `604635b3` on 2012-08-21 | The root license and script both credit Outercurve under MS-RL. The same icon survives in the public snapshots below, including WiX 6.0.2 with the .NET Foundation and contributor notice. |

The commit message cannot establish the scope of an assignment.
Do not infer individual authorship from the script header, or a CPL
requirement for the current product from the 2010 tree alone.

The [resource build](../../tools/rust-qa/prototype/msi/wix_burn.py)
uses the original icon and script. The [SDK layout](../../tools/rust-qa/prototype/msi/wix_sdk_build.py#L308-L311)
places each of three Burn stubs at four paths. These are outside the
34-file CLI selection used for the MSIs. No exact uncompressed bitmap
was found among the eleven portable files for either architecture.
This search did not unpack nested files, inspect every transformed
image or execute an installer. See the [MSI decisions](msi-decisions-e2845a6c.md)
for the separate guard, event resource and package analysis.

In each of the [24 historical WiX TARs](wix-util-downloads.md) count
one original icon and four embedded copies of the same bitmap.
That gives 24 originals and 96 embedded matches across the archive
copies. These figures say nothing about downloads by people. They
do not resolve the [debug runtime](wix-burn-fixtures.md) or authorize
further transfers. Prefer separate authorized acquisition for the
[selected SDK build](wix-sdk-selected.md). The [managed-only comparison](wix-dtf-trial.md#acquire-only-the-managed-originals)
does not need the artwork.

## Repeat the checks

Use the verified observer checkout at `fec68417`, a private Linux
profile, Bash, curl, Git 2.56.1, GNU coreutils and Python 3.12 or 3.13.
For the public checks compare each printed digest with
`141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58`.

```bash
set -euo pipefail
for path in \
  wix3/78e21a063e1fee79b15ad52255b37cda35eb8f81/src/burn/stub/stub.ico \
  wix/61847dddd4fd497057c780658e383c4627de19ec/src/stub/stub.ico \
  wix/af10c45d7b3a44af0b461a557847fe03263dcc10/src/burn/stub/stub.ico \
  wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/burn/stub/stub.ico
do
  curl -qfsSL --proto '=https' --proto-redir '=https' "https://raw.githubusercontent.com/wixtoolset/$path" | sha256sum
done
```

For the private checks disconnect first. Set `v` to the absolute
[verified CodePlex v2 input directory](wix-candle-sources.md#repeat-the-archive-checks),
`wix` to the original WiX 6.0.2 TAR and `transfer` to the operator's
`IFW-e2845a6c-private-qa.zip`. Use a private temporary directory.
Keep all inputs with the operator. No executable from these inputs
needs to run. Authenticate the archive records before using Git.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB - "$m" "$v" "$wix" "$transfer" <<'PY'
from pathlib import Path
import sys, tarfile
sys.path.insert(0,sys.argv[1])
import archive_rights as rights
import wix2_archive
v, wix, transfer = map(Path, sys.argv[2:])
wix2_archive.inputs(v)
assert rights.digest(wix.read_bytes()) == '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
with tarfile.open(wix, 'r:gz') as z:
    files = [f for f in z if f.isfile()]
    assert len(files) == 4620
    icon, = [z.extractfile(f).read() for f in files if f.name.endswith('/src/burn/stub/stub.ico')]
    dib = icon[22:]
    assert len(icon) == 2238 and rights.digest(icon) == '141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58'
    assert rights.digest(dib) == '9e3bdf1cc1dcfd284924c25050c51cca0412ec699da8dc2046e6f76096bce5ee'
    for f in files:
        data = z.extractfile(f).read()
        if dib in data:
            print(f.name.split('/',1)[1], data.count(dib), data.index(dib))
revision = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
pins = {n:h for h,n in (s.split() for s in Path('docs/rust/candidate-e2845a6c.sha256').read_text().splitlines())}
for arch in ('x64','arm64'):
    portable, inventory = rights.payload(transfer, revision, pins, arch)
    with rights.archive(portable) as package:
        names = [n for n in package.namelist() if not n.endswith('/')]
        assert len(names) == 11 and all(dib not in package.read(n) for n in names)
        print(arch, len(names), inventory['msiSha256'])
PY
```

Expect five single matches in 4,620 regular files. The 2,216-byte
bitmap starts at offset 22 in the icon, 443680 in each of the Util
and Core integration `burn.exe` files, 2911680 in `signed_bundle_engine.exe`
and 432504 in `v3bundle.exe`. Both portable counts must be eleven.
Compare the printed installer hashes with the [originals](candidate-e2845a6c.md).

```bash
(
  set -euo pipefail
  export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
  db=$(mktemp -d)
  git init -q --bare --template= --object-format=sha1 "$db"
  for ext in idx pack; do
    ln -s "$v/source.$ext" "$db/objects/pack/pack-308a989a5f700c0eb8ef0e92a7b74cfb29a8f91c.$ext"
  done
  cp "$v/file58" "$db/packed-refs"
  cd "$db"
  ico=c2e2717c2067edbc06ff048d7cd5c3076335e9b9
  first=fc0f8c7e9a828b42fe6a12f547d06738f8f9ff11
  git log --all --find-object="$ico" --no-renames --format='%H %cs %s'
  git ls-tree "$first^" src/burn/stub/stub.ico
  git diff "$first^" "$first" -- src/burn/stub/stub.rc
  git show "$first":CPL.TXT | sha256sum
  git show "$first":history.txt | sed -n '571,572p'
  for rev in "$first" 06635401c4afbb261d380fb9fbd3099cb3b0b0e4 604635b3673747e183bdcdcea3bca4b3715b142f; do
    git log -1 --format='%H %cs %s' "$rev"
    test "$(git rev-parse "$rev:src/burn/stub/stub.ico")" = "$ico"
    git show "$rev":src/burn/stub/stub.rc | sed -n '1,7p'
    if test "$rev" != "$first"; then git show "$rev":LICENSE.TXT | sed -n '1,2p'; fi
  done
  git cat-file blob "$ico" | sha256sum
)
```

Expect no parent entry, the resource and credit history above,
CPL digest `17e786ec099f2b24cd312394ffa5feab15780a88d81686241d6ee2962ab0d528`
and the same icon digest as the four public checks.
