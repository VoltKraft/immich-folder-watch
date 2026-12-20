# Windows GNU LLVM standard library notices

The [observer](../../tools/rust-qa/prototype/offline/windows/rust_std.py)
checks the Rust libraries supplied to the editor and worker links. It
creates a private supplementary ZIP and evidence JSON alongside the
original packages. It leaves the installers, portable ZIPs and SPDX
documents unchanged. Keep both files and the [compiler-rt evidence](#trace-the-compiler-rt-credits)
in the private evidence set.
External redistribution remains unapproved.

## Paired application archives

For [af03720d](msi-llvm-review.md) the two original compiler ZIPs
matched the corresponding installed applications and their compiler
records in the portable ZIPs. The same 20 Rust libraries and 82 literal
matches were observed for each target. With `--reuse`, the SHA-256
of `windows-rust-std.json` is
`e561458500079307cad969eb6d0b039a83cf52f3cc8bf56ccfe4ba9e90a8441f`.
The corresponding `compiler-rt.json` has SHA-256
`a35b244789eb657edae713d6e4523158710c347864f4a5a746beb6ea8014cfae`.
The two supplemental ZIP hashes below are unchanged.

## Evidence and limits

The four Linux compiler receipts from the first `da881746` trial and
both local `dc28bf17` packages identify **20 of 28** target
`.rlib` files per program. Each exact filename and SHA-256 matches
the corresponding authenticated Rust 1.100.0 standard library archive.
The editor and worker use the same set within each architecture.
The complete list, eight unused libraries, target hashes and receipt
hashes are recoverable from `targets` in the report. An input can be
partially used, discarded or inlined. The comparison cannot identify
every source line retained in a final program.

| Local `dc28bf17` package | Portable ZIP SHA-256 | Embedded notice ZIP SHA-256 |
| --- | --- | --- |
| x64 | `177623e63a50cc56826207c70e214f766b0b94f33abdd8f5216b6b4a2045028d` | `d1ba6e5d8cdab934f1151fc841d0e136bc4008844f6337d9cb00a9d19f87b5da` |
| Experimental ARM64 | `9ced55a19c9220dece782f634e34cd6bef1e1b1ad4e51242790f348bf98093cc` | `498dd602de6262f23604f8e6084811796278057aec88e7708508dc44e83400d5` |

Both private samples have identical coverage. The complete bytes of
82 of 94 reviewed files or excerpts occur somewhere inside each notice
ZIP. Of 24 vendored permission files, twelve occur under the exact
package, version and filename in `crates/`. Those twelve cover adler2,
hashbrown, memchr and miniz_oxide. Shared grant text may appear in a
different package. A missing literal match can also result from formatting
or a different choice of license. Treat the results as review leads.

The twelve unmatched literal forms comprise the Rust `COPYRIGHT`, the
collection of in-tree credits, the combined compiler-builtins terms,
the addr2line and object MIT texts, the 1991–2024 Unicode permission and
six comment excerpts. These excerpts cover probestack, CORE-MATH cbrt
and hypot, the original memchr credit, the Crossbeam channel grant and
gimli's rust-dwarf header. The generic Rust MIT permission already occurs
in `portable-source-credits.md` and `native-followup.md`.

## Source and permission mapping

The [dated manifest](https://static.rust-lang.org/dist/2026-11-12/channel-rust-1.100.0.toml)
matches [the toolchain pin](../../rust/toolchain-inputs.json). Its
`rust-std` digests match [the two GNU LLVM pins](../../tools/rust-qa/prototype/gnullvm-inputs.json).
Both archives have identical `COPYRIGHT`, `LICENSE-MIT` and
`LICENSE-APACHE`. The archive commit is
[`0ef1bc38`](https://github.com/rust-lang/rust/tree/0ef1bc386059596dada8fb65b50425aab2ea637a/library).
The `rust-src` component contains the matching library lock and vendored
files. The observer checks vendor package digests against that lock and
notice bytes against each vendor checksum record. An independent check
matched all 24 files against the original ten crates.io archives using
their locked SHA-256 values.

* The in-tree libraries are alloc, compiler_builtins, core, panic_unwind,
  rustc-std-workspace-alloc, rustc-std-workspace-core, std, std_detect,
  unwind and windows-link. The last is a 0.0.0 replacement in
  `library/windows_link`. Its manifest omits a license. Keep `NOASSERTION`
  for that manifest. The [Rust REUSE annotation](https://github.com/rust-lang/rust/blob/0ef1bc386059596dada8fb65b50425aab2ea637a/REUSE.toml#L15-L58)
  explicitly covers `library/**` under `MIT OR Apache-2.0`. No narrower
  rule covers this directory. The component's manifest and sole source
  file matched that commit byte for byte. Select MIT and retain the
  Rust Project Developers credit and permission. See `sourceGrant`
  for the two hashes. Treat the versioned Windows import library separately in
  [the MinGW assessment](mingw-rights.md).
* The ten locked dependencies are addr2line 0.27.1, adler2 2.0.1,
  cfg-if 1.0.4, gimli 0.34.0, hashbrown 0.17.1, libc 0.2.189,
  memchr 2.8.3, miniz_oxide 0.9.1, object 0.39.1 and rustc-demangle
  0.1.28. All include MIT terms. Preserve the separate Apache text
  and rust-dwarf credit for gimli's `src/constants.rs`. Preserve the
  distinct Gimli developers' notices in addr2line and object if using
  their MIT grants.
* The Rust library copyright index omits exact version entries for
  addr2line, adler2, memchr, miniz_oxide and object. The full compiler
  index also lacks the locked addr2line, memchr and miniz_oxide versions.
  The installed library index and Unicode text matched the pinned
  Linux x64 Rust distribution archive. Use the supplemental lock-specific
  texts and preserve the Unicode permission for core's tables. The
  in-tree credits include the Fuchsia authors in the upstream index.
  The Fuchsia mutex is outside the Windows target.
* The compiler_builtins 0.1.160 declaration is
  `MIT AND Apache-2.0 WITH LLVM-exception AND (MIT OR Apache-2.0)`.
  Its license identifies older compiler-rt MIT contributions, references
  the upstream contributor list and gives the later LLVM grant. The
  embedded-object exception refers specifically to Apache sections
  4(a), 4(b) and 4(d). Retain the combined terms, older MIT credits
  and accompanying libm material. The ZIP preserves the upstream link
  to compiler-rt credits. The [historical check](#trace-the-compiler-rt-credits)
  resolves that reference. Attribution of individual retained functions
  still requires the actual link evidence.
* Other preserved material covers backtrace and stdarch, the Crossbeam
  permission, all 51 identified Sun permission comments in the bundled
  libm math directory, David Schultz's two redistribution notices and
  the two CORE-MATH credits. These are conservative source references.

## Reproduce the private comparison

Use Python 3.13, curl and a clean private directory. Prepare the inputs
from the repository root on an online host. Supply the verified Rust
1.100.0 Linux x64 toolchain under `artifacts/rust/toolchain` or pass
`--docs` pointing to its `share/doc/rust` directory. The observer reads
only the standard library index and Unicode grant from that directory.

```sh
set -eu
umask 077
work=$(mktemp -d)
qa=tools/rust-qa/prototype
for label in x64 arm64
do
  python3.13 -IB "$qa/gnullvm.py" fetch "$label" "$work/inputs"
done
curl -fsSL https://raw.githubusercontent.com/rust-lang/rust/0ef1bc386059596dada8fb65b50425aab2ea637a/REUSE.toml \
  -o "$work/REUSE.toml"
curl -fsSL https://static.rust-lang.org/dist/2026-11-12/rust-src-1.100.0.tar.xz \
  -o "$work/rust-src.tar.xz"
printf '%s  %s\n' 107afa7819b500c573b21a160b08f1a20bc2dfd99550717e1ffbbdb09da7ec6e \
  "$work/rust-src.tar.xz" | sha256sum --strict -c -
```

For offline evaluation, set `revision` to the 40-character product commit
and `archives` to the directory of independently authenticated
`windows-{compiler,payload}-{x64,arm64}-$revision.zip` Actions artifacts
from the same run. The two compiler archives must match their respective
payloads byte for byte for both application images and compiler receipts.

```sh
python3.13 -IB -m unittest discover -s "$qa/offline/windows" -p test_rust_std.py
python3.13 -IB "$qa/offline/windows/rust_std.py" \
  --revision "$revision" --archives "$archives" \
  --inputs "$work/inputs" --sources "$work/rust-src.tar.xz" \
  --reuse "$work/REUSE.toml" --output "$work/report"
sha256sum "$work/report/"*
```

Expect six tests and a fresh `windows-rust-std.json` with
`pairedCompilerArtifacts` true and `distributionApproved` false.
For standalone local packages replace `--archives "$archives"` with
`--local-packages "$portable_x64" "$portable_arm64"`. This records
`pairedCompilerArtifacts` false. The original private local report without `--reuse` had SHA-256
`3f85f2171b9026bc747ac8e7759dd000132bbe4b5a551a04c66631521f37c8fc`.
The deterministic `windows-rust-std-notices.zip` is 215,252 bytes with
SHA-256 `f4b271789f743c39afcaf84e61e3f757e94afc4e560b02cff5ee9ab988b75596`.
No product was launched. A paired CI comparison and a new MSI containing
additional notices have not been performed in this local check.

## Trace the compiler-rt credits

Rust's [compiler-builtins license](https://github.com/rust-lang/compiler-builtins/blob/2691b35123b60d259d42d5608ae0fc6919443b3b/LICENSE.txt)
matches the source component and the earlier Rust notice supplement
byte for byte. It refers to a moving upstream `CREDITS.TXT` link.
The [second observer](../../tools/rust-qa/prototype/offline/windows/compiler_rt.py)
pins the following history.

| Checked transition | Result |
| --- | --- |
| [LLVM 3.9.0](https://github.com/llvm/llvm-project/blob/ce25e1a77e895c7ef32c156f6cff3012f6c5a946/compiler-rt/LICENSE.TXT) and [Rust compiler-builtins in 2016](https://github.com/rust-lang/compiler-builtins/commit/c064549c4b09c3d71401f1f31360e27816fd89a7) | All bytes from the University of Illinois/NCSA heading to the end agree. The dual license dates the NCSA notice 2009–2016 and the MIT notice 2009–2015. |
| [LLVM immediately before](https://github.com/llvm/llvm-project/blob/f51a96358b759b6df216b98f8dea25835fe0b775/compiler-rt/LICENSE.TXT) and [at the 19 January 2019 change](https://github.com/llvm/llvm-project/commit/469bdefd448b76c5adcdd67256e9a44fabf7e027) | The latter adds Apache 2.0 with LLVM exceptions. Both retain the complete 2009–2015 MIT grant. The NCSA notice now runs to 2019. |
| [Rust immediately before](https://github.com/rust-lang/compiler-builtins/blob/27d64ee16d103f09cfde9e42052a7a495f7080f3/LICENSE.txt) and [at the 2024 correction](https://github.com/rust-lang/compiler-builtins/commit/8646087b4aef1210f0d3dbf816def3a79ac3d8db) | The earlier license matches the 2016 Rust file. The change identifies MIT for pre-transition derivatives and the LLVM grant for later ones. It associates 2009–2016 with the earlier MIT contribution. The MIT permission and disclaimer still match after normalizing whitespace. |
| [LLVM 23.1.8](https://github.com/llvm/llvm-project/blob/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/compiler-rt/CREDITS.TXT) and [the December snapshot of the referenced file](https://github.com/llvm/llvm-project/blob/8dfdb87f055a9542056f5ec8812a1e9e94ee5de2/compiler-rt/CREDITS.TXT) | Both credits and licenses agree across these revisions. The older MIT grant is still present. |

All five LLVM snapshots have identical `compiler-rt/CREDITS.TXT` bytes,
SHA-256 `a9901f47a089da41e4690682d00ce4cedaa2baf41fedbe79beee366d43ac2461`.
The upstream file describes its list as partial. It names Craig van Vliet,
Edward O'Callaghan, Howard Hinnant, Guan-Hong Liu, Joerg Sonnenberger and
Matt Thomas. Retain the original file with **both date ranges**. The full
2009–2015 MIT text is also present under Rand translations in the
[existing project notices](../../rust/audit/notices/ports-supplement.md#rand-translations).
The 1,090-byte text has SHA-256
`af21cdc09093a4402da6e76f3ad2c504e17eca0dc73f6ca0066c99b0ed310634`.

For the older derivatives the Rust declaration selects MIT from the
available choices. Preserve the MIT permission and copyright with
copies or substantial portions. The private evidence also retains the
alternative NCSA grant and disclaimer. Respect its non-endorsement terms.
The later LLVM conditions and the other Rust source obligations above
remain separate. This evidence concerns the Rust `compiler_builtins`
archive. It cannot establish that the separately supplied Clang runtime
or every older compiler-rt routine contributed code to either executable.

### Reproduce the contributor supplement

Use the same project checkout, Python 3.13 and private `work` directory as
above. Run the fetch once online. It verifies all 14 snapshots before
caching them. The review works offline and takes the Rust observer's
report directory for the chosen revision as its second argument.

```sh
observer=tools/rust-qa/prototype/offline/windows
python3.13 -IB "$observer/compiler_rt.py" fetch "$work/credits-inputs"
python3.13 -IB -m unittest discover -s "$observer" -p test_compiler_rt.py
python3.13 -IB "$observer/compiler_rt.py" review \
  "$work/credits-inputs" "$work/report" "$work/credits"
sha256sum "$work/credits/"*
```

Expect four passing tests and a private `compiler-rt-notices.zip` of
80,279 bytes, SHA-256
`f70c0b806d641e86c3161dc1ecab96fa8ba2188aef3bbac135a84b7973b6799b`.
The `compiler-rt.json` report binds that ZIP to the Rust report,
its supplement, product revision and compiler comparison status.
It records the source URLs and digests for every snapshot.
The local `dc28bf17` report SHA-256 is
`8cedb303be0339de4fbb3a21b72f1070789259780af39a3eb118a31edee6b77f`.
The GitHub file API and a separate raw-file download produced identical
reports and ZIPs. For a new build rerun both observers with its verified
artifacts and retain the four output files together.

## Windows runtime credit file

The [plain-text credits](../../rust/audit/notices/rust-runtime-credits.txt)
carry the original permission texts for the Windows x64 and experimental
ARM64 editor and worker. The UTF-8 file uses LF line endings and has
122,923 bytes. Its SHA-256 is
`255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3`.
The original `af03720d` installer evidence remains unchanged.

The source comparison used both verified supplements from that build.
All 94 Rust files and excerpts match byte for byte. Forty distinct texts
cover those entries. Each block gives the SHA-256 of the original bytes
and every associated source path. Two additional blocks contain the
original LLVM 3.9.0 compiler-rt credits and license. That license includes
the complete historical MIT permission. Keep the 2009–2015 notice and
the 2009–2016 form in Rust's combined license.

This preserves the [seven previously missing copyright lines](msi-llvm-review.md)
for memchr, Crossbeam, rust-dwarf, compiler-rt, addr2line, object and
Unicode, along with the associated permissions. The embedded Rust index
lines are quoted verbatim, including their markup. The Fuchsia
authors appear in the upstream index because it covers multiple platforms.

From the project checkout, check the text and all original file hashes
without a network connection.

```sh
python3.13 -IB -m unittest discover -s tools/rust-qa/prototype/offline/windows \
  -p test_rust_runtime_credits.py
sha256sum rust/audit/notices/rust-runtime-credits.txt
```

Expect two passing tests and the digest above. The first test checks the
mapping from original names to measured SHA-256 values against a digest
computed from the Rust observer's `notices` object. The second checks
the seven attributions and the older LLVM MIT date.

For a new candidate run the [paired comparison](#reproduce-the-private-comparison)
using that commit and its compiler and payload archives. Expect an empty
`coverage.noLiteralMatch` list for each architecture. Separately compare
the installed `third-party-notices.zip` with the portable copy. A matching
text inventory cannot establish the exact functions retained in either
program or approve external redistribution.

## Select the Rust terms per executable

[The component review](../../tools/rust-qa/prototype/offline/windows/rust_grants.py)
binds the paired Rust report to each editor or worker receipt and executable
hash. It checks all 28 target library archive hashes per target, the 20
inputs identified in each link, the source records and the 94 original
texts. It also checks the previous compiler-rt terms, Abseil credit in
`native-supplement.md` and the separate division notice described below.
The [MSI observer](../../tools/rust-qa/prototype/msi/llvm_review.py)
compares those inputs with the actual installer and portable receipts.
An `openSourceComparisons` result of `[]` covers these Rust inputs only.
The complete application and package require separate conclusions.

| Library or portion | Selection for the two Windows targets |
| --- | --- |
| alloc, panic_unwind, rustc-std-workspace-alloc, rustc-std-workspace-core, unwind and windows-link | MIT under the verified Rust grants above |
| std, std_detect and core | MIT including backtrace, Crossbeam, stdarch and memchr credits. Preserve Unicode-3.0 with the core data |
| addr2line, adler2, cfg-if, libc, memchr, miniz_oxide, object and rustc-demangle | MIT from each locked version. Keep the extra adler2 0BSD text |
| hashbrown | MIT and the Apache-2.0 grant for the SwissTable port. Keep Abseil attribution with it |
| gimli | Apache-2.0 including the separate rust-dwarf header |
| compiler_builtins | MIT for the choice in its manifest along with mandatory MIT and Apache-2.0 WITH LLVM-exception. Keep compiler-rt credits, bundled libm and division permissions separately |
| libm in compiler_builtins | MIT including two CORE-MATH excerpts, BSD-2-Clause for two Schultz excerpts, SunPro for 47 developer notices, `LicenseRef-Sun-2004` for the four remaining Sun notices |

The 1993 Sun notices name SunPro or SunSoft. The 2004 texts in `exp`,
`pow`, `k_tan` and `k_tanf` omit that developer clause. The output
includes both 2004 forms as extracted license text. Keep all original
notices in either case. This selection concerns the target libraries.
Application Cargo builds of similarly named crates require their own
review. For example, redistribution of the full Rust source archive
would bring in platform code and source comments beyond these Windows
binaries, including Intel manual quotations in the x86 detection code.

### Accompanying division notice

**Keep [windows-division-notice.txt](windows-division-notice.txt) with
the private distribution.** Its SHA-256 is
`98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c`.
The Windows x64 package generator now adds the complete file under
`repository/docs/rust/windows-division-notice.txt` in
`third-party-notices.zip`. Its path is in `NOTICE.txt` and the manifest
records the digest. Check the same bytes in both the portable package
and the MSI cabinet. Windows ARM64 and Linux do not select this file.
For [c77a5a00](candidate-c77a5a00.md) and older x64 packages supply the
notice separately. Keep it with individual x64 programs as well.

For a binary copy, clause 2 requires the copyright, conditions and
disclaimer in the documentation or other accompanying material.
Source redistribution must retain the notices under clause 1. Keep the
Apache-2.0 license in the runtime credits alongside the BSD notices.

The Rust module `int/specialized_div_rem/mod.rs` lines 11–12 traces its
origin to [specialized-div-rem 1.0.0](https://crates.io/crates/specialized-div-rem/1.0.0).
That archive declares MIT or Apache-2.0. Its `LICENSE-APACHE` names
Aaron Kutch in 2018. Select Apache-2.0 and preserve this attribution for
both targets. The x64 specialization at lines 217–228 uses
`asymmetric.rs`. Its lines 45–47 and the upstream crate's
`src/asymmetric.rs` lines 116–118 identify the CodeProject adaptation.
The ARM64 path at lines 143–165 uses a different implementation.
For ARM64 retain the Kutch attribution in the separate file supplied
with the transfer. The Apache license is present in both runtime files.
The source archive has no separate NOTICE file.
Only x64 adds BSD-2-Clause for this adaptation.

The [12 June 2014 article](https://web.archive.org/web/20140612184125id_/http://www.codeproject.com/Tips/785014/UInt-Division-Modulus)
and [3 July 2023 copy](https://web.archive.org/web/20230703121507id_/https://www.codeproject.com/Tips/785014/UInt-Division-Modulus)
credit Jacob F. W. in 2014. Both apply the linked BSD license to article
and source. The [contemporary OSI page](https://web.archive.org/web/20140620230500id_/http://opensource.org:80/licenses/bsd-license.php)
gives the two-clause template. The notice uses the article's credit and
year in that template. The [linked ZIP](https://web.archive.org/web/20241116203501id_/https://www.codeproject.com/KB/recipes/785014/UInt128.zip)
contains a November 2014 `UInt128/uint128_divmod.cpp` with its own 2013
Jacob Wells notice. Keep that exact license too. The ZIP disclaimer
uses “COPYRIGHT OWNER” where the article template uses “COPYRIGHT HOLDER”.

The complete `divmod128by128` function matches in both article snapshots
and that ZIP after HTML decoding and whitespace normalization. Its
normalized SHA-256 is
`c0581bdef9c5e8abe80477edbaff6de3d832f119e4a84d5dc77cf6103c826fb2`.
The Rust version uses different language constructs and names. The
explicit source references and corresponding operations support retaining
the upstream terms. The [Hacker's Delight permissions](https://web.archive.org/web/20140313003119id_/http://www.hackersdelight.org:80/permissions.htm)
allow use, copying and distribution of the site's code with or without
modification and waive attribution. That grant excludes the site's prose
and pictures.

### Reproduce the division comparison

Use the verified `rust-src` archive from the paired comparison. Run these
commands in the checkout with Python 3.13 and curl. Omit `--fetch` on
offline replay with the same six cached files. An unavailable or changed
snapshot requires review. The script never runs downloaded code.

```sh
observer=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$observer" -p test_rust_grants.py
mkdir -p "$work/division"
python3.13 -IB "$observer/division_sources.py" "$work/rust-src.tar.xz" \
  "$work/division" --fetch > "$work/division.json"
sha256sum docs/rust/windows-division-notice.txt "$work/division.json"
```

Expect five tests, the accompanying notice hash above and comparison
SHA-256 `a53240818f8752fe87df5e4e5581432854389bebe9b8a22f461b877aa883829d`.
The report identifies all six snapshots, source paths and original hashes.

For the historical rehearsal only, set `oldQA` to the verified private
`af03720d` QA ZIP and `oldReport` to its paired `windows-rust-std.json`.
Git must contain the full runtime credit revision below.

```sh
python3.13 -IB "$observer/rust_grants.py" "$oldQA" "$oldReport" \
  c77a5a00379ad3899d7860458a85ad81f07f77d2 > "$work/rehearsal.json"
sha256sum "$work/rehearsal.json"
```

All four original receipts passed this rehearsal. Expect SHA-256
`f59c8730da769da9d270bb9cdcd6f04b939d536ddf0a7ac11f8177deac20dfa6`
and `delivery` set to `rehearsal`. This intentionally compares old
receipts with newer texts. For an actual delivery use the paired MSI
review on its own archives. No Windows program runs during these checks.
