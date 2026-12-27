# WiX 6.0.2 diagnostic packages with the original configuration notice

**Keep these diagnostics separate from the two product bindings.**
The [SDK workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
uses the [comment comparison](#hosted-comment-comparison) around
the [notice-preserving builder](../../tools/rust-qa/prototype/msi/wix_sdk_notices.py).
The [e2845a6c product receipts](wix-sdk-offline-e2845a6c.md)
and their pinned 179-file package remain unchanged. The diagnostic
cannot export the package. Its only persistent outputs are two JSON
files per job. Never install the synthetic targets.

## Change and expected results

The historical XML writer preserves comments inside the document
element. The .NET Foundation copyright and MS-RL reference precede
that element in [app.config](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix/app.config).
The writer dropped them when applying seven redirects. The diagnostic
checks the complete upstream bytes and all three serialized results
before changing any file. It copies the original prolog unchanged and
keeps the previously checked body, including the redirects. The result
must match the [recipient configuration](wix-recipient-e2845a6c.md)
before packaging.

Both original [hosted receipts](wix-sdk-offline-e2845a6c.md#hosted-windows-control-at-999ba07d)
were compared offline using Python 3.12 and 3.13. The checked source
TAR and the Windows line endings of the serialized XML reproduced all
six earlier hashes. Applying the repair to those files produced these
expected SHA-256 values. The layout values refer to the canonical
JSON file maps, not the NuGet containers.

| Scope | Expected digest |
| --- | --- |
| Each x86, x64 and ARM64 Framework configuration | `2cc078dd1a2ea157fa74dc618ef618a43aa0b3bf7ccf4902cd2a36b1f16c07a3` |
| 193 files, compile only | `45e5254805a2f44087bee2a4b35b138bb90e226cc21872130c9051185d21f60f` |
| 179 files, synthetic fixture binding | `b9794ef0e7810cee21e8a9e8bc5b8b9b79cd3c4e2f636698ffc09285e8df3628` |
| 34-file isolated x64 compiler | `044eba89baab93f5dd26ba00ab903aa34f8baee601c6a482bde09c09fbc7382f` |

Only the three configuration entries may change per layout. The
compiler digest determines the synthetic PackageCode. Expect
`{554F6234-B0CC-5B38-984C-A5F94595BA94}` on x64 and
`{7D290770-918F-5CC0-87F0-05C29AC48014}` on ARM64. These values
use the Windows template bytes including CRLF. Both fixture bindings
must repeat exactly for their architecture. All other recorded fixture
inputs, cabinet and guard hashes, transaction order, 106 validation rows,
empty descriptions and summary checks remain tied to the earlier run.

## Hosted results at db6a23e2

[Both Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50739029169)
succeeded. The [full build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50739029169/job/156569709764)
stopped after compilation and packaging. The [fixture job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50739029169/job/156569710067)
built each synthetic MSI twice. The observer authenticated both
downloads, checked all four JSON files and compared the complete
records to the original hosted controls. All three configurations
changed in each SDK. All 190 and 176 other members respectively,
the managed and native compilation records and both recorded host
environments matched. Each normalized package repeated exactly.

| Layout | GitHub artifact ID and ZIP SHA-256 | Normalized private SDK SHA-256 |
| --- | --- | --- |
| Full | 17412660180 · `18ce78f2a348b6af3fa8779277f96b31b900287d7594b56ef909144a9503b0a3` | `0cb053574f88569b28f9b4816c2a1a94ccc9d059885e20826ad351a5d6594d86` |
| Reduced | 17410789882 · `a710a1ac0ee13b269d7e315a2a505774e0362eba923605b88602201ab60c3932` | `3bd54f93524eca9a48793e134915d63092b9dcf343b82d5cb11cdd07096a85dc` |

The synthetic x64 digest was
`e8ed797b7f449259b77078ed2c086047956e09ebbc9fdd891a4042fcc5839c46`,
ARM64 `382cf5f21f995b95179687f90c66c9357234a7fa46d06dec0d9d25c372ade77c`.
Both PackageCodes matched the projection. The only changed fields
in each fixture record were PackageCode and the two MSI hashes. The
observer now requires the exact normalized package and the complete
corrected binding record. The original product pins remain unchanged.

The private `IFW-db6a23e2-wix-notices.zip` contains the two original
receipt ZIPs, artifact metadata, projected values, comparison and
checksums. SHA-256 is
`f37b61268320e6138051312720bac2d8bea6e8fa52a4d6105ba3e2be17dd2f57`.
No SDK or installer was retained.

The [second](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50739977604)
and [third](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50740476394)
pairs reproduced the normalized digests and binding record. All
six ZIPs matched GitHub artifact digests. Only raw pack digests
could vary. The [offline product comparison](recipient-notices-e2845a6c.md)
uses the corrected reduced package within the temporary build
directory on an authorized local VM. The hosted diagnostic still
stops after the fixtures.

## Hosted repeat at 53d3f29e

The [two Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50756117063)
reproduced the corrected SDK controls. The full 193-file job packaged
the tool. The 179-file job bound the two synthetic targets. Neither
installed anything with the resulting MSIs or linked a product.
Both original ZIPs contained only `host.json` and `sdk.json`.

| Layout | Artifact ID | ZIP SHA-256 |
| --- | --- | --- |
| Full | 17418018655 | `bb1879a63cd567a677980fb0293dc328193055e0526c60aed3e85c02741da55f` |
| Reduced | 17418502445 | `03cd3f256e9f5efe7bf810b3326940554eb7cb31e10fb35112c08132cb562a19` |

The [verifier](#repeat-and-verify) passed with Python 3.12 and 3.13.
Both host objects and both SDK reports matched the `db6a23e2` records
after omitting only `package.rawPackSha256`. Neither SDK inventory
matched a complete [historical test image](wix-burn-fixtures.md).
Record both Visual Studio Enterprise 18.13.12503.80 builds and their
acquisitions in the operator history. These two reports postdate
the [19-report snapshot](assessment-access-e2845a6c.md#the-19-wix-reports).
The private `IFW-53d3f29e-wix-diagnostics.zip` has SHA-256
`bc34710e141223cd5f502ea88faf35050971bfaa7b362c781dcf277f17c9c9a4`.

## Hosted repeat at f88811dc

The [Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50763112293)
used the full upstream TAR and corrected configuration. The new
[selection reader](wix-sdk-selected.md) matched the workflow path filter
but was not used for compilation. Both ZIPs contained exactly the two
JSON reports. No SDK, application or installer was uploaded by these
jobs. Both artifacts listed expiry on 2027-01-04 UTC.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 156647127487 | 17422540146 | `0122126e2e1db2b70eba67f284522547c2f6fef3761d0465362971c0191bc9a9` |
| Reduced | 156647127840 | 17420973697 | `a9afe351a5fb0d649ad4c251bbf6f66f3f03c452659d40f066871f0e82e79ca2` |

Both Python versions verified the 193 and 179 paths and the 14
exclusions. Only the reduced SDK bound inert fixtures. Both targets
matched the corrected controls. Host JSON field order differed from
`53d3f29e` but all values matched. Both SDK reports matched that repeat
after excluding the two raw pack digests in each. Record each Windows
host, Visual Studio Enterprise 18.13.12503.80 installation, WiX TAR,
six package reads and two .NET SDK inputs in the operator review.
The [private comparison](recipient-sdk-e2845a6c.md#cloud-controls)
rejects both diagnostic receipts for the original product.

## Hosted repeat at 584d3421

The [two jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50772214941)
matched the path filter for the Linux observer. They used the historical
full TAR and the corrected configurations. The [Linux SDK option](wix-sdk-selected.md#disconnected-linux-build)
does not run on these Windows hosts.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 156677452921 | 17425312157 | `60fc3e160cd0f2a45a1e2d10731dc932b1f20c43e93e87777b8f4ad9dd401649` |
| Reduced | 156677452605 | 17426215331 | `830771199540967477ec1183cc3214e1df3e5b64f6052049aef3115a4a09c50b` |

Both authenticated ZIPs contained only `host.json` and `sdk.json`.
Python 3.12 and 3.13 checked all 193 and 179 paths, the 14 exclusions
and the repeated synthetic bindings on the reduced SDK. All host
values matched the `f88811dc` run. Both SDK records matched after
excluding only the two raw pack hashes per report. The product
observer rejected both diagnostic receipts as expected. Record both
host uses and package acquisitions separately in the [operator
history](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction).
The hosted checks cover neither product binding nor independent
recipient access. The private `IFW-584d3421-wix-diagnostics.zip`
has SHA-256 `c4b5d93b610f05be326c3e08fde77ba18ce2be002d38577854cf2e18e14d2b7c`.

## Hosted repeat at 95b9a891

The [two Windows 2025 jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50800953612)
used the complete upstream TAR and corrected configuration. The path
filter matched the selected SDK reader. Neither job used the
[edited archive](wix-edited-texts.md) or built a product MSI.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 156774660214 | 17438441921 | `8158f2c8b8506ba75ac8c32a4add12265790b04c53d8adfc3fb469ab19aa4a04` |
| Reduced | 156774660838 | 17438232464 | `c409a2064879416966694d84f098ecdea19a43ba445aa3ad0e59fbbcd10c18f1` |

Both ZIPs contained only `host.json` and `sdk.json`. Python 3.12 and
3.13 verified both layouts, the 14 exclusions and the changed native
dependency list. The 193-file job stopped before SDK execution.
The 179-file job repeated both x64 and ARM64 synthetic bindings with
identical output per target. Both normalized packages and the complete
host values matched `584d3421`. Only the two raw pack digests per SDK
changed. The [Visual Studio receipt](wix-vs-inputs.md) matched for
both jobs. The product observer rejected both diagnostic receipts.

Keep both host uses and package acquisitions in the [operator review](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction).
This evidence establishes no right to transfer the tools or host
software. Private `IFW-95b9a891-wix-diagnostics.zip` has SHA-256
`b184ce647da740ea895ccf52bfe3865fefbfd17ed8bace5c0266246d4eff3dc9`.

## Hosted comment comparison

The [diagnostic wrapper](../../tools/rust-qa/prototype/msi/wix_sdk_comments.py)
reconstructs the [edited ZIP](wix-edited-texts.md) in both disposable
jobs. The [staging helper](../../tools/rust-qa/prototype/msi/wix_sdk_selection_trial.py)
uses the pinned WiX TAR, LF reference and the MIT text from the same
authenticated NETStandard.Library package used for compilation. It
rechecks the original archives, the new ZIP and four source notices.
It downloads the pinned [windows-sys crate](wix-mask-review.md#regenerate-the-remaining-definitions)
from static.crates.io to regenerate 40 compatibility constants.
No QA archive or private transfer is an input.

- Check the actual 1,029 compiler inputs including the separate icon
  and regenerated historical DTF resource. Only the full job adds five
  upstream paths for the three merge DLLs and two cubes. Its canonical
  path to SHA-256 map must hash to
  `5f05f9116c18e4f100ac85382ee45b44420dc92cdbdf5ab0cdee10f425b1ea39`.
  The top-level source digest identifies the temporary compressed subset.
  Require the separate `commentTrial` record with both archive identities,
  path count, content map and compiler observations.
- Check the Roslyn response files and staged hashes for PatchInterop.cs
  in Core.Native and both LockPermissionsSymbol.cs and WixPatchSymbol.cs
  in all three Data builds.
  Match each fresh output to the pinned managed report.
- For x86, x64 and ARM64 first substitute the original locutil.cpp,
  dpiutil.h, path2utl.cpp and thmutil.cpp for a baseline DUtil build.
  Restore the edited inputs. Check the machine and code sections of
  locutil.obj, dpiutil.obj, path2utl.obj and thmutil.obj. Delete these
  objects and repeat the same command in place. Require four fresh
  byte-identical objects before library creation. Record all pairs.
  Verify Burn through the existing final image check.
- In each architecture run the same edited compilation once more in
  a fresh [fixed directory](../../tools/rust-qa/prototype/msi/wix_sdk_paths.py).
  Reserve `ifw-dutil01` directly below the private temporary parent.
  Stop if it already exists. Copy only project files, headers and C++
  sources. Keep the same environment, including TEMP and TMP, and
  preserve all flags. Record the four additional object hashes and
  compare them with the edited objects at the temporary path. Verify
  the latter again before library creation. Never link the controls.
- Keep the configuration correction and existing SDK and fixture checks.
  Only two JSON files may leave each job. Never install the fixtures.

This tests the source transformation and corrected configuration.
The two networked jobs do not demonstrate independent acquisition,
rights to earlier downloads or an authorized local product build.

### Results at f7f4dc3d

[Both jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50874361382)
passed on December 21. Use the LF observer at
`f7f4dc3d64b83f5e419cefa48e97cbe0ca80e1b4`. Both archives matched the
listed size and digest and contained only `host.json` and `sdk.json`.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 157029239906 | 17470508183 | `275b2eeaab6c05e83ca1d304ffdcec79b6a5d77ddf32d8b53f41e0f26ca71304` |
| Reduced | 157029239180 | 17468713936 | `82f43dc4b5af678c9c51fc4f6edbad085af018d22df81cc574bfdfbb9a99042b` |

**All twelve fixed-path objects matched across jobs.** In each job
all twelve original and edited comparisons at the ordinary temporary
path also matched. Changing the directory with the same edited sources
and compiler invocation changed all twelve object digests in each job.
The temporary objects differed between jobs in the same regions.

The [reader](../../tools/rust-qa/prototype/msi/wix_sdk_paths.py)
reports sizes, hashes and a path presence flag. It splits ordinary
COFF into the four-byte time field, the remaining header and section
table, length-prefixed code sections, the remaining body with the
code bytes zeroed and the symbol table through the end of the file.
Only the time field and remaining body changed. All lengths matched.
Masking literal working directory strings in UTF-8 and UTF-16LE and
omitting the time field still left differences. The directory change
is sufficient to reproduce the effect. The remaining bytes have not
been attributed to particular compiler records. Do not ignore these
regions for verification or infer the cause of earlier runs from
their hashes alone.

Both Python versions matched the two source digests, host records,
normalized layouts of 193 and 179 files and synthetic bindings against
`195eb3f4`. Only the diagnostic observations and two raw package hashes
per layout changed. The historical product reader refused both reports.
Only the reduced SDK ran, with two identical inert MSI bindings per
target. No product MSI was bound and nothing was installed.

After [verifying the two archives](#repeat-and-verify) in the same
shell, run this additional comparison from the observer root. Expect
the digest below on Python 3.12 and 3.13 for this pair only.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
python3 -IB - "$reports" > "$area/paths.json" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/prototype/msi')
import wix_sdk_comments as trial
import private_receipts as control
reports = Path(sys.argv[1])
groups = []
for k in ('full', 'fixture'):
    path = reports / k
    report = json.loads((path / 'sdk.json').read_bytes())
    control.hosted_build(json.loads((path / 'host.json').read_bytes()), report)
    trial.verify(report, k == 'fixture')
    groups.append(report['commentTrial']['pathControl'])
fixed = {}
for arch in trial.sdk.ARCHES:
    fixed[arch] = {}
    for name in trial.OBJECTS:
        left, right = [group[arch][name] for group in groups]
        if left['fixed'] != right['fixed']:
            raise ValueError('Different fixed path output')
        fixed[arch][name] = left['fixed']['sha256']
        comparisons = [(group['temporary'], group['fixed']) for group in (left, right)]
        comparisons.append((left['temporary'], right['temporary']))
        for a, b in comparisons:
            changed = {k for k in a['parts'] if a['parts'][k] != b['parts'][k]}
            if (changed != {'body', 'stamp'} or a['bytes'] != b['bytes']
                    or not (a['containsPath'] and b['containsPath'])
                    or a['maskedWithoutStampSha256'] == b['maskedWithoutStampSha256']):
                raise ValueError('Reassess path effect')
print(json.dumps(fixed, indent=2, sort_keys=True))
PY
echo "66950860a5f4c4731a9ea02ff6ac9b36ccbb8f2995102bfc3734aab307b2769e  $area/paths.json" | sha256sum --strict -c -
```

### Results at 195eb3f4

[Both Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50871068192)
passed on December 21. Use the LF checkout
`195eb3f48435d1b28003a38d021a00258d9ab2ed`. Each report ZIP matched
the GitHub size and digest and contained only `host.json` and `sdk.json`.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 157017731977 | 17467544407 | `6418d63ffebe645e4b0445e09f1f30a1135ab0f8d245139e4a3b79be1cad5ef6` |
| Reduced | 157017731575 | 17469715583 | `e1817bbc79666384fc6f52496fc5bfbe5b969c67c8d1eb215b4b4af55fe76cfd` |

Both TAR preparations and the [public Git route](wix-project-texts.md)
produced the [same seven-file edit](wix-edited-texts.md) with ZIP SHA-256
`a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136`.
Linux staging matched both compressed subsets on Python 3.12 and 3.13.

| Input | Paths | SHA-256 |
| --- | ---: | --- |
| Full | 1,034 | `8c430024243ee80bd1012cde6d35c3fb867b7d68fe7934dcaf44449c6690b1eb` |
| Reduced | 1,029 | `de5e5d2b863a6b1c7724f79aa1cad6c6b16100bcacd0b5e4a3810b5022d9e726` |

All four managed hashes agreed between jobs. All 24 DUtil comparisons
matched within their jobs. All twelve intermediate hashes differed
across the two jobs for an undetermined reason. Both interpreters
matched the host records and the normalized sets of 193 and 179 files
to `0c4496bc`. Only the source and edit records and two raw pack hashes
per layout differed. The historical SDK reader rejected both reports.

The full job did not run WiX. The reduced job produced the same inert
MSI twice for each target, x64 SHA-256
`e8ed797b7f449259b77078ed2c086047956e09ebbc9fdd891a4042fcc5839c46`
and ARM64 `382cf5f21f995b95179687f90c66c9357234a7fa46d06dec0d9d25c372ade77c`.
Neither installed anything or built a product MSI. Both need
[operator review](operator-inventory.md#check-the-wix-reports).

### Results at 0c4496bc

[Both Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50866138211)
passed on December 21. Use the LF checkout
`0c4496bc1fdfa8671b22865b998ab58471c2e50b` for these reports.
Each download matched GitHub's digest and contained only `host.json`
and `sdk.json`.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 157000584263 | 17466638250 | `2f7402dff4fdd23f7e9fcb403c48e482732a8b55a37a226ca6048244e920b741` |
| Reduced | 157000585001 | 17466846748 | `6acc43ef109dfd8a121b2035b87ca05885ec4fee4f257f9f4955d68bc2b1020f` |

Both jobs recovered the earlier six-file edit
as the anonymous Git rehearsal. ZIP SHA-256 was
`929fa953f707ce462f7a176fc30223f52a5788e303dc426b579002dbd60f726c`.
The compressed subsets matched Linux staging with Python 3.12 and 3.13.

| Input | Paths | SHA-256 |
| --- | ---: | --- |
| Full | 1,034 | `e4230b181fcca65c6606a334d77973b013dfe52cd076f4c95a02b7b68338ad5a` |
| Reduced | 1,029 | `e587fec0f2cb5d981d6f8f85630e1d3a5b2c27e6af2668722e81b80132c35f7c` |

All four managed hashes matched between jobs. All 24 original and
edited DUtil pairs matched within their respective jobs and targets.
The twelve intermediate object hashes differed between jobs. The
cause is unverified. Both interpreters matched the host records and
all 193 and 179 normalized files against `9d516c65`. Apart from source
and comparison records only the two raw pack hashes per job changed.

The full job stopped before SDK execution. The reduced job reproduced
the synthetic x64 and ARM64 MSI hashes twice per target. The historical
product reader rejected both diagnostic reports. No product MSI was
built or installed. Neither job was an independent recipient trial.

The private `IFW-331c52a1-wix-bindings.zip` contains the two downloads,
comparisons, acquisition summaries, Linux and [direct compiler](wix-edited-cli.md)
reports and the [eight-row worksheet](operator-inventory.md#check-the-wix-reports).
Archive SHA-256
`bda6adff03f68fae9008c7d72e39de2e55d0672ff656fc9f2022b3a02790fcf4`.

### Results at 9d516c65

[Both Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50808484286)
passed on December 21. Use the LF checkout
`9d516c65c92957126e183276ad77702cf0f042d1` to verify these two receipts.
Each ZIP contained only `host.json` and `sdk.json`. Both downloads
matched GitHub's digests. This version used the three-file edit.
Keep its original observer and the corresponding source digests together.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 156800215471 | 17441640680 | `1c5e6c4acfa1ec8e4922b5e88efc01484c4322790ce46e2ff7d712606524e9d7` |
| Reduced | 156800215987 | 17442175762 | `67b4a401e9892140586903af4c6d1a1318860d56d4f400f8cefa6892f75f1192` |

Both produced the same three-file ZIP as that revision's Git rehearsal
(SHA-256 `95bf699b541f2af1b78152db076ff74cbaee9d53a6ad312fb806b53ed8b402d7`). The actual compressed input hashes matched
separate Linux staging runs with Python 3.12 and 3.13.

| Input | Paths | SHA-256 |
| --- | ---: | --- |
| Full | 1,034 | `1ca61dcb21bc837876aaf6fcc15ce2c9db44f4f0a4dd72746a80a89db51d63a1` |
| Reduced | 1,029 | `6aeed3fc46514e2f51179fbb4593847c21b165a9e7d82feac8d68c26c61b5e98` |

All four observed managed outputs matched between jobs. The six
DUtil object pairs matched within each job and target. As before,
object hashes differed between jobs. The cause is unverified.
Both interpreters verified every normalized SDK path and the host
records against `8d719ad9`. Excluding the source and comparison
records, only the two raw NuGet pack hashes per job changed.
The full job stopped before SDK execution. The reduced layout dropped
14 entries, updated the native dependency list and twice reproduced
the synthetic x64 and ARM64 MSI hashes per target. The historical
product reader rejected both reports. No installer was installed.

The private `IFW-9d516c65-wix-edited.zip` contains both original report
ZIPs, comparisons, Git acquisition summaries, preparation and Linux
reports and a [six-row worksheet](operator-inventory.md#check-the-wix-reports).
Archive SHA-256
`3f469a0a58fd9d6686131e7f42d064d873405ae2835d3ba3384c9df822dd1b31`.
Keep the reports separate from evidence of [operator rights](wix-host-rights.md#public-agreement-texts)
and the [independent trial](recipient-sdk-e2845a6c.md).

### Results at 8d719ad9

Use that checkout for its own receipts. It changed two staged files
after reading the entire upstream TAR. It retained the diagram and
never used an edited ZIP.

[Both Windows jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50804043586)
passed. Python 3.12 and 3.13 verified both downloads against GitHub's
artifact digests. Each ZIP contained only `host.json` and `sdk.json`.

| Layout | Job ID | Artifact ID | ZIP SHA-256 |
| --- | --- | --- | --- |
| Full | 156785141906 | 17439071935 | `1cb0ba4cf5e1d9f9fc7914d76c1786e2345e8e7d5bee2a1adb881db265389395` |
| Reduced | 156785141539 | 17439722628 | `20bf6d28099a855a7395a83761060fda55318036504cefd3741c8f9e055f4bea` |

The assembly SHA-256 was
`20d1df1e1dea0ff49bb92031b6f311e3e0eb03b6ef30be0f8cd7338a70a36005`
in both runs. All six pairs of original and edited locutil.obj hashes
matched within their own jobs. The three object hashes differed between
jobs. The reports retain only digests. They cannot identify which bytes
changed or establish object reproducibility across hosts. Compare within
each target and working directory. Preserve the separate object hashes.

All 193 and 179 normalized files, the packages, compiler tools and
host values matched `95b9a891`. Apart from the new comparison record,
only the two raw pack hashes per SDK changed. The reduced job omitted
the 14 merge and validation entries, changed only the corresponding
dependency list among the remaining files and reproduced the two
synthetic MSI builds per target. The full job stopped before executing
the SDK. The historical product observer rejected both receipts.

Record both [host uses and acquisitions](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
separately. The private `IFW-8d719ad9-wix-comments.zip` also includes
the separate [Linux mask comparison](wix-mask-review.md). Archive
SHA-256 `4a3d6ad06a93825457ce90dd5ee213dc84b54ba15930c0ba4e390de86c45b134`.

## Repeat and verify

Use the pinned WiX TAR, authorized Windows x64 build host, Visual Studio
Enterprise, .NET SDKs 10.0.401 and 6.0.428, and the network prerequisites
of the [original build](wix-sdk-build.md). Use a disposable profile and
the same tools and package versions as the hosted control. Review
[host rights](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
and [acquisition terms](wix-nuget-e2845a6c.md#service-and-package-terms)
before use. In PowerShell set `$tar` to the upstream file, `$dotnet`
and `$vs` to the installation roots and `$out` to a new private
directory. Run from the checkout root.

```powershell
$ErrorActionPreference = 'Stop'
$qa = 'tools/rust-qa/prototype/msi'
New-Item -ItemType Directory -Path $out | Out-Null
python -IB -m unittest discover -s $qa -p 'wix_*test.py'
if ($LASTEXITCODE) { throw 'Diagnostic controls' }
python -IB "$qa/wix_sdk_comments.py" $tar $dotnet $vs > "$out/full.json"
if ($LASTEXITCODE) { throw 'Full SDK' }
python -IB "$qa/wix_sdk_comments.py" $tar $dotnet $vs --bind-fixtures > "$out/fixture.json"
if ($LASTEXITCODE) { throw 'Reduced SDK' }
```

To check an authenticated pair from Actions, verify each downloaded
ZIP against its GitHub artifact digest first. Use private subdirectories
`full` and `fixture` of `reports`, each containing only `host.json`
and `sdk.json`. From the matching LF observer checkout on Linux use
Bash and Python 3.12 or 3.13. For the historical runs through `95b9a891` use
`wix_sdk_notices` in place of `wix_sdk_comments` in all three commands.
The verifier requires both hosted tool
records and rejects old receipts, mixed layouts or different compiler
inputs.

```bash
set -euo pipefail
python3 -IB - tools/rust-qa/prototype/msi "$reports" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import private_receipts as control
import wix_sdk_comments as trial
layouts = []
for name in ('full', 'fixture'):
    folder = Path(sys.argv[2]) / name
    if set(p.name for p in folder.iterdir()) != {'host.json', 'sdk.json'}:
        raise ValueError('Unexpected evidence')
    report = json.loads((folder / 'sdk.json').read_bytes())
    control.hosted_build(json.loads((folder / 'host.json').read_bytes()), report)
    layouts.append(trial.verify(report, name == 'fixture'))
    print(name, len(layouts[-1]), report['package']['sha256'])
print(len(control.compare_layouts(*layouts)), 'merge and validation entries omitted')
PY
```

Expect 193 and 179 files with 14 exclusions and one changed native
dependency list between them. Verify receipt and artifact digests
independently. These checks do not establish operator agreements,
rights to redistribute MSVC or Windows SDK files, access by earlier
recipients or corrective delivery. Do not transfer either SDK.
The [independent trial](recipient-record-e2845a6c.md) and native
Windows and GNOME x64 acceptance are separate.
