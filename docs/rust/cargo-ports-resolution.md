# Source terms for the nine remaining adaptations

These selections extend the [prior review](cargo-ports-followup.md#unresolved-sources)
for the original four-target worksheet. All nine archive digests
and the primary notice digests were checked. Each MIT permission and
disclaimer matched the [reference](../../rust/audit/notices/accesskit-MIT)
after normalizing whitespace and case. This includes the Chen Yuheng
text for granit-parser.

The table records component terms for the sources. It does not give
permission to ship combined desktop packages. Keep the
[additional notices](../../rust/audit/notices/ports-resolution.md)
and all original notices. In particular, preserve the two ShareAlike
conditions as separate distribution checks.

| Archive | Source selection | Primary grant | SHA-256 |
| --- | --- | --- | --- |
| `arboard v3.7.0` | MIT AND CC-BY-SA-3.0 | `LICENSE-MIT.txt` | `aeb9553e62312c8756a5979254fc6d7da8bbeb5986a1e17037fab932f7037917` |
| `eframe v0.37.0` | MIT AND CC-BY-SA-4.0 | `rust/audit/notices/egui-MIT` | `9c5642501a65ca657d05f00c643a5c14ff2346cb3818032bfe23d58e1f8e5f84` |
| `rustls v0.23.46` | MIT AND LicenseRef-picoquic-test | `LICENSE-MIT` | `48e13bd8c0e9365c43cfa5c9e8f9ad49d3c8444926c9aac819e0e4dc503c8fdf` |
| `serde-saphyr v2.2.0` | MIT | `LICENSE-MIT` | `969cde0349344dbbf58b5f9badbfb8f806db13969364eb8007c057ef687007d9` |

## Stack Overflow contributions

The Stack Exchange revision histories return the license and revision
identifier for each answer. The linked upstream imports establish
when the crate code and the discussion links appeared together.
Treat the common portions as adaptations for this source inventory.
The links establish a source for the material. They cannot establish
that an API sequence or idiom alone is protected.

- **arboard**. The [revision records](https://api.stackexchange.com/2.3/posts/28175593/revisions?site=stackoverflow&filter=withbody)
  identify barjak's 2015 revision `AE83B12C-425A-4486-B142-5100263A965A`
  and Timmmm's 2016 correction `891B58F1-09EB-4335-9655-8AB794D28CB3`.
  Both say CC BY-SA 3.0. The [2021 X11 rewrite](https://github.com/1Password/arboard/blob/8a9deb6f83e3dffec6cd699f7a0691bbb752a3bb/src/x11_clipboard.rs#L769-L772)
  contains the same question link and owned-byte conversion as the
  current X11 file. The map and collect suffix matches revision 1.
  Revision 2 instead destructures a reference. Both [the MIT notice](https://github.com/1Password/arboard/blob/8a9deb6f83e3dffec6cd699f7a0691bbb752a3bb/LICENSE-MIT.txt)
  at the import and the 2022 crate credit must be retained. The Linux
  platform module includes X11 even with Wayland support. Account for
  its fallback before concluding anything about desktop shipment.
- **eframe**. The [sole answer revision](https://api.stackexchange.com/2.3/posts/70014427/revisions?site=stackoverflow&filter=withbody)
  `B7316EAF-CF0E-4EA7-87F5-85E33DF28131` by fsinisi90 says
  CC BY-SA 4.0. The [initial 2023 code](https://github.com/emilk/egui/blob/e2ebb3cd363d5294e2baa23db02a1c85dd0404c9/crates/eframe/src/native/app_icon.rs#L222-L230)
  uses the same `main_menu` and `app_menu` roles, first item, submenu,
  title assignment and Dock caveat with both question links. The
  modern bindings preserve that order. The [import MIT grant](https://github.com/emilk/egui/blob/e2ebb3cd363d5294e2baa23db02a1c85dd0404c9/LICENSE-MIT)
  and the [crate revision grant](https://github.com/emilk/egui/blob/3c6eb8261c3293ad9c7ea1ed58487e038860ebef/LICENSE-MIT)
  both match the repository copy. The affected function is guarded
  by `target_os = "macos"` at line 201. This limits compilation
  on the desktop targets while leaving the source kit in scope.

The [3.0 text](https://github.com/creativecommons/cc-legal-tools-data/blob/07c5be40c481b193df1211c98dc417a640a4a2e8/docs/licenses/by-sa/3.0/legalcode.en.html)
§§3–4 and [4.0 text](https://github.com/creativecommons/cc-legal-tools-data/blob/07c5be40c481b193df1211c98dc417a640a4a2e8/docs/licenses/by-sa/4.0/legalcode.en.html)
§§2–3 permit adaptations subject to conditions including attribution
and ShareAlike upon distribution. Preserve the license links, authors,
revisions, modifications and applicable notices. Do not add restrictions
or technical measures that impede recipients' exercise of those rights.
Before distributing source or binaries, confirm the scope of each
adaptation, the adapter's grant and compatibility with AGPL-3.0-only.
Neither the MIT declarations nor attribution alone resolve those issues.
If the necessary rights cannot be established, replace the relevant
code independently and repeat the source and build checks.

## rustls test data

The bytes at `src/crypto/aws_lc_rs/hpke.rs:964–967` decode to precisely
the 20 ASCII bytes of “Ode on a Grecian Urn”. That title appears in
[Keats's poems published in 1820](https://www.gutenberg.org/cache/epub/23684/pg23684.txt).
It predates the RFC and is independently available in the public
domain. This resolves the embedded title without relying on the
[IRTF code exception excluded by §8.g](https://trustee.ietf.org/documents/trust-legal-provisions/tlp-5/).
No external JSON file is included in this selection.

The [picoquic source](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c#L1537-L1606)
matches the digest beside the [complete grant](../../rust/audit/notices/portable-source-credits.md#picoquic-test).
Its express permission to use, copy, modify and distribute the software
covers the Rust test adaptation subject to retaining both notices.
The first test uses the computed result as expected numeric data.
No donor report, explanatory text or formatted output is reproduced
in that expected result. Treat those machine-produced values as
test facts and retain the donor notices alongside them. This makes
no general claim of rights in arbitrary output of the software.
The [rustls MIT license](https://github.com/rustls/rustls/blob/f04804fa13341a9b1dc02b5d1dd8a746f2c4b7fb/LICENSE-MIT)
remains the primary grant.

## serde-saphyr test origins

The [initial import](https://github.com/bourumir-wyngs/serde-saphyr/commit/285552dfae881fcbe991c4f7383f58c7db173c96)
names serde_yaml_bw. Its [2.4.1 archive](https://static.crates.io/crates/serde_yaml_bw/serde_yaml_bw-2.4.1.crate)
has SHA-256 `2e625d4f8798a3707dc8ec750f593156ff7605b9c1f07a04c2e66d75ef0ed2b3`.
Its [MIT grant](https://github.com/bourumir-wyngs/serde-yaml-bw/blob/9ceb9e116c73dbd4856e164a40984074e0d4ee07/LICENSE-MIT)
matches serde-saphyr's byte for byte. Of 44 imported files under
`tests/serde_yaml`, 43 have counterparts in that archive. The other
file is the module index. The earlier comparison to serde_yaml missed
this intermediate fork.

All 31 current files can be placed in this history. Twenty-six test
files keep their initial names and share runs of at least nine trimmed
nonblank lines between the donor and import. The module index is local.
The three `test_limit_*` files are [recorded renames](https://github.com/bourumir-wyngs/serde-saphyr/commit/1c2e3b9d3bf96d1ece466de219e8bd1aeef7a5a8)
of the options, recursion and repetition tests. The last file,
`test_string_quoting.rs`, was [added separately](https://github.com/bourumir-wyngs/serde-saphyr/commit/a08129354fc2c19e4bd063668c73745aca7227f4).
Both revisions have the same MIT file as the original import.

The [base contribution rule](https://github.com/yaml/yaml-serde/blob/a25959abfac3fa58e8b82b738faabdcec5e50568/README.md#license)
explicitly dual licenses intentional submissions unless the contributor
states otherwise. The identical paragraph and MIT grant occur in both
[PR 9](https://github.com/yaml/yaml-serde/blob/a1f10dc9e8ff86f49e7444adae8669bdfe44c185/README.md#license)
and [PR 10](https://github.com/yaml/yaml-serde/blob/9a6e52b067f948c3fb35f42f09fc67e20c42e6be/README.md#license)
heads. Both contributors submitted test files for inclusion. Neither
submission states contrary terms in its description, commits or test
patch. The rule applies at submission independently of merging.
Select MIT for the nested enum tests and iterator termination tests
[adapted into serde-saphyr](https://github.com/bourumir-wyngs/serde-saphyr/commit/0c81352bd8165005e2d2f666cb77d79410cbd5bc).

The [data tag](https://github.com/yaml/yaml-test-suite/commit/6e6c296ae9c9d2d5c4134b4b64d01b29ac19ff6f)
records generation from [v2022-01-17](https://github.com/yaml/yaml-test-suite/tree/45db50aecf9b1520f8258938c88f396e96f30831).
The [MIT license](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/License)
also matches the copy in serde_yaml_bw. Every one of the 44 and 43
JSON cases in the two extension files matches the corresponding YAML
and JSON bytes after string decoding. All 249 named fixture modules
and the 33 special test functions map to source IDs. This is a
provenance check for those IDs, without claiming identical test code.
[ZYU8](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/src/ZYU8.yaml)
is marked skipped, which explains its absence from the generated data.

## Five sources still requiring evidence

- **granit-parser**. All 109 single-string constants identified in
  [Chen's 2015 test import](https://github.com/bourumir-wyngs/granit-parser/blob/c5c9f93fa614047aa1a2353338dc2df9102f82be/tests/specexamples.rs.inc)
  match current constant names and literal text. This moves the
  comparison back before YAML 1.2.2. Both [1.2.0](https://yaml.org/spec/1.2.0/)
  and [1.2.1](https://yaml.org/spec/1.2.1/) also condition copying on
  leaving the document unmodified. Keep the three inherited credits.
  Resolve the permission for extracted examples separately from the
  Rust test harness or exclude the specification fixtures and their
  dependent tests from a new, verified source kit.
- **petgraph**. Both the [original Ford-Fulkerson test](https://github.com/petgraph/petgraph/blob/da2e4280362a89f5ea07baf536a823cdbb9eb36c/tests/ford_fulkerson.rs)
  and [later Dinic test](https://github.com/petgraph/petgraph/blob/eaac05efc1bcc12c6ee169a501dffd1416229df7/tests/dinics.rs)
  include the nine weighted edges attributed to Medium. All nine also
  appear in [William Fiset's example](https://github.com/williamfiset/Algorithms/blob/8de04c1dc9a2b6e4037a17f3d4ba1447637770c0/src/main/java/com/williamfiset/algorithms/graphtheory/networkflow/FordFulkersonDfsSolverAdjacencyList.java#L89-L114)
  after renumbering the source to 0, the sink to 5 and internal nodes
  to 1–4. That 2026 MIT version credits lecture slides. It cannot
  establish the earlier imports' terms. Medium, Brilliant and Programiz
  returned HTTP 403. Resolve rights in any protected arrangement or
  replace those test graphs independently.
- **encoding_rs_io**. The [2018 revision](https://github.com/BurntSushi/encoding_rs_io/commit/6168786ac97db9c63bc72e791380142ce980841d)
  already contains the disputed `UnicodeRead` passage in both places.
  Its MIT file credits Andrew Gallant. The linked Simon Sapin comment
  was discussion of another repository. The explicit test submission
  terms found above for yaml-serde do not resolve this comment.
- **memchr**. The [import](https://github.com/BurntSushi/memchr/commit/ee18717a7002a3299a6b5ef718084e76d958a5c3)
  matches the entire current policy byte for byte. It acknowledges
  [Astral's separate policy](https://github.com/astral-sh/.github/blob/c5187e200db51bfe11d56e13053d29bd3793fdd8/AI_POLICY.md).
  The upstream repository returned no root LICENSE history. The
  shared sentence on generated comments and adapted instructions
  need a reuse grant or exclusion from the source kit.
- **zerocopy**. The [consolidated UI test](https://github.com/google/zerocopy/blob/4fe6388c3f3c305ca1f97516452172afd72ad86a/tests/ui/diagnostic-not-implemented.rs#L31-L61)
  matches the whole current test byte for byte. The original
  [discussion](https://github.com/google/zerocopy/discussions/1288#discussioncomment-9476006)
  predates the test. The project's [contributor process](https://github.com/google/zerocopy/discussions/1318)
  does not establish that the participant submitted this feedback
  for incorporation. Obtain permission or remove the quotation
  from the future test source, retaining the local regression test.

No reduced source kit, rebuild or package redistribution was performed
as part of these comparisons.
