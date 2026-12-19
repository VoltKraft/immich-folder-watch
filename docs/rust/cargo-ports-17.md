# Source decisions for inherited fixtures and interface examples

This review continues the [five unresolved cases](cargo-ports-resolution.md#five-sources-still-requiring-evidence).
For each one the original archive and primary grant match their
[worksheet](cargo-notice-review-07e3a7ef.md) SHA-256 values. The MIT
permission and disclaimer paragraphs match the [reference](../../rust/audit/notices/accesskit-MIT)
after normalizing whitespace and case. Retain all original notices,
the [earlier notices](../../rust/audit/notices/ports-followup.md)
and the [new source credits](../../rust/audit/notices/ports-17.md).
These are source selections. The scope judgments on examples below
must stay visible during distribution review.

| Archive | Source selection | Primary grant | SHA-256 |
| --- | --- | --- | --- |
| `encoding_rs_io v0.1.8` | MIT | `LICENSE-MIT` | `fba3fe847045ecff794b9c138293a80db914678c453ad63fbf0c6a9eb6e00b22` |
| `granit-parser v2.2.0` | MIT | `.licenses/ChenYuheng-MIT` | `9bd04d0d9c7079b416b458d2317aea4aa964c81938cb7c20f559758c4f422dc8` |
| `petgraph v0.8.3` | MIT AND BSD-3-Clause | `LICENSE-MIT` | `8701b58ea97060d5e5b155d383a69952a60943f0e6dfe30b04c287beb0b27455` |

## encoding_rs_io

Simon Sapin followed his [issue comment](https://github.com/hsivonen/encoding_rs/issues/8#issuecomment-285057121)
with [PR 9](https://github.com/hsivonen/encoding_rs/pull/9) the next day.
The submission expressly links that comment twice. It was presented
for discussion and later closed without merging. Its
[first implementation](https://github.com/SimonSapin/encoding_rs/blob/66cc2bc02b508cd57b757c3c960544216cd07a66/src/stream.rs#L1-L22)
already carries an explicit file-level MIT or Apache-2.0 grant.
The [final file](https://github.com/SimonSapin/encoding_rs/blob/9fe58158fa6cdf0e41754b198616ecffde7a0fb1/src/stream.rs)
contains the four wrapper roles described in the issue.

At the [comment date](https://github.com/hsivonen/encoding_rs/blob/22b0b72baae5a3f2d1558c791b6b6fa378b39e57/CONTRIBUTING.md#licensing),
[PR base](https://github.com/hsivonen/encoding_rs/blob/3629232b5966305da695c9c239502288f28a6f8a/CONTRIBUTING.md#licensing)
and [head](https://github.com/SimonSapin/encoding_rs/blob/9fe58158fa6cdf0e41754b198616ecffde7a0fb1/CONTRIBUTING.md#licensing)
the same contribution rule extended the Apache §5 submission terms
to the project's dual grant. The MIT file is identical at all three
revisions, SHA-256 `74aa8b6d04c36bb640ee81187a3f24a2fa94e36d4c1d4f2ca164c3784ae87a83`.

For both the README and library documentation, splitting the issue
body and the crate texts into lowercase ASCII words, digits and
underscores and comparing contiguous runs with Python
`SequenceMatcher(autojunk=False)` found two matching runs of four
or more tokens. One is the trait signature, the other is
“implements std io read”. The former corresponds to the explicitly
licensed `ReadUnicode` method with the trait name reversed, visibility
omitted and return type unqualified. The four combinations describe
the same input and output types in different prose. Select MIT for
the implementation and keep the original discussion credit. This
selection does not treat arbitrary issue comments as contributions.

## granit-parser

The [April 2015 yaml-cpp header](https://github.com/jbeder/yaml-cpp/blob/b43db54810846ec0e150d9d04c5b47c5cd9e8029/test/specexamples.h)
has SHA-256 `49cb8a436a32a8d66c6d969792558cb8d95c021b606c7d3716b9f5fbd9f27390`.
After concatenating adjacent C++ strings, decoding escapes in both
languages and resolving the three aliases, **all 112 identifiers,
values and their order** match the [May 2015 Rust import](https://github.com/chyh1990/yaml-rust/blob/c5c9f93fa614047aa1a2353338dc2df9102f82be/tests/specexamples.rs.inc)
when identifier case is folded. All remain in the current file.
There are also 97 matching names between the [C++ handler tests](https://github.com/jbeder/yaml-cpp/blob/b43db54810846ec0e150d9d04c5b47c5cd9e8029/test/integration/handler_spec_test.cpp)
and the crate's `tests/spec_test.rs.inc` after dropping the Rust
`test_` prefix, ignoring case and removing separators. Preserve
[Jesse Beder's MIT notice](https://github.com/jbeder/yaml-cpp/blob/b43db54810846ec0e150d9d04c5b47c5cd9e8029/LICENSE).

The [May 2026 addition](https://github.com/bourumir-wyngs/granit-parser/commit/2513e3691763c8eacb6e044e34ca651191037d57)
matches the entire current fixture file, SHA-256
`88665ee7fe2d88766ca7422d0f199aff57d9adb8f33d340d59c3e6666397002f`.
The other eight constants have these independent comparisons.

| Cases | Software fixtures and differences |
| --- | --- |
| 2.19 through 2.22 | [yaml-cpp 2020](https://github.com/jbeder/yaml-cpp/blob/4b98aedc16a6cd6362e0601e9e7df63abe136d3c/test/specexamples.h) matches after dropping final line feeds and lowercasing `.NaN` in 2.20. The MIT file matches 2015. |
| 5.1 and 5.10 | [PyYAML 2015](https://github.com/yaml/pyyaml/tree/2c225b29fc6daeb343b65d0ca30ba1c7ad297c77/tests/data) files `spec-05-01-utf8.data` and `spec-05-10.data` match except for a final line feed. Keep [Kirill Simonov's MIT terms](https://github.com/yaml/pyyaml/blob/2c225b29fc6daeb343b65d0ca30ba1c7ad297c77/LICENSE). |
| 5.9 | [27NA](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/src/27NA.yaml) matches after removing the terminal line feed. Preserve the suite MIT notice. |
| 5.2 | PyYAML's `spec-05-02-utf8.data` tests the same misplaced byte order mark using comments. The [December yaml-cpp fixture](https://github.com/jbeder/yaml-cpp/blob/eccc4b1075e26f92df7d43cb585988867e65fbb5/test/specexamples.h) differs by a line break after the marker. It is later corroboration only. The Rust case consists of the marker and two short diagnostic labels in a sequence. |

Select the software grants for the encoded parser inputs and test
harness. Retain all [inherited notices](https://github.com/bourumir-wyngs/granit-parser/blob/2513e3691763c8eacb6e044e34ca651191037d57/LICENSE)
including the modification credit. This relies on the separate
distribution of the fixtures as MIT software and distinguishes
the short syntax examples from specification prose. The grants
do not authorize republishing an edited YAML specification. The
document's [own copying terms](https://yaml.org/spec/1.2.1/) and the
[open clarification request](https://github.com/yaml/yaml-spec/issues/333)
remain separate. Revisit this scope if distributing specification
text or if the original authors clarify restrictions on test inputs.

## petgraph

Retain the [prior evidence](cargo-ports-followup.md#unresolved-sources)
for NetworkX (BSD-3-Clause), Neo4j (MIT) and the SCC reference.
The SCC comment cites James Lawson's traversal explanation.
The implementation uses a postorder iterator. No answer text
or stack-marker example is reproduced.

The two flow test files have the same first six edge lists. Together
they describe 47 distinct positions per file. Each list is the
lexicographically sorted sequence of unique numerical triples.
For each graph, enumerating every vertex subset containing the
source and excluding the sink and minimizing the capacity of outgoing
edges gives the following independent checks.

| Example | Edge count | One minimum cut, source side | Capacity |
| --- | ---: | --- | ---: |
| Downey | 5 | 0 | 5 |
| Brilliant | 7 | 0 | 7 |
| CP-Algorithms | 9 | 0, 1, 2 | 10 |
| Programiz | 7 | 0, 1, 3 | 5 |
| Unlabeled case | 10 | 0, 1, 2, 4 | 23 |
| Medium | 9 | 0, 2 | 19 |

The [2023 CP-Algorithms matrices](https://github.com/cp-algorithms/cp-algorithms/blob/0b231a6f40847151deeb3d1f9fc24ba18e9ac49e/test/data/flow_networks.h#L23-L57)
also yield the third and fifth lists by relabeling vertices in order
as `0,1,3,4,2,5` and `0,1,3,2,4,5` respectively. The
[Downey article](https://github.com/tcdowney/downey-io-jekyll/blob/6ff5f89abf689eca52239a352532e267723cac4b/blog/_posts/2019-06-25-max-flow-ford-fulkerson-algorithm-explanation.md)
uses illustrated explanations. The Rust files contain references,
numerical graphs and assertions in local test code. The comparison
to Fiset's graph in the [previous review](cargo-ports-resolution.md#five-sources-still-requiring-evidence)
also reproduces the nine-edge set of the final example.
Medium, Brilliant and Programiz again returned HTTP 403. No grant
for their articles or images has been established.

The source selection treats the graph relations and computed answers
as mathematical test data. The sorted triples preserve neither visual
layout nor expository text. The examples come from separate references
and the tests use a uniform order determined by vertex numbers.
This distinction follows [17 USC §102(b)](https://www.govinfo.gov/content/pkg/USCODE-2023-title17/html/USCODE-2023-title17-chap1-sec102.htm)
and accounts for possible protection of [technical representations](https://www.gesetze-im-internet.de/urhg/__2.html)
and [original arrangements](https://www.gesetze-im-internet.de/urhg/__4.html).
It does not license a diagram, a creative compilation or other
material outside those numerical inputs.

## Two unresolved permissions

- **memchr**. The [specific Astral tree](https://github.com/astral-sh/.github/tree/c5187e200db51bfe11d56e13053d29bd3793fdd8)
  has three files. Neither the code of conduct nor the security
  policy grants permission for AI_POLICY.md. The [original PR](https://github.com/astral-sh/.github/pull/1)
  and [review suggestion](https://github.com/astral-sh/.github/pull/1#discussion_r2931871731)
  identify Zanie Blue and Geoffrey Thomas. The adopted text matches
  [the co-authored revision](https://github.com/astral-sh/.github/blob/86a9ffe5ef40cd213c4b85bb80bf5811e759a5cc/AI_POLICY.md)
  byte for byte in the referenced upstream tree. Comparing lowercase
  words with the memchr adaptation finds common runs of 35, 48
  and 57 tokens. Replacing just the opening sentence would leave
  substantial shared prose. Obtain terms for the policy or exclude
  that file in a newly verified source kit.
- **zerocopy**. The [crosvm call](https://github.com/google/crosvm/blob/69f4a632f1acbd7bc720042b9a5a46e8e81063ea/devices/src/virtio/wl.rs#L317)
  matches the example on the date of the [feedback](https://github.com/google/zerocopy/discussions/1288#discussioncomment-9476006).
  The public method still used `AsBytes` at that point. Daniel
  Verkamp's [subsequent change](https://github.com/google/crosvm/blob/f20af151e2aaa9c384ad7ceada720702e25ffcc2/devices/src/virtio/descriptor_utils.rs#L537)
  matches the quoted signature with `Immutable + IntoBytes`.
  Preserve the [ChromiumOS BSD notice](https://github.com/google/crosvm/blob/f20af151e2aaa9c384ad7ceada720702e25ffcc2/LICENSE)
  for those fragments. The [contribution process at the time](https://github.com/google/zerocopy/blob/deca4b8f091c7136b56082e102ada0cdf0906f94/CONTRIBUTING.md)
  calls for a contributor agreement and review. A later commit in
  crosvm does not establish a grant for prose posted to zerocopy.
  Resolve the participant's introductory and closing sentences or
  replace the quotation in the test while retaining the regression.

No upstream permission requests, source exclusions or rebuilt
packages are part of this review.
