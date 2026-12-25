# Native and platform Cargo sources at 07e3a7ef

These decisions cover 15 of 22 native, ABI and platform inputs in the
[remaining source groups](cargo-license-decisions.md). The original
archives had 2,962 files in total across these 15 keys. The candidate
[file review](cargo-notice-review-07e3a7ef.md#offline-replay) identified
94 ranges. Review the [additional source notices](../../rust/audit/notices/native-supplement.md)
with the existing notices. The expressions combine obligations for
different files, including optional targets and documentation. No
program license or distribution approval follows from this list.

## Reviewed originals

Use the crate name and version to obtain the original archive from
`https://static.crates.io/crates/NAME/NAME-VERSION.crate`. For each row
the original license file hash matched a packaged notice. All 14 primary
MIT grants matched the [reference](../../rust/audit/notices/accesskit-MIT)
from the permission paragraph after whitespace normalization. Preserve
each original copyright. The winit license matches the Apache 2.0 text
after whitespace and appendix placeholder bracket normalization.

| Cargo key | Combined source decision | Primary grant | Original archive SHA-256 |
| --- | --- | --- | --- |
| `cc v1.11.3` | MIT | `LICENSE-MIT` | `02f0e023adb368345ce0ca6cdfc0f24a06554468d0e8503e14a0841de79bfa69` |
| `hashbrown v0.15.5` | MIT AND Apache-2.0 | `LICENSE-MIT` | `9229cfe53dfd69f0609a49f65461bd93001ea1ef889cd5529dd176593f5338a1` |
| `hashbrown v0.16.1` | MIT AND Apache-2.0 | `LICENSE-MIT` | `841d1cc9bed7f9236f321df977030373f4a4163ae1a7dbfe1a51a2c1a51d9100` |
| `hashbrown v0.17.1` | MIT AND Apache-2.0 | `LICENSE-MIT` | `ed5909b6e89a2db4456e54cd5f673791d7eca6732202bbf2a9cc504fe2f9b84a` |
| `http v1.5.0` | MIT AND LicenseRef-IETF-TLP-4-Excerpt AND BSD-3-Clause | `LICENSE-MIT` | `918d3568bebf352712bc2ef3d46a8bcf1a75b373be6539de198e9105cbbf9ce0` |
| `linux-raw-sys v0.12.1` | MIT AND CC-BY-4.0 | `LICENSE-MIT` | `32a66949e030da00e8c7d4434b251670a91556f4144941d37452769c25d58a53` |
| `linux-raw-sys v0.4.15` | MIT AND CC-BY-4.0 | `LICENSE-MIT` | `d26c52dbd32dccf2d10cac7725f8eae5296885fb5703b261f7d0a0739ec807ab` |
| `rusqlite v0.43.0` | MIT | `LICENSE` | `f172c4812a19b26d1c23cdb0070e69db335503dfa378b910eb857386e5b8beba` |
| `rustix v0.38.44` | MIT AND CC0-1.0 AND CC-BY-4.0 | `LICENSE-MIT` | `fdb5bc1ae2baa591800df16c9ca78619bf65c0488b41b96ccec5d11220d8c154` |
| `rustix v1.1.6` | MIT AND CC0-1.0 AND CC-BY-4.0 | `LICENSE-MIT` | `e5e76742e5294153d4dde1207dbec5bdd81eef6fabdc0d2118babadabfd858aa` |
| `tokio v1.54.1` | MIT | `LICENSE` | `b52fd3255258d26fac7264ab5a76b53c13367136dc011d3d6ad4f8ed070396a3` |
| `tower-http v0.6.11` | MIT AND CC0-1.0 | `LICENSE` | `4cfcf7e2740e6fc6d4d688b4ef00650406bb94adf4731e43c096c3a19fe40840` |
| `wgpu v30.0.0` | MIT | `LICENSE.MIT` | `6d8f4bd44d92da5270f03409dba9f952dab24f128e05d6a554926101d1bf9114` |
| `wgpu-hal v30.0.2` | MIT | `LICENSE.MIT` | `a57452fe453658e141aafdb09de1028afa498805fab518238ddf372a518813ff` |
| `winit v0.30.13` | Apache-2.0 AND MIT AND W3C-20150513 AND CC-BY-SA-4.0 | `LICENSE` | `a6755fa58a9f8350bd1e472d4c3fcc25f824ec358933bba33306d0b63df5978d` |

## Compiler, ABI and system call sources

- **cc** is host-only in the x64 [link records](cargo-notice-review-07e3a7ef.md#compiler-and-link-observations).
  Its compiler message handling matches the cited
  [Rust linker](https://github.com/rust-lang/rust/blob/5db81020006d2920fc9c62ffc0f4322f90bffa04/compiler/rustc_codegen_ssa/src/back/linker.rs#L27-L38)
  with separate branches for VSLANG and LC_ALL. The same Rust revision
  contains the [Apple SDK exclusions](https://github.com/rust-lang/rust/blob/5db81020006d2920fc9c62ffc0f4322f90bffa04/compiler/rustc_codegen_ssa/src/back/link.rs#L3245-L3275)
  for TV, phone, Watch and XR, factored into a closure by cc.
  Its [MIT grant](https://github.com/rust-lang/rust/blob/5db81020006d2920fc9c62ffc0f4322f90bffa04/LICENSE-MIT)
  has digest `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
- **linux-raw-sys** and **rustix** each provide three choices in
  COPYRIGHT and both manifests. Use MIT. The two linux-raw-sys
  archives contain generated declarations, constants and layout
  checks for the Linux userspace API. The [Linux syscall note](https://github.com/torvalds/linux/blob/v6.14/LICENSES/exceptions/Linux-syscall-note)
  distinguishes normal system calls from kernel code reuse. No right
  to copy arbitrary kernel implementations is inferred. Neither
  linux-raw-sys archive had an extracted member in the x64 editor
  capture. Inlining and constant use remain possible.
- All four archives include the identical Bytecode Alliance
  organizational policy (SHA-256
  `a62b69bf86e605ee1bcbb2f0a12ba79e4cebb6983a7b6491949750aecc4f2178`).
  Its requirement to respect others' licenses concerns behavior.
  Retain it under the package terms. The separate individual policies
  credit [Contributor Covenant 1.4](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/content/version/1/4/code-of-conduct.md)
  and change enforcement and reporting. Preserve the attribution,
  change summary and [CC BY 4.0](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/LICENSE.md)
  for these policy adaptations.
- **rustix** has retained text in both versions in the Linux x64
  editor. The original source references identify Rust's
  [descriptor calls](https://github.com/rust-lang/rust/blob/326ef470a8b379a180d6dc4bbef08990698a737a/library/std/src/sys/unix/fd.rs),
  [seek enum](https://github.com/rust-lang/rust/blob/dca3f1b786efd27be3b325ed1e01e247aa589c3b/library/std/src/io/mod.rs)
  and [Unix I/O slices](https://github.com/rust-lang/rust/blob/dca3f1b786efd27be3b325ed1e01e247aa589c3b/library/std/src/sys/unix/io.rs),
  [module](https://github.com/rust-lang/rust/blob/fa68e73e9947be8ffc5b3b46d899e4953a44e7e9/library/std/src/os/fd/mod.rs)
  and [owned and raw descriptor wrappers](https://github.com/rust-lang/rust/tree/334a54cd83191f38ad8046ed94c45de735c86c65/library/std/src/os/fd),
  [Windows socket and raw types](https://github.com/rust-lang/rust/tree/4f9b394c8a24803e57ba892fa00e539742ebafc0/library/std/src/os/windows),
  [short CString helper](https://github.com/rust-lang/rust/blob/a00f8ba7fcac1b27341679c51bf5a3271fa82df3/library/std/src/sys/common/small_c_string.rs)
  and [weak lookup](https://github.com/rust-lang/rust/blob/fd0cb0cdc21dd9c06025277d772108f8d42cb25f/library/std/src/sys/unix/weak.rs).
  All eleven cited Rust files resolved. Their revisions have the same
  MIT text as cc's Rust donor and the two rustix grants. Preserve the
  additional Rust Project Developers line from the [libc grant](https://github.com/rust-lang/libc/blob/008f905256d27eb5dd416d0976678ee6c2855554/LICENSE-MIT)
  for the 1.1.6 [support types](https://github.com/rust-lang/libc/blob/008f905256d27eb5dd416d0976678ee6c2855554/src/types.rs).
- The indexed ranges omitted the separate vDSO attribution in
  `src/backend/linux_raw/vdso.rs`. Both versions identify translations
  of the reference parser. The [6.12](https://github.com/torvalds/linux/blob/v6.12/tools/testing/selftests/vDSO/parse_vdso.c),
  [6.13](https://github.com/torvalds/linux/blob/v6.13/tools/testing/selftests/vDSO/parse_vdso.c)
  and [later patched source](https://github.com/torvalds/linux/blob/01587d80b04f29747b6fd6d766c3bfa632f14eb0/tools/testing/selftests/vDSO/parse_vdso.c)
  explicitly carry Andrew Lutomirski's CC0 1.0 dedication. The 1.1.6
  parser adds GNU hash handling and adjusts s390x pointer arithmetic.

## Containers and worker inputs

- **hashbrown** describes a Rust port of SwissTable. The portable
  byte match in all three versions uses XOR, subtraction and masking
  as in [Abseil's portable group](https://github.com/abseil/abseil-cpp/blob/20181200/absl/container/internal/raw_hash_set.h#L423-L448).
  The same false positive caveats and triangular probing recur.
  Preserve the 2018 Abseil Authors header and [Apache 2.0](https://github.com/abseil/abseil-cpp/blob/20181200/LICENSE)
  for the port alongside Amanieu d'Antras's MIT grant. The root
  comparison tree had no NOTICE file. Retain the README explanation
  of the adaptation and mark further modifications. Both sources cite
  [Sean Eron Anderson's byte test](https://graphics.stanford.edu/~seander/bithacks.html#ValueInWord).
  Its individual code snippets carry a public-domain statement. The
  surrounding article has separate rights. The x64 editor archive
  captures show inputs without Linux extraction or Windows member
  observations. The comparison release does not date the original port.
- **rusqlite** identifies a historic rust-postgres API relationship.
  Compare [postgres 0.1.0](https://static.crates.io/crates/postgres/postgres-0.1.0.crate),
  [0.8.0](https://static.crates.io/crates/postgres/postgres-0.8.0.crate)
  and [rusqlite 0.1.0](https://static.crates.io/crates/rusqlite/rusqlite-0.1.0.crate).
  The early example and the transaction and result descriptions overlap.
  Eight whitespace-folded Rust source lines over 40 characters from
  the two postgres releases match current rusqlite, including generic
  signatures. Keep both dated Steven Fackler notices and John Gallagher's
  early notice. Native SQLite is a separate review below.
- **tokio** uses the scheduler interval 61 as in [Go 1.20](https://github.com/golang/go/blob/go1.20/src/runtime/proc.go).
  Its two comments attribute the number, with no scheduler implementation
  copied there. The copy and buffer documentation overlaps
  [Rust I/O](https://github.com/rust-lang/rust/blob/1.82.0/library/std/src/io/mod.rs)
  and [copy](https://github.com/rust-lang/rust/blob/1.82.0/library/std/src/io/copy.rs).
  Retain the matching [Rust MIT grant](https://github.com/rust-lang/rust/blob/1.82.0/LICENSE-MIT)
  alongside Tokio's notice. The sharding reference describes the
  starting index calculation.
- **tower-http** includes the first 140 lines of
  [tesaguri's macro](https://gist.github.com/tesaguri/2a1c0790a48bbda3dd7f71c26d02a793/98f01f7ccd9a070a6f15f5abd7437c5084039496)
  after its attribution. It replaces the final example with a re-export.
  The [author's comment](https://gist.github.com/tesaguri/2a1c0790a48bbda3dd7f71c26d02a793#gistcomment-3622246)
  explicitly dedicates the code under CC0 1.0. Preserve this alongside
  the MIT license. Link observations concern the crate as a whole.
- **http** quotes [IETF RFC 7230 §5.3](https://www.rfc-editor.org/rfc/rfc7230#section-5.3)
  in `src/uri/mod.rs`. Its five lines of prose and four lines of ABNF
  match the original after removing documentation prefixes and fences.
  The RFC has the pre-5378 legend. The [2008 draft](https://www.ietf.org/archive/id/draft-ietf-httpbis-p1-messaging-04.txt)
  has a different Request-URI rule. The new origin-form and related
  alternatives appear in [2012](https://www.ietf.org/archive/id/draft-ietf-httpbis-p1-messaging-20.txt)
  and the quoted paragraph in [2013](https://www.ietf.org/archive/id/draft-ietf-httpbis-p1-messaging-25.txt).
  Keep the quote unmodified and clearly attribute the IETF and RFC number
  with the source. `LicenseRef-IETF-TLP-4-Excerpt` refers only to the
  prose under [Trust Legal Provisions 4.0 §§3.c–d](https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf)
  cited in the supplement. The reference replaces the optional verbatim
  clauses in new packages. Use the complete applicable legal text
  if embedding this local reference in SPDX. This is a limited excerpt
  right. Do not apply AGPL modification rights to that prose. For an
  independently modifiable source package replace the paragraph with
  original prose and a reference, then recheck the modified source.
  [ABNF is a Code Component](https://trustee.ietf.org/documents/trust-legal-provisions/code-components-list-3/).
  Retain the full three-condition grant under §§4.c–e. The [IETF correction](https://trustee.ietf.org/wp-content/uploads/Corrected-TLP-5.0-legal-provsions.pdf)
  confirms the earlier “Simplified BSD” name was erroneous. The text
  includes the non-endorsement clause.

## Editor bindings and documentation

- **wgpu** and **wgpu-hal** have identical gfx-rs MIT grants at
  `dc0d97139e8205818c703741c7be7cb3b96888bd5917b8d6fc6133731e403c21`.
  The indexed passages concern texture copies, plane selection and
  resource lifetimes. The DX12, Metal and Vulkan limit comparisons
  reference API specifications. The example shaders use the crate terms.
  Both crates have Linux x64 editor text and Windows member observations.
- wgpu also vendors 128 generated files for the web backend. Compare
  [web-sys 0.3.92](https://static.crates.io/crates/web-sys/web-sys-0.3.92.crate)
  at `84cde8507f4d7cfcb1185b8cb5890c494ffea65edbe1ba82cfd63661c805ed94`.
  Use [wgpu's import rule](https://github.com/gfx-rs/wgpu/blob/8bf3e5ff4ab45e2c150e0d6c70d01d25f5b126c1/xtask/src/vendor_web_sys.rs#L265-L293)
  to strip cfg attributes in each matching `src/features/gen_*.rs`.
  After removing whitespace and trailing commas before closing
  parentheses, every resulting body matched the suffix of its wgpu
  counterpart. Keep Alex Crichton's [MIT notice](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.115/LICENSE-MIT).
  These files accompany the source independently of desktop target selection.
- **winit** adapts the [Druid 0.7.0 keyboard mapping](https://github.com/linebender/druid/blob/v0.7.0/druid-shell/src/platform/windows/keyboard.rs)
  with Location changed to KeyLocation, is_extended to extended and
  VK_ABNT_C2 to ABNT_C2. The file matches the crate at SHA-256
  `cb59ab0204d13f938de543731cce4c8d7c986357d6734f8bcf8b80a883a89c3a`.
  Preserve the 2020 Druid Authors notice under Apache 2.0. The
  [Rust Windows buffer helper](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/src/libstd/sys/windows/mod.rs)
  and [web cursor transformation](https://github.com/rust-windowing/softbuffer/blob/ab7688e2ed2e2eca51b3c4e1863a5bd7fe85800e/src/web.rs#L196-L223)
  have MIT options. Keep the existing [softbuffer grant](../../rust/audit/notices/winit-0.30.13-softbuffer-MIT)
  and Rust header. The Qt and Windows dark-mode comments describe
  inspiration. The Linux keycode reference concerns numeric UAPI values.
- The [2017 Key](https://www.w3.org/TR/2017/CR-uievents-key-20170601/)
  and [Code](https://www.w3.org/TR/2017/CR-uievents-code-20170601/)
  specifications each link to the 2015 W3C terms. Preserve the full
  permission and disclaimer, 2017 credits and 2021 short notice with
  the changed variant names and descriptions. The separate
  `docs/res/ATTRIBUTION.md` identifies the four keyboard SVGs as
  modified work by John Nunley after Tomiĉo. Keep those graphics and
  further adaptations under [CC BY-SA 4.0 §3](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en),
  retain author, source, change and license information, and impose no
  additional restrictions. These are separate documentation works.
  The source expression does not license Rust code under ShareAlike.

## Seven remaining sources

- **getrandom 0.2.17, 0.3.4 and 0.4.3** explicitly attribute the
  RDRAND self-test to Linux. The [5.18 routine](https://github.com/torvalds/linux/blob/v5.18/arch/x86/kernel/cpu/rdrand.c)
  bears Intel's GPL-2.0-only header. The Rust version counts repeated
  words starting at Word::MAX. Establish whether only the algorithm
  was used or replace the adaptation. Ordinary syscall use cannot
  resolve this provenance. Also check the browser-or-node and Rust
  weak lookup references in 0.2.17 and optional raw and WASI inputs.
- **libc** cites a [GPL-2.0 kernel implementation](https://github.com/torvalds/linux/blob/8a696a29c6905594e4abf78eaafcb62165ac61f1/rust/kernel/ioctl.rs).
  Separate ioctl constants from adapted implementation and review QNX
  alignment types, bytemuck and Rust donors. The original Windows x64
  worker capture lacked this library.
- **libm** carries Sun, FreeBSD and MIT material. After removing line
  comments, whitespace and four `$crate::` prefixes the vendored
  macro matches [cfg-if 1.0.0](https://static.crates.io/crates/cfg-if/cfg-if-1.0.0.crate),
  SHA-256 `baf1de4339761588bc0619e3cbc0120ee582ebb74b53b4efbf79117bd2da40fd`.
  Preserve Alex Crichton's MIT notice. The [stdarch donor](https://github.com/rust-lang/stdarch/blob/690b3a6334d482874163bd6fcef408e0518febe9/crates/std_detect/src/detect/os/x86.rs#L142)
  carries a 2017 Rust MIT choice. Resolve the Intel manual quotation
  in `src/math/arch/x86/detect.rs` separately. Preserve David Schultz's
  BSD terms and the 50 Sun permission blocks. Four 2004 blocks in
  exp, pow, k_tan and k_tanf lack the developer line required by the
  [SunPro template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/SunPro.json).
- **libsqlite3-sys** bundles SQLite 3.54.1. In sqlite3.c the
  SQLITE_CORE define is set at line 26. The Fossil functions are
  conditional on SQLITE_ENABLE_RBU at line 227041. The crate's
  build script never explicitly sets it. Check the real compiler
  defines and symbols before concluding absence. The compact record's
  2,231 retained sections cannot settle this. For the source copy
  compare the three routines with [Fossil delta.c](https://fossil-scm.org/home/doc/trunk/src/delta.c)
  and pin the actual donor. It carries a 2006 credit and references
  [BSD terms](https://fossil-scm.org/home/doc/trunk/COPYRIGHT-BSD2.txt)
  with a 2007 credit and separate views disclaimer. Keep this review
  separate from [SQLite's public-domain statement](https://www.sqlite.org/copyright.html).
- **ring** needs conclusions for the individual grants in BoringSSL,
  Fiat, once_cell and assembly generators including Windows variants.
  The [native comparison](../../tools/rust-qa/prototype/offline/native-provenance.md)
  and twelve x64 assembly reproductions concern bytes and input
  provenance. A single ISC label cannot cover all variants by itself.
