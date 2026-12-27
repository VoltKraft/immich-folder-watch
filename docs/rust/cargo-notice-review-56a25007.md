# Cargo source evidence for 56a25007

**All 271 open Cargo keys have a technical source comparison.** The
[18 earlier source identifications](cargo-notice-review-982ec3a9.md#source-decisions)
still match. The other 253 have source observations and questions, with
no new license decisions. Every corresponding portable SPDX package
retains `NOASSERTION`. [RI-AC09](../project.md#rust-acceptance-criteria)
remains open.

The [candidate ledger](candidate-56a25007.sha256) identifies the 20 original
archives for `56a250079d0ebbe4f2751c9714648ad801ea706e` from Linux run
[50349548905](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548905)
and Windows run [50349548914](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548914).
The [independent builds and link records](../status.md#gnome-and-independent-builds-at-56a25007)
use QA revision `abebb03ed402cb190cc83d91a03615782ae9012e`.
ARM64 observations here cover the experimental builds and their artifacts.

## Count the sources once

A key is the Cargo name and version. A variant adds the canonical manifest
row SHA-256. A target row associates a variant with a platform. One target
can use the same crate in several programs. Count source files and ranges
once per key. A notice occurrence counts one owner's path on one target,
even if another owner uses the same bytes.

| Disjoint set | Keys | Variants | Target rows | Files with ranges | Ranges | XML mappings | Notice occurrences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier source table | 18 | 18 | 58 | 26 | 27 | 0 | 136 |
| Remaining single-range MIT | 68 | 68 | 226 | 68 | 68 | 0 | 688 |
| Multiple-range MIT, including Plasma | 161 | 161 | 546 | 1,192 | 1,793 | 30 | 5,094 |
| Remaining other selections | 19 | 22 | 76 | 739 | 865 | 0 | 1,120 |
| Protocol-only | 5 | 5 | 10 | 0 | 0 | 71 | 158 |
| **Total** | **271** | **274** | **916** | **2,025** | **2,753** | **101** | **7,196** |

The earlier table contributes 12 of the 80 single-range MIT keys and six
of the 25 other selections. The latter six comprise two Zlib, three
Apache-2.0 and one BSD-3-Clause records. Only `ring 0.17.14` has four
different manifest hashes. Keep its four target input maps. The protocol
review includes six crates, one of which also has source ranges. Counting
Plasma twice would add a key and repeat 30 XML mappings.

The control is `982ec3a9725a353a7140da1e1c8948528c978d6e`. For the earlier
18, the archive digests, compiler trees, manifest hashes, targets and
notice counts match across the two reviews. Their 211 original files
include 26 with attributed ranges. Across all keys, 215 retain their
notice records and 56 have additions affecting 192 target rows. The
comparison records 105 added ranges, 77 excerpt notices and 21 direct
notices. For example, the previously missing 74-byte
[Tectonic header](../../rust/audit/notices/cfg_aliases-0.2.2-Tectonic-header)
now accompanies `cfg_aliases 0.2.2` with SHA-256
`9b91ad9c3919a71788ecd6f56a7376b46f34790c2f6d5b7be9f08c73e8854582`.
A changed notice count alone cannot identify the original donor revision.

## Source questions by group

Paths below refer to the named crate unless linked to the repository.
Lines start at one and byte offsets at zero. The private tables listed
under [replay](#offline-replay) retain the complete key lists and hashes.
A literal hit establishes byte presence. A missing literal can also
reflect different wording, a different file or a disabled feature.

### Single-range MIT

`license-single-01/review.md` follows each of the 68 through its original
crate, notice files and compiler roles. Of the primary texts, 15 match
the complete reference, 30 match from the permission line, 22 match
after folding whitespace and one has different wording. Of 48 additional
passages, three recur under the same owner, one under another and 44 have
no exact match in the searched notices.

- **Confirmed editor bytes.** `egui-wgpu 0.37.0` names Shadertoy
  `llVGzG`, Jimenez, an overview and Rerun at `src/egui.wgsl:22`.
  `src/renderer.rs:282` includes the shader. All four editors contain its
  7,543 bytes exactly once, SHA-256
  `70d31d5eed11e069f53c0c2bf6aca225242c2716806760ffdd1d74dc3c667998`.
  Follow each adaptation to its source version independently of the
  family notices. The per-image offsets are in `shader.json`.
- **Generator and port versions.** For `http-body-util 0.1.5`,
  `src/either.rs:24,89` describes a modified macro expansion. The
  locked `pin-project-lite 0.2.17` and the separate 0.2.18 comparison
  do not identify the generator. Match `os_pipe 1.2.3` at
  `src/unix.rs:8–12` to the actual nix donor, separating the Linux and
  fallback paths. See the [earlier controls](cargo-source-history-1782c07f.md).
- **Text and credits.** `bytemuck 1.25.2` adds a parenthetical phrase to
  the MIT condition. `atomic-waker 1.1.2` and `parking 2.2.1` have separate
  `LICENSE-THIRD-PARTY` files. For `half 2.7.1`, `.reuse/dep5` supplies
  Kathryn Long's credit. The Rust revisions behind `src/bfloat.rs:638`
  and `src/binary16.rs:649` need a separate comparison.

### Multiple-range MIT

`license-multi-01/cases.tsv` links all 161 to their specific questions.
The 1,793 slices matched the original files and supplied excerpts. There
are 967 distinct excerpt hashes, 107 shared across keys. The 400 direct
paths include 50 repository supplements. Separate the 156 unchanged
source trees from the patches to `accesskit_unix` and `hyper-util` and
the reconstructed `egui`, `epaint` and `unicode-bidi` trees.

`focus.tsv` compares 86 selected passages in 42 keys outside the indexed
slices. All six checked copyright lines with differing comment syntax
recur under the respective owners. These probes include tests, guards,
citations and implementation references. They are not a defect count.

| Original location | Source comparison still needed |
| --- | --- |
| `kurbo 0.13.1`, `src/cubicbez.rs:277,324,809` | Compare the three cu2qu ports to fontTools `3b9a73ff8379ab49d3ce35aaaaf04b3a7d9d1655`. Keep the separate line 298 reference and missing README-linked AUTHORS list distinct. |
| `epaint 0.37.0`, `src/text/glyph_atlas.rs:75–76` | Trace subpixel binning to cosmic-text `974ddaed96b334f560b606ebe5d2ca2d2f9f23ef` and the reconstructed tree. |
| `vello_cpu 0.2.0`, `src/fine/common/image.rs:530–534` | Check Skia `220fef664978643a47d4559ae9e762b91aba534a` separately from the supplied tiny-skia text. |
| `rand 0.10.4`, `src/distr/utils.rs:63–69,125` | Identify the compiler-rt `__mulddi3` donor and trace use of the translated macro. |
| `libm 0.2.16`, `src/math/support/macros.rs:1–40` | The vendored macro differs from `cfg-if 1.0.5` even after stripping comments and whitespace. Identify the actual revision. |
| `tower 0.5.3`, `src/util/rng.rs:27–28,112–119` | The float helper cites Rand on master. The sampler cites `b73640705d6714509f8ceccc49e8df996fa19f51` behind the unselected balance feature. |
| `skrifa 0.44.0`, `src/decycler.rs:16` and `src/outline/autohint/metrics/blues.rs:307–323` | Compare HarfBuzz `a2ea5d28cb5387f4de2049802474b817be15ad5b` and the quoted FreeType comment separately from the [fixed-point sources](cargo-notice-freetype.md). Check the moving glnames.py reference in `read-fonts 0.41.0`, `scripts/gen_agl.py:60–61`. |
| `xkbcommon-dl 0.4.2`, `README.md:8` and `renderdoc-sys 1.1.0`, `src/lib.rs:13` | Locate the wayland-kbd Rust donor and the exact RenderDoc header and generator. The packaged comparison headers alone cannot date the generated sources. |
| `zbus-lockstep 0.5.2`, README | Trace the inherited zbus-xml-match code separately from the short MIT excerpt and the earlier review of the distinct macros crate. |
| `libsqlite3-sys 0.40.0`, `sqlite3/sqlite3.c:228081–228090` | Three Fossil routines are inside the RBU conditional at lines 227041–233067. Check native defines and symbols. The matching Linux object and 2,231 retained sections alone cannot establish retention of those routines. |

### Other selections

`license-other-01/README.md` follows 19 keys and 22 variants. The 1,601
original member hashes reproduce the compiler trees. All 865 ranges
matched. The 27 additional lines in `outside.tsv` lack a verbatim match
under their owners. Review the original file context before drawing any
conclusion about a component.

- In `ring 0.17.14`, distinguish BoringSSL, the Fiat author list,
  `src/polyfill/once_cell` and assembly generation. The x64 candidates
  `third_party/fiat/asm/fiat_curve25519_adx_{mul,square}.S` have no
  individual ranges. Match them to actual inputs and retained objects.
  Candidate maps also include tests. The 33 added ranges include 24
  Polyakov bylines.
- `icu_provider 2.4.0` credits a rustc-hash adaptation in
  `src/marker.rs:251–262`. Identify its exact donor. Check the Wiktionary
  examples at `src/hello_world.rs:133–177` separately. None of the four
  workers contained any of the 35 sample values as intact UTF-8 strings.
  Other encodings and transformations remain possible. Trace the data
  generators for `unicode-ident 1.0.27`
  and `unicode-properties 0.1.5` from their `src/tables.rs` headers.
- `pxfm 0.1.30` names `cr_log1p_fast` at `src/logs/log2p1.rs:245`.
  `winit 0.30.13` names Rust and druid-shell in
  `src/platform_impl/windows/event_loop.rs:596` and `keyboard.rs:883–884`.
  Match those donors separately from the softbuffer supplement, W3C
  keyboard material and documentation assets.
- Preserve the singular and plural ISC wording in `ring`,
  `rustls-webpki 0.103.17` and `untrusted 0.9.0`. In rustls-webpki,
  `LICENSE:18–19` points to an absent Chromium directory. The test
  references at `src/subject_name/dns_name.rs:632–637,769–772` remain.

### Protocol mappings

The two Linux archives match six original crates. The five protocol-only
keys are `wayland-client 0.31.15` (1), `wayland-protocols 0.32.13` (54),
`wayland-protocols-experimental 20250721.0.1` (2),
`wayland-protocols-misc 0.3.12` (4) and `wayland-protocols-wlr 0.3.12`
(10). `wayland-protocols-plasma 0.3.12` contributes the remaining 30.

The recorded labels comprise 60 MIT, 12 HPND-sell-variant, 18
LGPL-2.1-or-later, ten MIT-CMU and one BSD-3-Clause. Of the 101 XML files,
70 have inline text, 30 reference identifiers and one uses a supplemental
text. Keep the two inline MIT spellings apart. The misc
`protocols/server-decoration.xml` references the Plasma LGPL text.
Plasma's `src/protocols/fullscreen-shell.xml` uses the Weston 1.5.0
COPYING supplement. Follow the XML, generated binding and actual linked
code separately. The [modified protocol replay](../status.md#gnome-and-independent-builds-at-56a25007)
covers a specific Linux build.

## Package and installer boundaries

The four portable SPDX documents have 266, 265, 193 and 192 open Cargo
rows for Linux x64, Linux ARM64, Windows x64 and Windows ARM64 respectively.
They also have 76 runtime entries, ten executable entries and four
portable package entries with `NOASSERTION`. For the 1,045 Cargo program
relationships, join the key and variant to `cargo-link-evidence-01/programs.tsv`
by target and program. Compiler inputs, Linux retained sections and
Windows COFF member names give different evidence about code inclusion.

Both installer SPDX documents refer to the corresponding portable
inventory. The two MSI 0.2.2420 comparisons matched all 24 cabinet entries.
Each MSI contains eleven portable files and one event resource. All eleven
portable file records and the installer package per architecture retain
`NOASSERTION`. Keep the event resource and embedded 2,560-byte
`Binary.IfwProcessGuard` action separate from those eleven. The technical
comparison checks WiX 6.0.2, SDK inputs, package tables and companion
archives. It cannot establish installation, rollback, signature validity
or redistribution approval. See the [MSI checks](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-56a25007)
and the [acceptance record](acceptance.md).

## Offline replay

Use the repository root and the retained private evidence. The checks
are local and ignored by Git. Compare the SHA-256 values below before
running their readers. A current workspace without the original archives
and these private inputs cannot reconstruct the observations from this
document alone.

| Input or receipt | SHA-256 |
| --- | --- |
| [Candidate ledger](candidate-56a25007.sha256) | `9da73195d1a46cc50b51bebd3bdd807ea295df3a6c7eca7276167bd282c76099` |
| `windows-x64-sources.tar` inside the source kit | `72d58df9786d505ff73ce21954322dbf5197ea76a71f261448286ff6eef38b10` |
| `offline-inventory-01/notice-files-01.json` | `580b86d3bff6414fc99c22c2c02ea587aac84f83d5ae7c10eca517cd515aeac8` |
| `offline-inventory-01/cargo-history.json` | `121dbf22720ef30947b272bb32996eb0c12bd47600c5fefa47e7b4ee2554ede1` |
| `license-inventory-01/index.tsv` | `6eafce841716dae6e37444e4871e8f1c85c7b953d630419d7a22f71b7f026940` |
| `license-inventory-01/evidence.sha256` | `44b871caf57aa5226d288f4c90d8ecc86ac9a86a7803e3e40dcfe66a9d666602` |
| `license-single-01/evidence.sha256` | `6e76b2ddfb4317c8234a11d8c8e319fc9703415886982fbfdc879f91c55cc920` |
| `license-multi-01/evidence.sha256` | `c3ad3e53841f155a1669150e5e87465742bc60fa9d7f5fb4de92d3b5c4df11a0` |
| `license-other-01/evidence.sha256` | `63686dd06d585a4c4abdefb1578a3e7d500a618a9bb8c8bdd655cb72a3a23281` |
| `license-protocols-01/evidence.sha256` | `145ab36a1c888e295382bab384367c679b8253546096ab78af15dfc5df00f718` |
| `msi-technical-01/compare-01.json` | `b15836046d0f74ba7936336a4463ec5156e54e8eb0ec0d66a6a05dd82abce588` |

This readback verifies the five manifests and independently checks the
partition against the six-document inventory. Use Bash and Python 3.

~~~bash
set -euo pipefail
rev=56a250079d0ebbe4f2751c9714648ad801ea706e
c=artifacts/rust/prototype/$rev/local-1218/checks
for d in "$c"/license-{inventory,single,multi,other,protocols}-01
do
  (cd "$d" && sha256sum --strict -c evidence.sha256)
done
python3 -IB - "$c" <<'PY'
import csv, json, sys
from pathlib import Path
c = Path(sys.argv[1])
def rows(name):
    with (c / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))
def read(name):
    return json.loads((c / name).read_bytes())
index = rows("license-inventory-01/index.tsv")
keys = {r["cargo"] for r in index}
assert len(index) == len({(r["cargo"], r["manifestSha256"]) for r in index}) == 274
assert sum(r["cargo"] == "ring v0.17.14" for r in index) == 4
assert sum(len(r["targets"].split(",")) for r in index) == 916
assert {r["spdxConcluded"] for r in index} == {"NOASSERTION"}
old = set(read("offline-inventory-01/cargo-history.json")["sourceIdentifications"])
assert old == {r["cargo"] for r in index if r["historicalSourceOnly"]}
one = {r["cargo"] for r in rows("license-single-01/keys.tsv")}
many = {r["cargo"] for r in rows("license-multi-01/cases.tsv")}
other = set(read("license-other-01/technical.json")["cargo"])
xml = read("license-protocols-01/protocols.json")["links"]
owners = {k.replace(" v", "-"): k for k in keys}
protocol = {owners[path.split("/")[1]] for path in xml}
assert len(xml) == 101 and len(protocol) == 6
assert protocol & many == {"wayland-protocols-plasma v0.3.12"}
groups = [old, one, many, other, protocol - many]
assert list(map(len, groups)) == [18, 68, 161, 19, 5]
assert set.union(*groups) == keys == set(read("offline-inventory-01/open-records.json")["openCargoKeys"])
assert sum(map(len, groups)) == len(keys) == 271
files = read("offline-inventory-01/notice-files-01.json")["fileReview"]
assert keys == set(files)
for group in groups:
    items = [files[k] for k in group]
    sources = [f for item in items for f in item["files"].values()]
    print(len(group), sum(r["cargo"] in group for r in index),
          sum(len(x["targets"]) for x in items), len(sources),
          sum(len(f["ranges"]) for f in sources),
          sum(len(x["grants"]) for x in items),
          sum(len(x["notices"]) * len(x["targets"]) for x in items))
PY
~~~

For a source replay use CPU 13 on the original idle host, keep at least
12 GiB available and follow the guards in the private readers. The
index compares the historical table, package ledger and link and MSI
records. The remaining readers open the archived sources in memory.
Their paths are relative to the repository root except for the other
selections reader.

~~~bash
umask 077
export PATH=/usr/bin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8
run=(taskset -c 13 nice -n 19 ionice -c3 python3 -IB)
"${run[@]}" "$c/license-inventory-01/index.py"
s="$c/license-single-01"
"${run[@]}" "$s/source.py" replay
"${run[@]}" "$s/map.py"
"${run[@]}" "$s/shader.py" | cmp - "$s/shader.json"
"${run[@]}" "$s/check.py"
for tool in trace focus compare
do
  "${run[@]}" "$c/license-multi-01/$tool.py"
done
(cd "$c/license-other-01" && "${run[@]}" verify.py --replay)
p="$c/license-protocols-01"
"${run[@]}" "$p/sources.py" | cmp - "$p/protocols.json"
~~~

For individual findings, join the key and variant to
`offline-inventory-01/cargo-ledger-01/ledger.json` and the key to
`fileReview` in the worksheet. Compare the complete member SHA-256 before
using offsets from either `locations.tsv` or `license-other-01/ranges.tsv.gz`.
The [file review guide](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
covers the original archive paths and cross-crate records. Record any
future source identification or package conclusion separately from these
byte and text comparisons.
