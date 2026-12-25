# Regular source kits and private Linux package at 01bab378

The private Linux x64 build uses `01bab378f0563e482845d32a30f8e477a985aa09`.
It includes the [three source changes](source-kit-trial.md) and
[seven additional source selections](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys).
Keep these local Cloud observations separate from hosted builds and
the [earlier paired packages](candidate-07e3a7ef-parity.md).

| Local evidence | SHA-256 |
| --- | --- |
| Combined inventory.json, exact file in two runs | `ce06c6f6c01f9adb71fa24ee4fe6b5e9b0a47f328e83612e8b5d8651c2c66425` |
| Linux originals.tar, including the three replacements | `48b8d73239198fd71170ef0cf71f0edfb71508f3d9a967582c61d18592b1a1f9` |
| Linux x64 tar.gz | `b4d8894d816c3bd4e947709d475c912a935f220f80f9b32c462880c7c3d3f160` |
| third-party-notices.zip | `5ad1acd742e8819dba407a689cf756c62dad4338eec2490416cb74be242e0298` |
| SPDX document | `7cd06818c92e2dedf05dc9029ff27a62546d427fb140728782a1e5fd8576373b` |
| Flatpak | `bc72fc8707285a94f3a5bf520f94dddc96cbcee027edd777d7d0ec9ba95900c7` |

Both source kits cover 472 registry archives across four locks.
469 match the upstream pins directly. Three have separate delivered
digests and verified per-file maps. The Linux input TAR contains 486
files including GUI assets and hyper-util. The staged Windows source
set passed restoration of all 472 archives and four locks from the
project pack and private inputs. A renamed quick-xml original failed
the kit check. Neither staging check demonstrates a full rebuild on
a recipient system.

The notice ZIP has 1,913 indexed files and three metadata files.
The 343 Cargo packages, five fonts and 457 SPDX package records matched
the compiler and asset evidence. The source credit check covered 103
ranges in 85 files across 45 owners. Of 264 Cargo `NOASSERTION` rows,
255 matched historical decisions by key and **upstream** digest.
The three modified archives also passed separate checks against the
delivered sources. The other nine keys include libm whose Intel quote
was removed. The other eight still require source decisions. The
AT-SPI graph omits zbus-lockstep. No historical SPDX entry changed.

Compared with [dc7930a9](license-build-dc7930a9.md), the separate Job
Notebook was byte-identical. The 60 changed editor bytes were in the
revision and GNU build ID. The worker differed at 99,846 positions,
including paths to the new source cache. Do not assume binary identity.

## Hosted Linux results

[Run 50518384010](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50518384010)
passed both build jobs and both disposable GNOME jobs. All ten
[original ZIPs](license-build-01bab378.sha256) matched Actions size and
SHA-256. From the directory containing the original ZIP names, run
`sha256sum --strict --check "$repo/docs/rust/license-build-01bab378.sha256"`
with `repo` set to the review checkout. Expect ten successes. Follow the
[extraction procedure](../../tools/rust-qa/prototype/flatpak/README.md)
before using the packages.

| Hosted member | Linux x64 SHA-256 | Experimental Linux ARM64 SHA-256 |
| --- | --- | --- |
| Portable tar.gz | `325951dddf12df7771a7f0b97644643901bb2a71c48f8326dfa207ddd7861180` | `d041bb8d1e98858173535f4e1a8684f99a04a38995a8866b337982445828f93a` |
| third-party-notices.zip | `b0e5e7a775da81cf607b2bddae561e18daf003701aedfe6c49aad10fd6d2a745` | `72e433f2df49fb17e2e0507f152c988cdc1e4e128c4cbd3dc0b9b5b1f7059a06` |
| Flatpak | `3b3eb9daec70ab7b4c2b8a507af42e57a17da60fabcd592b2fffc1c22851f6f0` | `9f105799c4b0bf7508e0d89cf6a0eb615dc68e4310b1f587dd1354eb359d9d85` |

Both hosted builds reproduced the local inventory, project pack and
source TAR exactly. The hosted compiler records and binaries reproduced
both notice ZIPs byte for byte. Of 264 x64 and 263 ARM64 open Cargo rows,
255 and 254 matched historical selections. Both had the same nine other
keys and three distinct archive projections.

