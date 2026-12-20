# Windows worker terms

The [6860e960 comparison](#worker-requalification-at-6860e960) records
the latest pair. Earlier measurements and hashes below refer to the
35097ab0 pair unless otherwise specified.

The [worker](../../rust/apps/immich-folder-watch/Cargo.toml) inherits the
[workspace](../../rust/Cargo.toml) choice of AGPL-3.0-only. Apply it to
the combined program under [section 5(c)](../../LICENSE). The review found
no conflict between that choice and the conditions below for these inputs.
Each upstream grant remains in force for its portions.
The [MSI review](msi-llvm-review.md) records the distinction in its
comments. An exhaustive per-file SPDX conclusion remains open. Static
link inputs, source file coverage and samples of retained machine code
cannot establish every surviving contribution after optimization. The
original documents and MSI bytes remain unchanged.

Before conveying copies, preserve legal notices, authorship, warranty
disclaimers and prominent dated changes. Provide the exact Corresponding
Source including generated inputs, scripts and installation information
as applicable under sections 1, 5 and 6. Retain the section 7 conditions
on attribution, origin, names and marks. Do not impose further restrictions.
Check the section 13 source offer for remote users of a modified program
where applicable. Delivery, operator evidence and approval remain separate.
This review makes no release decision or Windows runtime claim.

## Scope of the compiler evidence

[worker_terms.py](../../tools/rust-qa/prototype/msi/worker_terms.py)
checks the worker compiler receipt, the independent build, Cargo's
artifact messages, rustc dependency files and the original rlibs in
LLD's worker capture. The desktop build can replace shared files later.
For shared registry paths the check compares the actual desktop and
worker source bytes and still takes library hashes from the worker link.

| Checked inputs | x64 | ARM64 experimental |
| --- | ---: | ---: |
| Cargo target libraries / linked rlibs | 128 / 126 | 130 / 127 |
| Host-only packages / Rust sysroot archives | 20 / 20 | 20 / 20 |
| Source file associations including program / shared registry units | 2037 / 12 | 2029 / 13 |
| Build output sources used by rustc | 4 | 4 |
| Distinct Cargo notice files / package associations | 887 / 930 | 900 / 958 |
| ring objects / distinct C or generator sources / credit ranges | 24 / 23 / 40 | 20 / 19 / 33 |
| Compiled native members reproduced with seven headers removed or emptied | 13 | 21 |

Cargo's adler2 2.0.1 and libc 0.2.191 rlibs are absent from both
captures. Their namesakes in the sysroot have independent grants. ARM64
also omits the windows_aarch64_gnullvm 0.52.6 rlib but links the checked
MIT import library `libwindows.0.52.0.a`. Bindings include 29 source
files of windows-sys 0.61.2 and another eight from 0.52.0 on ARM64.
Keep their MIT notices. Importing Windows APIs supplies no evidence
of static Microsoft runtime code or permission to convey the host SDK.

The three generated `private.rs` files in serde, serde_core and thiserror
are MIT Rust module wrappers. The fourth file is the SQLite binding
below. Treat host tools separately and keep the terms of any code
emitted by macros, including MIT and Unicode notices. The checks bind
the [source choices](cargo-license-decisions.md) for all compiler units,
the package-to-text assignments and notice bytes, ten direct references
and fourteen further supplements. Preserve the complete archive even
when a particular attribution concerns only source or tests.

## Bundled SQLite and ring

The [SQLite review](cargo-native-followup.md#sqlite-bindings-and-the-fossil-import)
covers libsqlite3-sys 0.40.0. The dependency rule identifies
`out/bindgen.rs`. Its bytes match the MIT crate's pregenerated
`sqlite3/bindgen_bundled_version.rs` on both targets. The build copied
the bindgen 0.73.2 output without running a new binding generator. Keep
the MIT license and SQLite's blessing. The declarations of
`sqlite3_serialize`, `sqlite3_step`, `sqlite3_exec` and
`sqlite3_backup_init` describe interfaces to the linked C implementation.

The exact compiled COFF member supplies the longest contiguous span
free of four-byte relocations in each of these four functions plus
`sqlite3AtoF` and `sqlite3Fp10Convert2`. Each span occurs exactly once
in the worker. All six must move together within 64 KiB of the pinned
layout. The spans cover 1495 and 1388 bytes respectively. Keep the Go
BSD-3-Clause grant and SQLite's fpfmt credit for the decimal implementation.
With the recorded Clang options none of the four Fossil delta identifiers
survives preprocessing. Adding `SQLITE_ENABLE_RBU` and
`RBU_ENABLE_DELTA_CKSUM=1` restores all four. Keep
`LicenseRef-Fossil-BSD2` for the supplied source.

For [ring 0.17.14](cargo-math-resolution.md#ring-grant-scope) match each
object to the original C or generated input and each recorded credit
range to the installed text. The primary headers account for six ISC and
18 Apache-2.0 members on x64, five ISC and 15 Apache-2.0 on ARM64. The
SHA-512 generator supplies two members on each target. Retain the
additional BoringSSL and Fiat terms, authors, MIT polyfill and slice
credits, Andrew Moon's public-domain attribution on x64 and the ARM64
AArch64cryptolib BSD-3-Clause notice. Limit
`LicenseRef-ring-public-domain` to identified donor portions such as
ref10 and vpaes. Preserve separate bylines even under a common header.

The [object comparison](mingw-rights.md#worker-sqlite-and-ring-evidence)
matches twelve supplied x64 NASM objects directly. It does not regenerate
those objects. For the other 34 compiled members, including both SQLite
objects, repeat the build after omitting MinGW's GCC-derived `stdarg.h`
and emptying `msxml.h`, `pthread_signal.h` and four Clang intrinsic
headers in the disposable toolchain. All 34 matched byte for byte.
This controls for the LGPL-derived IDL header and the other six header
inputs in these particular compilations.

## Other conditions by contribution

| Material | Treatment |
| --- | --- |
| MIT, ISC, BSD and Apache contributions | Keep original copyright, permission, conditions and disclaimers with sources and binary materials. Honor BSD non-endorsement and the BSD-2-Clause-Views text on futures-channel's mpsc queue. Supply Apache-2.0, applicable NOTICE and attribution text, identify changed files and observe patent and trademark provisions. This includes sync_wrapper and applicable simdutf8 and sha2 portions. |
| [TLS and ports](cargo-ports-review.md#ports-with-additional-terms) | Keep the exact ISC variants `LicenseRef-webpki-plural` and `LicenseRef-untrusted-0.9.0`. Preserve the Chromium and Go notices where applicable. The [webpki DNS tests](cargo-ports-followup.md#dns-test-provenance-in-rustls-webpki) and rustls picoquic examples are test-gated. Preserve their grants in the source materials. |
| HTTP documentation | Preserve the limited RFC 7230 section 5.3 excerpt, source reference, credits and applicable BSD-3-Clause code terms in http. The IETF excerpt and webpki test quotation have separate source references. Neither is an application redistribution contract. |
| [Brotli dictionary](cargo-dictionary-followup.md) and other BSD material | All 122784 dictionary bytes occur once per worker. Preserve MIT and BSD-3-Clause credits, including alloc-stdlib, alloc-no-stdlib, subtle, rustls-platform-verifier, simd-adler32 and the encoding_rs WHATWG terms where applicable. |
| [ICU4X and Unicode data](cargo-data-review.md#icu4x-software-and-data) | Keep Unicode-3.0 notices including for idna, unicode-width and the baked data inputs (9 normalization and 143 properties files). Preserve ICU terms for collections and normalization and the MIT provider code credit. The provider's CC-BY-SA-4.0 hello-world module is absent from both dependency lists. Keep attribution, license link, change indication and ShareAlike for any adapted example in accompanying materials. No ShareAlike basis was found for the compiled program. |
| Other separate portions | Keep rand's `LicenseRef-xoshiro-permission` and the Crypto++ public-domain declaration for ARM64 chacha20 donor code. Preserve CC0 material including the tower-http macro. The bitflags CC-BY-4.0 policy, const-oid database, tower EWMA model, tinystr benchmarks and separate test data in thiserror, url, encoding_rs, utf_types and miniz_oxide are outside the production selection. Retain their individual source terms including attribution and Zlib origin and change requirements. |
| [Rust runtime](windows-rust-std.md#select-the-rust-terms-per-executable) | Keep the per-library MIT, Unicode, 0BSD and Apache selections including compiler-rt credits, Apache-2.0 WITH LLVM-exception, BSD-2-Clause, SunPro and `LicenseRef-Sun-2004`. Retain the installed x64 division notices for Jacob F. W. and Jacob Wells. Keep the Kutch attribution on both targets, separately on ARM64. |
| [LLVM and MinGW](mingw-rights.md#matching-rights-to-material) | Keep the LLVM exception, ZPL-2.1 notices, public-domain and pseudo-relocation permissions. Keep the x64 Keith Marshall and four Lucent SMLNJ credits. Respect name, endorsement and trademark limits and date changes. |

The distinction between test, documentation and program material uses
source guards, selected features and compiler dependencies. The absence
of example strings from a PE only corroborates that distinction.

## Direct Rust code and generated data at 35097ab0

The [additional check](../../tools/rust-qa/prototype/msi/worker_portions.py)
binds the [paired report](candidate-artifacts.md#division-credits-at-35097ab0)
to each original payload, notice ZIP and independently rebuilt worker
link. It reads LLD's original input capture to avoid libraries replaced
by the subsequent desktop build. Every non-empty Rust `.rcgu.o` text
contribution in the linker map matched its named section in the
compiler-authenticated COFF input and the actual worker bytes outside
four-byte relocation fields. This includes short sections. Keep the
native assembly, C and CRT checks above separate.

| Direct contributor | Inputs | Rust objects | Text sections | Mapped bytes | Compared bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| x64 Cargo archives | 66 | 302 | 9,979 | 5,130,397 | 4,731,141 |
| x64 sysroot archives | 12 | 16 | 904 | 346,988 | 321,988 |
| x64 loose application objects | 17 | 17 | 3,180 | 1,864,404 | 1,672,492 |
| ARM64 Cargo archives | 64 | 298 | 9,934 | 4,471,520 | 4,016,020 |
| ARM64 sysroot archives | 10 | 14 | 900 | 316,344 | 284,040 |
| ARM64 loose application objects | 17 | 17 | 3,096 | 1,572,248 | 1,372,668 |

The hashes under `layoutSha256` cover member, section, offset from the
start of the PE text section and size. An archive can own a section
containing generic code or an inlined helper from a different source.
The per-archive `sourceTerms` therefore preserve the original source
selection and have no automatic effect on the executable conclusion.

**Build outputs.** Replacing the two-dollar marker in the literal
`PRIVATE` templates with the upstream patch versions 229, 229 and 21
reproduced the exact three module wrappers. The fourth output matched
the copied SQLite declarations. Keep MIT for these four Rust inputs.
The observer also matched the vendor license to the installed manifest and bytes
for each of the nine host procedural macros. Keep MIT for displaydoc,
multiversion_no_op, rustversion, serde_derive, thiserror-impl and
tokio-macros. Keep Unicode-3.0 for yoke-derive, zerofrom-derive and
zerovec-derive. These choices cover the generator code and its copied
portions. They do not determine the license of input supplied by the
caller or establish that a given macro was expanded.

**Generated tables.** Each worker contains 13 distinct full ICU4X
byte literals, totaling 105,554 bytes in initialized read-only data.
Each matched exactly once. Preserve the two installed Unicode-3.0
notices, including the IBM credits.

| ICU4X 2.4.0 sources | Literal matches of at least 64 bytes | Matched bytes |
| --- | ---: | ---: |
| NFC, NFD and NFKD tables, UTS 46 | 7 of 14 | 70,722 |
| Bidi class, general category and joining type | 6 of 130 | 34,832 |

Neither ICU data archive supplied direct Rust text sections. Both
contributed data through the generated macros. A search also covered
all 78 reconstructed decoder fields, integer and paired-byte tables
in encoding_rs 0.8.44 `src/data.rs` (363,147 bytes total). None occurs
verbatim in either worker. Keep the exact WHATWG BSD-3-Clause notice
with the kit. The search does not exclude partial or transformed data.

**Ten narrower selections per target.** The `selectedPortions` table
uses the [source worksheet](cargo-license-decisions.md) and actual
rustc dependencies. It keeps both the source selection and the primary
grant in the installed ZIP. Continue to deliver all source credits.

- Apply MIT to the selected bitflags, const-oid, thiserror, tower and
  url code. Their policy, optional database, test examples, EWMA model
  and WPT inputs respectively were outside these dependency lists.
  Apply Unicode-3.0 to tinystr. Its separately credited benchmark and
  test inputs were also absent.
- Use MIT for miniz_oxide, rustls and utf_types code. The additional
  [inflate tests](cargo-ports-review.md#ports-with-additional-terms),
  [picoquic examples](cargo-ports-resolution.md#rustls-test-data) and CC0 UTF-8 test code
  are in files rustc read, inside test modules at lines 2094, 251 and
  1727 respectively. Their source obligations still apply to the kits.
- Use MIT for the x64 chacha20 portion. Retain the additional
  [Crypto++ public-domain statement](../../rust/audit/notices/ports-followup.md#crypto-in-chacha20)
  for ARM64, the only worker whose compiler selected the NEON source.

Keep `NOASSERTION` on each complete worker. The direct ownership
comparison cannot trace every inlined donor or transformed literal.
It also cannot prove that the recipient received Corresponding Source.

## Reproduce the worker checks

Use the Linux x64 [worker object prerequisites](mingw-rights.md#repeat-the-worker-object-comparison)
and the two independent build trees from the [MSI comparison](msi-llvm-review.md).
Set `builds` to the parent of `build-x64` and `build-arm64`, `inputs`
to the three toolchain archives' directory and `reports` to a private
output directory. Run from the observer checkout with identical worker
sources and restored caches. No Windows application runs.

```bash
set -euo pipefail
umask 077
revision=35097ab0763ca096a4f72f31693caed26507bf6c
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_terms.py
for label in x64 arm64; do
  tree="$builds/build-$label"
  python3.13 -IB "$m/worker_terms.py" --rust "$tree/gnu-build" \
    "$tree/result/prototype-worker/build.json" > "$reports/worker-cargo-$label.json"
done
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH /usr/bin:/bin --setenv LC_ALL C.UTF-8 --ro-bind /usr /usr \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/alternatives /etc/alternatives \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home/runner/work/_temp \
  --ro-bind "$PWD" /repo --chdir /repo --ro-bind "$inputs" /inputs -- \
  python3.13 -IB "$m/worker_terms.py" --probe /inputs --without-headers "$revision" \
  > "$reports/worker-headers.json"
sha256sum "$reports"/worker-{cargo-x64,cargo-arm64,headers}.json
```

Expect eleven passing tests and these SHA-256 values in command order.

```text
26fd22d2f6cd062a45bf87f819c0a8799f415806a8b009fce5d08294704a5c47
e04fcc192e61706a2ad0ec02d57cfea21ae0634243c9ab366e9c4197aa936f6a
f83969d2028062d7fc60292b17c2e5eb4dfea3c6e9ebf3d20403b642dd158264
```

Complete the MSI comparison to bind the reports to the installed workers,
Rust runtime, source decisions and accompanying texts. A changed input,
member, association or grant requires a new review. The receipts alone
cannot establish delivery to the recipient.

### Repeat the worker portion comparison

Use the same restored workspace sources and the two independent build
trees above. Keep the original `link.tar` and `link.map` files in each
worker directory. Set `archives` to the verified original Actions ZIP
directory and `reports` to a directory with `review.json` from the
[MSI comparison](msi-llvm-review.md#reproduce-the-comparison) and the
two `worker-cargo-*.json` files. Use Linux x64 and Python 3.13. No
compiler or Windows executable runs in this step.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_portions.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/worker_portions.py" "$archives" "$reports" "$builds" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "c124d6ae5d5331ded8a23f3a5fc18cd2e7502eabb60cc27a6a946f4efea191bb  $out/1.json" | sha256sum --strict --check -
```

Expect eleven passing tests, byte-identical reports and the recorded hash.
Both targets must report `licenseConcluded=NOASSERTION`. Any difference
in the recovered inputs, map coverage or grant decisions stops the check.

## Worker lookup tables and retained source locations

The [worker rights check](../../tools/rust-qa/prototype/msi/worker_rights.py)
connects each worker to its MSI companion, portable copy and exact
compiler inputs. It compares 72 distinct notice members including 40
source passages across twelve packages per target. Eleven named
functions have distinct code addresses in each worker. Keep the
selections below scoped to their respective portions. The full
executables retain `NOASSERTION`.

**Evidence beyond direct code ownership.** Five crates with no direct
Rust text contribution in the [worker map](#direct-rust-code-and-generated-data-at-35097ab0)
nevertheless supplied source locations in both executables. The
observer checks all four components of each record, including the
pointer to the complete remapped path, its length, line and column.
These records can survive inlining or instantiation in another crate.
They do not determine the size of the original code in the PE.

| Source | x64 sites | ARM64 sites | Grant for the identified portion |
| --- | ---: | ---: | --- |
| futures-channel | 1 | 1 | MIT for the oneshot assertion. Keep the separate [Vyukov notice](cargo-license-decisions.md) including the BSD-2-Clause-Views conditions for the queue. The assertion gives no evidence about the queue. |
| futures-util | 7 | 6 | MIT for the map, ready, select and try-flatten sites. Only x64 has the additional checked feed location. |
| smallvec | 4 | 4 | MIT for the capacity and index checks. |
| tokio-rustls | 4 | 4 | MIT for the client and handshake adapter portions. |
| unicode-width | 2 | 2 | MIT and Unicode-3.0. All 7,552 bytes of the main root, shared middle and leaf [width tables](cargo-data-review.md#rust-unicode-tables) match once each. Keep the [Unicode terms](../../rust/audit/notices/data-supplement.md). |

**HTTP.** Both binaries retain the [http](cargo-native-review.md#containers-and-worker-inputs)
URI parser and the complete 256-byte URI character map. The regular
header character map occurs twice. Two ordered arrays resolve all 81
standard header names. The length sequence occurs three times. The
reason lookup resolves all 62 phrases and 350 empty slots in the
100–511 range. The packed string for 100–999 has 2,700 bytes.
Apply MIT to these crate portions. The RFC 7230 paragraph and ABNF
at lines 56–66 are documentation. Preserve the excerpt terms, IETF
attribution and BSD-3-Clause grant with those sources and notices.
The worker uses tower-http's redirect policy. Its compiler inputs
exclude the compression module and the separately dedicated CC0
macro. Apply MIT to this tower-http selection.

**Certificate handling.** Keep [webpki's exact plural grant](cargo-ports-followup.md#dns-test-provenance-in-rustls-webpki)
for the DNS verifier and the exclusion list as supplied in the crate.
All eight 118-byte records match, each once, with the original order,
pointers and lengths from `src/verify_cert.rs`. These are public key
identifiers used to exclude certificates. No new authorship claim is
made for the underlying factual values. The separately credited
Chromium and Mozilla tests and RFC 6125 quotation follow the test
guard at line 534 in `src/subject_name/dns_name.rs`. Keep their terms
with the kit. Both workers also contain the Windows store constructor,
chain policy and server certificate verification functions. Keep MIT
and the [Chromium and Go BSD notices](../../rust/audit/notices/ports-followup.md#chromium-and-go-in-rustls-platform-verifier)
for rustls-platform-verifier.

**Decoder and platform decisions.** Keep MIT and BSD-3-Clause for
encoding_rs and the WHATWG data. Fourteen files contain CC0 test
dedications within or directly before test modules. The separate
`test_labels_names.rs` file is absent from both dependency lists.
For [simd-adler32 and sha2](cargo-ports-review.md#ports-with-additional-terms)
use MIT on x64. The x64 worker has the SSE2 update and excludes both
Mbed TLS adaptations from its source inputs. On ARM64 the NEON update
is present, so preserve the Chromium BSD-3-Clause notices. Retain
Apache-2.0 for the two Mbed TLS adaptations read by rustc on ARM64.
A compiled input alone cannot prove both routines survived optimization.

### Repeat the worker rights check

Use Linux with Python 3.13 and the restored worker source cache.
Set `archives` to the [verified directory or private transfer ZIP](candidate-35097ab0.md#verify-the-transfer)
and `reports` to the original [MSI review](candidate-artifacts.md#division-credits-at-35097ab0)
reports directory containing `review.json` and both `worker-cargo-*.json`
files. Run from the observer checkout with Bash.

```bash
set -euo pipefail
umask 077
revision=35097ab0763ca096a4f72f31693caed26507bf6c
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_rights.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/worker_rights.py" "$archives" "$reports" "$revision" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "cdc17b5a989f4c7f5245c8bf2f72174e84549021e12b335df98c20a7c7626c91  $out/1.json" | sha256sum --strict -c -
```

Ten portable tests passed and the two reports matched. Keep the report
set for each revision separate. The observer now requires the entire
compiler receipt including the original revision, even if the image
bytes match another build.

## Worker requalification at 6860e960

Use `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0` and the
[corresponding archive pins](candidate-6860e960.sha256).
Do not transfer conclusions from the failed `c8d37c87` build.
Repeat the [worker input checks](#reproduce-the-worker-checks) with the
new revision, both independent build directories and a new private
report directory. Complete the [paired comparison](msi-llvm-review.md)
for this revision before the last two steps. The first three hashes
below cover the independently captured Cargo and header reports. Use
the same observer checkout for each command.

```bash
set -euo pipefail
umask 077
revision=6860e9607a6d1a4e52ca5ead4f8699ad35b927c0
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p 'test_worker*.py'
python3.13 -IB "$m/worker_portions.py" "$archives" "$reports" "$builds" --revision "$revision" > "$reports/worker-portions.json"
python3.13 -IB "$m/worker_rights.py" "$archives" "$reports" "$revision" > "$reports/worker-rights.json"
(cd "$reports" && sha256sum --strict -c - <<'SUMS'
447a285f123606302469ba5b48fc9e1cc5ed6138357e6c1ecbeda661401bae9e  worker-cargo-x64.json
d7bd841c8035ef4c3defd3dec5b902b9e64039813b0e9119d80dfd09b2b7d477  worker-cargo-arm64.json
55a3ae1f392abb1abc62391edc5afc8e6a095631afa8d880a407e75497966b72  worker-headers.json
0671ad021c141223e4e6488d53a0e1a04d4c2c903adb8f066e5273070c9b8b2d  worker-portions.json
cf5a7d4168f61f9902c1b50e24c00e237842062dd3970d90b74c5957e6cb07ef  worker-rights.json
SUMS
)
```

Expect 43 passing tests and five matching hashes. The worker portion
command defaults to the historical pair if the revision is omitted.
Both comparisons can use an independently verified archive list via
`--manifest` before the new list is checked in.

Both worker hashes changed. Compared with 35097ab0, the file names
and source hashes in the Rust dependency records, four build outputs
and twenty sysroot archives matched on each target. Seven Cargo
archive names and 34 linked archive hashes changed on each. Reusing an
earlier compiler receipt would therefore give the wrong evidence.

| Worker | SHA-256 | Dependency entries | Compared Rust bytes |
| --- | --- | ---: | ---: |
| x64 | `e67377687095b17546ce73123990dc456b3962ec714cc904c491713c3429a772` | 2,037 | 6,725,590 |
| ARM64 | `0303794d2d4657352c0e5f1a06f4862d17fcb6319059adbfaa8a4df751e4b6f9` | 2,029 | 5,675,508 |

The [direct Rust code comparison](#direct-rust-code-and-generated-data-at-35097ab0)
found the same contributing Cargo packages and sysroot libraries.
Three rows in the earlier totals changed.

| Direct contributor | Inputs | Rust objects | Text sections | Mapped bytes | Compared bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| x64 Cargo archives | 66 | 302 | 9,979 | 5,130,366 | 4,731,110 |
| ARM64 Cargo archives | 64 | 298 | 9,934 | 4,471,500 | 4,016,000 |
| ARM64 loose application objects | 17 | 17 | 3,097 | 1,575,020 | 1,375,468 |

The size differences in Cargo text occurred in ifw-yaml-assessment
on both targets and reqwest on x64. The rebuilt workers passed all
13 x64 and 21 ARM64 header controls, the six SQLite comparisons per
target and the [table and location checks](#worker-lookup-tables-and-retained-source-locations).
The eleven functions, 18 x64 and 17 ARM64 locations, and the 72 grant
members per worker support the same scoped choices. The two compiler
receipts, MSI hashes and installed notice archives must agree with the
review of this pair. Keep `NOASSERTION` for both worker files.
No installation, Windows runtime, recipient delivery or distribution
approval was tested by these checks.

## Optimized worker literals and specializations

The [additional observer](../../tools/rust-qa/prototype/msi/worker_literals.py)
binds both original MSI records at `6860e960` to their portable workers,
compiler receipts and installed notice archives. It checks eleven
function symbols per executable against the code section and compares
new data in the initialized read-only section. For the six packages
below it rechecks the Rust input files and all eleven assigned notice
members, including three original source excerpts.

**Brotli tables.** The five tables below occupy 11,067 bytes per worker
including padding and the second block length table. The
[previously identified dictionary](#other-conditions-by-contribution)
is separate. These layouts describe the actual compiler output for
these targets. They are not general Rust layout guarantees.

| Source in brotli-decompressor 6.4.2 | Reconstruction | Bytes per copy | Copies per worker |
| --- | --- | ---: | ---: |
| `src/prefix.rs` command records | Place both little-endian 16-bit offsets before the four byte fields, including the signed distance. Extend 704 records to 1,024 with record zero. | 8,192 | 1 |
| `src/prefix.rs` block lengths | Include the one-byte alignment gap in each four-byte record. Extend 26 records to 32 with record zero. | 128 | 2 |
| `src/context.rs` | Read all four 512-byte context arrays. | 2,048 | 1 |
| `src/transform.rs` transforms | Resolve all 121 named prefix, operation and suffix triples to their byte values. | 363 | 1 |
| `src/transform.rs` affixes | Match the complete prefix and suffix byte sequence. | 208 | 1 |

Keep the [Google MIT grant](../../tools/rust-qa/workspace-http/notices/google-brotli-LICENSE)
and the 2013 Google header for the context material. Keep Dropbox's
BSD-3-Clause terms for the covered Rust port. Preserve both sets of
credits for the decoder. Padding and repeated entries add no new
authorship finding.

**Code generated in other crates.** The prior map has no direct Rust
text from alloc-stdlib, alloc-no-stdlib, arraydeque or futures-task.
The following checks identify their use more precisely.

- The worker instantiates `StandardAlloc` from alloc-stdlib 0.3.0
  for the alloc-no-stdlib 3.0.0 `Allocator<u8>` trait. A distinct
  `alloc_cell` function and three specialized Brotli decoder functions
  survive. The trait name alone cannot establish a separate body of code
  from its declaration. Keep BSD-3-Clause for both allocator inputs,
  including the [upstream text for alloc-stdlib](../../tools/rust-qa/workspace-http/notices/alloc-stdlib-LICENSE)
  identified in the [decoder records](../../tools/rust-qa/workspace-http/content-decoders.json).
  Reproduce the copyright, terms and disclaimer with binary copies
  and observe the non-endorsement condition.
- The `arraydeque` 0.5.1 debug formatter for `CapacityError<char>`
  is instantiated in serde-saphyr. The message survives as the
  length-prefixed `CapacityError: ` fragment adjacent to the pointer
  and length of `insufficient capacity`. The joined string is absent.
  The crate-qualified function distinguishes this formatter from other
  error types of the same name. Retain Andy Lok's MIT notice.
- The four futures-task 0.3.34 callbacks for tokio-tungstenite 0.30.0's
  `WakerProxy` have distinct addresses. Those addresses appear together
  exactly once in the source order for clone, wake, wake by reference
  and drop. The proxy also has its own `ArcWake` implementation. Use the
  MIT option for futures-task and retain Alex Crichton's and The Tokio
  Authors' notices. Preserve the MIT grant and Daniel Abramov and
  Alexey Galakhov credits for tokio-tungstenite.

The evidence identifies the named specializations and data. It cannot
establish the provenance of every inlined expression or assign an entire
surrounding function to the owner of its argument types. Both worker
files remain `NOASSERTION`. This check does not exercise installation,
runtime behavior or delivery to recipients.

### Reproduce the literal checks

Use Linux x64, Bash, GNU coreutils and Python 3.13 at the observer root
with the restored [worker source cache](#reproduce-the-worker-checks).
Set `transfer` to the [verified private QA ZIP](candidate-6860e960.md#verify-the-transfer)
and `evidence` to the [MSI review ZIP](candidate-artifacts.md#wix-database-at-6860e960).
Keep both archives intact. The portable tests run without them.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_literals.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/worker_literals.py" "$transfer" "$evidence" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "b15dff71a15a83379a161be2b54bb9ac23724ab3890b5e10d0ae9186e8ed38e3  $out/1.json" | sha256sum --strict -c -
```

All six portable tests passed and the reports matched byte for byte.
Both targets retained the six scoped selections and the same eleven
notice members. The report keeps `distributionApproved=false`.

## Indirect worker inputs at 6860e960

The [indirect input check](../../tools/rust-qa/prototype/msi/worker_indirect.py)
partitions every linked Cargo archive by whether it supplied a nonempty
Rust text section in the worker map. The compiler inputs, previous map
comparison, packaged worker, credits and original MSI receipt must agree.
For every archive in the second row, the check compares its selected
source terms and input identity with the prior review, reads the rustc
source files again and verifies the assigned notice bytes and original
source excerpts. Preserve the upstream MIT and separate project
AGPL-3.0-only terms for the reduced ARM64 memchr input.

| Cargo evidence | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Direct text owners | 66 | 64 |
| Linked archives without direct text | 60 | 63 |
| **Total linked Cargo archives** | **126** | **127** |
| Distinct notice paths for the second row | 227 | 261 |

Among the 60 and 63 archives, 23 per target have crate names in Rust
function symbols. Two further archives contributed the previously
matched ICU data. The remaining 35 and 38 are listed individually
under `withoutSymbolOrIcuMatch`. This is a list of linked inputs with
neither indicator. All have source decisions. A type argument can
survive in a symbol without contributing a method implementation.
Conversely an inlined definition can leave no crate name. Keep the
[separate source selections](#direct-rust-code-and-generated-data-at-35097ab0)
for tests, examples and policy material. Do not copy their terms
indiscriminately into a binary expression.

**Further specializations.** The observer identified 23 additional
function names at 21 distinct code addresses in each worker.

- Six `poll_frame`, seven `size_hint` and seven `is_end_stream`
  symbols identify http-body-util's `MapErr` implementations of
  http-body's `Body` trait. Each method has six distinct addresses.
  Apply MIT and preserve the Sean McArthur and Hyper Contributors
  notices. These findings concern `src/combinators/map_err.rs`.
  They leave the [separate projection history](cargo-source-history-1782c07f.md#projection-code-in-http-body-util)
  for `src/either.rs` intact.
- Two pin-project-lite `UnsafeDropInPlaceGuard` drop specializations
  refer to futures-util types. Keep MIT for these guard portions.
- The utf8_iter `Utf8CharsWithHandler` fallback for `DefaultHandler`
  is instantiated in icu_collections. Use MIT with the Mozilla
  Foundation credit for that helper. Preserve the ICU terms for the
  surrounding library.

**What remains uncertain.** The installed worker source and notice
evidence supports the combined program under `AGPL-3.0-only`.
It leaves the exact scope of independent code and data in the
executable unresolved. In particular, three cases in the residual
list affect the terms that could apply to those portions.

- Across the 78 encoding_rs tables, all 348,944 distinct contiguous
  32-byte sequences were compared at every byte alignment with
  initialized read-only data. Only 46 sequences matched per target,
  one all-zero and 45 containing one nonzero byte. Those collisions
  cannot establish WHATWG authorship. Shorter or rearranged data
  remains possible. Preserve the BSD-3-Clause index grant with the
  MIT code and retain CC0 for the separate source tests.
- None of the three reconstructed simdutf8 flag tables occurred as a
  contiguous 16-byte sequence anywhere in either worker. This leaves
  possible instruction-level use of the [ported validation logic](cargo-ports-review.md)
  unresolved. Preserve MIT and the Apache-2.0 donor terms and credits.
- For sync_wrapper the missing crate marker leaves open whether the
  generic wrapper's implementation survived optimization. Preserve
  the [Actyx AG credit and Apache-2.0 terms](cargo-notice-review-982ec3a9.md).

The check supports retaining those grants with the packages. It does
not establish which of the possible portions survived. Keep
`NOASSERTION` for the two complete files. No Windows execution or
recipient delivery test took place in this comparison.

### Repeat the indirect input check

Use the [same Linux prerequisites and original ZIPs](#reproduce-the-literal-checks).
Keep `transfer` and `evidence` set to the two verified ZIP paths.
The five portable tests require neither archive.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_indirect.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/worker_indirect.py" "$transfer" "$evidence" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "5fbcf43efb0514cc1b91583abceb2da4e0602f772d321157aadd4c8ff098d1aa  $out/1.json" | sha256sum --strict -c -
```

All five tests passed and the reports matched byte for byte.
The observer keeps `distributionApproved=false`.

## Worker caller decisions at 6860e960

The [caller check](../../tools/rust-qa/prototype/msi/worker_scope.py)
narrows the [35 and 38 indirect inputs](#indirect-worker-inputs-at-6860e960).
It repeats the original image, archive, source and notice checks, then
compares [the locked graph](../../rust/Cargo.lock) with the actual worker
units, enabled target features, reviewed Rust callers and PE symbols.
Apply these decisions to the two **original** builds only.

| Scope in this group | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Retain with sources, no active caller identified | 6 | 5 |
| Apply MIT if retained | 20 | 23 |
| Apply Unicode-3.0 if retained | 8 | 8 |
| Apply Unicode-3.0 and MIT if retained | 1 | 1 |
| MIT and separate Crypto++ declaration if retained | 0 | 1 |

**YAML path.** The worker graph has one caller of serde-saphyr,
[ifw-yaml-assessment](../../tools/rust-qa/yaml/src/codec.rs). Its four
qualified deserialization sites use `from_str_with_options`. The two
features are deserialize and serialize. Include processing is disabled.
In serde-saphyr 2.2.0 follow `src/de/api.rs:95` to
`with_deserializer.rs:145`, `live_events.rs:466–507` and
`include.rs:86–90`. The string path constructs Granit's `StrInput`.
Both workers contain six Rust function names referring to the
with-options string helper and 94 referring to `StrInput`.

The parser enum still dispatches both string and stream variants at
`live_events.rs:144–163`. This explains why 42 names referring to
`ReaderInput` and three referring to `ChunkedChars` are insufficient
evidence of decoder construction. That occurs in the generic reader
path at `live_events.rs:394` and `buffered_input.rs:234–248`. Neither
`from_reader` nor `DecodeReaderBytes` occurs in the Rust code symbols.
Reqwest's alternate charset route is disabled. The other locked
simdutf8 caller, simd_cesu8, has no worker unit on either target.

For these paths retain encoding_rs_io (MIT), encoding_rs (MIT, WHATWG
BSD-3-Clause and the CC0 tests), [simdutf8](cargo-ports-review.md)
(MIT and Apache-2.0), scopeguard (MIT) and x64 core_detect (MIT) with
the source materials. The last two have only encoding_rs as a locked
parent. Keep their packaged notices. No identified worker portion
requires importing these source expressions on the strength of the
link command alone.

**HTTP path.** Retain the [Actyx Apache-2.0 terms](cargo-notice-review-982ec3a9.md)
with sync_wrapper. Its two direct parents are Reqwest and Tower.

- Reqwest 0.13.5 compiled with `__rustls`, `__tls` and
  `rustls-no-provider`. The HTTP/3 module's inner guard at line 1
  disables its wrapper even though rustc read the file. The stream
  constructor at `src/async_impl/body.rs:94–105` requires stream,
  multipart or blocking. None is enabled. The anonymous import in
  `src/lib.rs:263` suppresses a dependency warning.
- Tower 0.5.3 enables sync_wrapper for `util/boxed/sync.rs`.
  Reqwest uses the cloneable connector in `src/connect.rs`.
  Its `BoxCloneSyncService` implementation in Tower's
  `src/util/boxed_clone_sync.rs:17–33` stores a boxed cloneable service
  directly. Twenty Rust function names contain `BoxCloneSyncService`,
  seven of them also contain `BoxCloneSyncServiceLayer`. There are
  no `BoxService`, `BoxLayer`, `SyncStream` or `SyncWrapper` matches.
  The six active `.boxed()` sites in Reqwest's body file use
  http-body-util. Keep MIT for these reviewed service and body portions.
  Tokio's `src/util/sync_wrapper.rs` defines a separate local type.

**Conditional terms.** The report lists each remaining input separately.
For icu_provider 2.4.0 retain Unicode-3.0 and MIT for the
[marker adaptation](cargo-dictionary-followup.md#icu4x-provider).
Both receipts select only baked. The `alloc` guard excludes
[the Wiktionary example](cargo-source-history-1782c07f.md#example-data-in-icu_provider)
and its CC-BY-SA-4.0 terms from this worker selection. Keep the example's
source obligations. Retain the [narrower selections](#direct-rust-code-and-generated-data-at-35097ab0)
including the ARM64 chacha20 declaration and the separate project
terms for modifications to the ARM64 memchr kit.

These are reviewed caller paths and conditional grants. Optimized
symbols alone cannot rule out every transformed byte. Reassess the
selection for changed features, callers, source inputs or symbols.
Keep `NOASSERTION` on both complete worker files. Neither Windows
execution nor recipient delivery was tested here.

### Repeat the caller check

Use the [indirect check inputs](#repeat-the-indirect-input-check),
including the original vendor tree, project YAML sources and lockfile.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_worker_scope.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/worker_scope.py" "$transfer" "$evidence" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "65259ef39e530b034ff276fff0dbff3b78d76bd2b34f90acbe37cd28c02da11a  $out/1.json" | sha256sum --strict -c -
```

All five tests passed under Python 3.12 and 3.13. The two Python
3.13 reports matched byte for byte with `distributionApproved=false`.
