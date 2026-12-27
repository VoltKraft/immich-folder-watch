# Shared Apache files and distinct MIT credits at e9d077f7

**All 714 notice occurrences for 41 additional Cargo records matched the
original bytes.** Two rows have source references outside the packaged
excerpts. The Linux clipboard crate identifies a C implementation and
separately cites a Wayland test helper. The RenderDoc bindings on all
four targets identify an upstream header through their generator.

This review covers [the e9d077f7 archives](candidate-e9d077f7.sha256).
It records source attribution, including gaps in the notice inventory.
It leaves the applicability of the upstream terms and distribution
decisions open. The 41 packaged SPDX conclusions remain `NOASSERTION`.

## Linux clipboard sources

The [wl-clipboard-rs 0.9.5 archive](https://static.crates.io/crates/wl-clipboard-rs/wl-clipboard-rs-0.9.5.crate)
appears in both Linux inventories. The two excerpts in its row describe
copying clipboard data in `src/copy.rs`. Neither identifies the source of
the [public text classifier](https://github.com/YaLTeR/wl-clipboard-rs/blob/16b63adcbd2191a8c29c2a467342fc24b4ea82dc/src/utils.rs#L33-L52).
Lines 34–35 of `src/utils.rs` identify the exact
[wl-clipboard C function](https://github.com/bugaevc/wl-clipboard/blob/e8082035dafe0241739d7f7d16f7ecfd2ce06172/src/util/string.c#L24-L55).
The Rust and C functions share three equality tests, the `text/` prefix,
the `json` substring and five suffix tests. The C function adds special
cases for PGP and SSH keys.

The [C file header](https://github.com/bugaevc/wl-clipboard/blob/e8082035dafe0241739d7f7d16f7ecfd2ce06172/src/util/string.c#L1-L17)
credits Sergey Bugaev for 2018–2025 and identifies GPL version 3 or later.
Neither Linux notice ZIP contains the cited revision, that name, the
header or the complete [upstream COPYING file](https://github.com/bugaevc/wl-clipboard/blob/e8082035dafe0241739d7f7d16f7ecfd2ce06172/COPYING).
Keep the source citation and the comparison with C available for review.
The comparison establishes no license assignment for the Rust function.

| Input | SHA-256 |
| --- | --- |
| `wl-clipboard-rs-0.9.5.crate` | `959c7ac3b8afde864f7a7448ac16f29b2b83350b7eccbf77fb781c3999aa6848` |
| `src/utils.rs` in the crate and at its recorded revision | `24f9ef43e7b3f5adc374720edd5639ff34779b0f60373e08f290ac17d688d39e` |
| 145-byte citation at zero-based offset 1,099 | `df8c164fbacf59807c9deb48fd08473549b252be83440e5fa28b200844bc844b` |
| C file | `45ecb7af3c58a0fce15c8a29df7ff17457392dcd73e9ada4f821c7c9c7d1f813` |
| First 732 bytes of the C file, including the final LF of line 17 | `05be744c90dabf2c29564f71d17c98cc9c30f9910d60b6ff199ee547666c6c6d` |
| `COPYING` at the cited revision | `0ae0485a5bd37a63e63603596417e4eb0e653334fa6c7f932ca3a0e85d4af227` |

The crate's [test module](https://github.com/YaLTeR/wl-clipboard-rs/blob/16b63adcbd2191a8c29c2a467342fc24b4ea82dc/src/lib.rs#L151-L158)
has a separate [source link on line 115](https://github.com/YaLTeR/wl-clipboard-rs/blob/16b63adcbd2191a8c29c2a467342fc24b4ea82dc/src/tests/mod.rs#L115-L134).
Lines 117–134 match the [Wayland test macro](https://github.com/Smithay/wayland-rs/blob/90a9ad1f8f1fdef72e96d3c48bdb76b53a7722ff/wayland-tests/tests/helpers/mod.rs#L151-L168)
byte for byte after replacing `$crate::helpers::ways::` with
`wayland_server::`. Both Linux ZIPs retain the 1,056 bytes of the
[Wayland MIT file](https://github.com/Smithay/wayland-rs/blob/90a9ad1f8f1fdef72e96d3c48bdb76b53a7722ff/LICENSE.txt)
under `crates/dlib-0.5.3/LICENSE.txt`, SHA-256
`10e5daea68c3ab7da6468ea51860e9d4ac87ea6a9a2d34127beff17b7193b618`.
Neither ZIP associates that file with the clipboard tests or contains the
cited Wayland revision.

## Generated RenderDoc bindings on all four targets

The [renderdoc-sys 1.1.0 generator](https://github.com/ebkalderon/renderdoc-rs/blob/0276afc3686dd3ee9475798ed8ab89026d74143d/renderdoc-sys/generate_bindings.sh#L11-L26)
fetches `renderdoc_app.h` from the moving `v1.x` branch. The crate's
`src/bindings.rs` matches the [2 March 2024 update](https://github.com/ebkalderon/renderdoc-rs/commit/8d13f73bb3c79812b435bd1b33b100569178d245).
The [last header revision before that update](https://github.com/baldurk/renderdoc/blob/9f4f0e6aa16e78e1a541afabbcf05fc271524d3a/renderdoc/api/app/renderdoc_app.h)
and the generated file have the same 101 `eRENDERDOC_` names and integer
values and the same 32 `pRENDERDOC_` names. The generator does not pin the
input, so this comparison cannot establish a unique revision.

The [header's MIT notice](https://github.com/baldurk/renderdoc/blob/9f4f0e6aa16e78e1a541afabbcf05fc271524d3a/renderdoc/api/app/renderdoc_app.h#L1-L23)
credits Baldur Karlsson for 2019–2024. The crate's own MIT file credits
Eyal Kalderon for 2022. Its only packaged excerpt comes from the README.
None of the four notice ZIPs contains the upstream header notice,
Baldur Karlsson's name or the filename `renderdoc_app.h`.

| Input | SHA-256 |
| --- | --- |
| Generated bindings, 28,744 bytes | `569879885b276b2aa6b1b54ac7dfa050c76a0feb68dc916267552d60c922cb21` |
| Comparison header, 31,606 bytes | `0ab27bfa81235ebfc8f4c48111399ea81477eb4f77665e6209c9247daee91b94` |
| First 1,307 bytes through line 23 | `1410e9b8095eb672d8999a5bd8cc8f60512d90ce7d325c289d4629ac38ee00f8` |

## Credits preserved in the packages

The 41 identical [Apache files](../../rust/audit/notices/unicode-bidi-LICENSE-APACHE)
each have 10,847 bytes and SHA-256
`a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2`.
After folding whitespace they match the [Apache original](https://www.apache.org/licenses/LICENSE-2.0.txt).
The 26 distinct MIT files match the [SPDX MIT text](https://github.com/spdx/license-list-data/blob/v3.27.0/text/MIT.txt)
from the permission paragraph onward after folding whitespace. All
package comparisons used the original bytes, including the credit lines.

- `either`, `equivalent`, `fixedbitset`, `indexmap` and `itertools` supply
  years without a named holder. The `signal-hook-registry` credit to
  tokio-jsonrpc developers matches the [upstream file](https://github.com/vorner/signal-hook/blob/4d5fd6a6663be38e70774e4ac733d65916c70951/LICENSE-MIT).
- `lock_api`, `parking_lot` and `parking_lot_core` retain the Rust Project
  Developers in their MIT files and Amanieu d'Antras in 31 source files.
  Three `find-msvc-tools` excerpts retain the winapi-rs developer credits.
- Each `hashbrown` version retains the doubled fragment marker in its
  reference to [Sean Eron Anderson's algorithm](https://graphics.stanford.edu/~seander/bithacks.html#ValueInWord).
  All targets retain `cc`'s reference to the [Rust linker helper](https://github.com/rust-lang/rust/blob/5db81020006d2920fc9c62ffc0f4322f90bffa04/compiler/rustc_codegen_ssa/src/back/linker.rs#L27-L38)
  and `png`'s reference to the [stb Paeth predictor](https://github.com/nothings/stb/blob/5c205738c191bcb0abc65c4febfa9bd25ff35234/stb_image.h#L4657-L4668).

## Selection and verification

The 271 open Cargo keys match those at `e1b3b728`. Excluding the
[first 33](cargo-notice-review-982ec3a9.md#evidence-and-scope), including
[the seven follow-ups](cargo-notice-review-e1b3b728.md), and the
[previous 30](cargo-notice-review-shared.md#shared-license-files-and-selection)
left 208. Of those, 48 had exactly one full-file reference match, the
Apache file above. Requiring exactly two direct files named `LICENSE-APACHE`
and `LICENSE-MIT` left 41. The remaining 167 keys fall outside these groups.

| Targets | Cargo names and versions |
| --- | --- |
| Both Linux targets only | crossbeam-utils 0.8.23, errno 0.3.15, fixedbitset 0.5.9, hashbrown 0.15.5, openssl-probe 0.2.2, scoped-tls 1.0.1, signal-hook-registry 1.4.8, wl-clipboard-rs 0.9.5 |
| All four | ahash 0.8.12, arrayvec 0.7.8, autocfg 1.5.1, bitflags 2.13.2, cc 1.11.3, cfg-if 1.0.5, either 1.19.0, equivalent 1.0.3, find-msvc-tools 0.1.15, flate2 1.1.11, form_urlencoded 1.2.2, hashbrown 0.16.1, hashbrown 0.17.1, httparse 1.10.1, idna 1.1.0, idna_adapter 1.2.2, indexmap 2.14.2, itertools 0.15.0, lock_api 0.4.14, log 0.4.35, num-traits 0.2.19, parking_lot 0.12.5, parking_lot_core 0.9.12, percent-encoding 2.3.2, pkg-config 0.3.34, png 0.18.1, renderdoc-sys 1.1.0, smallvec 1.16.6, socket2 0.6.5, stable_deref_trait 1.2.1, url 2.5.8, uuid 1.29.3, version_check 0.9.5 |

I checked both Cargo manifests per crate. The original manifests for
`cc`, `find-msvc-tools` and `wl-clipboard-rs` inherit the workspace license.
`scoped-tls` and `version_check` use the older `MIT/Apache-2.0` spelling.
The package records 36 declarations of `MIT OR Apache-2.0` and five of
`Apache-2.0 OR MIT`. All 41 record MIT as the top-level selection.

The authenticated `windows-x64-sources.tar` supplied all 41 original
archives. The checksums matched the revision's Cargo lockfiles. The
compiler tree digests matched across 1,055 files. I compared the portable
manifest and SPDX records, direct files and referenced bytes against the
[file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
and [reference matches](../../tools/rust-qa/prototype/offline/notice-reference-matches.md).
The 168 source ranges in 139 files yielded 97 distinct excerpt hashes.
Both ARM64 targets are experimental. These checks cover archive bytes only.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences |
| --- | ---: | ---: | ---: |
| Each Linux target | 41 | 197 | 168 |
| Each Windows target | 33 | 160 | 145 |
| All four | 148 | 714 | 626 |

| Record | SHA-256 |
| --- | --- |
| `notice-files-01.json` | `9b85755d3fd519b35b5472d4b4a2cf85f5575e5c7d5a715ba92a9ce1e57f24e8` |
| `notice-reference-01/matches.json` | `2e751e5570b1aefba6937e4124025d1cbf969b5fd03e6fa01e227e0644049f34` |
| [41-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories) | `780ff9877bba661a8ebda5f302e2bec500f5e2b71ba8d5c6f05271a031167e1d` |
