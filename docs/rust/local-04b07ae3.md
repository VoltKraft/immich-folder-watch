# Private package checks at 04b07ae3

[04b07ae3](https://github.com/VoltKraft/immich-folder-watch/commit/04b07ae3bc045409d0c16af98aebc5d40e0700a6)
adds the [restart guard](local-45924d7e.md#guard-against-a-stale-restart)
after a detected loss of SQLite files on Linux. Keep these results
separate from the [four retransmissions](local-45924d7e.md#restart-with-both-sqlite-files-missing)
on the excluded package. The Rust tree is `08515ba2efaef6281dbbc01ccbda052dd7c13f12`.
The private build uses first-parent count 2812. Both ARM64 targets
are experimental.

## Source and build checks

The anonymous Git fetch recovered 3,754 paths and the expected tree.
The checks covered all 486 original inputs and 14 modified archives.
The [CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51712306817),
[ordinary Ubuntu editor](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51712297975),
[Windows ARM64 editor](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51712298064)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51712298005)
passed. Four private VM jobs skipped in the public repository.
No package evidence comes from these skips.

| Record | SHA-256 |
| --- | --- |
| Early project pack | `fe2c82c154c885b49ca349d22be708997e3c20043ef5bccbdb237f243db1f983` |
| Build inputs | `8f2b1caa2dbb55d72ed9038739ea8b9b449bbb1c152121da8deb7ea2930e70c5` |
| Worker sources | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

### CodeQL coverage

Both [CodeQL jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51712306820)
failed. Linux matched all 254 file hashes, 40 queries and 20 security
rules. It reported the two [Digest proxy findings](acceptance.md#linux-digest-proxy-findings)
for MD5 and SHA-256. Windows produced SARIF without alerts but the
coverage check stopped before generating a summary. It expected
`displaced_wal.rs` to be active despite the Linux condition in
[initialization.rs](../../rust/crates/ifw-persistence/src/initialization.rs).

At `32ec6854` the local reader required 229 active and 25 skipped files
on Linux and 220 active and 34 skipped files on Windows. The regression
test failed before the change and passed afterwards. The two original
CSV files passed the corrected check and each SARIF extraction list
matched the same 254 Git paths. This readback cannot establish the
missing Windows database source comparison or query inventory.

| Report | SHA-256 |
| --- | --- |
| Linux SARIF | `20cea4a87bb3a1fcb31d1d97c956e559e9065a46c09044b4e8e6c41767126492` |
| Windows SARIF | `dd1b159012fe105872c9a78377d929d117cc0fdb4442596f263854708da8cf8a` |

### Repeat CodeQL scan at fcdb686f

The [repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51716822751)
passed on Windows. The [CI checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51716822801)
also passed. Both CodeQL archives matched their service digests,
the Rust and YAML trees, all 254 file hashes and extraction paths,
40 queries and 20 security rules. The Windows report had no findings.
The Linux job failed on the same two lines in `digest_proxy.rs`.
This scan covers the revised observer and test tree. Keep the
earlier partial Windows report with the package revision.

| Repeat SARIF | SHA-256 |
| --- | --- |
| Windows | `6663f82a8dfdf0feeb39d3b41579b11f969bb991bada706e5d289e0809bdc83e` |
| Linux | `40825f374551e2d97db5090427724b8957b837991303fadd8a62b47469e908c1` |

## Local portable tests

The [offline checks](codex-cloud.md#portable-regression-tests) ran on
Linux x64. The first isolated portal test failed when a message lacked
a member name. All 100 repetitions on the same executable passed, as
did the complete repeat of both isolated cases. Including those two
cases, 135 editor tests and nine Notebook tests passed. Four TLS tests,
36 Python tests and six loopback checks passed. The history control
regenerated expected values for 320,000 rows without opening a database.
The private bus warned that it could not add an inotify watch.

With the mock listening before requesting its name, all five unfiltered
trials received `NameAcquired` first. The original failing message was
not recorded. At `52799246` the mock listens only for method calls
before claiming its name. Both controls passed the 134 ordinary editor
tests. The filtered mock passed all 100 isolated runs. The production
request and the installed viewer tests are unchanged.

| Record | SHA-256 |
| --- | --- |
| First failure | `79f52ad53ae7419390f957e30b18e81e58caf024151337b2133208746e6d3ca5` |
| Original repetitions | `1c2db955f30dedc1871b30907a6c8f3df84746ecb396ec0e682a0b3ab2e1028b` |
| Portable checks | `80f7cfb29fe44a97a975ef2022a19388954e923a3f0f238679e35055012aa590` |
| Early unfiltered listener | `e8d56008f28fa4e8e970db2460562afd87aa0d916625232fcb24fc5e01039425` |
| Early filtered listener | `ee34fc95827bf246ce94e49bb79ccf0af7c648d6d397286bf14c4f9a19f50328` |

## Windows portable packages

The two x64 assemblies from one compiler pair matched. The reference
check covered all eleven files and 1,649 entries in the notice ZIP.
The starter receipt is reconstructed. The [operator prerequisites](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
remain open for a complete Windows build. Neither MSI is available.

| x64 input | SHA-256 |
| --- | --- |
| Portable ZIP | `27d1ad636c4ad317de9d7bee60698b6125213a23f68e63ce139f63141e210eec` |
| Editor | `d33e8ef16dd62f5d1e5b23b90717891ea3236c0a88e1aa54c0ee3eb6189f4dec` |
| Worker | `7c67443412fa7537765d097d989646163b5a6c6d95cf61650599df4d618e1a8f` |
| Receipt | `c63c1cce3a78169d1a0538b74662862e660c40f8f158f0245d937173fffe545e` |
| Portable check | `daa0bb35abf73b4101408d99b4e256497f2ae145089ce08bdb9d5df60fa2c611` |

The experimental ARM64 ZIP also matched its second assembly. Both
portable comparisons passed separate readback. The Linux MSI
preflight checked all ten inputs, both recipes, two historical
controls, 48 tests and four rejected receipt mutations. A second
read confirmed the original report. This comparison did not execute
either Windows application or bind an installer.

| Private comparison | SHA-256 |
| --- | --- |
| ARM64 ZIP | `b69cc7c9d9a31b07d89c635e606bbb727e22b0b3528802a674e06b1acd37c241` |
| ARM64 portable check | `4a2bc8e62204d93e28903c3eda6b135971b3dd9141a5c04a4be5df24c9a423fa` |
| MSI input list | `4e0df225856785b640d82d7835e7f6dbebb2735247ead1eafef11530813aa642` |
| Reader checksums | `6eb470852f73b3b573ada9fb7b49902c1ce379ff34608dfd40f4550a3387334e` |
| MSI preflight report | `b784c1b389e3acc3ae2d4ac304dee9e74148e6398ee6f798a32adba7255bbae2` |

## Linux x64 package

The first Flatpak import matched commit
`fc3c3df87f574d3018311622fdcaf09a40b1dbe23a9a8b03e28b13dfdcfceb62`.
The 20-file comparison matched the portable and extracted programs
to the Flatpak build receipt.

| Local input | SHA-256 |
| --- | --- |
| Portable TAR | `a807dc330ed997b2d717d135e997de921bd88aeb155aecc5aa93bb0ad98dc480` |
| Flatpak | `8864e32758dbfc4006d492c4ef60e5c7557885fd0cf73de11217dc7317fa8f2e` |
| Flatpak build receipt | `202b11be7f6b26f6540cbac5a792bbafb9bdd2abadaa47e2a8d44d3bc2c1a56c` |
| Editor | `4c8ffd3018e72cdfa0d6ce25f5d569fafd5ec8a6be91cabc43904523f79b4ab9` |
| Worker | `952b6ea43d381d692a96a9c922789a543b3de91ab42f8674e231fbda55d26cd5` |
| Native test inputs | `62d25c311d4bb51f8575a8d48c5cabf1c1d26ac1562f3980236f507eb9dacde8` |

### Restart with missing SQLite files

The [packaged worker](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
passed all 16 cases with `--separated-pair`. Each private peer
received exactly one upload. Both stop modes returned an error
when the WAL or its index was absent, copied or replaced.
With both files missing, all four early retries refused access,
including the attempts that started directly with a scan.
The marker and the original data survived. Each recovery copy
matched the sealed configuration and database. A byte copy of the
WAL still failed admission. Restoring the original files recovered
the clock and the next scan reported one unchanged file.

The schema checks covered 63 profiles, including 42 required refusals,
139 database states and ten shared index observations. The separate
close and checkpoint comparison used an independent .NET reader,
228 inputs, two mount refusals and eight recovery cases.

| Check | SHA-256 |
| --- | --- |
| Shutdown observer | `b2428ff0e2a4d2d9726199a966da36e4bc4c3f662b05983e7335097adc2393b9` |
| Sixteen results | `f95fc5d7756e6a38bf278e90a3d3257d8071b3cf7a447020ba4ed85cc9edefe2` |
| Schema review | `8526bb895a72753fdd5fe203eb491245b825dfc683369f3282fff2149025f79f` |
| Schema checksums | `cdf17cdf61bb107af37517952a0a7f82da46034e0460df892f515161550511f3` |
| Close and checkpoint checksums | `d04f0bbacf991edf09ee9b8f135883a7404a8cb5b636f94b8d270d80b26e4136` |

### File loss during a busy checkpoint

The [x64 observer](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
held a SQLite read transaction open. It checked the worker PID and
exclusive byte lock at offset 121 on the same open index before and
after moving the files. The Unix VFS in the locked `libsqlite3-sys`
0.40.0 source uses base 120 and checkpoint index 1. Its SQLite source
matched the offline vendor copy. An initial ordinary stop handed off
the live journal without taking that lock. The three extra cases
therefore use `watch --checkpoint`.

With the files in place, the worker reported a busy database and
left no recovery marker. With both files moved, it reported an
unconfirmed close. Both the scan-first and description-first cases
blocked retries, verified a separate recovery copy and rejected a
byte copy of the WAL. All three cases left one extra backup before
the failed truncation. No checkpoint was acknowledged. Each final
scan found one unchanged file with the original clock and no second
upload. Both workers also reproduced all 16 earlier results exactly.

| Input or result | SHA-256 |
| --- | --- |
| SQLite source | `0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52` |
| Updated observer | `64635c7c484497e207b794275c531cbace119777b5ba8132c4738355a85fb682` |
| Nineteen packaged cases | `882b7fae6df1acc633bff0aa23e95023dd9980287b6897135dcff62f3b582c53` |
| Nineteen debug cases | `5d22ba9c1f2e73e7b7381d275d5f3325ea2184aa714d3306f251aaaeb0322fe6` |

## Offline Windows x64 reconstruction

A separate Linux namespace rebuilt the editor and worker at the
original compiler path, then assembled the portable ZIP twice.
Both inventories matched byte for byte. The reader compared all
eleven members, 1,649 notice entries, four compiler outputs, two
program links and five digests. The native starter receipt remains
reconstructed. No external recipient participated.

| Comparison | SHA-256 |
| --- | --- |
| Both inventories | `365df6f5646c0aa96f4daf189a45c7ad7e7e9185c6e95035836abb415441fadb` |
| Comparison | `91cbca70e91ed8c2b094b3e896b5db15209363d46c9847a37acdfc49a8ded268` |
| Final checksums | `5772a009a8dacf4e07b4ecde57c5b0c4e0bff19da60a1db89b26c7d198b53147` |

### Windows desktop inputs

Two independent copies of the ordinary build cache produced identical
graphics diagnostics and compiler records. The reader checked 162
compiler units, 43,464 archive entries and three extra imports.
The host ran 82 tests including the sign-out script syntax check.
The two additional native snapshot tests passed separately on
local Btrfs. The [22-case preflight](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
accepted the real diagnostic, original NTFS kit, video and local
Docker inputs. Runtime acceptance remains open.

| Check | SHA-256 |
| --- | --- |
| NTFS inputs | `72288918a9b328f2d7056b10cde3242d718410a4862de88d3e77daddfca13597` |
| Diagnostic editor | `0f84831bdb2dbb20a7742fccbfc9885bcf038087ac83ea2419a81139d471c628` |
| Diagnostic compiler | `863667c3b3a99179e6c3cc4fdbf664f5fa7f7d8b87854e81e18f095692f62a60` |
| Diagnostic comparison | `bbcc15586f2bcb147a05a68b4d10f5ad9713e286194e56f73645ad9206e63620` |

## Fedora login inputs

Both [offline checks](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
authenticated the Fedora Workstation medium and the two signed
runtime exports. The ordinary and held-upload inputs matched on
27 shared records. Each had its own trial identifier. Only the
held-upload check added the guest driver and four source files
compared with `d0e8d92e`. Both retained the original `00ef48f4`
observer and recorded `verified=false`. The three package tests
and 22 held-upload tests passed.

| Preparation | SHA-256 |
| --- | --- |
| Ordinary | `e86b056ca5883d2daa88406a395137f8d595d221d4b07ca31d7a0f64f4a439d3` |
| Held upload | `686c49920864a477d3500a753c92d7792615986e9d0fb8553d9e9d163ccd4947` |
| Runtime record | `4c749c8ccb76b941edf1a6ca440be45e0fa87eee83556b611a44b7bc12cedfbb` |

## GNOME restart and Fedora menu inputs

The [tray test](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
refused a queued restart after a failed close. It counted one
watcher start, one stop and one upload. After restoring the
originals the next scan found one unchanged file. Both program
hashes matched the selected Flatpak pair.

The host menu test failed with watch error 28 and exit code 1.
The [guest preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
checked the live inputs and the 15 drivers at the product revision.
All 32 host tests passed. The signed Fedora Cloud base matched.
The strict comparison covered 46,067 entries in `media-09`.
The seed inventory has 27 entries. The preflight left `verified`
false. Live menu refresh in the guest is still open.

| Check | SHA-256 |
| --- | --- |
| Tray result | `158e4dfdfd14f89aa77c4b83c91ec8f9cdaf872c4ff4890ab52e2110c9470cdb` |
| Tray verification | `f455142f6d3af05086cbd9b4d703c36f80d36415fffbd948e25b2299f864688e` |
| Host menu result | `0df6ddc8219ba163bda9d9d2e00e84b1cbbfda5626997f43ca8bbb6d851fb0be` |
| Host menu review | `2828d0c27fccf84a2e8358a1f10f03aa601263397b99343a2e58cbe140936296` |
| Menu inputs | `ba46fdeef65debe76a582370570ad069eca91208024680a32eaf67f1d9364392` |
| Seed inventory | `165fdc8ae8e9895be11d03081fa1f4497b27edbd373cea3230c121ec506caf2f` |
| Menu preflight | `4f29b1558bc72b28721194acf51ad66eab804b0bbc2a1f15530edb57d1cf54ff` |

## Offline Linux x64 reconstruction

The second compilation used a separate private namespace and
486 original inputs. The readback matched all 12 files and 15
combined profile outputs, including the reconstructed early pack.
The separate import comparison verified all four imports against
the same profile. A modified XML input produced distinct editor
and Job Notebook links with the expected marker. The reader
matched 290 and 286 compiler units respectively. Neither modified
program ran. No external recipient participated.

| Comparison | SHA-256 |
| --- | --- |
| Repeat comparison | `1e85cf4365660b9e66cae18af02b281c05e0447862d7764cf66649dda376086a` |
| Relink report | `78f628c3921871473011dc31facb2ac7b9c12ce845977501856e12fcd61ef141` |
| Import comparison | `63b3c13d2345b3f9727e27f39d68b87ce163365073c95b2958867aa23980365d` |
| Relinked editor | `45443baa7d6d3f3a5e7c7fad54c269be539a0e95ac801666ed5c16a88265e4dd` |
| Relinked Notebook | `940f3074eae7567196d8802d5c1edddbcc5948dffb46cb136869d27c82ded32e` |

## Experimental Linux ARM64 package

The emulated build used QEMU user mode 11.1.4. Ubuntu's
`flatpak build-import-bundle` emitted three GLib and OSTree
assertions, as in the [earlier comparison](local-45924d7e.md#experimental-linux-arm64-package).
The separate Fedora and emulated Debian checks and the readback
matched the 16 files, notice inventory and OSTree commit.
All three error logs from those checks were empty. This covers
the experimental package build. No local ARM64 runtime trial ran.

| Package or comparison | SHA-256 |
| --- | --- |
| Portable TAR | `3705815064bb06aeb380a9679b256aa1d2b412c4550c1247134fc49652a79a74` |
| Flatpak | `8a58e0edfaa60f41b67daf191a5c01e3196b94b32fdc48f3c17b38ea36752c57` |
| Flatpak commit | `0343598e727a6f31b4b9f8c71cfec87c56bc64b04f9767bc8f604aa82763b6e0` |
| Verification manifest | `279a9f16c849db92298ea6905e8dc74c4e7e386c49168a4b4490bd77ce035f10` |
| Strict comparison | `f9ecb2f0205fa908b474a2e48d841dd829092d6676b85eaa5c4e42d95688e5eb` |
