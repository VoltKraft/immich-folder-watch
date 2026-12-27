# Source and resource history of the WiX installer messages

**All 396 messages reproduce the original 31,432-byte resource.**
The [current text](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.txt)
and a separate [reader](../../tools/rust-qa/prototype/msi/wix_dtf_resources.cs)
allow a private reconstruction without providing a compiled table to
the builder. A recipient still needs authority to obtain the texts.
No product recipe or distribution permission changed.

## What the historical records establish

The [CodePlex source archive](wix-candle-sources.md#repeat-the-archive-checks)
records both `Errors.txt` and `Errors.resources` under
`src/DTF/Libraries/WindowsInstaller`. The project embeds the resource.
The following four revisions contained the same compiled bytes. The
dates refer to the archived commits.

| Revision | Date | Evidence |
| --- | --- | --- |
| `3987fff8` | 2010-05-02 | WiX 3.0 RTM import. The project root includes CPL 1.0. The code reading the table in `InstallerUtils.cs` credits Microsoft under CPL 1.0. |
| `06635401` | 2012-08-14 | The commit records assignment to Outercurve. The reader credits Outercurve under MS-RL. The [root text](wix-burn-icon.md#what-the-records-show) still names Microsoft. |
| `604635b3` | 2012-08-21 | The root and reader both name Outercurve under MS-RL. |
| `d7a5097c` | 2014-02-24 | The CRLF reset changes the text from 25,198 to 24,794 bytes. Only line endings differ. The compiled table is still intact in this revision. |

The GitHub copies at [3.8 and 3.11.1](wix3-library.md) and
[6.0.2](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/dtf/WixToolset.Dtf.WindowsInstaller/WixToolset.Dtf.WindowsInstaller.csproj#L14-L21)
contain the same LF text and a **31,461-byte** binary. Inserting a CR
before each of the original table's 29 LF bytes reproduces that binary
exactly. This changes resource offsets. The comparison cannot identify
when or by whom the conversion happened. The [historical build](wix-sdk-selected.md)
retains those exact bytes to compare the original SDK. Do not load that
resource to test the repaired variant.

The history supports a project-level license trail for the catalog.
The text header explains its purpose without identifying a separate
author or grant. The commit message alone cannot establish assignment
scope. [224 English matches with Microsoft's developer reference](wix-operator-e2845a6c.md#what-the-text-selection-establishes)
cannot establish derivation. Check contributor rights for this catalog
and any separate terms before supplying it. Keep the actual acquisition
revision, MS-RL, credits, editable messages, generator, changes and
instructions together for an authorized source delivery. Check the
[earlier full TAR copies](wix-util-downloads.md) separately. No evidence
here establishes what any prior recipient received.

The [empty resource](wix-dtf-trial.md) and the [direct CLI](wix-recipient-e2845a6c.md)
avoid acquiring these messages. Preserve those options for testing.
Neither the regenerated nor the empty resource reproduces the original
DTF assembly. Keep all three profiles separate from the original MSI
receipt and the [two source obligations](wix-operator-e2845a6c.md#two-different-source-obligations).

## Prepare the controlled comparison

Use the LF checkout at `d2e8bc70bdfcc913e17c9f6cfea9cc8016713709`
for the new reader and tests. Use Bash, GNU coreutils, curl and
Python 3.12 or 3.13 on Linux x64. First prepare the [787 original
texts and support files](wix-dtf-trial.md#acquire-only-the-managed-originals)
at the revision in that procedure. Before disconnecting, complete the
additional acquisition below. Keep the inputs and outputs private. Set `stage` to the absolute disposable directory containing
`project`, `managed.zip` and `SimpleJson.txt`. From the new checkout
root add only the two revised scripts to the unpatched project copy.
Obtain the extra text separately after checking acquisition rights.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_dtf_trial.py
(cd "$m" && sha256sum --strict -c -) <<'SUMS'
a9e3ba4aed226781e79f2bea54bffb3ef5c380f7de9f7dd94aa1c16271759b2f  wix_dtf_trial.py
aa4bf8020815aaeee044089888c278a6de563f0fd69e10c21ab8e31085021e39  wix_dtf_resources.cs
SUMS
cp "$m"/{wix_dtf_trial.py,wix_dtf_resources.cs} "$stage/project/$m/"
messages="$stage/Errors.txt"
test ! -e "$messages"
curl -qfsSL --proto '=https' --proto-redir '=https' --max-filesize 24794 \
  https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.txt -o "$messages"
echo "82a682a5a264995dbcaae7562d76ae7abd9e8a6b2c1e8e15b7cea089faf0bb64  $messages" | sha256sum --strict -c -
```

Expect 16 tests and three digest matches. Disconnect. In `stage`
follow steps 1 and 2 of the [Linux managed build](wix-dtf-trial.md#disconnected-linux-comparison)
using the authorized archives and eight support inputs. Keep the
catalog outside `inputs`. Replace step 3 with the following commands.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
export DOTNET_ROOT="$PWD/linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
(cd project && git apply --no-index "$m/wix_sdk_linux.patch")
python3 -IB "project/$m/wix_dtf_trial.py" restore_sdk managed.zip inputs windows linux Errors.txt > restored.json 2> restored.log
python3 -IB "project/$m/wix_dtf_trial.py" build_sdk managed.zip inputs windows linux > empty.json 2> empty.log
sha256sum --strict -c - <<'SUMS'
edfe714b21637a4a350eb0eab03d88167e5ee5b54459d77656b7b8780136be0d  restored.json
83ac3d7f55739391b3857c462b4b585187ea9b306e5311111b84e0425605c2a1  empty.json
SUMS
```

The .NET reader checked all 396 key and value pairs in the embedded
table and the absent key `0000`. It read metadata without loading the
target DLL. The DTF library hash was
`dd0b4962c3a2db12ad657667801cdfa08724ec7bfc8d0bb83a8a646f85211779`
at both host paths. Both trials reproduced the other 25 assemblies,
159 other paths before the notice repair and the 33 common CLI files
afterwards. No native compilation, Windows lookup, MSI binding, external
rebuild or transfer was attempted. The guest command remains confined
to the empty-resource control.

## Compare the earlier records offline

This optional operator check is independent of the build. Keep the
private CodePlex archive away from the recipient. Use Git 2.56.1 and
the new checkout root. Set `v` to the absolute verified CodePlex
`v2` directory and `messages` to the absolute text path above.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB - "$m" "$v" "$messages" <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import os, subprocess, sys
sys.path.insert(0, sys.argv[1])
import wix2_archive as archive
import wix_dtf_trial as trial
v, messages = map(Path, sys.argv[2:])
archive.inputs(v)
text = messages.read_bytes()
table = trial.restored_table(text)
assert len(table) == 31432 and table.count(b'\n') == 29
assert trial.sha(table.replace(b'\n', b'\r\n')) == 'eaa880aa657c889822aa74d0faefcd4c530bb3bc3de294c1f0c4ea8382559edc'
with TemporaryDirectory() as tmp:
    db = Path(tmp)
    def git(*args):
        return subprocess.check_output(['git', '--no-lazy-fetch', *args], cwd=db,
            env=dict(HOME=tmp, PATH=os.environ['PATH'], GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull))
    git('init', '-q', '--bare', '--template=', '--object-format=sha1')
    for ext in ['idx', 'pack']:
        (db / 'objects/pack' / ('pack-' + archive.PACK + '.' + ext)).symlink_to(v / ('source.' + ext))
    prefix = 'src/DTF/Libraries/WindowsInstaller/'
    for rev, who, terms in [
        ('3987fff89ebdd3e7f17914c5cb179614c2a8f430', b'Microsoft Corporation', b'Common Public License'),
        ('06635401c4afbb261d380fb9fbd3099cb3b0b0e4', b'Outercurve Foundation', b'Microsoft Reciprocal License'),
        ('604635b3673747e183bdcdcea3bca4b3715b142f', b'Outercurve Foundation', b'Microsoft Reciprocal License'),
        ('d7a5097c97f1bb7ec17f5d902a1cb23c5e2e5e42', b'Outercurve Foundation', b'Microsoft Reciprocal License')]:
        def read(name):
            return git('show', rev + ':' + prefix + name)
        old = read('Errors.txt')
        assert old == (text if rev.startswith('d7a5097') else text.replace(b'\n', b'\r\n'))
        assert read('Errors.resources') == table
        assert b'EmbeddedResource Include="Errors.resources"' in read('WindowsInstaller.csproj')
        header = read('InstallerUtils.cs')[:800]
        assert who in header and terms in header
        license_name = 'CPL.TXT' if rev.startswith('3987') else 'LICENSE.TXT'
        license_text = git('show', rev + ':' + license_name)
        print(rev[:8], len(old), len(table), trial.sha(license_text))
PY
```

Expect four rows in the order shown above. Check the two file sizes
and retain each printed SHA-256 for the corresponding root license.
The regenerated resource has SHA-256
`5bd6452df9025f25a41a908aabc1aad49daaafdd1aa8d36584a0c86f381ea769`.
