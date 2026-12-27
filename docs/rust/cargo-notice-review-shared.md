# Shared Cargo notice texts at e1b3b728

**Thirty additional Cargo records use the same MIT file and two forms of
the Apache license.** All 344 notice occurrences matched the original
bytes. Two Linux rows need a closer look at attribution. The `fastrand`
excerpt links to an answer without naming its author or identifying the
revision. The `polling` row omits a source reference even though the
upstream copyright header is present elsewhere in the package.

This comparison covers [the e1b3b728 archives](candidate-e1b3b728.sha256).
It records source evidence only. All 30 packaged Cargo conclusions remain
`NOASSERTION`. The findings leave the applicable terms for adaptations,
linkage and distribution decisions open.

## Linux attribution findings

### The multiplication helper in fastrand

Both Linux targets include [fastrand 2.5.0](https://static.crates.io/crates/fastrand/fastrand-2.5.0.crate).
The [source of `mul_high_u128`](https://github.com/smol-rs/fastrand/blob/7a1cc2c69ebde6cb3442809213db3fe19a2cb0ba/src/lib.rs#L236-L245)
identifies an adaptation of [Stack Overflow answer 28904636](https://stackoverflow.com/a/28904636).
Each notice ZIP contains the 58-byte comment at zero-based offset 7,000.
Neither ZIP names [craigster0](https://stackoverflow.com/users/643888/craigster0),
the answer's author. The `fastrand` row supplies no Creative Commons reference.

The [18 June 2020 change](https://github.com/smol-rs/fastrand/commit/18761a2d57410937df6e8d4c10dd7969ba03cf65)
added that link and changed the carry calculation. The 454 bytes from
`fn mul_high_u128` through the closing brace in [that version](https://github.com/smol-rs/fastrand/blob/18761a2d57410937df6e8d4c10dd7969ba03cf65/src/lib.rs#L194-L203)
match the packaged crate. The [first answer revision](https://stackoverflow.com/revisions/28904636/1)
from 6 March 2015 was the only revision available at that time. The
[revision metadata](https://api.stackexchange.com/2.3/posts/28904636/revisions?site=stackoverflow)
identifies it as CC BY-SA 3.0. The second revision dates to 25 June 2021
and carries CC BY-SA 4.0. The four code blocks match across both answer
revisions. See [Stack Overflow's revision guidance](https://stackoverflow.com/help/licensing).

Record the author, first revision, source license as reported by Stack
Overflow and the Rust adaptation alongside the existing link. This
identifies the answer's provenance without assigning its license to
the Rust implementation.

| Input | SHA-256 |
| --- | --- |
| `fastrand-2.5.0.crate` | `da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223` |
| `src/lib.rs` | `858da6a3831589762ec2214df3f8e8b09a1262708fb08072f1cf13c1260d6ce1` |
| 454-byte function | `32d7ad315b0e231440429547ad019272b797956557a5b0b478c3491e99f3f33b` |
| Packaged comment | `7006c9e2b71285a72f69573d81d6695b3d03aa406b1286f6165bb8e9684b5cc4` |

The same crate's [iterator sampler](https://github.com/smol-rs/fastrand/blob/7a1cc2c69ebde6cb3442809213db3fe19a2cb0ba/src/lib.rs#L437-L464)
links to moving Rand documentation. Its four comment lines 444–447 match
[Rand 0.8.5 lines 471–474](https://github.com/rust-random/rand/blob/937320cbfeebd4352a23086d9c6e68f067f74644/src/seq/mod.rs#L466-L488)
exactly. Both Linux ZIPs retain [that MIT file](https://github.com/rust-random/rand/blob/937320cbfeebd4352a23086d9c6e68f067f74644/LICENSE-MIT)
under `rand 0.10.4`, SHA-256 `209fbbe0ad52d9235e37badf9cadfe4dbdc87203179c0899e738b39ade42177b`.
The original donor version remains uncertain.

### The Windows source file in the Linux polling crate

Only the two Linux manifests include
[polling 3.11.0](https://static.crates.io/crates/polling/polling-3.11.0.crate).
Its archive includes a [Windows timeout conversion](https://github.com/smol-rs/polling/blob/f404d08dd2a61994ac5fe0ed663bc051bd94c053/src/iocp/mod.rs#L1335-L1351)
that explicitly credits [the Rust standard library](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/src/libstd/sys/windows/mod.rs#L240-L260).
The seven comment lines inside the two functions match for 360 bytes.
Neither Linux ZIP includes the 139-byte citation at offset 42,812 in
`src/iocp/mod.rs` (SHA-256 `bc70c3ea496600efc8a92465a39996ffea2ccd22ed4a18af9055b1d75d3b5c61`).

The [original 2014 Rust header](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/src/libstd/sys/windows/mod.rs#L1-L9)
already occurs in all four ZIPs under excerpt SHA-256
`3b7df402160fc95c1ec4d256f720da6b75b1c5c69ad6826acfa5f096e349a42c`.
The `polling` row does not reference it. Preserve the citation with the
association to those 466 bytes. This finding concerns the source archive.
It makes no claim that Linux compiled the Windows module.

## Other source observations

- [async-signal 0.2.14](https://github.com/smol-rs/async-signal/blob/d750e57adccbd90c4c4e93d184aeabcf5b22f057/src/lib.rs#L190-L269)
  preserves a link to a moving Rustix branch. Twenty-seven signal names
  and their POSIX constants match [Rustix 0.36.17](https://github.com/bytecodealliance/rustix/blob/76c998caed1c988c34a77f9b2c41b29f639a6ed7/src/backend/linux_raw/process/types.rs#L81-L161).
  Its [MIT file](https://github.com/bytecodealliance/rustix/blob/76c998caed1c988c34a77f9b2c41b29f639a6ed7/LICENSE-MIT)
  matches the shared text below. The comparison cannot identify a unique donor.
- All four ZIPs preserve the [Alexander Huszagh credit](https://github.com/serde-rs/json/blob/20572a6d066958542d79cdd6cf1a7cd9f0c8e1f8/src/lexical/mod.rs#L1-L9)
  in `serde_json`. The same 61-byte reference to `rust-lexical` occurs at
  25 source locations. One stored excerpt covers these repetitions.
- Both `syn` versions include six ranges referring to the derivation of
  parser cursors or test failures, plus their README excerpt. The word
  “derived” in these ranges concerns parser state.
- The [once_cell source](https://github.com/matklad/once_cell/blob/80fe900b21f6d76c1a2ed74d3343e8a3a88c46d0/src/imp_std.rs#L241-L255)
  names `sptr` in a separate comment. The two retained excerpts in this
  file describe the Rust standard library. The [async-process test file](https://github.com/smol-rs/async-process/blob/81112a911898d607d176d37b85f56a1da0061455/tests/std.rs#L1)
  also credits standard library tests outside the indexed ranges. The
  [event-listener-strategy source](https://github.com/smol-rs/event-listener-strategy/blob/f533c437e8a6561e9b625c3ee036a8ea7d19375c/src/lib.rs#L1)
  spells its identifier `SPDX-Licenser-Identifier`. Keep that spelling
  when checking the original. The indexed excerpt comes from its README.

## Shared license files and selection

I excluded the [first 33 records](cargo-notice-review-982ec3a9.md#evidence-and-scope),
including the [seven follow-up records](cargo-notice-review-e1b3b728.md).
Of the remaining 238 keys, 31 had no protocol grants or source changes
listed in `modifiedSources` and supplied exactly the two direct files
`LICENSE-MIT` and `LICENSE-APACHE` matching the references below. Limiting
the comparison to 128 files per crate left 30 keys. The larger
`serde-saphyr 2.2.0` archive contains 634 files and remains outside this pass.

| Reference at the package revision | Bytes | Crates | SHA-256 |
| --- | ---: | ---: | --- |
| [MIT](../../rust/audit/notices/accesskit-MIT) | 1,023 | 30 | `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3` |
| [Apache with appendix](../../rust/audit/notices/unicode-bidi-LICENSE-APACHE) | 10,847 | 17 | `a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2` |
| [Apache through end of terms](../../rust/audit/notices/accesskit-Apache-2.0) | 9,723 | 13 | `62c7a1e35f56406896d7aa7ca52d0cc0d272ac022b5d2796e7d6905db8a3636a` |

The MIT file starts at the permission paragraph. It has no title or
named copyright line. After collapsing whitespace, its text matches
the [SPDX MIT template](https://github.com/spdx/license-list-data/blob/v3.27.0/text/MIT.txt)
from that paragraph onward. Both Apache files agree through the end
of the terms. Only the longer file includes the application appendix.
After whitespace normalization it matches the [Apache original](https://www.apache.org/licenses/LICENSE-2.0.txt).
The digest and archive comparisons use the unmodified bytes.

| Apache file | Targets | Cargo names and versions |
| --- | --- | --- |
| With appendix | Both Linux targets | async-channel 2.5.0, async-executor 1.14.1, async-io 2.6.0, async-lock 3.5.0, async-process 2.5.0, async-signal 0.2.14, async-task 4.7.1, blocking 1.7.0, concurrent-queue 2.5.0, event-listener 5.4.2, event-listener-strategy 0.5.4, fastrand 2.5.0, piper 0.2.5, polling 3.11.0 |
| With appendix | All four | displaydoc 0.2.7, once_cell 1.21.4, rustc-hash 1.1.0 |
| Through end of terms | Both Linux targets | async-trait 0.1.92, serde_repr 0.1.21, thiserror 1.0.69 |
| Through end of terms | All four | itoa 1.0.19, proc-macro2 1.0.107, quote 1.0.47, rustversion 1.0.23, serde 1.0.229, serde_derive 1.0.229, serde_json 1.0.154, syn 2.0.119, syn 3.0.10, thiserror 2.0.21 |

## Verification record

I checked both Cargo manifests per crate. The two manifests in
`rustc-hash 1.1.0` use the older `Apache-2.0/MIT` spelling. The packaged
declarations use `Apache-2.0 OR MIT` for 14 keys and `MIT OR Apache-2.0`
for 16. The recorded top-level selection is MIT for all 30.

The authenticated `windows-x64-sources.tar` supplied all 30 original
archives. The lockfile checksums at `e1b3b728` and compiler tree digests
matched across 1,085 files. All 60 direct files matched the pinned
[reference comparison](../../tools/rust-qa/prototype/offline/notice-reference-matches.md).
The 88 attributed ranges in 70 files yielded 29 distinct excerpt hashes.
Twenty-eight README ranges account for six of those hashes.

I checked the original Linux and Windows portable archives against the
[file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
and packaged SPDX records. The review's SHA-256 is
`e46da8169f445fa3ea9a3645a891a7c121def44d1a858a0e9c54679c105bc201`.
The [reference matches](../../tools/rust-qa/prototype/offline/notice-reference-matches.md)
report has SHA-256 `c3ac990e835b3cdcd2f85823a2bb90761bdfcf3ec7fbc93b15d7addd4032daaf`.
Both ARM64 targets are experimental. The comparison reads archive bytes only.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences |
| --- | ---: | ---: | ---: |
| Each Linux target | 30 | 115 | 88 |
| Each Windows target | 13 | 57 | 60 |
| All four | 86 | 344 | 296 |

Each key had the same manifest row hash across its applicable targets.
The [30-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `763cc098f2cc2dbe595073d6f02165b3f5d116df752f209c46ee05d07991b72d`.
