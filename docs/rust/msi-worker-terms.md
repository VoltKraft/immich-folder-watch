# Windows worker terms at 35097ab0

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

Expect ten passing tests and these SHA-256 values in command order.

```text
26fd22d2f6cd062a45bf87f819c0a8799f415806a8b009fce5d08294704a5c47
e04fcc192e61706a2ad0ec02d57cfea21ae0634243c9ab366e9c4197aa936f6a
f83969d2028062d7fc60292b17c2e5eb4dfea3c6e9ebf3d20403b642dd158264
```

Complete the MSI comparison to bind the reports to the installed workers,
Rust runtime, source decisions and accompanying texts. A changed input,
member, association or grant requires a new review. The receipts alone
cannot establish delivery to the recipient.
