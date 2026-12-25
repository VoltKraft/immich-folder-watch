# Linux x64 Job Notebook at e2845a6c

## What the ZIP contains

The [independent consumer](../../tools/rust-qa/desktop-consumer/README.md)
has its own AGPL-3.0-only manifest and lock. Its [archived ZIP](candidate-e2845a6c.sha256)
contains only `job-notebook` and `consumer-compiler.json`. The original
ELF has four occurrences of `org_kde_kwin_blur`. The receipt includes
`wayland-protocols-plasma 0.3.12` with `client` and `wayland-client`.
Treat the generated material as covered by the [KWin blur terms](wayland-source-decisions.md#before-distribution)
also for this separately downloadable program. The Linux desktop bundle
has the license texts. A reader could obtain the Notebook alone.

## Rebuild and relink

Use the [verified transfer](candidate-e2845a6c.md#verify-the-transfer)
and the observer checkout. On the producer, set `area` to the absolute
transfer directory, keep the full revision and use Bash and Python 3.13.
Prepare only the Notebook reference and
[observer](../../tools/rust-qa/prototype/offline/notebook_recipient.py)
for comparison alongside the [filtered Linux inputs](base64-projection-e2845a6c.md#offline-recipient-preparation).

```bash
set -euo pipefail
umask 077
offline=tools/rust-qa/prototype/offline
python3 -IB -m unittest discover -s "$offline" -p test_notebook_recipient.py
ref=$(mktemp -d)
cp "$area/archives/desktop-consumer-linux-x64-$revision.zip" "$ref/consumer.zip"
cp "$offline/notebook_recipient.py" "$ref/"
(cd "$ref" && sha256sum consumer.zip notebook_recipient.py)
```

On a disconnected Linux x64 host use a fresh private directory and home,
Git, GNU tar, GCC, G++, binutils, pkg-config, Python 3.13 and the verified
Rust 1.100.0 Linux x64 toolchain. Allow 4 GiB plus the toolchain.
Follow the linked offline preparation through `prepare_gui`. Stop there,
before packaging. Set `ref` to the absolute path with those two files.
Use a fresh output directory and keep it outside the build. Cargo needs
a new `artifacts/rust/prototype-release-target`.

```bash
set -euo pipefail
umask 077
trial=$(mktemp -d)
python3 -IB "$ref/notebook_recipient.py" "$ref/consumer.zip" "$trial/build" --jobs 4
cd "$trial/build"
sha256sum job-notebook job-notebook-modified units.json
cat report.json
```

The observer pins the reference ZIP and checks its receipt and executable.
Both builds start from the filtered project and directory sources. The
first checks the archive, compiler, sources, Notebook lock and resolved
graph. The second uses a temporary path override for one crate, adds
`ifw_local_relink` to the first interface in `blur.xml` and recompiles
offline. Only that dependency loses its registry source and checksum
in the lock. The marker must reach the modified ELF alone. Keep the
original XML, package and reconstructed baseline intact.

**Executed in a fresh Bubblewrap namespace on Debian 13 x64.** Only
loopback was present. The original acquisition TAR and producer caches
were outside the build. Rust 1.100.0, GCC 14.2, binutils 2.44 and Python
3.13 rebuilt the program from the filtered files. The 253-package graph
matched the archived receipt. All 286 compiler units matched between the
two local builds. The compiler reported the existing `egui` deprecation
warning for `std::f32::EPSILON`. Eight synthetic tests passed with Python
3.12 and 3.13.

| Input or result | SHA-256 |
| --- | --- |
| Original Ubuntu ELF | `2424ccc7cbca2e97e16aad626c22692d3332252a89ae90c87a888192464d32f8` |
| Debian baseline ELF | `0b9bdb03c651dd9b366c31c9e2dd758e0afb43e96c7a4d2743588b0b069fd710` |
| Debian modified ELF | `7b6877a49f6e7b1385e73a96c7a62cb4092e1a690cd0190660e9cb58831008d4` |
| Modified XML | `ebab98a2daa26c8932884887358e4d00c7f47f1e03069adb02d943ecc37e399c` |
| `units.json` | `c6abf7444f9d9bed301595f80cd2926e451806f03ee44803aafafff53b75fad1` |

The Debian baseline differs from the original Ubuntu executable.
Record `exactBaseline=false` for this run. The cause remains unverified.
Use the [Ubuntu replay](../../tools/rust-qa/prototype/offline/rebuild_filtered.sh)
to require the original executable and compiler record hashes separately.
Both matched in the [standalone Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50695414250/job/156431951063).

## Prepare a private notice draft

On the producer use `units.json` from the completed rebuild. Set
`trial` to its parent directory's parent and return to the observer root.
Keep the portable ZIP outside the build environment.

```bash
set -euo pipefail
umask 077
portable="$area/archives/rust-portable-x86_64-$revision.zip"
python3 -IB "$ref/notebook_recipient.py" "$ref/consumer.zip" "$trial/notice" \
  --portable "$portable" --units "$trial/build/units.json"
cat "$trial/notice/NOTEBOOK-NOTICE.txt"
```

**Executed.** The observer checks the pinned compiler units from the
Debian run. All 234 compiled dependencies matched units of the portable
editor or worker by package, target name, kind and platform, allowing a
subset of features. The worker supplies the comparison for
`desktop-platform-log`. The remaining compiled package is the Notebook
itself. The broader resolved graph includes 18 additional packages with
no compiled unit in this build. The check verified the hashes of 1,235
distinct referenced notice files. Recheck the compiler units on each
new target. No original Notebook unit stream accompanied the ZIP.

The draft keeps the full Linux notice archive with its original product
manifest. It adds a Notebook-specific notice, the AGPL, GPLv3 and LGPL
2.1 texts and the original XML crediting Martin Gräßlin and Marco Martin.
The archive is a superset. Its records about the editor and worker retain
their original meaning. Keep `distributionApproved=false`.

## Check the generated protocol

Use the [descriptor comparison](wayland-license-07e3a7ef.md#repeat-the-descriptor-comparison)
on the three verified images and 101 source protocols. The observer reads
the stripped files directly without loading them. In Bash at the observer
root copy the imports and descriptor function from that example.

```bash
sed -n '/^import hashlib, io, json, struct, sys, tarfile, zipfile$/,/^base = Path(sys.argv\[1\])/ { /^base = /!p; }' \
  docs/rust/wayland-license-07e3a7ef.md > "$trial/compare.py"
cat >> "$trial/compare.py" <<'PYTHON'
ref, trial = map(Path, sys.argv[1:])
with zipfile.ZipFile(trial / 'notice/third-party-notices.zip') as archive:
    records = json.loads(archive.read('portable.spdx.json'))['packages']
    xml = {p['name']: ElementTree.fromstring(archive.read(p['name'])) for p in records
           if p['SPDXID'].startswith('SPDXRef-Protocol-')}
assert len(xml) == 101
name, = [k for k in xml if k.endswith('/blur.xml')]
with zipfile.ZipFile(ref / 'consumer.zip') as original:
    images = [original.read('job-notebook')]
for binary in ('job-notebook', 'job-notebook-modified'):
    images.append((trial / 'build' / binary).read_bytes())
for n, image in enumerate(images):
    if n == 2:
        first = xml[name].find('interface')
        ElementTree.SubElement(first, 'request', name='ifw_local_relink')
    found = descriptors(image, xml)
    print(n, sum(map(bool, found.values())), sum(map(len, found.values())), found[name])
    print([path for path, hits in found.items() if hits and 'plasma' in path])
PYTHON
python3 -IB "$trial/compare.py" "$ref" "$trial"
```

**Executed.** All three images matched 61 descriptors from 16 protocols.
The only Plasma matches were the two KWin blur interfaces below. The
modified manager matched the added third request with an empty wire
signature. Offsets are decimal bytes from the start of the ELF.

| Image | `org_kde_kwin_blur_manager` | `org_kde_kwin_blur` |
| --- | ---: | ---: |
| Ubuntu reference | 19645800 | 19645520 |
| Debian baseline | 19645832 | 19645552 |
| Debian modified | 19611208 | 19610904 |

## Operator and native checks still open

- Review [past access and possible remedies](source-duties-e2845a6c.md#who-could-obtain-a-copy)
  for each separately offered program. A new draft cannot establish what
  recipients previously received.
- Before any authorized transfer, give each copy prominent license,
  credit, warranty and change notices. Preserve modification and reverse
  engineering for debugging. Keep the complete editable application,
  library, protocols, scanner, fonts, build scripts, patch, transformations
  and relink instructions available at the same place with equivalent free
  copying access. Check [preferred sources and tools](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work).
  Confirm actual access and a clean rebuild by an ordinary independent
  recipient. Technical reproduction leaves the legal assessment open.
- **Not run on GNOME.** Use an isolated disposable GNOME x64 account with
  Wayland, a working tray and Vulkan. For each rebuilt image use a new
  private test directory. Inspect the visible credits, full terms, license
  access and any runtime copyright display. Apply AGPL §5(d) and LGPL 2.1
  §6 to the actual interface. Check save, long batch, hide, reopen, quit,
  sum 22140 and persisted settings per the linked consumer procedure.
  Launch the two programs separately.

```bash
for image in job-notebook job-notebook-modified; do
  profile=$(mktemp -d)
  "$trial/build/$image" --profile "$profile"
  grep -F 22140 "$profile/job-notebook/activity.log"
  "$trial/build/$image" --profile "$profile"
done
```

The Windows Notebook has a separate MSVC build. No Windows execution,
transfer or public offer forms part of this Linux check.
