# Linux Wayland licensing at 07e3a7ef

**The Linux packages still need a user-facing notice and a source delivery plan.** Both [private Linux editors](candidate-artifacts.md#upload-stop-at-07e3a7ef)
contain generated KWin blur protocol descriptors. The original XML for those two
interfaces carries `LGPL-2.1-or-later`. The shipped notices contain the
source XML, author credits and complete terms. The portable README and
`third-party-notices.zip/NOTICE.txt` omit a prominent statement that the
program uses this material under the LGPL. The installed Flatpak file
list includes the notice ZIP and project license without the README.

## Scope of the grants

I repeated the [source comparison](cargo-wayland-inputs-49418a6f.md#repeat-the-comparison)
using the current [file review](cargo-notice-review-07e3a7ef.md#offline-replay).
The six original crates total 196 files. Both Linux input kits matched
the archive digests and unmodified tree hashes. Both manifests in
each crate specify MIT. All six copies of Elinor Berger's 2015 MIT text
match. Retain the original permission, credit and warranty text.

| Crate | XMLs | Scanner paths | Additional XML terms alongside MIT | Matched descriptors per Linux editor |
| --- | ---: | ---: | --- | ---: |
| wayland-client 0.31.15 | 1 | 1 | None | 21 |
| wayland-protocols 0.32.13 | 54 | 53 | 5 HPND-sell-variant | 34 |
| wayland-protocols-experimental 20250721.0.1 | 2 | 2 | None | 0 |
| wayland-protocols-misc 0.3.12 | 4 | 4 | 1 LGPL-2.1-or-later | 0 |
| wayland-protocols-plasma 0.3.12 | 30 | 30 | 17 LGPL-2.1-or-later, 10 MIT-CMU, 1 BSD-3-Clause, 1 HPND-sell-variant | 2 |
| wayland-protocols-wlr 0.3.12 | 10 | 10 | 6 HPND-sell-variant | 4 |

In the first and third rows the Rust manifests and the XML terms both
indicate MIT. For all other rows track the additional terms
per file. The six aggregate Cargo entries still read `NOASSERTION`.
The [decision reader](../../tools/rust-qa/prototype/offline/cargo_license_decisions.py)
requires separate handling of protocol grants. The [additional verifier](wayland-source-decisions.md)
now binds the mixed grants and supplies six decisions to the combined
report. These remain outside the original 177-source report.

- All 101 XML checksums, license assignments, grant destinations and
  parent `CONTAINS` relationships matched the two portable SPDX documents.
  Both notice ZIPs and both editor and worker pairs matched their Flatpak
  build receipts. The 100 scanner paths, 100 original copyright elements
  and 121 distinct notice members reproduced the three historical
  SHA-256 values in the linked source comparison. The staging XML with
  no scanner path still ships with the sources.
- Preserve the original HPND and MIT-CMU credits and permissions in
  supporting documentation. Respect the written-permission conditions
  for advertising or publicity. For BSD-3-Clause retain the conditions
  and disclaimer and observe the non-endorsement clause. Include
  [Weston's COPYING](../../rust/audit/notices/weston-1.5.0-COPYING) for
  the historical fullscreen shell. The separate libbacklight terms in
  that file concern the named component.
- Keep the two [server decoration sources](cargo-wayland-inputs-49418a6f.md#two-server-decoration-inputs)
  distinct. The misc XML refers to Plasma's full LGPL grant. Count the
  shared license member once. Plasma's seven additional attributed files
  include five BSD-3-Clause build files and two CC0-1.0 files for CI and
  testing. Keep their original source notices, all five REUSE license
  files and `COPYING.LIB` in the source materials.

## What reached the executables

The [x64 linker comparison](cargo-notice-review-07e3a7ef.md#compiler-and-link-observations)
recorded 30 retained text sections for Plasma. Experimental and misc
had other retained sections only. I independently checked both Linux
architectures using the C descriptor layout and signature rules in
[wayland-scanner 0.31.11](https://docs.rs/crate/wayland-scanner/0.31.11/source/src/c_interfaces.rs).
Each editor matched 61 descriptors across 16 XMLs. Neither worker
matched any. The only matched LGPL XML was Plasma's `blur.xml`.
These observations establish the presence of the matched metadata.
Absence of a complete descriptor cannot rule out inlining, shared
strings or other generated code. No ARM64 program ran.

| Interface | Version | Requests and wire signatures | x64 file offset | ARM64 file offset |
| --- | ---: | --- | ---: | ---: |
| org_kde_kwin_blur_manager | 1 | create `no`, unset `o` | 39381512 | 36701088 |
| org_kde_kwin_blur | 1 | commit empty, set_region `?o`, release empty | 39381232 | 36700872 |

The [hosted replay](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50491807592)
added an unused `ifw_local_relink` request to that same XML. Its SHA-256
changed from `a8a8aaf9f9284d55960b0ca628469cd7c06646a5d69c5362a03a525f0ea773b7`
to `ebab98a2daa26c8932884887358e4d00c7f47f1e03069adb02d943ecc37e399c`.
The marker appeared at offset 2111856 in the new editor. The set of 295 compiler
units matched and the worker remained identical. The [workflow](../../.github/workflows/rust-linux-archive-replay.yaml)
restored one Git commit, used host tools and discarded the changed
executable. The modified app was neither installed nor started in that
trial. The standalone [Ubuntu relink recipe](../../tools/rust-qa/prototype/offline/README.md#relink-the-desktop-with-changed-library-sources)
requires its own kit and verified build directory.

## Before distribution

Follow the [project's static linking policy](rw02-gui-dependencies.md#locked-assessment-and-additional-rights-holders).
For this review, treat generated protocol material as covered. No
conclusion about a statutory exception for interface definitions is
necessary. Keep the application under [AGPL-3.0-only](../../LICENSE)
and preserve library-specific rights. Use [LGPL 2.1 sections 1–2 and 4–6](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html#section6)
as the conservative route for the `or later` inputs.

1. Put a prominent notice in the Linux package and installed documentation.
   Keep the full license accessible with every copy. If the running
   application displays copyright notices, include the library copyright
   and license reference there too. Suggested text follows.

   > Immich Folder Watch uses Wayland bindings generated from KDE's KWin
   > blur protocol, © 2015 Martin Gräßlin and Marco Martin. The protocol
   > and its use here are covered by the GNU Lesser General Public License,
   > version 2.1 or later. See `third-party-notices.zip` under
   > `crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/`
   > for `src/protocols/blur.xml` and `LICENSES/LGPL-2.1-or-later.txt`.

2. Under LGPL 2.1 §6(a), supply the complete corresponding library
   sources and the application sources or objects needed for relinking.
   Preserve modification for the recipient's own use and reverse
   engineering to debug those modifications. Include XML, generator
   sources, patches, build scripts, pinned inputs and instructions.
   Mark changed files and dates if shipping modified library sources.
   A system Wayland library does not replace the compiled descriptors.
3. For downloads, pair each build with equivalent access at the same
   place to those materials under LGPL §6(d) and the complete application
   Corresponding Source under AGPL §6(d), at no additional charge. Keep
   access available and document where to find it. Private, expiring
   Actions artifacts cannot establish this delivery. Review AGPL
   installation information if a User Product transaction is in scope.
4. **Not performed** for the eventual distribution are a recipient's
   independent rebuild and modified relink with the actual delivered
   materials, the installed notice check, and review of the final access
   terms and distribution location. No package or SPDX data was rewritten
   by this review. [RI-AC09](../project.md#rust-acceptance-criteria) remains open.

## Repeat the descriptor comparison

After [verifying and extracting the original archives](candidate-07e3a7ef-parity.md#prepare-the-private-inputs),
run from the same Bash shell with Python 3.11 or newer. This sample reads
only the authenticated little-endian ELF64 files for these two builds.
It matches interface names and versions, message counts, ordered names
and signatures. It reads relative relocations and never loads the images.
Each digest covers all 101 paths mapped to matching names and file offsets,
including empty lists. Require all four results in the table below. A changed
digest needs a new inspection against the corresponding build inputs.

```bash
python3 -IB - "$area" <<'PY'
import hashlib, io, json, struct, sys, tarfile, zipfile
from pathlib import Path
from xml.etree import ElementTree

def descriptors(image, xml):
    def fields(fmt, offset):
        return struct.unpack_from('<' + fmt, image, offset)
    ph, sh = fields('QQ', 32)
    ps, pn, ss, sn = fields('4H', 54)
    loads = [fields('IIQQQQ', ph + ps*i) for i in range(pn)]
    def offset(address):
        for kind, _, start, base, _, length in loads:
            if kind == 1 and base <= address < base + length:
                return start + address - base
    pointers = {}
    for i in range(sn):
        _, kind, _, _, start, length = fields('II4Q', sh + ss*i)
        if kind == 4:
            for j in range(start, start + length, 24):
                site, info, target = fields('QQq', j)
                if info in (8, 1027) and offset(target) is not None:
                    pointers[offset(site)] = offset(target)
    def string(site):
        if site in pointers:
            start = pointers[site]
            return image[start:start+127].split(b'\0')[0].decode('latin-1')
    def signature(message):
        since = message.get('since', '1')
        value = '' if since == '1' else since
        for arg in message.iter('arg'):
            if arg.get('allow-null') == 'true':
                value += '?'
            kind = arg.get('type')
            if kind == 'new_id' and not arg.get('interface'):
                value += 'su'
            value += 'h' if kind == 'fd' else kind[0]
        return value
    def matches(site, interface):
        if fields('i', site+8)[0] != int(interface.get('version')):
            return False
        for tag, count, array in [('request', 12, 16), ('event', 24, 32)]:
            msgs = interface.findall(tag)
            if fields('i', site+count)[0] != len(msgs) or bool(msgs) != (site+array in pointers):
                return False
            for i, msg in enumerate(msgs):
                ptr = pointers[site+array] + 24*i
                if string(ptr) != msg.get('name') or string(ptr+8) != signature(msg):
                    return False
        return True
    lookup = {}
    for site in pointers:
        lookup.setdefault(string(site), []).append(site)
    return {path: [(x.get('name'), site) for x in root.iter('interface')
                   for site in lookup.get(x.get('name'), []) if matches(site, x)]
            for path, root in xml.items()}

base = Path(sys.argv[1])
for arch in ('x86_64', 'aarch64-experimental'):
    archive, = (base / ('rust-portable-' + arch)).glob('*.tar.gz')
    build = json.loads((base / ('rust-flatpak-' + arch) / 'build.json').read_bytes())
    with tarfile.open(archive) as src:
        files = {Path(x.name).name: src.extractfile(x).read() for x in src if x.isfile()}
    notices = files['third-party-notices.zip']
    assert hashlib.sha256(notices).hexdigest() in build['files'].values()
    with zipfile.ZipFile(io.BytesIO(notices)) as z:
        records = json.loads(z.read('portable.spdx.json'))['packages']
        xml = {p['name']: ElementTree.fromstring(z.read(p['name'])) for p in records
               if p['SPDXID'].startswith('SPDXRef-Protocol-')}
    assert len(xml) == 101
    for name in ('immich-folder-watch', 'immich-folder-watch-worker'):
        image = files[name]
        assert hashlib.sha256(image).hexdigest() == build['files']['bin/'+name]
        found = descriptors(image, xml)
        encoded = json.dumps(found, sort_keys=True, separators=(',', ':')) + '\n'
        print(arch, name, sum(map(bool, found.values())), sum(map(len, found.values())),
              hashlib.sha256(encoded.encode()).hexdigest())
PY
```

| Target | XMLs | Descriptors | SHA-256 |
| --- | ---: | ---: | --- |
| x64 editor | 16 | 61 | `f5ddde6047457f46971eb0c23694f6efd3b4e40f0e8243a628ee8d8dccb13bdf` |
| ARM64 editor | 16 | 61 | `2db1c1df4474bf3974d340fbff1ae3d1718d001c88f111179b5a7b4ca6c36c34` |
| Each worker | 0 | 0 | `2756c0e68612c5c2fbbc6539afb3024a6de565810708f642c96a45c2e3c9ea30` |