Repackaging the hosted x64 binaries offline reproduced the portable
archive. Importing the original bundle passed on Debian 13. Re-export
with Flatpak 1.16.6 yielded the same tree but a different OSTree commit.
Only the `Built with` version in the commit description differed.
Repeating with Ubuntu's Flatpak 1.14.6-1ubuntu0.1 and OSTree
2024.5-1build2 reproduced both archive and bundle byte for byte.
The Ubuntu import tools on the Debian base emitted three GLib and
OSTree diagnostics about a missing remote. The independent reimport
and all 16 file checks passed. Use a matching Ubuntu host for replay.

The packaged worker and Immich 3.4.2 preserved the original bytes with
no duplicate after restart. Four stop cases reported recovery and
the editor disconnect checks passed. The portable GNOME trial retained
one asset and both normal exits were zero. The Flatpak trial transferred
one explicitly allowed file and retained the profile on uninstall.
These are synthetic hosted trials. Both final local x64 runs remain open.

### Offline package and link comparisons

The two private workflows at `6518de10` use the
[original input ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50518384010/artifacts/17322371460)
with SHA-256 `50bed68cf1f4e21e64da43ad476d0aff656e1b674ea691340e89e4eab4ea2128`.
The [archive replay](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50520447487)
checks the portable archive, bundle and build receipt in an empty checkout,
then tests a modified Wayland library. The [link replay](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50520447528)
checks the corresponding native objects. Require exact matches to the
hosted table and build.json SHA-256
`d29315b03f68388290bd91ef55ddfcc10a7fe63fd1ae9c155db13a504ecea268`.
Do not substitute the Debian outputs.

The archive job passed. The [comparison ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50520447487/artifacts/17322989447)
matched SHA-256 `a77860d25b6dc242a5e9f166d04798bbc94ba790b38ea69bc16aa0fc76243b90`.
The original, archive and link manifests matched byte for byte.
Both host package lists matched. The SHA-256 of `relink.json` was
`c27ad8011fb037974aca7617f2398c1f449b55cee61b01be7986597b7a4b94d9`.
We checked both XML hashes against the archived
`wayland-protocols-plasma 0.3.12` and the synthetic request added to
`blur.xml`. All 290 editor compiler units matched. The worker stayed
identical. Only the modified editor contained `ifw_local_relink`
at offset 2,113,808. Its SHA-256 was
`ec882b2329205c8c7ff6e426dfba28e6019f49d94b118ab8bc36b736e8bf75e5`.
This hosted comparison leaves the separate recipient test below open.

The link job passed. The [compact link ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50520447528/artifacts/17323191634)
matched SHA-256 `fdcef072be5608640b1391a79ab86e032416fc5e0fd747da68c4bf61c29dd4da`.
The editor retained text from 122 of 205 compiled target libraries,
the worker from 69 of 129. The worker included the SQLite object
and text from 26 of 29 ring core objects. The ring test object
contributed no text. Notice and source matching passed. All twelve
x64 ELF assembly files regenerated byte for byte inside isolated
namespaces. Both x64 editors also passed the five embedded font checks.

To repeat, use the [native verifier](../../tools/rust-qa/prototype/offline/native-provenance.md)
and [isolated generator prerequisites](../../tools/rust-qa/prototype/offline/assembly-regeneration.md)
on Debian 13 x64. Keep the ten original Linux ZIPs under `archives`
and set `link` to the separate compact ZIP path. From the review checkout
run the following with a new private report directory.

```bash
set -euo pipefail
export IFW_ASSEMBLY_RUNTIME=debian-13
qa=tools/rust-qa/prototype/offline
revision=01bab378f0563e482845d32a30f8e477a985aa09
digest=fdcef072be5608640b1391a79ab86e032416fc5e0fd747da68c4bf61c29dd4da
reports=$(mktemp -d)
for name in native_provenance assembly_regeneration; do
  python3.13 -IB "$qa/$name.py" --revision "$revision" --link-archive "$link" \
    --link-sha256 "$digest" "$archives" > "$reports/$name.json"
done
(cd "$reports" && sha256sum --strict --check - <<'SUMS'
7c551dac07a43f5879770b5c346ae0a3ed39c3a2d6533a0ab9e537516aa7cf29  native_provenance.json
1432a570556adec27f956d731965a88f37b74d2e7d53fdd3ac13e6849ce54382  assembly_regeneration.json
SUMS
)
```

