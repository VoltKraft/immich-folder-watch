# Private Rust candidate artifacts

“Private” denotes intended QA use throughout this record.
For `55eead68`, use the [four local inventories](#four-package-comparisons-at-55eead68)
and [acceptance matrix](acceptance.md#package-checks-at-55eead68).
Keep the [previous inventories](#four-package-comparisons-at-239ac522),
[Windows build inputs](windows-tooling-review.md) and
[earlier matrix](acceptance.md#package-checks-at-239ac522) with `239ac522`.
No hosted transfer of these packages is recorded. Keep the
[historical access review](candidate-access-e2845a6c.md) for earlier uploads.
Signed-in readers may be able to download artifacts from public repositories.

Exclude the private packages at `d20952e9` after the
[Windows checkpoint failure](local-d20952e9.md#windows-power-loss).
Keep the [subfolder and import failures](local-2017a1af.md),
[alias and Save failures](local-44fb4fa4.md#two-local-regressions),
failed [batch comparison](local-98cc6afe.md#overlapping-batch-failures),
[incomplete inventory](local-0e273981.md#incomplete-owner-inventory),
[busy lookup](local-38ed921d.md#lost-edits-while-reading-or-reassigning-a-mapping)
and [earlier edit controls](local-20c5c34d.md#edits-after-an-earlier-upload)
separate. Release requires four packages on one revision, offline
reconstruction on both x64 platforms and access evidence for actual
transfers. The [earlier reconstruction](recovery-9694c2ee.md) and
hosted downloads below are historical.

## Windows x64 at 55eead68

The private 0.2.2930 build used the [frozen product](acceptance.md#private-build-inputs-at-55eead68).
Both portable writes matched, as did the MSI writes. The eleven ZIP
files and the event message library matched the installed file list
in the MSI readback. The editor and worker matched the original
GNU LLVM outputs. Each of the three support files had two Linux links.
The portable notice ZIP contained 1,649 entries. The separate kit
check verified all 500 regular files and the 14 modified archives.
These are build checks. Use the [offline replay](../../tools/rust-qa/prototype/msi/linux/README.md#verify-the-offline-x64-rebuild)
and [native observer](../../tools/rust-qa/windows-local/desktop-connection/prototype_msi_installed_2930.ps1)
for the independent comparisons.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `1a9085e61a6e612aa52be6d1f48f4cdef9da4b6a8556ad2ea36d47b00f60573f` |
| Portable receipt | `c3deb5c9073d3a8ec6f85ecfd2812c436dd5bd5e1c563f6805474e732c8f55dd` |
| Source TAR | `8a95bf88634e57b6c673240d9ff1d8ad66e7e514cbf5349d7c5fb0ed9df69114` |
| Kit manifest | `c8603ba753637613d717dfaf5e6a825611e481c80da923dc50273eca80e5a0ed` |
| MSI | `822b32190f066393737042d21202a3510afa72ab3b15262a9cccc8fbbef755c2` |
| Installer receipt | `d65c9a53a0efcdf01aa96809ecd4a59df6443539d97921b20d4cd6138a18fd3e` |
| Companion | `0ac0771d35969c193bcf2bec3ee14ecc562e924f377e8fc5d0d8df3cea871136` |
| Writer | `0d3c31d623338da432b1b54238aab9d9539b03cacad7143435f978e7f9ca80d9` |
| Database | `14e589576b1123b9556829d5640951a38d7d262c731fa546c826f37a3088132f` |

### Offline Windows x64 replay at 55eead68

Observer `9b0abae5` selected product 2930 from full history and verified
a separate one-commit source checkout. Both rebuilt executables
matched the originals byte for byte. The fresh compiler receipts
differed. The [assembler](../../tools/rust-qa/prototype/msi/linux/rebuild.py)
used the verified original receipts and notices with the rebuilt
programs. The portable ZIP, message library, process guard, MSI
and companion were byte-identical to their respective originals.
The host writer used 43 locked crates. Only its digest changed in
the new installer receipt. The original files remain separate.

| Private result | SHA-256 |
| --- | --- |
| New desktop compiler receipt | `201319f4ef06ab1ab351cd918421183004767eb71ec4381b9a4ec67ebf148eca` |
| New worker compiler receipt | `74794ccfe0edf01db5f9a79404719e42f0e38ba68c2e6b0db0360713a73dfaf6` |
| New writer | `60eed7a7e5e417595541f5b829dc589b3c2394f030298122bfe570949d3139ac` |
| New installer receipt | `34a48bfbb44415e6130cd4c30f3176bb92528fe491d3e07b60e5efa227dcb7ad` |
| Verification report | `891a482f55d9d4139b3207067aef45631a3630ebf04ffb56333ede2353a8e87f` |

### WPF rollback inputs at 55eead68

The [private 3.0.5 rehearsal](../../tools/rust-qa/windows-local/desktop-connection/README.md#rehearse-wpf-rollback-with-the-linux-built-rust-installer)
uses the 0.2.2930 x64 cabinet and guard. Two writes matched and
the writer refused the 0.2.2862 MSI. The independent reader checked
20 tables and 104 columns. The new trial package code is
`{63067D6A-6E2F-5C22-BF2B-B297BEF8A741}`.
The GNU LLVM client used 168 compiler units and 55 archive inputs.
Two independent relinks reproduced the executable. Eleven tests
passed for the client and the selection of the test media.
Keep this trial separate from the ordinary candidate. These input
checks do not establish native rollback.

| Private input | SHA-256 |
| --- | --- |
| Eleven-file list | `c20c1e86da34f1b6a7b7fb83f479a90193641d2a8f4661615d7a8cd515883f87` |
| Test MSI | `844e14049fff390943a1180d3b7dc03a7585048d912888aedf0ee477a8d00ecc` |
| Readback | `81fec3da7f255e1a0d09262b1d0739fecfbfadfc93d62feedd65c79e3ccd58c7` |
| Client | `1455e8503cc2bbe0aba2371d7205290015bb8940898f26b559476e14009aad89` |
| Client receipt | `0f8033a83b865081543424156cab63a41de55aedae15b02990d9508576cc9a36` |

## Experimental Windows ARM64 at 55eead68

The private 0.2.2930 build used the same product tree as
[Windows x64](#windows-x64-at-55eead68). Both ARM64 portable writes
matched and both MSI writes matched. Readback identified eleven
portable files and the additional event message library. The editor
and worker matched the GNU LLVM outputs. Each support file had two
Linux links. The notice ZIP contained 1,645 entries. No ARM64
application or installer was executed.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `c1272d55856c78f1939815ac37daa35f62998a6911060efe46242d9616f51077` |
| MSI | `382c23805fd928c5fbe9155946dc20a75ccf0d087c230dbcafbc6fb3244fd8a2` |
| Installer receipt | `b46e94c60dc194909bc57e784a649b3c42ea53ff267192351813ba3402ebd5e0` |
| Companion | `249a723ce5926294fb9d1531c42694610ff31ee172876cb2ac7d4fd9d6216add` |
| Writer | `9b2f9008c98071021b72db2ff70f356839954a54208aaa51112db7c3bbfa3e86` |
| Database | `d735201e14d670e189cfa063d7e8939d7ae707a215f97e794feb93fada6e8dcb` |

## Windows notice comparison at 55eead68

The independent Windows comparison checked each original database
(20 tables, 104 columns and 27 streams), its cabinet, the embedded
guard and the companion ZIP. Each of the twelve cabinet files matched
the eleven portable files plus the event library. All five fonts on
each target matched the original sources. Regenerating both notice
archives from the corresponding source selections reproduced the
original ZIPs. The two targets share 1,129 source excerpts and 17
reference texts.

| Target | Source crates | Byte ranges | Notice ZIP SHA-256 |
| --- | ---: | ---: | --- |
| x64 | 247 | 1,579 | `001b2b4bab10dccc57426bb361943ded2acee7a284765c2e939ee97f044a2012` |
| ARM64 | 246 | 1,576 | `6b803aa7a18181fb16221c9e8611a2d5c228babb4751a93922adbaa0f49adfad` |

Relative to 0.2.2862, only `NOTICE.txt`, `manifest.json` and
`portable.spdx.json` changed in each notice ZIP. All seven comparison
reports reproduced, including the coverage summary with SHA-256
`b3d3fa72b5509b594443cd1f76a9f699e85543994299842c55b40c6fb0c32c61`.
The original installer records retain `NOASSERTION` for the worker,
editor and notice ZIP on both targets. File conclusions and permission
to distribute remain separate from this comparison.

## Linux x64 at 55eead68

The [independent reader](../../tools/rust-qa/prototype/flatpak/inventory.md#run-on-linux)
imported the first Flatpak into a temporary OSTree repository.
All 16 files matched the expected contents. The notice check covered
343 Cargo packages, 457 SPDX packages, 1,937 original notices and five
fonts. All 16 reader tests passed with the archived controls enabled.
The first three attempts with a 296 MiB address space limit stopped
before a complete import. With more memory the product reader and the
later reader with the three private output pins agreed byte for byte.
No application was installed during these checks.

The second x64 build reproduced the portable archive, Flatpak and
receipt. All twelve main comparisons and fifteen review files matched.
The separate import of the second bundle reproduced the report below.
The offline source check used all 486 inputs and regenerated the audit
report with SHA-256
`6009a17b5825a71f0b88c3fe95da945282bcf5157749f9f510c6fd429b2123ce`.
The 271 open SPDX records still need review.

The private relink changed the Plasma protocol XML in a separate
checkout. The marker reached both the editor and Job Notebook.
The comparison matched 290 and 286 compiler units respectively.
Both original program hashes stayed fixed. Neither modified binary ran.
The separate import comparison verified the two MSVC import libraries
and both license files. The only supplemental summary difference
was the `microsoftImports` record.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `cda7e99958a3f368952fcaa8c76f840131a8df6e4d39db553680849ed6e2d02a` |
| Flatpak receipt | `86b15ce8456c415ec9ce179b4798575a55acef9116d062942a43b02a29655ebd` |
| Flatpak | `7b62c54ccea099f4ad49da845bb574e05df45c52cdb4502ed4d5b1e89400b4d9` |
| OSTree commit | `07c19bfdd5742ad16f528ab7ac3e83a8997e3cb76aaa2ff3819c83d655152d51` |
| Independent report | `2f38165c6c00310ab0dec9f1862cb2424fd562729a0421e18faa95908f7d89ab` |
| Repeat comparison | `7a4c3f11e8dd08d910388348605ae581dffc37d7fe905c1b0f575c9c03bad275` |
| Relink report | `57b5bbd7431ec0c5f8f8390b8a7ab74b84dea17e53c6083260c401a835d416fd` |
| Import comparison | `742d5492d6eea7c863aa52587a75b8ca8ebd67fac3e95467c8588f73518cd11f` |

## Experimental Linux ARM64 at 55eead68

The private build used QEMU user mode 11.1.4 and the original project
pack. The source and cache checks passed. Both imports identified the
same aarch64 application and OSTree commit. The independent reader
verified all sixteen files and the five fonts. This completes the
experimental ARM64 build requirement. No native ARM64 runtime test
was performed.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `cced7eaf5c89b518558de1c60326f4d983d0af12ffe7564e5fbd43f37e9dee97` |
| Flatpak receipt | `897b362a23cddd208ca21ce16a455be905d529d97e81b2a8051888eb9aa8fcb0` |
| Flatpak | `df29780c2cc6b4d005a320b5e316bb5a988cd0d80a472175376d60b93be447b0` |
| OSTree commit | `b774095b437974870f1dfac55a888b2717ee3fa598feddd25ee6d914fe6e6db6` |
| Strict report | `d9f0549894272f9686636413bd58f312f7488a669acbe66981303a1dc2f2c0fd` |
| Verification manifest | `010c70e73f6f062507f3f343d231d5ad05e3cc444447c1f151cac985cb0c3bc8` |

## Four package comparisons at 55eead68

The local comparison checked 486 common inputs, 2,016 files and
2,768 source ranges. A second run reproduced the package and
source reports. The table counts a shared component once per
target. The separate source review tracks 269 distinct Cargo
name and version pairs with open decisions across those targets.
The [Windows comparison](#windows-notice-comparison-at-55eead68)
records each original MSI separately.

| Target | Original texts | Cargo packages | SPDX packages | Relationships | Open package conclusions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 1,937 | 343 | 457 | 503 | 271 |
| Linux ARM64 | 1,934 | 342 | 456 | 501 | 270 |
| Windows x64 | 1,646 | 258 | 309 | 361 | 234 |
| Windows ARM64 | 1,642 | 257 | 306 | 360 | 231 |

The technical reports preserve open licensing decisions. Their SHA-256
values are `4ce14b57f7a36312f75d901c21ddfc06c82630bf9ef006598cd53632f4050dd2`
for the combined comparison and
`387243af96f523bd7657851face9af645a5c96d90aea69afa5859aa65cd02fb7`
for the source comparison.

### Windows program ranges at 55eead68

The private comparison used the 0.2.2930 portable files, cabinets,
four link maps and their input archives. A second run reproduced all
twelve reports and the summary. All 84 ranges retained the titles,
lengths and bytes in the [0.2.2862 review](msi-rust-programs-239ac522.md).
Use the new one-based inclusive offsets for this pair.

| Target and file | Target libraries | With direct Rust code | Ranges moved since 239ac522 |
| --- | ---: | ---: | ---: |
| x64 editor | 127 | 74 | 19 of 19 |
| x64 worker | 128 | 66 | 5 of 23 |
| Experimental ARM64 editor | 127 | 72 | 19 of 19 |
| Experimental ARM64 worker | 130 | 64 | 19 of 23 |

The 12 changed x64 and 20 ARM64 ring objects retained all 257 and
232 non-debug sections respectively. The six SQLite sections in each
worker moved by 88,368 bytes on x64 and 115,160 bytes on ARM64.
Neither worker matched a complete table in the 78-table decoder
comparison. The earlier x64 match at offset 21,938 was absent.

The summary SHA-256 is
`2ac66bdf3a179d17f31c5127f41fa911130ab28fd10a9d474bb5a95cf32f42be`.
The manifest SHA-256 is
`2e8a8d871de8befe1af75471d03bbc8bf734ee2be8bf12163576cdeba476792d`.
These comparisons leave the 0.2.2930 file conclusions open.

### Offline index at 55eead68

The private index reader checked 160 inputs, 110 native compiler
files and 148 exported files. All 20 negative controls passed.
The four inventories contain 7,159 original texts, 1,528 SPDX package
records and 1,725 relationships. Of those package records, 1,006 still
have `NOASSERTION` as their license conclusion. The index includes
the technical MSI reports for this product. It grants no distribution
approval.

The first local preflight stopped before writing the index. The
private runner then required 9 GiB of available host memory instead
of 10 GiB. VM reserves and performance thresholds were unchanged.
The reader reproduced all four expected digests. The separate Linux
x64 archive passed its initial archive and extraction checks.

| Private result | SHA-256 |
| --- | --- |
| Export manifest | `e019bdae103168318b826f932ba63c197fcae21658a78a0a3a2ce391c220dc84` |
| Package index | `a674acd2fcdd9fa659f945430daf5abfc237e82df64d0c7bbd1e6b91350e01ee` |
| Source index | `7435b539149d833d7177e4e5f7afcdc729cf2b042f3c3b5f75a2fb920adbbc70` |
| Windows inputs | `3c94fe2c4d844aecef7ebcaf019b83515572fca5cb32ea36ca19bbba62486738` |
| Linux x64 source TAR | `6c9d07f0cc5e052feee6a799066a834e27e3a8d2a12c79e5f988456a865446f7` |

The [offline rebuild](../../tools/rust-qa/prototype/offline/rebuild.py)
started with an empty Cargo target directory. All eight portable
members matched. Direct byte comparisons of the portable TAR and
Flatpak against the [original outputs](#linux-x64-at-55eead68) passed.
The [example edit](../../tools/rust-qa/prototype/offline/relink.py)
in Plasma's `blur.xml` reached the relinked editor and was absent
from the original. The report lists 290 compiler units. The worker
was unchanged. The Job Notebook relink above used a separate checkout.

| Private result | SHA-256 |
| --- | --- |
| Standalone rebuild | `861550d77da19aabdf794ef076655a8ff2c382f0eb1e163a8b3b8dae1a249760` |
| Standalone editor relink | `368a669040f5ff149d4f2b3a02dd2ad624390ae0a3d7316d1f1099b0d0e2c34e` |

## Linux x64 at 239ac522

Two private offline builds on December 26 used separate one-commit
checkouts of `239ac522b75e520faef213caf4c8eb60f67006d4` from the same
[project pack](../../tools/rust-qa/prototype/offline/candidate-project.md)
and 486 verified source inputs. The reconstructed pack matched the
original. Both runs produced identical portable archives, Flatpaks and
audit reports. All 12 comparison entries and 15 combined profile outputs
matched byte for byte. Both groups include the inventory. All 20 native
test manifest entries passed verification, including the extracted
editor, worker and compiler record.

The separate Plasma XML edit reached the relinked editor and Job
Notebook with 290 and 286 matching compiler units respectively. Neither
modified image ran. A separate check against `windows-rs` at `db06b51c`
matched both MSVC import libraries and both license files. Only the
supplemental summary gained the `microsoftImports` record. Keep these
comparisons separate from the installed GNOME tests, which use the
original binaries.

The [independent Flatpak reader](../../tools/rust-qa/prototype/flatpak/inventory.md#run-on-linux)
imported each local bundle into a fresh OSTree repository. Both
imports had empty diagnostic logs. The 16 files, including exported
copies, matched the portable bytes and Git sources. The notice
comparison checked 1,937 originals, 343 Cargo packages, 457 SPDX
packages and five font references per build. Both inventory reports
had SHA-256 `11cd5875e26935e1a64e3402e1c355b2d8dacacd7dff541a0b35db24c825d42f`.
All 16 reader tests passed with the separate `dab7a4d5` archive
controls. Neither import launched an application.

| Private input or output | SHA-256 |
| --- | --- |
| Project pack | `add62f5e41fe995ff20b44c7e1e8a8ddc0b07a09cdfd001298da1b197a8072dc` |
| Source TAR | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Native test manifest | `296db1aace4d4b5e160f5c255b7a689cc7ec9ab2edd3db9e0e45093e2384c0af` |
| Portable TAR | `4568d3db1499fa158cc40fa754a79b794909a539683853a0215f12acd31eeab7` |
| Editor | `10afbfd3031a8b9d2ded6992a765ce20f287a6bb047622f783bebd690da7181c` |
| Worker | `4419754fb84da0a57df5c51d480bb0e993c600040a8c773e052da315a49fa5d4` |
| Flatpak | `217532269f1acd85da573096998321f55778cedea2c7c99e479ca17eb2757eea` |
| Flatpak receipt | `4c0d17fd05ff5f035cebbda1bffbf0889cd31955a4ae0f5516ccb46751562380` |
| OSTree commit | `b0b0ac23d62b9c16768345584766b5e80b8da477a36c998a8c0b09b9487f8f4c` |
| Build audit | `ccf5c25e28804420478f1d419c05562680fab12fe9cc8f9d8b603d6c3380f4a0` |
| Offline comparison | `c43b6356bb876c6efbfc90a57972900d5f693b8deace356615cbce5d4e6c2c3d` |
| Relink report | `aad1961a9e581f03af5df020dbd8c913f7d14bbf859aec9388460fd63c36e8c5` |
| Supplemental import check | `c46d9d22322b96a897facdcb925ba6257e6640f55d58ed0ad0aa9fcdcd2e48af` |

## Standalone Linux kit and input index at 239ac522

The private index and a second read matched 160 source and package
inputs and 110 Linux compiler inputs. Both reproduced the
[four portable inventories](#four-package-comparisons-at-239ac522)
and rejected 20 altered controls. The 148 exported files include
the source index and a Windows input record. The latter binds the
2,862 first-parent revisions, both targets, compiler archives, cross
tools, writer lock and three 43-crate caches. Keep these files and
the original notices and compiler receipts alongside the Windows kit.
The index contains hashes. It cannot replace those inputs.

The [Linux kit builder](../../tools/rust-qa/prototype/offline/kit.py)
assembled an independent x64 archive with 603 indexed files and
`kit.json`. All 604 entries matched on extraction. An offline rebuild
with a fresh Cargo target reproduced the eight portable members,
complete TAR, Flatpak and worker inputs. The example Plasma XML change
reached the relinked editor. The original editor lacked the marker
and the worker hash stayed unchanged. The final replay checked the
archive, extracted files, rebuild and relink again. No edited image ran.
The [external recipient trial](../project.md#external-recipient-test)
remains waived.

| Private result | SHA-256 |
| --- | --- |
| Index verification manifest | `f7e89f1b579f6a12303ae2e739b3deaaf1328aebb86fa34cacf2fa382d298220` |
| Package index | `bfdc6ee5bf5d90388feba1994a0399fe5053525e2b3098655b33ecfd4a1e7704` |
| Source index | `af0946954ccf917af4e44e4a23619fabf77a6b7e4ac1f397a3ce575bbcb67f57` |
| Windows inputs | `37bca43b2101fbc8145fbca179b208a1ed3e624b3d09732fdd2f3de26fa26e8d` |
| Linux x64 kit TAR | `9c6f405f55504b33653dd9271d7ebf999dd58353a0e32ab5d3b5e672d108c8ef` |
| Kit manifest | `3403e8073d355d4b36c528f8a13857b2f3d029be02c81b66de683f89b176a7e9` |
| Rebuild report | `851d3cade1c0a41be5ad3b4f5eb71c4dc57158a82e25ab8cb92fd657741240e3` |
| Relink report | `748df0488ebe9eed8be533144caefaba2361fa819c4e2900fa1015b81bea7adc` |

## Experimental Linux ARM64 at 239ac522

The private December 26 build used the same project pack and source
TAR as Linux x64. Rust 1.100.0 ran under QEMU user mode 11.1.4.
The build reused 3,860 verified cache entries and recompiled the
project crates. The original cache and all copied entries remained
unchanged.

The older Ubuntu importer repeated three GLib and OSTree diagnostics.
The separate readback, bundle audit and strict Debian ARM64 import
with Flatpak 1.16.6 agreed on the files and OSTree commit. All three
diagnostic logs were empty. This meets the experimental package
build requirement. No native ARM64 runtime test was performed.

| Private output | SHA-256 |
| --- | --- |
| Portable TAR | `a089beeaf17d2126158376ec994570e376acbdf1bbcf33d554bf7959aadf10b5` |
| Flatpak | `0f5390bcd8544d80ed488b8ca4f0f230d5f1db1df6521420b520d88f1428d4e4` |
| Flatpak receipt | `368724cdb323399dd55e61f82f7c38f88d62bae0a9db430c8dbe9b4464699df4` |
| OSTree commit | `888fac5506952978be14a213edd381f75aa43e38aa1eabe121574aee1ea5ee43` |
| Strict readback | `d5cbeebd095e2678dc8d06bba7ec812fd5953c689d9c39a5abb84047fd109745` |
| Verification manifest | `029527ed57594c52d5e365d1a14630ab60ef30be353d3c09963efcd2ef20bb88` |

## Four package comparisons at 239ac522

The four private packages share 486 source inputs. The comparison
matched 7,159 original texts with the [earlier selection](local-1e7ddbf0.md#four-portable-notice-inventories)
and checked each generated notice, manifest and SPDX document separately.
Both Windows results matched the Windows-only review of this revision.

The four original portable SPDX documents contain 1,528 package records
and 1,725 relationships. The 1,006 instances of `licenseConcluded` set
to `NOASSERTION` count packages separately on each target. These
documents have no SPDX file records. The installer file decisions
are separate.

| Target | Cargo | Runtime references | Executables | Portable package | mingw-w64 | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 264 | 4 | 2 | 1 | 0 | 271 |
| Linux ARM64 | 263 | 4 | 2 | 1 | 0 | 270 |
| Windows x64 | 193 | 37 | 2 | 1 | 1 | 234 |
| Windows ARM64 | 192 | 35 | 2 | 1 | 1 | 231 |

The 912 Cargo entries represent 269 distinct name and version pairs.
Their source worksheet covers 2,016 files and 2,768 ranges. The
[historical source check](cargo-license-decisions.md#offline-replay)
reproduced the 177-record report. The [combined review](cargo-notice-review-07e3a7ef.md#offline-replay)
with `--review-17` reproduced the 261-record summary. The
[regular comparison](cargo-regular-2.md#reproduce-the-review) used
the current inventory and source TAR. All three report hashes matched
the [recorded results](local-1e7ddbf0.md#cargo-source-decisions-and-historical-inputs).

Against the `07e3a7ef` worksheet, 258 of the 269 source records
matched in full, accounting for 874 Cargo entries. The other eleven
use modified sources. The changes to libc and quick-xml account for
six entries, the eight regular selections for 28 and libm for four.
Both zbus-lockstep crates were absent. This comparison preserves the
original SPDX documents and makes no new license decisions or
distribution approvals.

| Private report | SHA-256 |
| --- | --- |
| Combined comparison | `bb763ca5d499550559d5a64e6288ec397f7a499eaa363654ef7c6fb2a65b48b6` |
| Source comparison | `74bdeea60c184dcbc4079e130dc65a844b9d4152a9b0744a85bae4f9fd7781b4` |

### Independent SPDX and compiler replay

The private replay compared all eight editor and worker compiler
records with the archived [Cargo inventory](../../tools/rust-qa/prototype/offline/cargo-inventory.md)
at `1e7ddbf0`. It covered 1,580 compilation units and 1,200 Cargo
packages counted once per target. The two Linux targets account for
343 and 342 packages and the two Windows targets for 258 and 257
(x64 first). No unit selected the inspection feature. Each editor
included eframe and each worker excluded it.

The original policy results covered licenses, bans and sources.
The comparison retained all 39 warnings for 14 names and checked
216 immediate parents with 220 requirements against the archived
metadata. This was a replay. Advisory coverage remains separate.

The four original portable SPDX documents, both original installer
documents extracted from their companions and both separate supplements
passed the pinned SPDX 2.3.1 schema with format checking and the
spdx-tools 0.8.3 document validator. The eight validations returned
zero messages. File-level conclusions and distribution remain open.
Two executions produced the same private report, SHA-256
`ae2d195d95a3737901236294ffbbe74aac33de2c2493298a923caa8b2394856f`.

### Cargo records by program at 239ac522

The private comparison joined every Cargo package with
`licenseConcluded=NOASSERTION` to its notice manifest and the
corresponding compiler records. It checked the set of compilation
targets for each package in each program, including host tools.
Each row counts a name and version once per destination. A compiler
record alone cannot establish that the linker retained the code.

| Target | Editor only | Worker only | Both | Total | Of which reconstructed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 148 | 78 | 38 | 264 | 16 |
| Linux ARM64 | 148 | 77 | 38 | 263 | 16 |
| Windows x64 | 79 | 88 | 26 | 193 | 11 |
| Windows ARM64 | 78 | 87 | 27 | 192 | 11 |

Across all targets 856 entries used the original crate checksum
directly. The remaining 56 used the verified reconstruction in
`sourceInfo`. Of those, 38 had the separate archive projections
described [above](#four-package-comparisons-at-239ac522).
The other 18 cover egui, epaint, hyper-util and unicode-bidi on
all four targets and accesskit_unix on Linux. For these five crates,
the original archive identity alone misses the recorded changes.

For 260 distinct keys the upstream digest matched a record in the
[historical worksheet](cargo-notice-review-07e3a7ef.md). The reader
also matched the [eight regular decisions](cargo-regular-2.md) to
the upstream, modified archive and compiler tree digests. It kept the
[libm change](source-kit-trial.md) separate. The original SPDX
documents and source decisions remain unchanged. The 94 other
open package entries are outside this Cargo comparison.

Two reads produced SHA-256
`2a87b0635ecc33c62f84b9e95580eca1364c68f72dc8bf5c126b99f3f17586e6`.

### Linux x64 native objects at 239ac522

For both the worker and editor, all 26 nonempty, file-backed allocated
ELF sections matched the corresponding unstripped build by address,
size, name and digest. The [native comparison](../../tools/rust-qa/prototype/offline/native-provenance.md)
checked the selected sources, generator references and packaged
excerpts. The private replay matched object sections to these
particular executable bytes using the recorded relocation rules.

| Input | Matched text | Additional evidence |
| --- | ---: | --- |
| SQLite | 1,891 sections, 1,621,295 bytes | 169 source ranges and 161 distinct excerpt files |
| ring | 90 sections, 259,456 bytes | 26 of 29 core objects, 45 source ranges and 31 distinct excerpts |
| Plasma | 32 matches at 26 distinct locations | Ten blur locations and the two existing relink records |

No separate linker map was available. Repeated identical symbols
cannot identify a unique archive member. The comparison does not
establish that every other object was discarded. Five license files
matched in the OSTree commit recorded as the signed update's successor.
This replay read the commit directly. Keep live installation and
distribution review separate.

The archived comparison and ten negative controls reproduced
`b7b3085128015b3f3f03a74009c228a6ff27cea5a14336a1a9faf5a401042431`
and `e620c1bbde72fd7130a84b150706f2c55dc6f7e93f87dba70ef290c8e0bb1109`
respectively. Retain the original release directories, source inputs,
OSTree repository and relink results with the private replay.

## Experimental Linux ARM64 at ac066754

The private build completed on December 26. The older Ubuntu
Flatpak importer printed three GLib and OSTree diagnostics. The
separate Debian 13.8 readback under QEMU user mode verified the
bundle and the selected OSTree commit. The strict comparison and
the recorded checksums passed. This covers the experimental build.
No native ARM64 runtime result is claimed.

| Private input or output | SHA-256 |
| --- | --- |
| Portable TAR | `f152d7785bcafad04dce05234052fb4049b669f5fb6b29a8dd9a850613ababa8` |
| Flatpak | `0a3dc257801da0cb5bbb00f482dad0419fc7ff3920ee1fdd40c6b0e299b6e81e` |
| Flatpak receipt | `78057815287a5044b9f84d36a8d281ca4471145644b161f43b3b9d990c6aba9e` |
| OSTree commit | `625455eda4a7d5c9ca3bf8000266bfdf526691d38bb6b8d8096fe4a51c975521` |
| Strict readback | `c4de33b2c8333a9492a12246abe95f431f3b3a974f025d9bd5ee286acf888e1b` |

The four private packages share 486 source inputs. The combined
report (`8206c206dcb15195fdad465bc22439dfee16d07d18b812196f03f8659c26487e`)
compared 2,016 files and 2,768 ranges. The source comparison
(`183b34dd9f3e8417da9b8ed5b2b9a15987cf6e0c7b59b54dd5cdb4ff21cf4170`)
covers 269 Cargo records. Both are technical comparisons. Keep them
with the [excluded installers](acceptance.md#windows-installer-advertising-at-ac066754).

## Linux x64 at ac066754

The private first build used the same product tree as the Windows
packages. All 20 files in the native test manifest matched. The
extracted portable editor and worker matched the compiler outputs.
Track offline reconstruction and installed GNOME checks separately.

| Private input or output | SHA-256 |
| --- | --- |
| Native test manifest | `ecceec11e688cdf93277c2a403731af093bfd334df95152618597a6216e94395` |
| Portable TAR | `fb205e94d7bc04171e631e81063ca2463888aea03687283d865cb475efee4843` |
| Editor | `2cd0cf9d2488902273784e9ca67526c5ef9e29bd2e58c15daae12200f22477ff` |
| Worker | `7c6d6c562333330e75dcf9d87caaf2c9cd27e5874a85acbb89f60fc16fcd6b85` |
| Flatpak | `e96257ae46d504c94e4149d6ef8d269e77747ae067428a36822708693f726984` |
| Flatpak receipt | `fee214898c605b1cc585ffdeac2b43c6c7d04e39aea138adb94a859c77ea2c2b` |

## New Windows builds

Use the [Linux Rust installer driver](../../tools/rust-qa/prototype/msi/linux/README.md)
for both targets. Keep the exact project, portable archive, helper
inputs, installer, companion and matching receipts together privately.
The WiX recipes below apply to their historical packages only.

### Guide correction for 239ac522

All four portable guides at `239ac522` direct readers to obtain
modified WiX sources. Disregard that sentence for these packages.
Keep this correction beside the original guides and retain their
digests. The two relative report links in the same guides refer to
[Linux uploads](local-44fb4fa4.md#edits-after-a-successful-upload)
and [Windows power loss](local-d20952e9.md#windows-power-loss).
The [updated guide](prototype.md#find-the-matching-build-inputs)
applies to future builds.

For either Windows target, start with the full history through
`239ac522b75e520faef213caf4c8eb60f67006d4`. Run the matching
[Linux build script](../../tools/rust-qa/prototype/msi/linux/build.sh)
with the [four offline inputs](../../tools/rust-qa/prototype/msi/linux/README.md#build-from-cached-inputs).
Select `x64` or `arm64` and a separate empty destination for each.
The script uses LLVM-MinGW and the locked Rust MSI and CAB writer.
The [x64 replay](acceptance.md#windows-x64-offline-build-at-239ac522)
also required the original compiler receipts and notices for a byte
comparison. Retain those separately from newly generated records.

### Windows x64 at 239ac522

The private 0.2.2862 build selected the full history at
`239ac522b75e520faef213caf4c8eb60f67006d4`. Its two portable archives
matched. The two MSI writes and companion comparisons passed. Readback
matched the corrected sequence digest
`14e589576b1123b9556829d5640951a38d7d262c731fa546c826f37a3088132f`.
All eleven writer source files and thirteen selected notice entries
matched. The [native observer](../../tools/rust-qa/windows-local/desktop-connection/prototype_msi_installed_2862.ps1)
uses the original 0.2.2858 predecessor for upgrade testing. Keep
the advertisement check separate from file and registry observations.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `94f63bcc3bc5864d9ec65c0ff467477224023ec5e85a78f5057a50311abfd92d` |
| Portable receipt | `83648c4ae27e27c8551fc8d6af5a7a55b1cca8d5ab543e449142b04088b15772` |
| Source kit | `56a96a30d03c2569f8b48e85bc80b5850a2576339537dea39e26668f939657a1` |
| MSI | `34c296b611f10e4cd5551d2b04776bc1ab99b871397ab57d5f800da540f0e41a` |
| Build receipt | `8703c7011f303ea87e539825cd8141225061d9046fd9efb5c875c847874e4460` |
| Companion | `8f0bb1922b14799bf941fa95f30d33de414ae7f88718197a132a5d60bd358d97` |

### Experimental Windows ARM64 at 239ac522

Both portable assemblies and both writes of the 0.2.2862 MSI
matched. The [independent database check](acceptance.md#corrected-databases-at-239ac522)
covers this installer and the corresponding x64 package. This
completes the experimental Windows build requirement.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `43c72ff319a38f6cffbfaeb206a8fe86cd87b44f6218af79181bf49069929ec9` |
| MSI | `d514b9e4c4efd23ced36c5aea0610cd405bda8951d3abe39eea246072bd8ead9` |
| Build receipt | `85873db7963f536bbb5a8c6c31001800c6d4b905bc611caa4fc0c6dff07bc5c4` |
| Companion | `b5da0f9e6d691186bf203e63d5e8f43fc146f53e5562dad3a04a4735b9ce8448` |

### WPF rollback inputs at 239ac522

The [private 3.0.5 rehearsal](../../tools/rust-qa/windows-local/desktop-connection/README.md#rehearse-wpf-rollback-with-the-linux-built-rust-installer)
uses the original 0.2.2862 cabinet and guard. Two writes matched
and readback checked all 20 tables and 104 columns. The example
rejected the previous 0.2.2858 MSI. Its new package code is
`{2B7A7A32-BCFC-5D80-88B6-B397D16DE8E2}`. The unsigned client passed
independent relinking with 168 compiler units and 55 archive inputs.
Keep this trial separate from the candidate and the original WPF MSI.
The first media preparation at `74a75ead` stopped before boot because
its file-list digest still selected the predecessor. Check both the
new digest and the distinct package code before staging the test.

| Private input | SHA-256 |
| --- | --- |
| Test MSI | `4f88479eaf0d88cd652d000a86f8ba78310c1594e6e65969ae698d1ec4f5d4ac` |
| Readback | `1907f7f218fed4791548fde354402aef59232cc9b29f73e9fcb28d759fa7382d` |
| Client | `7349bd3ed1c8b0f45a0ff1efcb71af1eb33de4269958a4b8c479472fe4a4c03b` |
| Client receipt | `aae0f4c7cc9cc3b6372b4be5f5d6c2a599f1bd6dc668a8542f1539454b013c51` |

### Windows x64 at ac066754

The private 0.2.2858 build at `ac0667543ffecd3ceb5971f502a05d8485c44f62`
used the full Git history, local source archives and Linux toolchain.
The portable ZIPs matched. Two MSI writes, both companions and a separate
offline readback matched. Both generations passed comparisons of the
eleven writer source hashes and thirteen selected notice entries. The
17 installer SPDX file records still leave the editor, worker and
notice archive without final file-level conclusions. Native installation
and an independent rebuild remain separate checks.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `ae2c75828759421bbcbe401d485daf74690581d3fe7ac0c979b0eee0aaa5e946` |
| Portable receipt | `1bd3a0de7d2fb6cff7d0b97f41502da3767fe3bb9889c03ce13de5fe3f88d4d1` |
| Source kit | `dfa25d8d2ed6744c0386c75461ed4d1421f8f79cf325d67ae154b1c638461903` |
| MSI | `6a341ead5074c11cbaaa32a33a6f62753d67e46087c57567813ea312188e28d2` |
| Build receipt | `0bb4510968dc1d000f93ccdfa297469503dd6b60a9bb947106d92daa918f009c` |
| Companion | `933655228461fe5187b99eecfb0a9603eb1cfea7c16b09daf97e887116890e5f` |

### WPF rollback inputs at ac066754

These are private [migration test inputs](../../tools/rust-qa/windows-local/desktop-connection/README.md#rehearse-wpf-rollback-with-the-linux-built-rust-installer).
The [client](../../tools/rust-qa/prototype/msi/wpf/README.md) relinked
identically on Linux. Its review covered 168 Cargo units, 55 linker
inputs and 36 mapped native contributions. The two private MSI builds
matched. The [reader](../../tools/rust-qa/prototype/msi/wpf_trial.py)
checked the expected changes across 20 tables, the summary and all 104
columns. The cabinet and process guard matched the original 0.2.2858
MSI. Keep this 3.0.5 rehearsal separate from the candidate and the
shipping release.

| Test input | SHA-256 |
| --- | --- |
| Unbound upgrade client | `1222788358c9124f1ccf395a1c92e17737d7dbca540d133ca53ed3b551429b7c` |
| Client compiler record | `4799c7a8397d46fdc6de433a053ee472090cbd544b51c3db3655ce20a0043cb3` |
| Trial MSI | `101cb22800572e9488fdb0797ce85f890166fea73bffffe99da43c0032067746` |
| Readback report | `88197482307511d82b7e50753f85761ae62114ff2b56fc2702dd8c45028cf0c2` |

### Experimental Windows ARM64 at ac066754

The same commit produced two identical ARM64 portable ZIPs and two
identical ARM64 MSIs. The separate Linux observer read 104 columns,
the guard and twelve installed files. No ARM64 runtime was exercised.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `23cfc9e7720b53d5c4669558bfe3d3caeb78fce0c8412278483895b1c4889967` |
| MSI | `d5204b1f446b937d924dd74b4f3df52c2d06b4c2ae01e0dc33541db1c30e95a2` |
| Build receipt | `4633f35c8514935af4adfb021ce4f31871a9ef3b8eac2593629b618f59880b5e` |
| Companion | `7a1c182e96eba7b4b273650a5aedad08e10280c1902fff0bbe8d536aafb957c9` |

### Windows comparisons at ac066754

The [installed file comparison](msi-rust-ac066754.md) records the
remaining decisions for both programs and installers. A [supplemental
review](msi-rust-notices-ac066754.md) covers the original notice archives.
The [advertising sequence defect](acceptance.md#windows-installer-advertising-at-ac066754)
excludes this pair from candidate selection.

The x64 kit has 500 entries including its manifest, 14 projected
archives and the original portable receipt. Both compiler ZIP digests
and the package digest matched. An independent comparison across both
architectures matched 1,646 and 1,642 notice files respectively with
their earlier counterparts. The link comparison covered 726 inputs,
161,290 archive entries and 180 native COFF objects. It required the
complete member path to distinguish ARM64 and ARM64EC. All 15 altered
controls failed as intended. The private comparison and source report
hashes are `a56a06a802ffe2e3ad5449b94639d7ed7b7eb5f7fb077ada5c2dd79686d20c2f`
and `816da9a7f9cd4a4cbbd5dadc7f18a138279c2f7536f49f66f2284b02d2341086`.
Keep the file and package license conclusions open. Earlier decisions
refer to different editor sources.

### First Rust writer predecessor

The offline x64 build at `9d5307ff30c069ddf5ecfc61812fec6d7e9ad2ba`
used the Linux driver and full first-parent count 2857. Both portable
assemblies matched. Two MSI writes, both companion generations and the
separate offline readback passed. The reader compared the eleven portable
files, event DLL and embedded guard. Use 0.2.2857 only as a predecessor
to the equal-version protection in `ac066754`.

| Private input | SHA-256 |
| --- | --- |
| Portable ZIP | `3a43ed24673a87663698c1fa30b4afa2e6482a8fa9dbb6425616aa54427feaee` |
| Source kit | `ccd702ac6e35fec446bbea7e6c7f5098ed2029c9a183f1419b4e1c2e809977bd` |
| MSI | `243baf1b88b19f62c4bc3a64bc6bf971f6f6e2fb2e003173ccbbabfde351e645` |
| Build receipt | `2a3cbfb2c0aea6718d96a5df578e37f2d743f4a497be86453b6b4559f1479d17` |
| Companion | `9f722ad779af3e8b0d325a572399d252de76a1a28200ba16f74d33911965de4e` |

## Local Windows x64 package at da922da4

The [portable ZIP and source kit](local-da922da4.md) passed their
checks. The ordinary pair passed all eleven Windows limits. No MSI
or distribution approval is recorded for this revision.

## Local Windows x64 package at fb94533f

The [x64 ZIP and source kit](local-fb94533f.md) matched the private build
records. The ordinary editor exceeded the idle Open limit. Exclude
this package. The separate device diagnostic is for private QA only.

## Local Windows x64 package at 1d31288e

The [portable ZIP and source kit](local-1d31288e.md) passed readback.
Exclude this build after the [scan Close failure](local-1d31288e.md#windows-resource-comparison).

## Local packages at 1e7ddbf0

Exclude these packages after [two Windows timing failures](local-1e7ddbf0.md#windows-resource-comparison).

The [local source check](local-1e7ddbf0.md#sources-and-automated-checks)
covers a private Git copy. Check the [Linux worker](local-1e7ddbf0.md#linux-x64-worker)
against its own compiler receipt and TAR. Keep the two [earlier failures](local-089b679d.md#two-linux-data-consistency-failures)
with the original package. The [Linux x64](local-1e7ddbf0.md#linux-x64-package)
and [ARM64](local-1e7ddbf0.md#experimental-linux-arm64-package)
Flatpaks passed readback. The [Windows ZIPs](local-1e7ddbf0.md#windows-portable-packages)
passed the [installer preflight](local-1e7ddbf0.md#installer-preparation)
at `0.2.2827`. Both MSI packages remain outstanding. Both ARM64
targets are experimental.

## Local packages at 089b679d

Exclude these packages after [two Linux data consistency failures](local-089b679d.md#two-linux-data-consistency-failures).
Repeat the package checks on the corrected sources.

Match the [project and inputs](local-089b679d.md#sources-and-automated-checks)
before checking the [Windows portable outputs](local-089b679d.md#windows-portable-packages).
The [x64 ZIP](local-089b679d.md#offline-windows-x64-reconstruction)
matched its offline reconstruction. Match the [Linux package](local-089b679d.md#linux-x64-package)
to its [portable worker](local-089b679d.md#linux-x64-portable-worker)
before starting the [login checks](local-089b679d.md#fedora-login-inputs).
Check the [Linux x64 relink](local-089b679d.md#offline-linux-x64-reconstruction)
and [experimental ARM64 Flatpak](local-089b679d.md#experimental-linux-arm64-package)
separately. Match the [diagnostic editor](local-089b679d.md#windows-desktop-inputs)
to its own receipt. Keep the compiler records separate from native MSI builds.

## Local packages at 9019aa6c

Exclude the [portable builds](local-9019aa6c.md#source-and-portable-checks)
after [two interrupted startups](local-9019aa6c.md#interrupted-startup).
Keep the corrected debug run separate from package evidence.

## Local packages at 04b07ae3

Exclude `04b07ae3` after a [repeated upload following export](local-04b07ae3.md#return-to-net-and-early-exits).
Keep the [debug checks](local-04b07ae3.md#worker-changes-and-debug-checks)
separate from the next packaged worker.

Use the [Linux x64 hashes](local-04b07ae3.md#linux-x64-package),
[experimental Linux ARM64 hashes](local-04b07ae3.md#experimental-linux-arm64-package)
and [Windows portable records](local-04b07ae3.md#windows-portable-packages)
only for private QA. Both ARM64 targets are experimental.
[Linux x64](local-04b07ae3.md#offline-linux-x64-reconstruction)
and the [Windows x64 ZIP](local-04b07ae3.md#offline-windows-x64-reconstruction)
were rebuilt offline. Neither MSI has been built.

## Local packages at 45924d7e

Exclude this revision after the [repeated upload](local-45924d7e.md#restart-with-both-sqlite-files-missing).
Use its package results only for comparison.

The [Linux x64 TAR and Flatpak](local-45924d7e.md#linux-shutdown),
[experimental Linux ARM64 packages](local-45924d7e.md#experimental-linux-arm64-package)
and both [Windows ZIPs](local-45924d7e.md#windows-portable-packages)
are private test packages. Both [Linux x64](local-45924d7e.md#linux-x64-reconstruction)
and the [Windows x64 ZIP](local-45924d7e.md#offline-windows-x64-reconstruction)
were rebuilt offline. Neither MSI was built. Keep the installer
preflight and older NTFS results separate.

## Local packages at bd979833

Exclude [this revision](local-bd979833.md#ordinary-linux-shutdown).
The [Windows portable archives](local-bd979833.md#windows-archives-and-installer-inputs)
and [Linux x64](local-bd979833.md#linux-x64-package) and
[experimental ARM64](local-bd979833.md#experimental-linux-arm64-package) builds are private
controls. Neither MSI was built. Preserve the [separate rebuilds](local-bd979833.md#offline-rebuilds)
with their original packages.

## Local packages at f685f996

Exclude this revision after the [SQLite file replacement failures](local-f685f996.md#replacement-during-shutdown-or-settings-restart).

The [local checks](local-f685f996.md) use revision
`f685f996f37dac4c818e0c3bd62e5eeeccef16cd`. Both ARM64 targets
are experimental. Keep the packages private. The Flatpak commits
are `c4a4f3b21c39db12c64bfce920f77e55be8b12f154caded93f74e1691e6fe75e`
on x64 and `aa10ab37ba25d6e59864528967e586ae2afe61a9f965f6233fe8d4dc41d6363a`
on ARM64.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 ZIP | `3d39f97cbb36924881d11b6aae93a9a288579bc8c287d45d73504be7d80beebd` |
| Windows ARM64 ZIP | `bf3b8b7513814c66062d2dddc683d562ef57e523aa6ffb7e7d894e6d8c053604` |
| Linux x64 archive | `51bea8ce8a47a3a7f395519265cabefca9dfbbdb3b7d242fa5469e4226d2f6be` |
| Linux x64 Flatpak | `2aafedac3b63d640f5ceb5b21103156665d2343df65f4afe7e1642d541b2a652` |
| Linux ARM64 archive | `11cddcffa5670dbf8fa8cd1fad931bb1195213b3b132f22fad1b6804fddd8b3c` |
| Linux ARM64 Flatpak | `e29a74c6277e224d4713624c306ef1d42f1341b7159613db38df71aaa17e4d5a` |

## Local packages at 2953deb7

Exclude these packages after the [Windows retry failure](local-2953deb7.md#windows-transfer-with-a-lost-response).

The [private builds](local-2953deb7.md#build-inputs) use revision
`2953deb7d2595ba06259705adc97449c282543d2`. The Linux x64 Flatpak
commit is `4031ec499406b74c4b517685421534884915d1aad8929683dc97f288ee5d5495`.
Keep ARM64 experimental. Distribution approval remains open.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 ZIP | `26d4e545666243752a334232c74ab7f32b93cdcb640d508c2f9a0fbe7f86c175` |
| Windows ARM64 ZIP | `f517a0b934bf534a1d9d533715c3b88818e62f883a373d166cfc6dde36ef0ec1` |
| Linux x64 archive | `00e4e976c5a76686ff290090906977d65e3659eb1326c71e3b41b65fae4d1e59` |
| Linux x64 Flatpak | `415c02e4aa53836ecde959805669360882a320a8c98084ffcb12f7bf6a411b78` |
| Linux ARM64 archive | `09a44798eb1c0c8723bfaa1623bedd5d2c343810a45b3b9c4b998f82cbc98ad8` |
| Linux ARM64 Flatpak | `fcc9404eb621a0f18cdec3dbb4393aa75145434b9ae67a55361de55588b21f0e` |

## Local packages at 43976a04

Exclude this set after the [Linux retry failure](local-43976a04.md#linux-transfer-with-a-lost-response).

The [private builds](local-43976a04.md#build-inputs) use revision
`43976a0479b5139ecf1fe094486fcd25fff20d47`. The two Windows ZIPs
matched their respective repeats. The team withdrew the [prepared MSI inputs](local-43976a04.md#windows-preparation)
after finding an outdated source digest. Keep the experimental ARM64 build
separate from native x64 execution. No public delivery is authorized.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 ZIP | `c0f1c241786b24a1ed1df83612cae6e5c2ff707b228aee1516398aa20e286c37` |
| Windows ARM64 ZIP | `b03b9f50538d7e25561b8767972b5a6ce5106514c839912e33bcd41ff40ffffc` |
| Linux x64 archive | `be285a5c57b1c84283553071e1a00ab90b240aec6c7a178b57a05011f207dad1` |
| Linux x64 Flatpak | `70e60bb15f75b7641d0a98d92ee799e6cd84f410cf7d5280efb5c7c86d918acb` |
| Linux ARM64 archive | `ba9bd78eeb3cee169876bb038b786d14f96c7744baa718c1c4787e7032cbe562` |
| Linux ARM64 Flatpak | `717b978bd117c566e1690037194f64e0cd3025da7c5b21250f284d43c9ee306e` |

## Local packages at d20952e9

The private manifest binds all eight files to four build records at
`d20952e97b6760df008c3c2ed99d5b7e6c6dc17d`. Its SHA-256 is
`f5622033e97063de6c8ecfcbb18eaf6a17b546cfde52dfcbb1cc1c93e2923c18`.
The [native Windows reader](local-d20952e9.md#native-windows-builds)
and [four-target comparison](local-d20952e9.md#four-target-notice-review)
checked the package inputs. Keep experimental builds, x64 runtime
acceptance and distribution approval separate.

| Private file | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2783 | `20dfc0e34a67adaf0d15e8ced6dc089cd1ae42602112edc8b1cf40796544ef6e` |
| Experimental Windows ARM64 MSI 0.2.2783 | `958e25178f2af10eaf51ae33c831292d2695d6d8e65048859dc5c9fe08513aac` |
| Windows x64 ZIP | `333ffb91e623265422d34946534995d482ff01358bcd032bce3f90df7fe72a07` |
| Experimental Windows ARM64 ZIP | `33d4dc69a5ddcb59c19a5ac929f19580b08ae69df64cfe916890e269a1ca2a6d` |
| Linux x64 Flatpak | `3228817dd30548796f8501ea25a132f435896e251a35c4f93232390fc08fdadb` |
| Experimental Linux ARM64 Flatpak | `955d3776d16dbe9243a3447c329cb9dd96a9e7d31d968e213498694915d4aeea` |
| Linux x64 TAR | `89f9e5b3a6cf82946f92437714905a40ad74a822b48c8b27e45b4e026eed1023` |
| Experimental Linux ARM64 TAR | `dbc29d723bcdb41398994f5771b53a727d0909423f86f968a1ff5f7c0f80ba4b` |

## Local packages at 44fb4fa4

The private build used `44fb4fa42b348de1486359c37bc80fbe2d0d8920`
for all four platforms. A separate readback compared all eight files
with their four build records. The private manifest has SHA-256
`338c6a75f3b2ec567a382f6ecfc88932074a5132fd60e7799950f3e277003181`.
The [notice review](local-44fb4fa4.md#four-target-notice-review),
native acceptance and recipient checks remain open.

| Private file | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2776 | `5f93663b5312092a2a9c3887f15e79622993c305abfa58c552a4ce97c2a03297` |
| Windows x64 portable ZIP | `c2061d4441b5baee22e7dd9db5de740e6cee529e69ed0a124e9f672bb660b6cd` |
| Linux x64 Flatpak | `05cae82b6d10a037db0f9c3e577fb2798100a53f689ee3998451c04b4640deee` |
| Linux x64 portable TAR | `c631f81621602931b876e3e94d4795c2869e1cfd7d50a6868985243e3359874b` |
| Experimental Windows ARM64 MSI 0.2.2776 | `45c62db4d565c2de58f9d2f3ffc776b3b93d8ffb2e00065c95fc5a26a7441e2a` |
| Experimental Windows ARM64 portable ZIP | `32fdbbcc37555e86a72a3a4667edfc66e7004d1048249a154fd06c2b912aa5a7` |
| Experimental Linux ARM64 Flatpak | `a44891fc36b17c895dd2d881114913a40b33271600c3d6c03fe3753ec6ab7160` |
| Experimental Linux ARM64 portable TAR | `90e762c411ca86e09c4b020c3d935614522784a997ce4bd4c8a37168b74a9a95` |

## Named imports at e2845a6c

Use the [local test instructions](candidate-e2845a6c.md) and
[22 original archive digests](candidate-e2845a6c.sha256) for
`e2845a6cfe4b4f342c2170cfa41317ab2933a243`. The [Linux run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778)
and [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759)
passed. Retain the [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456696/artifacts/17383157024)
and the [four predecessor inputs](#wix-database-at-6860e960) privately.
Use the archive list for the downloaded ZIPs. The table identifies the
files inside them. Both ARM64 targets are experimental.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17382778345) | `5e8649671de9553024eddd94b863b32f36c6787746be18af805ac26f9544cd72` |
| [Windows x64 MSI 0.2.2526](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17383916296) | `ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff` |
| [Windows ARM64 MSI 0.2.2526](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17382824138) | `f6532d5bd863ea691d76dabb5a9a4016f84edd46b1908a7b844e675213c16c7c` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778/artifacts/17382912534) | `3dbf1289448fd81513c9a674582526973a0a8cace5555c10b3078ecc4952dd08` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778/artifacts/17382583397) | `307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778/artifacts/17382578806) | `2334937cb761818184886a90bc56e020cbaeb326e087221bb03d0f52a680aec7` |

Both final MSIs matched the independent link job originals and repeated
bindings. Each cabinet reproduced its companion. The [new assessments](msi-decisions-e2845a6c.md)
retain both original SPDX documents. Respective SHA-256 values follow.
Check each outer ZIP, extract in a new private directory and verify
`sha256sum --strict --check SHA256SUMS` there. Keep all files private.

| Transfer or check | SHA-256 |
| --- | --- |
| `IFW-e2845a6c-private-qa.zip` | `30439a05c06c14941f9eb3b329af3eb25344e02a55a3e286b74d4d3b589c3983` |
| `IFW-e2845a6c-msi-decisions.zip` | `d061e31e801e996e17839865935b28979987acc88db36ae40a474496d6c92ee0` |
| `verified.json` | `b59d3d6fee8210a8ff173421a82721d8e1e2cfcd83e9d51ee0f69acb68df609c` |
| `independent.json` | `32570b4d2011473f21a0bbd12c343530295a922f949fe28251da3fbe0c6c8929` |
| `fonts.json` | `1dde2423d6a6422e3d1c7f2df7754cae521902586c36e6babef36161cdfb17c4` |
| `products.json` | `521e588ceaccda4aab86b8af38296a28057931493eed0917e70a497ea9ac9229` |
| `tree.json` | `c1c40e0d9fef1d302ec2de72d8e69f8314a1355624b444e6e94857443d0f066d` |
| `notices.json` | `cec2056ae84533b9b9a36b14b3d48f794fe2e9da67db29ab36e30536d8ad3cab` |
| `validation.json` | `bb8c5412adf1ad8325a3113d33e93df95661393be8501bd4a2e646e4184ba218` |
| `strings.json` | `057698d1c7bc3c64b5aa15f2bdd839a32ab39eff948efebd03a618f5747b76c5` |
| `worker-native.json` | `13424758d77016ebafe3c31a0e31e0309b7e4764ece763af1a968997c01cb416` |
| `worker-cargo-x64.json` | `607900e442286c25294906a1a3185af0027515f714dff2d625d77e8a8af5d886` |
| `worker-cargo-arm64.json` | `69914f0fa7c96bcebde999279ef8150190cf8a6f237c8fa397eac862dc68ff66` |
| `worker-headers.json` | `abb2983343ef13757f75c5be640c23115606da88329219ccb71c561c591ca442` |
| `review.json` | `76fd5b29e6e43870ea961a92f6e031aee1b988c75f4a5fea60058559c8f71fa7` |
| `editor-links.json` | `2455721b83e19c11f9525a6396d652d6603025facea90285c78878e222320ee5` |
| `spdx/6860e960/x64.spdx.json` | `a830047f4d3235379811b8310eb55320722b30b80ffdd6eefa19cd8386102ad6` |
| `spdx/6860e960/arm64.spdx.json` | `9e56a8c58c886adf82115dc7883f98cf71885a884e3d1618c0e79a1f3e000126` |
| `spdx/e2845a6c/x64.spdx.json` | `11aae9c8d7898542c68293319abfa8268a7abd82d656be858c45dc775f16c3db` |
| `spdx/e2845a6c/arm64.spdx.json` | `701ca9c89faa436480df3aab21653ae61399d1591df84e1f80073619ba657489` |

## WiX database at 6860e960

Use the [local test instructions](candidate-6860e960.md) and
[22 authenticated archives](candidate-6860e960.sha256) for
`6860e9607a6d1a4e52ca5ead4f8699ad35b927c0`. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130) and
[Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816357) built both architectures. Both ARM64 targets are
experimental. The ZIP digests, byte counts, run identities, branch and
revision matched. Keep the original ZIPs, listings and the separate
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816154/artifacts/17373120455) privately.
Use the [previous x64 packages](#division-credits-at-35097ab0) for the two upgrade trials.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/artifacts/17373228053) | `1dd45f9c0bf0c1ad7c5a22a214e2836c90468ee552191c8a3ee3709f00bff0fd` |
| [Windows x64 MSI 0.2.2518](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/artifacts/17374055412) | `778b1c9617d5a663a544d5c9214650fc7c9a3b0ba20e9ad80c122160abebf701` |
| [Windows ARM64 MSI 0.2.2518](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/artifacts/17373299117) | `2136d61772812ebf4065bfd019123002a8fb8b7143ce8465b514254bd108e657` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816357/artifacts/17372483726) | `0aef0d8458dcb1100bc015182c791ea44e945b455b46e83606c2b8e5529e57f8` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816357/artifacts/17373430012) | `0933d83a812a5a1d583b2c9fe12780e06f951b34fe50c9345674f8a30e9b3f3c` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816357/artifacts/17372239287) | `a72f41f614139e5854648483a441445eef29349a0bfa3483e1c03a5137f462c1` |

Each MSI matched its second link and the original file from the link
job. Independent cabinet readback reproduced both companion ZIPs.
The x64 product code is `{91359850-DF57-5C17-BF42-18E7717444E2}`.
Keep the [source SDK evidence](wix-sdk-build.md#product-binding)
and [operator decisions](wix-host-rights.md) separate from installation.
Use only isolated private test machines. Review the [application and package licenses](msi-llvm-review.md) before any external use.

| Offline result | SHA-256 |
| --- | --- |
| [Combined MSI review](msi-llvm-review.md) | `dc3a37edc96893e1dc648bb2158aaeb030cae05c4694dc0c727799fc170abc29` |
| Editor function and data matches | `442cdec84a38961733bb4df61748cc30db8be25bf2db6740a8bb4c8167f50421` |
| Editor control links | `2a1b48426acf43ca24c274ff251e15e5110c6865b0aaa5424f6ec5f9a4112a7e` |
| Worker header control | `55a3ae1f392abb1abc62391edc5afc8e6a095631afa8d880a407e75497966b72` |
| x64 worker libraries | `447a285f123606302469ba5b48fc9e1cc5ed6138357e6c1ecbeda661401bae9e` |
| ARM64 worker libraries | `d7bd841c8035ef4c3defd3dec5b902b9e64039813b0e9119d80dfd09b2b7d477` |
| Worker objects | `ca0b191aae427a46ff45cd23a943561463154012b69e78de8f537323c0a36ccb` |
| Notice composition | `86b354007d669b6b925251d8618c35462806cde26bd664ef835593e91effa76b` |
| Independent compiler outputs | `aacfc317960251abd6c750e6b89a0d64eff798473189c19f2f617479aff16af3` |
| Archive receipt | `3f1bfbd448c6fcf5bb4e834bbcdf223d7be45b378073d55888ef2978290fa03d` |
| SDK and actual product inputs | `c528a735bc66c9ede426ff7c13a105182e77d3d58189a6c4716987852b1a6562` |
| Fonts | `c35d41eb9eeb4599c37ad6f3151b3a0fc6a6bfd4379f85647acce89a0e4263f1` |
| File and notice review | `97cd3ad92558ca7af59067b346d5182dda177e08a6d6ef87fac3aec7ae2745a7` |
| x64 Flatpak reimport | `82aeaa103b633966a243698b714daf524936fb8953e67820170f8ef5a2e278a2` |
| x64 Windows build receipt | `d84576fdc9de993a4f66670d413bf8ab9852ad2ce7e5160b757a6710330104db` |
| ARM64 Windows build receipt | `26de2985a49739bee5e1793df2845d5545e2117f9ac1365a2e191ac7f16e2023` |
| [Database and residual text checks](wix-readback.md) | `af3748e3841d0933f067c038f91a42ebcf59c60e56be7f28b6561d025a2d9e90` |
| Complete database string counts | `92a5bb33fba44d8120e4b74a26b9d5bb333fda653caa373f4c9d2a69687cd509` |
| Editor tables | `1bfd36181b19bc7628c5d7fffa97a715d0dacd230e0c76f88f15f468a5c4ef87` |
| Worker terms and lookup tables | `cf5a7d4168f61f9902c1b50e24c00e237842062dd3970d90b74c5957e6cb07ef` |
| Mixed passages | `728662721e8d2f82d8fd1b94a220e5bd47390b1f05a8cc064d658a7064f641f7` |
| Full Apache notices | `78c8d3a12a02780d9c4cdcb8abb3b5595cd8e12fa10c5a4cc796aac421c983c4` |
| [Paired license comparison](msi-rights-6860e960.md) | `6695a2ba2842f2fe17445250ad07792be13a9bbd6f515196ec398c0ce177bca7` |

The private evidence ZIP `IFW-6860e960-msi-review.zip` contains the
reports, prior disposition and independent source comparison inputs.
Set `evidence` to its path. Compare before extraction.

```bash
echo "29dfaa662adb3ba0436deee540d33e67710ca935a47a180e4092cb855f1a5277  $evidence" | sha256sum --strict --check -
```

### Additional rights evidence at 6860e960

Keep `IFW-6860e960-msi-rights.zip` privately with the two earlier
ZIPs. Set `addendum` to its path. Compare before extraction, then
[repeat the checks](msi-coverage-6860e960.md#repeat-the-checks) in
the observer checkout. The supplement includes the selected historical
CI fields for offline replay. The seven reports refer to the unchanged MSI
pair. Use the repository for the linked sources and instructions.

```bash
echo "9af55667e0f1b88291da307ea02f42ea4f73a85109a032c29591d8acee03ab02  $addendum" | sha256sum --strict --check -
```

### SPDX review at 6860e960

Keep `IFW-6860e960-msi-spdx.zip` privately alongside the other
evidence. It contains two supplemental SPDX documents, six reports
and the decision notes. Set `bundle` to its path. Compare before
extraction, then [repeat the review](msi-spdx-6860e960.md#reproduce-the-review).
The linked sources and instructions are in the observer checkout.

```bash
echo "18de8ebb23a9e6b9eb107bd69d1f5333e0b47be88a9411544031d709d7dc8ea0  $bundle" | sha256sum --strict --check -
```

### Individual byte ranges at 6860e960

Keep `IFW-6860e960-msi-snippets.zip` privately with the prior evidence.
Set `bundle` to its path. Compare before extraction, then
[repeat the comparison](msi-snippets-6860e960.md#reproduce-the-ranges)
from the observer checkout. The four reports and two SPDX documents
refer to the unchanged pair. Use the repository for linked instructions.

```bash
echo "bf05d911a4e44f66cb148aa2ba2f37810605187529cd63740cfc1558a7541c0b  $bundle" | sha256sum --strict --check -
```

### Copying decisions at 6860e960

Keep `IFW-6860e960-msi-obligations.zip` with the earlier private
reviews. Verify SHA-256
`188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d`
before extraction. [Reproduce the review](msi-obligations-6860e960.md#reproduce-the-review)
to compare the five reports and both SPDX documents. This supplement
does not replace any input or grant distribution permission.

## Division credits at 35097ab0

Use the [local test instructions](candidate-35097ab0.md) and
[22 authenticated archives](candidate-35097ab0.sha256) for
`35097ab0763ca096a4f72f31693caed26507bf6c`. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771) and
[Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587776) built both architectures. Both ARM64 targets are
experimental. The ZIP digests, byte counts, run identities, branch and
revision matched. Keep the original ZIPs, listings and the separate
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587773/artifacts/17365746315) privately.
Use the [previous x64 packages](#runtime-credits-at-c77a5a00) for the two upgrade trials.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/artifacts/17365134324) | `bec73d5dcb9fbfe94b649ccc6e013b4f160e2572910a2240a35ef7db25eda13b` |
| [Windows x64 MSI 0.2.2511](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/artifacts/17365986884) | `9c96c963b8ea9fcaf31354d848e9b2277a0715c5bfce44eb13d6c298bf739c0f` |
| [Windows ARM64 MSI 0.2.2511](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/artifacts/17365379542) | `da1d4c67e79a4cde2808eee15584ac3db4f852390501ccaee1140df7be35acdc` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587776/artifacts/17365078786) | `c4f699a4194f8fca084b2af522836b68eff15a22bd33ff97c4ae47ac75940c15` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587776/artifacts/17365203000) | `a5466d8bdc8e28b6f0396ee60380fe67aad08f2cca627529638ab7f358fbfcb5` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587776/artifacts/17365103925) | `8d2c10944870b8ba89184aa526ac1d0ee20e76200d2240e01ea5b5a20969d4d7` |

Each MSI matched its second link and the original file from the link
job. Independent cabinet readback reproduced both companion ZIPs.
The x64 product code is `{F1C88DA4-F61B-577C-8FC6-FE87C4E0C8BC}`.
Keep the [source SDK evidence](wix-sdk-build.md#product-binding)
and [operator decisions](wix-host-rights.md) separate from installation.
Use only isolated private test machines. Review the [application and package licenses](msi-llvm-review.md) before any external use.

The private evidence ZIP `IFW-35097ab0-msi-review.zip` contains the
[review](msi-llvm-review.md#reproduce-the-comparison), input reports
and reference copies of the checklists. Verify it before extraction
and check all members in a new private directory on Linux.

```bash
echo "e9137b095f214936a5d5f4b06c4ac9e1544e944e1037c826461d46bc2d2d8f42  IFW-35097ab0-msi-review.zip" | sha256sum --strict --check -
review=$(mktemp -d)
unzip -q IFW-35097ab0-msi-review.zip -d "$review"
(cd "$review" && sha256sum --strict --check SHA256SUMS)
```

| Offline result | SHA-256 |
| --- | --- |
| [Combined MSI review](msi-llvm-review.md) | `b234c35a107c897b4f678d5319b21537d1d7785b71f00df355761fb766e2c400` |
| Editor function and data matches | `139fd94294d7fa7c107fd99be9240e85615c93424920f2194aca21acd11ecb76` |
| Editor control links | `63085669e5078fc085544f667ad604843e39a6113e3e06523ace2b4f50b8ae1e` |
| Worker header control | `f83969d2028062d7fc60292b17c2e5eb4dfea3c6e9ebf3d20403b642dd158264` |
| x64 worker libraries | `26fd22d2f6cd062a45bf87f819c0a8799f415806a8b009fce5d08294704a5c47` |
| ARM64 worker libraries | `e04fcc192e61706a2ad0ec02d57cfea21ae0634243c9ab366e9c4197aa936f6a` |
| Worker objects | `edf1470ea6f1add5cfb40bbd7a19fdf70f6f2996845a45aa07df87937085e125` |
| Notice composition | `7095d534439417244b7f87a8e464464b4e7a08f59f4d86ddc6331457cd17b34c` |
| Independent compiler outputs | `ff9a623c2e5e8346ffae4b1354cc72fe68f5d7df803762ee08c2f5a9e04a6d73` |
| Archive receipt | `eb5521bf37401c9d53a020b7bce51a1a78313ee3f57ef2f24e79f558a8025669` |
| SDK and actual product inputs | `2b26a03738ae843391aaf3078561f5d3afcff71438bc001970e3dbca3eb0d6b1` |
| Fonts | `27b12b860ac8e2b203f3c9f10899ef36b6beca8ecf6b13d35c5e3061444be10f` |
| File and notice review | `c4df5e71a08f6c3381d20b4d41915edbfb6f4e8bd5acf9f87c9a6de7bf68f592` |
| x64 Flatpak reimport | `c41be128e1cf13b3426b927489987eb8e26279edb45ba8a0e2606225974d6541` |
| x64 Windows build receipt | `0e9191a26ce608861ee8339869cb461e8331f5ed5f55bc6d0c90a6964c79083f` |
| ARM64 Windows build receipt | `b37efde7cc615024e9b8d838c5f2c4ff12e99a6d401f5a482e605bb7079dc8b3` |

### Individual MSI rights at 35097ab0

Keep `IFW-35097ab0-msi-rights.zip` (514,001 bytes) alongside the
two original private archives. It contains nine reports, two workflow
records, the [review](msi-rights-35097ab0.md) and supporting documents,
the project license and the three unmodified WiX source files with
their MS-RL license. The database control is a Linux diagnostic.
The supplement supplies neither a replacement MSI nor a complete
source kit. No distribution approval.

```bash
set -euo pipefail
umask 077
echo "4fb8b9870e29ef8e5f7110b8e228980b2cc31bf38a3c46d342d454bf09334a3a  IFW-35097ab0-msi-rights.zip" | sha256sum --strict -c -
rights=$(mktemp -d)
unzip -q IFW-35097ab0-msi-rights.zip -d "$rights"
(cd "$rights" && sha256sum --strict -c SHA256SUMS)
```

Expect 23 matching entries. Compare the nine JSON files with the
[supplemental replay](msi-rights-35097ab0.md#reproduce-the-supplemental-reports).
The two workflow listings match the [run 89 records](wix-operator-history.md#source-builds-through-run-89).

## Runtime credits at c77a5a00

Use the [local test instructions](candidate-c77a5a00.md) and
[22 authenticated archives](candidate-c77a5a00.sha256) for
`c77a5a00379ad3899d7860458a85ad81f07f77d2`. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334) and
[Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290308) built both architectures. Both ARM64 targets are
experimental. The ZIP digests, byte counts, run identities, branch and
revision matched. Keep the original ZIPs, listings and the separate
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290330/artifacts/17335509514) privately.
Use the [previous x64 packages](#llvm-mingw-at-af03720d) for the two upgrade trials.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/artifacts/17336591954) | `93571566818f82bcd888545c485675085a607e3450ea3aebc7053ad8a8641fb6` |
| [Windows x64 MSI 0.2.2508](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/artifacts/17336304080) | `bad054fc59730f9e410d3f281cab709a465ce030db3e255c5554e09ba4e1e501` |
| [Windows ARM64 MSI 0.2.2508](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/artifacts/17336921338) | `2cbe35278d5d223c8bc5858370fd6da6976e1790e6883282834f368c26841499` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290308/artifacts/17335354890) | `6c12baf1644425071bceaa530e63ab45c1f2ef99e066c29d293f2f72bc76798b` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290308/artifacts/17335359941) | `eeab3d699a691412b0906d188ff7699bb3b3703378c348fdb3af1bb7997c4d87` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290308/artifacts/17336372558) | `f45880633010d3428539aeb50d505d39daa88bca58be5abebf1f0c1821f44904` |

Each MSI matched its second link and the original file from the link
job. Independent cabinet readback reproduced both companion ZIPs.
The x64 product code is `{27A4BE4E-E6FF-5C4D-AF6B-011A8750E4C7}`.
Keep the [source SDK evidence](wix-sdk-build.md#product-binding)
and [operator decisions](wix-host-rights.md) separate from installation.
Use only isolated private test machines. Review the [application and package licenses](msi-llvm-review.md) before any external use.

| Offline result | SHA-256 |
| --- | --- |
| [Combined MSI review](msi-llvm-review.md) | `1b6220c81964a6498b7faa31cab53dc6e5aa08a82c85336d72ae9b6942e47203` |
| Worker objects | `bf4c0e45c91d657070bb653ce0ba5f3df01c0fe833ef694587b258880aa14804` |
| Notice composition | `b58f82777c6012d7b2d06f5d9df2090d9631bff8787a9f4e3d03cbd673a0f726` |
| Independent compiler outputs | `ac99b9b74c4b1d2c2fcb5567751c2e9ea01e1af9d8f9ebcf73042335c597bd90` |
| Archive receipt | `f4a2a2ccf446e840ffcf0d09db5b081ede724412ba0e83697364619ca7fafb58` |
| SDK and actual product inputs | `8bb1833e1de4d15e9173f8045985a0f6e132d9c77c11205206f39edc72db191e` |
| Fonts | `d35dfddc6faf85efb34d509d0bf0a581562875907a9124f51373d1aa2754928a` |
| File and notice review | `ec609658e053dae33655a2193c8bd90f07d7638d2b86da3ef908734ace223ddc` |
| x64 Flatpak reimport | `91ca1691244da5cfe51151672f9ed0086e3372da0f45c6bbc87b99317810ddc6` |
| x64 Windows build receipt | `7cdbaded413246be74f39b3f81b176c57a65fa5f825e6dddbc8d49e2f60bdffb` |
| ARM64 Windows build receipt | `131361e750238a28955bdead26118a3e61ecb26c69da92bae7c1d419ccf45f56` |

## LLVM-MinGW at af03720d

Use the [local test instructions](candidate-af03720d.md) and
[22 authenticated archives](candidate-af03720d.sha256) for
`af03720db80a6bea63d3183c8def3a8851b4f468`. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519) and
[Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451511) built both architectures. Both ARM64 targets are
experimental. The ZIP digests, byte counts, run identities, branch and
revision matched. Keep the original ZIPs, listings and the separate
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451518/artifacts/17335340191) privately.
Use the [previous installer](#source-built-installer-at-0caf8165) for the x64 upgrade.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/artifacts/17335615482) | `1bf61ddd60de03bd68c4dc9e51917e889dd453d37d91bb616116378474a8105d` |
| [Windows x64 MSI 0.2.2505](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/artifacts/17335890188) | `ef9211349d7a60ec9c63740866b349fac7258c4d2faaa79972878652f927a387` |
| [Windows ARM64 MSI 0.2.2505](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/artifacts/17335850207) | `8e67bbec92b546ae067974e41afa07e9bfed3a45e248a6091e74c2b298deafd0` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451511/artifacts/17334732592) | `c2ae94c1b669a42b79dcc721ff2629a1c6280812f03ca5f5bf9bbbe7947bbfa5` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451511/artifacts/17334752494) | `dbc461969079482aee13836694d2dca7a797599e423c5319806c01ee47f8529b` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451511/artifacts/17335330247) | `77c71f4b213d28ab79a2c9aaf2b24dec834a4882a0baf6b0f365c86dbda37ce6` |

Each MSI matched its second link and the original file from the link
job. Independent cabinet readback reproduced both companion ZIPs.
The x64 product code is `{392B5AE5-F6E3-54E9-9852-AF31ACC7EEF3}`.
Keep the [source SDK evidence](wix-sdk-build.md#product-binding)
and [operator decisions](wix-host-rights.md) separate from installation.
Use only isolated private test machines. Review the [application and package licenses](msi-llvm-review.md) before any external use.

| Offline result | SHA-256 |
| --- | --- |
| [Combined MSI review](msi-llvm-review.md) | `593734e210b957937df9e1ecc7515093e64cf3425e8592b70293881cff1d8767` |
| Archive receipt | `8b885faebd3774108f2def89424548956bbb63269c3ef0e1ae9ff6d1bca0451e` |
| SDK and actual product inputs | `199c92a85ed67f28b3a3198f936da6234696cc2969843d1c5cba66e2cc0f63de` |
| Fonts | `5df2d8ea0faad119c8cb8db2316be36b98482507e017c2e5c3d4b1a8c785a985` |
| File and notice review | `3267c59677fc1596565972db36541cdf5b89db9fc511e8b1c949915ff2344701` |
| x64 Flatpak reimport | `645c424d6d5f360f90f42bf90a07467073fc39b7048b0626dc96ca8e41af5e16` |
| x64 Windows build receipt | `3ad8533d180e36f4b357044c3bbf9ec1de4a867187f76aaa7871db46fcdb1c9a` |
| ARM64 Windows build receipt | `f4322c96be2568302bdf2a09f1ea162f1648f4acf0a501a03f01a39c53983f79` |

## Source-built installer at 0caf8165

Use the [local test instructions](candidate-0caf8165.md) and
[20 authenticated archives](candidate-0caf8165.sha256) for
`0caf81653c615fa148419f7e68d19b46aa8a39ba`. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290) and
[Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361261) built both architectures. Both ARM64 targets are
experimental. The ZIP digests, byte counts, run identities, branch and
revision matched. Keep the original ZIPs, listings and the separate
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361273/artifacts/17329026859) privately.
Use the [previous installer](#upload-stop-at-07e3a7ef) for the x64 upgrade.

| Delivered file | SHA-256 |
| --- | --- |
| [Windows x64 portable ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290/artifacts/17328983460) | `018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348` |
| [Windows x64 MSI 0.2.2495](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290/artifacts/17330170986) | `86d598c6eb8b7e3d1c230bbf35a33809cca6f6a4070913ecd5bc48807f10de6f` |
| [Windows ARM64 MSI 0.2.2495](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290/artifacts/17329239187) | `70b5960c9e80ab1098b95fc2b7e2fb22fbc6ac3760d89ba5bcdfdce68b3988b8` |
| [Linux x64 portable TAR](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361261/artifacts/17328982239) | `9c4ab599afcba9b688cb5e638d8ab985bd282475a66e55a9580ded85e0944945` |
| [Linux x64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361261/artifacts/17328963290) | `73754bc517cd75b7296d22f726ee8bfea9eb27aa379caad2857aa8ca4bdc9e4c` |
| [Linux ARM64 Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361261/artifacts/17328719437) | `e32fded51878bbb64142d4eaab5ed466e319a9d3b444505f618e21f0a81b0b80` |

Each MSI matched its second link and the original file from the link
job. Independent cabinet readback reproduced both companion ZIPs.
The x64 product code is `{C1A1C6DC-69ED-5D00-96D3-C984B0DDA976}`.
Keep the [source SDK evidence](wix-sdk-build.md#product-binding)
and [operator decisions](wix-host-rights.md) separate from installation.
No installation, release signature or external distribution is authorized
by these comparisons.

| Offline result | SHA-256 |
| --- | --- |
| Archive receipt | `6b89c20e56894d9d0a9a9e95e58a1a2b70ae0ba6159f4acad1417a9dcd195975` |
| SDK and actual product inputs | `f3ac8c1ea699e3f3c2598b150f675c38b3cc3f28f2a26db1212d4c4e482a343c` |
| Fonts | `ca4410ea4d859995e673bb99dd69bf8ab9befc51f2981f768dc9c9fde46330d2` |
| File and notice review | `c15c0391b39417767df55472589f667924880c050f78f0b8219d376e2cd2faf3` |
| x64 Flatpak reimport | `3fbed165770bab68f3c1c06254e724cef12a4a391779a82916ee106a335b2e49` |
| x64 Windows build receipt | `8fe042018ec9f00b36cbbb9365b5afae438b14ce736d2694a4d13a6a2000b5ff` |
| ARM64 Windows build receipt | `ddc8b30b4ec6cf0377f9974f7e86bea9efc499a99cfcba534f2050875090c9df` |

## Linux source review at 01bab378

The [Linux-only builds and ten checked ZIPs](license-build-01bab378.md#hosted-linux-results)
use the revised source kits. They have no matching Windows installer.
Keep the earlier private x64 pair together for its version-specific tests.

## Upload stop at 07e3a7ef

Keep [these earlier inputs](candidate-07e3a7ef-parity.md) for their original
comparisons and the x64 predecessor. The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928469)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554)
workflows passed at `07e3a7efc245916cccf2236985b6cb91d56fd93c`. Both
experimental ARM64 builds passed. No ARM64 runtime result is required.
Keep the [additional source notices](candidate-07e3a7ef-notices.md)
alongside these private test inputs. Redistribution remains open.

| Original application file | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f` |
| [Windows x64 MSI 0.2.2436](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/artifacts/17311164724) | `16b64729c92ac86c15ef4fce7a1b3100db0d58649d9053c2152b75ff0566661a` |
| [Windows ARM64 MSI 0.2.2436](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/artifacts/17312155124) | `4430ee9053e200dd0c474fcee2181554abb3f3f01557d0e308fc6cbacdfb69f1` |
| Linux x64 portable tar.gz | `d670afd2126e872d5eca218dfadaba6476ed0b42401fcfe5dd9a2eea0a61b614` |
| Linux x64 Flatpak | `6bc6044430d86c8b5d80c4b2dfeaa5e61fb2bf44dfd7e99a7be89767cb086f97` |
| Linux ARM64 Flatpak | `b6c9faaec5229905fbae19f3b63df8b27041d65914f720a5a8d783d990d09e9c` |

The [20 original Actions ZIPs](candidate-07e3a7ef.sha256) matched the
workflow IDs, branch, revision, sizes and SHA-256 digests. Both MSI
files and receipts match the original linker outputs. The independent
[receipt reconstruction](candidate-07e3a7ef-parity.md#recreate-the-offline-archive-receipt)
produced SHA-256 `5063c9e3576038b20f6f4248a66b76a5a8a7266ea9cebb61235c68e531c241e1`.
Store the following two extra Actions ZIPs intact in `extra/`.

| Observer input | SHA-256 of Actions ZIP |
| --- | --- |
| [Windows x64 workspace at 07e3a7ef](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928481/artifacts/17311165570) | `61350220f015c828d56c674cdbb361d885c464e1b331d666d7554bc9a4d321ad` |
| [Device fixture at 2507487f targeting 07e3a7ef](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50490025061/artifacts/17310273971) | `d630db03af2e74ec331661df1f3d587df3949c1496b3cb217b67852788991da9` |

Keep the previous x64 MSI as the upgrade predecessor only. The standalone
0.1.4 comparison requires its own historical inputs and a fresh guest.
The separate Linux host helper is built from `7f3802cd`. Neither the
diagnostic editor nor the upgrade helper replaces the packaged pair.

## Application paths at `56a25007`

**Excluded** after the [upload shutdown failure](../status.md#stop-during-a-committed-upload-after-56a25007).
This record describes historical observations only.

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548905)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548914)
builds passed at `56a250079d0ebbe4f2751c9714648ad801ea706e`.
The [20 original archives](candidate-56a25007.sha256) and the separate
[Windows x64 test archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548823/artifacts/17250317977)
matched their Actions identifiers, sizes and SHA-256 digests. Both hosted
GNOME comparisons passed. Both MSIs matched their repeated builds.
The [runtime comparison](../status.md#verified-package-inputs-at-56a25007)
covers ten program images and eight compiler roles. ARM64 is experimental.
Use [6db1b8ec](#directory-revalidation-at-6db1b8ec) for the upgrade comparison.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee` |
| Windows x64 MSI 0.2.2420 | `103ff95f0f83706ca792c918c45ff35d583de570f19fb256d6639ca904f5b461` |
| Windows ARM64 MSI 0.2.2420 (experimental) | `93c8b68824ac9ada546672fe30ac36897a934611a568543d88d3f247e82d315f` |
| Linux x64 Flatpak | `1d845ee86c22cc83a1a4c11f1e26718bd870e7295326473ceed1c045a4974a8e` |
| Linux ARM64 Flatpak (experimental) | `7a163791b0f612230be93f2e200dc7d42a9f451e85c588319e00d8c54575f3d9` |

## Directory revalidation at `6db1b8ec`

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958277)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958281)
builds passed at `6db1b8ece884a478711654c55f791936b1730699`. The [20 original archives](candidate-6db1b8ec.sha256)
and separate [Windows x64 test archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958341)
matched their Actions identifiers, sizes and SHA-256 digests. Both hosted
GNOME tests passed. Each MSI matched its second build. Two independent
inventory comparisons confirmed the native imports and Cargo dependencies
on all four targets. ARM64 remains experimental. Use the
[previous package](#gnome-session-monitor-at-bcb582c1) as the upgrade control.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d` |
| Windows x64 MSI 0.2.2407 | `de9733b1ffb26c8f73268e80dc25796e5d4352450accbe7ba671cfc64900ce6c` |
| Windows ARM64 MSI 0.2.2407 (experimental) | `8cac4aab55a70418b22ff5a0ab864fb3d172c413b26ecd83c02a04a88949468f` |
| Linux x64 Flatpak | `56a5807b54f00aefa071efa3210104e50f4cf70cd94fa78cf28e0b71c345737a` |
| Linux ARM64 Flatpak (experimental) | `81d9fa33addaf1c0d04e22e19db4b3a2220d875f672451a197a7edf29cdfb902` |

## GNOME session monitor at `bcb582c1`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179344517)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179344362)
passed at `bcb582c189ec9a4f81e98ce75241614e716cdd5d`. All [20 original archives](candidate-bcb582c1.sha256)
matched the Actions IDs, sizes and digests. Both installers matched their
repeated builds and the companion ZIP inventories. For both Linux targets
the Flatpak receipts matched the portable archives, programs, compiler
receipts and notices. Both hosted GNOME checks passed. The separate
[Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179344301)
passed their build. The [previous package](#editor-disconnect-at-d0e8d92e)
remains a control for the installer, Flatpak and logout tests.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f` |
| Windows x64 MSI 0.2.2395 | `48fd844128e2589035d08d5692bb5e15adefb66f8f90e29035192a3adc15fd8f` |
| Windows ARM64 MSI 0.2.2395 (experimental) | `6092709074e82236da363227157b10b8bd9d3ed602243a5c06cc2af4b66b230d` |
| Linux x64 Flatpak | `45f3c0d5097472dad79243e6e0475d6626529581f354c4b37f8bd8949a1e954c` |
| Linux ARM64 Flatpak (experimental) | `bce385ca1bf5419f80cc651366b028acafde1ba810dcc2b940118fc718324e61` |

## Editor disconnect at `d0e8d92e`

[Fedora logout during upload](../status.md#missed-arrival-during-fedora-logout-at-d0e8d92e) disqualified these packages. Keep them for comparison.

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066321065)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066320875)
passed at `d0e8d92e854256ad7416fcade700aa41049c9293`. All [20 original archives](candidate-d0e8d92e.sha256)
matched the Actions digests and passed decompression. Both MSI builds
reproduced their installer hashes and matched the original ZIP inventories.
Both Flatpak receipts matched the portable archives and executable pairs.
The separate [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066321060)
also passed their build. The [previous package](#windows-hidden-editor-at-bc7b7918)
remains a comparison for the [missed upload](../status.md#editor-disconnect-during-upload-at-bc7b7918).

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b` |
| Windows x64 MSI 0.2.2370 | `75c979b01b744e2f7109f7b68a0271dbb6e13f3208e9d754d773af9688ba4bb6` |
| Windows ARM64 MSI 0.2.2370 (experimental) | `cd42580dcca5757f80769fc31ded239ae15331041a95fe14f2790165bd2d557b` |
| Linux x64 Flatpak | `2e0ec35770afd2990249e57df359487a0bcecf917552e2ae40fadc3f73e8e0c6` |
| Linux ARM64 Flatpak (experimental) | `3f00634287d1a931f6ff7edaeed77dca88790491bada1ece1defdb032c67f679` |

## Windows hidden editor at `bc7b7918`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49845639446)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49845646064)
passed at `bc7b7918849bf5d16f182fd3b583315599b774b5`. All [20 original archives](candidate-bc7b7918.sha256)
matched the Actions digests and passed decompression. Both MSI receipts
match their original portable packages and repeated builds. Both Flatpak
receipts match their portable binaries. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49845627836)
are separate. Retain the [prior packages](#windows-retained-activation-at-586c6c36)
for the installation and performance comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e` |
| Windows x64 MSI 0.2.2335 | `76be7a46a7119eabb8bea41f5a8a308174244ff09436502c46c4948b7cfca810` |
| Windows ARM64 MSI 0.2.2335 (experimental) | `2d08436fc45565bf94dc14debf9924b9c2a75ca2c98ab14e2ac9d4366f068773` |
| Linux x64 Flatpak | `2f89b3109654f71ab628b5cb7e1a855cc714b404fd38d339410fd1f39a6f7095` |
| Linux ARM64 Flatpak (experimental) | `4bf074af779e1c4f8d2cbcfa0f1c49a996073f1f49312278bc978904b7b8bb84` |

## Windows retained activation at `586c6c36`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49783497492)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49783502611)
passed at `586c6c36fd6116e6927dae12b23f188ab5b7ae96`. All [20 original archives](candidate-586c6c36.sha256)
matched the Actions digests and passed decompression. Both MSI receipts
match their original portable packages and repeated builds. Both Flatpak
receipts match their portable binaries. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49783486890)
are separate. Retain the [prior packages](#windows-software-redraws-at-89770be3)
for the installation and performance comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `9b42e40cb84b658b6d72a900a9e46d9a7e7a7863f481d8c508ade7d1cee852cf` |
| Windows x64 MSI 0.2.2326 | `faad55f7ec44cb20d291da9a963e7c2e6019e902defc1b4fafebffa44b9affe1` |
| Windows ARM64 MSI 0.2.2326 (experimental) | `ef51dab8c8610881f5f373557bb7b150da5b7b0cecc26fead7a39397f085ea56` |
| Linux x64 Flatpak | `9af5cfd47c68c7a425b17b41fb10ec57a6fcd79da33326423b3d461c0e24efbb` |
| Linux ARM64 Flatpak (experimental) | `b414b9dc2fb967f52407b0b01b1dedf4548bdc72c7f4e58a4a8452735fdf3aa0` |

## Windows software redraws at `89770be3`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772082302)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772087155)
passed at `89770be31685d810e66b12843d9d9a5d41d1a5ae`. All [20 original archives](candidate-89770be3.sha256)
matched the Actions digests and passed decompression. Both MSI receipts
match their original portable packages and repeated builds. Both Flatpak
receipts match their portable binaries. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772068307)
are separate. Retain the [prior packages](#windows-scan-rendering-at-eb9e9adb)
for the installation and performance comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `7a73c0cac3518aa43fd9bcadf9ae64b76a48e9a275f2c990db9807b072283f1b` |
| Windows x64 MSI 0.2.2324 | `fba5047a296d0ce5f42cf7e779959a9918d24726c6b9de32d412b7ad855af65f` |
| Windows ARM64 MSI 0.2.2324 (experimental) | `78e37f9df5c6875732b9db6b0953e73e18b113277696b55b71dd4d3e77de7732` |
| Linux x64 Flatpak | `2c886bd28ca85282fb9f80dcc15b01e19dddbb161929473e38f46fe33beb18e0` |
| Linux ARM64 Flatpak (experimental) | `55eb337ca4f8488a1e9844883b4fd2127616c1d7060086d30d2074b79fa2d152` |

## Windows scan rendering at `eb9e9adb`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49760589178)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49760597438)
passed at `eb9e9adba31ff29759aae2d7de31d744235dcedb`. All [20 original archives](candidate-eb9e9adb.sha256)
matched the Actions digests and passed decompression. Both MSI receipts
match their original portable packages and repeated builds. Both Flatpak
receipts match their portable binaries. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49760572271)
are separate. Retain the [prior packages](#windows-tray-activation-at-3c272064)
for the installation and performance comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `36c21423f1a3c0954db4a17c40023a191089ac365131ed0ba38ca7e8a8c679eb` |
| Windows x64 MSI 0.2.2322 | `a6aa7aca26c96ce85d5ea6f810c44ffc1050df65794b9abb5dcbf273d322369b` |
| Windows ARM64 MSI 0.2.2322 (experimental) | `befae89215b68872df50fe727a6e928055c6fab7679b47621e7b64723be4005a` |
| Linux x64 Flatpak | `e4325ce8890c39c2f19e44c6af7766419680b435ad4cd81b96ab46762e87951c` |
| Linux ARM64 Flatpak (experimental) | `a8466f0e7205c1f6a7f3368ef65df555ea21416b48fb9bda532fb5b36f9aa384` |

## Windows tray activation at `3c272064`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49740849936)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49740854475)
passed at `3c272064d2a18d5d96035da5ce9e27a22b87c46b`. All [20 original archives](candidate-3c272064.sha256)
matched the Actions digests and passed decompression. Both MSI receipts
match their original portable packages and repeated builds. Both Flatpak
receipts match their portable binaries. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49740831620)
are separate. Retain the [prior packages](#windows-deletion-paths-at-9bd98eb0)
for the installation and performance comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `7fbf33f6742d9d62a5cbfbbbc464804837247bae01ad8b37f4202a0b27e7fa28` |
| Windows x64 MSI 0.2.2319 | `9dcdeed5add27dc79b691bfff66a62cebf0564af3f379ecd60a84fd7d168700c` |
| Windows ARM64 MSI 0.2.2319 (experimental) | `faeeb6c490d06fe5d0a777346104be43f2f4ccac667df46a06a44ca024f33bc7` |
| Linux x64 Flatpak | `8458d5d47e6f345242fbc1e377b34c680a2e87087c1285851508db18080505d0` |
| Linux ARM64 Flatpak (experimental) | `c1e990e65a13ec643e22f62c38923978d1a37b058792979dcd2b3fd7d7c51397` |

## Windows deletion paths at `9bd98eb0`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710372592)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710369259)
passed at `9bd98eb0b94a4d401a4d246d66b240247d0b6395`. The [20 original archives](candidate-9bd98eb0.sha256)
matched the Actions digests and passed decompression. Both Flatpak receipts
match their portable binaries. The MSI receipts match the original portable
packages, installer hashes and repeated builds. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710370094)
are separate. Retain the [prior packages](#album-recovery-on-a-replaced-drive-at-ebfbe9f5)
for upgrades and the Windows deletion comparison.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `246bad1612e1b31163df4c112e917048000005b81b2ca262ee2ac822b6955cbc` |
| Windows x64 MSI 0.2.2313 | `c4805eb99d126e6318c52c2f31ff09a78fc129aafd66e906b628e64904e86f15` |
| Windows ARM64 MSI 0.2.2313 (experimental) | `cc21df7ebc72378fe207ea1daafd25b2e1636e9352f3ba875b1b37ea8e4e8936` |
| Linux x64 Flatpak | `24f6d5a4c03853f062f60832bec6ccfdf9fc4247ddb6b815320109e5af9adb7c` |
| Linux ARM64 Flatpak (experimental) | `d618c39acf18891336b4a0dd47a0bb1400cf31aede968ccbbcb16a2325a91375` |

## Album recovery on a replaced drive at `ebfbe9f5`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699942423)
passed at `ebfbe9f5d7c3e378711365d47216f0a448ed8cdc`. The [20 original archives](candidate-ebfbe9f5.sha256)
matched the Actions digests and passed decompression. Both Flatpak receipts
match their portable binaries. The MSI receipts match the original portable
packages, installer hashes and repeated builds. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699920140)
are separate. Retain the [prior packages](#disconnected-windows-drives-at-83b43f00)
for upgrades and the interrupted album removal comparison.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `1a51057c7a980f1cf42399bfec626534b69bf8a2de9e1373a6b657677a92af88` |
| Windows x64 MSI 0.2.2307 | `cbc0c78e52f67c6243b993cf1622315f4097c959d705d148faa442ec599d59b8` |
| Windows ARM64 MSI 0.2.2307 (experimental) | `91557d2f6eb26a0b1a8652f4aea0d40a9603eaa3c1120c5057a909e5bfcebb20` |
| Linux x64 Flatpak | `e90cba96724be58cd90186e1a5889c81e3027bb66f15bfefb11320c2185ad353` |
| Linux ARM64 Flatpak (experimental) | `e543807c7096b659a86f06afd281fe1ad8dc039d46d0e222d5360e8fe9ded32e` |

## Disconnected Windows drives at `83b43f00`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690458492)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690454714)
passed at `83b43f00850439d494ff33454609e686cacbaa27`. The [20 original archives](candidate-83b43f00.sha256)
matched the Actions digests and passed decompression. Both Flatpak receipts
match their portable binaries. The MSI receipts match the original portable
packages, installer hashes and repeated builds. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690437509)
are separate. Retain the [prior packages](#login-checkbox-confirmation-at-f6ca516c)
for upgrades and the original drive failure.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `09862cbb1a964233a6342fa2777f4cbdc312fbab7eb78255e4e6a6da30726720` |
| Windows x64 MSI 0.2.2302 | `0451a7862f71d968b92a34a1b2ec98ec5506c1b904b1b813c59027e1199bf60e` |
| Windows ARM64 MSI 0.2.2302 (experimental) | `d30bbf75d9ef31502dbd8d23fdb64514f706c5c6c74dd4b965df12e8c28a5cbc` |
| Linux x64 Flatpak | `7c6a3fbcf9594b926e5409f640856aa26b6953dceb7920827c025afac6a976ae` |
| Linux ARM64 Flatpak (experimental) | `3491f3bdc27038ca17c3e1bc4dbf25b9adb35722d7943c038ba12f1eb878735b` |

## Login checkbox confirmation at `f6ca516c`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539238070)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539230153)
passed at `f6ca516cc64acf0c6591f03946548c9c3cc12851`. The [20 original archives](candidate-f6ca516c.sha256)
matched the Actions digests and passed decompression. Both Flatpak receipts
match their portable binaries. The MSI receipts match the original portable
packages, installer hashes and repeated builds. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539232245)
are separate. Retain the [prior packages](#retry-after-a-locked-checkpoint-at-58d54666)
for upgrade and login comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `6d4d84bdcea7d970cc07540dacb60b7d6e6ce8526661e7eb7dce659d806243e3` |
| Windows x64 MSI 0.2.2277 | `6197a600202e71d8c5ee95127df84be1e9dba80edd5fcd2abbb38177c6112ed7` |
| Windows ARM64 MSI 0.2.2277 (experimental) | `b05e70ae25a0b01b393fd1a631172e389f627f477f42a0d69a46c700636674d2` |
| Linux x64 Flatpak | `311210d53929074909723cbfc22b044264540abdd57a291784618078dd3bd3a7` |
| Linux ARM64 Flatpak (experimental) | `7f8edc5c18fd5ec0e5aef33a01d6786e7f016409b5d946327636b01e2da36857` |

## Retry after a locked checkpoint at `58d54666`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532569373)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532564435)
passed at `58d546665ad7dd1b74c445563b025ea3dc1974db`. The [20 original archives](candidate-58d54666.sha256)
matched the Actions digests and passed decompression. Both Flatpak receipts
match their portable binaries. The MSI receipts match the original portable
packages, installer hashes and repeated builds. The [Windows x64 VM inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532563970)
are separate. Retain the [prior packages](#additional-source-credits-at-2d37d918)
for upgrade and retry comparisons.

| Private artifact | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `5c435c93755ec04e463139aa3cdd3384d4c37a92dcf583a8f45065861b5b04e0` |
| Windows x64 MSI 0.2.2273 | `ba9d23857294016c1ca555169c94cfc87d2253d8dac1fa5858b416f6ea816c59` |
| Windows ARM64 MSI 0.2.2273 (experimental) | `0d3b403311b84ca218702b74b4d70182cac50b3c27c229f8e56afbf6e286112b` |
| Linux x64 Flatpak | `45301a04a5630fbee400aea4c730b23e0c6f226813e3bab0370fb9d2bb7c7b41` |
| Linux ARM64 Flatpak (experimental) | `853e5923f45daff5cf287f6941da620194bbaf1fa79e0d7f4846ae4187157532` |

## Additional source credits at `2d37d918`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523445209)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523439254)
passed at `2d37d9187c717f32d2100b5fd269165bedfc8515`. All [20 original archives](candidate-2d37d918.sha256)
matched Actions. The x64 MSI ProductCode is `{EB6D4143-8137-52F6-89CD-08456A580CFF}`.
Use the [original workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523451053)
for the NTFS comparison. Its x64 archive has SHA-256
`46413c79fc846829f42f25911de9752e47e5a7b8d2c2d5987a6d1d6e088bd508`.
Retain [the previous pair](#flatpak-login-and-notifications-at-37a79e77) for upgrades.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `5bfeb40760cece0b20525effe3e867d336ec296eeb41624cab036bd49444df53` |
| Windows x64 MSI 0.2.2269 | `87f3a0430a3b2a203011f21a6881c0fb4a68c696c7b21497780a5005502f8135` |
| Windows ARM64 MSI 0.2.2269 (experimental) | `1aa78c4f3c3b395b74a066850b54eb95a3ba3cd6ab9187c6a3bc683dc52072c7` |
| Linux x64 Flatpak | `b99551aa7f256652439177cce97d0bfbb7717364c05ecca941d6133fb527f2d8` |
| Linux ARM64 Flatpak (experimental) | `b158de8ef0f06a312de9fbc810ffde9619721c63e7959085f68abf3021ec4983` |

## Flatpak login and notifications at `37a79e77`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513191776)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513187018)
passed at `37a79e7706d19b9ec4c5e167e1f9dca2fa01c917`. All [20 original archives](candidate-37a79e77.sha256)
matched Actions. The x64 MSI ProductCode is `{5CF4523B-EE6D-5BEA-AC53-3BDBBB20B452}`.
Use the [original workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513165606)
for the NTFS comparison. Its x64 archive has SHA-256
`91928cff8d1ac2c497b8db8c2a438376cdce9a7f8a5386f8ac18d4859be87f65`.
Retain [the previous pair](#desktop-platform-services-at-bb98cf11) for upgrades.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `ae2d019e6af12c9877bac2574d2e27087d8e3868f8daeae1531d2f7e522ec06c` |
| Windows x64 MSI 0.2.2264 | `879d690ed2c0710078cb351c9482eace40188b7b8902b9236aa5798ddbd67d27` |
| Windows ARM64 MSI 0.2.2264 (experimental) | `4a5c78ea7c29a9c8e7adef2bdfcf15768106176287b7d3762cb680fabf64ef89` |
| Linux x64 Flatpak | `a4375f1f4d18ccc78aab7f8e096b4e567c50a1e1622884e1b216dd05fd230eaa` |
| Linux ARM64 Flatpak (experimental) | `311805d9bd510feca814677a21550a2ee02739394935b5544a28ab0be02135d3` |

## Desktop platform services at `bb98cf11`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470142472)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470146352)
passed at `bb98cf11ca2b64e9f710f77fe8d7f1dbee013170`. All [20 original archives](candidate-bb98cf11.sha256)
matched Actions. The x64 MSI ProductCode is `{AABF82AB-C508-5DA7-AE73-00D64B8B29B6}`.
Use the [original workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470109889)
for the NTFS comparison. Its x64 archive has SHA-256
`619d577183bda0b3fdeae20affae562f1a382386c09567d82952325131f8a576`.
Retain [the previous pair](#x11-remap-at-00ef48f4) for upgrades.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c258cb35462ca28c0438a9de4ff6b783cbc410f40ffaebe6a7d97b2a426d6ea0` |
| Windows x64 MSI 0.2.2255 | `7d4d31521d3fd16096375a078cbeaef441d21a8ac9979389f2637ea8bce5f33a` |
| Windows ARM64 MSI 0.2.2255 (experimental) | `9024fd15dca7c12c3462d8943c03a26015dba260ec16cf47b81719baffa6fd31` |
| Linux x64 Flatpak | `b23d89f96ba100ab39cc80a826bed5e9d315c71c4117974a006f0757a2c61d4b` |
| Linux ARM64 Flatpak (experimental) | `fc981fc9d5130174822135060f3416cfb8a273e0336d352368b926d588722171` |

## X11 remap at `00ef48f4`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368723206)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368716860)
passed at `00ef48f4fca976135323ff8f360a69aab3244cb1`. All [20 original archives](candidate-00ef48f4.sha256)
matched Actions. The x64 MSI ProductCode is `{B79E051B-0BA9-51A0-A240-6FD75EC3A70F}`.
Repeat the [installed Xwayland comparison](../../tools/rust-qa/performance/product/README.md)
with the same eleven limits on the idle host. Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair. Check [recent deletions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
in both folder orders. Repeat the [live replacement checks](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
through expiry. Include the [intervening startup](../../tools/rust-qa/prototype/selection_gap.py)
after importing the edited Summer photo before accepting the worker.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `887aa3965b51d39ba037f4ef0d24c23e38bfba9b879b4ee443a2c51f5827a018` |
| Windows x64 MSI 0.2.2237 | `3b4b82c61676891d4f08134b38aa8b1ed4d2916e8d33c0ad485257f6a4b02d67` |
| Windows ARM64 MSI 0.2.2237 (experimental) | `c55ccbef761c348db257ae7a5e50cc01a8a28f864b75746682c4c81dd75727c1` |
| Linux x64 Flatpak | `3ec6371048fd0080380035f2abd10755313c4f9f73458564f33622b985d8dbbc` |
| Linux ARM64 Flatpak (experimental) | `67eb7380c58e40a7abfb6d5b1877361619486beb4827fca7329ffd05d6846772` |

## Vacant excluded names at `567c8472`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49343428738)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49343435874)
passed at `567c847299727fc1e7bd24791f043bf2f77c0102`. All [20 original archives](candidate-567c8472.sha256)
matched Actions. The x64 MSI ProductCode is `{6BE6BEC6-7BCB-5855-953A-D8F80E392EE2}`.
Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair. Check [recent deletions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
in both folder orders. Repeat the [live replacement checks](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
through expiry. Include the [intervening startup](../../tools/rust-qa/prototype/selection_gap.py)
after importing the edited Summer photo before accepting the worker.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `0c8cf3ddb96c8cefb6b3123eb52910dea1931131d1a5a8f65ca408c1888d269f` |
| Windows x64 MSI 0.2.2231 | `b9d4dccaa98b19bc4453965fef6d4ad629a807cba50790b0fd12eb1393b79218` |
| Windows ARM64 MSI 0.2.2231 (experimental) | `ba9fc7869c6f9b2a300a8cfd053a75bc7e41bf554389fdb72ec25460c607b9dd` |
| Linux x64 Flatpak | `3bb82ef9251b88ddc7b6f0cc71df126089d50d654087c69b8324018a6ccbea62` |
| Linux ARM64 Flatpak (experimental) | `de12f9eb14c8f62338a89ab0d90c0ff2742af54d0c1d2c30e0b26068dc9e3c3d` |

## Intervening starts at `f69ded14`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49337972743)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49337979936)
passed at `f69ded148f2eb0fb1e8be85af2441bafe0072266`. All [20 original archives](candidate-f69ded14.sha256)
matched Actions. The x64 MSI ProductCode is `{FE52E8F4-B7A3-5A74-899D-9130D461557E}`.
The portable GNOME retry passed after the initial registry rate limit.
The [vacant name check](../status.md#vacant-excluded-name-at-f69ded14)
rejected the package before the local Windows trials. Keep the 0.2.2222
MSI as the preceding Windows comparison.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `60e34d6b12b598944136f202d969be6ae6e3ef88b4f99256bc3dd92b89ae55a5` |
| Windows x64 MSI 0.2.2228 | `3c3601393e129be8f623bcc35367a04e367969da0213c449acd2b8057474dd90` |
| Windows ARM64 MSI 0.2.2228 (experimental) | `4b0d96f13d5c408e9b7694e13768ceb7ba64d5dc2bc3d9bd67e05c00b875d286` |
| Linux x64 Flatpak | `c51b0bdde4ca6c472ac1ed8c025b8ef103b6b776205a15842004c13dce6a9193` |
| Linux ARM64 Flatpak (experimental) | `7f0f69bf446120065adbafc5cb1e7b1c32da6d03036f3cb4560c7002866edf5a` |

## Library switch and duplicate edits at `7fb475ba`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49318156984)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49318164350)
passed at `7fb475ba29d8080d4d36cf66206a2e1b81611cf0`. All [20 original archives](candidate-7fb475ba.sha256)
matched Actions. The x64 MSI ProductCode is `{8365BB7E-CA0F-5DD6-82A7-131747CF05B1}`.
Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair. Check [recent deletions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
in both folder orders. Repeat the [live replacement checks](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
through expiry before accepting the new worker.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `7c8b262ad576e854984080e6ae5db5fc8c194a1c8ef07b972e38ae5ce900c721` |
| Windows x64 MSI 0.2.2222 | `8e6e01c6c219c343175dc9adff15225fdbe17981ace44df3ba3039cd9fca8d45` |
| Windows ARM64 MSI 0.2.2222 (experimental) | `a8c9da9a53b5e7b8e30e9025f60574c95840fac223e0918a50d854098e1008da` |
| Linux x64 Flatpak | `1c2d195c49c4c4564ababdd6087e44ff760a47a33e01189f9f0f28db6bd1f806` |
| Linux ARM64 Flatpak (experimental) | `b2f899e6ca4adda7a2e6f442a23a9fa29dd5fa7a8e16f5d760da65176832fbf4` |

## Replacement and cleanup at `11ed12c4`

Rejected after the [library and inbox comparisons](../status.md#library-switch-and-overlapping-cleanup-failures-at-11ed12c4).
Keep these archives as controls.

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49296623346)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49296637289)
passed at `11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5`. All [20 original archives](candidate-11ed12c4.sha256)
matched Actions. The x64 MSI ProductCode is `{66FCB18F-2FB4-5FFD-945E-74EC2089C767}`.
Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair. Check [recent deletions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
in both folder orders. Repeat the [live replacement checks](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
through expiry before accepting the new worker.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `167908236cbbc63e5aa7e275061e9bbbf9eb40c5ef9c4ff37d34d87558f9990d` |
| Windows x64 MSI 0.2.2217 | `966b056f43d5ae828fc423b0a37228285f284992eb1b96e854357b6fc89563a3` |
| Windows ARM64 MSI 0.2.2217 (experimental) | `0e8930c6725a146e26cf0ba05bbfc82e0bac8332bd431b9e9a653049c2e92abf` |
| Linux x64 Flatpak | `0bb2cacca5b73a27ec01b0e3ee2e126a311e156720cbe3d466c53d69219a97c6` |
| Linux ARM64 Flatpak (experimental) | `f3600b779dbd762b92e8eb0f383adba29ca1900b81e8a301648cc631afdb11db` |

## Replacement and cleanup at `98a2b39f`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49293282650)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49293288940)
passed at `98a2b39f2750335d2ca5c110b3a90fb9591d0d53`. All [20 original archives](candidate-98a2b39f.sha256)
matched Actions. The x64 MSI ProductCode is `{6F25EBE7-4F2D-5A34-BB3F-1F9CE39A92EF}`.
The [empty album comparison](../status.md#empty-album-failure-at-98a2b39f)
rejected this build. Retain the Linux x64 portable worker for the
[interrupted album switch and second edit](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval).
The successful experimental builds establish package creation only.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `51fde72f1d2aa917d613a4cd8655256fb5505e0d5c8d3ca6c3c4b4114d7267e5` |
| Windows x64 MSI 0.2.2215 | `64ba2003b6e5906fa6db3faf1d92f2d0862857eb19ec6b1b42a271b25b046c70` |
| Windows ARM64 MSI 0.2.2215 (experimental) | `f3ff6deca56eb42ef3d63630e666c692ed3e2346088d0a647d6d07822a597e1a` |
| Linux x64 Flatpak | `da81f463dd81a89ce3560099dcc00fe21c57e6089a1e8887bfb15a430bb0a580` |
| Linux ARM64 Flatpak (experimental) | `f974db471a9abc2742e368743ea62731219bd6dc6ff43de5d258daeb9560b86b` |

## Cross-folder deletions at `f20c4f99`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49284650505)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49284655681)
passed at `f20c4f99ec6b2361dfea179085f974b7c0ea2eac`. All [20 original archives](candidate-f20c4f99.sha256)
matched Actions. The x64 MSI ProductCode is `{845D70E6-0347-579B-A443-81E5CA3EA03E}`.
Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair. Check [recent deletions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
in both folder orders.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `37a2c7f60e429590c521406aaa6245c6ae6ad42871e11fa67760e8f2eb66de85` |
| Windows x64 MSI 0.2.2209 | `b2d79a9e682eb2915e45551d81fb2dbf38d4089365841a51be5f52d49afa07e7` |
| Windows ARM64 MSI 0.2.2209 (experimental) | `a12fc37ff3aa954146e81ba21a3134b1c05f52bafbaf5ead80e17701914eba82` |
| Linux x64 Flatpak | `d03a310b3f60cae4264a4ad147beb70555cf9ad8a6d49aec0e111ad0252d489b` |
| Linux ARM64 Flatpak (experimental) | `54b6bcad4f5f48de6b9ca805226aad613c3bc93b41c0580a2bc4689730da3443` |

## ASCII path comparison at `edbe2024`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49235706885)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49235711135)
passed at `edbe202430b4232cd4c49c5e3728d214f0820b07`. All [20 original archives](candidate-edbe2024.sha256)
matched Actions. The x64 MSI ProductCode is `{E7FAC3C6-B74F-58CD-AC36-4417E9F356E1}`.
Record the [three scan times](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
and the [offline edit](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#observe-ntfs-names)
with this pair.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `d918586514e710590d6d83719b2814f551db923eb70b815c1dd0a0b8eb2a2075` |
| Windows x64 MSI 0.2.2197 | `9b109526059c8dfd1eb2c5215cbd59a2e491d0886f4eb2c174f52e83f126ed4c` |
| Windows ARM64 MSI 0.2.2197 (experimental) | `b8ee0c48f7d8cabe857bc4a8f085cba287c573f515c36bf15ebdc1c7e76d9d3b` |
| Linux x64 Flatpak | `a36eb62c1d50bfbee1254891045033da1086006e66b06a829423cbc18c88363c` |
| Linux ARM64 Flatpak (experimental) | `f4cbf7f557ad4fbf3731124a960d3654c168539887e724665364409f2108e535` |

## Windows album test setup at `01d41985`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49222593780)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49222596682)
passed at `01d419856ec34dfb4d6ad291c8882dbc5d7aa67f`. All [20 original archives](candidate-01d41985.sha256)
matched Actions. The x64 MSI ProductCode is `{EC1F1652-101E-5EF0-8519-83C0A74CF33A}`.
Repeat the [watched and polling cases](../../tools/rust-qa/prototype/README.md#same-folder-renames-without-a-notification) on this revision.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `e72f1b1c381f801f2dc28179a777a12d2847ba70e0f5f17bfd4a36fff8aaae55` |
| Windows x64 MSI 0.2.2190 | `ca0b2e8d84886c86623f3b89a1afea90d052b1500c26a166a339c48654404c37` |
| Windows ARM64 MSI 0.2.2190 (experimental) | `ad6ccbb1e8f4dff1b0f02141e7616e38c50a423ac2d3acc689e4b3cd983beb0d` |
| Linux x64 Flatpak | `e8edf6776e77ed8e5f3f9a2be20ea1d1f54e5d9d5c5da7ed09499614ee7ca65d` |
| Linux ARM64 Flatpak (experimental) | `3af158c7d4a266c92e8d99410d87feff7d32ef3b87e30cd5a2d1c98174b7b591` |

## Album ownership after blocked moves at `0c18cca7`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49219571881)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49219575013)
passed at `0c18cca72fdcdac1ca9908f3b77394f2d7177c62`. All [20 original archives](candidate-0c18cca7.sha256)
matched Actions. The x64 MSI ProductCode is `{CEFBF1C9-FB00-5674-BC78-3D2A2F33BACA}`.
Repeat the [watched and polling cases](../../tools/rust-qa/prototype/README.md#same-folder-renames-without-a-notification) on this revision.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `980d58d860301a144d568c69fa89cdd2f5d54249384da626e61bb39301ab34c3` |
| Windows x64 MSI 0.2.2189 | `1e4a34aed91c951778fc864ab7327bb255d412a31d2d6ce95453bfe3deaf58db` |
| Windows ARM64 MSI 0.2.2189 (experimental) | `63a2d8a85e77bb0b5d709b0c23a9aa8d8134db7072ed1bdb1651c416228ac3ce` |
| Linux x64 Flatpak | `11dec666d141def1ce48b6ae9893cdde234449da0bc523b9d273bd8994a67c34` |
| Linux ARM64 Flatpak (experimental) | `21d7f68f9ee4b0f21ea161a1e5ca31db4ebc34cf33408f97716b8b68eca41338` |

## Indexed NTFS renames at `0b717dbc`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49214251320)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49214254795)
passed at `0b717dbc23217861094403bd0d29c20d08ca4e2e`. All [20 original archives](candidate-0b717dbc.sha256)
matched Actions. The x64 MSI ProductCode is `{657C1D9D-3E0B-5C81-9A06-B51A0C11D9A2}`.
Repeat the [watched and polling cases](../../tools/rust-qa/prototype/README.md#same-folder-renames-without-a-notification) on this revision.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `70aedce80743a34b0170d9e58a606787301bb6ba37152e11aa923a559bd0ee8e` |
| Windows x64 MSI 0.2.2187 | `6c63bfd236d2af043454635018578f0e340e6132ede32ea3081c8487d00e6146` |
| Windows ARM64 MSI 0.2.2187 (experimental) | `9bf6353728af74af4771f70620877ccf60b3a2d27132c2687a8efb86ff3cebdb` |
| Linux x64 Flatpak | `0122fcb73c611a9199767b2553905ad75c535e8cb9665fd9a24c214ad5412d39` |
| Linux ARM64 Flatpak (experimental) | `1b3d9771ab1d3b2b05c603249a05d09034dcc27577e020f4d91324670a70fb05` |

## Album rename conflicts at `d1ef8a39`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49207878212)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49207881163)
passed at `d1ef8a39f8e51c0bc53666b2eacb09e37447d722`. All [20 original archives](candidate-d1ef8a39.sha256)
matched Actions. The x64 MSI ProductCode is `{560B3801-6DBB-5B91-97C2-A41E6D6951A3}`.
Use `635d0c64` for the [two-photo conflict comparison](../../tools/rust-qa/prototype/README.md#a-saved-mapping-at-the-rename-destination).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `011db50926959a0bb2939695e207b0a8b3409d3cb526b6153ba28687ba97dfef` |
| Windows x64 MSI 0.2.2184 | `2574e1fbbfdb9e5621acbecec777c693a329e02016dd524772c832f85b3f6287` |
| Windows ARM64 MSI 0.2.2184 (experimental) | `031ac3f0ea8997a48d0c9698acfb132f55fba7244662978961179818308c7bb6` |
| Linux x64 Flatpak | `1f0903f0a082e86cacd48f327e45342e604132807c7e333cd06fd3119efd3e8c` |
| Linux ARM64 Flatpak (experimental) | `2e0ee12ecc0bdc44f613273b29522ec76626d51e4ab200b9d269efc7bcb50d1f` |

## Whole-library histories at `635d0c64`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49204292318)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49204295372)
passed at `635d0c64ed1022f2ad0df6ce4316b3325ba34e7e`. All [20 original archives](candidate-635d0c64.sha256)
matched Actions. The x64 MSI ProductCode is `{2FA56B53-1B8B-5B86-A64E-A0E565178007}`.
Use `49860d2b` for the [large album and file rename comparisons](../../tools/rust-qa/prototype/README.md#large-album-histories-and-local-renames).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `2c0f9e5b581ac3ca3db7b8ff9624f02b51889628af9d31ec8e973b6e7a9640c5` |
| Windows x64 MSI 0.2.2182 | `2fcec40a1244a5147896d019207a124c7e61a807267922dfd501af16394adab4` |
| Windows ARM64 MSI 0.2.2182 (experimental) | `48d1a9981d7f30d89341f944ea83388fe1ba2facecf0da5233123a3fcbb009b0` |
| Linux x64 Flatpak | `7264bdab80a0248cd71edbcbcff4945dc1957a87c9601cce7711d7f463d6b293` |
| Linux ARM64 Flatpak (experimental) | `57c0c545d1a69bc5294f7290ed1249ffbed2887e53d58274e996dc7ce6a00061` |

## Active mirror histories at `49860d2b`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49199006134)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49199009179)
passed at `49860d2b5153e6279359a7bc939666a216916aef`. All [20 original archives](candidate-49860d2b.sha256)
matched Actions. The x64 MSI ProductCode is `{9442BD43-DFB5-5B5B-B4B3-153C157520DF}`.
Use `a83ecf87` for the [active mirror comparison](../../tools/rust-qa/prototype/README.md#large-histories-in-an-active-mirror)
and [desktop controls](../../tools/rust-qa/prototype/gnome_quit_check.md#pause-during-a-check-and-restore-without-a-tray).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `072445924a5af4b466e2637effef9c566df056f3ceb35f93ad7e77d8f735f987` |
| Windows x64 MSI 0.2.2180 | `4d685d6ab6b5b2dfd0a3f9bfdc964d8520450a5bfccfafcf8c43376dfc74d0e0` |
| Windows ARM64 MSI 0.2.2180 (experimental) | `68330dcfc3eb9acfbce42563e97550767b54e47504818c863321e41cf9cedb8b` |
| Linux x64 Flatpak | `8e6786e586422f347fdec17cefbb6ed5485a81a453e6aa08629252df76f93b1c` |
| Linux ARM64 Flatpak (experimental) | `b68bb7c45c734f527123b1705c7b883a1803f19205120173206e2527d9a46051` |

## First login history at `a83ecf87`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49188169317)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49188172658)
passed at `a83ecf87cebfabf171644a777eec9df0002b400d`. All [20 original archives](candidate-a83ecf87.sha256)
matched Actions. The x64 MSI ProductCode is `{3243CBA5-0617-507F-99E6-15B7EA7FB3F4}`.
Use the [first import comparison](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#first-import-before-publication)
with `49418a6f` as the login control and `9153d990` as the earlier import control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `ca073e993ce3637c49e5e940bffe67e3a0013e928a47e51b70e215424cf9ed7c` |
| Windows x64 MSI 0.2.2171 | `d57c30065bd5606d9ba42bbbcb37ee61ef6ed08e80a47b1a8906587f223f67f4` |
| Windows ARM64 MSI 0.2.2171 (experimental) | `83da0b8110960cc5c288c14687e19cba1d03753cca576f9abae775073ded16d1` |
| Linux x64 Flatpak | `076719e658bc11b376c6a8516dcea72f7e0b66e2f8e1eaaf2671acaa6a8d7ca7` |
| Linux ARM64 Flatpak (experimental) | `305e1ab745909598d354eced5273059d66cb8a9b5cb7ecd3985239c65028c9bc` |

## First import before publication at `49418a6f`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49184114237)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49184117082)
passed at `49418a6fdc5cf8088b27f03eabd72e73af66c2fe`. All [20 original archives](candidate-49418a6f.sha256)
matched Actions. The x64 MSI ProductCode is `{1E27A4FA-D335-5AE2-96C7-B18E70265096}`.
Use the [first import comparison](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#first-import-before-publication)
with the earlier worker as the control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `a8d7da6051b47d84eb95ded279e82722c877c2fa22a517d771fb77581671d5c6` |
| Windows x64 MSI 0.2.2167 | `07e8d4aaa8f9ed35f0a6e76e587eaf07de5b32be3a7d0db1cc2ddfd9858203d9` |
| Windows ARM64 MSI 0.2.2167 (experimental) | `627663d854af1a933faf75a193e869cc7f599d96f89866765218863b0baa32c7` |
| Linux x64 Flatpak | `7d76fe3f4d555eb0cdbdeaaaddde38d8c95a1c57896040c429a39e16d56e0c88` |
| Linux ARM64 Flatpak (experimental) | `14432ce98f4b9ed639544c3347fc055a394165f3f4f27bc1515863913c6b1382` |

## Local edits during album recovery at `9153d990`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49180824338)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49180827152)
passed at `9153d990cc4868b043839c9288f9c14f4ef56579`. All [20 original archives](candidate-9153d990.sha256)
matched Actions. The x64 MSI ProductCode is `{23526F36-8089-52A7-93A4-5F6FDA90EC58}`.
Use the [restored membership comparison](../../tools/rust-qa/prototype/README.md#restoring-membership-before-the-local-move)
with the earlier worker as the control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `492fd7b9d23eea8bd2c2c4907a516038f63c73ce2dcfa276499b1c1e8508ea21` |
| Windows x64 MSI 0.2.2162 | `678141baf7478b1caef8b80355dac2f57f6ab6e4270af1cd9dccd23a426bfe13` |
| Windows ARM64 MSI 0.2.2162 (experimental) | `32722bd5fac202231f3655c385d233ffc17a71ceb793c41d9cf596505a685bf2` |
| Linux x64 Flatpak | `01eb578259708fe7aff3339434940bd2a6e0451817f3549c7983d29c3ac2e47e` |
| Linux ARM64 Flatpak (experimental) | `bbffeed878050a9118d9219a6f506756f54227f8bdbb48dc435bc485dd3ecef6` |

## REUSE declaration and source credits at `b38fec32`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49176426708)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49176430339)
passed at `b38fec328663985b84575b55d61cb08c5c904332`. All [20 original archives](candidate-b38fec32.sha256)
matched Actions. The x64 MSI ProductCode is `{74E7DCF7-9402-55BE-A6CF-F7845854B8A3}`.
Check the [REUSE declaration and author credits](rw02-combined-notices.md#reuse-metadata-and-additional-author-comments)
against the original source kit.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `e30be87ef190e3d2d872ee373419784f45848aae773f1d563d02a1c401495819` |
| Windows x64 MSI 0.2.2155 | `116bdbdfbd2d81967ffa9fd83a7a0f38fdb0c66d7e18cae2469662caaee25199` |
| Windows ARM64 MSI 0.2.2155 (experimental) | `62ab74cc094b17b11d68c14fab5e5f63bedb63f842732c6e42c77f16bfff099c` |
| Linux x64 Flatpak | `d584d891d8bba212f53713df3913df64e17a05ff1c38cd238bcce1ef0a3fafe4` |
| Linux ARM64 Flatpak (experimental) | `7e88284e83e9a38f6de1ba40aa06cefa97c2026928af0ef439128f103b32b8d8` |

## Keep interrupted settings during handover at `1782c07f`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49165586120)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49165588739)
passed at `1782c07f84f89d880aa7639234373b7d5db6f225`. All [20 original archives](candidate-1782c07f.sha256)
matched Actions. The x64 MSI ProductCode is `{74114F37-51F8-5FB6-8967-2A7AB78DB4E7}`.
The [upstream files](rw02-combined-notices.md#reviewed-author-comments-and-upstream-files) cover 13 Cargo
dependencies on Linux and nine on Windows.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `b407a672fdeee94ac62349b7d6440827ccfe2d912727ab628380d993f49931cb` |
| Windows x64 MSI 0.2.2138 | `0b0e801015e94bb67c4ef488862fba78ac662a3244bc002259a0d2121265aa5a` |
| Windows ARM64 MSI 0.2.2138 (experimental) | `dbd36abcef3457b1c2f5fac2e87e60eeca324b2616c74da9cfaa1dbc2654d3d6` |
| Linux x64 Flatpak | `67da32524516e1cf21c2dcb0ba2645e6cf11ed2ffdc56b47268c20b25a33cc3e` |
| Linux ARM64 Flatpak (experimental) | `022329e3e25216c33eaba12a5ca14cea3f120f8c6239a26154be7a27f592165a` |

## Interrupted imports and settings recovery at `600e58ab`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49163137600)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49163141902)
passed at `600e58ab6a2d083fbb72faaf840f9a3d32cbd976`. All [20 original archives](candidate-600e58ab.sha256)
matched Actions. The x64 MSI ProductCode is `{C742ACB3-B321-5B9C-9164-ECD1BD3D8CB6}`.
The [upstream files](rw02-combined-notices.md#reviewed-author-comments-and-upstream-files) cover 13 Cargo
dependencies on Linux and nine on Windows.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `ac443404937acebc355ff074eba3937ac9a73ce5c985613c05970e11eee8202a` |
| Windows x64 MSI 0.2.2135 | `49ede02d96ffcfff25fec79dc1e3bb4da9578a1a0bc3c4e0ad0e589485d1a256` |
| Windows ARM64 MSI 0.2.2135 (experimental) | `c5bed92bfaa0dfbc5289cad383f9247c7189a135e4b552cd58119b14ef7d12d8` |
| Linux x64 Flatpak | `8e505db6341f8cab3978073da97d0422757ded966f62b8cece5b53af7b7c41b5` |
| Linux ARM64 Flatpak (experimental) | `8c3713a1d0a39437e597c1c67a9fb1843ef8544300e29ff39e96ac65398ff442` |

## Additional source credits at `78c47669`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49155964828)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49155967659)
passed at `78c476695b51adba2a429bcdaad1e8462fb63ecc`. All [20 original archives](candidate-78c47669.sha256)
matched Actions. The x64 MSI ProductCode is `{9429A261-6979-5ECD-B80C-9A95B500CBAC}`.
The [upstream files](rw02-combined-notices.md#reviewed-author-comments-and-upstream-files) cover 13 Cargo
dependencies on Linux and nine on Windows.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `bf963a666ecae11bacfaed53b9cde747be853985edfb593b57904c674de00de9` |
| Windows x64 MSI 0.2.2126 | `8940705b9e5768ab763f31792cf963aecba2abbde03c9d86372401116d06cfbc` |
| Windows ARM64 MSI 0.2.2126 (experimental) | `6062069b69749b36f3fc25c4506b2068191deefeb22987f7b7037356efc762f8` |
| Linux x64 Flatpak | `fc2db67b7ac97be38722576376b16d392ec9fb6186d4cf18e8d64a7c2f31ec0b` |
| Linux ARM64 Flatpak (experimental) | `fc2124801be00be7ed21425830d0bd1bff834cb407b79c8645e746eb4f54a6d7` |

## Accessible settings lists at `47f0cd28`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49152486312)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49152489642)
passed at `47f0cd280e290d86ebc2d60e041151a46dea7e20`. All [20 original archives](candidate-47f0cd28.sha256)
matched Actions. The x64 MSI ProductCode is `{FBDC14FF-2DEE-5357-B841-EC01E23246A8}`.
The [upstream files](rw02-combined-notices.md#xkb-and-parser-credits) cover nine Cargo
dependencies on Linux and seven on Windows.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c80a68982725f2cb271492c58379ed45eb3129fe64c67a0cf1f20230baefde13` |
| Windows x64 MSI 0.2.2121 | `e660748dbb1257400da689d3dfea2fdce8bcba82229f3080162a0fcb7f8a4270` |
| Windows ARM64 MSI 0.2.2121 (experimental) | `02c2016d0527f5829ca5048063081a0d8b35f638b3d4211a2e8dcfd896c7580a` |
| Linux x64 Flatpak | `1c2fbee9197e2b413d4abda82d57a8b8c3d7e14486a3bc3349fd75be5dcea7f9` |
| Linux ARM64 Flatpak (experimental) | `e25393e665452594de81cf0a8657aadfce21248fb362d8eceef50a5d52dba943` |

## XKB and parser credits at `e9d077f7`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49148595470)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49148598408)
passed at `e9d077f76a81cac14e33350b6c82d2c8d582cb66`. All [20 original archives](candidate-e9d077f7.sha256)
matched Actions. The x64 MSI ProductCode is `{B9584F94-8D15-5C5E-8C16-DD6592681AF9}`.
The [upstream files](rw02-combined-notices.md#xkb-and-parser-credits) cover nine Cargo
dependencies on Linux and seven on Windows.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `58f089b7141a0afa0f6d3688f3076fe55493fa40e461bb7503ed4085fdd35d40` |
| Windows x64 MSI 0.2.2113 | `3e2620d2841a992c546948c064f1fd6485b99cc7c48c135f8e825ffca537b140` |
| Windows ARM64 MSI 0.2.2113 (experimental) | `d08bc9c3d181047bdc19184a5070bbc965e19e25849e6f2dec698b3271d76656` |
| Linux x64 Flatpak | `94004dc5fcca16d4629347639dec6c088315f11245f1edd22791fa6ed2bc4b32` |
| Linux ARM64 Flatpak (experimental) | `6767b7e47eef0e5b637b344065ab9582ad5d45179825593acf1bad16f7595d77` |

## Seven upstream files at `e1b3b728`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143866743)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143869982)
passed at `e1b3b728279c123a30ac6ce01f2177bb688e5f4d`. All [20 original archives](candidate-e1b3b728.sha256)
matched Actions. The x64 MSI ProductCode is `{AAB1C5DD-289A-52CB-8EB5-C093ABB834CB}`.
This package includes seven [additional upstream files](rw02-combined-notices.md#tectonic-credit-in-cfg_aliases)
for five Cargo dependencies.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `f776e219270945ebe61577579a2376941cb7cf4e67caf8af57b8b147f72cb27d` |
| Windows x64 MSI 0.2.2105 | `1a263af41c2614bbeb4f03547511878298de8d781f532b220acd8e55349700b3` |
| Windows ARM64 MSI 0.2.2105 (experimental) | `eb15810a7d3134a25bd5845ddcde755655e1895b22c30d13c93aa6ae69673d45` |
| Linux x64 Flatpak | `15f37609afad098e75f9b7f00d37c4e237f0a86078c2d854dac577fa938d53de` |
| Linux ARM64 Flatpak (experimental) | `9f14783370be84f712b21214c368728f98b4c8c17960857259e5db23ab26ebc7` |

## Four upstream credits at `2f93e483`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49142984326)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49142987400)
produced four packages at `2f93e483111c521247fe0cb51c6a663974deef40`. The x64 MSI ProductCode is `{1A76EAEB-CF71-5BB1-8155-42F3E0F1D646}`.
The [19 available archives](control-2f93e483-incomplete.sha256) matched Actions.
The Linux x64 build job failed after packaging when the registry refused the
pinned server image. The hosted Immich archive is missing. Both separate
GNOME jobs passed with the packaged binaries. The [local transfer tests](../status.md#large-imports-and-isolated-immich-at-2f93e483)
passed with the same x64 worker. The package record is incomplete.
This control includes the first six upstream notice files. It precedes
the additional Tectonic credit.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `72c025396cafa650f03e87ef4c31aab0e38f83ca92e81f4ae9292aac33f96b76` |
| Windows x64 MSI 0.2.2101 | `c0d44a38968af93eec9e29ebf2cf2ab45dfa7411a7d3562dbb19bee35d9375d0` |
| Windows ARM64 MSI 0.2.2101 (experimental) | `070b727c97b03ca01165cbff9ce691c1de543c802c6c02f639d5b9ce4d650c40` |
| Linux x64 Flatpak | `05984bfb5a0cfd27d173f67a272e6fa9a2704166f71feb1255e720f601e41b68` |
| Linux ARM64 Flatpak (experimental) | `59467b30f5031c4602e5b6518213699bf71280815d050c439e9c23cd01e37768` |

## Localized diagnostics at `982ec3a9`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49140652198)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49140655345)
passed at `982ec3a9725a353a7140da1e1c8948528c978d6e`. All [20 original archives](candidate-982ec3a9.sha256)
matched Actions. The x64 MSI ProductCode is `{9C592E50-FE44-51EF-8995-AC16AAECA58C}`.
This control updates scan errors and monitoring messages when the user
switches languages. It precedes the six additional upstream files.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `1c2471605e71cb52f75f2f6e9d5f1208cd681dda24a30d2eea37013aecea6371` |
| Windows x64 MSI 0.2.2099 | `ddc1096aca3cd64f0d99d27f06f3a73c57f3719f3529ffdfafd544c3e9bb95b9` |
| Windows ARM64 MSI 0.2.2099 (experimental) | `2441a1681dc0207aa9a40178576f88ad58a60cfdff26620acea5f27bdea0eea4` |
| Linux x64 Flatpak | `640f33a5419ace9312ffbae428a1849b8509b48e4d1c7f0356f1dfbb57f47821` |
| Linux ARM64 Flatpak (experimental) | `2cd92c719aa75d282f88265a689b9f0fb84a4b2c9d3d40e5fc5dab5885199a5e` |

## Scan results at `f6f4ace6`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49139071553)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49139074800)
passed at `f6f4ace62809893b0fc46ecdb1e3546f495e6058`. All [20 original archives](candidate-f6f4ace6.sha256)
matched Actions. The x64 MSI ProductCode is `{1CC609EC-AE32-5FB1-AFB9-0D59E72CD15E}`.
Both editors translate scan counts when the language changes. A manual
scan waits for a successful worker exit before announcing completion.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `5a45865b6cb619cba8b02024ad51839b19a2e826454757c1fdf6a3b4ab24659e` |
| Windows x64 MSI 0.2.2097 | `a78071d93c3ab59d270333b2b21b8f6d156ec08ca5840444036605ca218a6719` |
| Windows ARM64 MSI 0.2.2097 (experimental) | `101d1fd5b530df38e90482e66f10380680849a2e9d505bd06b5bcda9f3c99f43` |
| Linux x64 Flatpak | `83397a5f2e809aad2cbfec5086a7e7c47085ff5e5339242034d17fae804c6daa` |
| Linux ARM64 Flatpak (experimental) | `06ac0eb69ee6923c3f2add20c364a3b390d0d6522386c9d0c6d672e8a1626330` |

## Direct folder history at `fea47882`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086402)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133089008)
passed at `fea47882d9e42d8743e26b331e1b099eb1ec18bf`. All [20 original archives](candidate-fea47882.sha256)
matched Actions. The x64 MSI ProductCode is `{E3F63ABE-02A3-5D60-AA0F-5F9F2990B4A9}`.
The Linux worker carries the existing rows to the same directly granted
folder on a supported portal edit. Compare [the four installed tests](../../tools/rust-qa/prototype/flatpak/README.md#existing-transfer-history-after-a-path-change)
with the earlier failing control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `902d328d6592a60e0b93a512780bd546a996b17f8f59a634f9cd5c0131f18aee` |
| Windows x64 MSI 0.2.2091 | `336ec78f1923bd391c70d41b97f5ca0269cd4b141536ff4868e4df1c9af398bc` |
| Windows ARM64 MSI 0.2.2091 (experimental) | `03910a8b6a316f5e14473810ed845d9fa682e24109af57801b028434238845f2` |
| Linux x64 Flatpak | `cfc46d6978809586860e2cc0d0103d483a7100ec197ec20d480484b8b2e8b2b1` |
| Linux ARM64 Flatpak (experimental) | `60581eba3ddacf39fe081ab2c4a7c40b82b83dbc533c37d9130763966d22e5ea` |

## Tray restart and Quit at `6d89e7d4`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49124042397)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49124045202)
produced both MSI and Flatpak pairs at `6d89e7d45497f7c485250cc57811d31cc8cd56e1`. All [20 original archives](candidate-6d89e7d4.sha256)
matched Actions. The first x64 run hit a registry rate limit fetching
PostgreSQL after packaging. The [second Linux run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49125528632)
supplied only the isolated Immich reports. Both recorded the original
packaged worker's SHA-256. Both GNOME jobs passed in the first run.
The x64 MSI ProductCode is `{4AE44013-E15C-5450-8719-F7636F4194A2}`.
The editor processes queued commands before starting a replacement
watcher when an upload finishes during a tray restart.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c5ce2ce16b8d78cc97efbec1728bca09daea8bf61b0a53b04272b2c7ce7fd052` |
| Windows x64 MSI 0.2.2079 | `9f0f98d88a82a4e2a241e463c921f431224718429c3c1255a6089bb108dae039` |
| Windows ARM64 MSI 0.2.2079 (experimental) | `78c592d83a567a0c9c1580593949c47a6a59de5c12110c4436ad1ed45e9d43fa` |
| Linux x64 Flatpak | `47cf21f527b3455e7166854a1f15febcb03dc25e6247ad0e1ac1f3c0970867f9` |
| Linux ARM64 Flatpak (experimental) | `3c0f3dfecf64cf2f6e0e97e687f9d5c4fa5c0ff426bae28f11c2c313531b0519` |

## Large import recovery at `659dcc94`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49117965633)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49117968202)
passed at `659dcc94dbef2d72ad33e375680aad1db17186ba`.
All [20 original archives](candidate-659dcc94.sha256) matched Actions.
The x64 MSI ProductCode is `{68810156-5293-5CE9-B239-FE673508F39D}`.
The worker checks the first sealed snapshot in one bounded SQLite read
transaction when a large imported mapping exceeds the history cache.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `fd94aa4933bec1badd4acfb75778dcf64e0718f1e663ebd311dfedf05aa9052e` |
| Windows x64 MSI 0.2.2071 | `db397beb6b479c40d77eb9a27e611b535df881aeae8eb0ef160180c01560c4e3` |
| Windows ARM64 MSI 0.2.2071 (experimental) | `3303d4c262ddd98a208842ce8c55df01b88fbfbd033a53d52a7ff6fe26e6795e` |
| Linux x64 Flatpak | `2f0610a90d6a07f918a06a7eb0ede36508949f5bb196cbeff0b46ff539bb41e4` |
| Linux ARM64 Flatpak (experimental) | `2101a1a66f0ef6ff86b6bffc2bbd63279f8e7940124497c8c3425b7d5ebf724a` |

## Interrupted backup publication at `473eca1e`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49107388850)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49107391421)
passed at `473eca1e0359b33561aef7531243c9dc78895991`.
All [20 original archives](candidate-473eca1e.sha256) matched Actions.
The x64 MSI ProductCode is `{85F5DB5A-D520-5C35-8E34-A0AE0C1FFB9E}`.
This pair retains the unfinished hard-link pair and verifies fresh sealed generations.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `a2b4dfc0b5e6872dbed03c60f7bcdac1d4820c6a3b3acef6b7b59cfa3fd9ff4d` |
| Windows x64 MSI 0.2.2061 | `f4a842449db2161cc81f61820bf632ced814568ce71a030519627c32d4ba65fe` |
| Windows ARM64 MSI 0.2.2061 (experimental) | `6a0f9c0c0c0075be7c403d1900d31654c0a3c2edad70d67ce2a50f05ae37c9c5` |
| Linux x64 Flatpak | `f411c5ede46b6f6c738a815005b1385b55d38d425b68834b4eb6f6c2be61fa99` |
| Linux ARM64 Flatpak (experimental) | `1c60694352f3e0f8a6ee6c08849b1fd464952ee7d54e025e14163ae268979316` |

## Unsealed backup recovery at `9334ec76`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49106479808)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49106482395)
passed at `9334ec7681b2496e6d2447d92a3d2fedfe4abea1`.
All [20 original archives](candidate-9334ec76.sha256) matched Actions.
The x64 MSI ProductCode is `{8E8DFF25-D873-575F-AD14-B1F95C3C0E96}`.
Use this build as a control for process loss with both hard links.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `1372966bd160c15818f5c1acda9f0bd5cdbb722c47004e9f04f5526232d5d2b8` |
| Windows x64 MSI 0.2.2059 | `2212caca909302a35391eec57090de61656900351e449b69f826abcc78070168` |
| Windows ARM64 MSI 0.2.2059 (experimental) | `2e8e8f6b83ddb8fdbad8ac47afa0e37cb0dc1cd03204f318581e2ad1ce4b85a2` |
| Linux x64 Flatpak | `4b32e009323cccbdd657404c0d87e76c1b18304ce44b713c61943de7d574626e` |
| Linux ARM64 Flatpak (experimental) | `0c83ab54e09e917968dec51a1e42f3c93e536b6a6e5b2cf1d128a4286a1973cf` |

## Fiat author supplement at `de3531ce`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49104006624)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49104008902)
passed at `de3531ce0c35a39d1c70bb90fb2cb7f1bd9339a1`.
All [20 original archives](candidate-de3531ce.sha256) matched Actions.
The x64 MSI ProductCode is `{F067489A-0BBE-51AF-8DD5-A754A1BAE074}`.
Both hosted GNOME runs passed. The [local import checks](../status.md#restart-after-an-unfinished-copy-or-an-earlier-clock) reproduced two restart failures. This package is a control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c3c8391f6d6634a1cf9096042cedbd73fce5de8deb9303354ee70363f8765c77` |
| Windows x64 MSI 0.2.2054 | `f79c4c5317cff78614ef255bf356cf86573b8aedcc5c426b24767a63a488112b` |
| Windows ARM64 MSI 0.2.2054 (experimental) | `1deb7bfb3cf88113926314f73a4dfd0ff04dd269395752e1d645f69ea80c0996` |
| Linux x64 Flatpak | `def3143a1fec109529dcd580ab3f5fd69a5d3a9957ab62b4af7e54796c8b6766` |
| Linux ARM64 Flatpak (experimental) | `c3ca99b5a5d42739dcd9d28833425c76ce864fe17af3f6b5dac654b57dbe4ff9` |

## Return scope and cleanup history at `a98ebe9e`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49102481842)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49102484881)
passed at `a98ebe9e3107f53c77af861952ee8de586ef0557`.
All [20 original archives](candidate-a98ebe9e.sha256) matched Actions.
The x64 MSI ProductCode is `{1D04D3D2-7D04-53F7-AAF6-B760EA607B47}`.
The [GNOME checks](../status.md#flatpak-rollback-and-wal-recovery-at-a98ebe9e) exercised rollback with a retained tombstone. Use this package as the interrupted backup and clock control.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `ad86b763958f751c3dee7d14f611ce5bb0e7b8807e3ac57abdc1ff01d296b8bc` |
| Windows x64 MSI 0.2.2051 | `38f18094a74b5c4b50f984b795b4e437c6e13db40eec1515512197ff9c41f605` |
| Windows ARM64 MSI 0.2.2051 (experimental) | `e6005fed0d5d9825ebc181f400ab94448dd8c76e1cc38c78dd2232193e8ee934` |
| Linux x64 Flatpak | `de8c01f754458f86a53dc5b6b4f97da7fa6f2c9ebf5bf6972977b40864fa9621` |
| Linux ARM64 Flatpak (experimental) | `0e3c378d29c917c74eb6da2c84d8c62036ec303aa23c371b0e20059a704fdae4` |

## Portal cleanup refusal at `0ef64328`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101179846)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101182041)
passed at `0ef64328fecf7b298327c65b54f515d32b588436`.
All [20 original archives](candidate-0ef64328.sha256) matched Actions.
The x64 MSI ProductCode is `{8B24B5A9-564E-5454-9962-DA2A994CF85A}`.
The [GNOME checks](../status.md#packaged-writer-protection-at-0ef64328) exercised both portal providers.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `7bb0d35986269d530a2a45ea4e274641c5c72bb20638938d50621ef6e57f06cd` |
| Windows x64 MSI 0.2.2049 | `623c3d5b28584682d091527af99f0bd021e783fa9f30fc63627c632e3314ded4` |
| Windows ARM64 MSI 0.2.2049 (experimental) | `2e4443444a4d9cd2e23bfe7630492f0b22c4114974ed4dd6e53c3f090f12953b` |
| Linux x64 Flatpak | `daa60e38b1bb6e10ef7cd050776f6076056ab870e027bd4f78a0efd64fedbed3` |
| Linux ARM64 Flatpak (experimental) | `9a2f6ae43085ab1c28f97c28604cab0cadb0cfdd96a6991432a01ac32d5973f0` |

## Shared writer and session control at `2ecb1c08`

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49099629074)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49099631517)
passed at `2ecb1c082b1f39d5b409adf9af7a44b71c751df6`.
All [20 original archives](candidate-2ecb1c08.sha256) matched Actions.
The x64 MSI ProductCode is `{6B053E40-5C57-51B8-9765-4DF926AA0B2A}`.
Use this intermediate build for the two-session WPF trial. It predates the FUSE cleanup correction.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `543951a2141d423c9ef87dcdad5f4898ed7a36069d297f2be157a4422af725fc` |
| Windows x64 MSI 0.2.2046 | `4bb1784c39ead7115f8e5d7d8151aedd5a8f378dfc4ee97c81bef8064b715a37` |
| Windows ARM64 MSI 0.2.2046 (experimental) | `d41caf31808d666439c6f9e7066686fe35568e7c148112f29e2d6cb3af2ddbab` |
| Linux x64 Flatpak | `3d720c8f91c31b08a1dcc9197cf6c0c72d4116440e765024e9775ac962548c5b` |
| Linux ARM64 Flatpak (experimental) | `44f893b4ef8c6a2f189232c1d6229a14aba654cbd57cf3940b909cef4125eca1` |

## First scan and graphics recovery at 8eb2be54

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49091075929)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49091079232)
passed at `8eb2be544443f9dd3c2e6e286bc47cfd100f2144`.
All [20 original archives](candidate-8eb2be54.sha256) matched Actions.
The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49091057040/artifacts/16666474173)
matched `34d1689b9aa4b177f521e48ff86b6fd1ee24407a8b265c06a833729cb0c71b1e`.
The x64 MSI ProductCode is `{3678822D-73F0-576D-881B-48AA60701BAD}`.
Keep this [affected Linux worker](../status.md#linux-x64-and-the-shared-writer-at-8eb2be54)
as a private control for deletion after upload.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `689983cea21e315a5fb0cf421707cdfa411274c0022f554299c831d4294eea00` |
| Windows x64 MSI 0.2.2044 | `e3ec7403630e469d99432232a2140a4fb682228a7833bd8a0fa7774cdeca2cae` |
| Windows ARM64 MSI 0.2.2044 (experimental) | `eb7d44a7de3a276fbe2820054ac364a7b9bce937756fcfbc5ab07f2ffccd89dc` |
| Linux x64 Flatpak | `e1218153c13ace7722fcdde860e29cd4e8e2330dc76bede24c9068898ec63b7c` |
| Linux ARM64 Flatpak (experimental) | `f301c31afb7ca2f334067e72b4abad2ddc960dc99059908c5d8c08b0ea3c42e9` |

## Import capacity and Windows IME at c4612411

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088344105)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088346968)
passed at `c4612411aa52b1e4f570326342305e8452f4096e`.
All [20 original archives](candidate-c4612411.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The [Linux x64 first scan](../status.md#process-loss-before-the-first-imported-scan)
remains the control for a lost mapping checkpoint. Use this pair to verify
the updated Windows composition handling independently of the next fixes.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2038 | `34542dcd5042228679fcdee4e6214af3bcf6baddb250232ff1f9291c2ef63025` |
| Windows ARM64 MSI 0.2.2038 (experimental) | `8b4ebe8ee3dfe618eb6edfacc7dd0d5d5e3d622105768fada275ae1e86d49e41` |
| Linux x64 Flatpak | `d42ca5b449cb146efdf91b02d7be8f0265f84a13e6296f33e08d82ae09838d7e` |
| Linux ARM64 Flatpak (experimental) | `43d8a23599c2ebb46dbbb0eb2b8aba411124f107e88ffa81da38e0f27b67b12c` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088321500/artifacts/16666295603)
matched SHA-256 `d97702e20c5b1a66d474c17992faa8cdeb65d7183b54497a12eeab238b45cf8f`.
The portable ZIP matched `18e46b35c4ade68ccd3350ff08dea9eda4592217c43313464fddb432c0322611`.
Use x64 ProductCode `{C9DBAACD-44F2-5189-BC20-838275059657}` and
the authenticated 0.2.2028 and 0.1.4 predecessors on separate guests.

## Tray focus and import retry at 25221fec

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085539906)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085542365)
passed at `25221fec504d627563d0a3a29d1b8dc0cbdf080f`.
All [20 original archives](candidate-25221fec.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
Use this package to check [Windows tray focus](../status.md#windows-tray-focus-after-minimizing-at-df8cb56f)
with Job Notebook. It predates the receipt capacity and Windows IME fixes.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2028 | `92a0b51e245eb3c1164b2f17d17afda93b31ac6c6159615e0901cd45e7b276ee` |
| Windows ARM64 MSI 0.2.2028 (experimental) | `0220f4ffa6d08fb1f806f595b515da9dcac5b20457088e7dcf29d625bbb71f7e` |
| Linux x64 Flatpak | `4b679c3f265bfaabd20d7b565f21c02823425f267e9f4ec3412752820135d45d` |
| Linux ARM64 Flatpak (experimental) | `e6bb1ab89c4795b0cfa515a4c091cb7fca4bdf77ea8cf55006bd7d51372098dd` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085528150/artifacts/16664826230)
matched SHA-256 `45ad6eba11726cc359d62a7499471dfe6286b36582dd4041ee6dcee75e48007f`.
The portable ZIP matched `0b986afa3541cfa8a268de3c2178f51dda161999f8b1f9767ae8ee65ce5b3306`.
Use x64 ProductCode `{72D28028-3722-550C-99EE-7B5041253305}` and
the authenticated 0.2.2020 and 0.1.4 predecessors on separate guests.

## Portable startup protection at db0ade09

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082302786)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082304978)
passed at `db0ade092c6d1b91a3b24a41c5075acbea7eb93c`.
All [20 original archives](candidate-db0ade09.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The [signed Linux controls](../status.md#portable-startup-and-desktop-checks-at-db0ade09)
passed. This build still predates the [Windows tray focus correction](../status.md#windows-tray-focus-after-minimizing-at-df8cb56f).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2020 | `ded150b017587025b22377d5508722cc8325274c4825933d5f4751df4de0b478` |
| Windows ARM64 MSI 0.2.2020 (experimental) | `275fde656a981d7c703e4961ea153dba9064cdc04f219c2be86181def7ac4f72` |
| Linux x64 Flatpak | `791ae4892d31889a3b50622ecdcf2cd28a63f11d52ec21c86a194ac098532733` |
| Linux ARM64 Flatpak (experimental) | `20b1b0d864f03aa110735acd6c92420feea5a06b993554ccce6468d042abab4e` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082288448/artifacts/16662778027)
matched SHA-256 `a2525541f5f6951ac9d6a8a5dfde7696bf68c165e9807f0a666b156f282c6fc7`.
The portable ZIP matched `b8464276919e9f13e8c49892e7e1a9a9ad19c6ed7c90bf27a44136dcca9bd78d`.
Use x64 ProductCode `{8AFE74C8-16FE-5BEA-B720-9BF6C4A22A34}` and
the authenticated 0.2.2017 and 0.1.4 predecessors on separate guests.

## Desktop shutdown checks at df8cb56f

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49079849697)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49079852001)
passed at `df8cb56f1ab5c7d5709d3ae00c2622cc06fcc269`.
All [20 original archives](candidate-df8cb56f.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The portable GNOME package passed immediate reopening, Quit during a login
change, Quit during a blocked check and mixed DPI. It predates the
[portable Linux startup guard](../../tools/rust-qa/prototype/shipping-handover/legacy_reentry.md).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2017 | `662ea1575de104dc36f50cab1b1800ca92920d0bca8b9dea806b8a94ae560ec0` |
| Windows ARM64 MSI 0.2.2017 (experimental) | `498c7b70d22c7fe5e8775f3cc56616104493d2a77fc58fe52322349e4dde2fa1` |
| Linux x64 Flatpak | `d47e3032275c2f185eb96a4c5d5fcaec1631813ec7a9c969029fabc5433459ab` |
| Linux ARM64 Flatpak (experimental) | `8f7742504ce631ee34b3da3c29bbb64fad90b90cbf1dd4d1cc62285b3401690a` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49079809807/artifacts/16662395543)
matched SHA-256 `0e44cbd6831c5e3f39ff5b6864aeeea7c14a344698f74fce703381d24370495b`.
The portable ZIP matched `d8771fe658544066a1d6dd4c9418d49ad86632e6439114f0b66c501dec504797`.
Use x64 ProductCode `{863B1F0D-513D-52C2-86C7-E5C1DA850487}` and
the authenticated 0.2.2010 and 0.1.4 predecessors on separate guests.

## Early exit control at 5f8f3644

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077905652)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077905678)
passed at `5f8f36445e48589207b4bf9781de56e44281070e`.
All [20 original archives](candidate-5f8f3644.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The [Linux registration and scale checks](../status.md#linux-import-and-scale-checks-at-5f8f3644)
passed. Use this version to reproduce [lost activation](../status.md#closing-and-reopening-the-wayland-editor)
and the [interrupted login change](../status.md#login-change-during-quit).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2010 | `610f13ae085091ff4dfcbecf5f10e5faca16641d04a0dd4acff0049221367c02` |
| Windows ARM64 MSI 0.2.2010 (experimental) | `e65f84bfcc467bf63d516cc98de6086ce6813e330bc26ed3f241168350c06fcb` |
| Linux x64 Flatpak | `ab7f302c9f70395dad616bd7447f13ad1fda8303e31b8f99416e073ccd5460e9` |
| Linux ARM64 Flatpak (experimental) | `3f9322bf3ce9c4f4032ff1ed622b7fbfabc9367acf1cbef191cf40aaa667facc` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077905586/artifacts/16660549169)
matched SHA-256 `457c0e31d827818bea47b56b20cdfb514b26451a7b795d0c16c0efbf904aa95b`.
The portable ZIP matched `7a919090eb62bae9b1464e4fe2f05bce974759b8b9601efabdef5678d5f73865`.
Use x64 ProductCode `{1988C3C1-1633-5582-A07C-D40FE72DA7B4}` and
the authenticated 0.2.2002 and 0.1.4 predecessors on separate guests.

## Reserved name control at 6fb3f711

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075588559)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075586581)
passed at `6fb3f71156456944769cf20107ff49a8e343a022`.
All [20 original archives](candidate-6fb3f711.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The [native GNOME tray checks](../status.md#packaged-gnome-tray-checks-at-6fb3f711)
passed. Repeat the [reserved name comparison](../status.md#reserved-first-import-names-and-old-profiles)
on the next x64 packages.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.2002 | `0bb96517cae93e8126844dc36536e1a4cfdad27041d52317f5ef8d7dfd16ccf1` |
| Windows ARM64 MSI 0.2.2002 (experimental) | `6968dbceee6f7e4b3d3e3f117f57e2849296bd2c49825e8066be293908e08ef5` |
| Linux x64 Flatpak | `e8baf0e9e88ddd11c1b7e656ccaee03702b935afd75fe267266f657a1776330b` |
| Linux ARM64 Flatpak (experimental) | `ee2bd6963c5ad0a7613c454d8c904c09be4d89bcb6d69ec3ba03a35553c9dcab` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075576958/artifacts/16660093394)
matched SHA-256 `b5b708a36b625d8a7de6de725a21200347c1660a7f9657d885fdb9b33f8fed55`.
The portable ZIP matched `b420857824f9306f01dfa16c8de2c9fe5993cf4508828b24983f64bca7aaed10`.
Use x64 ProductCode `{4A9A779E-5591-5EA9-B981-E17D092C93A5}` and
the authenticated 0.2.1996 and 0.1.4 predecessors on separate guests.

## Background startup control at b97c7ae0

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072751024)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072751012)
passed at `b97c7ae074d6597b6717e45e9852e2de5000a122`.
All [20 original archives](candidate-b97c7ae0.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed.
The [Linux imports](../status.md#packaged-linux-imports-at-b97c7ae0) and all
11 installed GNOME limits passed. The [tray startup change](../status.md#tray-availability-during-background-startup)
requires a new package on both x64 platforms.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1996 | `f98386d285e0a5e0dc10e8b8340836d8447e1cc6e85e7a3f7e9d9f49a73007ad` |
| Windows ARM64 MSI 0.2.1996 (experimental) | `0bbeb567ed39e6a463e260cb7415b55e6e734a59daa7f717f0c57e054d9cb359` |
| Linux x64 Flatpak | `10bdcfad312977013243d4f4b535d91c833a1243c6167137022d6e451eb2ecfb` |
| Linux ARM64 Flatpak (experimental) | `7d6adeeb19a6aa842a88de21ee906355279933fedee1f04f4833a100b318a12c` |

The [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072751019/artifacts/16659081969)
matched SHA-256 `5f0e4cc7df5fcff4b4db34e9d4250d3795dc2d5f26932cdb161ba4b6bb44cf2a`.
The portable ZIP matched `f18aa9221fa2c420d175a63b0e0a28c1e8f21e6000c198f749df42cdb33c12b5`.
Use x64 ProductCode `{4688EFD3-42AD-54CA-BF50-8BC638429591}` and
the authenticated 0.2.1986 and 0.1.4 predecessors on separate guests.

## Manual import control at 9c2f5565

The [Windows builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067672207)
and [Linux builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067672107)
passed at `9c2f55657fc4bab7fcbfaaf87162adfb2e9d042b`.
All [20 original archives](candidate-9c2f5565.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed. Both
process guards reproduced exactly. The [manual import control](../status.md#manual-import-and-crowded-data-directory-at-9c2f5565)
and the installed GNOME close latency prevent acceptance.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1986 | `fb3fc08be429a0ef9c63f6f9376fc8164523c01d2fe39ffc920620bdf3ae9c97` |
| Windows ARM64 MSI 0.2.1986 (experimental) | `219867fd3ba5c588337ccd07add8300462015efff16835d8e92a0d359c384649` |
| Linux x64 Flatpak | `895ddf26d11f0baaecf8240cb247f3283d8be101f203482710a36b49c6bc0b31` |
| Linux ARM64 Flatpak (experimental) | `baa22e79878e42e616678deba40bd479f1ebaf637539417b140b8264e151f82c` |

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067672041/artifacts/16656089810)
matched SHA-256 `ad4e1026d2ad54cce86bebec026f0b8c4b453193497302bb2dade65bf9814b38`.
The portable ZIP matched `c1cb3efb3e18e53d8fce11dae086428072c3cd5f505ac1a142831e890ca8960a`.
Use x64 ProductCode `{06134AC5-5660-59B5-AF5F-646E5CFB47EA}` and
the authenticated 0.2.1978 and 0.1.4 predecessors on separate guests.

## First registration control at 63f54660

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065229277)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065229293)
jobs passed at `63f546602b673800b9d31085280aeb6a538350cf`.
All [20 original archives](candidate-63f54660.sha256) matched Actions.
Both MSI inventories and both Flatpak reimports passed. Both process
guards reproduced. The x64 MSI payload matched the portable ZIP. Four
altered inventories failed. Independent x64 OSTree verification matched
the 13 installed files and nested notices. Use these packages to
reproduce the [competing import](../status.md#concurrent-first-imports-at-63f54660).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1978 | `6786a6978ede78a238076ec4f1b2ef572b7414b3e3c8393e23971d47acf52cb2` |
| Windows ARM64 MSI 0.2.1978 (experimental) | `8526aa2976ac6ff62241ae46afaa71206a4555f874d01bdf01489463902f483a` |
| Linux x64 Flatpak | `e2ee201b604042f383d39c4ca35d8c3b9caf909dca30ecadc106847144193f6e` |
| Linux ARM64 Flatpak (experimental) | `de56a44e07ce60e6101110e139cc0061d718a2c6c07fdcdb9983e9e2a6175bc5` |

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065288469/artifacts/16655823703)
matched SHA-256 `c941f0b9e9bd41d0ab16cbedaf54654b016dea86bd736773ce03680f019258e6`.
The portable ZIP matched `dda74bf5c5a36085a0df2adbca486fba20499ecdb571d073c7113fe08583ca12`.

## Import interruption control at dab7a4d5

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49061683255)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49061683254)
builds passed at `dab7a4d5637924fb013f96e0e300b31bbb11ae06`.
All [20 original archives](candidate-dab7a4d5.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed. The ten
portable x64 files matched the MSI payload. A missing file, altered
hash, revision mismatch and repeat digest mismatch were each rejected.
The [two new interruptions](../status.md#two-further-import-interruptions-at-dab7a4d5)
rule out using this set as the release candidate.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1965 | `3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce` |
| Windows ARM64 MSI 0.2.1965 (experimental) | `7809ae3b16567cb60e5ed14de9431b9ffeb643af3b58fd8f0fcf296db7487d37` |
| Linux x64 Flatpak | `0e3709d3657b3a9a2f35110b27c88c185aeecd703848f7022347664665e6f745` |
| Linux ARM64 Flatpak (experimental) | `480c638ad42365acef702bb20ad20a3b2d701370b8a899c98ea0736786ad18d8` |

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49061683222/artifacts/16654696301)
matched SHA-256 `64c35eac253a8cba097f03fdeb2c7a6e354cf87ecbbc3503999b792b7ecf37dc`.
The portable ZIP matched `3f5ac0af6bcea75c10fb265c882e1a905ce873cca226298662495fb2d8fc1393`.

## First installer with the Rust process guard at 77569b9f

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694082)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057693996)
workflows passed at `77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e`.
All [20 archives](candidate-77569b9f.sha256) matched Actions. The two
Flatpak reimports and both [MSI inventories](../../tools/rust-qa/prototype/msi/inventory.md#private-pair-at-77569b9f)
passed. The x64 MSI payload matched all ten portable files and refused
the four altered records. Retain the package as a control for the
[disconnected import](../status.md#disconnected-reservations-at-77569b9f).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1948 | `dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7` |
| Windows ARM64 MSI 0.2.1948 (experimental) | `b85edb400992eabaf9dc41aee18b0df794b5297f827efb64f018abefd67055fb` |
| Linux x64 Flatpak | `305da79db3d01f5a3f32e10697efe38b173a5035c6201d21d9f145d40d08e2f3` |
| Linux ARM64 Flatpak (experimental) | `ef4ed77484467e4cb611854e996c81e6cea6b8361818b1dfae48c971eecca6cf` |

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694160/artifacts/16652532096)
has SHA-256 `532f6add05c0a5c87c9e3bc6883f42ef235488a19370ba6018c714ec088bf4a9`.
The portable ZIP has SHA-256
`35cdd2a727718efb90d921b86c085a0c020af2f4d057722f9625eaf711a93922`.
Use the [Linux input archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057693996/artifacts/16652119149)
and the [three recorded digests](../../tools/tests/linux_replay_pins.py)
to check the portable archive, Flatpak receipt and bundle independently.

## Successor reservation packages at 0bbaf0d7

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49053375310)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49053375320)
workflows passed at `0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b`.
All [20 original archives](candidate-0bbaf0d7.sha256) matched Actions.
Both installer inventories and both Flatpak reimports passed. The ten
x64 portable file hashes matched the corresponding MSI entries. The
new comparison refused a missing file, a changed hash, another revision
and a different repeat-build digest.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1932 | `71a4e7207b58ae0f4fdc6a362bcfc5adfdd2146cf086ea1bbfffa190f27e0850` |
| Windows ARM64 MSI 0.2.1932 (experimental) | `7cdba468e0ba900e08e678f8b73fbe2c67cafcae445f60a0b495a507aea7c1f0` |
| Linux x64 Flatpak | `e8ba3f8693f253481081ac69cb8b14b9124623a58e903d221b73c7322cb9a3ca` |
| Linux ARM64 Flatpak (experimental) | `e0ab216c39e844cd9b0d28bbc689d3042766bee50f72398737330bc598bfef03` |

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49053375303/artifacts/16649894692)
has SHA-256 `ebfb6779e47e5e8b22e72d7127271096b94d30695436ba6c75bf3f59acb2dfdc`.
The portable ZIP has SHA-256
`f5630df13bd79f35d68e70aca6289d7bef6695c6a0b941538d096d37c859083c`.
The NTFS and UNC inputs passed local staging checks. Record actual
guest observations separately. See the [x64 Linux checks](../status.md#private-linux-packages-at-0bbaf0d7)
for the input archive and verified helper. The [independent Linux rebuild](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49053375265)
at this head reproduced the preceding `08551812` package.

## Legacy receipt control at 08551812

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49049565872)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49049565816)
workflows passed at `08551812640401294e09668d7d0e70f6f52bc3ea`.
All [20 archives](candidate-08551812.sha256) matched the Actions
digests. Both Linux packages reimported and both Windows MSI
inventories passed. Use this revision to reproduce the
[competing import](../status.md#a-competing-import-with-an-older-receipt).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1917 | `8d979ee491a11f464838afee7688b6302653cd77ba782b4cb561a587d6bb0f74` |
| Windows ARM64 MSI 0.2.1917 (experimental) | `625661fc43b8f6357c2f7cda8a14227fd2864915f25e43b89aa37f032efc4f3d` |
| Linux x64 Flatpak | `a38ab60588e35587c0dfe4d51827aee614fbe18bcfcf9a94f8831d326e441b53` |
| Linux ARM64 Flatpak (experimental) | `82a375a785646558b248e06a08aa6082382036ebe35147def1b9646795b57e4c` |

The [x64 Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49049565781/artifacts/16649541111)
has SHA-256 `a0af4eaec5e935588815f56903e2fa53386725cb7ff683de539370c4df52fc4f`.
The three harnesses contain the six exact NTFS test names. The portable
ZIP has SHA-256 `e5be00b4d0da88a2b51ef99ba4456fa9aca962db87c4a157e986626ab91f8078`.

The [Linux x64 input archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49049565816/artifacts/16649356631)
contains the reference digests for the tarball
`28ba831822c189ba623b7efcd2bb7bd9c7a44dc31061336f35537eb4789c336d`,
the receipt `0ba0ee5b9ff3c6eb9aa379eabe1ecf0349c7eac292cb8578609f41c69863125d`
and the x64 Flatpak. The host helper at `ab0b7922` uses OSTree commit
`72519c169a841384c8cd8baa1720f700b31a55ca866463c5c92e0bdda4cfb363`.

## Import controls at 448d53b9

The [Linux workflow](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49047051265)
passed both package builds, the isolated Immich test and both GNOME
jobs at `448d53b9d669cf6046438e48acc4ed4a20e4ef50`.
The [x64 input archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49047051265/artifacts/16648495572)
is pinned for independent reconstruction. Compare the portable
SHA-256 `045fe54acf1f0859759036b91a8a668544af3c593538b0461706b779e6ebae94`
and receipt `a4e172464b204ec718d89b76f1ef4b62ba120e8c33ad540f20214f9920a55ca1`
with the bundle below. The private host helper uses the original
OSTree commit `6b24399dc7c7bf1cd4dd661ec3f56b8f86771d0d724732947404673a12d6dbb6`.

The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49047051361/artifacts/16648420903)
has SHA-256 `231fc857d87a6b4f6fb016ea9ff7d01039eec671532c61806acd8fe6638f7853`.
All six exact test names are present in its three selected executables.
The [Windows package workflow](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49047051371)
passed both MSI builds and both inventories. All [20 archives](candidate-448d53b9.sha256)
matched their original Actions digests. The x64 portable ZIP has SHA-256
`cdb6e2af01f6223116a055ae246ce3b5008f27bc15610846e1d8eaf6553f32e7`.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1910 | `e2d2a832df39591c8ae27b81383c2b2495a4d8d5d3a451c49be884372b6c5079` |
| Windows ARM64 MSI 0.2.1910 (experimental) | `04726fb760f2207a4a126dadac79da185ee9e399cd14c04f50bb5f909ef43c5b` |
| Linux x64 Flatpak | `8e0147575a894bff273c1b1e212ef348f7c20f765167db92816b92c540ad363a` |
| Linux ARM64 Flatpak (experimental) | `70be78c2c4b0c826af4362df71db96d7c67c5a1d4dad3583dd97a2c8e68df97b` |

## Repeated graphics recovery at 485cd259

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49046138464)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49046138393)
packages at `485cd2594085c51d0c252f498138a4a43b3eaf83` predate the
WPF admission change. All [20 archives](candidate-485cd259.sha256)
matched their Actions digests. The GNOME editor survived two independent
graphics incidents in one session and passed the second guided import.

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1907 | `e3081753d673b111e3141e48497ccec81f18a1bf4838c9d9874c481c80137e69` |
| Windows ARM64 MSI 0.2.1907 (experimental) | `17467fa2568d5494b428b9286135f9eb8c78287a49624542cba7543b8598ad1a` |
| Linux x64 Flatpak | `5402b391e7d4baf3ad49286cc1000deddabcb1bc14b65b640b10643ad292cfea` |
| Linux ARM64 Flatpak (experimental) | `766217120d8951e80ee26ea5e5db1a70c055f831b9d4be8b7faa50eb82928f87` |

## Recovery control at bfeb00c3

The [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49043879168)
and [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49043879123)
workflows passed for `bfeb00c3d15cdc2024698ae82cc0d7e60430f3d4`.
All [20 original archives](candidate-bfeb00c3.sha256) were downloaded
and verified before extraction. Retention starts expiring on December 27 UTC.
The [Windows x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49043879148/artifacts/16646394229)
has SHA-256 `80b230c206cc1f925974e299a954d2c80a99f293136f85db576c8e82aa993c11`.
Use this revision to check the first NTFS alignment fix and to reproduce
the [second graphics failure](../status.md#two-independent-failures-in-the-same-editor).

| Private package | SHA-256 |
| --- | --- |
| Windows x64 MSI 0.2.1901 | `e5fc4f53250b15ad723b29724bc601088e9fa2d501df735b45d9f44178b92e7d` |
| Windows ARM64 MSI 0.2.1901 (experimental) | `cbcb12b3a17cc7028179488f4b74456bfc951b982d5d4781215313619b4a5e1c` |
| Linux x64 Flatpak | `6977cce6a7a5318cc54161f63ecd48b92193739212d044076ef2aa0dbd6a319a` |
| Linux ARM64 Flatpak (experimental) | `5d436d25dc8695e3367da9d3e547a6e6f74915e9209b5d95e2e94c21d61eef6c` |

## Replacement build at a531bdfd

The [replacement run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49039754185)
used `a531bdfd6b57fc6ccd0288ec58f2847142db4e78`. Both Linux package
receipts and downloaded bundles agreed. The x64 job failed during
namespace setup after the build. Both hosted GNOME jobs passed.
See the [local repeat](../status.md#replacement-packages-at-a531bdfd).
The [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49039754288)
passed both compiler, payload, linker and installer inventory jobs.
Check the [19 original ZIPs](candidate-a531bdfd.sha256) before extraction.
The failed x64 step produced no hosted Immich report. The local repeat
is separate. These private packages expire on December 26 UTC.

| Target | MSI 0.2.1895 SHA-256 | Companion SHA-256 |
| --- | --- | --- |
| [Windows x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49039754288/artifacts/16645172649) | `7b37d3febfb41bbbd8a00ac5a4431fa43c1a55b4569975acb0f9e9e7b6c4b591` | `5fc0f277e5679a6aa1da776a6e04f7306af5652fc3201bb69196f19fb67264c6` |
| [Windows ARM64 (experimental)](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49039754288/artifacts/16645367084) | `8c9ca9911898765d14df118686109100283d5875cdc2796a5e4348e3130e43d2` | `b2330d45836122731a3514f8ada530c817f172183d4a0412349b4815c24366d9` |

| Target | Flatpak SHA-256 | Build receipt SHA-256 |
| --- | --- | --- |
| Linux x64 | `ef401e5ffdefda580fad7abf8ba3373fdf342b31ba4f2eca940c43ef45661216` | `d76bc34d6012256eeca432f06c6468d45f5dfab83ba5e534d6a6c7142a244db3` |
| Linux ARM64 (experimental) | `8c4fbfce168d0d6ce4a83d487f0c3a01584a216526d98ae84856868983a9694e` | `2baff21671c81fb78b1760372b7295562beb4dbd343c632011e93f06f6d56f0f` |

## Original comparison packages

The four packages use [`182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d`](https://github.com/VoltKraft/immich-folder-watch/commit/182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d).
These are short-lived test inputs for [isolated native checks](candidate-checks.md).
Keep the Windows Server 2025 x64 VM and the Linux x64 GNOME account
separate from production. Both ARM64 packages are experimental.

- [Windows build and inventory](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236)
- [Linux build, reimport and GNOME jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318)
- [Acceptance status](acceptance.md#candidate-build-evidence)

## Installer files

This table applies only to the [original comparison at `182d21a4`](#original-comparison-packages).
For another build, use the section for its exact commit and architecture.

Verify the downloaded Actions ZIP first. Extract each archive into its
own directory. The digests below refer to the inner files. On Windows,
use the final `private-rust-msi` archive. The intermediate `windows-linked`
archive lacks the verified companion. Keep that companion and the build
receipt with the installer.

| Target | File | SHA-256 |
| --- | --- | --- |
| Windows x64 | `prototype.msi` | `667e1d660640c410482178618a04f8f83c7745282e398b2e062d9fd05700c170` |
| Windows x64 | `companion.zip` | `1f3ff4d76299bc3d87032d87fc123357a8a419e5c499ca0581bc38c1552194cd` |
| Windows ARM64 (experimental) | `prototype.msi` | `45af64fd23ade8b25590a8f1387f3e5ad340cf0ff37f98e798102791be7e5a35` |
| Windows ARM64 (experimental) | `companion.zip` | `10fcfa09f28de99981293687e3af7ddc25a5b83246aa03a502990050702846ee` |
| Linux x64 | `immich-folder-watch.flatpak` | `e929ab3d70ebd9ebf2d841dd279d3c1e7f9b4d6d8ff89c3b66ed9e8d5e89f840` |
| Linux x64 | `immich-folder-watch-linux-x64.tar.gz` | `b32341b8b740d0f217963ba171a928713ecd777223423aae62d189cb527f3ae5` |
| Linux ARM64 (experimental) | `immich-folder-watch.flatpak` | `7e7e8c1a0a27f24799c06232ee92e8b2adb34301ad2951d1445a538447ed5da7` |
| Linux ARM64 (experimental) | `immich-folder-watch-linux-arm64.tar.gz` | `697278f9763851fce41b29cab93032cdc9884550149b9b0b7cec1a292c3c2f2d` |
| Windows x64 | `immich-folder-watch-windows-x64.zip` | `158e70b79fc452e2dc072210a6c215c0a1823d7424f80696461d66bd8316841d` |
| Windows ARM64 (experimental) | `immich-folder-watch-windows-arm64.zip` | `5ee70f120d0d2ab28c465ecd86eb346372d531bb445189e22018fba844113341` |
| Linux x64 | `job-notebook` | `19cd692d35924e8bf18737ca86a52d5f3b03da041c5d1ae5ad520ac190d6a0e4` |
| Windows x64 | `job-notebook.exe` | `52275269be01210467e09178d59f7cad2e5533f84ea2f326767f9a56258a16df` |

## Private Cloud test copies

The following local ZIPs contain unchanged Actions archives, a checksum
list and staging instructions. The Windows copy includes the MSI, payload,
compiler and Job Notebook archives. The Linux copy includes the Flatpak,
portable application, Job Notebook, Immich and GNOME reports. Its
`control/` directory holds the separate [older Flatpak for the update
trial](candidate-checks.md#linux-x64-with-gnome). Verify that ZIP using
the older digest in the checklist. Download the
source archives separately for disconnected reconstruction. Compare these
outer digests first and check the contained ZIPs against the list below.
The copies are temporary Cloud files under
`artifacts/rust/prototype/182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d/handoff/`.
They are not published downloads.

| Cloud test copy | SHA-256 |
| --- | --- |
| `ifw-windows-x64-182d21a4-private-test.zip` | `d76c24be68ca1a9d1f2608f7160a088b492beb3b09d0f0d2ae6ba75f75ae0cdc` |
| `ifw-linux-x64-182d21a4-private-test.zip` | `6c6bae07488a90c9cbce3eaf576da3226e5fd7a02ac6cbb834e43f4ec58b9722` |
| `control/ifw-windows-x64-cf96c667-control.zip` | `45b2b9ae018606951a0389c6eb9c37e672c78958d0d5d7e6bef9e0619616dfe1` |

The Windows control is a separate, unchanged [Actions ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16626400546)
for the [private MSI upgrade](candidate-checks.md#repeat-the-private-msi-upgrade).
Use `control/SHA256SUMS` from that directory. The two test kits are unchanged.

## Original Actions ZIPs

The links require repository access. Retention is 14 days. The earliest
recorded expiry is 2026-12-26 17:17:43 UTC. Each name below has
`-182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d.zip` appended on download.
Use the [checksum list](candidate-archives.sha256) in the download directory
with `sha256sum --check --ignore-missing candidate-archives.sha256`.
Confirm each intended archive appears with `OK`. The command skips absent
files. The recorded digests identify the originals even after expiry.
They cannot recover expired files.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| [desktop-consumer-windows-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628990979) | 4795571 | `51ba6ce08ff639b297dfcc680b3fdb35369eff14545df69a1d9f0d38dbdc3cb1` |
| [private-rust-msi-arm64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16629506509) | 31936843 | `cc89e48ca95a3ddab562686c8bb2fe6da63e21fe98a13d18b6bb61ee3f585f5f` |
| [private-rust-msi-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16629685385) | 32809961 | `9c08cd2983f6e7fa8f770527f2dac81ca47bce3cfaeeb6fca06d9ff654980421` |
| [windows-compiler-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628976813) | 24251819 | `1375013d056fa65528c7492952b5b160f63e102dedc8b2d0b8a7273baf02b167` |
| [windows-compiler-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628303828) | 25084469 | `1d04d709a88596d0981f00ff21f1d406213803ecae7147420a4c3c9e82940300` |
| [windows-linked-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628704741) | 22058991 | `ac05567f628cb3d63506919fca55278c0ed69bfb3bd421fc59343b1d023768d7` |
| [windows-linked-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628814056) | 22932103 | `15a3ecb59be42fcebe2d776cce47c5c165876a6e8f35a3ee5b56d35324746d39` |
| [windows-payload-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16629186877) | 24721713 | `d104f9eb3fa42e2fcb6e46ff20377b9654b2bd26c8f804211dedcd41dcbe680a` |
| [windows-payload-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16629027842) | 25640572 | `a4217e3f833283e6cd8a242857fd2de11bab93dddafb5565046cfa01db62de7d` |
| [windows-x64-sources](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733236/artifacts/16628933352) | 209793356 | `1ec21773f054586459c2aade67124dfed5da7a60b6f433fbfb9aea847ad6ab83` |
| [desktop-consumer-linux-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629166099) | 7977269 | `adf9c320d52c505ad7d089a95bdbb313e42c66ce9159e1dec475e230fb5e3320` |
| [rust-flatpak-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16628663231) | 20436814 | `1477c5d86a50421d021322e1387baf73c46889deb7893ba8a7239c603cf313e2` |
| [rust-flatpak-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16628627478) | 21648771 | `85b77f587927f1363ea70d71dbf87d41c4b6241dc35e5fb4f8111e9c4554e754` |
| [rust-gnome-flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629221401) | 1555 | `ecf4b253b7e0eeaa75f06e7bff6add000d967acb398441c1a0c7681465631697` |
| [rust-gnome-portable](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629136407) | 790 | `11a9728f7b42a58d84fb613b3197c59295a28d1ca6c9ebbb0d92bbcbea291ced` |
| [rust-immich-linux-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16628293844) | 2668 | `5b035e01bc98e4a76b0f5018991a3c137bdc4706771f58fa5bbf79e7e7fd361a` |
| [rust-linux-inputs-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16628658281) | 117433164 | `913ae5cb31e0fa9681eaef75faf8b8a6d56f146a7160ed59a9e4d4a7aedd4cf0` |
| [rust-linux-inputs-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629250490) | 117434502 | `9f8e14848a10a0f43e159c39556e572d3974bc9fb683b95ce8840b4af8146676` |
| [rust-portable-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16628787430) | 28635056 | `ee6a539b31a64cb38f4ab8a3411772553fd2520e5030498ad80f67e5776e7cae` |
| [rust-portable-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629020869) | 29756115 | `86dc58d0e2f1643a9675920e4a64188e02d164f7f9e7a388b16a6c00683b355b` |

## Linux x64 archive reconstruction

The [reconstruction at `97ef83ce`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49011309039)
used only the [original x64 source archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629250490)
for the project and its dependencies. The pinned Rust compiler and native
Ubuntu tools were installed before entering the networkless namespace.
The rebuilt portable archive, Flatpak and receipt matched all three
candidate hashes. Flatpak reimport passed.

Save the separate [comparison ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49011309039/artifacts/16633530328)
with SHA-256 `43901e021f5f56df7a071df063534850fedc74d6a22f00cd94838886a1607cb8`.
Its manifest lists all six inputs and outputs. The two native package
lists each contain 1,225 lines and compare byte for byte.

| File in comparison ZIP | SHA-256 |
| --- | --- |
| `SHA256SUMS` | `635a0ca14c6569e8f578eaaca190a22a2dee9ae7cc229e7aeec743decf7fa1ec` |
| `native-packages.txt` and `replay-packages.txt` | `b4f50ecf7b8a50c4a82a4e7f8b7650e1f2686372933ab4942aae4845a904f141` |

## GNOME replay receipts

The [independent Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660)
used the `c131bf72` test driver with packages built from `182d21a4`
and the `cf96c667` control. All six package digests matched before the
desktop trials. The links below identify separate Actions ZIPs, outside
the original package checksum list and the Cloud test copies. Save them
before 26 December 2026.

| Report | ZIP SHA-256 |
| --- | --- |
| [checksums-candidate](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660/artifacts/16629544154) | `9c1622937e879dd18f17a68718a47ad62f0fb97c37f372807ba70ee0f8bb0162` |
| [checksums-control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660/artifacts/16629857855) | `d1ac2520d78a6d17d58f5cf369dbfe0a8ef1287117141be67304462ffa27407b` |
| [gnome-repair-portal](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660/artifacts/16630601520) | `f0b9a28c4affc82f2244163a29bfa9ca6055c24694f4cb2424f8fb99aa43b0eb` |
| [gnome-three-modes](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660/artifacts/16630243608) | `e743daa59be34fb5e574fc2af6b5a0d9e926b9bf53d6c86b1211cced184ee147` |
| [gnome-update](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660/artifacts/16630536648) | `75c0fd377157fdbb6222b409cece3fa4427779b2f49e6e881da69719d8c37dbb` |

## GNOME package rollback receipts

The [replay at `062a5b08`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375)
used the same control and candidate. Both package checksum lists and both
Flatpak build receipts matched the previous run byte for byte. The update
report includes the extra rollback, upload with the earlier editor and
return to the candidate. Keep these ZIPs separate from the previous reports.

| Report | ZIP SHA-256 |
| --- | --- |
| [gnome-repair-portal](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375/artifacts/16638227057) | `33c7de09304290e9b63ea91b567181c10e14d088162c71aeb01424807b7c567f` |
| [gnome-update](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375/artifacts/16638187409) | `0dcb096247960c63e80d585f6c05ffaf7db8c2f35d171e2af6fd25f400810d9f` |
| [checksums-control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375/artifacts/16637832357) | `898deb7fc0b86f08f9222d7f754bf571d49d5c41b756cbb24c667370ff806a1c` |
| [checksums-candidate](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375/artifacts/16637779344) | `3d80ce2b10ee16b9cfc072a4c5c97fcca069b6f6ea56ee74543162201bfde958` |
| [gnome-three-modes](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49023435375/artifacts/16637364878) | `d46bab4e5fad35030aa1efe98e449a4f24eb85a2aaef3ea590df20e52d464f75` |

## GNOME rollback after grant repair and deletion

The [replay at `9fc690a0`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443)
reproduced both previous checksum lists and both Flatpak build records
byte for byte. The ten-session update trial used Immich 3.4.2. The last
two requests in the transfer log are verification reads before trashing
the synthetic original. Neither package switch after deletion transferred
any media. See the [rollback observations](../status.md#gnome-rollback-of-the-private-rust-package).

| Report | ZIP SHA-256 |
| --- | --- |
| [gnome-repair-portal](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443/artifacts/16640440596) | `5923433d25c7b6019bf363e80979064778220bce2f20fff34bfc60d740d34f44` |
| [gnome-three-modes](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443/artifacts/16640415934) | `0aa301e5239743fa3d1762535424a3374262f944aff89bfbd4a5113514fa2927` |
| [checksums-control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443/artifacts/16639704158) | `666d1d6499ed2842afd61081995892ecd130f788f7a3186ee63d0c3080340ed9` |
| [gnome-update](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443/artifacts/16639639567) | `31749174145e93d41fdcac1bbcd566115e8edd5b7fa8ae88868f57b56d38d78d` |
| [checksums-candidate](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028016443/artifacts/16639209294) | `6c64efd30014ae33a9792db2b5d1beb9b11a1ff3dde6368b1254cd126a2affea` |

## Signed desktop and portable Rust profile

The [portable trial](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028659353)
at `91a23dda` used the archived Linux x64 package. The [extended trial](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49029206875)
at `0e2592ec` repeated it and added a separate private same-ID update.
The two `receipt.json` files agreed on every field except the digest of
the underlying session report. In `updated.json` the Rust commit and
bundle digest matched the original Flatpak build record. Both trials
verified the same editor and worker as the three-mode replay. These
tests use a loopback API fixture. No user profile or session log is
included in either archive.

| Report | ZIP SHA-256 |
| --- | --- |
| [Portable import](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49028659353/artifacts/16639957987) | `dd0bc3e447a7a16202de81d95a99cec33a6098f1e13ee71b5229e2224ec0ca82` |
| [Portable import and Flatpak update](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49029206875/artifacts/16640002880) | `7e40e0d3cf8a6c8a8a97fce82abac48df4dc6dc9871256acb436e5ea3442e43d` |
