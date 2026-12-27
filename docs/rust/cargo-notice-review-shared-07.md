# Additional credits beside the shared Apache file at e9d077f7

**All 760 indexed notice occurrences for these 17 Cargo records matched
their originals.** The [four portable archives](candidate-e9d077f7.sha256)
omit a separate author credit from 24 ring generators. One of those
credits also refers to redistribution. Further source references occur
outside the indexed ranges in Rustix and three sets of tests.

The selections now account for all 271 open Cargo keys. This counts
records only. All 17 packaged SPDX conclusions in this group remain
`NOASSERTION`. The comparisons leave linkage, the terms applicable to each
adaptation and distribution decisions open.

## Separate credits in ring 0.17.14

The [source archive](https://static.crates.io/crates/ring/ring-0.17.14.crate)
has SHA-256 `a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7`.
The indexed headers include the OpenSSL Project copyright and Apache
notice. In 24 Perl generators the name **Andy Polyakov** appears in a
separate block after that header. None of the four ZIPs contains the
surname. Each target's `generatedFrom` map references seven distinct
generators with that byline.

| Credit in the original | Occurrences | Bytes per block | SHA-256 |
| --- | ---: | ---: | --- |
| [Two-line byline](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/aes/asm/aesni-x86_64.pl#L18-L19) | 23 | 74 | `6d8f4f55939ca84450f00c71a9728b28b4de0fffc9dde570e140b1f376b8ad62` |
| [Byline and redistribution reference](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/sha/asm/sha512-x86_64.pl#L18-L20) | 1 | 177 | `bd0306f3deb8837610de31b4d9aa610d6c270af6887fc54f1f19d5767ce47cc7` |

Both x64 candidate lists include three further generators with Intel
contribution credits. The following ranges use zero-based offsets and
include the final LF. None of the four ZIPs retains these passages.

| Source lines | Offset + bytes | Credit |
| --- | --- | --- |
| [aesni-x86_64.pl 1048–1051](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/aes/asm/aesni-x86_64.pl#L1048-L1051) | 31656 + 91 | Huang Ying, Vinodh Gopal and Kahraman Akdemir |
| [aesni-gcm-x86_64.pl 33–35](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/aes/asm/aesni-gcm-x86_64.pl#L33-L35) | 1312 + 203 | Ilya Albrekht and Max Locktyukhin |
| [x86_64-mont5.pl 1347–1349](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/bn/asm/x86_64-mont5.pl#L1347-L1349) and [2745–2747](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/bn/asm/x86_64-mont5.pl#L2745-L2747) | First occurrence 31473 + 145 | Shay Gueron, Vlad Krasnov, Erdinc Ozturk, James Guilford and Vinodh Gopal |

The packages name Gueron and Krasnov in the separate P-256 credits.
The [AES suggestions](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/aes/asm/aesni-x86_64.pl#L567)
and Krasnov's [ARM](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/cipher/asm/chacha20_poly1305_armv8.pl#L19)
and [x64](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/cipher/asm/chacha20_poly1305_x86_64.pl#L19)
author lines are outside those excerpts. The [fallback source](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/src/aead/gcm/fallback.rs#L16-L23)
also cites BoringSSL, BearSSL notes and a presentation outside its header.
By contrast, the [Fangming Fang and Samuel Lee attribution](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/crypto/fipsmodule/aes/asm/aesv8-gcm-armv8.pl#L18-L20)
and the separate [Fiat authors](rw02-combined-notices.md#fiat-authors-for-ring-01714)
are present. The 648 Fiat bytes match both the pinned repository file and
the [upstream list](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/third_party/fiat/AUTHORS).

## Rustix and test sources

Both Linux targets include Rustix [0.38.44](https://github.com/bytecodealliance/rustix/blob/acf4a284ea893efa93953e1ff2f2f0ab00be1cdc/src/path/arg.rs#L1041-L1088)
and [1.1.6](https://github.com/bytecodealliance/rustix/blob/4a563ad698b2c20ff848515821023d2265a788d0/src/path/arg.rs#L963-L1025).
Each version cites the [same Rust standard library function](https://github.com/rust-lang/rust/blob/a00f8ba7fcac1b27341679c51bf5a3271fa82df3/library/std/src/sys/common/small_c_string.rs#L26-L45)
twice in `src/path/arg.rs`. The 152-byte citations start at offsets 25,364
and 22,767 respectively. The 160-byte citations start at 27,196 and
24,939. Neither ZIP includes that revision. Both Rustix MIT files match
the [cited revision's MIT file](https://github.com/rust-lang/rust/blob/a00f8ba7fcac1b27341679c51bf5a3271fa82df3/LICENSE-MIT).

The [Rustls 0.23.46 tests](https://github.com/rustls/rustls/blob/f04804fa13341a9b1dc02b5d1dd8a746f2c4b7fb/rustls/src/crypto/ring/quic.rs#L453-L510)
cite a [picoquic test](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c#L1537-L1606)
at offsets 15,602 and 17,267. Both Rust tests share the 32-byte test
input, sequence number and two text constants with the C test. The
[1,079-byte header](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c#L1-L20)
names Christian Huitema and credits Private Octopus, Inc. for 2020.
No notice ZIP contains that header, either name or the cited revision.
This identifies test data provenance only.

The two Linux ZIPs retain petgraph's [Graphosaurus image notice](https://github.com/petgraph/petgraph/blob/162903562ce5b00cdba390a0d9c1bb80f1c75bf5/assets/images/LICENSE.md),
including its CC BY-SA 4.0 reference and CRLF bytes. They omit the same
129-byte example citation in [dinics.rs](https://github.com/petgraph/petgraph/blob/162903562ce5b00cdba390a0d9c1bb80f1c75bf5/tests/dinics.rs#L115)
and [ford_fulkerson.rs](https://github.com/petgraph/petgraph/blob/162903562ce5b00cdba390a0d9c1bb80f1c75bf5/tests/ford_fulkerson.rs#L103).
The citation establishes the example's stated source. This review did
not identify a particular revision of the article.

## Unicode data

The [segmentation tests](https://github.com/unicode-rs/unicode-segmentation/blob/66a032fd8d667bc47ac5b640b151dff3f5356d07/tests/testdata/mod.rs)
identify three Unicode 17 source files. I decoded the Rust strings,
joined each expected list to check its input and compared the lists as
multisets with the segments between break markers in each source. For
graphemes I combined `TEST_SAME` and the first result of `TEST_DIFF`.
All 3,222 cases matched, including repeated examples.

| Unicode 17 input | Cases | SHA-256 |
| --- | ---: | --- |
| [GraphemeBreakTest.txt](https://www.unicode.org/Public/17.0.0/ucd/auxiliary/GraphemeBreakTest.txt) | 766 | `e2d134d2c52919bace503ebb6a551c1855fe1a1faec18478c78fff254a1793ec` |
| [WordBreakTest.txt](https://www.unicode.org/Public/17.0.0/ucd/auxiliary/WordBreakTest.txt) | 1,944 | `1de23a75f37904abc7d206239ee8d34f8fdf0fb4ab32a7174dfbabbde25419b2` |
| [SentenceBreakTest.txt](https://www.unicode.org/Public/17.0.0/ucd/auxiliary/SentenceBreakTest.txt) | 512 | `12cb47d028ded0c1cb8a28558f95479cbcd24559c46977015c82f3b50a1cc6e4` |

The three filenames and data headers are absent from all four ZIPs.
The 2025 Unicode credit appears separately in HarfRust's emoji table
excerpt. The [Unicode license](https://www.unicode.org/license.txt)
matches both `unicode-properties` and the [repository notice](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt)
in every ZIP. The [segmentation generator](https://github.com/unicode-rs/unicode-segmentation/blob/66a032fd8d667bc47ac5b640b151dff3f5356d07/scripts/unicode.py#L406-L462)
uses [Unicode 17](https://www.unicode.org/Public/17.0.0/ucd/ReadMe.txt).
The [width generator](https://github.com/unicode-rs/unicode-width/blob/f8c8b20d0ef0102dc4c136bcd5a1b39d2aef8a69/scripts/unicode.py#L13-L46)
and [property tables](https://github.com/unicode-rs/unicode-properties/blob/b5594806088d6492327228a74d05c881b9b3c042/src/tables.rs#L11-L17)
identify [Unicode 18](https://www.unicode.org/Public/18.0.0/ucd/ReadMe.txt).
The test comparison does not reproduce the runtime tables.

## Selection and verification

Start with the 208 keys after excluding the
[first 33](cargo-notice-review-982ec3a9.md#evidence-and-scope), including
[seven follow-ups](cargo-notice-review-e1b3b728.md), and the
[next 30](cargo-notice-review-shared.md#shared-license-files-and-selection).
Of 58 keys matching [the Apache file](../../rust/audit/notices/unicode-bidi-LICENSE-APACHE)
in the [reference report](../../tools/rust-qa/prototype/offline/notice-reference-matches.md),
remove the [41 already compared](cargo-notice-review-shared-02.md#selection-and-verification).
All 17 remaining keys have additional files. The match in ring is under
`src/polyfill/once_cell`. Seven keys also match the AccessKit MIT file,
three match the unicode-bidi MIT file and one matches the Unicode license.

| Targets | Cargo names and versions |
| --- | --- |
| Both Linux targets only | futures-lite 2.6.1, linux-raw-sys 0.12.1, linux-raw-sys 0.4.15, parking 2.2.1, petgraph 0.8.3, rustix 0.38.44, rustix 1.1.6, rustls-native-certs 0.8.5 |
| All four | atomic-waker 1.1.2, encoding_rs_io 0.1.8, euclid 0.22.14, hyper-rustls 0.27.10, ring 0.17.14, rustls 0.23.46, unicode-properties 0.1.5, unicode-segmentation 1.13.3, unicode-width 0.2.3 |

The authenticated `windows-x64-sources.tar` supplied all 17 crate archives.
Their checksums matched the revision's lockfiles. The compiler tree hashes
matched across 2,308 files. Both Cargo manifests matched the recorded
declaration per crate. The existing selections are MIT for 15 keys,
`Apache-2.0 AND ISC` for ring and `MIT AND Unicode-3.0` for unicode-properties.
The 61 direct files preserve the separate Crichton and Tokio credits in
atomic-waker and futures-lite, the Rust Project credit in parking, the
LLVM exception texts in Rustix and linux-raw-sys and the identical ISC
files in all three Rustls crates. I did not regenerate the Linux bindings.

The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
has SHA-256 `9b85755d3fd519b35b5472d4b4a2cf85f5575e5c7d5a715ba92a9ce1e57f24e8`.
The reference report has SHA-256
`2e751e5570b1aefba6937e4124025d1cbf969b5fd03e6fa01e227e0644049f34`.
The 362 ranges in 340 files yielded 141 distinct excerpts. I compared
each manifest row, SPDX record, direct file, Fiat supplement and referenced
source range with the original inputs. Both ARM64 targets are experimental.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences | Reference matches |
| --- | ---: | ---: | ---: | ---: |
| Each Linux target | 17 | 225 | 362 | 28 |
| Each Windows target | 9 | 155 | 321 | 14 |
| All four | 52 | 760 | 1,366 | 84 |

Only ring has different row hashes per target. The difference is confined
to `ringTargetSelection`. For the **17-key digest**, sort first by Cargo
key, then by target. For every applicable pair hash one UTF-8 line with
the key, two ASCII spaces, the target, two ASCII spaces, the lowercase
manifest row SHA-256 and LF. The 52 lines give
`9fa2ba49b01f15f1ddfa76113ccc985468b859eb1f86c51435bb656f7bece140`.

The other 150 keys split at `m` into [36](cargo-notice-review-shared-03.md)
and [35](cargo-notice-review-shared-05.md) before it, then
[37](cargo-notice-review-shared-04.md) and [42](cargo-notice-review-shared-06.md)
from it onward. I verified the disjoint union of all eight selections
against `openCargo`. Sorting the 271 keys and hashing each UTF-8 key with
a trailing LF gives `29e7364b5c72818e2452fcb4b213f0574e2019a38f388a62879decee877c0a66`.
The same target-aware format as above gives
`5c5518983d468817f3f9fd57eb8232c0a48f59983b062c344587b77de520045c`
for all 916 key-target pairs. This inventory check leaves earlier
source findings and any later package changes for separate review.

## Repeat comparison at 1782c07f

The [new package review](../status.md#package-checks-at-1782c07f)
retains the same 271 keys and 916 key-target pairs. Using the sorting
and line format above, the new row digest is
`4608f028c3436391f7fe7fde57e532b523a97759639710c0445f155f360e7267`.
Compared with `e9d077f7`, 126 rows across 36 keys changed. For every
key the original crate digest, declared and selected expressions,
compiler tree, protocol grants and recorded conclusion still agree.

For each `fileReview` entry compare the key, relative path and original
file digest, then the key, relative path, byte offset, length and
excerpt digest of each range. All 1,982 older file records and 2,648
ranges were retained. The [additional credits](rw02-combined-notices.md#reviewed-author-comments-and-upstream-files)
bring the totals to 2,015 file records and 2,736 ranges.
The complete `openCargo` and `fileReview` objects match those for
`78c47669` and `600e58ab`. The unresolved conclusions are unchanged.
