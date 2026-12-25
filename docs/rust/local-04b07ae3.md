# Private package checks at 04b07ae3

[04b07ae3](https://github.com/VoltKraft/immich-folder-watch/commit/04b07ae3bc045409d0c16af98aebc5d40e0700a6)
adds the [restart guard](local-45924d7e.md#guard-against-a-stale-restart)
after a detected loss of SQLite files on Linux. Keep these results
separate from the [four retransmissions](local-45924d7e.md#restart-with-both-sqlite-files-missing)
on the excluded package. The Rust tree is `08515ba2efaef6281dbbc01ccbda052dd7c13f12`.
The private build uses first-parent count 2812. Both ARM64 targets
are experimental.

Exclude this revision after the [return to .NET](#return-to-net-and-early-exits)
allowed a second upload. The checks below apply only to their named builds.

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

## Return to .NET and early exits

Exclude this revision. On Linux x64 the peer moved the original
WAL and shared index before replying to the upload. The
`export-for-dotnet` command still reported success and created a
copy. Restarting the source profile uploaded the same photo again.
The first control kept both files in place and sent only one body.

Four of the ten [paired trials](../../tools/rust-qa/prototype/worker_wal_export.py)
failed. In addition to the successful export, both HTTP 503 paths
and a broken scan output pipe failed to record the separation.
A rejected upload still needs a retry. The ordinary scan with an
accepted upload already blocked a stale restart.

### Worker changes and debug checks

The private Linux writer checks its pinned database before sealing
a backup. The command confirms closure before reporting a successful
export. The worker session retains the file observations through the
last accepted job. When an error skips explicit shutdown, the session
checks the observations under the original writer lock. Normal SQLite
cleanup remains possible after a successful truncate checkpoint.

Three regressions failed before their respective changes. They cover
an abandoned session, a backup after separation and a repair callback
that closes its own worker. The last trial moves the pair after the
callback closes admission. It covers drop, drain and panic, including
a continued queue. The callback is a storage test, separate from the
command tests.

The debug build on top of `eccb7c84` passed all ten trials. Five moved
pairs blocked all 20 early attempts. After the same originals returned,
the three accepted transfers stayed unchanged. Only the two rejected
uploads needed a new POST, both with a restored empty WAL. All 19
shutdown cases and the export queue check passed. Repeat with the
packaged worker and a new private profile.

Formatting, Clippy, 619 workspace tests outside safe-fs and 41 workflow
guard tests passed. Five filesystem cases initially hit the desktop
account's watch limit. All 78 safe-fs tests passed under a separate
user ID. Check Windows compilation separately.

| Private record | SHA-256 |
| --- | --- |
| First comparison | `fecf6cb4a5928054f69195756a40ca1b9f70444ea0a4ccffea531053ad973517` |
| Packaged failures | `c9a4cecb10b34611bd5f97c784624578b02bff410e1de29c8be70327c65a9bc7` |
| Rust patch | `7dea23b1eb428270903dfc2ddb82ad92f0fe704bb4e46913a8fa4185c701e356` |
| Debug worker | `d86e03da6d6cc9e1b4ce3fd82a659916a84c7da87a1600ca670678a9dda16319` |
| Export and errors | `12b80d55671ba6ce0432810c1909b042eb5029f3d813be9e61ac91c1a0dd6d7e` |
| Shutdown | `dbad94e4af0c7e1957b4e292990adc4f6305a314c6c32c38596fb5864dd99a5d` |
| Export queue | `a4caa83d893964f346c3d99f4aa4d2451d1711966bf6c736b68d71387f5c7bc1` |
| Evidence checksums | `48b9109aa4772bc96f578c17bb74f1b1807d71b543e9195fccbef1bf6e6503b3` |

## Linux worker and ext4 checks

The separate worker series passed 80 cases with 1,025 observer files
and no diagnostics. The largest history contained 320,000 rows.
The two ext4 power loss checks used six different boot IDs.
With the response lost, recovery saw the original row, then the
retry sent a second body for the same asset. The final scans
each reported two unchanged files and sent no further uploads.

| Record | SHA-256 |
| --- | --- |
| Worker checksums | `f6d537624e33404e3cfae75b79254c3db7327f58cc30d701eda4497f1062e42c` |
| Workers verified | `b4601089a3ce4305558e6f77e59814fc6a3c0229a0922d8d56d2f8de699c9470` |
| Largest history | `25c941cab20be4e97fcc523cf7b041bdd5d66e7acfc7c1c9d8c1ac044bc2888b` |
| Acknowledged | `ffceab05d960062970cb656ac23d31a27bb2acf31b5ac2ae806b997881cd2b51` |
| Lost reply | `e0aa2314c416dc2b4edc7fb6970634d9de069e6c55127dff879381262e8beecb` |
| Replay | `574fe9c345b159ae7da0fdc3b0a8fc93191c47174902b6b96dd534f3e01d4757` |

## Windows power loss before the upload response

The [x64 trial](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
used three boots on a fresh encrypted disk, 3,072 MiB of guest
memory and no network adapter. The ordinary WPF installation
created the original transfer and was removed. The host retained
the next upload and cut power 22.28 ms later, before sending a
response. The disk reported 367 flushes.

On recovery the second complete upload received a duplicate
response for the same asset. The host recorded one asset and
two bodies in all. Neither of the next two scans sent another
upload. The editor exited normally. The offline verification
reproduced the report after shutdown and removal of the temporary
guest. Keep the two-cut checkpoint test separate.

| Record | SHA-256 |
| --- | --- |
| Installation | `a06a8d42a468efc5733d8767c206600a1a0029d9f1614e1a708dbe5bce48bf7c` |
| Acknowledgement | `2e560d0cadb5c63704733d834e5ba9c532a5bfdb7c6d4cfb8bec48a6930dd4da` |
| Power cut | `5c0f53fcfc839bee21570f37a938c0bfe540cef64674318b0ea5675b3ff7471d` |
| Recovery | `e362fe35881a5fddc0b526c8230867c4ccc6adfe5d2267ad3ea07023fa8e9c88` |
| Verification | `aed07df50b20645569a8f0e0d609f9a71a804f70abf3177944d8f0e84d998348` |

## Four-target notice review

The four portable archives passed the [notice comparison](../../tools/rust-qa/prototype/offline/notice-inventory.md).
All 193 reader tests passed. The report lists 126 evidence files.
Its 269 open Cargo records cover 272 variants and 1,041 program
rows. The review matched 15,619 compiler files and retained
39 duplicate warnings across eight graphs. The SPDX documents
list 1,528 packages, including 1,006 with `NOASSERTION`.
Keep these observations separate from conclusions on redistribution
and the pending checks of the installed Windows notices.

| Private record | SHA-256 |
| --- | --- |
| Driver inputs | `5ade0cb0a11c57b780a61609a50c40367bd04d90b3adf3d9bf224251c0ccff77` |
| Report | `0b5615962026eeb67f0c6fa25124f6392e869e72372b0754a2ba22bc6263b243` |
| Checksums | `bc789e477f5e2f0f916f6f0dcb3dcd251438fbc41973a3261885969d09dffa1e` |

Across the four ZIPs, 7,159 entries matched the
[excluded predecessor](local-45924d7e.md#four-target-notice-review)
byte for byte, counting each target separately. Each ZIP retained
the same list of names. Only `NOTICE.txt`, `manifest.json` and
`portable.spdx.json` changed in each list.

Both Linux x64 links matched. The comparison covered 22 SQLite
files, 391 ring files and 12 generated assembly outputs. The four
Windows links reproduced the portable images. All three GNU-LLVM
import archives were rebuilt from sources. The final readback
matched all 40 inputs and 218 manifest entries.

| Private comparison | SHA-256 |
| --- | --- |
| Linux object index | `fa1e857f006ba26408e0dd0c93c79a7e09bd5eb9808b72b9558fab92a217783f` |
| Windows links | `f05a8c93d09c5cbca22b7400d39b6ff659d139277522f5021d5581dbba1af3d2` |
| Import archive check | `0758e856018bde23e99a3e99095deeb4cd1123732d7685fd3c92c0b5e31edba6` |
| Readback | `fd6beda0d628746c77b69f71061b780e666bb1f69728e5ff4dd9a0a427348cfe` |
| Manifest | `7d16550264c82c3f239d32cc211998ce446af4e0f1c439e80ed1011da5b335a0` |

## Partial GNOME checks

The first group completed 67 cases. The other 52 were not started
on this excluded package. The private review has SHA-256
`0909a5ef8b8a260ea443ec5f77a44a93ae6d317510c7496e259e3196b1aeb59c`.
