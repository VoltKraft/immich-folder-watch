# Filtered Windows x64 sources at e2845a6c

**All five Windows x64 images matched.** A disconnected Linux simulation
rebuilt the [original programs](windows-recipient-e2845a6c.md#rebuild-the-support-files)
without the unfiltered base64 archive. No Windows program was executed.
For the [complete Windows payload trial](windows-payloads-e2845a6c.md)
use the same filtered TAR and seven extra records. Review the
[remaining prebuilt inputs](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives)
before any delivery.

The [private staging tool](../../tools/rust-qa/prototype/offline/windows/filtered_sources.py)
removes the promotional image and README passage from the archived
`base64-0.23.1.crate` using the [Linux filter](base64-projection-e2845a6c.md).
It keeps the original Git pack, lockfiles, both vendor TARs and every
reference receipt. Of the original 499 file digests, 497 stayed identical.
Only the crate and `replay.py` changed. The new `kit.json` covers 500 files.
The new [reader patch](../../tools/rust-qa/prototype/offline/base64-recipient.patch)
applies in the restored project before preparing the compiler inputs.
The original eleven projections retain their existing validator.
`base64Projection` records the twelfth separately. The resulting
`sources.json` counts 460 original and twelve filtered archives.

**Observed failure and correction.** The first replay failed before
compilation. The worker's source record covers the YAML reader itself.
The new digest of `tools/rust-qa/yaml/prepare.py` was the only change
in `worker-sources.json`. The filtered recipe now expects exactly one
replacement of the pinned old reader digest with the pinned new one.
Every remaining byte must match. The [regression tests](../../tools/rust-qa/prototype/offline/windows/test_filtered_sources.py)
reject the old digest, an unrelated change and a missing field.

## Stage the private input

On a Linux x64 host with Python 3.12 or 3.13, GNU coreutils, unzip and
a private filesystem with hard links, start at the observer root.
After [verifying the transfer](candidate-e2845a6c.md#verify-the-transfer)
use the same `area` and `revision`. Reserve 2 GiB for staging.

```bash
set -euo pipefail
umask 077
trial=$(mktemp -d)
kit="$area/archives/windows-x64-sources-$revision.zip"
echo "b16603ba2c473e219dbc221ace931892968b2506608c9fc55a327ceaeca3ed9a  $kit" | sha256sum --strict -c -
unzip -p "$kit" windows-x64-sources.tar > "$trial/original.tar"
windows=tools/rust-qa/prototype/offline/windows
python3 -IB -m unittest discover -s "$windows" -p test_filtered_sources.py
python3 -IB "$windows/filtered_sources.py" "$trial/original.tar" "$trial/filtered.tar" > "$trial/stage.json"
```

Both Python versions produced identical TARs and passed seven synthetic
checks each. The tool requires the [original TAR](windows-recipient-e2845a6c.md#cross-build-from-the-portable-kit)
and a new destination. It checks both digests before creating the final
path. `rebuilt=false` and `distributionApproved=false` refer to this
staging operation. Retain the staging record privately.

The [complete Windows host suite](../../tools/rust-qa/prototype/offline/windows/README.md)
requires Python 3.13. It ran 169 tests with four skips for three missing
historical guest returns (`6dc70469` and `589014bd`) and the missing
`xorriso` utility. A diagnostic on Python 3.12 had the same skips and
three COFF path errors because `ntpath.isreserved` was unavailable.
The thirteen Windows replay and eight Linux projection checks passed on
both versions in addition to the seven new ones.

## Cross-build offline

Follow the [original cross-build prerequisites](windows-recipient-e2845a6c.md#cross-build-from-the-portable-kit).
Set `filtered` to the absolute path of the new TAR. Use a disposable
Linux x64 environment with an empty `/scratch`, at least 6 GiB free,
an empty temporary home and no network. Supply only the filtered input,
system utilities, the pinned Rust host compiler in `host` and the two
verified cross archives in `inputs`. Exclude the producer checkout, the
unfiltered archive and any existing Cargo cache.

```bash
set -euo pipefail
umask 077
cd /scratch
export PATH="$host/bin:/usr/bin:/bin" HOME=/tmp LC_ALL=C.UTF-8
echo "da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a  $filtered" | sha256sum --strict -c -
mkdir kit
tar -xf "$filtered" -C kit
sha256sum --strict -c - <<'SUMS'
2edaf65c083701c8d0131296abd40e3a4882fcb09459d0a41ca527b64cac2afa  kit/kit.json
c8f216f5a6b943378180111256b855f7a5e9337f36c5a8a194e3ef820b5bb0ef  kit/replay.py
SUMS
python3.13 -IB /scratch/kit/replay.py --work /scratch/rebuild --cross-inputs "$inputs"
git -C rebuild/project fsck --strict --no-reflogs
git -C rebuild/project rev-parse HEAD HEAD^{tree}
git -C rebuild/project diff --stat
sha256sum --strict -c - <<'SUMS'
04c83efc1ddbbf5caee4b4cab0bb50d49bbd422090ae215c416c9f69cad5122f  rebuild/worker-sources.json
d0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81  rebuild/sources.json
ffdba4f394dba83bd6200dee9b560c5137d2607b64c81218f55f6aefea57ed50  rebuild/pe-comparison.json
SUMS
cat rebuild/pe-comparison.json
```

The trial used Bubblewrap with `--unshare-all --clearenv`, read-only
compiler mounts and a two-job Cargo wrapper. To conserve RAM, the
harness called the kit's `check_kit`, `prepare` and `cross` functions
in sequence and removed the two temporary vendor TAR copies between
preparation and compilation. The example uses the normal CLI with all
files retained. The source receipt counts 382 desktop crates and 181
worker crates. Check the original Git tree and expect only six Python
readers and build scripts to differ in the working tree.

**Results.** Git verification passed. Both application executables matched
the original portable ZIP byte for byte and passed independent link replay.
All 162 editor and 168 worker compiler units matched. The new compiler
receipts matched those of the [earlier unfiltered Linux cross-build](windows-recipient-e2845a6c.md#cross-build-from-the-portable-kit).
Their SHA-256 values were
`f86dbddec51923eeab8aac94da85e299e360d1b9c67da7f264c117ea8ce2ebc5`
for the editor and
`3add2ee2355b1aef990d9bf296ce20b50cdecf80590d072ba1dcbee6ec2ff66a`
for the worker. Compared with the **hosted** originals, the two object
lists were reordered and the worker's `ring` archive and twelve object
hashes differed. Expect `identical=true` and `identicalReceipt=false` in
both comparisons. The existing hyper-util and egui warnings remained.

Repeat the [support checks](windows-recipient-e2845a6c.md#rebuild-the-support-files)
on this restored checkout. For a read-only mount create the empty
`artifacts/rust/toolchain` mount point first. Both repetitions of the
x64 starter and guard and the event DLL matched their reference hashes.
The experimental ARM64 starter and guard also cross-linked twice.

## Check the compiler trees and license files

From `/scratch` after preparation, compare both directories byte for byte
with the filtered crate and its archived notices. The trial returned
`MIT 2 38 2` for the recorded selection, vendor directories, files and
transformations. The [original notice ZIP](windows-recipient-e2845a6c.md#cross-build-from-the-portable-kit)
retains its upstream archive identity.

```bash
python3.13 -IB - <<'CHECK'
from pathlib import Path
import hashlib, json, tarfile, zipfile

def sha(data):
    return hashlib.sha256(data).hexdigest()

name = 'base64-0.23.1'
inputs = Path('kit/inputs/artifacts/rust/assessment-cache/registry/cache/reviewed')
with tarfile.open(inputs / (name + '.crate'), 'r:gz') as archive:
    files = {m.name.removeprefix(name + '/'): archive.extractfile(m).read() for m in archive if m.isfile()}
assert len(files) == 38 and 'icon_CLion.svg' not in files and b'Made with CLion.' not in files['README.md']
roots = [p for p in Path('rebuild/project/artifacts/rust').rglob(name) if p.is_dir()]
assert len(roots) == 2
for root in roots:
    assert {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*')
            if p.is_file() and p.name != '.cargo-checksum.json'} == files
with zipfile.ZipFile('kit/reference/third-party-notices.zip') as archive:
    manifest = json.loads(archive.read('manifest.json'))
    record = manifest['packages']['base64 v0.23.1']
    hashes = {k: sha(v) for k, v in files.items()}
    encoded = json.dumps(hashes, sort_keys=True, separators=(',', ':')) + '\n'
    assert sha(encoded.encode()) == record['compilerTree']['compilerTreeSha256']
    for license_name in ('LICENSE-MIT', 'LICENSE-APACHE'):
        path = 'crates/' + name + '/' + license_name
        assert path in record['notices'] and archive.read(path) == files[license_name]
        assert manifest['notices'][path] == hashes[license_name]
    print(record['licenseConcluded'], len(roots), len(files), len(record['compilerTree']['transformations']))
CHECK
```

**Not run.** Native Windows execution, installer assembly, installed
notice inspection and independent external receipt remain separate
[acceptance steps](candidate-e2845a6c.md). This trial keeps the original
notices and private kit README, including the outdated starter guidance.
Follow the corrected support procedure above. The source kit has only
one commit and omits the separate modified WiX inputs. Apply the
[source obligations](source-duties-e2845a6c.md) and [access checks](candidate-access-e2845a6c.md)
before any delivery. No candidate or historical archive was replaced.
