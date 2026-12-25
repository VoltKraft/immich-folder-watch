# ring and libm source review at 07e3a7ef

This extends the [native follow-up](cargo-native-followup.md#three-source-decisions-still-open).
It covers original source archives. It leaves the historical packages,
their SPDX documents and release decisions unchanged.

| Cargo key | Combined source decision | Primary grant | Original archive SHA-256 |
| --- | --- | --- | --- |
| `ring v0.17.14` | Apache-2.0 AND ISC AND MIT AND BSD-3-Clause AND LicenseRef-ring-public-domain | `LICENSE` | `a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7` |

## ring grant scope

Use the [original crate](https://static.crates.io/crates/ring/ring-0.17.14.crate).
All 391 files in the comparison tree matched the pinned archive.
The primary [license index](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/LICENSE)
matches SHA-256 `b3d734001a94efff3579978d953391aa7115f877657d25eb54037a43875d078a`.
The expression combines separate inputs, including optional targets.

- Retain the ISC notice in `LICENSE-other-bits`, the full Apache
  terms and support notices in `LICENSE-BoringSSL`, the individual
  ISC and Apache headers, `third_party/fiat/LICENSE` and the
  [Fiat authors](../../rust/audit/notices/ring-0.17.14-fiat-AUTHORS).
  Keep notices of modifications with modified sources. The build
  recipe has an ISC header. All 38 Perl inputs have Apache headers.
- Keep the MIT grant in `src/polyfill/once_cell/LICENSE-MIT` and
  the MIT header in `src/polyfill/slice.rs`. Preserve the original
  [generator credits](cargo-notice-review-shared-07.md#separate-credits-in-ring-01714)
  alongside the package notices. The ARM input requires the additional
  [BSD-3-Clause notice](../../rust/audit/notices/native-followup.md#arm-input-to-ring).
  Keep its non-endorsement clause.
- [LicenseRef-ring-public-domain](../../rust/audit/notices/math-resolution.md)
  records the explicit dedications for the cited inputs only.
  It does not replace the licenses on the files incorporating them.
  Keep the original citations and credits with the assembly sources
  and derived objects. The commercial rights of unrelated third
  parties and any use of trademarks remain outside this review.

## Donor checks

[Peter Schwabe](https://cryptojedi.org/crypto/#neoncrypto) identifies
the two SUPERCOP neon2 directories and the release series. The
[authors' statement on page 2](https://cryptojedi.org/papers/neoncrypto-20120320.pdf#page=2)
explicitly places the software in the public domain. The cited
[2014 BoringSSL import](https://github.com/google/boringssl/blob/de0b2026841c34193cacf5c97646b38439e13200/crypto/poly1305/poly1305_arm_asm.S)
also says so. For the unversioned ARM32 assembly attribution, compare
the [20140425 snapshot](https://github.com/floodyberry/supercop/tree/3b8d1d3985c8b1549b86c48cfdefd75248bba933/crypto_onetimeauth/poly1305/neon2)
and the [official 20261216 archive](https://bench.cr.yp.to/supercop/supercop-20261216.tar.xz)
at `8584089a94bae23ff8701c4703f8f38762288048e0536ee2a9244f2b45a120cc`.
The `implementors` files match at
`6dc52d89d91a0e954d2b4f05eb340cf82baaf5b9d836f14f7e766030be5b0430`.

For each file below, strip leading and trailing whitespace on each
line, omit empty lines and count the multiset intersection with
`crypto/poly1305/poly1305_arm_asm.S` in ring. Include comments. Count
each input separately. This establishes the source family without
assuming an exact SUPERCOP revision.

| Source | Matching lines | Total lines |
| --- | ---: | ---: |
| 20140425 addmulmod.s | 366 | 372 |
| 20140425 blocks.s | 1,153 | 1,160 |
| 20261216 addmulmod.S | 365 | 373 |
| 20261216 blocks.S | 1,150 | 1,161 |
| 2014 BoringSSL import | 1,524 | 1,527 |

The two files under `crypto/curve25519` explicitly attribute the
20141124 SUPERCOP ref10 and neon2 inputs. Compare the
[ref10 authors' software dedication](https://cryptojedi.org/papers/ed25519-20110926.pdf#page=2)
and the neon2 statement above. The four vpaes scripts credit
[Mike Hamburg's 2009 implementation](https://crypto.stanford.edu/vpaes/).
The Rust fallback's eSTREAM credit agrees with the
[original reference header](https://github.com/floodyberry/supercop/blob/3b8d1d3985c8b1549b86c48cfdefd75248bba933/crypto_stream/chacha20/e/ref/e/chacha.c#L1-L5).
The dedications concern the software. They do not license the papers.

## Reproducing the generated sources

The checks ran in scratch space on Debian 13. The
[eight namespace and integrity tests](../../tools/rust-qa/prototype/offline/assembly-regeneration.md)
passed with `IFW_ASSEMBLY_GUARD=1` and `IFW_ASSEMBLY_RUNTIME=debian-13`
in an environment allowing user and network namespaces. The restricted
shell's read-only uid_map prevented the live control there.
The repository comparison function matched the twelve x64 ELF sources
with the 07e3a7ef object record. The additional comparisons below used
a temporary extension of the isolated invocation. They are outside
the built-in twelve-file check.

For each destination use the original `build.rs` source and format
tables, lines 165–224 and 665–727. Use fresh private namespaces and
the Debian runtime allowlist for each invocation, with only the
individual generator and translator inputs mounted read-only.
Use the matching destination basename in an empty tmpfs. For each
source run Perl with the generator path, format, the extra `-fPIC`
argument only for 32-bit x86 and the output path. Use the sha512
script for the additional sha256 outputs on x86-64 and AArch64.
The 33 generators use five shared helpers under `crypto/perlasm`.
The test compared every output byte with its archived counterpart.

| Destination | Files matched |
| --- | ---: |
| x86-64 elf, macosx and nasm | 12 each |
| AArch64 linux64, ios64 and win64 | 11 each |
| 32-bit x86 elf and win32n | 5 each |
| 32-bit ARM linux32 | 7 |
| Total | 86 |

These files totaled 3,260,778 bytes. Reconstruct the three headers
under `pregenerated/ring_core_generated` separately from the seven
rename pairs, 155 symbol names, guards and prefix formatting in
`build.rs` from line 782. All three matched. This accounts for all
106 pregenerated files together with the 17 objects below.

## Windows object attribution

The packaged objects identify NASM 2.13.03 in their debug records.
The initial comparison with 2.16.03 gave three differing text bytes
across the two vpaes objects. Use the [Ubuntu 18.10 amd64 package](https://old-releases.ubuntu.com/ubuntu/pool/universe/n/nasm/nasm_2.13.03-2_amd64.deb)
at `a5890d79ff6df69812d5c9eb80dfd5d2b08211c87c8c2b41addb26f9e593c47e`
only for this isolated historical comparison. Its digest matched
the [Packages index](https://old-releases.ubuntu.com/ubuntu/dists/cosmic/universe/binary-amd64/Packages.xz),
whose digest matched [InRelease](https://old-releases.ubuntu.com/ubuntu/dists/cosmic/InRelease).
GnuPG verified the archive signature against the Ubuntu archive key
from Debian's ubuntu-keyring package. Sequoia rejected the historical
key binding under its current policy. This is a provenance comparison,
without a recommendation to install that legacy tool.

For each regenerated NASM file mount only that input, the checked NASM
prefix header and the extracted assembler alongside the isolated
runtime. Repeat the `build.rs` command with paths inside the namespace.
Set `format` to `win64` for the twelve nasm files and `win32` for
the five win32n files.

```sh
nasm -o "$object" -f "$format" -i include/ -i /crate/inputs/ -Xgnu -gcv8 "$assembly"
```

All 17 text sections (134,584 bytes) and all 33 data, unwind and
exception sections matched with their COFF flags and relocations.
The symbol string tables agreed. Differences in the symbol records
were confined to `.file` and `.debug$S`. Debug subsection types
0xf1 and 0xf3 differed. Whole object hashes therefore differ.
The comparison identifies source notices for the shipped inputs.
It does not establish exact debug paths, timestamps, final program
retention or runtime behavior.

To check the results, sort the following keys lexicographically.
Concatenate each ASCII key, a NUL and the raw SHA-256 of its value,
then take SHA-256 of the concatenation. Source and header keys are
basenames. For non-debug COFF sections use
`object-filename/section-name/data`, `/relocations` and `/flags`
for the raw section bytes, raw relocation table and little-endian
32-bit characteristics respectively. Include empty relocation tables.

| Compared set | SHA-256 |
| --- | --- |
| 86 generated sources | `32b461914c7f266916a451986be1c2f56fb92f269733f326b6bba8577502a693` |
| 3 generated headers | `6eb599c19588fb765e814597b6ec660f7140234915818ec49afc714bd51ce5cc` |
| 150 COFF entries | `2671342649ceb984e0c6c1daa23b58affbf5a57d1883f12faf08c98305a15261` |

## libm remains open for the original archive

The [Intel quotation](cargo-native-followup.md#libm-0216) is present
in [the introducing change](https://github.com/rust-lang/compiler-builtins/blob/a2f64407618e95bc8767d6dbabfa7ac0348f5bc8/libm/src/math/arch/x86/detect.rs),
versions 0.2.14 through 0.2.16 and
[the later comparison revision](https://github.com/rust-lang/compiler-builtins/blob/19269c15bda0468a92df1be1bc1edd9561fefb88/libm/src/math/arch/x86/detect.rs).
[Version 0.2.13](https://static.crates.io/crates/libm/libm-0.2.13.crate)
matches the [registry checksum](https://index.crates.io/li/bm/libm)
`c9627da5196e5d8ed0b0495e61e518847578da83483c37288316d9b2e03a7f72`.
All 179 files were free of the XSAVE phrase. The two desktop consumers
[naga 30.0.2](https://static.crates.io/crates/naga/naga-30.0.2.crate)
and [num-traits 0.2.19](https://static.crates.io/crates/num-traits/num-traits-0.2.19.crate)
declare compatible ranges starting at 0.2.6 and 0.2.0.
Downgrading would lose the 0.2.16 fixes for fminimum, fmaximum,
expm1f and roundeven documented in the crate's changelog.

A narrower future source option preserves the reference and removes
only the quotation. In a separate scratch copy of 0.2.16,
`src/math/arch/x86/detect.rs` matched SHA-256
`1595d4416936b717ab10f6010aa944f945287ff774b945e55df9efa93e70ccdf`.
Removing lines 161–165 in the [private source trial](source-kit-trial.md)
yielded `a94de845340f11fef6073b3507fdf483e681b690500515dcda4665573b306b49`.
These lines contain comments only. The [regular kits](source-kit-trial.md)
now carry the derived archive. Keep the MIT, BSD-2-Clause, SunPro
and LicenseRef-Sun-2004 terms and the original source credits for
the retained code. The reduced archive excludes the quotation.
No permission for the quotation in the historical archive has been
established.