## Repeat the checks

Use a private Debian 13 x64 host and follow the [build and import
procedure](license-build-d382227f.md#rebuild-and-import-without-installing)
with the source checkout at this package revision. Set
`rev=01bab378f0563e482845d32a30f8e477a985aa09` in that block.
Keep the new inventory and private output paths for this run.
The observed build reused the isolated target directory after a
fresh build at `b9a91db0`. Record the actual digests on another host.
Both networkless imports passed with default icon validation and
all 16 paths matched. No installation was necessary.

From the same shell set `summary` to the verified report from the
[historical replay](cargo-notice-review-07e3a7ef.md#offline-replay).
Keep its original inputs separate. For the check below the current
worker, GUI and asset caches must be available. Run from the repository
root with at least 1 GiB of temporary disk space. Expect 255 matches,
nine historical open keys and three source projections.

```bash
python3.13 -IB - "$d/portable" "$summary" <<'PYTHON'
import hashlib, json, sys, tarfile, tempfile
from pathlib import Path

sys.path.insert(0,'tools/rust-qa/prototype')
from flatpak import verify_inventory as audit
from offline import notice_inventory as review
import portable_sbom
sys.path.insert(0,'tools/rust-qa/prototype/offline')
import kit, input_set

root, report = map(Path,sys.argv[1:3])
raw=(root/'immich-folder-watch-linux-x64.tar.gz').read_bytes()
files=audit.unpack_portable(raw)
rev=files['REVISION.txt'].decode().strip()
assert rev=='01bab378f0563e482845d32a30f8e477a985aa09'
summary=audit.verify_notices(files,rev,json.loads(files['compiler.json']))
nested=audit.members(files[audit.NOTICE])
packages=json.loads(nested['manifest.json'])['packages']
review.check_retired_notices(packages,nested,True)
for path,digest in (portable_sbom.RESOLUTION_CREDITS|portable_sbom.REVIEW_17_CREDITS).items():
    member='repository/'+path
    assert hashlib.sha256(nested[member]).hexdigest()==digest
    assert member.encode() in nested['NOTICE.txt']
assert b'reduced-sources.md' in nested['NOTICE.txt']
with tempfile.TemporaryDirectory() as work:
    inputs=Path(work)/'inputs'
    inputs.mkdir()
    input_set.stage(rev,inputs,historical_notices=False)
    (inputs/input_set.CARGO_HOME).rename(inputs/input_set.ARTIFACTS/'cargo-home')
    path=Path(work)/'originals.tar'
    kit.archive(inputs,path)
    assert kit.digest(path)=='48b8d73239198fd71170ef0cf71f0edfb71508f3d9a967582c61d18592b1a1f9'
    with tarfile.open(path,'r:') as tar:
        review.check_retired_inputs(tar, projected=True)
    credits=review.reviewed_credits(rev)
    ring,excerpts=review.original_inputs(path,credits)
    info,record=review.inspect(files[audit.NOTICE],'linux-x64',rev,'x86_64-unknown-linux-gnu',
                               ring,credits,excerpts,(review.zbus_required(rev),{}))
    rows=review.review_sources(path,rev,{'linux-x64':record})
    summary['sourceCredits']=info['sourceCredits']
    summary['sourceProjections']={k:r['sourceProjection'] for k,r in rows.items() if 'sourceProjection' in r}
    assert len(summary['sourceProjections'])==3
assert audit.sha(report.read_bytes())=='63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d'
report=json.loads(report.read_bytes())
originals={k for k in packages if packages[k]['licenseConcluded']=='NOASSERTION'}
assert originals==rows.keys()
matched=originals & report['records'].keys()
assert all(packages[k]['archiveSha256']==report['records'][k]['archiveSha256'] for k in matched)
assert originals-matched==set(report['remainingSources'])-{'zbus-lockstep v0.5.2'}
summary.update(revision=rev,noticesSha256=audit.sha(files[audit.NOTICE]),portableSha256=audit.sha(raw),
               historicalOpenKeysInThisBuild=sorted(originals-matched), matched=len(matched),
               cargoNoAssertion=len(originals), noticeMembers=len(nested))
print(json.dumps(summary,indent=2,sort_keys=True))
PYTHON
```

For the six isolated worker trials use a writable tmpfs at /dev/shm
with over 1 GiB free and local loopback. Expect all six commands to
succeed using only the synthetic fixtures.

```bash
set -euo pipefail
binary=$d/portable/immich-folder-watch-worker
mkdir -p "$d/worker-tests"
for trial in accepted_clock download_order settings_races profile_media profile_albums trash_edit; do
  args=()
  if [[ $trial = accepted_clock ]]; then args=(--expected atomic); fi
  TMPDIR=/dev/shm python3.13 -B "tools/rust-qa/prototype/$trial.py" "$binary" "${args[@]}" > "$d/worker-tests/$trial.json"
  echo "$trial passed"
done
```

## Pending recipient and installed checks

**Unexecuted for this package.** The above compilers record a native
host. The separate recipient kit requires the approved Ubuntu base
image and 108 compiler packages under `artifacts/rust/gui-noble-native`.
Those inputs were unavailable in this Cloud checkout. Prepare a
matching inventory as above. In the same shell build the qualified
pair before creating a kit.

```bash
python3.13 -B "$qa/build_linux.py" "$rev" --arch x86_64 --ubuntu \
  --notices "$IFW_CURRENT_INVENTORY" --output "$d/qualified"
portable=$d/qualified/immich-folder-watch-linux-x64.tar.gz
sha256sum "$portable"
```

Record and independently verify this new digest. Create the
[Ubuntu x64 kit](../../tools/rust-qa/prototype/offline/README.md#create-the-ubuntu-x64-kit-for-the-at-spi-backport)
from these qualified outputs, repeat its offline rebuild and
[relink the modified editor](../../tools/rust-qa/prototype/offline/README.md#relink-the-desktop-with-changed-library-sources).
For Windows complete the [operator decision](wix-license-07e3a7ef.md#resolving-the-operator-question),
[native WiX build and MSI checks](wix-framework-probe.md#pending-native-build-and-readback)
and [Windows source and compiler replay](../../tools/rust-qa/prototype/offline/windows/README.md#restore-and-check-the-sources-without-a-network-connection).
Require both x64 packages at one new, authenticated revision. Use
[isolated x64 profiles and synthetic media](candidate-checks.md).
Keep ARM64 build-only and experimental on both platforms.

Repeat the [Windows x64 installed ZIP and GNOME checks](license-build-d382227f.md#installed-checks-still-pending)
with the [additional resolution notices](license-build-dc7930a9.md#native-checks-pending).
On Windows run this block inside the existing PowerShell try block
before closing the ZIP, from the matching package checkout.

```powershell
foreach ($path in 'rust/audit/notices/data-17.md','rust/audit/notices/ports-17.md',
                   'rust/audit/notices/reduced-sources.md','tools/rust-qa/kit-sources.json') {
    $stream = $zip.GetEntry("repository/$path").Open()
    try {
        $actual = (Get-FileHash -Algorithm SHA256 -InputStream $stream).Hash
        if ($actual -ne (Get-FileHash -Algorithm SHA256 $path).Hash) { throw "Different $path" }
    } finally { $stream.Dispose() }
}
```

On GNOME use the installed notice archive from the
[Wayland procedure](wayland-source-decisions.md#before-distribution)
with the same checkout.

```bash
set -euo pipefail
for path in rust/audit/notices/{data-17,ports-17,reduced-sources}.md tools/rust-qa/kit-sources.json; do
  unzip -p "$archive" "repository/$path" | cmp - "$path"
done
```

Expect four exact matches on each host. Check that the guide leads
to the new credits and modification notice, and that terms are legible.
Complete the recipient, accessibility and desktop checks separately.
