# Rust implementation acceptance record

Goal: [M-RUST-IMPLEMENTATION-20261114](../project.md#m-rust-implementation-20261114).
The brief owns RI-AC01 through RI-AC10 and the
[Rust release targets](../project.md#rust-release-targets). The
[plan](../rust-rewrite-plan.md) owns PAR-01 through PAR-10 and stage prerequisites.
This record owns the evidence matrix. A planned test, compiled artifact or existing
C# test name does not establish a Rust/native pass. Only synthetic isolated data
is permitted. The C# oracle is development tooling, never a candidate runtime.

The [owner's December 25 decision](../project.md#external-recipient-test)
waives the separate external recipient trial wherever earlier records
list it as open. No such trial was performed. The x64 offline builds,
independent technical reviews and evidence for actual transfers still apply.

Five [lost edits](local-20c5c34d.md#edits-after-an-earlier-upload)
exclude `20c5c34d` from release consideration. For the
[checks at 107e3955](local-20c5c34d.md#checks-at-107e3955), keep the
Linux replay, Windows portable builds and native installation results separate.
Four [edits during a mapping commit](local-20c5c34d.md#edits-during-the-mapping-commit)
also exclude `107e3955`. All results below for this revision are historical.
The [38ed921d package record](local-38ed921d.md) is historical after
[three more lost edits](local-38ed921d.md#lost-edits-while-reading-or-reassigning-a-mapping).
The packaged Linux x64 worker passed both earlier sets of six
cases with periodic and native inventory. Repeat them separately on
NTFS. The [desktop results](local-38ed921d.md#linux-worker-and-desktop)
include GNOME accessibility and graphics recovery. Installed resource
measurements, native guest trials and the release matrix remain open.

## Package checks at 55eead68

All four private package builds passed for 0.2.2930. The table
distinguishes build evidence from native acceptance.

| Target | Verified package evidence | Native coverage |
| --- | --- | --- |
| [Windows x64](candidate-artifacts.md#windows-x64-at-55eead68) | Repeated portable and MSI writes, offline rebuild | [MSI maintenance](#windows-msi-at-55eead68) and [watcher recovery](#unexpected-windows-watcher-exit-at-55eead68) passed. Keep the separate twenty media checks distinct. |
| [Linux x64](candidate-artifacts.md#linux-x64-at-55eead68) | Two builds, Flatpak imports, standalone rebuild and both relinks | [119 GNOME cases](#gnome-desktop-at-55eead68), [Fedora menu](#gnome-menu-at-55eead68), [signed snapshots](#linux-profile-imports-at-55eead68) and [worker recovery](#linux-worker-recovery-at-55eead68) passed. |
| [Windows ARM64](candidate-artifacts.md#experimental-windows-arm64-at-55eead68) | Experimental build and readback passed | Optional, not run |
| [Linux ARM64](candidate-artifacts.md#experimental-linux-arm64-at-55eead68) | Experimental build and two imports passed | Optional, not run |

The [source and package comparison](candidate-artifacts.md#four-package-comparisons-at-55eead68)
and [offline index](candidate-artifacts.md#offline-index-at-55eead68)
preserve the open license conclusions. The [Windows performance comparison](#windows-performance-at-55eead68)
passed. Complete the other x64 trials, including Flatpak maintenance,
rollback and Linux performance, against this pair.
The previous RI-AC07 and RI-AC08 results apply to their original builds.

## Windows MSI at 55eead68

Observer `bb779e01` ran the [clean installation](../../tools/rust-qa/windows-local/desktop-connection/README.md#install-the-successor-on-a-clean-system)
and upgrade sequence on a fresh disconnected Windows Server 2025 x64
guest with 3072 MiB of RAM and the system UCRT. The two original MSI
packages were 0.2.2862 and 0.2.2930. The reader checked all twelve
cabinet files per package and the [advertisement script](../../tools/rust-qa/windows-local/desktop-connection/README.md#verify-the-advertisement-without-assigning-the-product).

| Sequence | Returned zero | Expected refusal with 1603 |
| --- | --- | --- |
| Clean system | Direct installation of 0.2.2930, repair, removal | Downgrade to 0.2.2862 |
| Upgrade | Installation of 0.2.2862, repair, upgrade to 0.2.2930, repair, removal | Busy editor and busy worker in separate attempts |

The offline reader verified three uploads. The audit repeated after
the guest stopped and the temporary disk was released. The separate
[WPF trial](candidate-artifacts.md#wpf-rollback-inputs-at-55eead68)
used observer `f44c6cf1` for the fifteen media inputs and twelve
cabinet files. The [native return to WPF](#installed-wpf-return-at-55eead68)
ran in a second guest after this preflight.

| Private result | SHA-256 |
| --- | --- |
| Installation | `700b4b62e4e9576c55596b4f7931a12dc6c135f0c5cddbb1585f754843727928` |
| Native result | `9cc67651a090b7114c3b545f54c7bdf93d412ed67461194815911505b5a11bbd` |
| MSI verification | `4cba6bc95bf32bbc3e1712f8474d1e1554feee06d3755a89fbb08bbb4853ea3d` |
| Separate WPF preflight | `bcb2349edb3f4381b662712f04a86064acd1ace5c6a13150ae6971f4e935fcb5` |

### Installed WPF return at 55eead68

Observer `f44c6cf1` verified the [separate 3.0.5 trial](candidate-artifacts.md#wpf-rollback-inputs-at-55eead68)
on a fresh disconnected Windows Server 2025 x64 guest with 3072 MiB.
The installed binaries matched the x64 product. The package code and
version belong only to the trial.

The test checked installer rollback and refusal to import while the
shipping MSI was installed. The standard user then confirmed the
displayed source and destination once. Reopening the Rust editor
used the same profile without another prompt. Both displayed scan
counts matched the worker. A direct downgrade returned 1603.
After removal, reinstalling WPF 3.0.4 succeeded. WPF opened the two
existing mappings, uploaded a third file and retained all three
on the next launch without another upload. The independent audit
repeated after shutdown and cleanup. The test used synthetic data
and does not resolve differing Unicode selections during migration.

| Private result | SHA-256 |
| --- | --- |
| Native result | `b72b3cc47d305070c697145021fb622f9ee466a8eca541a88fa79b358e458e3b` |
| Host result | `ae59bf337c9048cf4f757b13e056b95efe80bcb97e1e16d7a4e36bb6490187b5` |
| WPF verification | `e4d21df7e0932138e1fb2e267fe991ff3d4681761a2083c19815ddd20bd9d39e` |

## Windows performance at 55eead68

The [paired comparison](../../tools/rust-qa/windows-performance/metrics.py)
passed all eleven limits. A fresh offline Windows Server 2025 x64
guest with 3072 MiB of RAM ran the installed WPF 3.0.4 reference
and then the portable Rust pair as a standard user. The private
runner pinned the new pair in memory. It retained the original
observers, workload and rules. Each application completed three trials
with two qualified passes of 100,000 files in 100 directories each.
The four transition values are medians of the three trial p95 values.

| Metric | WPF 3.0.4 | Rust 0.2.2930 | Maximum |
| --- | ---: | ---: | ---: |
| Startup (ms) | 1476.6943 | 369.0520 | 1772.034 |
| Idle Close (ms) | 12.7516 | 14.8670 | 22.752 |
| Idle Open (ms) | 15.4340 | 23.4802 | 25.434 |
| Scan Close (ms) | 40.3653 | 21.4251 | 50.366 |
| Scan Open (ms) | 33.8630 | 37.6986 | 43.863 |
| Hidden CPU (% of one core) | 4.2503 | 0.3110 | 5.251 |
| Visible CPU (% of one core) | 3.6270 | 0.1037 | 4.627 |
| Hidden working set (MiB) | 126.7695 | 72.0859 | 139.447 |
| Visible working set (MiB) | 129.1523 | 74.3516 | 142.068 |
| Hidden presentations per second | 0 | 0 | 0.067 |
| Visible presentations per second | 0.0663 | 0 | 0.134 |

The first launch ended with status 143 before a desktop receipt
or performance result. Its last resource sample was at 904 seconds.
The disposable guest files were removed after confirming the guest
had stopped. The input record, events, samples and log were retained.
The completed trial used a separate local service and a fresh guest.
Both launches required one Return at the Windows Setup boot menu.
The completed guest shut down normally. The storage counters were
unchanged and the verifier reproduced the report after cleanup.
The [earlier failures](#windows-performance-at-239ac522) remain
specific to the previous pair. This comparison does not isolate a
cause for the difference between builds.

| Private result | SHA-256 |
| --- | --- |
| Native result | `e9ba0e38a0177580937dba7916d45ee61ae3707cc3a247eee36624b1fd673575` |
| Host result | `01b05dff4bf62802485c1d06db5af3a84ab62d5ffcdd43e2c8d3ce410bbf7bc9` |
| Installation | `409c8ba737202059b0bb9414431a34fdf3c38c488af31b1e00ba737d93e3ea25` |
| Verified report | `90db0e2e32d7fe44d9bc05e6c1f480eba5f68c7f478a78bb152af58d468d23ab` |

## Private build inputs at 55eead68

The private product on `rewrite/rust` is
`55eead6822509b025979cf925052a50540d51928`, tree
`8e41ae1ff1ea16717f74ccab73cbed91a27779b2`, first-parent count 2930.
The early project pack came from a local depth-one fetch. Its SHA-256
is `aef75b9d093c3a655f36024ee3995fde3bbcd7cdba9236fd1a6c31a2a4417b94`.
A separate checkout verified all 486 cached inputs and reconstructed
the 14 modified archives. The originals TAR matched
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.
All 15 source review outputs matched the control apart from the
separate revision and source receipt. This establishes local input
reconstruction only. Package and native checks must use the new bytes.

The [GNOME desktop trial](../../tools/rust-qa/prototype/gnome_desktop.py)
adds a menu language check after the first editor quits. Eight observer
tests passed, including rejection of a missing signal, a different
sender, stale labels and a revision mismatch. Keep the older tooltip
results separate from a live menu language change.

The [Windows x64 build](candidate-artifacts.md#windows-x64-at-55eead68)
passed the package and source kit checks. Seven offline replay tests,
six Windows input tests and 84 selected desktop observer tests passed.
The [watcher exit trial](../../tools/rust-qa/windows-local/desktop-connection/README.md#restart-after-an-unexpected-watcher-exit)
subsequently [passed on the disconnected x64 guest](#unexpected-windows-watcher-exit-at-55eead68).

The [experimental Windows ARM64 package](candidate-artifacts.md#experimental-windows-arm64-at-55eead68)
passed the required build and readback. The x64 restart observer
accepted the original 0.2.2862 and 0.2.2930 inputs and passed 51 tests
across six modules. Repeat the [native upgrade](../../tools/rust-qa/windows-local/desktop-connection/README.md#restart-after-an-upgrade)
separately after the ordinary guest checks.

The [offline x64 replay](candidate-artifacts.md#offline-windows-x64-replay-at-55eead68)
reproduced the Windows package. Two independent builds of the separate
graphics diagnostic agreed on the binary and compiler receipt. Both
used the 162 expected compiler units. Each link checked 43,464 archive
entries and 39 original native objects. The [device reader](../../tools/rust-qa/windows-local/desktop-connection/device_recovery.py)
accepted both builds and both historical controls and rejected all
four mismatched revision selections. The NTFS input check reproduced
`1e9589dbe6236c45e36b71ac0aa7b0c5918469c616423fc9c2c2742e545cb410`.
All 69 selected desktop tests passed. These checks cover guest inputs
and replay only.

The [Windows notice comparison](candidate-artifacts.md#windows-notice-comparison-at-55eead68)
reproduced both archives and seven reports. The separate Windows
x64 [Job Notebook](../../tools/rust-qa/desktop-consumer/README.md)
build matched 155 compiler units. The workspace archive contains 43
test programs. Both matched the original product and toolchain inputs.
Their combined verification manifest has SHA-256
`e52b8ce894fa599ebfdc86b3216a0d1f38ecab23590463db090ce6a9ce3d6fc5`.
Guest execution remains separate.

The first Linux x64 build passed all 20 native input checks.
The [startup exit test](../../tools/rust-qa/prototype/desktop_startup_exit.py)
used the extracted editor and two synthetic startup commands without a
display. The sandboxed attempt lacked the first marker. On a private
local D-Bus session the editor waited for both commands, with either
one finishing first, then reported the window failure and exited with
status 1. This covers the failure path only.

### GNOME menu at 55eead68

The private host trial using observer `f4729067` returned status 1.
The export watch reported error 28 and GNOME timed out waiting for
the installed icon. The wrapper verified the record of this failure.
Live refresh remains unverified on this host. The independent desktop
groups omit this live grid check.

The [Fedora guest selector](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
matched the host inputs to the original x64 Flatpak receipt and
the fifteen guest sources to the product. All 32 offline tests
passed on the host. A sandboxed run had denied a local socket write.
The guest preflight and launch each checked all 27 seed files.
The private launch helper required 60 GiB free instead of 70 GiB
for about 14 GiB of temporary data. The guest retained three CPUs
and 4 GiB of RAM.

On Fedora, the same GNOME Shell 51.2 process saw the icon appear
after installation and disappear after removal. The export watch
returned zero. Shell activation before and after repair used the
same Flatpak commit and program hashes. There was one transfer.
The database digest stayed unchanged through repair and the profile
survived removal. This used `AppIcon.activate(1)`. The trial did
not include a physical click or a display manager login.

| Private result | SHA-256 |
| --- | --- |
| Host inputs | `38ff8700d94a658a57d88940c9cdeeb866b5436e68415d14a4dabbde7aaf9244` |
| Host failure review | `4baafb3976e3c45cc7d537d5fd8f9624434ab4fb8bce9da4efc68ca56d137cd2` |
| Fedora preparation | `077371bc32635fcb282227ac9bcfccf2417f1e39da2c8693fc49877b640c9201` |
| Fedora result | `72f78716b9e1f95c912599cdc3929149afd8f05cd8f5a28a200ecc4fb87ab17f` |
| Fedora review | `6efe37b5bc7360a8858d41cee29046a1d7c3464046c7347e36f495b0e7e8e19b` |

### GNOME desktop at 55eead68

The first queue verified 67 local cases and both portal cases.
It stopped with status 3 after the container group returned 1.
The first group of 31 has no successful aggregate receipt.
Keep that failure and the following checks separate.

* An independent read verified 26 cases against 582 original files.
  The logs recorded removal of the resources of 27 Compose projects,
  including the failed alias attempt.
* Four watch cases passed their separate user preflights and runs.
  The historical reader compared the observer with the product copy
  of `gnome_desktop.py`. A separate reader checked both hashes and
  matched the staged file to observer `f4729067`. All four reports
  then passed their case checks without rerunning the programs.
* The [alias trial](../../tools/rust-qa/prototype/README.md) stopped in
  the old `20c5c34d` editor before starting the new one. The desktop
  entry appeared while the checkbox still lacked its click action.
  Observer `9d3438ad` waited for the entry and the enabled, checked
  control in that process, clicked once and required both confirmations
  of the change. Four unit tests and the separate retry passed.

Two reads confirmed the same 100 distinct cases. A separate queue
verified eight installed cases, eight service cases and three signed
cases. These included a repeated warning, interrupted transfers in
both modes, a fresh Shell menu, a retired portal grant and direct
and installed handovers. The service trials used eight separate
Compose projects. Both the queue and its reader returned zero.
Two final reads matched the complete set of 119 historical names
without omissions or duplicates. The live grid and ordinary update
trials are separate.

| Private result | SHA-256 |
| --- | --- |
| First queue log | `553af22e42468431bdf0fddb8c8d42d6544d910800728651c3e7cd28cc0f870f` |
| 26 container cases | `3b1ea0ac5331b8acd08894eab8d3d5f7f7b14dc97ca3122f0074f4c2a5bcd0a4` |
| Four watch cases | `3f46b5d6330ab6a9249994fcf82b1df3a5f06184778da1c16ff2f03189069dde` |
| Alias retry | `448909402486e3d18a3c7c8cb4ea823ba43d2383655bf24c4fc1a200cfed9807` |
| First 100 cases | `be5530a589f481fa56efeeec064435088040c4ac0d61568806d3c6545a413d26` |
| Remaining 19 cases | `2b7400aefd6b27d3546b2cc3c98a34e740b392b260a7fa166ce7da1aab7f2045` |
| All 119 cases | `4cdc132b3a6c698cc1d9823b19f053e509b97eaa5b5763ac86af0412d5c07720` |

### Ordinary Flatpak update at 55eead68

The [ordinary update trial](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time)
ran separately from the 119 cases. The unconfirmed update from
`e2845a6c` to `55eead68` refused the scan. Signed rollback returned
to the predecessor commit and trust policy. The restored installation
had a new inode. The reader checked its new file identity against the
witness record. Both originals were unchanged with zero uploads,
downloads, failures or pending work at that point. The confirmed
update and return to 3.0.4 preserved four mappings over six desktop
sessions. The reader also rejected nine altered historical controls.

The private harness used the bounded handover settings of more than
8 GiB available at start and at least 5.55 GiB throughout, replacing
the earlier 10.5 GiB start check. The service had a 2 GiB limit and
no swap. Its measured peak was 1,353,015,296 bytes. The 130 samples
recorded a host minimum of 8,789,434,368 bytes available.

| Private result | SHA-256 |
| --- | --- |
| Installed trial | `0aa656b6bb6698d95465864b177a42092add900b1fbeab988d80811ecdf92604` |
| Verification | `975fafcaf2591ccf11832df125276a56ef2f906fe5fd4bcd4b79af83e4f2a445` |
| Resources | `6ff35be16d79cfc28e8e5a9c29977309e633441714b65900ac8b968d03d0bdbc` |

### Desktop reuse at 55eead68

The [Job Notebook graph](../../tools/rust-qa/desktop-consumer/graph.py)
matched all 35 first-party inputs against Git on both targets. All 369
external lock identities also occur in the editor lock. The compiler
records matched all six program images. Notebook added no external
features to the editor and worker pair.

| Target | Notebook packages / units | Editor | Worker |
| --- | ---: | ---: | ---: |
| Linux x64 | 235 / 286 | 237 / 290 | 149 / 169 |
| Windows x64 GNU LLVM | 138 / 155 | 142 / 162 | 148 / 168 |

Neither worker included a renderer. The same 172 source files as in
the [earlier review](#desktop-reuse-at-239ac522) had no egui, eframe,
epaint or wgpu references. Independent review covered 13 more files,
including the Linux presentation adapter and the Windows winit tray
adapter. The shared [menu change](../../rust/desktop-tray/src/linux/menu.rs)
now returns an asynchronous result. The product awaits that result
in its [status adapter](../../rust/desktop/src/platform_linux/status.rs).
Use the [product language trial](#native-preparation-and-gnome-checks-at-55eead68)
to check dynamic labels. Notebook uses fixed labels.

On GNOME Shell 51.2 the product stayed running when Notebook quit.
Notebook completed 40 batches while hidden with a sum of squares
of 22140. RI-AC07 still requires both applications together on the
local Windows x64 guest.

| Private result | SHA-256 |
| --- | --- |
| Source and compiler comparison | `4e70fd79e716ec8b3c779db64b8c0fe4593f2f69465c738d48e02a7c57bd4b5a` |
| GNOME Notebook result | `abaf73f272295bac5581aba8acd413cc9d534212c10b7db813bbb9232a9935fa` |

### Native preparation and GNOME checks at 55eead68

Observer `f4729067` verified sixteen selected GNOME cases from the
first x64 package. They include rapid Close and Open, queued Restart
and Quit, the busy main thread, restoration without a tray, pausing
during a check, replacement of the notification service and
[Job Notebook](../../tools/rust-qa/desktop-consumer/README.md).
The desktop case read menu revision 1 in English. The same owner
signalled revision 2 for the root and returned the German menu at
revision 2. A separate [SQLite trial](../../tools/rust-qa/prototype/gnome_quit_check.md)
observed one watcher start, one stop, refusal of restart with missing
companions and one unchanged mapping after recovery. Keep the
sixteen cases separate from the complete GNOME run.

Windows observer `85b4758e` verified eleven Desktop Experience
input groups and nine Server Core media groups. These ran on the
build host without starting the Windows programs. Keep the new
results separate from the [previous desktop trials](#windows-desktop-at-239ac522).

| Private result | SHA-256 |
| --- | --- |
| GNOME selected cases | `58a97832222585e835a9438d2f5eeb9c423c1ec1313080b8b35be0df75269008` |
| GNOME SQLite recovery | `816a14392210849943b75918211f83a98c0cc134f6bbc77e9bd4f92ccd613904` |
| Windows desktop inputs | `9be9ff0eede98b6f0bbbd4caabee7d2e40d15bf9c19ab20e1d41898bd1507d1b` |
| Windows Core media | `8052bd2fd117d7adb7758f79e5d1760fb4c1ac16bc8157b1c18c1e8533b316eb` |

### Unexpected Windows watcher exit at 55eead68

Observer `bb779e01` ran the [watcher exit test](../../tools/rust-qa/windows-local/desktop-connection/README.md#restart-after-an-unexpected-watcher-exit)
on a fresh disconnected Windows Server 2025 x64 Desktop Experience
guest with 3072 MiB of RAM and encrypted local storage. The test
account had standard privileges. After the first mapping committed,
the observer verified the original watch child, terminated it and
observed exit code `0xffffffff` under **Sync error**. The editor
offered **Start watching**. The same window started a different
watcher. The peer received each test image once. Both mappings
and the final account clock survived Quit. Settings stayed unchanged.
The host verified both guest receipts and removed the temporary disk.

| Private result | SHA-256 |
| --- | --- |
| Installation report | `b220ce2cc562ebdbb3c5398ac7c952a0fd84c73f6562bdea7ecd56656ac7770f` |
| Native COM1 report | `de683185ebf39db49a6ff422f86039d58a837b09a45664150ec9d2c8dd938b01` |

### Linux profile imports at 55eead68

Observer `089cf846` checked the [signed x64 snapshots](../../tools/rust-qa/prototype/shipping-handover/README.md#import-the-archived-signed-worker-profiles)
with the extracted worker in an isolated Linux namespace. Two selection
tests covered eight inputs. Default, custom and manual import each
passed five snapshots and refused a live database missing its shared
memory index. The report matched the earlier run after replacing
only the worker digest.

The separate successor trial covered an in-place donor edit and a
replaced directory. Both paths remained reserved during interruption.
The worker refused failed retirement, registry and destination flushes.
An independent settings save and sibling startup succeeded.
The WAL fixture invalidated the stale offer. After fresh confirmation
the four tables contained four sync entries, two account records,
one timestamp repair and two owned albums with matching row IDs.
The first Rust copy and the donor family remained unchanged. Selection
identifiers and the WAL digest belong to each run. These trials do
not resolve [ambiguous Unicode filters](#unicode-migration-at-239ac522).

| Private result | SHA-256 |
| --- | --- |
| Archived imports | `22549405c31c4887fad640ceff96009eda1e026faffae7f986cb273b54583a05` |
| Successor imports | `67b3617e4bc214517000c48697045c37e85aaf266fc40ab8eba7d5421a520791` |
| Successor WAL | `484eaf108a9fa4538afb7a303bd03e50456de1ac8da2e583bc1f855d3d446574` |

### Linux profile and permission checks at 55eead68

The host registered three of four watch probes before returning
`ENOSPC`. The [profile checks](../../tools/rust-qa/prototype/README.md#protect-private-profiles)
ran under UID 65531 in a separate container with only loopback.
The worker refused 15 conflicting folders and three saved actions
without sending any request. A later log claim stopped the watcher
and preserved the external log. A delayed Apply refused the conflict
and kept the old settings. All eight album cases passed.

The [permission replay](../../tools/rust-qa/prototype/permission_oracle.py)
matched all 704 recorded HTTP cases. The peer received 8,628 requests
and the reader checked 7,040 permission rows. The display totals were
224 passed, 216 failed and 264 warnings as expected for the supplied
responses. The 40 synthetic transport exceptions are outside this HTTP
comparison. The three reports matched the previous results after
substitution of the worker digest only. The verification report
reproduced with SHA-256
`b4e18e9f496ee0d94e531d22ee86f8e34ce09f74df4c15fdfd5d92e8f99c0543`.

### Filter selection at 55eead68

The [selection comparison](../../tools/rust-qa/prototype/unicode_selection.py)
replayed the [seven cases](#unicode-migration-at-239ac522) twice with
the new Linux x64 worker. Each run made 21 fresh profiles and 42
scans. Both reports matched. The seven raw settings produced the
same uploads as the previous worker. An independent check compared
each input and result with the original signed filter records.

| Signed 3.0.4 reference | Rust differs using raw lists (case numbers) | Rust differs using the loader's lists |
| --- | --- | --- |
| Host ICU | 3, 5, 7 | 4, 5 |
| Managed invariant | 5 | 5 |

With the ICU loader's normalized extension `.ꟓ`, the worker selected
`photo.ꟓ` but omitted `photo.꟒`. The reference selected both. In case
7 the ICU loader collapsed two exclusions to one. Passing that list
to the worker allowed an upload that the original two entries prevented.
Normalization alone cannot resolve the migration decision. These
are Rust Save and scan observations against recorded .NET results.
They do not exercise a direct YAML import or identify a donor's rules.
The SHA-256 of both reports is
`3f24a8f641e89d007b948c7e7582f2affc98ad9a69e138256de3c3a2b758682a`.

### Linux worker recovery at 55eead68

The extracted x64 worker passed all 63 schema cases. Describe, scan
and import each exercised seven variants under three conditions
covering ordinary databases, quiescent WAL and committed WAL.
All 42 expected refusals occurred. An independent reader verified
139 database snapshots. In the ten read or refusal cases where
only shared memory changed, a separate read using SQLite 3.54.1
reproduced the exact SHM contents on disposable copies. The database
and WAL bytes in those copies were unchanged.

| Private result | SHA-256 |
| --- | --- |
| Schema verification | `1120ce2ab899e06d2544bda3d711612ad0f661ddd2e77713aedd3f0e2a65797e` |
| SQLite control | `0a2a64457632a1eec22707f0c91bda5b5fc5bf2dcb9907a58741ac6b3e29ba5e` |
| Evidence manifest | `954ea0c7a04a50376bc4925ea7abc05d596d380163cffd278cadcb87e7a1ad4d` |

The separate Linux worker run completed 80 cases in 17 groups with
zero diagnostics. After the service exited the audit matched the
ordered phase and command records, 1,570 inputs and 34 primary
container commands. Those containers used read-only inputs and no
external network. The periodic controls forced watch refusal in two
temporary services. The largest database held 320,000 mappings and
occupied 259,747,840 bytes. Historical NTFS inputs remain controls.

| Private result | SHA-256 |
| --- | --- |
| Verified worker reports | `cdf82cfe274e7ef025a518984b4538340dc792a0ddd0be486bb0024678aab000` |
| Aggregate manifest | `ef029c2e447b3d01aed6d477d33e88d250fcde04c9914d821ed842a75153deb7` |
| Service log | `005a11bcb5b050c738829f55ca2249db5bfe71f99125574cc067ea963a5fdf91` |

The host returned `ENOSPC` while registering the first inotify watch
before the worker launched. A local container with a separate test UID,
read-only inputs and loopback only registered both control directories.
It ran the extracted [Linux x64](candidate-artifacts.md#linux-x64-at-55eead68)
worker and the original scripts from the product commit.

Both [interrupted backups](../../tools/rust-qa/prototype/worker_wal_close.py)
remained unpublished. Reads failed until recovery, the account clock
returned and each retry uploaded once. The [queue](../../tools/rust-qa/prototype/dotnet_export_queue.py)
refused export after HTTP 503. Recovery received 201 and restart
preserved the sync time without another transfer. All four
[date repair edits](../../tools/rust-qa/prototype/interrupted_download_repair.py)
passed twice. The startup and edit reports matched their earlier
controls after substituting only the worker digest. The seven distinct
cases yielded eleven observations, summary SHA-256
`676df74bec0cb8207bbd1990b393c676d6febb79bffd4aee3d7fa522fe81dcc8`.

All twelve [overlapping batch cases](../../tools/rust-qa/prototype/upload_batch_overlap.py)
registered two watches under the separate UID. Across both orderings,
18 originals produced 18 uploads and 18 mappings. Restart preserved
the mappings and checkpoints without new transfers or failures.
The report SHA-256 is
`b5130592512c43f074c0e9e8b8428cc225ddc1649c18b79f23a8bb6a320aa21e`.

## Desktop queue review after 239ac522

RI-AC05 remains open. The local Linux editor now waits for the ordinary
shutdown to finish on a terminal window error. It cancels deferred
restart and processes worker events without accepting new UI commands.
The [startup exit check](../../tools/rust-qa/prototype/gnome_first_device.md#startup-exit-without-a-display)
reproduced an early exit before the correction. With the correction,
holding either Describe or Updates until the other completed kept
the editor alive. Both test children retained their original parent.
The observer used a Linux process descriptor to confirm the first exit.
Both runs reported the window initialization error and exit 1.
These were local debug builds with synthetic workers on a private
bus. They do not establish device recovery or Windows behavior.

The 32-command queue now makes the Linux notification listener wait
for space on an accepted click. Closing a retained window rechecks
tray registration. The Linux tray has one sender with one pending
tooltip flag and the latest menu revision. Each distinct portal
folder in a draft has one result slot. Tests covered a full queue,
receiver exit, taskbar restore, 10,000 tray revisions including a
separate wrap check, and discarding a draft before another frame.

Linux x64 passed 147 desktop tests and eight Job Notebook tests, plus
the private D-Bus and mount namespace tests separately. The sandbox
could not bind the private bus. The private rerun passed despite an
inotify warning for the system service directory. Both lifecycle tests,
42 recovery tests, 65 storage worker tests, formatting and Clippy
passed. The isolated tray crate used 96 entries matching the
desktop lock and has no standalone tests. The consumer graph matched
the reviewed features on all four targets. The coverage reader test
passed with the new Linux-only source. All 43 workflow guard tests
and eight graphics observer tests passed. Frozen Cargo checks covered
the editor and test sources for both Windows GNU LLVM targets on
Linux. Hosted analysis, packaging and native execution are still due.

Repeat GNOME and Plasma tray interaction, Job Notebook, Windows
worker failure and restart in the same editor, graphics and shutdown
tests on the replacement builds. The package results below apply to
the earlier product only.

## Package checks at 239ac522

The private product is `239ac522b75e520faef213caf4c8eb60f67006d4`
on `rewrite/rust`. Later observer commits supply tests and records.
Keep their revisions separate from the four builds. Both experimental
targets meet the build requirement. No ARM64 runtime result is claimed.

| Criteria | Current evidence | Remaining work |
| --- | --- | --- |
| RI-AC01 and RI-AC02 | [Windows x64](candidate-artifacts.md#windows-x64-at-239ac522), [Windows ARM64](candidate-artifacts.md#experimental-windows-arm64-at-239ac522), [Linux x64](candidate-artifacts.md#linux-x64-at-239ac522) and [Linux ARM64](candidate-artifacts.md#experimental-linux-arm64-at-239ac522) built at the same commit. | Complete the parity and stage exit checks. |
| RI-AC03 and RI-AC04 | [Linux worker recovery](#linux-worker-recovery-at-239ac522), [writable handovers](#linux-writable-handovers-at-239ac522), [WPF return](#installed-wpf-profile-at-239ac522) and [Windows recovery after space exhaustion and power loss](#windows-recovery-at-239ac522). | Resolve [different Unicode rules during migration](#unicode-migration-at-239ac522). Complete the native storage and boundary comparisons. |
| RI-AC05 | [GNOME sessions](#gnome-desktop-at-239ac522), [Fedora login and logout](#fedora-login-and-logout), [two Windows sessions](#wpf-and-rust-in-two-sessions-at-239ac522), [Explorer login after relocation](#windows-portable-login-at-239ac522) and [Windows desktop trials](#windows-desktop-at-239ac522) passed. | Keep the [Plasma panel trials](local-d20952e9.md#plasma-x11-panel) with their earlier revision. Review supervision, queue bounds and database ownership at integration. |
| RI-AC06 | [119 GNOME cases](#gnome-desktop-at-239ac522), [menu refresh](#fedora-menu), [eleven Xwayland limits](#installed-linux-performance-at-239ac522), [Windows contrast](#windows-console-handover-at-239ac522) and [composition and scaling](#additional-windows-checks-at-239ac522). | [Windows idle and scan transitions failed in separate trials](#windows-performance-at-239ac522). Retain the [host menu timeouts](#gnome-menu-and-shutdown-at-239ac522). |
| RI-AC07 | Passed. Job Notebook ran on [GNOME](#gnome-desktop-at-239ac522) and [Windows x64](#windows-job-notebook-at-239ac522) alongside the ordinary product. The [crate boundary review](#desktop-reuse-at-239ac522) passed. | Repeat if the selected desktop or shared crates change. |
| RI-AC08 | Passed for these four private packages. The [package and rollback review](#package-and-rollback-review-at-239ac522) matched both portable workers to the installed files and checked the two returns to the shipping application. | Repeat on replacement packages. The [Unicode migration issue](#unicode-migration-at-239ac522) remains open under RI-AC03. |
| RI-AC09 | [Four portable inventories](candidate-artifacts.md#four-package-comparisons-at-239ac522), [installer supplements](msi-rust-supplement-239ac522.md) and [three writer caches](windows-tooling-review.md#writer-inputs-at-239ac522). | Complete source, notice, access and distribution checks. Preserve earlier operator obligations separately. |
| RI-AC10 | Independent packaging review checked the two installer layouts, workflow guards and source directions. The three added import suites passed locally at `b98da4a5` with the two writer suites (40 tests) and 43 workflow checks. [Hosted checks at f4ddaad9](#hosted-checks-at-f4ddaad9) finished. | Keep [both proxy findings](#linux-digest-proxy-findings) open. Complete independent migration and integration reviews and reconcile the draft PR. |

The Windows import used real package bytes inside locally constructed
ZIPs with synthetic service metadata. No hosted package import or
distribution is recorded for this revision.

### Package and rollback review at 239ac522

The [rollback requirement](../rust-rewrite-plan.md) covers the latest
state after upload, download, recoverable deletion and timestamp repair.
On each x64 platform the portable Rust worker performed all four actions.
The installed 3.0.4 application then opened the transferred state twice
and retained all three final mappings. No earlier database was used to
undo remote operations. Separate installed trials exercised maintenance.

| Target | Reconstruction and installed maintenance | Return to the shipping application |
| --- | --- | --- |
| Linux x64 | [Offline Flatpak builds](candidate-artifacts.md#linux-x64-at-239ac522), [installed sessions](#gnome-desktop-at-239ac522), [live repair and removal](#fedora-menu) and [signed rollback](#ordinary-flatpak-update-at-239ac522) | The [writable checkpoint](#linux-writable-handovers-at-239ac522) and both signed transitions used the same worker. The separate test accounts checked identity within each phase. |
| Windows x64 | [Offline MSI replay](#windows-x64-offline-build-at-239ac522), [clean installation](#clean-installation-of-022862), [upgrade and repair](#installed-windows-pair-at-239ac522) and [restart](#restart-after-the-direct-upgrade) | The [WPF return](#windows-console-handover-at-239ac522) matched the cabinet, installed upgrade and repaired worker. The [3.0.5 rollback rehearsal](#installed-wpf-profile-at-239ac522) used a separate MSI. |

Two independent reviews compared the original receipts. The Windows
reader at `95127b04` rechecked the embedded checkpoint, including the
SQLite rows and NTFS times. The failed contrast observation in the same
group remains separate. These checks cover the tested state transitions.
Neither platform ran all four initial actions inside one installed Rust
session. Both experimental ARM64 targets met the build requirement only.

| Private result | SHA-256 |
| --- | --- |
| Linux worker | `4419754fb84da0a57df5c51d480bb0e993c600040a8c773e052da315a49fa5d4` |
| Signed direct transition | `0d3ee733f8d091a658011bd602ad049a5b95b85a8230fbe93aa03845cc319262` |
| Signed installed transition | `325d3d0ef1115dce480a1fd7eae210f26e6e9b77d5440bd6cd104a3ad59403b3` |
| Windows worker | `386142b29966f40da79ead825a757a2bc61d2c302dca7c49556ebcc9f4e6f230` |
| Windows receipt comparison | `cbe08b62e63f7f9bd2ec2a8fd620bdb788c1b374f2a3374662ea164380645577` |

### Parity review at 239ac522

The [reference cases](rw01-parity.md) and [stage exits](#work-package-gates)
remain the acceptance criteria. These observations identify which
current checks contribute to each comparison. An individual result
does not close a stage.

| Contract | Current observations | Qualification |
| --- | --- | --- |
| PAR-01 and PAR-03 | [Linux worker](#linux-worker-recovery-at-239ac522), [GNOME profiles](#gnome-desktop-at-239ac522), [Windows transfers](#additional-windows-checks-at-239ac522), [folder scope and external edits](#windows-folder-scope-at-239ac522) and [three folder modes](#three-windows-folder-modes-at-239ac522) | Retain the two failed Windows observer attempts separately. |
| PAR-02 and PAR-04 | [Album and successor trials](#linux-import-and-profile-checks-at-239ac522), [WPF return](#windows-console-handover-at-239ac522), [NTFS interruptions](#windows-recovery-at-239ac522), [ext4 recovery](#ext4-power-loss-at-239ac522), [paired desktops](#paired-desktops-at-239ac522) and [Core inventory, restart and clocks](#windows-core-at-239ac522) | Keep worker recovery separate from installed migration. |
| PAR-05 | [HTTP reference comparison](#linux-import-and-profile-checks-at-239ac522), [40 transport exceptions](#permission-decisions-at-239ac522) and [synthetic services](#windows-desktop-at-239ac522) | Keep [both proxy findings](#linux-digest-proxy-findings) open. |
| PAR-06 and PAR-07 | [GNOME](#gnome-desktop-at-239ac522), [Windows controls](#windows-desktop-at-239ac522), [contrast](#windows-console-handover-at-239ac522), [input and scaling](#additional-windows-checks-at-239ac522) | Both [Windows performance comparisons](#windows-performance-at-239ac522) failed. |
| PAR-08 | [Login and logout](#fedora-login-and-logout), [Windows sessions](#windows-desktop-at-239ac522), [two sessions with WPF](#wpf-and-rust-in-two-sessions-at-239ac522), [service migration](#windows-service-migration-at-239ac522) and [Job Notebook](#desktop-reuse-at-239ac522) | Keep portable migration separate from installer maintenance. |
| PAR-09 | [Four builds](#package-checks-at-239ac522), [Flatpak rollback](#ordinary-flatpak-update-at-239ac522), [clean installation](#clean-installation-of-022862) and direct upgrades from [0.2.2526](#direct-upgrade-from-022526) and [0.1.4](#direct-upgrade-from-014) | Keep the installed WPF rollback rehearsal separate. Publication is excluded. |
| PAR-10 | [GNOME](#gnome-desktop-at-239ac522) and [Windows notification checks](#windows-desktop-at-239ac522) | Retain the [notification policy](rw01-parity.md#notification-policy-selected-from-the-plan) for the final review. |

## GNOME desktop at 239ac522

The [seven groups](local-1e7ddbf0.md#gnome-x64-desktop-results)
ran with the new x64 images and isolated synthetic profiles.
The reader verified all 119 distinct cases and checked the ten
rollback sessions separately. The signed direct trial recorded three
uploads and the signed upgrade recorded four. The local group covered
[Job Notebook](../../tools/rust-qa/desktop-consumer/README.md), English
and German screen reader input, composition, scaling, device recovery
and mount behavior. The album failure case verified the translated
reports and recovery without an inotify watch on the inbox.

| Private group | Cases | Verification SHA-256 |
| --- | ---: | --- |
| Local desktop | 67 | `4579e6fef181a761e8d67402e35d0b151e02be54affc926b4c60db52bf64e9d3` |
| Stock portal | 1 | `b29f95d67e313667c6dde19d523920914bfba3aae1ec460b8454567902368c4b` |
| Locking | 1 | `9eedd8063080269a86c8cc2148ce42a47ac0799cd62c20cc1c976a6b258d1798` |
| Isolated servers | 31 | `5af427de8852c4c109872a331e659b51e7e64883b7f08e63ef7307688c1f4c0d` |
| Installed desktop | 8 | `b2938c19d474a4b5db227d6685292a75210c584682cc66c3313ab43f57a89911` |
| Installed service | 8 | `7d855f0920a05d3e65f89232e9891cd59551fdd29e779466c0526b4d43dab3b6` |
| Signed transitions and retired portal | 3 | `1e9c7ac1f5293a8c6a44e2b29949624a8c17d74fadcc4beee208470ab6a9ddcf` |
| Combined | 119 | `dbb40fe71e25bba3c51e30d3433c5a8c5f9a64df212379ed0d0d36059f1c3d91` |

The service group included the fresh Shell control. The export watch
returned `ENOSPC`. The app opened, survived repair, retained its profile
and disappeared from the new Shell after removal. The separate
[host live trials](#gnome-menu-and-shutdown-at-239ac522) remain failed.
The [Fedora guest](#fedora-menu) supplies live refresh evidence.
The fresh Shell result SHA-256 is
`f5e99e08c987d39fce906350eb7518aaa1a38f2520a0d535aab02fc9301ad88a`.

## Ordinary Flatpak update at 239ac522

The additional [installed profile trial](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time)
selected `--recover-ordinary-update` with the signed `e2845a6c`
predecessor and the new x64 Flatpak. The ordinary package update
ran before the helper had started its update. The new worker and
helper refused the unconfirmed handover. Signed rollback restored
the predecessor and its trust policy. It found two unchanged originals.
The confirmed update and return to 3.0.4 preserved four mappings.

The first observer archive omitted `gnome_desktop.py`. The dialog
reader failed when importing `role_matches`. The second attempt in
a fresh namespace included the original module in the archived
selection. All 44 paths were unique and the role check passed
directly from the ZIP. Both product packages stayed unchanged.
The reader checked this branch separately from the signed interruption
in the 119 cases. It rejected nine altered historical controls.

| Private result | SHA-256 |
| --- | --- |
| First incomplete result | `cd0ea05b41c9709a1f2806734cf33a65a1e092bec6b49ea013b4197e7d083dd9` |
| Second inputs | `ff92135bc9f28e8212fb9446889032e6a50602e84164e11e67e2e3e3f9d63482` |
| Second observer ZIP | `073c9acd86377b820d6840cb3020448001139d25c1603d5d2b6142adf9374a7d` |
| Second result | `4cb87047c7df23027eb2bcfa1d93bd0a063e3fb33bc877a0940b71af81cbf341` |
| Verification | `8c9afd94b7e51334f9b479f5b7aac6d5244ae2c9ecb83b00e748654261f0f86c` |

## Integration checks for 239ac522

The independent migration review checked the two Windows product
families separately. The [ordinary upgrade](#installed-windows-pair-at-239ac522)
kept the same configuration digest and database identity. It ran with
the system UCRT and no VC++ redistributable. The
[WPF rehearsal](#installed-wpf-profile-at-239ac522) used its own
successor and verified rollback. The ordinary private MSI does not
perform that WPF cutover. The review identified missing direct
predecessor and restart coverage.

At `09bcea4b` the [pair reader](../../tools/rust-qa/windows-local/desktop-connection/README.md#test-the-two-private-x64-candidate-installers)
accepted the original 0.1.4 and 0.2.2526 records for direct comparison
with 0.2.2862. All 36 focused offline tests passed. The
[direct upgrade from 0.2.2526](#direct-upgrade-from-022526) passed.
The [separate 0.1.4 trial](#direct-upgrade-from-014) also passed.
The [restart simulation](../../tools/rust-qa/windows-local/desktop-connection/test_upgrade_reboot.py)
at `b0914244` passed three tests with 14 simulated results covering
0, 1603, 1641 and 3010. The [separate native trial](#restart-after-the-direct-upgrade)
verified 3010. No automatic 1641 restart was exercised.

The workflow review found no automatic invocation of Visual Studio
Build Tools or WiX for the new Rust candidate. The Windows target names
in helper records and the .NET reference jobs have separate purposes.
At `bb22eed4` the [Notebook reader](../../tools/rust-qa/windows-local/desktop-connection/install.py)
rejected MSVC reports relabelled for the two current LLVM builds.
Both original LLVM reports and 73 historical MSVC archives passed.
Two older local copies had only their saved digests checked.

The [Linux CI](../../.github/workflows/rust-feasibility.yaml) now
checks the separate [writer workspace](../../tools/rust-msi/README.md)
and eleven Windows observer suites. With the new Notebook checks,
67 observer tests, 13 snapshot tests, 43 workflow tests and the five
writer tests passed locally. Formatting and Clippy passed. The local
observer runs used Python 3.15. Hosted Python 3.13 execution, the
Dependabot schedule and the draft PR checks are separate. The existing
Rust CodeQL source inventory excludes the build-only writer workspace.
Keep the [two proxy findings](#linux-digest-proxy-findings) open.

### Hosted checks at f4ddaad9

The [63-commit update](https://github.com/VoltKraft/immich-folder-watch/compare/3f704e5f...f4ddaad9)
reached `rewrite/rust` and [draft PR 46](https://github.com/VoltKraft/immich-folder-watch/pull/46)
at `f4ddaad9e144a1cc6cdf5f9004fccf3cb55f6dc0`. Its Rust tree matches
`239ac522`. The PR description still refers to earlier checks.

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012151223),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012145479),
[realtime transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012145450)
and [both Linux desktop jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012145295)
passed. The x64 feasibility job exercised the Linux MSI writer.
The [private Windows workflow](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012145335)
skipped on the public repository. It supplies no package evidence.

Both [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/52012151212)
matched their archive digests, SARIF hashes, Rust and YAML source
trees, 254 source hashes and coverage tables. Each ran 40 queries
and 20 security rules with zero analysis errors. Windows passed.
Linux failed on the two existing `rust/weak-sensitive-data-hashing`
results at lines 28 and 29 of `digest_proxy.rs`. Both remain open.

| Target | Download SHA-256 | SARIF SHA-256 |
| --- | --- | --- |
| Linux x64 | `448564d2eaa145cf4f060767fb2a74e9d7eb0c9c62f1f84a4a7e9aa287f40d5e` | `2ffef2aa660ada77d8e75f6a0a5965b0d5c2c91747f380beea5bd07b2c7bd576` |
| Windows x64 | `078ee60ebe7b5733c545add786e52f2c05617624958d4c8e4518f6dc281292d3` | `429edac3b3348f9370de84c0ecf3f594086ddfa8a83759c026d61d60d540fa3d` |

## Linux import and profile checks at 239ac522

The [signed snapshots](../../tools/rust-qa/prototype/shipping-handover/README.md#import-the-archived-signed-worker-profiles)
ran against the extracted x64 worker in an isolated namespace after the
earlier installed trials. The observer now recognizes the worker and
revision from this package. The original signed-worker report ZIP
matched the x64 pin in two local copies. Default, custom and manual
import each passed all five snapshots and refused a missing index.
The [later installed run](#installed-comparison-after-snapshot-replay)
followed the snapshot replay.

The successor trials exercised interruption before the registry change,
reservation of both paths, parent directory creation and failed flushes.
An independent settings save and sibling startup passed. The WAL
trial refused the stale offer. After confirmation all nine rows and
row IDs across the four tables matched. The first Rust copy and the
donor database family were unchanged.

The [profile checks](../../tools/rust-qa/prototype/README.md#protect-private-profiles)
refused 15 overlapping folders. The worker stopped when the late
registration conflicted. The staging control retained the private
copy and uploaded the ordinary sibling once. Eight album cases passed.
The [permission comparison](../../tools/rust-qa/prototype/permission_oracle.py)
replayed 704 HTTP cases with 8,628 requests. All 7,040 display rows
matched the signed observations, including warnings and denials.
The HTTP replay excluded 40 transport exceptions.

| Private result | SHA-256 |
| --- | --- |
| Signed snapshots | `aac03f26e915a47438aa7b99a1b3ad0351d6625d01722e083cb87a40434921aa` |
| Successor and flushes | `af1f79306bfc9fcc9e315138e2432dcab3f95aff9a637134d61f426b57e0d508` |
| Successor WAL | `1603a33bbf8615b4d06e555eeecd74f2b3cf28658ce741d50f9a7fb17b45a075` |
| Media | `dfa22bf81680d9af01aa73d655dda1fe031e989e1cce749a3e552e0103998c47` |
| Albums | `ed455b53b3a3028459c7712c203f3d0bafbd65c3ca1d364f35cb39884a491135` |
| Permissions | `e9fd8553b10e5b12dcf731d0724704336357fd6df5fb63bd63ad06f2448fe83d` |

### Permission decisions at 239ac522

The separate in-memory comparison linked the original test harness
against the x64 worker build's Rust libraries with Rust 1.100.0.
The [permission checker](../../rust/crates/ifw-immich/src/access/permissions.rs)
matched all 744 signed .NET 3.0.4 cases, including 9,108 calls, 7,440
permission rows and 238 blocking results. The harness compared the
method, path, body, outcome and blocking reason. It represented each
empty multipart upload with the same placeholder as the earlier trial.

The 40 cases excluded from the HTTP replay inject an exception in
one of ten permission checks for each combination of album and sync
requirements. A separate run reproduced all 480 calls and 400 rows.
The checker returned 22 blocking failures, nine warnings and nine
passes with optional failures. The worker's display rules would show
18 warnings and 22 failures. No UI was observed in this run.
Four altered controls were rejected. Both output streams matched
again after archiving.

| Private result | SHA-256 |
| --- | --- |
| Signed observations | `70223943bc4aed490f61ea2b2ed78c3b48f0891cc894c70620052d244e8d9448` |
| All cases | `2d1d81d95324ed5f78b0cabde169c878f48d4f23e33c05d9c0db8f8fb24070c6` |
| Exceptions only | `3a56ebce613303b30fa1c558748cb489515b28c07f1f2b31088b1285c67ba1dd` |
| Archive manifest | `ba36f1ebf0c2fa7fb667e9eb7f4f542b35aaeb6900a920d66b7dbf7091074167` |

### Linux reader path controls

The first Linux x64 comparison with `1e7ddbf0` matched the settings
bytes and editing model. The .NET 10.0.12 reader returned a different
normalized model. The earlier reports omit the temporary roots, so
their individual normalized hashes cannot be reproduced.

Eight isolated reads used the two original worker binaries, two fixed
roots and both the original and `export-for-dotnet` variants. Within
each pair the YAML, both model hashes and staged database matched.
The exported databases also matched for both export pairs. All nine
rows and their IDs across four tables, ten queries, both account clocks
and two writable starts of each album copy agreed. The raw WAL and
export sequence values varied between runs.

Moving only the settings file to a sibling directory changed the
normalized model for the empty configuration. The
[loader](../../src/ImmichFolderWatch.Core/Configuration/AppConfigLoader.cs)
resolves the default `logs` path against that directory. Explicitly
using the original absolute path restored the normalized model in
all four controls. For exports the two paths were already absolute.
Moving the settings file alone left both models unchanged.

The private manifest SHA-256 is
`7bacdabeccb2fedd627f88182349d2213d81e2cdcf3598a202e9ea5bd8b6830c`.
The archived comparison reproduced
`08502bc5ee8323bceddcc98caf88992815126c9d1dad95bbb84d99eee2b4d8c8`.

### Installed comparison after snapshot replay

The repeat used three fresh GNOME profiles after the signed imports,
flush failures and WAL refusal. The first repeat stopped during
import when the extra memory controller throttled the test service.
Another attempt stopped before starting any desktop because its
launcher omitted `NoNewPrivileges`. Both attempts remain incomplete.

The next service enabled that restriction with the original memory
reserve. All 2,516 observer files, both signed inputs and all 20
package checksums matched. The three
[writable trials](#linux-writable-handovers-at-239ac522) reproduced
the mapping counts, six recovered flush failures and 16,512-byte
returned WAL. The two report reads were identical. The inputs had
SHA-256 `8f39beaa209d3b63d37cca161b13b48b1b6cc27ec56224a622296fe815b5fe7e`
and the verification had SHA-256
`06418e2941a8023d04d9da00cebcedbdeb50bef35e6b5b5db69dbfced322bbe7`.

## Unicode migration at 239ac522

The [worker](../../rust/apps/immich-folder-watch/src/worker/profile.rs)
selects ICU Unicode 15.1. The source YAML does not identify which of the
[three supported sets of rules](../../tools/rust-qa/yaml/text-profiles/README.md)
the original application used. This matters for case comparison and for
removing duplicate exclusions before matching filenames.

The Linux x64 package saved seven synthetic filter settings and
performed two scans of each against a private loopback peer. Each
successful upload matched its SQLite mapping and did not repeat.
The signed .NET 3.0.4 configuration loader and file filter evaluated
the same names on .NET 10.0.12 with the host ICU and in managed
invariant mode. Both comparisons reproduced. The .NET checks used
the filter directly. Only the Rust worker sent files.

| Extension or exclusion | Filename | Rust upload | .NET ICU match | .NET invariant match |
| --- | --- | --- | --- | --- |
| Allow `.jpg` | `Média.JPG` | Yes | Yes | Yes |
| Exclude `äPFEL.JPG` | `Äpfel.jpg` | No | No | No |
| Allow `.꟒` | `photo.ꟓ` | No | Yes | No |
| Allow `.꟒` | `photo.꟒` | Yes | Yes | Yes |
| Allow `.ƛ` | `photo.Ƛ` | No | Yes | Yes |
| Exclude `꟒.jpg` | `ꟓ.jpg` | Yes | Yes | Yes |
| Exclude `꟒.jpg` and `ꟓ.jpg` | `ꟓ.jpg` | No | Yes | No |

The last row shows why switching every profile to a newer table
could discard an explicit exclusion. The first isolated Rust setup
lacked its HTTP client's CA bundle. It stopped before completing the
first scan. The first .NET compile used an invalid absolute source
argument. The two successful repetitions used the read-only CA
bundle and a relative source argument.

A separate Rust comparison exercised 396 mapping reads and twelve
new writes, including synchronized and deleted rows. The import
copied the original YAML and six rows without changing the donor.
Under simulated case-insensitive lookup, two rows matched and four
returned `UnresolvedMappingKey`. Five ambiguous new writes left both
the account and mapping tables empty. Exact case-sensitive lookups
passed. This Linux comparison did not execute on NTFS.

Keep migration acceptance open. The selected history must remain
intact and effective filters must be checked before transfer.

| Private result | SHA-256 |
| --- | --- |
| Linux worker selection | `67e433fa95c4bb7b86d0d8db18300dfc9b0caec031fb0f27bcc72c21ce007b04` |
| Signed .NET comparisons | `31a40ac3ed0303ddc57b1688ac4c08c45155154c8fa9dbf6478b79abafaaf8b3` |
| Rust import and identity comparison | `2de083949489fc7649ac025cc65e8c5a63893b1221ca33dd882912bd9ea297eb` |

### Effective filter comparison at 239ac522

Two enumerations of all 1,112,064 Unicode scalars found the same 66
ordered pairs for which single-character extension matching differs
between the three tables. The Rust probe used the original filter and
the local compiler outputs. A separate reader reconstructed the pairs
from the lowercase and ordinal tables. Each case kept its result after
a save and reload with the same rules.

The signed 3.0.4 loader and filter on Linux agreed with the respective
Rust table in all 337 cases with host ICU and all 337 in managed
invariant mode. Both runs reproduced byte for byte. This comparison
tested filter calls without sending media. It did not determine the
source environment of any imported profile.

| Synthetic case | Cases | Different selection across the three profiles |
| --- | ---: | ---: |
| One extension, other spelling on disk | 66 | 66 |
| Both extensions listed | 66 | 0 |
| Both filenames excluded | 66 | 6 |
| Both directories excluded | 66 | 6 |
| One filename excluded | 66 | 0 |
| Inherited extension controls | 7 | 0 |

In 33 of the 66 single-extension cases the normalized lists were
identical across all three profiles. A comparison of those lists alone
would miss the differing file selections. In all 66 two-extension
cases the lists differed and the selected sample still matched.
The counts describe the chosen examples only. They do not measure
how often a migration encounters these characters.

| Private result | SHA-256 |
| --- | --- |
| Rust filter comparison | `93516eefd8dd1a1c8c68512cb256892bea3dd253000ca46d56a4649f219ac113` |
| Both .NET modes, each repetition | `9749cbcfa0793726fba490519891030ea059c007d06bcbe8b6a87ee436ad3011` |

## Divergent Linux histories at 239ac522

The [writable comparison](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#writable-restart-and-net-export-after-a-change-of-donor)
ran four interrupted saves and four writable returns. Both groups
covered YAML and WAL changes on either side of the save boundary.
The packaged worker and signed .NET upload client had independently
assigned different files to row 5 in their own copies. In every case
the worker rejected stale approval, refused the retired watcher and
preserved the old mapping and backups. The selected profile followed
the new donor.

The writable checks moved the retired copy's original out of the
watched folder first. This manual reconciliation matters when the
new history has no mapping for that photo. The worker preserved the
selected row 5, uploaded one arrival into row 6 and found two unchanged
photos after restart. The export matched all four tables and row IDs.
The signed .NET 3.0.4 Core on runtime 10.0.12 read both mappings,
the repair list, settings and clock. This comparison ended at readback.
Keep the installed desktop and watcher observations separate.

Both reports reproduced twice. Save verification SHA-256
`4e8ac4008d6ad71b39317b47b0af51b606a5362477061cc11829c28effcce4eb`.
Writable return verification SHA-256
`26914fe4ff3e066582b2d51cc31d7f8caee90e931d9d875730e473a4470a948d`.

## Linux writable handovers at 239ac522

The additional [return after deletion and repair](../../tools/rust-qa/prototype/shipping-handover/README.md#writable-return-with-an-exhausted-inotify-quota)
used the current portable worker and the installed signed 3.0.4
desktop. The first attempt registered no native watch. Rust kept
the server original when it could not observe the local removal.
Both desktop starts remained unexecuted in that attempt.

The second attempt used the separate test UID 65532 for the Rust
checkpoint. Upload, download, one recoverable deletion and timestamp
correction passed. After transfer, the reader compared all three
generations again. The five database states contained 2, 2, 2, 3 and
3 mappings, including two writable starts of the installed desktop.
The comparison checked file identity within each phase only.

| Private result | SHA-256 |
| --- | --- |
| First incomplete result | `b33b5368a975cd25f73d95b22d0cef90e56f81fa8be98a2c23594daed57ca768` |
| Second inputs | `f7e18af07004c6f65886704c00d241d58cdd3c2aa1900710c3a9cc297a9d6611` |
| Transferred checkpoint | `6544a641df29bb64ed04976ae57d87034014d0144b3c1efe5f5af74d346d0a3a` |
| Second result | `3cd5d14cf53f099b9196cc84708aeec24d071eb338f8f7395f4c75dff2efd5fe` |
| Verification | `6632f4260ca8639b3803acf1f3ff79b00e3250bf813a0ab7aec4474034ba595d` |

Three [writable profile trials](../../tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
passed with the signed 3.0.4 reference and the current x64 inputs.
All 58 observer tests passed. Two independent reads of the same
records gave identical results.

- Import recovered an interrupted rename. It retained the occupied
  destination, refused a changed donor and returned both mappings
  to the shipping application. The mapping counts were 1, 2 and 2.
- The installed trial refused an unguarded copy, preserved the donor
  and showed guidance in English and German. The signed, portable
  Rust and returned signed sessions retained 1, 2 and 3 mappings.
- The shared profile retained its writer lock and rejected the missing
  lock. The second mapping depended on the returned 16,512-byte WAL.
  The shipping application reopened both mappings without another upload.

These trials are separate from a signed-origin Flatpak deployment
update and rollback. The reader checked the recorded transient WAL
size and row continuity. The WAL no longer existed for a second hash.

| Private result | SHA-256 |
| --- | --- |
| Import | `59e3d95216ff28f2822cd30b28d8803788e3d2cc650dd7c734f7f084c88fbd9e` |
| Installed | `e3537e38384829014767e92981de41547e613b4328c5c3cf393fa44fef661bb0` |
| Shared profile | `d65eb076ef9025cf0117ce4b24bca18712169143cf3c610a955207516bd3535a` |
| Review | `f1c6641aac13ae0525d8e343e53a06d92c6cc5cdd07f6cb6b0dbb509e64e87e1` |
| Review manifest | `e93a0a9e8ec9a817cff64186d68d3ae3136f1ddff99131c287241ba567cbdd0f` |

## Installed Linux performance at 239ac522

The [same-host comparison](../../tools/rust-qa/performance/product/README.md)
at observer `b4dfe43b` passed all eleven limits. GNOME Shell 51.2
provided an isolated Xwayland display. The signed 3.0.4 Flatpak
established a fresh baseline. Both installed applications completed
three trials with two recursive 100,000-file scans per trial on tmpfs.
The portable control and instrumented smoke test passed separately.
The review recomputed the limits and outcomes from the raw trials and
verified the evidence manifest. These timings apply only to Xwayland
and the measured software renderer.

| Metric | Rust | Limit |
| --- | ---: | ---: |
| Startup (ms) | 290.820 | 1301.223 |
| Close during scan, p95 (ms) | 8.982 | 23.391 |
| Show during scan, p95 (ms) | 9.974 | 30.418 |
| Visible CPU (% of one core) | 0.133 | 1.667 |
| Hidden CPU (% of one core) | 0.133 | 1.800 |
| Visible median RSS (MiB) | 140.297 | 252.338 |
| Hidden median RSS (MiB) | 140.297 | 253.963 |
| Visible and hidden render passes per second, each | 0 | 0.067 |
| Visible and hidden damage rectangles per second, each | 0 | 0.067 |

| Private result | SHA-256 |
| --- | --- |
| Inputs | `f0962d234b3f7ee929ea72677aa23497a4593062fdeb18ffe7f0031078e6fb6f` |
| Reference limits | `ba17c43d60dea7bac3335ef87cdf2212fe6cf471a06aee3ba71632493a78ec04` |
| Pair | `c22a85fe8ac58dd4e82e741ff7f96298016ecdb771af9fb4dfffdc5c47a00963` |
| Evidence manifest | `8a85600467156d08c3d49ff97ef42b99e969d109ef38d2dbb79043cd35e393ec` |

## Paired desktops at 239ac522

The [Windows and GNOME exchange](../../tools/rust-qa/prototype/README.md#exchange-photos-between-gnome-and-windows)
passed on the first attempt with both x64 portable packages, observer
`95127b04`, a 3072 MiB Windows guest and an isolated Immich server.
The [reader](../../tools/rust-qa/prototype/paired_desktops.py) matched
all three original digests, asset IDs, album membership and local mappings.
GNOME downloaded the first Windows photo, uploaded its own and received
the second Windows photo. The excluded child remained local on NTFS.

Both editors reopened with all three originals unchanged and zero
repeated transfers. The Windows invalid-ID permission probe was counted
separately. Both processes exited 0. Shutdown, scratch removal and
cleanup of the three types of Compose resources passed.

| Private result | SHA-256 |
| --- | --- |
| Windows observation | `8d6399737de4c17dc561af382da2888b5856e468f1683847fc3cddcad7c822ba` |
| Server record | `fff898ec1f74f6e50e3893c75872c23d679775385d02bb71bdf0ab9bd943def1` |
| Combined verification | `fdeb4f688857c5786221b59b7e6f87591be000e3c37b231ca7fd101c89784160` |

## Windows folder scope at 239ac522

The [folder and manual scan test](../../tools/rust-qa/windows-local/desktop-connection/README.md#folder-scope-and-a-manual-scan-after-an-external-edit)
used the original x64 portable package on a fresh 3072 MiB guest.
With observer `95127b04`, the first PowerShell invocation failed after
the empty profile checks. Its traceback identifies the invocation
but omits the failing UI step. The peer saw EOF before the second
profile requested a server. Both processes exited 1. Shutdown and
scratch removal were confirmed. The installation record has SHA-256
`a5010d6e9fb8f97ce9f8d9f1c08c310987e93c87f47d61a4ad4e9b5be388f8cb`.

The revised observer accepts only a fixed set of phases and steps
and bounded numeric fields from a complete diagnostic line. All 13
local tests passed, including two simulated PowerShell failures.
The first attempt supplies no scope or manual scan pass.

The second guest used observer `8c1c604b`. The initial Save and apply
step failed at line 127 of the combined script, inside the native
pointer call, before any upload. The editor and its main window were
in the foreground when sampled after the exception. The record cannot
distinguish a transient focus change, another window at the button
centre or a failed cursor move. The peer again received EOF before
server startup. The guest shut down and removed its scratch area.
Installation record SHA-256
`99498456228d6aced642d3bcd811ebde992277f324c6f896ffe41f34c4c39a9d`.

The next observer invokes the accessible Save and apply and Quit
actions after checking the exact button, process and foreground
window. All 14 local tests passed, including unavailable and
misidentified controls for both actions.

The third fresh 3072 MiB guest passed with observer `332f8fe7`
and the unchanged portable package. The first profile uploaded
two root files and left the pre-existing nested file local. With
subfolders explicitly enabled, it uploaded one new child before
Quit and another after reopening. The second profile made no
requests during stale scan refusal or reload. The explicit scan
sent one original. Restart retained the mapping without a repeat
upload. Both processes exited 0. The independent replay matched
all five phases twice and confirmed cleanup of the guest and peer.

| Private result | SHA-256 |
| --- | --- |
| Native result | `4e10a92712d45ffd8405427ae05c79d3425d084f9be92f7e804984af3c861486` |
| Server record | `d3b573a582b4c5612c36216d36a7cd2d4d440532a74e86b5dbe1aafce1dd5c65` |
| Combined verification | `9dfa7947e9845da82c0ec15db949972f47ab5e5572c2e4f0d6025b64e5f61ffb` |

## Three Windows folder modes at 239ac522

The [three-folder comparison](../../tools/rust-qa/windows-local/desktop-connection/README.md#three-folder-modes)
used the original x64 portable starter and the system UCRT in a
3072 MiB guest.
It covered explicit and default profile selection, initial transfer,
stop, pause, resume, live changes and restart. Upload All sent the
initial photo and the arrival during pause. Upload New sent only
the new live photo. The mirror downloaded the initial photo and
the server arrival during pause. The comparison matched the original
bytes and retained mappings and checked all five attachments.

The guest and local server exited successfully. Two independent
reads agreed. Native SHA-256
`4321033d5231f3b4326869ae1c8fb33dc063f392e77adc227f773d14ef5d9979`.
Verification SHA-256
`b52cd6ecdb119b8f3892fa90ab4fe168482e486313d4f29b12df026cceae2da5`.

## Windows portable login at 239ac522

The [portable update](../../tools/rust-qa/windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled)
from `0caf8165` ran on a fresh disconnected Server 2025 x64 guest
with 3072 MiB and observer `95127b04`. The previous editor and two
worker starts used the installed legacy runtime. The six relocated
editor and worker starts used the system UCRT. The two starter
aliases and Job Notebook passed.

After sign-out, Explorer started the relocated editor in the next
standard-user session. It retained the original profile, all five
asset IDs and the transfer time. The same test account received
one new photo in the upload album. Totals moved from three uploads
and two downloads to four uploads and two downloads. The independent
[server reader](../../tools/rust-qa/prototype/shipping-handover/windows/portable_login_peer.py)
confirmed the transition. The three permission cases passed.
The changed endpoint received no connection before explicit key entry.

The two offline reads agreed on all eight phases. No retry was
required. The guest shut down normally. The supervisor removed its
encrypted disk and destroyed the key. The isolated test service
retained no containers, volumes or networks. This portable trial
does not cover delivery of a worker entry to the installed Event Log
provider.

| Private result | SHA-256 |
| --- | --- |
| Native login result | `6f4749b07718f8ba23350c67bdc1d0df21af9a106890cedb93e6fad4a0b48c10` |
| Login server | `49aedee070f7ca9b0e378ce16710bf81085766e026e248181f230149946234af` |
| Permission and URL cases | `95074521197e09abc110e51432b1ee3b2be6d3b78333afe356ba292bc4644a70` |
| Verification | `d0437fbbb3a0579af50b83c4c33a98dad40f2b77d1231ce6e38ee0283c495623` |

## Windows Core at 239ac522

The [Core worker suite](../../tools/rust-qa/windows-local/core-worker/README.md)
used observer `66d8a950` with a fresh disconnected x64 Server 2025
guest, 2048 MiB RAM, two CPUs and an encrypted disposable disk.
The host suspended for over six minutes during the first inventory
group. The encoded inventory scan exceeded its 35-second timeout.
The first attempt remains incomplete. The second guest used the same
nine input recipes and time limits. All 28 entries passed.

| Group | Entries | Checks |
| --- | ---: | --- |
| Native | 3 | 35 handle tests including NTFS short names, 16 stopped WAL tests and seven restart tests. The restart filter excluded 99 other tests. |
| Connection | 4 | History, stop, status and deadline |
| Realtime, inventory and albums | 3 | History, encoded inventory and large album directories |
| Pending work | 4 | Restart, final inventory, reordered folders and legacy scope |
| Transfers | 8 | Connection stop, download clocks and ordering, overlapping deletion, Upload New stop, retry, album removal and cleanup with an open writer |
| Clocks and edits | 6 | Both dates, modified only, no dates and three edit combinations including same size or same timestamp |

The run, disc comparison and independent readback produced identical
reports. Both guests shut down and released their temporary storage.
Storage error counters stayed unchanged. The edit trials keep at
least one changed attribute. They do not address a same-size edit
with a restored timestamp.

| Private result | SHA-256 |
| --- | --- |
| Interrupted attempt | `1d8721a0b890daba966cded6d3273798d3e5558d789673d2a7c2ccc8121b5d77` |
| Second preflight | `19c0668d58bf58f83b5b8674b630be300154b852c1ae9c6a60cc5ad02cd686a5` |
| Native tests | `4ba819339cdfb156f828cb6ae51decc6cba5f717bfe9f80472e915d1c5dc9295` |
| Nine groups | `d61c692509203e39631694afd0efcff3c185598eebe6735ffe557777c316eb8b` |
| Final verification | `b7ad895bb9954a337f3f0660b83d3763a19ec0823f2bf8e43e27e9cb70205e90` |

## Windows recovery at 239ac522

The [guided recovery checks](../../tools/rust-qa/windows-local/desktop-connection/verify_guided_recovery.py)
used separate offline x64 guests with observer `95127b04` and 3072 MiB.
Both completed without observer retries. The hot journal check covered
four interrupted database captures and two space refusals. The first
start test left 24 KiB available on its private NTFS volume. All four
Folders actions used Toggle. After space was released, each trial
uploaded one original and repeated none.

The two [power loss campaigns](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
used fresh encrypted 3072 MiB guests and seven boots in total. The
checkpoint guest lost power after acknowledging import and again
after a new transfer and checkpoint. The final boot verified the
checkpoint, original files and NTFS identities with one new upload
and no repeat. The other guest lost power after the isolated test
peer had accepted the complete original and before it replied.
Two complete upload bodies reached that peer. It created one asset,
returned one duplicate reply and received no later upload requests.
The host replays matched both original reports.

| Private result | SHA-256 |
| --- | --- |
| Hot journal and space, native | `256d943ae273f0e54e4aa34a7e5e3e796b3f66633bde7c688bf7ff9a8759fc5a` |
| Hot journal and space, verification | `bc910358ba123066ec35ee8a2099c66d8b00aa1ae7e332f688bd5a17da21e722` |
| First start, native | `d1736da94febe479dbc9c1d88b1614fbbd89eae1b443777c91aadc227a99e95d` |
| First start, verification | `6c27bb32ffcb4c75349c7b8fcd9748bff779af476fb020933056b47db5621bbc` |
| Checkpoint, verification | `f1b74f643e9d2f72e358ffa4819a144af4848ac33981d582f376b78ad3a03170` |
| Accepted upload, verification | `e34403144b8b85124b7abe1a6f54a333d27175c06155fd0d225748fa94722906` |

## Windows desktop at 239ac522

The [22-case batch](../../tools/rust-qa/windows-local/desktop-connection/immich_snapshot.py)
used observer `d7ff104d` and 3072 MiB per guest. The verifier
replayed each original observation and matched the full host report.
Each guest accepted the result, acknowledged shutdown and removed
its scratch area. The ordinary portable package remained unchanged.

| Checks | Results |
| --- | --- |
| Session and tray | The same standard account returned after logout. Pipe loss, missing tray and tray restart passed. |
| Files and membership | Unchanged NTFS originals, offline membership, interruption and in-place upload changes passed. The edit comparison included six commit cases, five mapping cases, two incomplete-owner cases and overlapping batches. |
| Desktop | Connection history and details, cleanup permissions, log destination, offline connection, build language and NVDA in English and German passed. |
| Synthetic services | Immich, album selection, HTTPS, video upload and album names passed. The private test services used synthetic data. |
| Timing and graphics | The clock and notification cases passed. The ordinary editor and the separate retry, limit, visible-loss and hidden-loss checks passed. |

| Private result | SHA-256 |
| --- | --- |
| Base installation | `340904354db07784c1cc6c136259c248e9bdd543ef100e5b417bf3b4007d8516` |
| Host report | `481dfd385e28e9777642ccc333950efe3bb1ac1f2e6962b92aa822a3c09a2d92` |
| Verification | `79385e3a6529b9843d60a069f5c20cb168e83b7a2f792680fb698edf54a44537` |

## Additional Windows checks at 239ac522

Four separate x64 guests used observer `95127b04`, 3072 MiB each
and the same portable archive. The host matched the native result,
installation and input digests again after each verification.

* The Japanese input method composed and saved `Albumあ`. The original
  keyboard layout, language list and capability were restored.
* The isolated remote desktop exercise retained the draft and keyboard
  focus at 96 and 192 DPI with unchanged configuration.
* On NTFS, nine test groups, seven album cases, nine file name cases,
  the media profile checks and eight transfer cases passed.
* The guest-local encrypted SMB 3.1.1 share exercised the handle tests,
  remote profile refusal and local replacement after a remote backup.
  The share, temporary adapter, profiles and scratch area were removed.

Both filesystem trials used the x64 LLVM-MinGW workspace ZIP
`728f39e4db5357f185ee242b90ef8ebd1269b8ca0a99bc9f740d85f5b8cdb28f`.
The display result covers a virtual desktop. The SMB test had no
external peer.

| Private result | Native SHA-256 | Verification SHA-256 |
| --- | --- | --- |
| Japanese composition | `6cc30f2a79cac911c0f212564dd6350cdb4697528bcf5ac45aa60e29dd22068d` | `16cadb98017a354fe96013a5db5a40e7dae14aaaf60bea2df72abd94c9b6f28e` |
| Display | `17a130461982498ab9a35eba1b78fc4cbb6adeca88b75879b4d01ba958ed1b6c` | `4dd00ca8e9ef03d065263665e7b2a666512109b8624f6cdddbdab0db859452ae` |
| NTFS | `81de727021ba96eb040ea300e68c0a458a872bd829c70fc0fdea9ab1ef0e7da1` | `8f1794ad27deffede074e45f7702998d680144bff5d0156f511e27df6394c8cd` |
| SMB | `c1adc14f58d3abe2c16c773a0313b85cdb4f05d4833a84ecb87aef31cef5ec77` | `d0a43b32976b615a436b86b59cd8742e424e2b595b0284802fda17a943783398` |

## Windows performance at 239ac522

The first [paired comparison](../../tools/rust-qa/windows-performance/metrics.py)
used a 3072 MiB guest and failed two of eleven limits against the installed WPF reference.
Each value below is the median of three trials. The 95th percentile
of eight measured idle transitions selects the slowest in each trial.
During scans the observer uses responses within qualified inventory passes.

| Transition | Rust p95 in ms | Maximum in ms | Result |
| --- | ---: | ---: | --- |
| Idle Close | 26.9799 | 24.387 | Failed |
| Idle Open | 31.2530 | 27.662 | Failed |
| Scan Close | 20.6475 | 49.906 | Passed |
| Scan Open | 36.6122 | 41.029 | Passed |

Startup, CPU, working set and presentation rates passed. Each idle
Open trial exceeded the limit. Both individual slow idle Close
requests arrived within one millisecond after a DXGI presentation.
The timing alone does not establish a cause. The Rust source tree
matches `da922da4`, but the executable hashes differ. Preserve this
failure separately from any repeat or instrumented comparison.

Native SHA-256 `0826258411ae225606793cc7ab99c111e779b5dc6d7f693a000cce109669b285`.
Host SHA-256 `4b4f04ebe7b1293778cdfa9300d8075be8bee2c5cd322673c78829d434c73b3e`.

A second 3072 MiB guest ran the same comparison with the original
package. The WPF reference ran again and fixed its limits before the
Rust trials. The other ten metrics passed. Each Rust scan Open p95
exceeded 26.975 ms. The three values were 27.4237, 30.5714 and
30.3947 ms from 339, 344 and 341 eligible responses respectively.

| Transition | Rust p95 in ms | Maximum in ms | Result |
| --- | ---: | ---: | --- |
| Idle Close | 14.7096 | 35.658 | Passed |
| Idle Open | 19.8751 | 36.242 | Passed |
| Scan Close | 15.7616 | 31.609 | Passed |
| Scan Open | 30.3947 | 26.975 | Failed |

Second native SHA-256 `2e99e557fccecb3b32775ee84b1728570578be8b557ef6d6f28561a51a7f8658`.
Host SHA-256 `a0337efc2a091a0f3a229c53ad1d131e06e2920d1d8eff1c99c46beb151c880e`.
The [observer](../../tools/rust-qa/windows-local/desktop-connection/product_budget/observer.py)
recomputed the trial metrics from both original serial results and
rejected each comparison with its recorded failures. Both guests
acknowledged shutdown and removed their scratch data with unchanged
storage counters. No combined pass can be inferred from these trials.

### Separate Windows timing diagnostic

Two offline LLVM-MinGW builds reproduced the same instrumented editor
and compiler record. A separate 3072 MiB guest paired that editor
with the original worker. This diagnostic checked 32 Close and Open
pairs while idle and 32 during inventory. It polled visibility on a
known window handle. The ordinary comparison also processes window
events and locates the editor among the desktop windows. Neither
measurement establishes when a complete frame first becomes usable.

The three slowest idle Close observations included 8.5 to 28.1 ms
after the native call returned. Four inventory Open requests overlapped
earlier window events. None of the four overlapped an earlier paint.
The inventory Open p95 was 11.799 ms and its maximum was 14.097 ms.
This shorter diagnostic did not reproduce the longer scan delays in
the ordinary comparison. It cannot qualify the package or establish
a renderer defect. The archived reader reproduced all 128 measurements.

| Private result | SHA-256 |
| --- | --- |
| Diagnostic build comparison | `9395bfb73d98c687b00f6c2caae8f8f30802b41105e731f9304d7e2ff2657372` |
| Native result | `eb5c4c63093af0dd211ba73fc55be3032278431da96d6de4354d53dd39279a3c` |
| Verification | `16265126b649952892f5da9dffa2250405df179ea71294f04d15e114f3c4ca23` |
| Analysis | `0bb1e0c287cd263d655c65d5c94964907801612e2174fcde85c58ca54ebb1d80` |

### Full inventory timing diagnostic

A different 3072 MiB guest ran the original WPF and Rust programs
with added timestamps in the measurement code. The comparison
retained the complete inventory and ETW coverage checks. Scan Open
measured 30.9522 ms against 32.863 ms. Idle Close measured 23.2242 ms
against 22.452 ms. The diagnostic remains ineligible for acceptance.

The second reader selected responses at or above the p95 of each
trial. It summed disjoint observer intervals across those responses.
Gaps between polls accounted for 49.0% of the Rust time (48 of 929
eligible opens selected) and 44.8% of the WPF time (163 of 3,247).
Activation occupied 17.7% and 16.6% respectively. These intervals
do not establish how much time the application spent rendering or
why the observer was waiting.

| Private result | SHA-256 |
| --- | --- |
| Native result | `31ead49dd4eaf912e10e62e4fa627f1ade6e5ad01e59c349fad571e59bfe6ef5` |
| Verification | `2808f1fe03e53c2e02ed65824588693f2021f6aa17ba6b1321388e5b61d3b72c` |
| Three-report comparison | `451284cf55950c20346684f37ed07d816d415f6fe00047dd3fdc0fc05a688b99` |

### Windows thread counters at 239ac522

The 3072 MiB diagnostic guest measured the same applications with
thread and process counters around each request. The additional
observer passed 109 negative controls before use. The original
serial data reproduced the report after shutdown. The run is
ineligible for acceptance.

| Transition | Rust p95 in ms | Diagnostic limit in ms |
| --- | ---: | ---: |
| Idle Close | 28.2136 | 26.293 |
| Idle Open | 28.3689 | 31.643 |
| Scan Close | 19.6209 | 44.808 |
| Scan Open | 35.8609 | 36.187 |

Between-poll intervals occupied 80.0% of the three selected Rust
idle Close responses and 43.1% for WPF. Two of these Rust responses
measured 41.89 and 45.48 million editor process cycles. The window
thread accounted for 10.96 and 7.14 million respectively. The worker
counter stayed at zero. The editor process includes the window thread.
These counters cannot identify the other threads, assign the gaps
to rendering or convert cycles to elapsed time. The 53 selected
Rust scan Open responses spent 52.9% of their time between polls.
Keep both ordinary budget failures open.

Each of the four paired measurements recorded a successful DXGI
Present ending inside four of the 24 Rust idle Close intervals.
In this diagnostic, the two over-limit responses included a Present
ending 1.8053 and 3.1758 ms after the request. The next visibility
polls started at 27.9759 and 34.0223 ms. In the first ordinary run,
both slow requests came just after a Present. Neither over-limit
idle Close in the preceding diagnostic contained a Present.
The [event reader](../../tools/rust-qa/windows-performance/present.cpp)
observes the end of the call. The overlap alone cannot attribute the
delay to the software renderer. Retain the existing limits.

| Private result | SHA-256 |
| --- | --- |
| Native result | `25d239d3d45888d90fd49aabde1ac1c292fb17f6ea3e56e6c3a7eb02da6ad692` |
| Verification | `7017bcbcace5062fae79e47827189bb2749f50efe5af6b7ba3cb8060e34364e5` |

### Independent window events at 239ac522

A separate 3072 MiB Windows guest ran both applications with a second
event listener on its own thread in the standard desktop observer.
It checked the original window, process and owning thread and timed
the visibility check on event delivery. Ten portable tests passed
before the run. The two listeners matched all 120 transitions across
six trials, including 24 calibration requests. The serial report
reproduced after shutdown and a second reader checked every event
against the original request and the recorded window state.

The table shows each trial's slowest measured Rust idle Close.
Each time starts at the original request. The independent reading
is an upper bound on when the window was hidden. Scheduling and
callback dispatch can delay that reading too.

| Trial | Ordinary acknowledgement in ms | Independently hidden by ms | Difference in ms |
| --- | ---: | ---: | ---: |
| 1 | 20.1256 | 20.0431 | 0.0825 |
| 2 | 18.5816 | 3.1470 | 15.4346 |
| 3 | 21.9459 | 3.9340 | 18.0119 |

Across all 24 measured Close requests per application the independent
check confirmed the hidden window at least 5 ms earlier in 19 Rust
and 12 WPF cases. The last two rows show substantial delay after the
window had disappeared. The first leaves the cause unresolved.
These observations cannot identify the exact hide time or determine
what happened in the two earlier uninstrumented trials.

All eleven comparisons were within this diagnostic run's limits.
The [ordinary failures](#windows-performance-at-239ac522) remain open.
The extra thread can affect scheduling. Keep the original thresholds
and compare both products again on the selected release revision.

| Private result | SHA-256 |
| --- | --- |
| Observer selection | `659629ff86e6241316fa8afbaac34419760b6f712ac118b494df1d4e15f20244` |
| Native result | `8b0b74f7c03ce5529ca70d51ce481d6bd3b3aec0ced30afba0f8fbb7c819008f` |
| Verification | `68b1185c13a203a52274cc15a68634396a3c9433f6e3b89849d0987b45b36b56` |
| Event comparison | `727076a76d0a7326e7617c48c74b463e168f0e690c71828bb67f8cfb19b60c08` |

## Desktop reuse at 239ac522

The independent review matched the three image hashes on each
x64 desktop to the corresponding compiler records. The
[Notebook graphs](../../tools/rust-qa/desktop-consumer/graph.py)
matched all 35 source inputs to Git. The second application uses
the shared lifecycle, tray, platform logging and filesystem crates
with its own profile, activation names, settings and background job.
All 369 external Notebook lock identities occur in the editor lock.
The compiled Notebook feature sets added no external feature to
the product pair on either target.

| Target | Notebook packages / compiler units | Editor | Worker |
| --- | ---: | ---: | ---: |
| Linux x64 | 235 / 286 | 237 / 290 | 149 / 169 |
| Windows x64 GNU LLVM | 138 / 155 | 142 / 162 | 148 / 168 |

Neither worker included a renderer. The review found no renderer
references in 172 Rust sources covering the seven crate source
trees, application, tray and model, controller and platform interfaces.
The Linux appearance adapter belongs to the presentation layer.
The Windows window implementation uses winit. The Windows comparison
used the actual compiler records and desktop result. The native
workspace checker does not run on a GNU LLVM Windows host.

## Windows Job Notebook at 239ac522

The [second desktop application](../../tools/rust-qa/desktop-consumer/README.md)
ran alongside the ordinary product on the disconnected Server 2025 x64
desktop with observer `95127b04` and 3072 MiB. The same hidden job
finished once with the sum of squares 22140. The tray Open and Quit
actions belonged to the original process. The second start retained
the long batches setting. Activation reached the intended profile and
the product configuration and database matched the original hashes.
Both Notebook sessions and the product exited cleanly.

| Private result | SHA-256 |
| --- | --- |
| Compiler record | `aba65fa9d44c5c6b7dde0b6fadbe8e3d632a5e7999b83595c3e6007d8bed15a9` |
| Native result | `3d786b1b36072f4c5c1558a588a6744fd4ac7dc031e85be5d1cbc36fa9d55efb` |
| Verification | `00b0870dd56e22c01ce0c6f73b580a0c407e965e1173932427397636556e61f2` |

## Windows console handover at 239ac522

The first [guided snapshot](../../tools/rust-qa/windows-local/desktop-connection/guided_snapshot.py)
group used observer `95127b04` and a fresh disconnected x64 guest.
Return, rollback and batch import passed individual checks against
the cold installation, observer inputs, native results and shutdown
records. The group failed on the fourth child. Preserve the incomplete
group and the three individual results separately.

The [checkpoint return](../../tools/rust-qa/prototype/shipping-handover/windows/README.md)
used the current portable Rust worker and installed WPF 3.0.4.
Rust downloaded and uploaded originals, requested recoverable deletion
and corrected the NTFS timestamp. Both mappings survived. WPF
downloaded one additional original on its first start and retained
all three rows on its second. Both exits were clean. The final WAL
was empty and the original profile was restored. Two readbacks of
the archived checkpoint agreed. Keep this result separate from the
installed MSI maintenance and WPF cutover trials.

The separate repeat group passed both album and sync handovers
with observer `95127b04` and 3072 MiB. Each transferred one original
at the WPF seed, first import and return. Cancellation, confirmation
and the stale login transferred nothing during the second switch.
The next arrival transferred once. Each restart reported all four
originals unchanged with no pending transfers or failures. Both
observers completed without retries. The offline reader reproduced
the group report.

The [contrast observer](../../tools/rust-qa/prototype/shipping-handover/windows/contrast.py)
received the ordinary, dark and light captures. When ordinary colors
returned, the activation check reported either a process exit or a
different main window handle. The original check did not distinguish
these cases or a zero handle. It stopped before completing the raster
comparison or observing the import prompt. The guest shut down and
the supervisor removed its scratch disks and keys. Repeat on the same
product with the original window pinned and record the process and
window state before cleanup if activation fails again.

The second contrast attempt used observer `c4e3320c` in a fresh
guest. A point in the disabled Save changes crop was obscured at
the first ordinary capture. The observer stopped before the dark
theme. It could not identify the obstruction or repeat the earlier
restoration failure. The [updated observer](../../tools/rust-qa/prototype/shipping-handover/windows/contrast_pixels.ps1)
at `5f742698` places the original window inside the work area without
resizing it. It allows up to six seconds per phase for obstructions
to clear before capture. All nine points, focus, window identity,
control state and bounds must still match after the copy. A failed
pixel comparison gets no retry.

The third attempt at `5f742698` stopped before the ordinary label
capture. The original top-level window was visible, in the foreground
and owned by the live editor. The refreshed .NET `MainWindowHandle`
reported a different handle. The record does not identify that window.
At `542da70a` the observer selects one eligible top-level window by
process and exact UI Automation control. It pins the native handle,
thread and class through each click, capture and deliberate minimize.
Only the diagnostic path reads the .NET property. Six local tests
passed, including changed root and thread controls.

The fourth trial used this observer in a fresh disconnected guest
with 3072 MiB. All four phases passed with the same process and
window. The ordinary, dark, light and restored captures matched
the expected roles. Windows changed to light contrast while the
editor was minimized. The original three crops and system colors
returned. The unconfirmed import prompt passed its dark contrast
check and exited after one verified Quit click. The offline replay
found no differences. This test used the original portable images.

| Private result | SHA-256 |
| --- | --- |
| Group installation | `e7936b08fdc98df71b44d00746ca33cbcb521c9dada05d3e10ba4102912e2bdd` |
| Return, native | `06a57066f76821b845b320aafde91c5e7c79e09b377c0377cb6ba9d3b9d1af8c` |
| Embedded checkpoint | `143bb032e9ceaec41bb9c02134dc4117efc9542319c6d1381657bdab2ead8ce8` |
| Checkpoint readback | `8fa69df2a4bc0bd17d2f007b9c0dfa3828e62d405884a11db010165ef97c3f38` |
| Rollback, native | `19aea503ba8448d3983c4e1b6e311ad14474ce9973d14f81f6619554b7db8657` |
| Batch, native | `f867fab4ad6a8b1acff16a0d12a9c0fb9bca52df0d5f1e16559d78f59fcec1b1` |
| Repeat, albums | `ded9bc567b0c0ab120552351645c6beb3c4f789464769f3bfd93904279a36a34` |
| Repeat, sync | `f69a37f69903deca4975b61b48299fd94742e382fddb596103c8dc136e843871` |
| Repeat, verification | `eccbac6685977945d6a0083b9a2ed0861e19555f2203c265ad2f356a2a092fe9` |
| Contrast installation | `c5302b177ceb69d108160c99fdf99fc1ddbb4bb0f37a9d0ae784c4cd6acfa3f5` |
| Contrast observer failure | `c552e4841c0b0295527ee1823ad6018eeec8b2c2797649b48449ab2abdfdc236` |
| Second contrast installation | `17287673f77cfeb862ea5c4f9e8094f6cc682a0cd030cd6aacdb694b59dcdea5` |
| Second contrast failure | `edf70673198f12601d415cd714ca7835a29472f9ca5b68206c4506ea7ea41961` |
| Third contrast base | `6bccb2225ab85b32958cb5bf84a7a2c329fe5c06fd4176914a38aebbf8eeda10` |
| Third contrast installation | `4e62cd40478c652927fc247de62ffafa2c7d97292b85eee40e7ff7313af83444` |
| Third contrast failure | `8580eab5bfd35091d90018c2e06b393cce36deedba372a64c0cf341c6b4c2336` |
| Fourth contrast installation | `981cb9fd28da014a91d81ea2429538b3efa5b138fe847a39f6b325c66126ed68` |
| Fourth contrast result | `40de4e653cb3496c6e2cb2da11fef10de92bdcac8664d9201379ea94b9a9c906` |
| Fourth contrast verification | `17e41d52e07acf50cb8c994e5bf9ed7155494b34c6335a5011eac66e9e37a078` |
| Fourth contrast review | `8ff98d21ed6c45027ff8793e80757a9043230ae77677792ad850da5b0f19d0d4` |

## Windows service migration at 239ac522

The [portable service migration](../../tools/rust-qa/windows-local/desktop-connection/README.md#migrate-the-original-windows-service-profile)
ran with the original 1.6.3 MSI, its archived VC++ runtime and the
current x64 portable pair. The 3072 MiB guest used observer `95127b04`.
The observer loaded 212.18 seconds after the desktop became ready.
It checked the registered service and source permission refusals,
the original ProgramData settings and the default profile controls.
The second session could not migrate while the console editor held
the default profile.

After the editor closed, the portable migration and one upload
succeeded. The host verified service retirement, both writer locks,
login shortcut repair and 119 resource samples. Guest shutdown and
removal of the isolated server passed. There was no installed Rust
successor in this trial. It establishes no automatic MSI conversion
from the service edition.

| Private result | SHA-256 |
| --- | --- |
| Native result | `984463a2a8731bb67652e12cf192d69696b5bfb2534b24b2e0f770026f3a662a` |
| Server | `6b96b58ed7069c22cdfb9573a8d12ee0015672450803d00e0ecd5051ce3f918b` |
| Verification | `67086c776b93067f4efbce8c7efb3dd543f648180b647520444ec4abd78b5568` |

## WPF and Rust in two sessions at 239ac522

The [two-session handover](../../tools/rust-qa/windows-local/desktop-connection/README.md#wpf-and-rust-in-two-sessions-of-the-same-windows-account)
used one standard account in a 3072 MiB Windows x64 guest. The
observer at `95127b04` used the archived WPF 3.0.4 installer and the
original Rust portable package. The RDP session ran over the local
test connection. There were no observer retries.

The console copy of WPF held the original donor after removal of
the MSI. The remote Rust import refused it with exit 1. In the
reverse direction, the remote watcher retained both NTFS locks
while the console WPF launch reported a configuration failure.
WPF uploaded nothing during that refusal. The watcher uploaded a
new photo and released both locks on stop. The reinstalled WPF
application showed the retained time, uploaded the fourth photo
and preserved the history on reopen. The second verification
matched the original after guest shutdown and scratch removal.

| Private result | SHA-256 |
| --- | --- |
| Native result | `a1a286af0673b012608aeeb979d275db37d3dcc0bb31e55384ee16852283614c` |
| Verification | `0696f05e158975c7f5709402c6a9b6cae249f72f17b9f9f1bd28189cb8d7cf10` |
| Supervisor | `8f2f60cac5ec31124ba671548052450218c097017376874fbc66519e95c1a9e0` |

## Installed WPF profile at 239ac522

The [private 3.0.5 rehearsal](candidate-artifacts.md#wpf-rollback-inputs-at-239ac522)
ran on a fresh disconnected Windows Server 2025 x64 guest with
3,072 MiB at observer `928ef3e5`. It used the original 3.0.4 WPF
installer and a separate trial MSI containing the 0.2.2862 cabinet
and guard. The trial does not change the candidate's product identity.

The wrong-package and running-WPF attempts returned 1. The requested
rollback returned 1603 and restored the original WPF file and product
registration. The next upgrade committed with exit zero. The guarded
import preserved the original profile. After the second transfer the
reopened German editor reported two unchanged files and zero uploaded,
downloaded, pending or failed. The downgrade returned 1603 with the
source lock still held. Returning to WPF succeeded. It uploaded a
third file, then reopened with all three mappings and no new upload.
The host verified the guest result, acknowledged shutdown, removed the
encrypted disk and scratch area and destroyed the key.

| Private result | SHA-256 |
| --- | --- |
| Guest record | `ad3fedd705e4f9bd8e33d41d60661c235bfe2a959f36de3c0c2b7626eecc6e0e` |
| Native result | `573e8ff739d8cf695afce08e8f27a49c955759210d8476047d84d55203de8d1f` |
| Desktop report | `e1cf084b47887aed20fd4b86fd23d99a30887c2bdbfccd2d4c94a580ac728963` |
| Verification | `79a22eac3bc1d862fd8399960576a44a773bacee520266719b026a23d30f0952` |

## ext4 power loss at 239ac522

Both [offline ext4 trials](../../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md)
passed with the original Linux x64 worker, the retained signed .NET
3.0.4 profile and a 1536 MiB guest. Across six distinct boots the
host cut power four times. Each trial interrupted the acknowledged
import. The second interruption followed a confirmed upload checkpoint
in one trial and server acceptance before delivery of the response in
the other.

In the lost-response case the retry matched the existing server ID.
Both final scans reported two unchanged originals and zero repeat
uploads. Two independent reads of the retained results matched.
These are worker recovery checks on separate ext4 volumes.

| Private result | SHA-256 |
| --- | --- |
| Acknowledged checkpoint | `a4df51fe220b5e4b12031d6cbe7a7ff47ba2be50bf59590522851a6ed258bb16` |
| Response withheld | `6a399380e93a29a276838b573a96561a8657ed2a93f6ece4d783f90db9f48534` |
| Combined verification | `f122ac4629e1304cfd66117fe49aec7f19e4ea357fef899f01ecbe760fc0f95e` |

## Linux worker recovery at 239ac522

Two [interrupted startup backups](../../tools/rust-qa/prototype/worker_wal_close.py)
stayed unpublished. The worker refused reads, restored the account
clock and uploaded once on each clean retry. The
[export queue](../../tools/rust-qa/prototype/dotnet_export_queue.py)
refused export after HTTP 503. Recovery received 201 and restart
preserved the last successful sync without another upload.
Four [edits during date repair](../../tools/rust-qa/prototype/interrupted_download_repair.py)
passed twice. The startup and edit reports matched the archived
`1e7ddbf0` controls after substitution of the worker digest only.
These seven distinct cases have private summary SHA-256
`9384ca56a65e6201b2fce10ac83eccf6808742feda0e00e2d9673a94352e3d52`.

The first [overlapping batch trial](../../tools/rust-qa/prototype/upload_batch_overlap.py)
could only register one native source. The second returned `ENOSPC`.
The separate isolated test UID 65531 registered both sources in
all twelve cases. Across both configuration orders 18 originals
produced 18 uploads and 18 mappings. Each restart retained the
checkpoints with no uploads, failures or pending work. The original
worker and four observer sources matched the package and Git before
and after the offline trial. Report SHA-256
`8428e8ecf0ec2a5cd5b3cf8bb14daf9b97383245868a82aac3beebd6fcee85c9`.

The separate Linux schema trial exercised describe, scan and import
across seven input variants with ordinary, quiescent WAL and committed
WAL databases. All 63 cases matched their expected outcomes, including
42 refusals. The independent reader checked 139 database snapshots.
All ten differences limited to SQLite shared memory were reproduced
by the SQLite read control. This comparison uses the extracted worker
and disposable copies. The signed desktop handovers remain separate.

| Private result | SHA-256 |
| --- | --- |
| Schema verification | `807da69ea5cce2afb93fc0a66b5250b45be4afc06038c326e862f657b2e3b494` |
| SQLite control | `986f84c828e1dcd7bd5b30fc3ef5a11fa3ce837eff0f2132f658fe5a10b96c49` |

The private inventory run completed all 80 cases in 17 groups with
zero diagnostics. A separate audit compared the reports and their
ordered start and exit records, 1,570 input files, 1,025 observer
files and all 34 primary container commands. The primary containers
used read-only inputs and no network. The periodic controls forced a
watch refusal in two transient services only. The largest database
held 320,000 mappings and occupied 259,747,840 bytes. Historical NTFS
controls remain separate from this Linux execution.

Two additional Linux comparisons stopped the worker during download
date repair. Both preserved the inode and left one pending repair.
For the excluded selection the export retained that repair and the
original 3.0.4 assemblies restored it once across two starts. With
the selection enabled the export had no pending repair and both
starts reported zero restorations. Both seals matched. The source
files remained unchanged during the .NET reads and writes. This
tested process interruption on Linux. Guest power loss is separate.

| Private result | SHA-256 |
| --- | --- |
| Selected worker inputs | `5078f6d5b1ebb2d62ef3ead19cc8da832966bb40b78c0d531b4537e8cfc51f55` |
| 80 reports | `a3b9f128930b0cb295d312cbb98cbc88213ccf6bada717e269f5c9535ba65777` |
| Aggregate checksums | `10aea200350c7e7d4b937824fe7deedec95606ded227f5e05c800e6768e2f4f4` |
| Service log | `1069750d4c01505c1cfa929877485da3f1180f3eb0fea9ee61667c6cd83d826b` |
| Excluded repair | `0d116d74099dc277bce378645427719053db18e43ea9a53bd43f9268f61d3b38` |
| Selected repair | `ce52f5ee71dc4639bf7ed3c5cc263f0b0cbf11d0b59f48087e6667fda4f6a34e` |

### SQLite shutdown and publication

The [extracted x64 worker](candidate-artifacts.md#linux-x64-at-239ac522)
ran 49 observations with synthetic profiles and loopback only. The
[SQLite checks](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
covered 19 closes and ten exports. The observer saw all three busy
checkpoint locks and checked six recovery copies. Each of five displaced
export pairs refused four subsequent attempts.

Two runs of the [publication checks](local-1e7ddbf0.md#linux-x64-worker)
matched all four original cases and six metadata controls each.
Both reproduced the [known limitation](local-44fb4fa4.md#edits-after-a-successful-upload).
A later edit can remain unsynchronized when the file size stays the
same and the original modification time is restored.

The first two isolated setups lacked the system linker symlink and
the public CA bundle respectively. The third exposed both read-only.
The worker and test sources stayed unchanged. Retain the failed
attempts separately. The 23-file evidence manifest verified.

| Private result | SHA-256 |
| --- | --- |
| Close | `586828f63bed9a7a2f29dafc22c6a62846389d589d764f375bc77c28b9577312` |
| Export | `b56ff0872dd132fad81fb76497df6438a1613c06509af4ae77fc46fa178e3adb` |
| Publication, each run | `fd102f4a8551951517977dbdaf4c9cd25e67a25526d69343f4e6bc9510d69893` |
| Metadata, each run | `371550c270e7d6002b2cc885dbf96cf868ed86a1236b7536d52dc53133e88b55` |
| Verification | `8efe675822d686eb4da32ac77769b6c9ee17999c05dfdc7a2e5a34c04962b997` |
| Evidence manifest | `1b7ca91cd8924d14c82309d6e7567701759548e68c65ac22a76b7caa3aed580e` |

## GNOME menu and shutdown at 239ac522

The [shutdown trial](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
used the verified portable Linux x64 pair. Restart was refused with
both SQLite companions displaced. One watcher started and stopped.
The fresh scan after restoration reported one unchanged item. There
was one upload.

The first installed menu trial failed on GNOME Shell 51.2. The
isolated host recorded both sessions, repair and one transfer.
Flatpak returned success for removal and listed no installed app.
After 20 seconds the same Shell still showed the desktop entry and
mapped icon with no windows. The initial watch probe succeeded.
The trial stopped before checking the exported file and retained
profile. Its cause is open. Keep the failed run separate from a
repeat and the [Fedora guest](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages).

The second isolated host trial used identical inputs and stopped
earlier. The installed files and exports matched, but the live grid
showed no mapped icon after installation. The initial watch probe
succeeded again. A later watch failure in the session bus log
concerned another directory. It does not explain either Shell timeout.

The third, instrumented trial timed out after installation. Both
the driver and Shell saw the new desktop file, but no menu entry
appeared in 20 seconds. The export directory watch failed with
`ENOSPC` before Shell startup and after the timeout. The Shell had
one inotify descriptor with no watch entries at both observations.
No installed-change signal arrived. These measurements establish
unavailable watches in this trial only. The offline reader needed
a local variable rename to read the preserved diagnostic records.
Use the [fresh Shell control](../../tools/rust-qa/prototype/flatpak/README.md)
and keep the [live Fedora refresh](#fedora-menu) independent.

| Private result | SHA-256 |
| --- | --- |
| Shutdown verification | `44bfe6d3c9e4d812c79db5f11b503b6feee49e513e284a1e5665594acdb50c61` |
| Menu inputs | `ad0e1ba100b2184bbf78953d86345ccfd6ddadd39d0fac10fad0b82fba03ebf5` |
| First menu result | `3744805526bfa672a9d2da325600b28653171cabba8aa6e15d17af95fbc97e65` |
| Grid after removal | `6a7cca9c5b524732ff98771b3a87b8237512f017589b0339bb42eb338d47bc6a` |
| Second menu result | `85025c5e54072b9e443fef095d130a3dd917a694afe9a452c18a06fa283dd661` |
| Grid after installation | `8b8d0f3e143c992a29d826456d58aae63486c49d9671ea7d569edecaa8080507` |
| Diagnostic inputs | `f28837c3b9700813a86445a2697e62e9bfa262b70a706bd6da5db4a9dc219440` |
| Diagnostic result | `bcefc74ff6bc6e1321362031bf89b994f25cf6b6baf26f825b201f4e8d4492c1` |
| Watch observations | `17b91f33831e27635492d40d97dd7a12c848f56d5036f63769f65276ac5e19b9` |

The menu, login and logout-during-upload guest preflights passed.
All 93 reader tests passed with the six historical archives. The
three private preparation records below precede guest execution.

| Guest preflight | SHA-256 |
| --- | --- |
| Menu | `8912cd2597ee4dcb8b58a4a85226607c3c323d5e0affe4b3bb53a6ace633a26f` |
| Login | `d8d6f8bf04bd9d25e75f55ca89d07b2f37709281637d7c5d7e0b2a61ac6acd5d` |
| Logout during upload | `6a98a6f80c885f840e483889840b831463e1da21b43d9888a85e5b47104aa97f` |

### Fedora menu

The separate Fedora guest used the same Linux x64 build and the exact
host menu inputs. GNOME Shell 51.2 refreshed its grid during installation,
repair and removal. The observer invoked the Shell icon, recorded two
editor sessions and one transfer and verified the retained profile.
After removal the same Shell reported no entry, desktop file, icon
or application window. Both media inventories matched across 46,067
entries. This leaves the first host timeout unexplained.

| Private result | SHA-256 |
| --- | --- |
| Guest inputs | `2889eb2a958f36992d5d7d84ef0f072d942dc35f8c5752a027f9b2dfdbb82623` |
| Menu report | `13302ca5a1a2ce0dae4ae111fd24a012cc37f7c96c63ebcc0836e3aa113a87b8` |
| Verification | `54869100dcb42b3d4598d21f9ee6e9de531eea16b362e6c10f2027023a02b5da` |

### Fedora login and logout

The [two isolated Fedora trials](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
used the original x64 Flatpak and guest driver `00ef48f4`. Both
verified their inputs and guest reports. In the first, the application
started in the second GDM session. Opening it reused the same owner.
The test saw one upload and two original downloads.

The second guest logged out during a held upload. The saved mapping
survived logout. The third session transferred the late file, and
the following restart sent nothing. The two recorded names were
`held.png` and `late.png`. Both guest runs kept the local GDM
greeter check separate from the editor activation checks.

| Private result | Login | Logout during upload |
| --- | --- | --- |
| Inputs | `a018d7aadb96f36ed4c0f6e3fd25d1ccfb2bb2c29dec9e67e7c692febf51a4c2` | `ddf5e9fa9fb1c50e04ad7a1e0b4a1e8c0e1b128f3bfd3abc6faa6a53e9063f69` |
| Events | `da4b08487ccea216c79961c1a9eba48f9ce4fa74650f393c1299d4d2fd4bb51a` | `5fb8429ce52e2fa0a06ad559dbc6c2bcfb87cda23db05891bafe25d92e04f619` |
| Verification | `0f31f93a222038b8c33007a4b3116254dd551b40471027837f1c2d9fd5fa14e2` | `8cff39c199e0b9b8e8d61f1c0cad3ea1330e0e9b6779ebd506fffe3e142e45ad` |

## Installed Windows pair at 239ac522

On December 26 the disconnected local Server 2025 x64 VM (3,072 MiB)
used observer `95127b04` with the original 0.2.2858 predecessor and
the [0.2.2862 installer](candidate-artifacts.md#windows-x64-at-239ac522).
Before installing either product, Windows Installer generated a 928-byte
[advertisement script](../../tools/rust-qa/windows-local/desktop-connection/README.md#verify-the-advertisement-without-assigning-the-product)
from 0.2.2862. Reading it returned the expected product name, code,
language 1033, package name and version 133934. The script was not applied.

Installation, repair, upgrade, repair after upgrade and removal
returned zero. The editor and worker each blocked the upgrade while
running (1603). The verifier matched all twelve cabinet files in
each package and three synthetic upload digests. The guest acknowledged
shutdown. The supervisor removed its encrypted disk and scratch space
and destroyed the key. Test migration from the WPF profile separately.

| Private result | SHA-256 |
| --- | --- |
| Advertisement script | `3433d9e664746543a088188dba2356b442ea6301fde9b68b4fc77d15823c502c` |
| Install stage | `c8537a6ed4efbfdeeac4c456736a3b51df3804ef6f726f23644794c68a0480a0` |
| Guest record | `0f63944b5ecd386976b526f66aaa90f2a88353bdcf0fcad4c97fd2d855bb2fc5` |
| Native result | `a5ee979b4857778a0dd75a2962dc0f09301934f3821b8f57f9910d9211c73c94` |
| Verification | `316971a041e8e0df39bdb5728bfc9b559437f880d4caf76576f621120f858061` |

## Direct upgrade from 0.2.2526

The disconnected local Server 2025 x64 guest (3072 MiB) took the
original WiX package at `e2845a6c` directly to the Rust MSI at
`239ac522` with observer `09bcea4b`. Both packages used the system
UCRT. The guest had no separate VC++ redistributable. Windows read
back the successor advertisement before installation. Both cabinets
matched all twelve files each. Installation and repair returned zero.
While running, the editor and worker each prevented upgrade (1603).
The subsequent upgrade, repair and removal returned zero. The reader
verified the installed export after upgrade and repair, three distinct
upload digests and cleanup. An independent replay on a private copy
matched the verification and audit digests. No restart was required.

| Private result | SHA-256 |
| --- | --- |
| Predecessor MSI | `ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff` |
| Successor MSI | `34c296b611f10e4cd5551d2b04776bc1ab99b871397ab57d5f800da540f0e41a` |
| Advertisement script | `c614b74b1a2f637bb2d498c151501e4c01b619f089ae08d358c4e1a185b6402e` |
| Guest record | `d8f8603390c69fcf50e302356350c4c286d0cdff4403015b507c535d41ca0641` |
| Native result | `c6d1c8ac92db22f11b0493a2d805096730c00032a213cb67f0fc2e9ef4fc136a` |
| Verification | `70bba84e0eebda2d450b66ac84095e761ee4b55e7343698deb5e39b2da8bd3b0` |
| Audit | `c66bfd4e22321052ea6533fe779d9cfb7e81d46d6528044930c5ed404b9ddaa2` |

## Direct upgrade from 0.1.4

The original standalone 0.1.4 MSI from `170eb55a` and the new
0.2.2862 MSI passed all seven stages with observer `09bcea4b`.
The fresh disconnected x64 guest used 3072 MiB RAM. It installed
the archived VC++ runtime for the old product. Keep this trial
separate from the [system UCRT comparison](#direct-upgrade-from-022526).
The reader checked both 12-file cabinets, the historical Util action,
the new named guard and 13 installed credits.

Both busy attempts returned 1603. Installation, both repairs, the
direct upgrade and uninstall returned zero. The reader confirmed
three different uploads. Repeating the offline comparison produced
the same verification and host audit.

| Private result | SHA-256 |
| --- | --- |
| Historical MSI | `229326ecac51f4f6ad9d2dad862c733888819040630ac8cee1e45757c9e46374` |
| Native result | `d9a35b44ad4f14065f1152e4ef5d5223a3d9034727cddca5655cb0493c01dd09` |
| Verification | `42a0e385dd2cdedf5831e36e5872a6cfee12d23bc5cbcf11fd475f42ce0c7bcd` |
| Host audit | `3742aac2f3c78b181f8b296b94367f5886fca515aeb9be33737315a9eaef5b7c` |

## Clean installation of 0.2.2862

The [clean test](../../tools/rust-qa/windows-local/desktop-connection/README.md#install-the-successor-on-a-clean-system)
used observer `dea2818a` with the original 0.2.2526 and 0.2.2862
installers in a fresh disconnected x64 guest with 3072 MiB.
The guest used the system UCRT. The observer confirmed that both
products, the shortcut and event resource were absent before setup.

The Rust MSI installed directly. The earlier installer failed with
1603 at the downgrade condition. The newer files and event provider
remained intact. Repair restored the removed worker and event resource.
Removal passed before the seven original upgrade stages began. Both
busy attempts returned 1603. Installation, both repairs, upgrade and
removal returned zero. The reader verified three distinct uploads.
The separate replay reproduced both verification digests.

| Private result | SHA-256 |
| --- | --- |
| Four additional stages | `6f375bcd6ad8b01b2888bf0e27df47809dbd4bc0dadb7b356afb9109627f55ba` |
| Native result | `0408fbe458ee50d5b7e7cc7171292c59e4e33c3e16e2c6f40431869d7e80a77d` |
| Verification | `403ae25095a6b12f88ba6df780ff88a3449a136e562a730c6e6fcaf7d60fd2e7` |
| Host audit | `adb574507eabbd309814e8ec312d152a12442c2d167be80097b0d460d6f7266c` |

## Restart after the direct upgrade

The [separate restart trial](../../tools/rust-qa/windows-local/desktop-connection/README.md#restart-after-an-upgrade)
at observer `7333fa2f` used the same original 0.2.2526 and 0.2.2862
installers in a fresh disconnected x64 guest with 3072 MiB. Installation
returned zero. After the first transfer and normal Quit, the observer
held the installed revision file open for reading. The unchanged
successor returned 3010 under `/norestart`. The client log, registered
product and installer transaction matched. The test recorded four
installer-related queue entries and no 1025 event. It does not establish
which file caused the restart request.

The guest restarted once. The second console used the same standard
account and a later boot time. Before launching the updated product,
the reader checked the installed files, export, shortcut, event provider,
unchanged system UCRT and absence of pending installation work. The
database, first mapping and configuration survived. The second transfer
added exactly one original and removal returned zero. Two independent
readbacks matched both initial login records, the two console results,
protected logs and shutdown. No queue edits or forced installer actions
were used. The ordinary seven-stage check remains separate.

| Private result | SHA-256 |
| --- | --- |
| First console | `b0564171ae80f47f2757075d25f9b22457e64c9496b0f7a10480c47578a89588` |
| Second console | `45237bfdab974ac3635d854c18fc9a6c810de4994681bf7c7eefd400ee2c52a5` |
| Guest record | `172ad4fec69aa6fd518bd5ab10bbe1da5035136457a4df7d54370c65e9fd65ea` |
| Verification | `807601de39a754245fd5cc3c4fa55fe1f3b308e643bf41eff731bc92829d573e` |
| Audit | `fd4afffabd39e0628cc0f5abeba79a4cdfb60c4d3fd5b4d9b9da72ea6cca12d0` |

## Windows diagnostic build at 239ac522

Two independent LLVM-MinGW builds produced the same diagnostic editor
and compiler record. The comparison covered 162 compiler units, 39
unchanged native objects and 43,464 archive entries. The separate
diagnostic image adds three imports. Keep the ordinary editor from
the portable ZIP for the control and the ordinary worker for all cases.
The [guest procedure](../../tools/rust-qa/windows-device-recovery/README.md)
still requires the disconnected x64 guest.

| Private result | SHA-256 |
| --- | --- |
| Diagnostic editor | `ffa678d7d7e6d098ce4d108f3f4396855167782613a2278dd6f9222120174fc6` |
| Compiler receipt | `ff1885f2d15a2258670d1158a72957d9a486b6bbb50376e7f2384347030d6b27` |
| Comparison | `95699ae92964b6611efd3a23c65fbd107f01a4776072e9d9dff02e436f0dd76a` |

## Windows x64 offline build at 239ac522

The [source kit](candidate-artifacts.md#windows-x64-at-239ac522)
contained 500 files, including 476 crate archives with 14 projections.
The [replay observer](../../tools/rust-qa/prototype/msi/linux/rebuild.py)
at `95127b04` checked the full 2,862-commit history separately from
the one-commit application checkout and rejected both mismatched
2858 and 2862 selections.

The offline build reproduced the editor, worker, starter, message DLL
and guard. Fresh compiler receipts differed in object and archive
metadata. Reusing the original receipts and notices with the rebuilt
programs reproduced the portable ZIP. Both MSI writes and the companion
matched the originals byte for byte. Only the Linux writer digest
changed in the rebuilt installer receipt. The original source kit and
companion remain intact.

| Private result | SHA-256 |
| --- | --- |
| Preflight | `1273894591cba4aaa77d967bd9919d5189924b4d42a7ee381614eb6fe144c7f1` |
| Rebuilt Linux writer | `60eed7a7e5e417595541f5b829dc589b3c2394f030298122bfe570949d3139ac` |
| Rebuilt installer receipt | `41f79b27c59d5da40f278a0aa20cf86b0693403f3291a68207fdc8113b4f26ec` |
| Verification report | `9055ce6ac0f43f3cadbc9b8abe4a2e3c73362c8d416e2ef97827e4aab2cc507a` |
| Replay manifest | `5e554f74b7308b455baf0c9c8cc4e0f753a888f09598dcb1f7b097a56320e402` |

The [program](msi-rust-programs-239ac522.md) and
[notice](msi-rust-notices-239ac522.md) records cover both Windows
targets. The independent replay matched all four reports for
cabinet contents, references, prior terms and callers. Its private
manifest is `c8f62576d5540702e6e2c83db8fa7f5bd99aa88560928abe21bb09995a2579dc`.
The [separate SPDX supplements](msi-rust-supplement-239ac522.md)
passed schema and document validation on both targets. The original
SPDX records remain unchanged.

## Corrected databases at 239ac522

Both [Windows builds](candidate-artifacts.md#windows-x64-at-239ac522)
passed independent database, compound-file, cabinet and source checks.
Each database has 359 rows, including 228 schema rows. All 873
references to the 225 table strings were accounted for on both targets.
The eight advertising actions satisfy the [allowed list](https://learn.microsoft.com/en-us/windows/win32/msi/advtexecutesequence-table).
Only the install sequence registers the product, at 6100. All 16
modified controls failed as expected, including reintroducing
`RegisterProduct` during advertisement. The independent replay matched
both private reports.

| Report | SHA-256 |
| --- | --- |
| Database and cabinet | `0ea7cf1436c8e8094b23347cd589766191393acf1e53e85f4e5359a251a929f0` |
| Rejected changes | `0d7506da6366d776ec61e4e99b509269fab0de0c8ec7212c9dd86e9aff3276c8` |
| Private manifest | `f91461fe4f461cb5cac9ce6bfa0e24689c2bab2fe9f5aae5d262dfa1ecf271e5` |

The host suite passed 817 MSI tests. Of 373 desktop checks, 372
passed together and the reserved-space test passed separately with a
private 12 MiB tmpfs. The additional WPF manifest regression passed
with the other 37 targeted checks. Job Notebook and the workspace
test executables cross-compiled. Eleven desktop and nine worker
groups passed media preflight. Keep native results separate.

## Installed WPF profile at ac066754

The [private rollback rehearsal](candidate-artifacts.md#wpf-rollback-inputs-at-ac066754)
stopped at the third Rust session. The disconnected x64 guest recorded
the 3.0.4 installation, the wrong-package and live-process refusals
and exit 1603 during the forced rollback. Both product states returned
to `[5, -1]`. The next transaction committed with `[-1, 5]`.
The guest reached the inspection of the retained profile after import
and reopen. The observer required an exact English summary regardless
of the heading. The failure receipt contains the requested text only.
It does not establish what the editor actually displayed.

The failed run has no final user receipt or clean shutdown confirmation.
The supervisor removed the scratch directory and encrypted disk and
destroyed the key. A second attempt in the same profile would repeat
an already committed import. Use a fresh guest for the corrected pair.
Check the visible row immediately after its localized heading, all
five mandatory counts and any deletion count. Keep the visible row
and heading for host comparison. Downgrade refusal, export and return
to WPF still require a complete run.

## Windows Installer advertising at ac066754

The [Windows Installer specification](https://learn.microsoft.com/en-us/windows/win32/msi/advtexecutesequence-table)
excludes `RegisterProduct` from `AdvtExecuteSequence`. Both 0.2.2858
products and the earlier Rust writer used the installation step there.
Exclude these products from release selection. The successful native
installation, maintenance and removal checks did not exercise ADVERTISE.

The [corrected writer](../../tools/rust-msi/src/sequences.rs) keeps
registration at 6100 in `InstallExecuteSequence`. A Rust regression test
reads both databases. The [external reader](../../tools/rust-qa/prototype/msi/rust_readback.py)
requires the eight selected advertising actions in order. It also
requires registration during installation. The new invariant hashes
were derived by deleting exactly that one advertising row from the two
actual databases. Both diagnostic builds matched the predicted hashes.
With the same inputs and identifiers the only changed streams were
`!AdvtExecuteSequence` and `!_StringPool`. All remaining rows, the
summary, cabinet and embedded guard matched. The diagnostics were never
installed. Build new packages and repeat the native tests.

## Windows x64 offline build at ac066754

The [independent reconstruction](../../tools/rust-qa/prototype/msi/linux/README.md)
at observer `8742ffb2` used the 500-entry kit and separate network-isolated
builds of the programs and installer writer. Both executables and
linker replays matched. The ZIP used the original compiler receipts
and notices. Keep the regenerated receipts separate due to different
build paths. The original and rebuilt [MSI, portable ZIP and companion](candidate-artifacts.md#windows-x64-at-ac066754)
matched byte for byte. The independent database readback checked all
twelve installed files, 20 tables, 104 columns and 27 streams. Only
the host writer digest differed between the two installer receipts.
This replay also reproduced the advertising defect above.

| Private result | SHA-256 |
| --- | --- |
| Rebuilt writer | `e8275423f52dff95bf5040217a80f83f008c9b9144e3e16cf66a2950227729a8` |
| New build record | `9e135543267c6f1751d81a27b5eaf743f69f0102844640a6c093754291e90a13` |
| Reconstruction check | `beb1749d0dc36cb58ff9b44d06417e01ce5cb6091f1217de6ab64b9f6f9d6e96` |
| Job Notebook archive | `510fb88b467877dccb46578c4d2a9d0c2384bbb91888593ec1bb73f6a0b90c3a` |
| Workspace test archive | `e787b2da253fe2bacf4cfb1059118877d6bdaecb6175599ef342a494f35868a1` |
| Test build record | `457a3df58b04d0715ce3552c6d32aca335a99801f423a674cd848c4684ff85b4` |

Both test archives passed readback, including 43 workspace test
executables and the snapshot reader. Eleven desktop groups and nine
Core jobs passed host preflight only. At observer `9472ee36` all
816 MSI tests passed. All twelve initially skipped desktop checks
and eight offline checks passed in separate runs with the required
PowerShell parser, storage fixtures, isolated namespace and original
crate archives. This accounts for 370 desktop and 620 offline tests.

## Linux x64 offline build at ac066754

The [private x64 package](candidate-artifacts.md#linux-x64-at-ac066754)
was rebuilt locally without network access. The comparison covered
486 source inputs. All twelve output files, fifteen review files,
the project pack and both audit summaries matched. The comparison
SHA-256 was `d57a2a89e520c9bbd9d350c1c1aa5f02173d5f597b6bd02a764933583c96af01`.

The separate Wayland XML edit appeared in the rebuilt editor and
Job Notebook. The checks matched 290 and 286 compiler units respectively.
The relink report SHA-256 was
`418747f569e28a933a72434d3c5ddf20fc854813bf6484171ca397b3f91fbe40`.
Keep the changed executables out of installation tests. This was an
operator replay. GNOME, Flatpak lifecycle and license review remain open.

The original supplemental wrapper waited for 120 GiB of free disk
and 12 GiB of available memory. Only the idle wrapper was stopped.
The preserved retry changed the two thresholds to 80 and 8 GiB,
matching the other phases. All four separate import comparisons and
the final independent check passed. The retry manifest SHA-256 was
`215a19e950b813a2ff7c7ba9d704fca2b8808fa28856d5660b2fc34fac8f100b`.

## Native Windows installer at ac066754

Both [Windows package builds](candidate-artifacts.md#windows-x64-at-ac066754)
passed at `ac066754`, including [experimental ARM64](candidate-artifacts.md#experimental-windows-arm64-at-ac066754).
The [local x64 test](../../tools/rust-qa/windows-local/desktop-connection/README.md#test-the-two-private-x64-candidate-installers)
used observer `5fa5aad0` and 3,072 MiB of guest memory. Windows Server
2025 started from the checked installation medium in a new disconnected
VM. No VC redistributable or registration was present. The same system
UCRT digest was observed through all seven stages.

| Stage | Native result |
| --- | --- |
| Install 0.2.2857 and repair | Both returned 0 and restored the expected files and event resource |
| Upgrade with the editor open | Refused with 1603 and the expected Quit message |
| Upgrade with only the worker open | Refused with 1603 and the same worker remained active |
| Upgrade after Quit and repair 0.2.2858 | Both returned 0. All twelve files, notices and named installer export matched |
| Uninstall | Returned 0. Program files and event registration removed |

The desktop recorded three distinct synthetic uploads. The host
matched the independent user and system receipts, both cabinets and
the shutdown record. The encrypted disk and scratch directory were
removed and the guest slot released. A second verification on a copy
reproduced the exact report. Keep these records private.

| Record | SHA-256 |
| --- | --- |
| Inputs | `b607b7dd1dc9473485cd2cfad91b0c0e82660500727e5147f87157e79f361251` |
| Native result | `dae5669f3de8e83d8bf5262b07da4470da1e1ac6198c1793144dbd540d6dd399` |
| Installation | `3227ea1318e4a41bc0fbbfceb6604016b5c9e91b7854c9804a320d2490e2a84f` |
| Verified | `36e1dceb16bd1091fe4a740abd9ad7b6feb5410a2537e087066ae657e620318a` |

The two refusals preceded installation. WPF migration, transactional
rollback, source rebuild and the remaining native and license checks
are separate requirements for RI-AC03, RI-AC08 and RI-AC09.

## Linux Rust installer transition

The [new writer](../../tools/rust-msi/README.md) produced byte-identical
pairs from historical x64 and experimental ARM64 inputs. Independent
database, guard and cabinet checks passed for those diagnostics only.
RI-AC02 and RI-AC08 still require the selected product builds and
the native x64 installation, recovery and reconstruction evidence.

The x64 [predecessor](candidate-artifacts.md#first-rust-writer-predecessor)
was rebuilt offline from `9d5307ff`. Reserve it for the old generation
in a private upgrade trial. Static guard checks and an installer refusal
before the transaction starts cannot demonstrate rollback.

## Windows desktop checks at da922da4

The [ordinary Windows comparison](local-da922da4.md#windows-resource-comparison)
passed all eleven RI-AC06 resource limits. The result covers the
portable editor with the packaged worker in a disconnected x64 guest.
The [three Windows trials](local-da922da4.md#three-windows-desktop-checks)
passed selected RI-AC05 and RI-AC06 cases for the tray, its absence
and device recovery. [Japanese composition and virtual monitors](local-da922da4.md#japanese-text-entry-and-virtual-monitors)
also passed. Other desktop, installed package and Linux checks
remain separate. The [toolchain review](windows-tooling-review.md)
selects a route for RI-AC08 and RI-AC09. Both remain open.

## Windows desktop checks at fb94533f

The [tray, fallback and graphics checks](local-fb94533f.md#three-windows-desktop-checks)
passed for the selected RI-AC05 and RI-AC06 cases. The
[idle Open comparison](local-fb94533f.md#windows-resource-comparison)
failed. Both criteria remain open. Exclude this build.

## Windows editor follow-up at 1d31288e

The [scheduling change](../status.md#windows-editor-scheduling-after-1e7ddbf0)
passed the desktop unit tests. [Scan Close](local-1d31288e.md#windows-resource-comparison)
failed on Windows x64. Exclude this package. Check the
[first scan indicator](../status.md#show-the-first-scan-without-continuous-repainting)
and [new tray case](../status.md#windows-tray-comparison-for-1d31288e)
on the next build for RI-AC05 and RI-AC06.

## Package checks at 1e7ddbf0

Use the [local package record](candidate-artifacts.md#local-packages-at-1e7ddbf0).
The corrected Linux worker passed both cases that failed at `089b679d`.
Keep the [Windows sign-out and pipe controls](local-089b679d.md#windows-desktop-restores)
with that earlier revision. [Both Windows measurements](local-1e7ddbf0.md#windows-resource-repeat)
exclude these packages. The [scheduling change](../status.md#windows-editor-scheduling-after-1e7ddbf0)
needs its own native comparison. All criteria remain open.

| Criterion | Evidence at this revision | Remaining work |
| --- | --- | --- |
| RI-AC01 | [Local source and portable checks](local-1e7ddbf0.md#sources-and-automated-checks) passed. | Complete the [work-package gates](#work-package-gates) and [parity review](#local-parity-at-1e7ddbf0). |
| RI-AC02 | [Linux x64](local-1e7ddbf0.md#linux-x64-package) and [experimental ARM64](local-1e7ddbf0.md#experimental-linux-arm64-package) Flatpaks passed readback. Both [Windows ZIPs](local-1e7ddbf0.md#windows-portable-packages) matched repeated assembly. | Build both Windows MSIs. |
| RI-AC03 | [Startup, shutdown and export](local-1e7ddbf0.md#linux-x64-worker) and [three large .NET readbacks](local-1e7ddbf0.md#linux-x64-return-to-net) passed. The [successor import](local-1e7ddbf0.md#successive-linux-profile-imports), [four-table comparison](local-1e7ddbf0.md#four-tables-read-by-net), [interrupted repair](local-1e7ddbf0.md#interrupted-download-date-repair), [YAML tests](local-1e7ddbf0.md#native-yaml-comparison), [native storage comparison](local-1e7ddbf0.md#native-storage-comparison-on-linux), [return of an open repair](local-1e7ddbf0.md#download-repair-returned-to-net), [diverging histories](local-1e7ddbf0.md#diverging-upload-histories-on-linux) and [GNOME handovers](local-1e7ddbf0.md#writable-handovers-on-gnome) passed. [Changed profiles](local-1e7ddbf0.md#changed-profiles-and-writable-returns) passed the worker, dialog and return checks. | Complete migration, interruption and writable .NET handover checks on x64. |
| RI-AC04 | [Publication and atomic recovery](local-1e7ddbf0.md#linux-x64-worker), [80 worker reports](local-1e7ddbf0.md#linux-worker-inventory-and-recovery) and the [HTTPS comparison](local-1e7ddbf0.md#linux-x64-return-to-net) passed. [NTFS](local-1e7ddbf0.md#server-core-on-ntfs) passed all nine jobs. Both [ext4 power loss cases](local-1e7ddbf0.md#power-loss-on-ext4) and [NTFS checkpoint recovery](local-1e7ddbf0.md#windows-checkpoint-recovery-on-ntfs) passed replay. [Edits during repair](local-1e7ddbf0.md#changes-while-a-date-repair-is-pending) survived on Linux. [One Windows retry](local-1e7ddbf0.md#windows-recovery-before-the-upload-reply) recovered the original ID. | Complete desktop filesystem checks and independent caller review. |
| RI-AC05 | [Tray restart and repair](local-1e7ddbf0.md#gnome-tray-and-menu) passed. [Fedora inputs](local-1e7ddbf0.md#fedora-guest-preparation) verified. All [22 Windows desktop cases](local-1e7ddbf0.md#windows-x64-desktop-observations) passed replay, including sign-out and tray fallback. [WPF and Rust](local-1e7ddbf0.md#simultaneous-windows-sessions) excluded competing writers in both directions. | Exercise login, installed desktop ownership and remaining handovers. |
| RI-AC06 | [GNOME menu activation](local-1e7ddbf0.md#gnome-tray-and-menu) and [119 GNOME cases](local-1e7ddbf0.md#gnome-x64-desktop-results) passed. [GNOME measurements](local-1e7ddbf0.md#gnome-resource-measurements) met all eleven Xwayland limits. [Windows IME](local-1e7ddbf0.md#japanese-input-on-windows) and [mixed DPI](local-1e7ddbf0.md#mixed-dpi-on-windows) passed. | Resolve the [Windows scan reopen failure](local-1e7ddbf0.md#windows-resource-comparison) and [both repeat failures](local-1e7ddbf0.md#windows-resource-repeat) and complete native desktop checks. |
| RI-AC07 | [Dependency and interface review](local-1e7ddbf0.md#desktop-dependencies-and-interfaces) covered the four shared crates. [Job Notebook on GNOME](local-1e7ddbf0.md#job-notebook-on-gnome) passed. | Run Job Notebook alongside the product on Windows x64. |
| RI-AC08 | [Linux offline reconstruction](local-1e7ddbf0.md#offline-linux-x64-reconstruction), [standalone kit](local-1e7ddbf0.md#standalone-linux-x64-source-kit), [Windows portable reconstruction](local-1e7ddbf0.md#offline-windows-x64-reconstruction) and [MSI preflight](local-1e7ddbf0.md#installer-preparation) passed. | Verify native MSI reconstruction and both x64 installations, upgrades, repairs, removals and rollbacks. |
| RI-AC09 | The [four portable inventories](local-1e7ddbf0.md#four-portable-notice-inventories) matched 7,159 original texts. [Four portable SBOMs](local-1e7ddbf0.md#portable-software-bills-of-materials) matched a second export. | Check actual source access, installed notices, build tool rights, MSI inventories and license decisions. |
| RI-AC10 | [Debug checks](local-1e7ddbf0.md#debug-worker) passed. The [Linux migration review](local-1e7ddbf0.md#independent-migration-review) found no further blocker in the tested exchanges. | Complete CI, [Linux Digest review](#linux-digest-proxy-findings), outstanding migration cases and final integration review. |

## Local parity at 1e7ddbf0

These are partial comparisons against the [parity requirements](../rust-rewrite-plan.md).
The [GNOME record](local-1e7ddbf0.md#gnome-x64-desktop-results)
covers seven groups. Each example below names a case in those
groups. The [NTFS observations](local-1e7ddbf0.md#server-core-on-ntfs)
cover worker behavior on Server Core. A Windows desktop result
requires a separate check with this build.

| Requirement | Linux x64 observation | Outstanding comparison |
| --- | --- | --- |
| PAR-01 Sources | `three` exercised uploadNew, uploadAll and sync together. | Check all modes on a fresh Windows desktop. |
| PAR-02 Albums | `duplicate-names`, `reserved` and `interrupted-removal` passed. | Compare exact membership and recovery after local and remote removal. |
| PAR-03 Queue | `filters`, `batch`, `overlap-upload` and `upload-order` passed. | [Edits preserving both metadata fields](local-1e7ddbf0.md#edits-with-unchanged-metadata) stayed local in both Linux workers. Compare watched and periodic edits, retries and ordering on NTFS. |
| PAR-04 History | `hot-journal`, `interrupted-journal` and `remote-times` passed. | Compare writable WPF return, interrupted repairs and recovery on full volumes. |
| PAR-05 Transport | `https`, `video`, `url-guard` and `realtime-history` passed. | Exchange three photos between desktops and compare permission changes. |
| PAR-06 Editor | `draft`, `rejection`, `pending-scan`, `device-retry` and `loss` passed. The Xwayland comparison met all limits. | Windows passed the ordinary editor control and four diagnostic recovery cases. [Scan Open failed](local-1e7ddbf0.md#windows-resource-comparison). The [repeat](local-1e7ddbf0.md#windows-resource-repeat) exceeded both scan limits. |
| PAR-07 Accessibility | `orca-en`, `orca-de` and `dpi` passed. The `ime` trial reopened the saved Japanese album name. | [NVDA and language checks](local-1e7ddbf0.md#windows-x64-desktop-observations) passed. [Japanese input](local-1e7ddbf0.md#japanese-input-on-windows) and [virtual monitor scaling](local-1e7ddbf0.md#mixed-dpi-on-windows) passed. Check contrast. |
| PAR-08 Ownership | `single`, `aliases`, `tray-restart` and `quit-check` passed. | [Competing WPF and Rust writers](local-1e7ddbf0.md#simultaneous-windows-sessions) were refused in separate sessions. Check login and the installed pair. |
| PAR-09 Packages | `update`, `signed-installed-02` and `retired-portal-01` passed. | Build both MSIs and check the x64 installer lifecycle. |
| PAR-10 Notifications | `notification` and `notification-repeat` opened the editor. | Windows action, order and delivery passed. Check the installed notification path. |

## Package checks at 089b679d

The [same-revision packages](candidate-artifacts.md#local-packages-at-089b679d)
are excluded after [two Linux failures](local-089b679d.md#two-linux-data-consistency-failures).
The following evidence applies only to this revision. The [external recipient trial](../project.md#external-recipient-test)
was waived. No external transfer took place in these checks.

| Criterion | Evidence at this revision | Remaining work |
| --- | --- | --- |
| RI-AC01 | [Source and CI checks](local-089b679d.md#sources-and-automated-checks) | Complete the [work-package gates](#work-package-gates) and parity review. |
| RI-AC02 | [Linux x64](local-089b679d.md#linux-x64-package) and [experimental ARM64](local-089b679d.md#experimental-linux-arm64-package) Flatpaks passed readback. [Both Windows ZIPs](local-089b679d.md#windows-portable-packages) matched repeat builds. | Build the Windows x64 and experimental ARM64 MSIs. |
| RI-AC03 | [29 worker cases](local-089b679d.md#linux-x64-portable-worker), [80 inventory cases](local-089b679d.md#linux-worker-inventory-and-recovery), [large .NET readbacks](local-089b679d.md#large-linux-profiles-returned-to-net), [writable Linux handovers](local-089b679d.md#writable-linux-desktop-handovers), [two ext4 trials](local-089b679d.md#linux-ext4-recovery) and both Windows power cuts [before](local-089b679d.md#windows-power-loss-before-the-upload-response) and [after acknowledgement](local-089b679d.md#windows-power-loss-after-acknowledgement) passed. | Recheck Linux startup during backup. Complete writable Windows migration. |
| RI-AC04 | [HTTPS](local-089b679d.md#https-upload-comparison) matched .NET for both certificate names. [Linux writer protection](local-089b679d.md#writer-protection-during-upload-cleanup) passed the handle and packaged worker checks. [NTFS](local-089b679d.md#windows-server-core-on-ntfs) passed 58 selected tests, eleven additional cases and eight transfer groups. | Recheck edits during download publication. Complete independent filesystem and caller review. |
| RI-AC05 | [Fedora autostart](local-089b679d.md#installed-fedora-login) and [logout during an upload](local-089b679d.md#sign-out-during-upload) passed. | Confirm same-account writer exclusion across Windows sessions, interoperation and the paired desktop exchange. |
| RI-AC06 | [119 GNOME cases](local-089b679d.md#gnome-x64-desktop-results), [menu and tray](local-089b679d.md#gnome-tray-and-menu) and [Windows preflight](local-089b679d.md#windows-desktop-inputs) passed. | Finish both x64 desktop trials, accessibility, input, display and installed resource measurements. |
| RI-AC07 | [Linux Job Notebook relink](local-089b679d.md#offline-linux-x64-reconstruction) and [GNOME coexistence](local-089b679d.md#gnome-x64-desktop-results) passed. | Verify both desktop consumers on Windows x64. |
| RI-AC08 | [Windows portable](local-089b679d.md#offline-windows-x64-reconstruction) and [Linux](local-089b679d.md#offline-linux-x64-reconstruction) offline builds matched. | Reconstruct the native installer and complete installation, upgrade, repair, removal and rollback checks. |
| RI-AC09 | [Four notice inventories](local-089b679d.md#four-target-notice-review) and [source records](local-089b679d.md#ten-historical-source-decisions) checked. | Verify the outstanding historical evidence, tool rights, installed notices and distribution duties. |
| RI-AC10 | [CodeQL](local-089b679d.md#codeql-coverage) covered both targets. | Two [Linux Digest findings](#linux-digest-proxy-findings) remain open. Complete independent reviews and reconcile the local record with the draft PR. |

## Interrupted writer startup

At [089b679d](local-089b679d.md#worker-startup-and-file-ownership)
the file ownership review covered the changed Linux paths only.
Two thread reservations failed with intact SQLite files. The
committed clock remained readable after both failures.

For RI-AC03 and RI-AC05 exclude `9019aa6c` after two [stale clock reads](local-9019aa6c.md#interrupted-startup).
The [debug repeat](local-9019aa6c.md#regression-tests) covers the
in-process callback and the initialized writer before thread startup.
Check the native programs and their installed profiles separately.

## Guard against a stale restart

Exclude `04b07ae3` after a [repeated upload following export](local-04b07ae3.md#return-to-net-and-early-exits).
Keep the [debug checks](local-04b07ae3.md#worker-changes-and-debug-checks)
separate from the next packaged worker.

For RI-AC02 and RI-AC08, both [Linux packages](candidate-artifacts.md#local-packages-at-04b07ae3)
built at `04b07ae3`. Both x64 portable rebuilds matched.
The Windows installer builds and native installation tests remain open.

The [debug results](local-45924d7e.md#guard-against-a-stale-restart)
cover the detected Linux WAL separation under RI-AC03 and RI-AC05.
The [packaged worker at 04b07ae3](local-04b07ae3.md#restart-with-missing-sqlite-files)
passed the 16 repeats and three [busy checkpoints](local-04b07ae3.md#file-loss-during-a-busy-checkpoint).
All six recovery copies matched. Verify the settings restart on
both x64 systems. Earlier native runs remain separate.

## Local checks at 45924d7e

Exclude this revision after the [repeated upload](local-45924d7e.md#restart-with-both-sqlite-files-missing).
Use its package results only for comparison.

For RI-AC03 and RI-AC05 the [packaged Linux pair](local-45924d7e.md#linux-shutdown)
passed the twelve worker shutdown cases and refused the tray restart
after a failed close. The [ext4 recovery checks](local-45924d7e.md#offline-filesystem-checks)
and [58 NTFS tests](local-45924d7e.md#native-ntfs-checks) passed.
The [experimental Linux ARM64 Flatpak](local-45924d7e.md#experimental-linux-arm64-package)
passed its build checks. The [Windows x64 reconstruction](local-45924d7e.md#offline-windows-x64-reconstruction)
covers the portable ZIP. RI-AC08 still needs installer and installed
product evidence. The [automated checks](local-45924d7e.md#automated-checks)
retain two Linux findings. No formal stage advances.

## Local checks at bd979833

The [ordinary Linux stop](local-bd979833.md#ordinary-linux-shutdown)
excludes this revision under RI-AC03 and RI-AC05. The
[NTFS harnesses](local-bd979833.md#ntfs-startup-and-close) and
[ext4 trials](local-bd979833.md#offline-filesystem-checks) passed.
Keep the [desktop assessment](local-bd979833.md#desktop-assessment)
and [automated checks](local-bd979833.md#automated-checks) separate.
The [package record](candidate-artifacts.md#local-packages-at-bd979833)
does not qualify an installer or the corrected product.

## Local checks at f685f996

Retain this revision only as a control. The Linux
[shutdown and settings failures](local-f685f996.md#replacement-during-shutdown-or-settings-restart)
exclude it under RI-AC03 and RI-AC05. Repeat package and native checks
on the corrected revision.

The [Windows handle and WAL tests](local-f685f996.md#initial-wal-index-on-ntfs),
two [lost responses](local-f685f996.md#windows-transfer-with-a-lost-response)
and [both checkpoints](local-f685f996.md#windows-checkpoints) passed.
The [ext4 trials](local-f685f996.md#linux-power-loss) also passed.
These observations cover the measured power cuts for RI-AC03 and RI-AC05.
The [local archives](candidate-artifacts.md#local-packages-at-f685f996)
and [hosted comparisons](local-f685f996.md#automated-checks) still
require separate installation, recovery and licensing evidence.

## Local checks at 2953deb7

The [Linux x64 package](local-2953deb7.md#portable-and-linux-x64-checks)
passed the checkpoint controls, independent readbacks and both
[ext4 power loss tests](local-2953deb7.md#linux-power-loss).
Exclude the packages after the [failed NTFS retry](local-2953deb7.md#windows-transfer-with-a-lost-response)
under RI-AC03 and RI-AC05.
The [Windows inputs](local-2953deb7.md#windows-preparation)
passed preflight. The [automated repeat](local-2953deb7.md#follow-up-at-fe02c947)
recovered Windows coverage. The Linux proxy findings remain open.

## Local checks at 43976a04

The [acknowledged Windows transfer](local-43976a04.md#acknowledged-windows-transfer)
and [Windows retry](local-43976a04.md#windows-transfer-with-a-lost-response)
passed. The [Linux lost response](local-43976a04.md#linux-transfer-with-a-lost-response)
failed on retry. Exclude these packages under RI-AC03 and RI-AC05.
Keep the earlier desktop and installer
results with the packages they exercised. The [build record](candidate-artifacts.md#local-packages-at-43976a04)
covers the available artifacts only. All release decisions remain open.
The [Linux startup change](local-43976a04.md#linux-startup-correction)
passed source tests. Keep the two guest runs open for the next build.

## Local checks at d20952e9

Exclude these packages after three [Windows checkpoint failures](local-d20952e9.md#windows-power-loss).
The matrix records the evidence available before exclusion. Repeat
the required checks on the replacement revision.

The [automated regression checks](local-d20952e9.md#automated-checks)
and the [four packaged Linux comparisons](local-d20952e9.md#linux-x64-package)
passed. The two Linux Digest findings still fail CodeQL.

| Criteria | Current evidence | Remaining work |
| --- | --- | --- |
| RI-AC02 and RI-AC08 | [Four private packages](candidate-artifacts.md#local-packages-at-d20952e9), [Linux x64 repeat](local-d20952e9.md#disconnected-linux-x64-reconstruction), [Windows x64 ZIP](local-d20952e9.md#disconnected-windows-x64-reconstruction) and [native MSI reconstruction](local-d20952e9.md#disconnected-windows-x64-msi-reconstruction), [two MSI upgrades](local-d20952e9.md#windows-x64-installer-trials), [signed Flatpak update](local-d20952e9.md#signed-flatpak-handover) and [two Flatpak rollbacks](local-d20952e9.md#installed-flatpak-rollback) | Review remaining installed migration requirements. The [portable update](local-d20952e9.md#portable-start-and-login-after-relocation) passed on the second guest |
| RI-AC03 and RI-AC04 | [Historical migration](local-d20952e9.md#worker-recovery-and-older-databases), [overlapping uploads](local-d20952e9.md#overlapping-upload-batches), changed database, mount aliases and replaced subfolder on Linux x64, [NTFS and SMB recovery](local-d20952e9.md#windows-x64-file-identity-and-recovery), [WPF return and recovery](local-d20952e9.md#guided-wpf-migration-and-return) | Complete boundary and integration review. Keep the paired .NET duplicate separate |
| RI-AC03 and RI-AC05 | [Two Linux power loss trials](local-d20952e9.md#linux-power-loss) and [paired desktops](local-d20952e9.md#exchange-between-windows-and-gnome) | Investigate the [Windows checkpoint failure](local-d20952e9.md#windows-power-loss) and complete recovery checks |
| RI-AC05 | [WPF and Rust](local-d20952e9.md#same-windows-account-in-two-sessions) and [service profile](local-d20952e9.md#portable-service-migration) writer exclusion | Retain both earlier service failures and the first directory move refusal. [Explorer login and relocation](local-d20952e9.md#portable-start-and-login-after-relocation) passed on repetition |
| RI-AC05 to RI-AC07 | [GNOME and Job Notebook](local-d20952e9.md#gnome-desktop), [Fedora login and menu](local-d20952e9.md#gnome-menu), [Plasma X11](local-d20952e9.md#plasma-x11-panel), [Xwayland limits](local-d20952e9.md#installed-xwayland-comparison) and [22 Windows trials](local-d20952e9.md#windows-x64-desktop-batch) | Check Windows display, input method, Job Notebook and resource budgets. Retain the host menu and first remount failures |
| RI-AC09 and RI-AC10 | [Source reconstruction](local-d20952e9.md#source-reconstruction), [four inventories](local-d20952e9.md#four-target-notice-review) and [Windows objects](local-d20952e9.md#windows-worker-object-comparison) | Resolve licensing, delivery, independent recipient, CodeQL and final review items |

## Local checks at 2017a1af

Exclude this build after the [subfolder comparison](local-2017a1af.md#a-replaced-subfolder)
and six failures on [three imported database layouts](local-2017a1af.md#imported-account-history).
The [debug corrections](local-2017a1af.md#combined-correction-checks)
passed. The packaged repeat is recorded under [d20952e9](#local-checks-at-d20952e9).
All 822 Rust and 36 Python tests passed with the filesystem checks
under a separate account. Keep the package, native, recipient and
final review gates open. Earlier results apply to their own builds.

## Local checks at 44fb4fa4

The [alias and Save regressions](local-44fb4fa4.md#two-local-regressions)
exclude this revision. Preserve these private builds as controls.
The [12 batch cases](../../tools/rust-qa/prototype/upload_batch_overlap.py)
add a shared-directory and nested-folder check to PAR-03. Require
one POST for each admitted original and the same mapping after restart.
Check both source orders and retain earlier mapping and cleanup controls.
Verify both native x64 packages independently. ARM64 remains experimental.

The [four private packages](candidate-artifacts.md#local-packages-at-44fb4fa4)
passed build verification on the same revision. The two ARM64 results
cover builds only. The following evidence contributes to the named
criteria. Keep each criterion open pending its remaining checks.

| Criteria | Observed on this revision | Remaining evidence |
| --- | --- | --- |
| RI-AC02 and RI-AC08 | [Windows x64 upgrades](local-44fb4fa4.md#windows-x64-installer-trials) from 0.2.2526 and 0.1.4 and Linux x64 update with rollback | Complete installed migration, failure recovery and remaining x64 lifecycle checks |
| RI-AC03 and RI-AC04 | [Linux migration](local-44fb4fa4.md#historical-migration), 18 originals in 18 overlap requests, [conflicting deletion choices](local-44fb4fa4.md#conflicting-choices-about-deleting-the-original) and [NTFS and SMB recovery](local-44fb4fa4.md#windows-x64-file-identity-and-recovery) | Repeat pending upload edits and batches on NTFS and review the [post-upload limitation](local-44fb4fa4.md#edits-after-a-successful-upload) |
| RI-AC05 to RI-AC07 | [GNOME](local-44fb4fa4.md#gnome-desktop) activation, device recovery, portal and Job Notebook trials, [Fedora menu and login](local-44fb4fa4.md#installed-menu-and-login) and [11 Xwayland limits](local-44fb4fa4.md#installed-xwayland-comparison) | Repeat the [interrupted Windows batch](local-44fb4fa4.md#interrupted-windows-desktop-batch) and Windows resource comparison |
| RI-AC09 and RI-AC10 | [Four notice inventories](local-44fb4fa4.md#four-target-notice-review) and separate compiled object comparisons | Resolve the outstanding license, delivery, independent recipient, CodeQL and final review items |

## Local checks at 98cc6afe

Exclude this build after the [batch failures](local-98cc6afe.md#overlapping-batch-failures).
The [four-target review](local-98cc6afe.md#four-target-notice-review)
records source matches and open licensing questions. The earlier
[Notebook comparison](local-0e273981.md#native-installer-exports-and-failed-notebook-comparison)
failed despite a zero guest exit. Verify both exported executables
and their manifests independently of the installer exports.

The [new package record](local-98cc6afe.md) tracks the correction to
the incomplete inventory failures. Require the previous transfer row
to survive the failed scan, the independent upload to finish, and
the edited original to reach the album after recovery. Keep the
[Windows observations](../../tools/rust-qa/windows-local/desktop-connection/README.md#edit-during-an-upload-mapping-commit)
separate from Linux results. Earlier native trials remain controls.

## Local parity at 0e273981

Exclude this revision after the [incomplete inventory failures](local-0e273981.md#incomplete-owner-inventory).
These observations remain historical. Repeat the x64 comparisons
with the corrected package pair.

The [package record](local-0e273981.md) identifies the product images.
Observers `76e3fe8e` and `8d2c576b` have the same Rust tree as the
product. These results cover parts of each requirement. None closes
a work-package gate or carries an earlier package's results forward.

| Requirement | Current Linux x64 evidence | Further comparisons |
| --- | --- | --- |
| PAR-01 Sources and modes | First launch, chooser and three folder modes | Compare the three modes and restart on NTFS |
| PAR-02 Albums and deletion | Offline membership change and interrupted removal | Check album scope, recovery and surviving memberships on both desktops |
| PAR-03 Filters and retries | Held replies, commit barriers, four mapping cases and pending filter edits | Repeat all three edit groups on NTFS |
| PAR-04 History | Both journal interruptions and the 320,000-row reconstruction | Verify signed handover and WPF return |
| PAR-05 Transport | HTTPS and video with isolated Immich | Exchange three photos between desktops and compare permissions |
| PAR-06 Editor | Device creation, retry, outage, repeated loss, import and Quit | Check Windows recovery and both installed resource budgets |
| PAR-07 Accessibility | English and German Orca, IBus and mixed monitor scales | Compare NVDA, composition, scaling and contrast |
| PAR-08 Ownership | Tray restart, queued Quit, paused scan and trayless restore | Check graphical login, competing writers and both Job Notebook trials |
| PAR-09 Packages | Offline rebuild and cold menu repair with retained profile | Verify live refresh, installed updates, both MSI paths and rollback |
| PAR-10 Notifications | Native notification comparisons remain open | Check completion, replacement and the intended profile on both desktops |

Keep the [Linux proxy findings](#linux-digest-proxy-findings), native
acceptance, independent reviews and [recipient evidence](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
open. The Windows ZIP checks do not establish either MSI installation.

## Local parity at 107e3955

The [package record](local-20c5c34d.md#checks-at-107e3955)
identifies the x64 executables. Each row remains open for its Windows
x64 comparison. The [additional checks](local-20c5c34d.md#desktop-profiles-and-notifications)
and [installed GNOME results](local-20c5c34d.md#installed-and-portable-gnome-checks-at-107e3955)
are local observations. No row inherits a result from an excluded build.

| Requirement | Linux x64 evidence | Further comparisons |
| --- | --- | --- |
| PAR-01 Sources and modes | All three folder modes, chooser and path repair | Repeat all three modes on NTFS |
| PAR-02 Albums and deletion | [GNOME duplicate names, reserved titles and offline removal](local-20c5c34d.md#additional-gnome-comparisons-at-107e3955), installed trash rollback | Compare local and remote removal, recovery and surviving albums |
| PAR-03 Filters and retries | Six queued edits on both periodic and watched sources, reordered filters | Repeat the six cases and compare upload order and batching |
| PAR-04 History | Both SQLite journal interruptions, two signed returns | Compare historical imports, active histories and WPF return |
| PAR-05 Transport | HTTPS trust, video and isolated Immich transfer | [Exchange three photos](candidate-checks.md#both-x64-desktops) and compare permission changes |
| PAR-06 Editor | Device creation, recovery, appearance, pending scans and logs | Check both resource budgets and Windows device recovery |
| PAR-07 Accessibility | English and German Orca, Japanese composition and mixed scaling | Check NVDA, input methods, scaling and contrast |
| PAR-08 Ownership | Tray, logout, login replacement and Job Notebook | Verify graphical login, hidden startup and competing writers |
| PAR-09 Packages | Three portable updates with login, installed update, repair in fresh Shell sessions, retained profile and rollback | Verify live refresh and the Windows installer lifecycle |
| PAR-10 Notifications | Warning replacement and opening the original editor | Check completion, replacement and the intended profile in Explorer |

## Package and recipient evidence

For RI-AC09 check the [retained Windows notices](wix-candidate-rebuild.md#verify-the-retained-windows-notices)
against the WiX inputs. The offline file comparison and managed Linux
rehearsal passed at `d806e0b2`. Include the [later Windows jobs](operator-inventory.md#later-windows-assessment-jobs)
in the delivery review. Native binding, operator permissions and
independent access remain open.

For RI-AC09 verify the [MSI database, installed files and embedded guard](candidate-project-receipts.md#check-the-installed-files-against-the-msi).
The two archived pairs passed the static comparison. Both targets
at `e2845a6c` also passed the [committed source comparison](candidate-project-receipts.md#match-the-installer-sources-to-git).
Repeat both checks for each package before assessing its grants.

RI-AC09 now includes [reading back the selected installer sources](candidate-project-receipts.md#check-the-retrieved-installer-sources).
The synthetic control passed. Actual delivery and operator records remain open.

For RI-AC09 compare the [two-download x64 recipe](candidate-project-receipts.md#two-download-windows-x64-reconstruction)
and [native Notebook maps](notebook-downloads.md#check-native-notebook-startup-objects).
Only synthetic controls and the original installer inventory replay passed.
The native comparisons and recipient evidence remain open.

For RI-AC09 require the [WiX source check](candidate-project-receipts.md#check-the-wix-source-directions)
and the [portable comparison](msi-decisions-e2845a6c.md#recheck-the-three-payload-files-before-a-new-msi-decision).
The anonymous fetch and offline controls at `440cff1e` leave both
installer decisions, prior rights and actual recipient access open.

For RI-AC09 account for the [historical transport copies](operator-inventory.md#additional-transport-copies-through-december-22)
and [standalone MSVC Notebook](notebook-downloads.md#what-to-verify-on-a-new-private-run)
separately. The adjacent notices describe a different executable.
Current source recovery leaves earlier access and use rights open.

For RI-AC09 retain the [returned binding comparison](recipient-outputs.md#verify-the-returned-windows-binding)
and [Windows import tables](recipient-outputs.md#compare-windows-imports-and-wix-binary-inputs).
The `4e5c443e` cross-build covered five PE files. The binding used a
synthetic MSI input. Require the actual private pair, independent
recipient records and separate host rights before closing the review.

For RI-AC09 check [source availability and all kit files](candidate-project-receipts.md#verify-source-directions-and-the-windows-kit)
separately. The 500-file reconstruction and synthetic download tests
do not establish permission, recipient access or a native package pass.

For RI-AC09 require [locally built MSI inputs](recipient-outputs.md#rebuild-the-two-installer-dlls)
and retain the [SDK and host records](candidate-project-receipts.md#verify-both-msi-downloads-and-the-x64-recipe).
The `32a3361f` comparison used synthetic receipts. No native binding
or operator entitlement follows from that control.

The [recipient output checks](recipient-outputs.md) cover three
Linux outputs, the inner Windows ZIP and the linked x64 installer.
Local file comparisons alone do not satisfy RI-AC09. Retain the
original access, modification, installation and native evidence.

The [strict comparison at `13cff805`](recipient-inputs.md#complete-comparison-at-13cff805)
rejected incomplete managed reports and malformed native evidence.
RI-AC09 still requires the separate source rebuild, verified native
`recipient.json`, access history and independent installation trial.

The [recipient comparison at `8d59f015`](recipient-inputs.md) regenerated
the three GNU LLVM libraries from selected Git sources and matched
161 WiX paths against the effective subset. The remaining 18 paths,
native SDK handoff, current MSI links and independent recipient trial
are **unperformed**. RI-AC09 remains open.

From `8a82ffcb` require [all 14 substitutions](regular-fixtures.md) in
the two Linux source archives and the Windows x64 kit. Use `3fd136ff`
or a reviewed successor for the corrected SPDX and standalone notices.
Keep RI-AC09 open pending the independent and native checks below.

The [regular source rebuilds](regular-base64.md) used `2d29029e` for
Debian x64 and `7057f31f` for Windows x64 cross-compilation. Both Linux
GUIs relinked with a modified protocol. These are separate Cloud trials.
RI-AC09 still requires the current private packages, actual delivery
and an independent recipient, plus native checks on the same product.

The [Windows download check](windows-support-recovery.md) at
`9e158880` covers both architectures and the mixed x64 source
kit. The six helper hashes matched historical Windows files.
The new attachments and service references were simulated.
The separate [Windows x64 and GNOME checks](candidate-checks.md)
remain pending on new packages.

RI-AC09 remains open after the [public retrieval trial](public-project-dabdd611.md).
Both private MSI stages have synthetic source checks and an x64 recipe
control. The [new native binding](candidate-project-receipts.md#disconnected-windows-x64-binding),
actual recipient evidence and grants are outstanding.

**Package qualification must restart.** The [two recovery fixes](recovery-9694c2ee.md)
are required on both x64 platforms. The following `e2845a6c` table and
ARM64 results describe the historical packages only. Repeat RI-AC01
through RI-AC10 for the new product. Linux development tests extend
RI-AC04 and RI-AC05 evidence. Keep the two original MSIs with their
own assessments. A new pair needs its own file and package review.

The [Linux x64 rehearsal](linux-recovery-9694c2ee.md) adds packaged
worker evidence for RI-AC04 and RI-AC05. It verifies source reconstruction,
five fonts, reimport and separate LGPL relinks for RI-AC09. The
[MSVC notice comparison](notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
and [161 WiX paths](wix-candidate-rebuild.md#recheck-at-the-recovery-commit)
also used `9694c2ee`. All were internal trials. No hosted package set,
licensed Windows build, native desktop session or external recipient
was verified in these trials.

RI-AC09 remains open. Test the [early Windows download](../../tools/rust-qa/prototype/offline/candidate-project.md) separately
from historical source access, actual recipient rebuilds and native checks.
There is no new paired package or hosted private receipt.

The [WiX source replay](wix-candidate-rebuild.md) at `0ac609db`
reproduced 161 SDK paths from the early project and public texts.
Require the remaining 18 native paths, actual grants, source access
and a separate independent rebuild before concluding RI-AC09.

The [edited diagnostic](wix-candidate-rebuild.md#edited-source-and-credit-comparison)
at `7808b73a` preserved all 26 managed outputs and restored the
credit in three files. This is separate from the regular SDK and
does not qualify any new product binding.

The [additional notice trial](wix-candidate-trial.md) at `572f750b`
reproduced the 162-entry managed package and a reversible source
edit. The 180-entry native map is a projection. Windows packaging,
actual source delivery and the independent recipient remain open.

Verify the [standalone x64 test programs](notebook-downloads.md)
separately from both MSIs. The [Windows notice rehearsal](notebook-downloads.md#what-the-rehearsal-established)
at `b91fde23` matched 137 dependencies. Compiler units on native
Windows and independent access remain open. Historical imports and
the [complete Linux readback](candidate-project-receipts.md#readback-of-all-34-late-linux-program-listings)
do not establish recipient delivery.

Use `9dfd5c07` or a reviewed descendant for the [local evidence
checks](candidate-checks.md#private-x64-candidate-checks). The regression
tests cover two ways RI-AC08 could incorrectly pass. Recheck the
native evidence with assertions enabled for MSI and the complete
signed update logs on GNOME. Neither local test ran in Cloud.

## Experimental ARM64 builds

The user's decision of 2026-12-12 applies to every work package and
acceptance row below. Both ARM64 targets require a successful package
build from the same revision as the x64 packages. Record the revision,
build result and artifact for each. A failed or missing package build
blocks release. A compiler probe or a previous .NET package cannot
establish that the Rust release package built successfully.

| Experimental target | Required build | Historical evidence |
| --- | --- | --- |
| Windows ARM64 | ARM64 MSI | [Built 0.2.2526](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17382824138) at `e2845a6c` |
| Linux ARM64 | aarch64 Flatpak | [Built](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778/artifacts/17382578806) at `e2845a6c`. [Both package digests](candidate-artifacts.md#named-imports-at-e2845a6c) matched |

Keep ARM64 test failures, unavailable environments and untested behavior
visible as diagnostics. They do not block release on their own. Never
report a runtime pass from a build result. Both x64 targets still require
native acceptance. The [Windows ARM64 observations](#deferred-windows-arm64-tests)
remain available for follow-up.

## Acceptance at e2845a6c

**No release candidate yet.** Use this table with the [package evidence](#candidate-build-evidence).
Record the product and observer revisions separately. The [earlier
criterion results](#earlier-criterion-results) retain useful controls.
Do not transfer runtime results or the VCRUNTIME requirement from
`56a25007`. Its [committed-upload stop failure](../status.md#stop-during-a-committed-upload-after-56a25007)
excludes it from both sides of the upgrade.

| Criterion | Evidence and remaining action |
| --- | --- |
| RI-AC01 | Open. Complete the [ten comparisons](#parity-at-e2845a6c) and remaining RW-01 through RW-07 exit checks. |
| RI-AC02 | Passed at `e2845a6c`. [Independent runtime review](../status.md#current-x64-handoff-and-preflight-at-e2845a6c) and [all four builds](candidate-artifacts.md#named-imports-at-e2845a6c) agree. The Windows applications use LLVM-MinGW and system UCRT. Check the [Rust starter, guard and event resource](candidate-e2845a6c.md#check-the-windows-support-programs-and-spdx-generators) separately from build tools. |
| RI-AC03 | Open. Repeat [both profile directions](candidate-checks.md#both-x64-desktops) with WAL, casing differences, repairs, power loss and full storage. Check originals after restart. |
| RI-AC04 | Open. [Worker tests](../status.md#private-products-and-msi-conclusions-at-e2845a6c) covered settings races, late edits and rollback refusal. Complete independent review and native NTFS, portal and transport cases. |
| RI-AC05 | Open. [Linux stop and editor disconnect](candidate-e2845a6c.md#gnome-x64) passed. Check sign-out, [cross-session ownership](rw02-cross-session.md), old/new writers, login and tray on the two local systems. |
| RI-AC06 | Open. [Hosted GNOME](../status.md#private-products-and-msi-conclusions-at-e2845a6c) passed. Verify accessibility, graphics recovery, portal denial and same-machine resource budgets locally. |
| RI-AC07 | Open for this pair. [Windows Job Notebook inputs](../../tools/rust-qa/windows-local/desktop-connection/README.md#job-notebook-on-a-separate-cold-desktop) matched and [Linux rebuilt](linux-public-e2845a6c.md#build-observations). [Both graphs](candidate-e2845a6c.md#check-both-job-notebook-graphs) matched. Run Job Notebook beside the product on each x64 desktop. |
| RI-AC08 | Open. [Transfer and companion checks](candidate-e2845a6c.md#check-the-product-without-installing-it) passed. Repeat offline binding, installation, upgrade from `6860e960`, repair, removal, rollback and [signed Linux return](candidate-checks.md#signed-update-at-e2845a6c). |
| RI-AC09 | Open. [Both MSI assessments](msi-decisions-e2845a6c.md) cover the files and package. Complete [operator and recipient evidence](#operator-and-recipient-evidence) and inspect installed notices after repair. |
| RI-AC10 | Open. Independent migration and final integration reviews require all unresolved failures, missing evidence and actual native results. |

### Operator and recipient evidence

Keep contracts, access records and recipient confirmations private.
The [95cd12f8 trial](windows-project-recovery.md) checked a single-commit
restore, the Microsoft import and WiX comparisons and offline x64
compilation in Cloud. Request independent evidence for the actual
delivery and compare that build to its own receipts.
Use the [93-revision comparison](candidate-source-clocks.md) to prioritize
the 56 Windows listings with no matching candidate input at their start.
The [56 original ZIPs](early-windows.md) matched the listings at
`e42291e0`. A fresh comparison reproduced the report from 39 public
Git revisions and four Microsoft crates. Historical access, actual
grants and independent recipient builds remain open.
Review the [34 Linux cases](candidate-project-receipts.md#which-copies-need-attention)
and recheck the 21 embedded projects against the [seven retained transfers](candidate-project-receipts.md#check-the-contents-independently).
The new 23-archive workflow still lacks a real private delivery record.
Perform these checks separately for historical downloads and the present
products. The QA transfer is not a source distribution.
Compare the [five private working copies](operator-inventory.md#compare-private-working-copies)
covering 22,484 original IDs, twelve WiX diagnostics, [119 earlier additions](operator-inventory.md#later-windows-uploads-and-five-msi-copies)
and 71 later listings. Review any further supplements as well.
Check all 47 historical transport copies and the five ARM64 installer listings
without a separate Windows kit. Recovery from public sources at `f9414b2f`
covered imports and probe inputs. Actual delivery and independent
compilation remain open. Keep unknown recipients and later uploads
open until investigated.

1. Establish who could obtain each [copy](candidate-access-e2845a6c.md),
   when, through which service and on what terms. Check the [Microsoft
   build entitlements](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction),
   [local compiler usage](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026),
   [Windows .NET use and transfer limits](wix-microsoft.md#windows-net-and-nuget),
   [six signed package records](wix-nuget-e2845a6c.md#the-six-original-sdk-packages),
   [historical local discs](wix-operator-history.md#historical-msi-discs),
   historical [Util runtime](microsoft-operator-e2845a6c.md#historical-util-runtime-rights)
   and [Windows update](wix-update.md) redistribution grants separately.
2. Record [WiX 6 coverage or exemption](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
   for each relevant period. Resolve [both historical Candle sources](wix-candle-sources.md).
   Use the [partial FireGiant source match](wix-candle-sources.md#firegiant-distribution-comparison)
   and confirm the complete sources and terms of all [four nested actions](wix-util-downloads.md#actions-inside-the-historical-test-packages).
   Resolve the [debug engine and other test files](wix-burn-fixtures.md)
   in the 24 earlier TARs, including [four icon copies per TAR](wix-burn-icon.md)
   inside test programs. Verify the [web application sample terms](wix-web-fixtures.md),
   including [MVC 3 JavaScript rights](wix-mvc3.md#what-the-operator-needs-to-verify)
   and the [Unobtrusive Validation acquisition channel](wix-web-channels.md)
   for each sample. Review [source in earlier build instructions](wix-operator-e2845a6c.md#source-copies-in-build-instructions).
   Check permission for the [embedded
   validation DLLs and scripts](wix-cub.md) as well. The [selected
   historical inputs](wix-sdk-selected.md) reproduced 161 of 179 SDK
   paths. The [Linux SDK references](wix-sdk-selected.md#disconnected-linux-build)
   gave the same outputs without separate MSBuild packages. Test
   the remaining six native programs at 18 paths locally. Use the
   [.NET checks](wix-dotnet-inputs.md#windows-guest) and
   [Visual Studio checks](wix-vs-inputs.md#windows-guest) to diagnose
   tool selection and temporary directory behavior.
   Repeat the [two source checks](wix-selected-texts.md)
   from [public Git objects](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
   on the recipient's own system. Both Cloud profiles matched. Verify the
   [managed source acquisition](wix-dtf-trial.md#acquire-only-the-managed-originals) and
   [empty DTF table on Windows](wix-dtf-trial.md#local-windows-test-still-required)
   separately. Check the [source of the 396 installer messages](wix-dtf-history.md)
   before any transfer. Check [SDK header references](wix-header-comments.md)
   and run the [local DUtil comparison](wix-header-comments.md#local-windows-object-comparison)
   when assessing the edited source variant. Both managed comparisons matched the 33 common
   x64 files. Neither modified library qualifies for the historical
   product build on that basis.
   A [separate edited selection](wix-edited-texts.md) passed the Linux
   comparison without either original archive. Repeat its [native SDK
   build](wix-edited-texts.md#native-build), product binding and capture
   on a licensed host before relying on it. All three are pending.
   Keep the [hosted comparison](wix-sdk-notices.md#hosted-comment-comparison)
   separate. It derives the edited ZIP from the full TAR and uses the
   corrected configuration. Verify the [40 regenerated declarations](wix-mask-review.md#regenerate-the-remaining-definitions)
   and all four edited source notices. Record whether the recipient
   [prepared](wix-project-texts.md) or received the ZIP. The [direct Linux CLI check](wix-edited-cli.md)
   avoids two inputs and leaves Windows product binding open.
   The [editable 12-file comparison](wix-edited-cli.md#prepare-editable-net-10-sources)
   checks local changes with two toolchains. Obtain the recipient's
   own results separately. Preserve the [guest reports](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
   separately from trial notes. With `dde66eac` supply both guest
   reports at capture and operator review. Confirm the origin and
   actual tool rights independently. For text selections require
   [local reconstruction](recipient-sdk-e2845a6c.md#reconstruct-the-source-archive)
   and check `subsetReplayedLocally` at operator review. Check [Windows access periods](operator-inventory.md#match-windows-installer-listings-to-sources-and-media)
   for both linked and final copies and [FireGiant evidence](wix-ui-history.md)
   for the affected companions.
   Keep the MS-RL sources and notices for distributed WiX code separate
   from the [AGPL build and installation materials](wix-operator-e2845a6c.md#two-different-source-obligations).
3. Match each binary with the [preferred editable sources, changes,
   generators, scripts and notices](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work).
   Review [delayed uploads](delayed-assessments.md) and account for
   licenses accompanying both project sources and compiled probes.
   Include the [14 historical Linux uploads](assessment-access-e2845a6c.md#linux-replay-packages-missing-from-the-later-inventory).
   The [three matched source sets](assessment-access-e2845a6c.md#matching-sources-for-the-14-uploads)
   cover their recorded outputs. Verify the actual route, dates, costs
   and equivalent access. A successful
   download today does not prove what accompanied a previous copy.
4. On independently supplied systems follow the [Linux reconstruction](linux-public-e2845a6c.md#disconnected-ubuntu-vm)
   and [modified editor check](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction),
   [Windows reconstruction](windows-public-e2845a6c.md) and [offline MSI binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
   Retain the recipient's own logs and [compare all five outputs](recipient-record-e2845a6c.md).
   Retain the [Microsoft reference notices](wix-reference-terms.md)
   and the four [Windows SDK license and notice files](wix-reference-terms.md#windows-support-and-notices)
   separately from the recipient's tool and account records. Check the
   Windows-only preview with the recipient's own media before entering
   the guest. Leave the extracted support DLLs on the preparation host.
   For the MSI [stage the source notices](wix-reference-terms.md#source-notices-before-use)
   and [verify the SDK supplement](recipient-sdk-e2845a6c.md). Review
   raw pack matches independently of the full SDK receipt comparison.
   Both input profiles passed preflight only. Verify actual access
   and reconstruction on the independent host.
   The [restored notice trial](recipient-notices-e2845a6c.md) changes the
   SDK and cannot qualify an original installer.
   The [direct compiler](recipient-direct-e2845a6c.md) passed extraction
   through the original builder on Linux. Run its synthetic and product
   checks separately in the offline VM. Neither projection is a build.

### Parity at e2845a6c

All rows still require local evidence. Start with the [Windows](candidate-e2845a6c.md#windows-x64)
and [GNOME](candidate-e2845a6c.md#gnome-x64) commands. Use the [paired
exchange](candidate-checks.md#both-x64-desktops) and synthetic C# controls
for the [plan requirements](../rust-rewrite-plan.md#product-parity-matrix).
Record both x64 results separately with the first failure and any repeat.

| Requirement | Comparison and expected result |
| --- | --- |
| PAR-01 | Add and edit several roots. Compare startup, new files and legacy mode fallback for uploadNew, uploadAll and sync. |
| PAR-02 | Compare exact membership for named and folder albums, duplicate names and unassigned media. Verify guarded rename, local deletion, trash and recovery. |
| PAR-03 | Check exclusions, recursion, readiness, native watches and batching. First attempts precede retries and reordering preserves active transfers. |
| PAR-04 | Reopen after interruption. Unchanged files require no new transfer, repairs and tombstones survive and Last Sync never regresses. |
| PAR-05 | Compare HTTPS, explicit HTTP, permissions, fallback and reconnect. A changed address without a new key sends nothing. An incomplete inventory cannot authorize removal. |
| PAR-06 | Check drafts, validation, Save, Apply, update link and logs. A rejected draft leaves saved values intact and failed restart remains visible. |
| PAR-07 | Verify DE and EN, keyboard, screen readers, IME, scaling and contrast. Display paths must preserve portal identity. |
| PAR-08 | Check launch aliases, competing writers, tray restart, Quit and logout during upload. Confirm one late arrival and no duplicates after two restarts. |
| PAR-09 | Test both x64 upgrade paths and repair. Preserve files, grants and history across rollback and verify remote side effects independently. |
| PAR-10 | Check native warning replacement, completion, denial and activation of the intended profile on each desktop. |

## Candidate build evidence

Use [e2845a6c](candidate-artifacts.md#named-imports-at-e2845a6c)
for all four packages. [Native x64 acceptance](candidate-e2845a6c.md)
is **not run**. Use `6860e960` for both predecessor packages. Exclude
`162a2286`, `c8d37c87`, `56a25007`, `e21ffcf5` and `df6299b1`.

| Scope | Observed on e2845a6c | Still required |
| --- | --- | --- |
| Windows packages | Named starter and guard imports, Rust resource DLL, four independent application builds, two MSI bindings per target, exact companions, cabinet and string checks | [Native x64 tests](candidate-e2845a6c.md#windows-x64), including system export comparison and UCRT |
| Linux x64 public inputs | [Anonymous reconstruction](linux-public-e2845a6c.md#build-observations) matched both sets of host references. Ubuntu reproduced the packages, Notebook and modified Wayland link with three import diagnostics. [Eight control imports](linux-public-e2845a6c.md#importer-comparison) isolated the diagnostics to Flatpak 1.14.6. Both 1.16.6 readbacks matched | External recipient access, GNOME import and local modified installation |
| Windows x64 public inputs | [All five images](windows-public-e2845a6c.md), [portable ZIP, payload and historical recipe](windows-installer-public-e2845a6c.md) matched without a Windows archive. All intermediate link hashes matched at the hosted work path | Actual recipient trial, operator evidence and native binding with the original source-built SDK |
| Earlier WiX copies outside the current MSI pair | [50 original ZIPs](wix-util-downloads.md) verified, 26 Util links without companions and 24 final downloads including the entire WiX TAR, [Candle 2 license and WiX 3.11.1 DLL identified](wix-candle-sources.md), [13 managed resources reproduced](wix3-library.md) | Trace supplier rights, earlier recipients, source delivery, notices and the two separate Candle grants and [KB2937592 redistribution](wix-update.md) |
| Public x64 [recipient records](recipient-record-e2845a6c.md#internal-public-profile-controls) | Rebuilt Windows payload compared against 22 files. [MSI-only control](recipient-record-e2845a6c.md#internal-msi-control) used 26 inputs and a copied installer. Three Linux 12-file profile checks used copied programs. [Historical Linux run 1](candidate-access-e2845a6c.md#bundled-sources-in-linux-run-1) included 489 inputs and its own pack | Independent recipient proof, actual delivery, dates, grants and notices for each copy |
| Linux packages | Both package builds, hosted GNOME portable and Flatpak runs, x64 reimport and hosted Immich trial | [Local GNOME tests](candidate-e2845a6c.md#gnome-x64), including the signed return |
| Profile integrity | Nine additional packaged worker trials including stop, disconnect, late edit, rollback and safe refusal | [Both x64 systems](candidate-e2845a6c.md#both-x64-systems), NTFS and native mounts |
| Editable inputs and separate test programs | [ring generators and objects](ring-recipient-e2845a6c.md), [SQLite generators](sqlite-recipient-e2845a6c.md), [Notebook relink](notebook-recipient-e2845a6c.md), [Windows alternative](windows-notebook-e2845a6c.md) and [three private trial folders](source-duties-e2845a6c.md#prepare-the-reduced-trial-directories) with 29 checked files | [SQLite helper grants](sqlite-helpers-e2845a6c.md#sqlite-specific-helpers), standalone notices, actual independent access and native trials |
| Additional Windows tools | [Six-tool ZIP](windows-vm-kit-e2845a6c.md) from two builds, [50-program notice supplement](windows-vm-notices-e2845a6c.md), [Notebook ZIP](windows-notebook-e2845a6c.md#stage-the-private-windows-test-zip) and Linux rehearsal of 17 access and 76 wire cases | [Native guest trials](windows-vm-guest-e2845a6c.md), [Notebook sessions](windows-notebook-e2845a6c.md#optional-replacement-trial-on-local-windows-x64), loaded modules, notice visibility and independent access |
| Private alternatives | [44-program ZIP](windows-workspace-kit-e2845a6c.md) with five matching target graphs and two source preparations. [Filtered SQLite](sqlite-variant-e2845a6c.md) passed 239 persistence cases in isolation and failed both original contract checks as expected | [Windows VM trial](windows-workspace-guest-e2845a6c.md), editable inputs for the original SQLite build and independent reproduction |
| WiX compiler modification | [856 manifest entries](wix-edit-e2845a6c.md) reproduced the alternative compiler offline. Two independent edits of the managed CLI ran in this Cloud. Native change checked statically | External access, actual product compiler sources and recipient modification and installation of the product |
| WiX helper runtime sources | [30 objects and 337 toolchain headers](wix-runtime-e2845a6c.md) checked offline. Separate [same-Cloud trial](wix-net10-e2845a6c.md#anonymous-rehearsal) verified 2,604 manifest rows and the 12-file alternative | Other inline code, actual transfers, external recipient rebuild and original MSVC helper remain separate |
| WiX direct .NET 10 trial | [41 project files and four original inputs](wix-net10-e2845a6c.md) reproduced a separate compiler without NuGet packages. Both guarded templates compiled to 109 symbols twice per target on Linux | Windows library comparison, native helper, both inert bindings per target, original rights and product qualification |
| WiX configuration notice diagnostic | [Both SDKs and synthetic targets](wix-sdk-notices.md#hosted-results-at-db6a23e2) verified separately with restored prolog. [Both PackageCode projections and x64 recipe](recipient-notices-e2845a6c.md) matched offline | Disconnected x64 product binding with restored notice, historical receipts and earlier access |
| Product WiX 6.0.2 SDK | [161 of 179 paths](wix-sdk-offline-e2845a6c.md), 26 managed outputs and five assembly checks matched both product receipts offline. [Hosted Windows](wix-sdk-offline-e2845a6c.md#hosted-windows-control-at-999ba07d) reproduced all 179 and 193 paths and both fixture pairs | Disconnected Windows SDK and fixture checks, local product rebuild, third-party rights and external access |
| WiX source reconstruction | [1,034 and 862 ZIP entries](wix-upstream-e2845a6c.md), alternative native helper and [23 manifests](wix-nuget-e2845a6c.md#reference-packs-and-client-flags) checked offline | Service scope, authority, independent acquisition, product rebuild and effective source access |
| Alternative build tools | [SQLite with the original source ID](sqlite-helpers-e2845a6c.md), [50 Windows test programs](windows-modifications-e2845a6c.md#what-the-tool-comparison-measures), [modified Notebook](windows-notebook-e2845a6c.md#change-a-label-from-the-filtered-source-kit) [34-file WiX CLI](wix-mingw-e2845a6c.md) and [stable NuGet variant](wix-nuget-e2845a6c.md) reproduced privately | Separate VM receipts, native behavior, two synthetic bindings per MSI target and rights on earlier copies |
| Filtered rebuild | [Ubuntu](linux-recipient-e2845a6c.md#filtered-ubuntu-check) reproduced the portable, Flatpak and modified Wayland link. [Windows](windows-payloads-e2845a6c.md) reproduced all ten images, both notice archives, payload ZIPs and MSI recipes from filtered sources plus seven original records. [Reduced Linux rebuild](linux-fixtures-e2845a6c.md#comparison-with-retained-programs) matched Ubuntu without the six fixtures. [Additional Windows filter](windows-fixtures-e2845a6c.md) reproduced both complete payloads and all four Cargo profiles without the DLL and Wasm fixtures. [Editor and worker edits](windows-modifications-e2845a6c.md#check-the-application-pair) changed both images and reverting restored both hashes. [One-commit MSI comparison](windows-recipient-e2845a6c.md#single-commit-x64-installer-recipe) passed | External recipient access and reconstruction, native MSI binding, [device loss](device-recovery-e2845a6c.md) on Windows |
| RI-AC09 | [Regular sources](cargo-regular-2.md), [joint preparation](source-duties-e2845a6c.md#stage-the-filtered-inputs-together), [WiX CLI](wix-recipient-e2845a6c.md), [21 support libraries](wix-mingw-e2845a6c.md#compare-the-21-support-dlls) and [file and package decisions](msi-decisions-e2845a6c.md) for the intact MSI pairs | [Operator rights and prior downloads](candidate-access-e2845a6c.md), independent recipient testing after the [Linux](linux-recipient-e2845a6c.md) and [Windows](windows-recipient-e2845a6c.md) simulations, [source delivery](source-duties-e2845a6c.md) and installed notice review |

### Earlier results at 6860e960

| Scope | Observed on 6860e960 | Still required |
| --- | --- | --- |
| Windows packages | LLVM-MinGW editor and worker, system UCRT starter, repeated links, exact cabinets, process guards, compiler and message records, both companions, x64 offline recipe and input staging | [Clean launch, upgrades and local rebuild](candidate-6860e960.md#windows-x64), process refusal, rollback, event ownership, repair, removal and installed credits |
| Linux packages | Both native builds and hosted GNOME runs, x64 offline reimport, Immich 3.4.2, shutdown, disconnect and late-edit preservation | [GNOME checks](candidate-6860e960.md#gnome-x64), real session change, signed updates and return, installed credits and recipient relink |
| Profile integrity | Live edit and rollback on tmpfs, safe refusal on OverlayFS, separate peer and workspace checks | [Native parity and exchange](candidate-6860e960.md#both-x64-systems), NTFS, interrupted saves, identity, migration and restoration |
| RI-AC09 | [Regular source decisions](cargo-regular-2.md) complete for these kits. [Full SDK and product binder](wix-sdk-build.md#product-binding) checked separately. [MSI review](msi-llvm-review.md) matched the 94 Rust texts, ten dated lines, two shaders, 46 worker objects and IETF reference. The current x64 ZIP and MSI contain the indexed BSD notice. [Editor](msi-editor-terms.md), [worker](msi-worker-terms.md) and [notice](msi-notice-terms.md#complete-documents-in-the-llvm-mingw-archives) checks repeated. All 17 companion records per target accounted for. [Paired checks](msi-rights-6860e960.md) matched the 186 excerpt decisions and 213 mixed passages per ZIP. Each database retained all 106 constraints with zero descriptions and the project comment. [Additional evidence](msi-coverage-6860e960.md) covers all notice paths and all 55 action positions per target. [SPDX supplements](msi-spdx-6860e960.md) reproduced with partial credits. Both notice containers, all 22 table streams and the summaries matched per product. [Range checks](msi-snippets-6860e960.md) verified 233 decisions and [database selection](msi-schema-scope.md) covered 361 records per target. [Copying decisions](msi-obligations-6860e960.md) extend coverage to 1,168 x64 and 1,167 ARM64 conclusions. [Operator comparison](msi-operator-obligations.md) matched four executable sections using imports by name. | Remaining constituent and collective rights, [operator inputs](wix-operator-scope.md), [operator records](wix-operator-history.md), [host agreements](wix-host-rights.md), editor, worker, notice ZIP and whole package per MSI, recipient builds |

### Earlier results at 35097ab0

| Scope | Observed on 35097ab0 | Still required |
| --- | --- | --- |
| Windows packages | LLVM-MinGW editor and worker, system UCRT starter, repeated links, exact cabinets, process guards, compiler and message records, both companions, x64 offline recipe and input staging | [Clean launch, upgrades and local rebuild](candidate-35097ab0.md#windows-x64), process refusal, rollback, event ownership, repair, removal and installed credits |
| Linux packages | Both native builds and hosted GNOME runs, x64 offline reimport, Immich 3.4.2, shutdown, disconnect and late-edit preservation | [GNOME checks](candidate-35097ab0.md#gnome-x64), real session change, signed updates and return, installed credits and recipient relink |
| Profile integrity | Live edit and rollback on tmpfs, safe refusal on OverlayFS, separate peer and workspace checks | [Native parity and exchange](candidate-35097ab0.md#both-x64-systems), NTFS, interrupted saves, identity, migration and restoration |
| RI-AC09 | [Regular source decisions](cargo-regular-2.md) complete for these kits. [Full SDK and product binder](wix-sdk-build.md#product-binding) checked separately. [MSI review](msi-llvm-review.md) matched the 94 Rust texts, ten dated lines, two shaders, 46 worker objects and IETF reference. The current x64 ZIP and MSI contain the indexed BSD notice. [Editor](msi-editor-terms.md), [worker](msi-worker-terms.md) and [notice](msi-notice-terms.md#complete-documents-in-the-llvm-mingw-archives) checks repeated. All 17 companion records per target accounted for. [Supplement](msi-rights-35097ab0.md) matched pxfm data, 27,993 worker sections outside relocation fields, 186 excerpt decisions per ZIP and 104 WiX descriptions per MSI. | Generated text scope, [operator history](wix-operator-history.md), [host agreements](wix-host-rights.md), editor, worker, notice ZIP and whole package per MSI, recipient builds |

### Earlier results at c77a5a00

| Scope | Observed on c77a5a00 | Still required |
| --- | --- | --- |
| Windows packages | LLVM-MinGW editor and worker, system UCRT starter, repeated links, exact cabinets, process guards, compiler and message records, both companions, x64 offline recipe and input staging | [Clean launch, upgrades and local rebuild](candidate-c77a5a00.md#windows-x64), process refusal, rollback, event ownership, repair, removal and installed credits |
| Linux packages | Both native builds and hosted GNOME runs, x64 offline reimport, Immich 3.4.2, shutdown, disconnect and late-edit preservation | [GNOME checks](candidate-c77a5a00.md#gnome-x64), real session change, signed updates and return, installed credits and recipient relink |
| Profile integrity | Live edit and rollback on tmpfs, safe refusal on OverlayFS, separate peer and workspace checks | [Native parity and exchange](candidate-c77a5a00.md#both-x64-systems), NTFS, interrupted saves, identity, migration and restoration |
| RI-AC09 | [Regular source decisions](cargo-regular-2.md) complete for these kits. [Full SDK and product binder](wix-sdk-build.md#product-binding) checked separately. [MSI review](msi-llvm-review.md) matched the 94 Rust texts, ten dated lines, two shaders, 46 worker objects and IETF reference. The x64 BSD notices accompany the transfer separately. | [Operator history](wix-operator-history.md), [host agreements](wix-host-rights.md), editor, worker, notice ZIP and whole package per MSI, recipient builds |

### Earlier results at af03720d

| Scope | Observed on af03720d | Still required |
| --- | --- | --- |
| Windows packages | LLVM-MinGW editor and worker, system UCRT starter, repeated links, exact cabinets, process guards, compiler and message records, both companions, x64 offline recipe and input staging | [Clean launch, upgrades and local rebuild](candidate-af03720d.md#windows-x64), process refusal, rollback, event ownership, repair, removal and installed credits |
| Linux packages | Both native builds and hosted GNOME runs, x64 offline reimport, Immich 3.4.2, shutdown, disconnect and late-edit preservation | [GNOME checks](candidate-af03720d.md#gnome-x64), real session change, signed updates and return, installed credits and recipient relink |
| Profile integrity | Live edit and rollback on tmpfs, safe refusal on OverlayFS, separate peer and workspace checks | [Native parity and exchange](candidate-af03720d.md#both-x64-systems), NTFS, interrupted saves, identity, migration and restoration |
| RI-AC09 | [Regular source decisions](cargo-regular-2.md) complete for these kits. [Full SDK and product binder](wix-sdk-build.md#product-binding) checked separately. [MSI review](msi-llvm-review.md) matched the original companions, native objects, Rust libraries and notice collections. | [Operator history](wix-operator-history.md), [host agreements](wix-host-rights.md), editor, worker, notice ZIP and whole package per MSI, recipient builds |

### Earlier results at 0caf8165

| Scope | Observed on 0caf8165 | Still required |
| --- | --- | --- |
| Windows packages | Source-built compiler, repeated links, exact cabinets, process guards, compiler and message records, both companions, x64 offline recipe and input staging | [Two upgrades and local rebuild](candidate-0caf8165.md#windows-x64), process refusal, rollback, event ownership, repair, removal and installed credits |
| Linux packages | Both native builds and hosted GNOME runs, x64 offline reimport, Immich 3.4.2, shutdown, disconnect and late-edit preservation | [GNOME checks](candidate-0caf8165.md#gnome-x64), real session change, signed updates and return, installed credits and recipient relink |
| Profile integrity | Live edit and rollback on tmpfs, safe refusal on OverlayFS, separate peer and workspace checks | [Native parity and exchange](candidate-0caf8165.md#both-x64-systems), NTFS, interrupted saves, identity, migration and restoration |
| RI-AC09 | [Regular source decisions](cargo-regular-2.md) complete for these kits. [Full SDK and product binder](wix-sdk-build.md#product-binding) checked separately. [MSI review](msi-license-0caf8165.md) resolved four files per target. [Additional records](msi-license-0caf8165.md#supplemental-findings-for-the-three-open-files) trace every notice member and five embedded font declarations per editor. [GNU LLVM trial](windows-gnullvm.md) separate from the installed builds. | [Operator history](wix-operator-history.md), [host and redistribution evidence](wix-host-rights.md), editor, worker, notice ZIP and whole package per MSI, recipient builds |

### Earlier results at 07e3a7ef

| Earlier scope | Observed on 07e3a7ef | Still required |
| --- | --- | --- |
| Stop and recovery | Four Stop and four disconnect cases passed on the packaged worker. The isolated Immich 3.4.2 trial found no duplicate after restart. | Third GNOME login, Windows sign-out, pipe loss and actual desktop shutdown |
| SQLite and profile return | Two 320,000-row Rust copy probes, signed-worker snapshots and [nine independent C# reads](../status.md#packaged-worker-and-c-readback) passed. | Installed WPF and Flatpak transitions, NTFS and native recovery on both x64 platforms |
| Desktop | Private portal tests and both hosted GNOME smoke tests passed. | Two timed Open logs trials, chooser and tray, accessibility, graphics and paired exchange |
| Package verification | All [four packages and 20 archives](candidate-artifacts.md#upload-stop-at-07e3a7ef) passed. The two MSI upgrade inputs matched. | Both real MSI upgrades, repairs and removal, native offline rebuilds and signed Flatpak return |
| RI-AC09 | [261 historical source decisions](cargo-notice-review-07e3a7ef.md), notices, five fonts, both MSI inventories and eight compiler package lists matched. | [Ten historical source decisions](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys), installed credits, [Linux relink materials](wayland-license-07e3a7ef.md), executable and runtime terms, [MSI conclusions and WiX operator terms](wix-license-07e3a7ef.md) |

The earlier ten source decisions remain open for the original archives.
The [Linux x64 rebuild and Wayland relink](license-build-01bab378.md#offline-package-and-link-comparisons)
predate the new paired build. Repeat the recipient check for this revision.

### Excluded package at 56a25007

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548905)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548914)
builds passed at `56a250079d0ebbe4f2751c9714648ad801ea706e`.
[The blocked summary comparison](../status.md#stop-during-a-committed-upload-after-56a25007) disqualified `56a25007`. The first local fix passed nine Linux trials. A [full pipe](../status.md#cloud-validation-after-the-full-pipe-fix) exposed a second blocked write.

The [package parity table](candidate-56a25007-parity.md) covers the
application-selected recovery and settings paths. The previous x64
results are controls. This package is excluded from release consideration.

[All 777 Rust tests](../status.md#private-packages-at-56a25007) passed. Two Fedora builds reproduced the inventory worker and receipt. Both experimental ARM64 package builds passed.

[All four builds and the runtime comparison](../status.md#verified-package-inputs-at-56a25007) passed. GNOME passed 29 local cases and their independent replay.

[The GNOME and independent build comparisons](../status.md#gnome-and-independent-builds-at-56a25007) passed. Two Ubuntu runs measured identical workers per architecture. The corrected worker selection passed on Ubuntu x64.

[All 271 open Cargo keys](../status.md#cargo-source-comparison-at-56a25007) have source comparisons. RI-AC09 remains open for license decisions, including the separate installer records.

[The 26 handovers and 21 Flatpak cases](../status.md#flatpak-and-profile-handover-at-56a25007) have successful reports. Opening the log directory intermittently failed on both packages. Both installed returns are recorded separately below.

[46 Linux worker cases and four interrupted trash profiles](../status.md#linux-short-comparisons-and-interrupted-trash-at-56a25007) passed. The Windows comparison is prepared.

[Both installed Linux returns](../status.md#installed-signed-returns-at-56a25007) preserved the original row IDs. The second update recovered after interruption.

[All 23 local Windows x64 desktop cases](../status.md#windows-snapshot-series-at-56a25007) passed on one verified snapshot and passed replay. Local installer and further NTFS trials remain open.

[The large Linux histories](../status.md#large-linux-imports-and-recovery-at-56a25007) preserved 320,000 mappings. All 20 import interruptions and four full-volume comparisons passed.

[17 album interruption checks and seven cold cases](../status.md#linux-album-interruption-and-cold-starts-at-56a25007) passed. Two initial counts differed from a periodic-only run. Both workers agreed with watches active.

[All 118 Linux worker comparisons and eleven Xwayland limits](../status.md#linux-worker-and-installed-performance-at-56a25007) passed. The signed .NET control needed one retry at shutdown.

[Both offline Windows rebuilds](../status.md#offline-windows-zip-and-msi-at-56a25007) reproduced the original ZIP and MSI. The packaged guide needs the linked correction.

[Six WPF snapshot cases and Linux recovery](../status.md#wpf-imports-and-linux-recovery-at-56a25007) passed. Two Linux .NET readers checked six exports each. Both power-loss sequences passed.

**[The GNOME logout trial](../status.md#gnome-logout-with-a-late-arrival-at-56a25007) failed.** The third login missed the late upload. The ordinary login trial with Immich passed.

### Package controls at 6db1b8ec

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958277)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958281)
private builds passed at `6db1b8ece884a478711654c55f791936b1730699`.
The [replacement checks](candidate-6db1b8ec-parity.md) require both x64 platforms.
The [Documents correction](../status.md#transient-documents-name-at-bcb582c1)
passed 2,000 local watcher starts and 20,000 directory selections.
The previous package is disqualified.

[All four packages and 772 Rust tests](../status.md#private-packages-and-camera-restart-at-6db1b8ec) passed. Camera restart passed 200 fresh profiles and 12 desktop trials. Native acceptance remains open.

[Runtime and hosted reconstructions](../status.md#runtime-and-hosted-reconstructions-at-6db1b8ec) passed. RI-AC02 is satisfied. Native installation and the separate license review remain open.

[Windows Core and Linux worker histories](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec) passed 32 Windows comparisons and 80 Linux cases. The first stock Documents mount check ran out of host watches.

[All 23 Windows snapshot cases](../status.md#windows-desktop-replay-at-6db1b8ec) passed individual replay across two batches. Installer, handover, restart after power loss and performance tests remain open.

[Large Linux imports and recovery](../status.md#large-imports-and-selected-history-at-6db1b8ec) passed. The 100,000 selected mapping limit per source still applies. Windows import checks remain open.

[118 Linux worker cases and two GNOME login trials](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec) passed the functional checks. One strict route comparison differed by an optional ping.

[GNOME camera and desktop comparisons](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) passed 32 cases, 64 additional steps and the camera repeat. Both x64 Job Notebook trials passed. Shared filesystem paths remain under review.

[GNOME folder edits and MSI comparison](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) passed 28 host cases, a separate album retry and both installer inventories. The first host album result lacked a native watch.

[Four Windows WPF controls](../status.md#windows-wpf-snapshot-controls-at-6db1b8ec) passed. The next revision moves product paths out of the generic filesystem layer and requires new packages.

### Earlier packages and controls

All [four private packages at `bcb582c1`](candidate-artifacts.md#gnome-session-monitor-at-bcb582c1)
passed their builds, including both experimental ARM64 targets.
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179356996) passed.
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179356954)
was cancelled. The [current parity table](candidate-bcb582c1-parity.md) lists the outstanding x64 checks.

[Three GNOME sessions](../status.md#gnome-logout-with-a-pending-upload-at-bcb582c1) passed at `bcb582c1`. The confirmed upload survived logout and the late arrival transferred once.

[All 769 Linux tests](../status.md#isolated-linux-x64-suites-at-bcb582c1) passed on the candidate tree, including six new desktop tests and two worker tests.

The [private upgrade helper](../status.md#private-upgrade-helper-for-bcb582c1) passed its input and unit checks. Installed handovers remain open.

Both [Windows media preparations and the ordinary GNOME login](../status.md#package-and-installation-inputs-at-bcb582c1) passed. Windows guest compilation and installation remain open.

[RI-AC02](../status.md#independent-runtime-review-at-bcb582c1) passed for the new package. Native installation and performance checks are separate.

[Source and font comparisons](../status.md#cargo-trees-and-bundled-fonts-at-bcb582c1) passed. The 271 Cargo license conclusions remain open.

[All 20 Linux interruption checks](../status.md#linux-account-time-after-interruption-at-bcb582c1) passed on a fresh repeat, including recovery with the candidate after an older writer stopped.

[Both hosted x64 reconstructions](../status.md#hosted-x64-reconstruction-and-source-records-at-bcb582c1) passed. Two Windows compiler observations and the RI-AC09 license decisions remain open.

[Both MSI inventories](../status.md#windows-installer-contents-at-bcb582c1) passed two comparisons and 68 host tests. The installer guest runs remain open.

[Windows sign-out and recovery](../status.md#windows-logout-during-an-upload-at-bcb582c1) passed on the first cold restore with two originals and a quiet final scan.

[Windows pipe loss, a locked original and offline album recovery](../status.md#inventory-worker-measurements-and-windows-recovery-at-bcb582c1) passed. The corrected inventory observer passed 29 host tests.

[Four Linux interruption cases](../status.md#watcher-loss-during-soft-trash-at-bcb582c1) preserved the correct originals and sent one soft-trash request per profile.

[Eight Windows restores](../status.md#windows-album-interruptions-and-permission-checks-at-bcb582c1) passed individual replay, including the album move, connection history and permission cases.

[Fifteen Windows restores](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1) passed individual replay, including NVDA, English and German, disconnected folders and in-place NTFS edits.

[Four private Immich comparisons](../status.md#windows-first-uploads-and-shared-album-originals-at-bcb582c1) passed on Windows. The 19 completed restores passed individual readback.

[All 23 Windows desktop restores](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) passed with no observer retries. The common disk and all children were removed.

[Three large Linux imports](../status.md#large-linux-imports-and-signed-readback-at-bcb582c1) preserved all 320,000 historical rows and their IDs. Both return readers agreed on the closed copies.

[One Windows Core session](../status.md#windows-core-and-interrupted-trash-at-bcb582c1) passed 28 regular results and four interrupted soft-trash cases. Both full readbacks agreed.

[Two GNOME series](../status.md#gnome-folder-grants-and-live-menu-at-bcb582c1) have 61 verified results. One initial watcher failure remains unexplained after seven successful repeats. Live menu refresh passed.

[GNOME lifecycle, graphics and accessibility](../status.md#gnome-lifecycle-and-mount-restart-at-bcb582c1) passed. RI-AC07 passed on both x64 desktops. An intermittent watcher startup failure blocks qualification.

[A transient Documents name](../status.md#transient-documents-name-at-bcb582c1) disqualified `bcb582c1`. The local correction passed 2,000 worker starts. The replacement packages require fresh verification.

[Fedora logout during upload](../status.md#missed-arrival-during-fedora-logout-at-d0e8d92e) disqualified `d0e8d92e`.

All [four private packages at `d0e8d92e`](candidate-artifacts.md#editor-disconnect-at-d0e8d92e)
passed their builds, including the experimental ARM64 targets.
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066337956) passed.
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066338237)
failed at the analysis step on both x64 targets. Native qualification remains open.

The [Linux x64 correction at `d0e8d92e`](../status.md#packaged-linux-worker-after-editor-exit-at-d0e8d92e) passed twelve upload interruptions and the file move checks.

The [independent package and runtime review](../status.md#private-packages-and-runtime-at-d0e8d92e) passed RI-AC02.

[GNOME lifecycle, graphics, accessibility and Job Notebook](../status.md#gnome-activation-and-accessibility-at-d0e8d92e) passed on the portable x64 pair.

[Cargo sources, notices and fonts](../status.md#cargo-trees-and-packaged-notices-at-d0e8d92e) passed the technical comparisons. The 271 Cargo licensing conclusions remain open.

The [private Flatpak helper](../status.md#private-flatpak-helper-inputs-at-d0e8d92e) passed its offline checks and both signed handovers.

[Large Linux imports](../status.md#large-linux-imports-at-d0e8d92e) passed all eight report comparisons, including 20 interruptions.

[Windows compiler and MSI media](../status.md#windows-installer-and-compiler-inputs-at-d0e8d92e) passed staging, including both upgrade paths. Guest builds and installation remain open.

[All 761 Linux tests](../status.md#isolated-linux-x64-suites-at-d0e8d92e) passed on the candidate tree.

[All 15 archived .NET profile imports](../status.md#archived-signed-profiles-at-d0e8d92e) passed on Linux x64.

[Eleven Immich worker cases and both signed Flatpak returns](../status.md#signed-flatpak-returns-and-isolated-immich-at-d0e8d92e) passed on Linux x64.

The [active Linux mirror](../status.md#active-linux-mirror-at-d0e8d92e) preserved 320,000 mappings through an upload, a download and restart.

[Windows editor loss](../status.md#windows-editor-loss-and-ntfs-inputs-at-d0e8d92e) passed on the first cold snapshot. The large NTFS trial has since passed native replay.

[All 106 packaged Linux worker checks](../status.md#linux-worker-comparisons-at-d0e8d92e) passed, including 22 longer comparisons.

[The 45 portable GNOME checks](../status.md#gnome-folders-and-recovery-at-d0e8d92e) passed, including both SQLite interruptions.

The [Windows x64 reference build](../status.md#windows-link-reference-at-d0e8d92e) now targets the candidate compiler records.

The [Linux reconstruction and checkpoint readback](../status.md#linux-rebuild-and-checkpoint-readback-at-d0e8d92e) passed on the candidate files.

[Windows NTFS read protection and installer comparisons](../status.md#windows-locked-original-and-installer-inputs-at-d0e8d92e) passed on the candidate files.

[Linux mount, menu and login preparation](../status.md#isolated-linux-desktop-inputs-at-d0e8d92e) passed. Live menu refresh and GDM login remain open.

The [Windows reference compiler](../status.md#windows-reference-compiler-and-graphics-preparation-at-d0e8d92e) reproduced both programs and both compiler receipts.

The [tray fallback observer](../status.md#windows-test-dvd-layout-at-d0e8d92e) stopped before product launch. The corrected DVD passed readback and the repeat reached the editor.

The [Cargo link comparison](../status.md#cargo-dependencies-and-x64-link-evidence-at-d0e8d92e) traced 1,045 program relationships. RI-AC09 remains open.

[Eighteen installed Flatpak cases and two update controls](../status.md#installed-flatpak-tests-at-d0e8d92e) passed. Live menu refresh is still open.

[The Windows Cargo observer](../status.md#windows-cargo-archive-matching-at-d0e8d92e) passed the offline controls.

[Sixteen GNOME album and folder checks](../status.md#gnome-album-mirrors-and-folder-grants-at-d0e8d92e) passed on the portable pair.

[The second Windows reference build](../status.md#windows-cargo-versions-at-d0e8d92e) resolved all eight version assignments.

[Linux journal, full volume and album recovery](../status.md#linux-recovery-and-interrupted-album-changes-at-d0e8d92e) passed. The first periodic scan differed from the watched controls.

[The GNOME session-end observer](../status.md#fedora-logout-and-login-preparation-at-d0e8d92e) passed host tests and both preflights. Guest runs remain open.

[Six GNOME notifications, four native watcher trials and 257 live originals](../status.md#gnome-notifications-and-large-directory-deletion-at-d0e8d92e) passed.

[GNOME mount recovery](../status.md#disconnected-gnome-folders-at-d0e8d92e) passed on the direct path and through the test Documents provider.

[Desktop performance and Windows power loss](../status.md#desktop-measurement-inputs-at-d0e8d92e) passed input checks. Windows measurements and power cuts remain open.

[All 26 Linux handover cases](../status.md#signed-linux-handovers-at-d0e8d92e) passed, including German and English restarts around Save.

[Six portable GNOME updates](../status.md#portable-gnome-login-at-d0e8d92e) passed with 14 transfers, including an imported profile with the old editor still running.

[Twelve additional Linux worker trials](../status.md#additional-linux-worker-trials-at-d0e8d92e) passed, including 18 album changes and recursive uploadNew with 1,024 subdirectories.

[Six cold Windows desktops](../status.md#first-six-cold-windows-checks-at-d0e8d92e) passed individual replay. This series stopped at the eleventh child.

[Independent Linux migration review and signed Core readback](../status.md#independent-linux-migration-review-at-d0e8d92e) confirmed 320,000 historical mappings plus a new transfer.

[Four Cargo source comparisons](../status.md#cargo-notice-sources-by-group-at-d0e8d92e) covered 7,196 notice occurrences. Additional references and all 271 SPDX conclusions remain open.

[All eleven installed Linux desktop limits](../status.md#installed-gnome-resource-comparison-at-d0e8d92e) passed on Xwayland. The Windows comparison remains open.

[Ten Windows cases](../status.md#windows-notification-observer-and-cold-copies-at-d0e8d92e) passed individual replay. After a timeout the observer began refreshing the Shell process list.

[All 18 Windows desktop cases](../status.md#windows-manual-scan-and-private-servers-at-d0e8d92e) passed individual replay across two bases, including the visible pending warning and completion.

[Linux restart tests](../status.md#immediate-linux-writer-restart-at-d0e8d92e) reproduced the parallel failure three times. All 35 library repeats passed with the restart cases in separate processes.

[All 20 Linux clock comparisons](../status.md#linux-account-clock-and-upgrade-interruptions-at-d0e8d92e) passed, including eight live interruptions between the older worker's writes.

[Windows large imports and active NTFS history](../status.md#windows-large-imports-and-active-ntfs-history-at-d0e8d92e) passed on the candidate. Both donors survived and the active mirror retained 320,000 mappings.

[The Windows clock comparison](../status.md#windows-clock-observation-after-the-third-snapshot-series) missed the old commit interval. The revised observer passed host tests. Native replay remains open.

[The independent NTFS review](../status.md#independent-ntfs-migration-readback-at-d0e8d92e) distinguished the two large donor files from the active 320,000-row mirror. RI-AC03 remains open.

[Windows album names, graphics and Job Notebook](../status.md#windows-album-names-graphics-and-job-notebook-at-d0e8d92e) passed separate readback. RI-AC07 passed. The first sign-out trial stopped before logoff.

[The second Windows clock run](../status.md#second-windows-clock-observation-at-d0e8d92e) missed 16 old-worker intervals. The revised NTFS observer still needs a native trial.

[The Linux remount and both power-loss tests](../status.md#linux-remount-and-guest-power-loss-at-d0e8d92e) passed on the packaged worker.

[GDM login and activation](../status.md#fedora-login-and-the-held-upload-observer-at-d0e8d92e) passed on Fedora. The first held-upload trial stopped before a photo was added.

[The live menu test](../status.md#live-gnome-menu-refresh-at-d0e8d92e) passed on GNOME Shell 51.2 in the separate Fedora guest.

[The Linux relink preflight](../status.md#changed-wayland-protocol-preflight-at-d0e8d92e) passed. The modified executable still needs a hosted build.

[The optional Windows compiler observation](../status.md#windows-build-observation-for-presser-and-libc-at-d0e8d92e) passed preparation. Native output verification remains open.

[The second Fedora logout run](../status.md#fedora-first-scan-and-periodic-ping-at-d0e8d92e) stopped before the held upload. A separate worker control passed.

[The native Linux relink](../status.md#linux-desktop-linked-with-a-changed-wayland-protocol-at-d0e8d92e) passed on the archived sources. All 295 editor compiler units matched.

[Windows sign-out, all 20 clock cases and three notification checks](../status.md#windows-logout-and-commit-recovery-at-d0e8d92e) passed on two independent copies of one verified snapshot.

[Notification timing and routing](../status.md#warning-intervals-and-notification-identities-at-d0e8d92e) passed on the two x64 editors within the observed cases.

[The Linux logout correction](../status.md#linux-session-shutdown-after-d0e8d92e) passed the private portal control. The new Flatpak also passed the GDM trial.

[Loss of the editor during upload](../status.md#editor-disconnect-during-upload-at-bc7b7918) disqualified the earlier `bc7b7918` package.

The [four packages at `bc7b7918`](../status.md#windows-hidden-editor-packages-at-bc7b7918),
[758 Linux tests](../status.md#isolated-rust-tests-at-bc7b7918)
and [package observer checks](../status.md#package-observer-checks-for-bc7b7918) passed.
The [Windows and Xwayland comparisons](../status.md#desktop-performance-at-bc7b7918)
each passed all 11 limits. The [inventory and Flatpak helper](../status.md#cargo-comparisons-and-flatpak-helper-at-bc7b7918)
passed their technical checks. The [large Linux imports](../status.md#linux-large-imports-at-bc7b7918),
[GNOME activation and accessibility](../status.md#gnome-activation-and-accessibility-at-bc7b7918)
and [Windows offline media](../status.md#windows-offline-media-at-bc7b7918) passed.
The [independent runtime review](../status.md#independent-runtime-review-at-bc7b7918) passed RI-AC02.
Both [large NTFS imports and active history](../status.md#windows-large-imports-and-active-ntfs-history-at-bc7b7918)
and [45 GNOME cases](../status.md#gnome-desktop-and-menu-at-bc7b7918) passed.
The [second WPF import and filtered NTFS mirror](../status.md#second-wpf-import-and-large-filtered-ntfs-mirror-at-bc7b7918),
[106 Linux worker comparisons and 18 of 19 installed Flatpak cases](../status.md#linux-worker-and-installed-flatpak-checks-at-bc7b7918)
passed. The [live GNOME menu repeat](../status.md#live-gnome-menu-and-desktop-returns-at-bc7b7918)
completed case 19. All [11 Immich worker cases and both signed returns](../status.md#linux-worker-transfers-and-signed-returns-at-bc7b7918)
and the [reconstruction readback](../status.md#independent-reconstruction-readback-at-bc7b7918)
passed. The [offline Windows compiler](../status.md#native-windows-offline-compiler-at-bc7b7918)
reproduced the exact ZIP. [GNOME and remount tests](../status.md#gnome-notifications-and-linux-recovery-at-bc7b7918)
and [snapshot and recovery checks](../status.md#snapshot-handover-and-database-recovery-at-bc7b7918) passed.
[Changed donors and interrupted settings](../status.md#changed-donor-and-interrupted-settings-at-bc7b7918),
[both Ubuntu power cuts](../status.md#ubuntu-guest-power-loss-at-bc7b7918)
and [Fedora menu and login](../status.md#fedora-menu-and-login-at-bc7b7918) passed.
The [offline Windows MSI](../status.md#native-windows-offline-msi-at-bc7b7918)
matched byte for byte. The [portable update and shared Linux return](../status.md#portable-update-and-shared-linux-return-at-bc7b7918)
and [Windows observer tests](../status.md#windows-return-and-album-observers-for-bc7b7918) passed.
[All 20 Windows clock cases and Explorer delivery](../status.md#windows-clocks-and-explorer-delivery-at-bc7b7918) passed.
[NTFS album recovery and Job Notebook](../status.md#ntfs-album-recovery-and-job-notebook-at-bc7b7918)
passed. RI-AC07 passed on both x64 platforms. The [paired Windows and
GNOME exchange](../status.md#paired-windows-and-gnome-exchange-at-bc7b7918)
passed. The [16 additional GNOME cases](../status.md#gnome-mirrors-and-grants-at-bc7b7918),
[installer companion and starter](../status.md#installer-companion-and-portable-starter-at-bc7b7918)
and [remaining Cargo archive comparisons](../status.md#remaining-cargo-trees-at-bc7b7918)
passed. The [five reconstructed trees](../status.md#five-reconstructed-cargo-trees-at-bc7b7918),
[migration readback](../status.md#migration-evidence-review-at-bc7b7918)
and [five portable GNOME updates](../status.md#portable-gnome-login-at-bc7b7918)
passed. The [Windows recovery replay](../status.md#windows-recovery-replay-at-b9bc46ca)
passed on earlier controls. The [Linux target archive readback](../status.md#linux-target-archive-readback-at-bc7b7918)
and [Linux checkpoint and return tests](../status.md#linux-checkpoints-and-divergent-histories-at-bc7b7918)
passed. [All eight Windows snapshot trials](../status.md#additional-windows-snapshot-trials-at-bc7b7918)
passed full replay and cleanup. The [MSI checklist](../status.md#shared-msi-resource-and-windows-installer-readback)
now checks the shared event library. [Both upgrades to 0.2.2335](../status.md#windows-msi-upgrades-to-022335)
passed. The [ordinary and checkpoint returns to WPF](../status.md#windows-checkpoint-return-at-bc7b7918)
passed on the second guest. [NTFS journal and first-profile recovery](../status.md#ntfs-journals-and-first-start-at-bc7b7918)
passed. [Windows rollback, contrast, the second session and seven
snapshot trials](../status.md#windows-rollback-and-seven-snapshot-trials-at-bc7b7918) passed.
[Mixed DPI, Japanese IME, 513 album folders and upload batches](../status.md#windows-display-and-ntfs-batches-at-bc7b7918)
passed. The first SMB guest failed before the Rust tests.
[Portable service migration](../status.md#portable-windows-service-migration-at-bc7b7918)
passed, including a competing session and a private Immich upload.
[Installed service migration and 33 Windows filesystem checks](../status.md#windows-service-successor-and-smb-at-bc7b7918)
passed, including installer rollback and encrypted loopback SMB.
[Windows graphics recovery](../status.md#windows-device-recovery-at-bc7b7918)
passed with an ordinary control and four separate diagnostic cases.
[Portable update, three folder modes and second Windows login](../status.md#portable-windows-update-and-second-login-at-bc7b7918)
passed, including the first subsequent upload.
RI-AC08 passed the installation and return review on both x64 platforms.
[Linux metadata and the GNOME release link](../status.md#linux-metadata-and-release-link-at-bc7b7918) passed.
[Windows COFF readback](../status.md#windows-coff-inputs-at-bc7b7918) matched both executables and identified intermediate differences.
[Three Windows power cuts](../status.md#windows-guest-power-loss-at-bc7b7918) preserved the imported history and one copy of each original.
Both x64 reviews, CodeQL and license conclusions remain open.

The [four packages at `586c6c36`](../status.md#windows-retained-activation-packages-at-586c6c36)
and [752 Linux tests](../status.md#isolated-rust-tests-at-586c6c36) passed.
The [Windows comparison](../status.md#windows-performance-at-586c6c36) passed eight limits.
Idle reopen and both scan limits remain open. The [inventory and Flatpak
checks](../status.md#cargo-and-flatpak-verification-at-586c6c36) passed.
The [paired GNOME and Windows exchange](../status.md#paired-windows-and-gnome-exchange-at-586c6c36),
[HTTPS photo](../status.md#first-windows-https-upload-at-586c6c36) and
[HTTPS video](../status.md#windows-https-video-at-586c6c36) passed.
Both [large NTFS imports](../status.md#windows-large-imports-and-ntfs-checks-at-586c6c36),
[106 Linux worker comparisons](../status.md#full-linux-worker-comparison-at-586c6c36)
and the [portable update and login test](../status.md#windows-portable-update-and-three-folders-at-586c6c36)
passed. The [GNOME activation and accessibility tests](../status.md#gnome-activation-and-journal-fallback-at-586c6c36)
and [second WPF import with a filtered mirror](../status.md#windows-second-import-and-filtered-mirror-at-586c6c36)
also passed. All [11 Linux worker trials against Immich](../status.md#linux-transfers-against-immich-at-586c6c36)
passed on their first attempt. The [large Linux import and readback](../status.md#linux-import-interruptions-and-full-readback-at-586c6c36),
[45 GNOME cases](../status.md#gnome-desktop-suite-at-586c6c36),
[signed returns and 11 Xwayland limits](../status.md#linux-signed-desktop-and-installed-performance-at-586c6c36),
[513 Windows album folders](../status.md#windows-large-album-directories-at-586c6c36)
and [disconnected Windows source](../status.md#windows-disconnected-source-at-586c6c36) passed.
Both [MSI upgrades to 0.2.2326](../status.md#two-msi-upgrades-to-022326),
the [installed Flatpak comparisons](../status.md#installed-flatpak-comparisons-at-586c6c36)
and the [signed desktop return](../status.md#signed-flatpak-return-at-586c6c36) passed.
The [separate Visual diagnostic](../status.md#dx12-visual-diagnostic-at-586c6c36)
still missed the scan reopen limit and cannot qualify the package.
Both native x64 reviews, [CodeQL on both targets](../status.md#codeql-job-status-at-586c6c36-and-9bf06624)
and license conclusions remain open.

The [four packages at `89770be3`](../status.md#windows-software-redraw-packages-at-89770be3)
and [751 Linux tests](../status.md#isolated-rust-tests-at-89770be3) passed.
The [Windows comparison](../status.md#windows-performance-at-89770be3) passed nine limits.
Both reopen times exceeded the limits on the local Windows guest.

The [four packages at `eb9e9adb`](../status.md#windows-scan-rendering-packages-at-eb9e9adb),
[748 Rust tests](../status.md#isolated-rust-and-windows-observer-tests-at-eb9e9adb)
and [GNOME menu checks](../status.md#flatpak-menu-refresh-at-eb9e9adb) passed.
The [Windows comparison](../status.md#windows-performance-at-eb9e9adb) passed nine
limits and exceeded both scan limits in the local VM.

The [four builds at `3c272064`](../status.md#windows-tray-activation-packages-at-3c272064)
and [745 Rust tests](../status.md#isolated-rust-and-windows-observer-tests-at-3c272064)
passed. The [GNOME grid and reconstruction checks](../status.md#gnome-grid-and-package-reconstruction-at-3c272064)
passed. The [first complete Windows measurement](../status.md#first-complete-windows-comparison-at-3c272064)
passed ten limits and exceeded the idle reopen limit by 1.407 ms. The
[idle-host repeat](../status.md#windows-scan-latency-at-3c272064) exceeded both scan
limits. The following build changes the Windows editor and watcher priority.

The [four packages at `9bd98eb0`](candidate-artifacts.md#windows-deletion-paths-at-9bd98eb0)
and the [Linux return and interruption tests](../status.md#private-candidate-packages-and-import-checks-at-9bd98eb0)
passed. The [Linux test suites, NTFS preparations and Flatpak controls](../status.md#linux-suites-and-ntfs-test-preparation-at-9bd98eb0)
passed. The [independent runtime review and Linux reconstruction](../status.md#independent-runtime-review-at-9bd98eb0)
also passed. The [45 GNOME cases, large histories and offline media](../status.md#gnome-large-histories-and-offline-inputs-at-9bd98eb0)
and [second GNOME login](../status.md#second-gnome-login-at-9bd98eb0)
passed. The [Immich and desktop returns](../status.md#immich-transfers-and-signed-desktop-returns-at-9bd98eb0)
and [106 worker comparisons and 11 Xwayland limits](../status.md#linux-workers-and-installed-performance-at-9bd98eb0)
passed. After the [first NTFS comparison](../status.md#first-windows-deletion-comparison-at-9bd98eb0),
the [fresh Windows run](../status.md#windows-peer-deletion-and-large-histories-at-9bd98eb0)
passed the deletion comparison, both large imports and the active history.
The [Windows performance comparison](../status.md#windows-performance-at-9bd98eb0)
failed five of eleven limits. Test the subsequent tray and rendering
changes on a new package.
A [Linux launch comparison](../status.md#concurrent-linux-launch-and-restart-controls-after-9bd98eb0)
exposed a collision in the standalone compatibility probe. Its fix
and the isolated restart test are subsequent changes. Both x64
platforms still need native acceptance. Linux CodeQL remains open.

The [four packages at `ebfbe9f5`](candidate-artifacts.md#album-recovery-on-a-replaced-drive-at-ebfbe9f5)
passed the [build, archive and live GNOME menu checks](../status.md#four-private-packages-and-live-gnome-menu-at-ebfbe9f5).
Both experimental ARM64 builds and the [independent runtime review](../status.md#independent-runtime-review-at-ebfbe9f5)
passed. The [Linux interruption tests](../status.md#linux-interruption-and-retry-controls-at-ebfbe9f5),
[first desktop and Flatpak checks](../status.md#first-13-gnome-and-18-flatpak-checks-at-ebfbe9f5)
and [inventory and offline media checks](../status.md#source-inventories-and-offline-media-at-ebfbe9f5)
passed. The [populated .NET return](../status.md#returning-320000-historical-mappings-to-net-at-ebfbe9f5)
and [Job Notebook on GNOME](../status.md#job-notebook-on-gnome-at-ebfbe9f5)
passed. The [extended GNOME checks](../status.md#gnome-lifecycle-and-graphics-at-ebfbe9f5)
also passed. After the [first NTFS interruption](../status.md#first-windows-ntfs-run-at-ebfbe9f5),
the [full repeat](../status.md#complete-windows-ntfs-run-at-ebfbe9f5)
passed both large imports and the active history.
A [Windows path comparison](../status.md#windows-comparison-of-a-pending-deletion-before-the-first-upload-scan)
requires the comparison with an unopened upload peer on NTFS.
The [106 worker comparisons and 45 GNOME trials](../status.md#106-worker-comparisons-and-45-gnome-trials-at-ebfbe9f5)
passed.

The [four packages at `83b43f00`](candidate-artifacts.md#disconnected-windows-drives-at-83b43f00)
passed the [build and archive checks](../status.md#four-private-packages-at-83b43f00).
The [734 Linux tests](../status.md#linux-test-suites-at-83b43f00),
[import recovery](../status.md#initial-linux-imports-and-desktop-checks-at-83b43f00),
[large histories](../status.md#linux-history-and-worker-checks-at-83b43f00),
[native GNOME and portal checks](../status.md#native-gnome-and-portal-checks-at-83b43f00)
and the [runtime review](../status.md#independent-runtime-review-at-83b43f00)
passed. The [Windows drive comparison](../status.md#windows-drive-recovery-at-83b43f00)
and [hosted reconstructions](../status.md#hosted-reconstructions-at-83b43f00)
passed. The [service migration and 106 worker comparisons](../status.md#service-migration-and-106-worker-comparisons-at-83b43f00)
also passed.

The [Linux suites and Windows observer tests](../status.md#offline-linux-suites-and-windows-observers-at-ebfbe9f5)
passed for the [startup recovery fix](../status.md#album-marker-expiry-after-the-83b43f00-review).
At `ebfbe9f5` the [large imports and Flatpak controls](../status.md#large-imports-and-flatpak-controls-at-ebfbe9f5)
and [GNOME HTTPS video transfer](../status.md#https-video-on-gnome-at-ebfbe9f5)
passed. The host could not register an export watch. The Fedora
guest verified live refresh. Both large Windows imports passed in the full repeat.

### Previous candidate at f6ca516c

[All four builds](candidate-artifacts.md#login-checkbox-confirmation-at-f6ca516c)
passed at `f6ca516c`, including both experimental ARM64 packages.
The [Linux test suites](../status.md#offline-linux-test-suites-at-f6ca516c)
passed 728 cases. Two safe-fs binaries used a separate watch quota.
The [20 interruption cases](../status.md#import-recovery-on-the-f6ca516c-worker),
[history and recovery checks](../status.md#large-histories-and-package-checks-at-f6ca516c)
and [two installed login trials](../status.md#confirmed-login-changes-at-f6ca516c)
passed on Linux. The [Flatpak, accessibility and offline records](../status.md#installed-linux-and-offline-inputs-for-f6ca516c-on-december-15)
include a failed live menu refresh and a successful fresh Shell control.
The [editor recovery checks](../status.md#manual-scans-and-editor-recovery-at-f6ca516c),
[eight changed-source handovers](../status.md#interrupted-gnome-handover-with-a-changed-source-at-f6ca516c)
and [Job Notebook trial](../status.md#linux-worker-and-second-desktop-application-at-f6ca516c)
passed. The [36-key source comparison](cargo-notice-review-f6ca516c.md)
and two controls verified 418 occurrences. All 271 Cargo conclusions remain open.
The [106 worker comparisons](../status.md#all-106-linux-worker-comparisons-at-f6ca516c),
[ext4 remount and eleven private Immich checks](../status.md#linux-remount-installed-launch-and-private-immich-at-f6ca516c)
passed on Linux. The [album recovery and signed snapshots](../status.md#album-recovery-and-signed-snapshots-at-f6ca516c),
[download reserve and ordering](../status.md#download-reserve-and-ordering-at-f6ca516c)
and [settings and mixed folder deletion](../status.md#settings-and-mixed-folder-deletion-at-f6ca516c)
checks also passed. The [large donor import](../status.md#large-donor-after-sqlite-rollback-at-f6ca516c)
preserved the interrupted donor and recovered history. The [profile and cleanup checks](../status.md#interrupted-profile-creation-and-cleanup-at-f6ca516c)
and [transfer clock checks](../status.md#transfer-clocks-after-a-refused-mapping-at-f6ca516c)
passed on Linux. Both live host menu trials timed out.
[Both large imports](../status.md#large-windows-imports-and-a-separate-timeout-at-f6ca516c)
passed on local Windows x64. The 3072 MiB run failed the separate
320,000-row restart deadline. The [full NTFS repeat](../status.md#complete-windows-ntfs-run-at-f6ca516c)
passed at 4096 MiB with the original limit. The [0.2.2273 to 0.2.2277 upgrade](../status.md#private-windows-msi-upgrade-to-022277)
passed all seven operations. The [upgrade from 0.1.4](../status.md#windows-msi-upgrade-from-014-at-f6ca516c)
also passed in a separate guest.
The [live menu](../status.md#live-gnome-menu-in-the-fedora-guest-at-f6ca516c)
and [GDM login](../status.md#gdm-login-across-two-wayland-sessions-at-f6ca516c)
passed in separate Fedora guests. The [installed Linux comparison](../status.md#installed-linux-resource-comparison-at-f6ca516c)
passed all eleven limits under Xwayland. [RI-AC07](../status.md#job-notebook-on-windows-x64-at-f6ca516c)
passed with both packaged x64 desktops.
The [language and scan](../status.md#language-switching-and-manual-scan-on-windows-at-f6ca516c),
[connection history](../status.md#connection-history-on-windows-at-f6ca516c),
[mixed DPI](../status.md#windows-mixed-dpi-at-f6ca516c),
[NVDA](../status.md#english-and-german-nvda-traversal-at-f6ca516c)
and [Japanese input](../status.md#japanese-text-entry-on-windows-at-f6ca516c)
trials passed in five separate Windows x64 guests.
The [independent runtime review](../status.md#independent-runtime-review-at-f6ca516c)
passed RI-AC02. The [migration review](../status.md#independent-large-profile-migration-review-at-f6ca516c)
confirmed the large imports. The [second WPF import and large mirror](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c)
and [512 and 513 album directories](../status.md#album-directory-limit-on-windows-at-f6ca516c)
passed in separate guests. The album comparison needed one observer retry.
Windows recovered after [import and checkpoint power loss](../status.md#windows-power-loss-after-import-and-transfer-at-f6ca516c)
and [loss of the server response](../status.md#windows-power-loss-after-server-acceptance-at-f6ca516c).
The [return from Settings](../status.md#preparing-a-wpf-return-from-settings-at-f6ca516c),
[contrast and cancellation](../status.md#windows-contrast-and-cancellation-at-f6ca516c)
and [WPF and Rust in separate sessions](../status.md#wpf-and-rust-in-separate-windows-sessions-at-f6ca516c)
passed. The [interrupted SQLite writes](../status.md#interrupted-sqlite-writes-and-low-space-on-windows-at-f6ca516c),
[first profile](../status.md#interrupted-first-windows-profile-at-f6ca516c),
[batch timing](../status.md#windows-upload-batch-timing-at-f6ca516c),
[interrupted album recovery](../status.md#interrupted-album-recovery-and-sqlite-replay-on-windows-at-f6ca516c)
and [membership change while closed](../status.md#windows-album-membership-while-closed-at-f6ca516c)
passed. The [disconnected drive](../status.md#watcher-exited-with-a-disconnected-windows-drive-at-f6ca516c)
stopped the watcher in all four attempts. The [corrected package](../status.md#windows-drive-recovery-at-83b43f00)
passed the extended test.
Complete Windows performance and remaining x64 tests.
Keep the Linux CodeQL findings and open license conclusions separate
from the technical package checks.

### x64 coverage at f6ca516c

These are selected results from the [ten parity areas](../rust-rewrite-plan.md).
Each row remains open for the full comparison. Windows worker results
do not establish desktop behavior. Earlier revisions remain controls.

| Area | Linux x64 evidence | Windows x64 evidence and remaining work |
| --- | --- | --- |
| PAR-01 · Folder modes | [Three modes](../status.md#gnome-transfers-and-desktop-recovery-at-f6ca516c) reopened with seven unchanged files | Repeat the combined pause, resume and restart in Explorer |
| PAR-02 · Album scope and deletion | [Mixed folders](../status.md#settings-and-mixed-folder-deletion-at-f6ca516c) and [album recovery](../status.md#album-recovery-and-signed-snapshots-at-f6ca516c) passed | [Eleven album histories](../status.md#complete-windows-ntfs-run-at-f6ca516c) passed. [512 and 513 album directories](../status.md#album-directory-limit-on-windows-at-f6ca516c) passed. [Cold membership changes](../status.md#windows-album-membership-while-closed-at-f6ca516c) and [interruption recovery](../status.md#interrupted-album-recovery-and-sqlite-replay-on-windows-at-f6ca516c) passed. Check live membership changes |
| PAR-03 · Filtering and order | [Both sort directions](../status.md#all-106-linux-worker-comparisons-at-f6ca516c) and [native batching](../status.md#native-wayland-and-filesystem-checks-at-f6ca516c) passed | NTFS download order and retry passed. The [filtered mirror](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c) and [UI batching](../status.md#windows-upload-batch-timing-at-f6ca516c) passed |
| PAR-04 · State and recovery | [Interrupted imports](../status.md#import-recovery-on-the-f6ca516c-worker) and [transfer clocks](../status.md#transfer-clocks-after-a-refused-mapping-at-f6ca516c) passed | [Both large imports](../status.md#large-windows-imports-and-a-separate-timeout-at-f6ca516c) and the 4096 MiB restart passed. [WPF return and reimport](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c), [two abrupt stops](../status.md#windows-power-loss-after-import-and-transfer-at-f6ca516c) and [lost response](../status.md#windows-power-loss-after-server-acceptance-at-f6ca516c) passed. [Return from Settings](../status.md#preparing-a-wpf-return-from-settings-at-f6ca516c) passed |
| PAR-05 · Connection | [HTTPS and video](../status.md#gnome-transfers-and-desktop-recovery-at-f6ca516c) and [permission checks](../status.md#settings-and-mixed-folder-deletion-at-f6ca516c) passed | NTFS stop and [connection history](../status.md#connection-history-on-windows-at-f6ca516c) passed. [Drive disconnection](../status.md#watcher-exited-with-a-disconnected-windows-drive-at-f6ca516c) ended monitoring. Check trust and real transfers |
| PAR-06 · Editor | [Manual scans and recovery](../status.md#manual-scans-and-editor-recovery-at-f6ca516c) passed | [Paused scans and settings](../status.md#language-switching-and-manual-scan-on-windows-at-f6ca516c) and logs passed. [Changed donors and login cleanup](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c) passed |
| PAR-07 · Localization and access | [Orca, IBus and two scales](../status.md#installed-linux-and-offline-inputs-for-f6ca516c-on-december-15) passed | Language switching, [NVDA](../status.md#english-and-german-nvda-traversal-at-f6ca516c), [IME](../status.md#japanese-text-entry-on-windows-at-f6ca516c) and [mixed DPI](../status.md#windows-mixed-dpi-at-f6ca516c) passed. [Both Windows contrast themes](../status.md#windows-contrast-and-cancellation-at-f6ca516c) passed |
| PAR-08 · Lifecycle | [GDM login](../status.md#gdm-login-across-two-wayland-sessions-at-f6ca516c) and [second application](../status.md#job-notebook-during-a-second-hidden-job-at-f6ca516c) passed | [Job Notebook](../status.md#job-notebook-on-windows-x64-at-f6ca516c) passed. [Login replacement and WPF return](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c) passed. [WPF and Rust excluded each other](../status.md#wpf-and-rust-in-separate-windows-sessions-at-f6ca516c) across sessions. Verify the service migration |
| PAR-09 · Packages | [Update and retention](../status.md#installed-linux-and-offline-inputs-for-f6ca516c-on-december-15) and [live menu repair](../status.md#live-gnome-menu-in-the-fedora-guest-at-f6ca516c) passed | Upgrades from [0.2.2273](../status.md#private-windows-msi-upgrade-to-022277) and [0.1.4](../status.md#windows-msi-upgrade-from-014-at-f6ca516c) passed. [WPF handover](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c) passed. Check offline reconstruction |
| PAR-10 · Notifications | [Six portable cases](../status.md#native-wayland-and-filesystem-checks-at-f6ca516c) and installed replacement passed | [One Explorer warning and one completion](../status.md#language-switching-and-manual-scan-on-windows-at-f6ca516c) passed. Verify the remaining notification cases |

### Earlier package evidence

[All four packages](candidate-artifacts.md#retry-after-a-locked-checkpoint-at-58d54666)
passed at `58d54666` including both experimental ARM64 builds.
The [packaged retry](../status.md#packaged-retry-after-a-locked-checkpoint-at-58d54666)
passed both sizes with and without a lock, as did [all 20 interruptions](../status.md#import-interruptions-and-guest-preparation-at-58d54666).
[Linux recovery](../status.md#active-histories-and-recovery-on-linux-at-58d54666)
and both signed switches passed. The [intermittent disable](../status.md#signed-switches-and-intermittent-login-action-at-58d54666)
was reproduced on this build. The correction is recorded above.
The Linux CodeQL failure and outstanding license decisions still apply.

The [Linux power-loss and extended import checks](../status.md#linux-import-and-power-loss-at-2d37d918)
passed at `2d37d918`. A [temporary lock on a sealed backup](../status.md#retry-a-temporarily-locked-import-backup)
blocked automatic retry in that package. Both sizes passed on the local
fix build and subsequently in the package above.

At `2d37d918`, [all four package builds](candidate-artifacts.md#additional-source-credits-at-2d37d918)
and both hosted GNOME runs passed. The [four portable notice archives](../status.md#private-packages-at-2d37d918)
match the eight additional source credits. That MSI was 0.2.2269.
All 19 Linux import interruptions, [eight history runs](../status.md#active-histories-and-offline-inventories-at-2d37d918)
and [both signed Flatpak switches](../status.md#signed-profile-updates-at-2d37d918) passed.
Complete native x64 checks including the [Windows offline build](../../tools/rust-qa/prototype/offline/windows/README.md)
and [MSI comparison](../../tools/rust-qa/prototype/msi/offline-msi.md).
Linux CodeQL failed and 271 Cargo conclusions remain open.

At `37a79e77`, [all four builds and both hosted GNOME runs](../status.md#private-packages-at-37a79e77)
passed. The [installed Flatpak trials](../status.md#installed-login-and-notifications-at-37a79e77)
verified denial, retry, disabling startup and replacement warning actions.
The [live menu](../status.md#live-gnome-menu-and-installed-folder-history-at-37a79e77)
and [GDM login](../status.md#gnome-login-across-two-gdm-sessions-at-37a79e77)
passed, including a second activation after Close. Linux passed
[large interrupted imports](../status.md#interrupted-imports-and-active-histories-at-37a79e77)
and [divergent returns](../status.md#linux-recovery-and-divergent-returns-at-37a79e77).
The [stock portal](../status.md#camera-folder-and-writer-checks-at-37a79e77)
still refused file locking. Native x64 acceptance, two proxy findings
and 271 Cargo conclusions remain open.

At `bb98cf11`, [all four packages](candidate-artifacts.md#desktop-platform-services-at-bb98cf11)
built successfully. Both hosted GNOME runs, [all eleven installed Xwayland
limits](../status.md#installed-comparison-and-disconnected-folders-at-bb98cf11)
and [Linux recovery and large interrupted imports](../status.md#recovery-and-large-imports-at-bb98cf11)
passed. The [inventory comparison](../status.md#private-packages-at-bb98cf11)
retains 271 open Cargo conclusions. The [16-package review](cargo-notice-review-bb98cf11.md)
separates the matching licenses from twelve additional source references.
The [installed tray and logs](../status.md#installed-tray-and-log-directory-at-bb98cf11)
passed. [Login refusal](../status.md#flatpak-login-refusal-after-a-fast-change)
and [notification delivery](../status.md#flatpak-notifications-and-the-issuing-profile)
failed on this Flatpak. Require a packaged repeat of the local corrections.
The [Wayland desktop](../status.md#native-wayland-desktop-at-bb98cf11),
[separate UID checks](../status.md#native-filesystem-events-at-bb98cf11),
[Flatpak and source comparisons](../status.md#linux-flatpak-and-archive-checks-at-bb98cf11)
and [six returns](../status.md#six-signed-linux-returns-at-bb98cf11)
passed. The first [Windows contrast trial](../status.md#windows-contrast-trial-at-bb98cf11)
failed when the import prompt did not exit. The [fresh Windows repeat](../status.md#windows-contrast-and-wpf-return-at-bb98cf11)
passed both contrast palettes, Quit and the WPF return. The [Linux
worker comparisons](../status.md#linux-worker-and-folder-comparisons-at-bb98cf11)
and [hot journal repeat](../status.md#last-scan-after-journal-recovery-at-bb98cf11)
passed. Linux CodeQL remains red.

At `00ef48f4`, [both MSI and both Flatpak builds](candidate-artifacts.md#x11-remap-at-00ef48f4)
passed. The x64 MSI version is 0.2.2237. Both hosted GNOME runs
passed. The [installed Xwayland comparison](../status.md#installed-close-latency-at-00ef48f4)
passed all eleven limits. Continue the [native x64 trials](candidate-checks.md).
The [fresh Windows guest](../status.md#native-windows-x64-at-00ef48f4)
passed both large imports and the 28 replacement cases. Both x64 workers
preserved all 320,000 rows in the active history comparison.
The [Windows ZIP](../status.md#native-windows-compiler-comparison-at-00ef48f4)
and [MSI](../status.md#native-msi-comparison-at-00ef48f4) matched the offline
builds. Both [Windows Rust upgrades](../status.md#windows-installer-upgrades-at-00ef48f4)
and the [Linux power loss and remount trials](../status.md#power-loss-and-ext4-remount-at-00ef48f4)
passed. The [guided WPF return and repeat import](../status.md#windows-repeat-import-and-filtered-sync-at-00ef48f4)
passed both changed donors and the large filtered directory comparison.
The [two-session handover](../status.md#windows-console-and-remote-session-at-00ef48f4)
and [two-display editor](../status.md#windows-mixed-dpi-at-00ef48f4)
passed in separate guests. [NVDA in both languages](../status.md#windows-screen-reader-at-00ef48f4)
and [Japanese input](../status.md#windows-japanese-input-at-00ef48f4)
passed. The [Windows export and return](../status.md#windows-return-from-settings-at-00ef48f4),
[hot journal and low space](../status.md#windows-interrupted-import-database-at-00ef48f4)
and [two native interruption boundaries](../status.md#windows-interrupted-album-recovery-at-00ef48f4)
passed. The [512 and 513 folder comparison](../status.md#windows-512-and-513-album-directories-at-00ef48f4)
and [interrupted first start](../status.md#windows-first-profile-with-little-free-space-at-00ef48f4)
passed in two further NTFS guests. Keep the Windows performance comparison open.
The [live GNOME grid](../status.md#live-gnome-grid-at-00ef48f4) passed
through Flatpak installation, repair and removal. The [mount trials](../status.md#gnome-folder-disconnection-at-00ef48f4)
passed on native and granted paths with the extracted pair. The stock
portal still refused the shared lock. Keep graphical login separate.

At `567c8472`, [both MSI and both Flatpak builds](candidate-artifacts.md#vacant-excluded-names-at-567c8472)
passed. The x64 MSI version is 0.2.2231. The [previous package](../status.md#vacant-excluded-name-at-f69ded14)
kept the expired filter record after a successful download.
The packaged Linux worker passed both history sizes and all 32 occupied
cases. The [fresh Windows guest](../status.md#native-windows-x64-at-567c8472)
passed all 28 replacement imports and both large imports. The
[GNOME and signed return checks](../status.md#gnome-transfers-and-signed-returns-at-567c8472)
passed. Keep [native package acceptance](candidate-checks.md) open.

At `7fb475ba`, [both MSI and both Flatpak builds](candidate-artifacts.md#library-switch-and-duplicate-edits-at-7fb475ba)
passed. The x64 MSI version is 0.2.2222. The [previous package](../status.md#library-switch-and-overlapping-cleanup-failures-at-11ed12c4)
allowed cleanup of disputed files and delayed the edit of a duplicate.
The [Linux x64 package](../status.md#linux-switch-and-duplicate-comparisons-at-7fb475ba)
passed those comparisons. Keep [native acceptance](candidate-checks.md) open.

At `11ed12c4`, [both MSI and both Flatpak builds](candidate-artifacts.md#replacement-and-cleanup-at-11ed12c4)
passed. The x64 MSI version is 0.2.2217. The [previous package](../status.md#empty-album-failure-at-98a2b39f)
removed an edited photo when the new album had no corresponding name.
The [development worker](../status.md#protect-unlisted-files-and-allow-the-next-edit)
retained the original across expiry and restart. Keep [native package
acceptance](candidate-checks.md) open.

At `f20c4f99`, [both MSI and both Flatpak builds](candidate-artifacts.md#cross-folder-deletions-at-f20c4f99)
passed. The x64 MSI version is 0.2.2209. The [previous package](../status.md#gnome-large-folders-and-account-comparisons-at-edbe2024)
recreated a recently deleted file from a second folder while its
deletion mark was still live. The [Linux x64 package](../status.md#linux-deletion-expiry-and-overlapping-inbox-at-f20c4f99)
passed six imports and 16 cleanup scans. Keep the [remaining native
trials](candidate-checks.md) open.

At `edbe2024`, [both MSI and both Flatpak builds](candidate-artifacts.md#ascii-path-comparison-at-edbe2024)
passed. The x64 MSI version is 0.2.2197. Linux x64 passed the
[active histories](../status.md#linux-history-and-offline-edits-at-edbe2024),
[recovery](../status.md#native-imports-and-desktop-checks-at-edbe2024)
and [large folder checks](../status.md#linux-transfer-and-large-folder-checks-at-edbe2024).
The [installed repair and both signed transitions](../status.md#installed-flatpak-repair-and-signed-updates-at-edbe2024)
and [hosted reconstructions](../status.md#reconstruction-of-edbe2024)
passed. The [complete NTFS run](../status.md#complete-ntfs-run-at-edbe2024)
with 4,096 MiB passed both large imports, the offline edit and all
three scans of the 320,000 active rows. The [first](../status.md#first-ntfs-run-at-edbe2024)
and [second](../status.md#second-ntfs-run-at-edbe2024) runs exceeded
180 seconds with 3,072 MiB. Four populated directory moves required
parking. The [GNOME imports and HTTPS checks](../status.md#gnome-imports-and-https-at-edbe2024)
and [Linux upload comparisons](../status.md#linux-upload-queues-and-native-edits-at-edbe2024)
passed. The Windows upgrades from [0.2.2190](../status.md#windows-msi-upgrade-from-022190-at-edbe2024)
and [standalone 0.1.4](../status.md#windows-msi-upgrade-from-standalone-014-at-edbe2024)
each retained all three mappings after removal. The [Flatpak rollback](../status.md#installed-flatpak-rollback-and-portal-repair-at-edbe2024),
[signed Linux returns](../status.md#signed-linux-profile-returns-at-edbe2024)
and [GNOME recovery checks](../status.md#gnome-membership-and-sqlite-recovery-at-edbe2024)
passed. The [paired desktop exchange](../status.md#paired-desktop-exchange-at-edbe2024)
verified three identical originals and asset IDs on both x64 desktops
and no repeat transfers after restart. The relay delayed the following
album list response to read the Windows transfer counters.
Keep the [remaining trials](candidate-checks.md) open.

At `01d41985`, [both MSI and both Flatpak builds](candidate-artifacts.md#windows-album-test-setup-at-01d41985)
passed. The x64 MSI version is 0.2.2190. The [hosted reconstructions](../status.md#reconstruction-of-01d41985)
matched. Linux x64 passed the [album retries](../status.md#native-linux-album-moves-at-01d41985),
[active imports](../status.md#large-active-imports-and-donor-changes-at-01d41985),
[historical imports](../status.md#large-historical-accounts-at-01d41985)
and [initial desktop checks](../status.md#first-gnome-and-offline-input-checks-at-01d41985).
The [review ledger](../../tools/rust-qa/prototype/offline/cargo-review-ledger.md)
retains 271 open Cargo conclusions. The [GNOME Flatpak](../status.md#installed-gnome-flatpak-at-01d41985)
passed the update and rollback trials. All [six GNOME handovers](../status.md#signed-gnome-handovers-at-01d41985),
[three folder modes and both HTTPS checks](../status.md#native-gnome-transfers-at-01d41985)
passed with the same worker. The [first NTFS run](../status.md#first-ntfs-run-at-01d41985)
failed on a 180-second timeout during the 320,000-row active scan.
Both large imports and the immediate second rename passed their
individual checks. The [second NTFS run](../status.md#second-ntfs-run-at-01d41985) passed
the active scan but failed the offline edit check. Keep the Windows, performance and remaining
[native checks](candidate-checks.md) open.

At `0c18cca7`, [both MSI and both Flatpak builds](candidate-artifacts.md#album-ownership-after-blocked-moves-at-0c18cca7)
passed. The x64 MSI version is 0.2.2189. The Linux package passed
[both publication cases](../status.md#album-ownership-on-linux-x64-at-0c18cca7).
The [ARM64 test failure](../status.md#package-checks-at-0c18cca7)
requires a corrected test executable for the Windows x64 comparison.
Keep the four direct folder refusals in the [earlier Windows guest](../status.md#native-windows-checks-at-0b717dbc)
separate from its successful file moves.

The [blocked album move](../status.md#blocked-album-moves-at-0b717dbc)
excludes `0b717dbc`. The corrected Linux debug worker preserved ownership
through two refusals and a retry. Verify both packaged workers, including
the second immediate rename on NTFS.

At `0b717dbc`, [both MSI and both Flatpak builds](candidate-artifacts.md#indexed-ntfs-renames-at-0b717dbc)
passed. The x64 MSI version is 0.2.2187. Verify the [updated NTFS
worker](../status.md#ntfs-identity-after-publication) against the
[failed guest](../status.md#native-windows-checks-at-635d0c64).
Keep direct directory moves and moves with temporarily parked
synthetic children separate in the [native checks](candidate-checks.md).

At `d1ef8a39`, [both MSI and both Flatpak builds](candidate-artifacts.md#album-rename-conflicts-at-d1ef8a39)
passed. The x64 MSI version is 0.2.2184. The packaged Linux x64
worker passed [both rename directions](../status.md#album-rename-conflicts-on-linux-x64-at-d1ef8a39)
and the [large import and recovery checks](../status.md#native-linux-imports-and-recovery-at-d1ef8a39).
Both [archive reconstructions](../status.md#reconstruction-of-d1ef8a39)
matched the package inputs. The [local Windows workspace](../status.md#windows-workspace-at-d1ef8a39)
is staged. The [remaining x64 checks](candidate-checks.md) include native
Windows verification, offline guest builds and resource measurements.

At `635d0c64`, [both MSI and both Flatpak builds](candidate-artifacts.md#whole-library-histories-at-635d0c64)
passed. The x64 MSI version is 0.2.2182. The [Linux x64 histories](../status.md#whole-library-histories-at-635d0c64),
[working imports](../status.md#linux-imports-and-private-immich-at-635d0c64)
and [interrupted starts](../status.md#native-linux-restart-checks-at-635d0c64)
passed. The [local Windows guest](../status.md#native-windows-checks-at-635d0c64)
passed both large imports and failed the owned directory and indexed
photo renames. A [conflicting album rename](../status.md#conflicting-album-renames-at-635d0c64)
left a partial rename in both directions. This excludes the package
from acceptance. Repeat the [native checks](candidate-checks.md).

At `49860d2b`, [both MSI and both Flatpak builds](candidate-artifacts.md#active-mirror-histories-at-49860d2b)
passed. The [Linux x64 active history trials](../status.md#active-imports-on-linux-x64-at-49860d2b)
included a populated 320,000-row import with a committed WAL, two
filter changes and the preceding read failure. The original watcher
survived each of the two editor controls. The eight changed-donor
dialogs on Wayland, six first-stage interruptions, twenty further
interruption and Save cases, eight registration cases and four writable
.NET return trials passed. [Both Linux reconstructions and the Windows link comparisons](../status.md#reconstruction-of-49860d2b)
matched. The [whole-library and rename regressions](../status.md#whole-library-histories-at-49860d2b)
exclude this package from acceptance. Repeat the [remaining x64 checks](candidate-checks.md)
on the replacement, including offline guest builds and resource measurements.

At `a83ecf87`, [all four packages](candidate-artifacts.md#first-login-history-at-a83ecf87)
built after the [login history correction](../status.md#first-login-history-at-49418a6f).
The Linux x64 package passed six first import cases, twenty successor
cases and eight registration checks. The [Windows host tests](../status.md#windows-login-history-check-at-a83ecf87)
passed. The [native Windows login checks and eleven Flatpak cases](../status.md#windows-login-history-and-installed-flatpak-at-a83ecf87)
and [hosted reconstructions](../status.md#reconstruction-and-wayland-checks-at-a83ecf87)
also passed, as did [both large NTFS imports and four GNOME recovery cases](../status.md#windows-large-imports-and-gnome-journal-recovery-at-a83ecf87).
The independent review led to reproductions of the [two editor failures](../status.md#restoring-an-editor-and-scanning-during-a-check-at-a83ecf87)
and [active mirror history failures](../status.md#large-active-mirrors-at-a83ecf87).
This excludes `a83ecf87` from acceptance. Rebuild and repeat the native
checks. Independent offline guest builds, resource budgets and formal
acceptance are open.

The [first import fix](../status.md#unpublished-first-import-at-9153d990)
at `49418a6f` passed [all 26 worker cases and eight GNOME dialogs](../status.md#first-import-dialogs-at-49418a6f).
All [four private packages](candidate-artifacts.md#first-import-before-publication-at-49418a6f)
built successfully. The [Windows observer tests](../status.md#windows-first-import-comparison-at-49418a6f)
and [Windows guided imports](../status.md#native-windows-guided-imports-at-49418a6f)
passed. This build still returned a login history error when all prior
copies were inactive.

The worker at `9153d990` corrects a [missed edit during album recovery](../status.md#restored-album-membership-and-an-in-place-edit-at-b38fec32).
All [four builds](candidate-artifacts.md#local-edits-during-album-recovery-at-9153d990),
the [Windows driver checks](../status.md#windows-test-inputs-at-9153d990)
and the [Linux comparison](../status.md#four-private-packages-at-9153d990)
passed. The [large imports and return copies](../status.md#large-imports-and-return-copies-at-9153d990)
and the [Windows NTFS checks](../status.md#native-windows-ntfs-and-gnome-at-9153d990)
passed. Four interruptions before publishing the first copy blocked
recovery after a donor change. This revision is excluded from acceptance.

All [four builds at b38fec32](candidate-artifacts.md#reuse-declaration-and-source-credits-at-b38fec32)
passed. The [package comparisons and 19 initial desktop checks](../status.md#four-private-packages-at-b38fec32)
verified the revised notices and the first GNOME sessions. Both hosted
GNOME runs passed. The [Linux worker](../status.md#large-imports-and-settings-recovery-at-b38fec32)
passed the large imports and all 24 recovery cases. Both [cold boot trials](../status.md#native-linux-cold-boots-at-b38fec32)
retained the original transfer. The [Windows host tests](../status.md#windows-host-tests-and-earlier-archive-comparison-at-b38fec32)
cover the drivers. The [Windows upgrade from 0.2.2138](../status.md#windows-msi-upgrade-and-gnome-notifications-at-b38fec32),
[hosted reconstruction](../status.md#hosted-x64-reconstruction-at-b38fec32),
[writable successor](../status.md#writable-successor-and-additional-linux-checks-at-b38fec32)
and [large WAL imports](../status.md#large-wal-imports-and-writable-returns-at-b38fec32)
passed. The standalone upgrade, offline Windows guest builds, remaining
native checks, resource budgets and review are open.
The 271 Cargo SPDX conclusions are separate from source byte matches.

All [four builds at 1782c07f](candidate-artifacts.md#keep-interrupted-settings-during-handover-at-1782c07f)
passed. The [archive and package comparisons](../status.md#package-checks-at-1782c07f)
and the [first native Linux desktop checks](../status.md#native-linux-desktop-and-folders-at-1782c07f)
passed. The [Windows observer inputs](../status.md#source-coverage-and-windows-inputs-at-1782c07f)
are pinned. Both [hosted x64 reconstructions](../status.md#independent-x64-reconstruction-at-1782c07f)
matched. The [populated history and native import](../status.md#populated-history-and-native-folder-scope-at-1782c07f),
[Linux return and transfer trials](../status.md#native-handover-and-transfer-recovery-at-1782c07f)
and [additional GNOME sessions](../status.md#native-gnome-settings-and-album-changes-at-1782c07f)
passed. The [source inventory](cargo-notice-review-shared-07.md#repeat-comparison-at-1782c07f)
and [upstream comparisons](cargo-source-history-1782c07f.md) leave the
SPDX conclusions open. Windows desktop trials, offline guest rebuilds,
MSI upgrades, remaining desktop checks and final review are separate.
The [eleven installed Flatpak checks](../status.md#installed-flatpak-and-protected-folders-at-1782c07f)
passed, including both interrupted path edits and rollback after trash.
The [HTTPS photo, video and portal login](../status.md#gnome-https-transfers-and-flatpak-login-selection-at-1782c07f),
[album switch and space recovery](../status.md#gnome-album-selection-and-download-reserve-at-1782c07f)
and [desktop queue checks](../status.md#native-gnome-removal-and-queue-checks-at-1782c07f)
passed. The 257th unlink required a separate UID with available
inotify watches. The portal launches do not cover a full login.
[Both first launches](../status.md#first-launch-and-interrupted-setup-on-gnome-at-1782c07f)
and [four queued restarts](../status.md#gnome-quit-during-a-queued-restart-at-1782c07f)
passed. The Linux worker passed the
[interrupted membership cases](../status.md#interrupted-removal-of-album-membership-at-1782c07f)
and [signed comparisons and earlier queues](../status.md#signed-comparisons-and-earlier-queues-at-1782c07f).
UDisks refused loop setup on the host. A [native x64 guest](../status.md#native-ext4-remount-in-an-isolated-guest-at-1782c07f)
passed the ext4 detach and remount as root. The [GNOME rollback trials](../status.md#gnome-membership-and-rollback-journals-at-1782c07f),
[library mirrors](../status.md#gnome-library-mirrors-and-filename-controls-at-1782c07f),
[additional transfer checks](../status.md#additional-linux-transfer-and-inventory-checks-at-1782c07f)
and [divergent transfer histories](../status.md#independent-transfer-histories-at-1782c07f)
passed.

The [Linux x64 worker at 1782c07f](../status.md#large-imports-and-combined-recovery-at-1782c07f)
passed the twenty recovery cases, including all four combinations that
blocked `600e58ab`. Both large removal marks passed. The
[Windows NTFS worker](../status.md#large-imports-and-interrupted-saves-on-ntfs-at-1782c07f)
passed both large imports and all three interrupted Save positions,
including the linked original. The [signed Linux startup comparison](../status.md#signed-linux-reentry-and-imported-exclusions-at-1782c07f)
passed with both locks. The installed performance smoke run supplies
no budget measurements. The [second Windows import](../status.md#guided-second-import-on-windows-at-1782c07f)
passed with three retained mappings between two four-row profiles.
The same NTFS guest passed the 100,001-entry comparison.
The [two-session switch and MSI upgrades](candidate-checks.md#windows-x64)
still require separate guests. The [earlier package comparison](../status.md#private-packages-and-net-return-at-600e58ab)
remains evidence for its own revision only.

The [populated history](../status.md#populated-history-and-desktop-recovery-at-600e58ab)
and [sixteen recovery cases](../status.md#large-imports-and-settings-recovery-at-600e58ab)
passed on Linux at `600e58ab`. A [combined interruption](../status.md#changed-donor-after-an-interrupted-save-at-600e58ab)
blocks acceptance of that package.

Two [foreground restart failures](../status.md#restart-with-an-unchanged-donor-after-9ada7480)
exclude `9ada7480` from acceptance. Recheck all sixteen recovery cases
on its replacement and repeat the native installed handover.

All [four builds at 78c47669](candidate-artifacts.md#additional-source-credits-at-78c47669)
passed. The [20 original archives](../status.md#package-checks-at-78c47669)
and [additional source credits](../status.md#native-inputs-and-portable-credits-at-78c47669)
matched. The [large imports](../status.md#large-imports-on-linux-at-78c47669)
and [first native Linux checks](../status.md#linux-transfer-and-desktop-checks-at-78c47669)
passed. Both [hosted reconstructions](../status.md#independent-x64-reconstruction-at-78c47669),
[Windows NTFS transfers](../status.md#windows-ntfs-and-private-immich-at-78c47669)
and [320,000 historical mappings](../status.md#populated-large-history-at-78c47669)
passed. A [blocked second import](../status.md#changed-source-after-an-interrupted-second-import)
requires replacement packages. The [development pair](../status.md#keeping-a-prepared-copy-without-opening-it)
passed the worker and GNOME cases. Repeat the packaged trials and installed
handover on both x64 targets. The [Windows language comparison](../status.md#native-language-and-desktop-checks-at-47f0cd28)
passed at the previous revision.

The [four packages at 47f0cd28](candidate-artifacts.md#accessible-settings-lists-at-47f0cd28)
passed the [archive, attribution and initial Linux checks](../status.md#package-checks-at-47f0cd28).
Both [hosted reconstructions](../status.md#independent-x64-reconstruction-at-47f0cd28)
matched. The [Linux recovery and return comparison](../status.md#large-database-recovery-and-return-to-net-at-47f0cd28)
covers committed WAL edits and a hot donor with changed pages. The
readers opened the two return pairs. Keep the writable desktop and
native Windows tests separate. The [preceding Windows session](../status.md#windows-folder-modes-and-sign-in-at-e9d077f7)
passed sign-in but left a permission case open.

All [four builds at e9d077f7](candidate-artifacts.md#xkb-and-parser-credits-at-e9d077f7)
passed. The [archive and installation input comparisons](../status.md#package-checks-at-e9d077f7)
cover both private 0.2.2113 MSIs and the x64 notice sets. The
[Linux import](../status.md#linux-import-and-notice-comparison-at-e9d077f7),
[recovery, transfers and first GNOME checks](../status.md#native-linux-transfers-and-recovery-at-e9d077f7)
passed. The Windows worker matched the previous package but the editor
and four NTFS inputs changed. Repeat the local trials. The
[shared notice review](cargo-notice-review-shared.md) leaves two
attribution questions open. Native and licensing acceptance remain open.

The [four private packages at e1b3b728](candidate-artifacts.md#seven-upstream-files-at-e1b3b728)
include seven additional upstream files. All 20 archived inputs and
outputs matched Actions. The two MSIs report 0.2.2105. The
[Linux](../status.md#large-imports-and-linux-recovery-at-e1b3b728)
and [Windows NTFS](../status.md#large-import-on-local-ntfs-at-e1b3b728)
large imports passed. Both systems uploaded one replacement without
repeating it on restart. The two workers passed the eight shared transfer
groups. The [first 19 GNOME checks](../status.md#native-gnome-and-compiler-preparation-at-e1b3b728),
[additional desktop checks and hosted reconstructions](../status.md#native-package-reconstructions-and-gnome-permissions-at-e1b3b728)
and [three folder modes and TLS](../status.md#three-folder-modes-and-tls-at-e1b3b728)
passed. The [seven-record source review](cargo-notice-review-e1b3b728.md)
identified missing XKB credits. The [updated notice sets](../status.md#source-credits-after-e1b3b728)
are included in the successor.

The Windows sign-in control at `982ec3a9` retained five originals
and added a sixth. Its [separate permission check](../status.md#windows-sign-in-and-a-failed-permission-observation-at-982ec3a9)
could not activate the editor. Repeat on the current package. Full
native x64 acceptance, offline reconstruction and license review remain
open. The [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143856414)
failed. The package results do not resolve that finding.

The [four private packages](candidate-artifacts.md#localized-diagnostics-at-982ec3a9)
built at `982ec3a9`. All 20 archives matched the Actions digests. Both
MSIs report 0.2.2099. The [Linux x64 checks](../status.md#linux-x64-transfers-and-recovery-at-982ec3a9)
cover the language change during a failed scan, large imports, recovery
and real Immich transfers. [Both HTTPS trials](../status.md#private-desktop-and-archive-checks-at-982ec3a9)
passed on private GNOME displays. The native Windows tests and offline
rebuilds for this revision remain open. The [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49140657845)
failed. No finding disposition is inferred from this result.

The [source comparison](cargo-notice-review-982ec3a9.md) verified 58 package
rows and 136 license files for 18 source records. RI-AC09 remains open.
The 271 unresolved Cargo SPDX entries retain their original values.
Repeat the package checks after the additional author credits.

[All four private packages](candidate-artifacts.md#direct-folder-history-at-fea47882)
and 20 archived inputs and outputs passed digest verification at `fea47882`.
Both Windows installers report 0.2.2091. The Linux x64 package passed
[all four folder history trials](../status.md#direct-folder-history-and-large-imports-at-fea47882)
after the [failure at 6d89e7d4](../status.md#preserving-existing-portal-transfers-after-6d89e7d4).
It retained the same rows after a path edit, a pending write and a restart.
The large import, archived profiles, checkpoint readbacks and stock
portal repair passed. Native Windows acceptance remains open.

The optional [ARM64 WPF primary check](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086242/job/151140525538)
could not verify WPF worker shutdown. Foreground details were unavailable.
Rust primary and private input desktop passed separately.
The two [x64 CodeQL jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133092134)
failed. No finding disposition is inferred from job status.

All [four private packages](candidate-artifacts.md#tray-restart-and-quit-at-6d89e7d4)
built at `6d89e7d4`. Both experimental targets passed their build gate.
The 20 archive hashes matched. The first Linux run stopped after
packaging when the registry refused the database pull. The separate
Immich retry reported the same packaged x64 worker hash.

The [packaged Linux checks at `6d89e7d4`](../status.md#packaged-linux-tray-and-import-checks-at-6d89e7d4)
passed all eight tray schedules and the three related lifecycle checks.
Both [Linux reconstructions](../status.md#linux-reconstruction-and-installed-gnome-checks-at-6d89e7d4)
matched six hashes each. The single-folder Flatpak retained the profile
through uninstall. The [local Windows upgrade](../status.md#private-msi-update-to-022071)
to 0.2.2071 passed on the preceding pair. The current MSI is 0.2.2079.
The [Windows storage comparison](../status.md#windows-storage-comparison-at-659dcc94)
passed 40 C# assertions and four restarts at `659dcc94`. Its compiler
inputs remain unchanged.

At `6d89e7d4` the [Windows NTFS trial](../status.md#local-windows-ntfs-and-gnome-https-at-6d89e7d4)
passed the large import, both scans, 12 native tests, seven album cases
and eight transfer groups. GNOME passed HTTPS for photo and video and
the three-mode restart. The [Linux handovers](../status.md#large-folders-and-linux-handover-at-6d89e7d4)
covered the signed desktop, WAL recovery, a second guided import,
desktop export and rollback with trash. The [0.2.2079 upgrade and GNOME
Stop trial](../status.md#native-upgrade-to-022079-and-gnome-stop-at-6d89e7d4)
passed. The 0.1.4 predecessor and other Windows desktop cases remain separate.

The [four private packages](candidate-artifacts.md#large-import-recovery-at-659dcc94)
built at `659dcc94`. All 20 archive hashes matched. The
[packaged Linux checks](../status.md#packaged-linux-and-private-windows-media-at-659dcc94)
covered large imports, interruption and disk-full recovery, signed
profiles, graphics, accessibility and the second desktop consumer.
Both experimental targets satisfy the build requirement. The optional
WPF ARM64 default-desktop Quit observation failed while the private one passed.
The [Windows x64 NTFS check](../status.md#ntfs-large-import-and-native-transfer-comparison-at-659dcc94)
passed the large import, both scans, 12 native tests, seven album cases
and eight transfer cases. The [Linux archive and object checks](../status.md#independent-linux-reconstruction-and-wayland-receipts-at-659dcc94)
also passed. Windows desktop, installer, resource and independent guest
checks remain open. The [tray restart comparison](../status.md#queued-quit-during-a-tray-restart-after-659dcc94)
reproduced an extra watcher start after Quit on this package. The
corrected local editor passed all six repeats. Verify the replacement
packages on both x64 desktops.

The [WPF two-session handover, GNOME and .NET readback](native-473eca1e.md)
passed on `473eca1e`. **RI-AC03 remains open.** The [large import control](../status.md#large-import-recovery-after-473eca1e)
reproduced a blocked upload in that package. Repeat the large tests and
the native checks on the replacement pair. Keep the [file review](native-473eca1e.md#source-attributions)
separate from any SPDX conclusions.

The [NTFS comparison](../status.md#ntfs-restart-and-transfers-at-473eca1e)
passed all 12 native tests, seven album cases, eight transfer fixtures
and the synthetic reservation at `473eca1e`. The [GNOME HTTPS trials](../status.md#gnome-over-https-at-473eca1e)
passed with both media types. The [Windows reference link](../status.md#independent-windows-link-at-473eca1e)
reproduced both x64 images and compiler receipts. The [Cargo comparison](../status.md#cargo-comparison-at-473eca1e)
matched all eight compiled package lists. The 271 unresolved Cargo
records still require separate review. Neither the synthetic NTFS state
nor a hosted link qualifies as a power-loss or offline guest result.

The [Linux x64 offline reconstruction](../status.md#independent-linux-rebuild-at-473eca1e)
and [private Flatpak updates](../status.md#gnome-sessions-and-flatpak-rollback-at-473eca1e)
passed at `473eca1e`. RI-AC08 still requires the Windows guest results.
The [Windows Japanese input test](../status.md#japanese-input-and-windows-cleanup-at-de3531ce)
passed on the earlier portable package at `de3531ce`. Confirmed
language and layout restorations cover the disposable account.

All [four private packages](candidate-artifacts.md#interrupted-backup-publication-at-473eca1e)
built at `473eca1e`. Both Linux x64 hosted GNOME runs passed and all 20
archive hashes matched Actions. The [local GNOME and signed return trials](../status.md#gnome-and-signed-return-at-473eca1e)
passed with the same worker. The [Windows build discs](../status.md#offline-inputs-at-473eca1e)
passed preparation. The native Windows reconstructions, installed
handover, resource budgets and independent reviews remain open.

The [Linux x64 release worker at 473eca1e](../status.md#packaged-linux-restart-at-473eca1e)
passed nine first-backup interruption cases, four more with a WAL
donor, six tombstone cases, two clock reversals and the receipt limit.
The WAL cases stop the worker after a successful import checkpoint.
They leave checkpoint interruption, power loss and NTFS open.

The [Windows x64 NVDA trial](../status.md#nvda-on-both-connection-pages-at-de3531ce)
passed at `de3531ce` with six speech cues each in English and German
on the portable Connection page. This is partial RI-AC06 evidence.

The [two Linux hard-link controls](../status.md#packaged-hard-link-controls-at-9334ec76)
failed on `9334ec76` after publication of a snapshot or its manifest.
The [correction](../status.md#both-names-of-a-first-backup-after-process-loss)
at `473eca1e` passed independent review for the tested Linux process
interruptions on tmpfs with one standalone database. RI-AC03, RI-AC05
and RI-AC10 remain open for the packaged pair, Windows, other journal
layouts, power loss and wider integration.

The [four packages and both hosted GNOME runs](candidate-artifacts.md#fiat-author-supplement-at-de3531ce)
passed at `de3531ce`. The [independent migration review and two Linux
controls](../status.md#restart-after-an-unfinished-copy-or-an-earlier-clock)
identified a blocked restart after an unfinished first snapshot and
a backup collision after the clock moved backwards. Both corrections
passed on the development worker. Require new packages, the partial
snapshot and clock trials, native Windows execution and a fresh review
for RI-AC03, RI-AC05 and RI-AC10. The Linux [eight transfer cases](../status.md#transfer-suite-and-private-packages-at-a98ebe9e)
at `a98ebe9e` do not establish an NTFS result.

The [signed desktop return](../status.md#packaged-return-to-the-signed-desktop-at-a98ebe9e)
and [ten-session rollback](../status.md#flatpak-rollback-and-wal-recovery-at-a98ebe9e)
passed at `a98ebe9e` on Linux x64. The [Windows two-session trial](../status.md#two-windows-sessions-at-2ecb1c08)
stopped at UI Automation enumeration. Repeat with the corrected
observer. The [source inventory](../status.md#fiat-source-attribution-for-the-next-private-packages)
now includes a separate Fiat authors list. Confirm its inclusion in
package notices and compare the final link on that revision.

The [Linux x64 worker and Flatpak at 0ef64328](../status.md#packaged-writer-protection-at-0ef64328)
retained the original during concurrent writes. Both GNOME portal
trials passed without a binary override. The [return copy](../status.md#cleanup-history-and-the-return-to-net)
has separate development evidence. RI-AC03 and RI-AC04 still require
the replacement pair, native Windows tests and independent review.

The [8eb2be54 packages](candidate-artifacts.md#first-scan-and-graphics-recovery-at-8eb2be54)
passed both hosted GNOME runs, the local cold start, graphics recovery,
Orca, input, scaling and nine import checks on Linux x64.
**RI-AC04 remains open.** The [shared writer](safe-fs-review-8eb2be54.md)
lost an edit after upload on Linux. The [development fix](../status.md#linux-x64-and-the-shared-writer-at-8eb2be54)
passed on local tmpfs. Recheck both replacement packages and the external
portal grant. The [notice review](notices-review-8eb2be54.md) uses earlier
`c4612411` payloads and leaves RI-AC09 open.

The [four c4612411 builds](../status.md#private-builds-and-offline-inputs-at-c4612411)
and both hosted GNOME runs passed. The [tray and Job Notebook test](../status.md#tray-focus-and-job-notebook-at-25221fec)
verified foreground and keyboard focus at `25221fec`. Independent
[Windows and Linux links](../status.md#independent-reconstructions-of-25221fec)
reproduced that same earlier pair.

The [Linux x64 package at c4612411](../status.md#linux-import-capacity-and-desktop-restart-at-c4612411)
passed the 29th import, retry, desktop restart and scaling checks.
The [interrupted first start](../status.md#process-loss-before-the-first-imported-scan)
reproduced a blocked upload on this package. The fixes for that failure,
[saving settings before the first scan](../status.md#first-scan-after-saving-imported-settings)
and [initial device creation](../status.md#first-graphics-device-on-gnome-x64)
passed development checks. Repeat with the next package pair. The
[Windows scaling result](../status.md#windows-display-scaling-at-db0ade09)
applies to the earlier Windows x64 build.

The [25221fec packages](candidate-artifacts.md#tray-focus-and-import-retry-at-25221fec)
passed the four builds. [Linux imports](../status.md#linux-import-protections-at-25221fec)
passed the active-lock and second handover comparisons. The
[independent migration review](migration-review-25221fec.md) identified
an oversized receipt. The [local correction](../status.md#import-receipt-capacity-and-review)
and [Windows composition correction](../status.md#windows-composition-at-db0ade09)
need release-package checks. The two independent native build comparisons
for [db0ade09](../status.md#independent-reconstructions-and-flatpak-rollback-at-db0ade09)
cover the previous pair.

The [db0ade09 startup checks](../status.md#portable-startup-and-desktop-checks-at-db0ade09)
passed with signed Linux 3.0.4, both reentry observers and the packaged
worker. The GNOME editor passed the second import, Settings return,
rapid activation, both pending Quit checks and the scale change.
The [Windows tray control](../status.md#windows-tray-focus-after-minimizing-at-df8cb56f)
restored the editor but left its invisible tray receiver in front.
The correction at `00769d62` passed the native x64 test at `25221fec`. The
[independent package comparisons](../status.md#hosted-reconstructions-of-df8cb56f)
reproduced the previous `df8cb56f` executables on both systems.

The [packaged GNOME editor](../status.md#desktop-shutdown-checks-at-df8cb56f)
at `df8cb56f` passed both early exit regressions, Quit with a pending
connection check and mixed DPI. The independent Windows desktop link
of `5f8f3644` differed on the first attempt. The [NVDA path correction](../status.md#windows-reader-path-at-5f8f3644)
still requires the native run. The [portable Linux startup guard](../status.md#portable-linux-startup-protection)
passed with a debug worker and signed 3.0.4. Repeat on the rebuilt package.

The [Linux imports and mixed DPI trial](../status.md#linux-import-and-scale-checks-at-5f8f3644)
passed on `5f8f3644`. That editor exited prematurely on
[immediate reopening](../status.md#closing-and-reopening-the-wayland-editor)
and [Quit during login startup](../status.md#login-change-during-quit).
The local debug editor at `7b453da2` passed both comparisons with the
packaged worker. Rebuild and repeat on the paired packages. The
[Windows reader cleanup failure](../status.md#windows-screen-reader-cleanup-at-b97c7ae0)
left the NVDA product check open. The [hosted reconstructions](../status.md#hosted-reconstructions-of-6fb3f711)
cover `6fb3f711` only.

The [GNOME package](../status.md#packaged-gnome-tray-checks-at-6fb3f711)
at `6fb3f711` passed tray restart, Job Notebook, the signed repeat
import, Orca and Japanese composition. It predates the
[reserved name fix](../status.md#reserved-first-import-names-and-old-profiles).
The [independent hosted comparisons](../status.md#independent-reconstructions-of-b97c7ae0)
cover the previous `b97c7ae0` package. Both installed x64 platforms
and disconnected reconstruction still require the replacement.

The [Linux first and repeat imports](../status.md#packaged-linux-imports-at-b97c7ae0)
and [all 11 installed GNOME limits](../status.md#installed-gnome-measurements-at-b97c7ae0)
passed at `b97c7ae0`. The [background startup correction](../status.md#tray-availability-during-background-startup)
requires four replacement packages and native checks on both x64
desktops, including the competing imports and Job Notebook.

The [manual first import at 9c2f5565](../status.md#manual-import-and-crowded-data-directory-at-9c2f5565)
allowed duplicate uploads after registration loss. The corrected
worker at `f68b7bef` passed locally. Verify both packaged x64 workers.
The [NTFS and Linux comparisons](../status.md#windows-ntfs-and-linux-transfer-comparison-at-63f54660)
at `63f54660` agreed on seven transfer fixtures and 15 album cases.
The [two offline Linux rebuilds](../status.md#ubuntu-native-object-comparison-at-63f54660)
matched that revision, including the independent SQLite and ring check.

The [four packages at 63f54660](candidate-artifacts.md#first-registration-control-at-63f54660)
are controls. The [competing writer trial](../status.md#concurrent-first-imports-at-63f54660)
failed on the packaged worker. The fix at `f25afd81` passed locally
with one upload and one retained mapping. Both x64 packages still need
verification. The installed Linux x64 close latency exceeded its p95
budget. The [Windows MSI and Ubuntu reconstruction](../status.md#offline-reconstruction-on-windows-and-linux)
cover earlier revisions and different build stages.

Keep `dab7a4d5` as a control. Two [further interruptions](../status.md#two-further-import-interruptions-at-dab7a4d5)
allowed an independent child profile to occupy a reserved name. The
Linux worker at `b8c4dd57` passed both new cases and the first-copy
trial. Repeat on the rebuilt x64 packages. The [fourth Windows
performance comparison](../status.md#windows-inventory-observation-at-77569b9f)
stopped during the first WPF scan. There is no paired budget yet.

The [packaged GNOME trial at dab7a4d5](../status.md#packaged-second-import-at-dab7a4d5)
passed both registration outages and all six refusals. The preserved
directory kept its identity. Four mappings reopened with no transfers.
Both older workers and the WAL-only donor passed the Linux comparison.
The [private x64 MSI update at 77569b9f](../status.md#private-windows-x64-process-guard-at-77569b9f)
passed both live refusals, both repairs and removal. Repeat the Windows
handover and installer checks on the replacement package.

The [two interruption cases](../status.md#interrupted-copies-before-registration)
found in independent review reproduced with the earlier debug worker.
The corrected worker and GNOME desktop passed their local checks at
`a3d2e1df`. The [third Windows
performance comparison](../status.md#third-windows-performance-control-at-0bbaf0d7)
stopped during WPF cleanup before any Rust measurements.

Both [0.2.1948 MSI inventories](../../tools/rust-qa/prototype/msi/inventory.md#private-pair-at-77569b9f)
matched the linked packages. The x64 process guard was independently
rebuilt byte for byte. Full reconstruction, executable provenance and
license review remain open under RI-AC08 and RI-AC09.

The [77569b9f Linux x64 package](../status.md#disconnected-reservations-at-77569b9f)
accepted a default selection with a disconnected reservation. Keep it
as a control. The corrected debug pair passed the guided second import,
including six refusals and a clean restart with four mappings. Apply
these checks on both rebuilt desktops. Record the [language and input
results](../status.md#native-input-and-package-controls-at-77569b9f)
separately. The [second Windows performance control](../status.md#second-windows-performance-control-at-0bbaf0d7)
did not establish a reference budget.

Keep `0bbaf0d7` as a control. The [offline profile cases](../status.md#offline-import-paths-at-0bbaf0d7)
and [GNOME close latency](../status.md#installed-gnome-comparison-at-0bbaf0d7)
prevent acceptance. Repeat them with the new MSI, worker and editor.
The [Linux extraction failure](../status.md#codeql-and-display-controls-at-0bbaf0d7)
also needs a new report. The [installer change](../status.md#private-msi-process-check-at-df5179f4)
requires fresh native repair, live refusal, upgrade and removal evidence.

The [four private packages at 0bbaf0d7](candidate-artifacts.md#successor-reservation-packages-at-0bbaf0d7)
passed their build checks. The [Linux x64 worker and desktop](../status.md#private-linux-packages-at-0bbaf0d7)
passed both receipt generations, the new interrupted switch cases and
the second guided import. The [Windows hot journal trial](../status.md#wpf-handover-with-an-interrupted-sqlite-commit-at-08551812)
passed on the preceding control. Repeat the native comparisons on the
same revision before accepting the x64 pair.

**Local verification on December 13.** The original `182d21a4` packages
remain comparison inputs. The [local GNOME results](../status.md#native-gnome-checks-at-182d21a4)
cover the first transfer, three modes, portal repair, Job Notebook and
the signed return with a WAL-only transfer. The [local Windows upgrade](../status.md#windows-x64-on-a-new-encrypted-disk)
passed both repairs, live refusal, upgrade and removal for 0.2.1877.
Two [interrupted publication failures](../status.md#interrupted-publication-on-linux)
block acceptance of those binaries. The worker fixes at `9f26e517`
passed [packaged Linux x64 fault injection](../status.md#replacement-packages-at-a531bdfd)
at `a531bdfd`. The hosted rerun and Linux x64 archive reconstruction passed.
The [GNOME loss trial](../status.md#gnome-editor-recovery-and-transfer-comparisons)
found that the packaged editor froze after device loss. The local fix
passed with the same worker. The [four builds at bfeb00c3](candidate-artifacts.md#recovery-control-at-bfeb00c3)
passed. The GNOME editor survived a single loss but stalled after
[a second independent incident](../status.md#two-independent-failures-in-the-same-editor).
The local correction passed twice. The original 0.1.4 to 0.2.1877
installer comparison also passed in a new guest. The missing previous
profile directories exposed [another import failure](../status.md#reservations-during-a-second-import).
The [local NTFS comparison](../status.md#ntfs-alignment-and-protected-transfers-on-windows-x64)
confirmed the alignment cause and seven passing album cases at
`bfeb00c3`. Both graphics recoveries and the second guided GNOME
import passed at `485cd259`. Repeat the native x64 checks on a
single revision with the [additional WPF and directory guards](../status.md#follow-up-on-ntfs-import-handling)
before selecting a release candidate. At `448d53b9` the
[installed GNOME comparison](../status.md#installed-gnome-comparison-at-448d53b9)
failed five idle limits and had insufficient scan samples. An empty
replacement of the previous active directory also blocked recovery.
Both require new x64 evidence under RI-AC03, RI-AC04 and RI-AC06.

At `448d53b9` the [two installed Flatpak migrations](../status.md#installed-flatpak-migration-at-448d53b9)
and the [Windows NTFS tests](../status.md#windows-x64-import-guards-at-448d53b9)
passed. The latter include standard-user WPF admission and preservation
of a newly reserved log directory. The [Linux x64 package at 08551812](../status.md#packaged-import-and-graphics-checks-at-08551812)
passed both graphics recoveries, the signed snapshot imports and the
original interrupted publication trial. The [additional legacy receipt
case](../status.md#a-competing-import-with-an-older-receipt) showed a
second publication through an old confirmation. Keep RI-AC03 and RI-AC04
open pending a corrected package and native retests.
The [local correction](../status.md#successor-reservation-across-data-homes)
also covers a change of data home. The [installed comparison](../status.md#installed-gnome-comparison-at-08551812)
at `08551812` passed nine limits and exceeded two. Retest close latency
and hidden rendering as part of the full RI-AC06 comparison. The
[Linux CodeQL gate](../status.md#offline-inputs-and-ci-at-08551812) failed
extraction on one test file.

Use the [MSI recipe](../../tools/rust-qa/prototype/msi/README.md#compile-a-current-x64-and-experimental-arm64-pair)
and [Flatpak recipe](../../tools/rust-qa/prototype/flatpak/README.md#native-package-builds)
at the same Git commit. Record the Actions run, architecture, SHA-256,
compiler inputs, source kit and reimport or installer inventory result.
Both workflows require `rewrite/rust` and private repository visibility. Check
[retention and access](candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
for every intermediate and final artifact. The two Windows runner types compile and link only.
Use a fresh Windows x64 VM and GNOME x64 test account for acceptance.

The [artifact manifest](candidate-artifacts.md) records the package digests,
compiler inputs, source kits and test reports. Use the [native checklist](candidate-checks.md)
for Windows Server 2025 x64 and Linux x64 with GNOME. The experimental
build requirement applies again if the release revision changes.

At [`182d21a4`](../status.md#private-x64-test-build-at-182d21a4) all
four packages built, both installer inventories passed and both Linux
Flatpaks reimported. An independent Ubuntu x64 build reproduced the two
portable and installed package pairs, including the upgrade control.
A [fresh build from the retained x64 source ZIP](candidate-artifacts.md#linux-x64-archive-reconstruction)
also reproduced all three candidate files without network access during
dependency preparation or compilation. Both native package lists matched.
Independent Windows x64 recompilation and installed Windows rollback
remain open.
The candidate passed initial setup against Immich 3.4.2, restart, the
installed update with existing transfers, folder grant repair, uninstall
and 19 additional GNOME sessions including Job Notebook. The [import
recovery checks](../status.md#import-recovery-after-independent-review)
cover the previously unprotected interval before registering a successor.
The local Windows VM, GNOME login and signed in-place successor checks
remain mandatory. After two failed native chooser trials the [corrected
observer](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49005101660)
verified all three folder modes against Immich 3.4.2 through pause,
resume and restart. The five mappings and transfer counts survived
restart. Both installed trials passed again using the pinned packages.
See the [replay receipts](candidate-artifacts.md#gnome-replay-receipts).

The [installed GNOME rollback](../status.md#gnome-rollback-of-the-private-rust-package)
retained the original download and two uploads, accepted a third upload
on the earlier Rust version and returned to the candidate without
transferring any file twice. The [combined ten-session trial](candidate-artifacts.md#gnome-rollback-after-grant-repair-and-deletion)
also retained a repaired folder grant, one recoverable deletion, its
tombstone and four active originals through another downgrade and update.
The two original reads before trashing matched the deleted asset.
RI-AC08 still needs the local Windows sequence and target system checks.

The [Linux x64 round trips](candidate-artifacts.md#signed-desktop-and-portable-rust-profile)
used the actual signed .NET 3.0.4 application, the private Rust Flatpak
and the portable Rust application. The original application reopened
the exported pair and uploaded another photo. The portable transfer
path and refusal of an unguarded direct import passed. These checks do
not qualify an automatic signed in-place upgrade or the Windows path.

The [signed reference snapshots](../status.md#installed-reference-comparison)
at the package revision passed 30 imports and six incomplete-WAL refusals
with the extracted Linux x64 worker. These results cover isolated imports.
The installed launch-order experiment uses a separate test program and
leaves full application handover unqualified.

The [two-generation Windows trial](candidate-checks.md#repeat-the-private-msi-upgrade)
now accepts the original 0.2.1870 and 0.2.1877 x64 MSIs. The host
[media and cabinet checks](../status.md#private-windows-upgrade-media)
passed. The [fresh local VM](../status.md#windows-x64-on-a-new-encrypted-disk)
confirmed repair, live refusal, upgrade, restart and removal for this pair.
Repeat with the successor selected for acceptance.

For RI-AC09, the [WiX code comparison](../../tools/rust-qa/prototype/msi/linked-inputs.md#matching-the-library-code)
matched all DUtil and WcaUtil text contributions in the two candidate
installers. The DLL license conclusion remains `NOASSERTION`. Microsoft
inputs, relocation values, non-code sections and the terms for
redistribution still require review.

The [`cf96c667` test history](../status.md#private-x64-candidate-at-cf96c667)
records both Ubuntu GNOME 46.0 checks with Immich 3.4.2, a separate
networkless Debian rebuild and the Windows package comparisons.
The two hosted GNOME runs used the portable editor and the installed
Flatpak with one direct folder grant. Signed installed handover, login
and rollback on the target systems remain open. See the [WiX input
review](../../tools/rust-qa/prototype/msi/linked-inputs.md) before any
distribution decision.

The Ubuntu worker passed [nine imports of retained Linux x64 profiles](../status.md#linux-x64-import-of-the-signed-304-test-profiles)
from the 3.0.4 reference, including its recorded restart after an offline
edit. The replay verified registration, row identities and source retention.
Installed desktop switching and return to the shipping worker after Rust
transfers remain open.

At `480342ef` both [Windows MSI builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48992419914)
passed duplicate link and inventory checks. The local VM unpacker accepted
the x64 payload. Both installer companions were independently reconstructed
byte for byte from the downloaded packages and pinned inputs. The action
streams matched the reviewed WiX binaries. Both [Linux Flatpaks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48992419851)
passed reimport. See [the protected profile and recovery results](../status.md#protected-profiles-and-recovery-at-480342ef)
for the worker, the two hosted GNOME failures, the corrected observer and
the optional Windows ARM64 link query. The following `cf96c667` build used
the same Rust sources as `480342ef`.

The Linux x64 build trial with the original `f520698a` source exposed a
difference in the order of two Flatpak lists. The packager now canonicalizes
only the known orderings, then verifies the reimported x64 metadata against
the original digest. No permission was added. The later runs above supersede the original packaging trial.

### Cloud GNOME Wayland at `4137b47b`

GNOME Shell 48.7 with Mutter at 1024 × 768, software Mesa Vulkan, AT-SPI
and PipeWire ran the extracted Linux x64 archive in isolated sessions.
The editor SHA-256 was `f52d0f4de2d246efe72a2485ab39d8af15b0651aacbcd7280dbcb30f3b8defba`
and worker SHA-256 was `8fca1c7c468b1a34b0e484466bb72e76707deb7d8bacc6f795291c868a19b587`.
The [observer](../../tools/rust-qa/prototype/gnome_desktop.py) identified
direct children by kernel PPid where per-thread child lists were absent,
then checked the same executable and argument. Run each line below as
arguments to `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY`
using the [test prerequisites](../../tools/rust-qa/prototype/README.md).
Use Nautilus for the log location and a working user journal for the
native target and tray cases.

| Passed checks | Observations |
| --- | --- |
| `--check-permission-draft`, `--check-permission-draft cleanup-read` | Nine stale permission states cleared. A changed URL required the key. A cancelled reload retained the watcher and draft. Read denial blocked cleanup. |
| `--folder-removal`, `--folder-removal undo`, `--folder-removal rejection` | Checked surviving uploads, pending edits, restart, original files, mappings and the distinction between local refusal and HTTP 403. |
| `--check-startup-settings`, `--check-permission-draft tray-restart` | One secondary launch, two primary version checks, restart during transfer and preservation of the saved album. |
| `--check-logs live`, `--check-logs native-target` | Session log through restart, file-manager location, target migration and journal entry with the worker PID. |
| `--duplicate-names select`, `--duplicate-album-titles isolate`, `--new-folder-scope root` | Selected originals, separate albums and the initial root-only folder scope. |
| `--large-deletion trash`, `--large-album-unassign recover`, `--mixed-mode-delete trash` | Mirrored deletion, recoverable membership removal and the independent upload folder. |
| `--scan-revision reload`, `--scan-revision folder-reorder` | Reloaded saved settings and changed folder order. |

The 17-report index SHA-256 was `02e398019c76209cb1ec42bbced854e0f7db7b6bcc01636a3ceea3c9c891e3df`.
These runs used a synthetic loopback peer. Installed Flatpak and portal
tests, physical GPU and display behavior, the real Immich server, and the
Windows VM need separate records.

## Native x64 prototype evidence

For new Windows x64 evidence, record the local guest run, source revision,
input digest and observed results. The [test host instructions](../../tools/rust-qa/windows-local/README.md)
identify the remaining GitHub targets and the x64 compiler archives.

The ordinary Windows x64 editor at `f997ee8` selected the CPU painter on the local Server 2025 WARP adapter. It produced 146 complete GDI frames and showed the filename edit on its original window. The separately compiled wgpu control rendered its edit on the same host. Both GUI processes and their workers exited through the visible Quit button. Five native test executables passed 32 tests. The ordinary editor also showed edited pixels at 96 and 192 DPI on the same window in a connected RDP session. [Native GUI inputs and guest records](../../tools/rust-qa/windows-local/cpu-painter.md#local-windows-server-2025-result-at-f997ee8) · [Native RDP and mixed DPI](rw02-windows-display.md#ordinary-x64-editor-on-two-rdp-displays-at-f997ee8).

## Manual x64 handover from the installed .NET desktop

The portable `b559a55` binaries implement a switch from the current user's
retired 3.0.4 MSI or Flatpak installation into one private writable Rust
profile. The original source remains in place. The packaged GNOME desktop
and the Windows Server 2025 x64 guest both used data produced by the shipping
desktop. The first Rust scan recognized its original transfer and a subsequent
new photo uploaded once. Restart retained both mappings and the account clock.
Linux additionally exercised a relative watch path and recovery
after an interrupted directory rename. The negative trials preserved the donor
database, settings and unrelated destination entries. The reinstalled Flatpak
and WPF applications both read the current Rust checkpoint. On Windows, WPF
then uploaded one further original with zero repeats.

This manual cutover requires the previous application to stay uninstalled
while Rust monitors. The original directory and the imported directory must
remain at their recorded locations. Keep the latest checkpoint when returning
to .NET after Rust transfers. Automatic installer migration, abrupt system
loss across every cutover step and the wider release-candidate platform matrix
remain open. [Operator instructions](prototype.md#switch-from-the-installed-net-application) ·
[Native receipts and package hashes](../status.md#installed-profile-switch-on-x64).

### Published Windows service upgrade reference

On local Windows x64 the 3.0.4 MSI removed the original 1.6.3 service and
retained its ProgramData file. The standard desktop account received the
settings and login shortcut when it explicitly invoked WPF's migration
command. With an existing user YAML, WPF preserved its contents and restored
the missing shortcut. This comparison covers a stopped predecessor. The
Rust successor has a separate native upgrade and rollback trial.
[Release MSI tables and standard-account evidence](../status.md#from-the-original-windows-163-service-to-the-published-304-desktop).

The private Rust successor at `4b670043` completed rollback, upgrade
and removal on local Windows x64 after the original service uploaded
over HTTPS. The standard-account editor imported the service settings
beside its unused default, added one photo to the original album, and
reopened its Rust mapping without a repeat. The two server originals were
verified against the server. [Native service handover](../status.md#windows-163-service-import-with-an-untouched-default-profile).

The portable ZIP at the same revision imported the retired service's
settings on a fresh local Windows x64 guest. The standard account retained
its independent default profile and reopened the import twice. One new
original reached Immich and the second launch retained its mapping and
transfer time. On local Windows x64 at `40f2829a`, the same account's
connected RDP session was refused an import while its console editor was
open. After closing that editor, the import and repeat both succeeded and
one original arrived across two worker launches.
[Portable service results](../status.md#windows-163-service-import-with-an-untouched-default-profile).

### Recovery of the imported profile after an acknowledged operation

The `5418da6` Linux worker recovered the acknowledged import and a later
transfer checkpoint across two abrupt stops of an Ubuntu x64 VM. The
registry and the writable destination were on separate ext4 filesystems.
The host kept the import receipt and the selected checkpoint across boots.
The restored database contained both expected asset IDs and the exact
acknowledged account clock. The next scan sent zero uploads. The signed
Flatpak donor and the ordinary GNOME Wayland desktop were also exercised
together on this binary revision. Six targeted directory flush failures
were refused before the same imported directory was successfully reopened.
[Receipts and checksums](../status.md#abrupt-guest-loss-after-the-installed-profile-switch)
· [Linux guest procedure](../../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md).

The Windows Server 2025 x64 guest also recovered after both acknowledged
operations. The ordinary packaged editor reopened the imported profile after
the second stop. Both scans found the old and new photos unchanged and the
peer received no duplicate. The host retained the selected checkpoint across
the stop and verified its sequence, profile ID and both digests. Each of the
four abrupt stops across the two platforms used a cleanly retired donor.
[Windows guest procedure](../../tools/rust-qa/prototype/shipping-handover/windows/README.md#power-loss-after-the-acknowledged-import-and-the-first-rust-transfer).

### Upload accepted before the local mapping

The `7599ce2` ordinary worker recovered a server-accepted upload whose
first response never reached the process. On the local Windows Server 2025
x64 and Ubuntu x64 guests, the host accepted the full original and stopped
QEMU before acknowledging the request. On reboot the imported SQLite state
still matched each stopped .NET donor. The repeated multipart upload received
the same asset ID, the new
mapping and account clock survived a further worker restart, and the peer
saw two bodies for one new asset. The separate real Immich 3.4.2 trial
verified HTTP 201 and HTTP 200, the original and the album on the server
in all three sync modes. It also exercised a reply that omitted the ID
with local deletion enabled. This covers the cut before receipt of the
response. That version wrote the account clock and mapping in separate
transactions.
[Source revisions, native evidence and package hashes](../status.md#recovering-an-upload-accepted-before-its-local-mapping).

After acknowledgement, the packaged `8fb49b5` worker was stopped with its
clock committed and its new mapping still missing on Linux and Windows x64.
The later `d11bd8f` worker commits the successful transfer's mapping and
account time in the same SQLite transaction. Existing-file adoption in a
bidirectional folder compares the local and remote bytes and preserves the
account time. The released .NET worker also retained its previous time
when SQLite refused the upload mapping.
[Comparative results and native package revisions](../status.md#transfer-history-after-an-acknowledged-upload).

### Reading logs from the saved profile

On the local Windows x64 VM at `cb1668f9`, a standard user opened Event
Viewer and read the actual worker's start and stop messages from the installed
Rust source. Native MSI repair restored its deleted message DLL. Installing
the published WPF desktop added its own source in the same log. In both orders,
removing one package preserved the other source and its formatted event.
[Windows installation, repair and removal](../status.md#installed-x64-packages-at-cb1668f9).

On GNOME x64 the packaged worker at `624609e7` wrote its first upload
to the native systemd journal with a Windows log target still present in
YAML. The editor reopened the committed activity after saving a different
setting. Its backup retained the original Windows target. On the local
Windows x64 VM a saved Linux target wrote the first upload to the file
selected by the shipping worker's policy. Save retained the prior YAML
in its backup. When the source was unregistered, the next watcher recorded
its startup in the session log and retained the original mapping.
[Both native desktops and previous-worker comparisons](../status.md#native-log-target-when-opening-a-profile-from-another-platform).

The `11351e8` native GNOME Wayland editor read a timestamped worker entry
from its previous session while the current watcher was running. The saved
YAML and an unsaved URL edit survived the action. GNOME Files subsequently
opened the exact directory resolved from a relative saved file-logging path.
The Windows .NET profile retained `eventLog` in its settings after the
shipping MSI removed the associated event source.
[Native application and file manager observations](../status.md#opening-the-saved-log-destination).

On GNOME at `5586e83`, the released .NET 3.0.4 client wrote its real daily
file before the switch. Two Rust GUI launches and a checkpoint wrote a
separate Rust daily file beside it. The SHA-256 and inode of the .NET
file matched the pre-import values. On return, .NET opened both transfer
mappings from the Rust checkpoint. The same product revision on the local
Windows x64 VM displayed the previous upload after MSI removal. Its two
Explorer windows showed the correct saved relative directories for an
imported and a fresh profile. The WPF daily file retained its NTFS file
ID and digest beside the day's Rust file. All three native editors quit
normally.
[Native package and daily log receipts](../status.md#keeping-the-net-and-rust-daily-logs-in-the-same-folder).

On GNOME and Windows x64 at `a4696af`, Open logs displayed two uploads
and two downloads from the previous desktop session. Each line identified
the corresponding file and Immich asset, including photos with the same
basename. A subsequent upload accepted by Immich but refused by the local
mapping store produced only an error for that file. Both installed .NET
donors retained their daily logs after the switch.
[Native package and reopened activity results](../status.md#individual-uploads-and-downloads-in-the-activity-log).

At `7ae4fb7` the open session log displayed a newly committed transfer
in the original GNOME window and in the local Windows x64 editor. The
displayed file and asset ID agreed with the on-disk entry and SQLite.
On GNOME, closing or hiding the log released the reader while the watcher
continued. Quitting with it open released both. The Linux worker also
showed the first completed upload while its peer held the second upload.
[Native package and open-window checks](../status.md#live-activity-in-the-open-session-log).

### Ordinary desktop launch after an explicit import

The `52b44ec` Linux x64 package reopened the registered .NET 3.0.4
Flatpak profile on GNOME Wayland through foreground launch, background
launch and secondary activation. The running worker held the imported
SQLite file. A missing destination made the generated login command open
its recovery window. Retry after restoration reopened the same profile.
The signed desktop subsequently read both transfer mappings when the
checkpoint was returned to .NET.
On the local Windows Server 2025 x64 VM the same source revision displayed
the original WPF clock and an unchanged photo after an ordinary launch.
Two secondary launches reached one HWND and watcher. Normal launch and the
Windows Startup command both displayed the missing-profile error. Retry
after restoring the destination's import receipt reopened the original state in the same
process. The separate explicit profile and the retired WPF donor retained
their own data.
[Source, package hashes and native receipts](../status.md#opening-the-imported-profile-from-the-normal-desktop-launcher).

### Private Windows x64 MSI

The [first Rust process guard](../status.md#private-windows-x64-process-guard-at-77569b9f)
passed the seven installer stages from 0.2.1932 to 0.2.1948 on the
local x64 NTFS guest. Windows refused the upgrade once with the editor
open and once with the watcher alone. The same worker and two mappings
survived the latter refusal. After the upgrade, repair and removal the
profile retained three mappings and its transfer time. This test covers
the previous control pair. Repeat it with the replacement installer.

The local x64 guest installed the archived 0.1.3 Rust MSI and upgraded it
to 0.1.4 from `170eb55a`. Both repairs restored the worker and native message
DLL. The active watcher survived the refused upgrade and uploaded another
photo. The updated Start menu shortcut launched the new binaries. Three
originals, their mappings and the exact account time survived restart and
removal. The component client, message path and rendered Unicode text were
checked after each installation change, and the final uninstall released
the provider. [Local installer results and hashes](../status.md#private-windows-x64-installer).

The package-bound client at `81b3af89` refused an already active imported
watcher. It then restored eleven installed files on rollback and replaced
all eleven on commit, with the same profile and database across two Rust
starts and the return to WPF. A late user launch during file replacement
remains open because the second-session observer did not become ready.
[Local Windows x64 receipts](../status.md#guarded-upgrade-from-the-installed-windows-x64-wpf-desktop).

The installed Rust 3.0.5 to 3.0.6 update on local Windows x64 retained
the writable WPF import and its two earlier transfers. A hidden watcher
prevented replacement. After a requested rollback and a successful update,
the new runtime uploaded the third original and reopened the same database.
Reinstalled WPF read the three IDs and the exact Rust transfer time, then
uploaded a fourth photo and reopened all four without a repeat transfer.
[Private MSI and native results](../status.md#guarded-upgrade-from-the-installed-windows-x64-wpf-desktop).

The [private Windows MSI lifecycle](../status.md#private-windows-x64-installer)
contributed x64 installer evidence for a separate Rust product family.
The installed binaries, repair, refusal during live monitoring, completed
upgrade and ordinary removal were observed on the local Server 2025 guest.
Its standard-user profile retained three uploads and its account time.

Using the original 3.0.4 MSI and a private successor in the shipping family,
the native Rust client at `23caf4e4` guarded the registered WPF image.
The local guest reopened restored WPF after an intentional rollback, then
completed the upgrade and reopened the installed Rust desktop with one new
transfer in a separate profile. At `e3342ff6` the installed Windows x64
successor imported a writable copy, retained WPF's initial mapping and
protected the donor settings while monitoring the copy. A retained WPF
executable opened defaults and transferred nothing. The reinstalled WPF
desktop reopened the exported pair, retained both transfer IDs and the
exact Rust clock, and uploaded one new original. Its next launch retained
all three IDs. Direct writable adoption of the original donor remains open.
[Windows x64 transaction and receipts](../status.md#guarded-upgrade-from-the-installed-windows-x64-wpf-desktop).

### Installed Rust desktop on GNOME x64

An isolated Ubuntu rebuild of `170eb55a` from the same source kit reproduced
both the tested portable tarball and the GNOME Flatpak byte for byte.
Import into a fresh OSTree repository returned the original commit.
[GNOME sessions and offline packages](../status.md#portable-login-from-a-new-directory-at-170eb55a).

The `6db0f777` Flatpak reopened the same database across an ordinary
application update and kept it after uninstall. The `edf5c22e` host
helper passed both a direct import from signed .NET 3.0.4 and an update
of a profile already imported into `d5d06cb0`. The GNOME login entry
opened each registered profile. After returning to .NET, all four and
five originals respectively retained one upload each.
[GNOME package and login trials](../status.md#installed-gnome-update-and-registered-login-at-6db0f777).

The installed `1311dc8c` to `d5d06cb0` update retained the profile and
the three original asset IDs under stock GNOME. The worker reported the
unavailable shared lock on a Documents portal grant. Granting access to a
single external directory on stock GNOME allowed the photo to upload. A
separate update with the qualified Documents portal transferred all four
originals and retained their IDs at restart. On the private signed origin,
helper `f7b404a9` also updated an existing writable .NET import to this
package. The registered login launched the new editor with the same
profile. The signed .NET desktop reopened its five transfers, added a
sixth original and restarted without another upload.
[Native results](../status.md#installed-gnome-update-at-d5d06cb0).

The direct first switch from signed .NET 3.0.4 to `d5d06cb0` passed
with helper `27b98e9c`. After interruption between package installation
and profile confirmation, the helper verified the historical signature
for the originally selected build. Login resumed the imported profile
and the returning .NET desktop read its three mappings before the fourth
photo. All four originals arrived once.
[Installed profile switch and recovery](../status.md#installed-gnome-update-at-d5d06cb0).

Updating the installed editor from `1311dc8c` to `1e88621d` retained its
configuration, database identity and all committed transfers through
restart and uninstall. The GNOME stock portal reported the external file
lock refusal. A separate local update with the qualified Documents portal
transferred that additional original and reopened all four asset IDs.
[Package and native GNOME observations](../status.md#installed-gnome-update-at-1e88621d).

The private `a99869d` Flatpak update started the ordinary Rust editor and
worker using the shipping application ID. Its Wayland window reported the
ID of the exported desktop entry to GNOME. The installed app resumed the
previous Rust profile, activated one editor on a second launch and retained
the Immich mappings through restart and uninstall. This Rust-to-Rust update
contributes local x64 evidence to PAR-08 and PAR-09.
At `4a6d0d91` the installed GNOME dialog showed the retained signed .NET
profile and the portable import procedure in English and German. After an
ordinary uninstall the portable worker imported the donor. Two GNOME launches
and the return to the signed application retained the existing transfer rows.
At `234ea978` the host-side Rust updater guarded the original per-user deployment
through a private Flatpak transaction. Repeating the command verified the installed
successor. The signed 3.0.4 origin separately refused the unsigned candidate
and reopened its original transfer history. At `210c03bb` the updater
accepted the exact Rust commit from a separately signed private user origin.
Eight refusal cases, a repeat update, two concurrent old launches and a
return to the original .NET database passed on GNOME x64. At `a75c82dc`
the installed successor on a private signed origin imported a writable copy
of the 3.0.4 profile, uploaded the next photo and reopened both transfer
records in a second Flatpak session. The host helper at `418e5113` held
the donor apart from the active Rust copy. A second signed 3.0.4 desktop
could not save over the parked configuration. The public shipping signature
and direct writable adoption of the original donor remain open. On the
return to 3.0.4, the signed desktop opened the exported pair with both
asset IDs and the Rust account time, uploaded a third photo and reopened
all three rows. The HTTP peer counted one upload per photo.
At `f0659bae` the next installed Rust package reopened the same imported
profile after interruption of the host helper between the Flatpak commit
and writer authorization. The old Rust installation refused another scan.
The new version uploaded C, and signed .NET reopened A/B/C with the exact
Rust transfer time before adding D. All four originals arrived once.
[Install, update and sandbox observations](../status.md#install-the-rust-desktop-as-a-gnome-flatpak).

### Login startup after moving a portable update

The local Windows Server 2025 x64 guest passed the `589014bd` to `170eb55a`
portable update on a real standard-user sign-in. Explorer started the editor
and its worker from the new directory with the same profile. The five
existing mappings survived, the next upload added one, and disabled startup
stayed off. [Native Windows and GNOME evidence](../status.md#portable-login-from-a-new-directory-at-170eb55a).

On GNOME Shell 51.1, the update from `589014bd` to `170eb55a` reopened
the same profile at session startup and read a gzip-compressed Immich
album list and search result. It downloaded the original published while
the desktop was closed and uploaded the new local photo once. After removal
of the old program directory, a registered .NET import retained its original
token and all four mappings. An explicit profile containing shell characters
also reopened through GIO and the systemd user unit. Both launches used the
same database. With the old watcher in the tray and an imported profile,
only a foreground launch for that profile redirected the entry. GNOME
Session started the new editor in a directory with literal shell characters
and the worker added one mapping to the original four.
[Native update results](../status.md#portable-login-from-a-new-directory-at-170eb55a).

The portable update from `6db0f777` to `589014bd` passed on both x64
desktops. At Windows sign-in, Explorer launched the updated editor and
worker with the same profile. Immich received the sixth photo once.
GNOME Session started the relocated editor after the old program
directory had been removed, preserving the registered .NET import and
its four mappings before the next upload. A separate launch with the
old editor running kept disabled startup off on each platform.
[Packages and native login results](../status.md#portable-login-from-a-new-directory-at-589014bd).

The portable update from `40f2829a` to `6db0f777` passed on both x64
desktops. At Windows sign-in, Explorer started the relocated editor. That
editor's worker reopened the selected profile, retained its five asset
IDs and uploaded one new original. Both processes were identified before
and after that upload. In a private GNOME Wayland session the session
manager launched the updated editor using the saved entry. The database
retained its identity and the next photo arrived exactly once. A registered
.NET import also kept its four mappings and added a fifth at login.
Disabled startup stayed off on both systems.
[Native desktop results](../status.md#portable-login-from-a-new-directory-at-6db0f777).

After updating `b37c2c1d` to `40f2829a`, a real Windows sign-in started
the new editor and worker with the old profile and all five mappings. One
new original arrived once. GNOME started the new copy through GIO and the
generated systemd user unit with the same database. A registered .NET
profile retained its selection and transfer history. Both platforms also
kept a disabled login entry off.
[Native desktop results](../status.md#portable-login-from-a-new-directory-at-40f2829a).

The update from `233e8242` to `b37c2c1d` passed on both x64 desktops.
Windows Explorer started the relocated editor after sign-out and sign-in.
The worker kept all five mappings and added one upload. GNOME started the
new editor and worker through both GIO and the generated systemd user unit
after removal of the old program directory. A registered .NET import kept
its profile token and history. Disabled login startup stayed off on both
platforms. [Packages and sign-in results](../status.md#portable-login-from-a-new-directory-at-b37c2c1d).

The portable update from `d5d06cb0` to `233e8242` passed on both x64
desktops. Explorer started the relocated Windows editor at the next login.
Its worker kept the five previous IDs and uploaded one new original.
GNOME started the updated editor and worker through GIO and the generated
systemd service with the original database. The default profile and a
registered .NET import also reopened successfully. Both platforms kept
disabled startup off.
[Packages and native sign-in results](../status.md#portable-login-from-a-new-directory-at-233e8242).

The update from `1869f8e1` to `d5d06cb0` passed on both x64 platforms.
On the local Windows VM the second Explorer session launched the relocated
editor. Its worker reopened the original five mappings. The guest mapped
a sixth file and the server confirmed its original bytes and exactly one
additional upload in the existing album. GNOME reopened the default profile,
an explicit profile and a registered .NET import from the new folder, including the
original transfer history. Both platforms preserved disabled startup.
[Native package hashes and sign-in results](../status.md#portable-login-from-a-new-directory-at-d5d06cb0).

On GNOME x64 the later update from `2c104c74` to `3b70decd` reopened
an explicit profile and a registered .NET import after the old program
directory was removed. The two profiles retained their database identities,
and the imported profile retained its selection and all three inherited
asset IDs. Each new photo was uploaded once.
[GNOME package and native results](../status.md#gnome-login-after-moving-the-3b70decd-portable-update).

The update from `6dc70469` to `1869f8e1` passed on both x64 platforms.
On the local Windows VM, Explorer started the editor from the new folder
after a real sign-out and sign-in. Its worker reopened the original profile
with all five asset IDs. On GNOME the default, explicit and registered
imported profiles each reopened after removing the old program directory.
Both platforms kept disabled startup off and preserved transfer history.
[Package hashes and native observations](../status.md#portable-login-from-a-new-directory-at-1869f8e1).

The portable update from `661a100e` to `6dc70469` passed on both x64
desktops. After a real sign-out and sign-in on the local Windows VM, Explorer
started the updated editor and its worker reopened the original profile with
five asset IDs. On GNOME, GIO and the generated systemd user service started
the updated editor from its new directory after removal of the old copy.
The registered .NET import retained its original selection in a separate
GNOME trial. Both systems kept disabled startup off.
[Native package and profile evidence](../status.md#portable-login-from-a-new-directory-at-6dc70469).

The `624609e7` to `661a100e` portable update passed on GNOME x64 and the
local Windows x64 VM. With startup off, opening the update preserved both
the disabled setting and the existing watcher. With startup enabled, the
next launch used the new editor and worker with the original profile.
Windows verified the parent Explorer after a real sign-in and retained
five asset IDs. GNOME verified both native launch paths and reopened the
registered .NET import in a separate trial.
[Package hashes and native observations](../status.md#portable-login-from-a-new-directory-at-661a100e).

The portable update from `1e88621d` to `624609e7` passed on both x64
desktops. The local Windows VM signed the standard user out and back in.
Explorer started the relocated editor with the original profile argument,
five asset IDs and the same last transfer time. GNOME reopened the original
database through both GIO and the generated systemd user service. It also
reopened a registered .NET import with the original selection token.
Both platforms preserved disabled login startup.
[Native package results](../status.md#portable-login-from-a-new-directory-at-624609e7).

For the installed GNOME Flatpak, two simultaneously open profiles exercised
the portal entry after the `f0659bae` to `1311dc8c` update. GIO launched
the selected profile twice with its original database. Its photo reached
private Immich once. A stale toggle in the other window preserved the
selected login entry. [GNOME package evidence](../status.md#install-the-rust-desktop-as-a-gnome-flatpak).

On GNOME x64 the installed portal also reopened the registered .NET import
after a direct update and after an interrupted update through a third
release. The signed .NET desktop subsequently read all four saved asset
IDs and the exact Rust account time. The private peer observed five
distinct uploads in each round trip.

The `585aef44` portable archives passed with the old profile on both x64
systems. Explorer launched the updated Windows editor after a real sign-out
and sign-in. In a private GNOME session, GIO and the generated systemd user
service each launched the updated pair after the old program directory was
removed. The existing database and mappings survived, and every original
transferred once. [Package checksums and native trials](../status.md#login-startup-after-moving-a-portable-update).

At `e3342ff6` a new Windows Explorer session launched the relocated
editor and worker with the old profile, all five asset IDs and the
previous account time. GNOME reopened the default, explicit and registered
.NET profiles. The explicit profile retained its database after both GIO
and the generated systemd user service delivered a fresh background start.
The portable packages, Job Notebook and the private transfer counts were
verified on both x64 platforms. [Archives and results](../status.md#login-startup-after-moving-a-portable-update).

The `8c1996c2` portable editor also reopened an explicit GNOME profile
with a literal backslash, dollar sign and backtick after the old program
folder was removed. GDesktopAppInfo and the generated systemd user service
each started the new editor and worker with the original database. Private
Immich received the two new photos in the background. In a separate run GIO
passed the original .NET import token through the new login command.
The same revision passed a real sign-out and sign-in on the local Windows
Server 2025 x64 desktop. Explorer started the updated editor and the worker
retained all five asset IDs. [Native update trials](../status.md#login-startup-after-moving-a-portable-update).

At `1e88621d`, the GNOME and local Windows x64 editors preserved disabled
login startup when the new copy was opened. With startup enabled, Windows
Explorer launched the relocated editor after a real sign-out and sign-in.
The original profile retained its five asset IDs and transfer clock. GNOME
reopened an explicit profile through GIO and the generated systemd service.
A registered import kept the same selection token. The first hidden upload
ran from the new folder on both systems.
[Archives and native results](../status.md#portable-login-and-realtime-album-history-at-1e88621d).

The `9b4e8e5d` portable update passed on both x64 platforms. On Windows,
a new Explorer session launched the relocated editor with the previous
profile and retained all five asset IDs and the account clock. On GNOME,
GIO reopened the registered .NET import and its selection token. The
generated systemd user service also reopened an explicit profile and
uploaded a new original in the background. [Package checksums and observations](../status.md#portable-update-and-imported-language-at-9b4e8e5d).

At `d97ff1e` the local Windows x64 guest signed in from the updated folder
`Portable Größe 50%=Fotos` and retained the five mappings and their account
time. The GNOME archive reopened the default, explicit and registered .NET
profiles. GDesktopAppInfo and the generated systemd service each launched
the new Linux editor from a quoted path containing a percent sign. The
worker used the original database and uploaded one new photo per start.
That GNOME build reported a visible refusal for a backslash, dollar sign or backtick
in a program or profile path and preserves the previous login entry.
The native receipts are in `d97ff1e/checks/portable-update-x64.json`.

The `bcd0876` editor updated an existing GNOME autostart entry and Windows
Startup shortcut from the `5fae0a1` package. Opening the new copy while
the old watcher was running kept the original profile. Both x64 desktops
subsequently started the editor and worker from the new folder. A missing
old executable was also covered. GNOME used the XDG entry in a private
Wayland session and retained the .NET selection token for an imported
profile. The local Windows guest completed a new interactive sign-in with
the same account and all five original mappings.
[Native package results](../status.md#login-startup-after-moving-a-portable-update).

### First import from the packaged desktop

The `f283d0e` desktop offers to copy the retained .NET profile on foreground
launch. On Windows Server 2025 x64 a confirmed import reopened the original
WPF clock and mapping and uploaded one new photo. The next launch recognized
both photos. The separate installed-MSI case refused the import and allowed
the user to continue with a separate profile. On NTFS, an actual pre-digest
receipt from `52b44ec` admitted an intact unpublished copy. A different
valid SQLite database and a WAL-only edit were both refused.
On GNOME Shell 51.1 Wayland, an independent run started with the signed
3.0.4 Flatpak and confirmed the visible offer in the Rust desktop. It reopened
the .NET account clock and mapping and uploaded one new original. The next
ordinary launch reported two unchanged files. Both donor files retained
their contents. A separate GNOME run resumed both generations of interrupted
import and reopened the Rust checkpoint in the signed .NET desktop.
[Operator steps](prototype.md#switch-from-the-installed-net-application) ·
[Package hashes and native results](../status.md#first-net-import-through-the-desktop).

### Returning to Rust with further transfers from .NET

The `cbf4e11` desktop offers a fresh destination when the installed profile
has changed after its first handover. The confirmation shows the .NET
directory, the former Rust copy and the new destination. The importer
holds the registry and preceding writer locks while retiring that copy.
The history begins at `installed-profile-v1.json`. Each subsequent receipt
names the previous selection and is published under its digest. The former
writer checks its durable reservation before and after taking its lock.

On GNOME x64 the signed 3.0.4 Flatpak wrote a third mapping after a return
from Rust. The next Rust import recognized three originals, uploaded a fourth
and reopened all four. Earlier profile files retained their contents and
identities. The local Windows x64 WPF handover also reopened its three
original asset IDs and account clock, retained the earlier profile and
recognized four unchanged files after the next upload and restart.
The packaged Linux worker recovered the same directory after three
injected flush failures. A separate review verified the corrected
registry and parent-directory checks.
[Prototype results](../status.md#import-again-after-newer-net-transfers) ·
[Operator procedure](prototype.md#switch-back-to-rust-after-further-net-transfers).

## Baseline and provenance

The retained ordinary x64 editor at `4176ed7` passed all eleven WPF limits on
the local Server 2025 guest. The detached reader replayed all six trials from
the two native compiler archives and original guest ZIP. Each Rust idle trial
kept one HWND and one WARP device. All 726 bounded reopens during verified
file activity included a complete GDI mesh transfer. [Native measurements and inputs](../../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-4176ed7).

Its five native test executables passed 35 tests. With that same ordinary
GUI and worker, the visible editor recovered the draft and focus after
destruction of its WARP device. The original HWND also rendered both edits
at 96 and 192 DPI on two displays in one active RDP session. On Windows
ARM64 both display qualifications remain open. [Local tests and GUI controls](../../tools/rust-qa/windows-local/cpu-painter.md#retained-ordinary-editor-at-4176ed7) ·
[Native recovery](rw02-windows-window.md#device-recovery-in-the-ordinary-x64-editor-at-4176ed7) ·
[RDP and mixed DPI](rw02-windows-display.md#retained-ordinary-x64-editor-on-two-rdp-displays-at-4176ed7).

The complete local WPF comparison for the ordinary `f997ee8` x64 editor measured
all eleven metrics. Seven passed. Visible memory, idle close, idle reopen and
scan reopen exceeded the WPF limits. Each Rust run recreated its window and
device during the idle cycles and completed both 100,000-file passes with the
original worker. [Original WPF and Rust observations](../../tools/rust-qa/windows-local/performance.md#complete-repeat-with-the-file-observer).

- Starting rewrite revision: `009246552cb4c0091196bab9a58cd64d44e5b629`, clean tree.
- Shipping/reference revision: `19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc`, product 3.0.4.
- Local and live GitHub `main` both inspected at that reference on 2026-11-14.
- SDK contract: .NET 10.0.401, unchanged `global.json`; exact executable availability
  and test executions must be recorded separately.
- Keep synthetic fixture inputs and generator sources in Git; put binary databases,
  test results, screenshots, packages and resource measurements in ignored
  `artifacts/rust/` or Actions artifacts with source revision and hashes.
- Refresh this corpus for any later shipping fix before candidate cutover.

## Work-package gates

The [RW-01 feature/lifecycle mapping](rw01-parity.md),
[storage contract](rw01-storage-contract.md),
[behavior contract](rw01-behavior-contract.md) and
[security mapping](rw01-security-contract.md) own individual reference cases.

| Package | State | Required evidence / next dependency |
| --- | --- | --- |
| RW-01 | Accepted 2026-11-20 | [Four native reference runs and reviewed corpora](rw01-native-reference.md), plus the feature, security and lifecycle cases above |
| RW-02 | In progress | [Four native filesystem, lifecycle-policy and scalar runs](rw02-filesystem.md#four-native-hosts), [legacy codecs](rw02-legacy.md), [storage and WAL](rw02-storage-inputs.md), [fault recovery](rw02-storage-faults.md), [combined graph and offline relink](rw02-combined-profile.md), [native Windows](rw02-windows-window.md#windows-results-at-ead9fb3), [native Ubuntu](rw02-native-gui.md#ubuntu-native-results-at-ead9fb3) and [realtime transport](rw02-realtime-transport.md). The [Documents grant trials](rw02-portal-noble.md#native-ubuntu-grant-replay-at-e796d30) completed all 110 operations per architecture. The [installed Ubuntu x64 comparison](rw02-portal-noble.md#installed-patch-and-rollback-on-the-same-native-guest) passed upgrade, contention and rollback. The [stack decision](rw02-stack-decision.md) records the remaining native requirements. |
| RW-03 | In progress | The [product adapter](#rw-03-album-ownership-and-repair-records) reads all four v1 tables and exchanges album writes with C# on four native targets. [Repair transaction trials](#rw-03-timestamp-repair-transactions) exercise the pending journal and original mapping. The [pinned WAL backup](#rw-03-product-wal-backup) preserves both committed generations, and the [initializer](#rw-03-initialization-of-existing-databases) holds its SQLite writer reservation across the [legacy backup](#rw-03-backup-before-initializing-an-older-profile), schema changes and one-time history backfill. The [bounded database worker](#rw-03-recording-successful-transfers) records completion times and [expires tombstones](#rw-03-expiration-of-stored-tombstones) on all four targets. The product [inserts and updates mappings](#rw-03-ordinary-file-mapping-writes) and [reads a source or a single file](#rw-03-source-and-file-mapping-reads). Its [application storage session](#rw-03-storage-startup-on-the-initialized-sqlite-connection) starts the worker on the connection that initialized the admitted profile. The [settings session](#holding-the-profile-through-an-application-check) retains the original configuration through a connection check and can publish an approved change on [private Linux](#applying-checked-settings-on-a-private-linux-profile) and [private Windows](#applying-checked-settings-on-a-private-windows-profile) profiles. The [paired recovery API](#rw-03-paired-configuration-and-database-recovery) restores an original configuration and database into a fresh private profile. The [ordinary x64 worker](#paired-recovery-after-ordinary-x64-transfers) exports settings and state after real transfers on a private profile. [Installed 3.0.4 desktops resumed the latest export](#installed-net-desktop-resumes-a-current-rust-checkpoint-on-x64) on both x64 targets. Existing-profile admission, rollback after intervening changes, independent safe-fs review and remaining native results are open. |
| RW-04 | In progress | [Worker comparisons](#linux-worker-recovery-at-239ac522) and [HTTP replay](#linux-import-and-profile-checks-at-239ac522). Requires RW-03 acceptance and the remaining upload mode, ordering, retry and recovery comparisons. |
| RW-05 | In progress | [Writable returns](#linux-writable-handovers-at-239ac522) and [Windows recovery](#windows-recovery-at-239ac522). Requires RW-04 acceptance and complete inventory, deletion and realtime comparisons. |
| RW-06 | In progress | The [second consumer](#desktop-reuse-at-239ac522) passed. Two [Windows limits](#windows-performance-at-239ac522) failed. Requires RW-05 acceptance and final desktop review. |
| RW-07 | In progress | [Packages and reconstruction](#package-checks-at-239ac522) are available. Requires RW-05 and RW-06 acceptance, installed migration, license and independent final reviews. |

The table tracks formal release-candidate gates. The portable x64 prototype
already exercises uploads, bidirectional sync and both desktop interfaces
while their full stage evaluations are pending. RW-08 is outside this goal.

### Inspecting and protecting an installed profile from the portable worker

The explicit `inspect-legacy DIRECTORY` command opens the selected
configuration for reading and reports the occupied SQLite names. On Linux
x64 the `16f8c53` package preserved a concurrent WAL writer's files, and
the signed 3.0.4 Flatpak read both mappings after the controlled two-way
handover. In the startup regression, normal profile creation refused both a
casefold alias and the original location of a subtree mounted below an
installed data directory. A neighboring private profile opened on the same
filesystem. A read-only inspection grants no writer admission.
[Package results](../status.md#portable-profile-protection-at-16f8c53) ·
[Command and output](prototype.md#inspect-a-net-test-profile).

### Starting the Windows portable package before the runtime is installed

The `5fae0a1` Windows archive includes a native Rust starter alongside the
editor and worker. The starter's compiled image imports twelve functions
from `kernel32.dll`, `shell32.dll` and `user32.dll`. The two product
programs continue to use the x64 Microsoft Visual C++ v14 runtime.
The native fresh-guest trial showed the German dialog with the runtime
absent, verified Cancel and the Microsoft URL passed to the default
browser, and opened the ordinary desktop after separate installation.
Windows and GNOME each retained their uploads and downloads after restart.
[Portable startup and native observations](../status.md#starting-the-windows-portable-package-on-a-fresh-desktop).

### Restarting an interrupted first launch on x64

The portable packages at `232be0d` record which files the worker created
before publishing a fresh profile. After an interrupted initialization,
the next launch can finish the same directory if the files and their
recorded identities still match. An unrelated lock, a replaced file or
an established profile with a missing marker leaves the directory intact.
A filesystem without durable file identities can complete a fresh profile
in one run. If that run is interrupted, the editor asks for an empty
directory. The existing .NET import uses its own handover procedure.

On GNOME x64 the worker completed an 8,192-byte SQLite prefix. The
desktop reopened an interrupted profile, uploaded one original to Immich
3.4.2 and retained its mapping after restart. A separate library mirror
uploaded two originals and downloaded two. Reopening kept all four
identities and sent no further transfers. The switch from the signed
3.0.4 Flatpak preserved its donor mapping and the returning .NET desktop
read the first Rust transfer.

On local Windows Server 2025 x64, NTFS returned error 112 with 24 KiB
free. After space was freed, the desktop completed the same database
file. A second launch retained its identity, and a subsequent upload
survived restart without repetition. The standard account opened its
default profile twice with the same protected marker. Switching from
installed WPF 3.0.4 to Rust and back preserved the original mapping,
the new Rust transfer and the account time. A second local guest
exercised the three folder modes against Immich 3.4.2. The server and
desktop agreed on the three uploads and two downloads. The next editor
queried the inventory twice and repeated zero transfers.
[Native package results](../status.md#restart-after-interrupted-first-profile-creation) ·
[GNOME first-start trial](../../tools/rust-qa/prototype/README.md#restart-an-interrupted-first-launch-on-gnome).

### Upload dispatch at the configured batch size or interval

The continuous x64 watcher at `86e5544` counts ready originals that need
an upload. A full batch can start early. An undersized batch is sent when
the configured interval expires. A manual scan can send a single file
immediately after its stability check. On Linux x64 a 16-second interval
and a three-file batch produced a first upload after 15.97 seconds, a full
batch after 0.77 seconds and the next single upload 16.01 seconds after
the full batch. On the local Windows x64 desktop a full batch took
1.12 seconds and the next partial batch waited 16.05 seconds. The signed
Linux worker and installed WPF application reproduced the same dispatch
order. Both Rust editors reopened five unchanged mappings.
The [native timing results](../status.md#upload-batch-interval-and-size)
record the HTTP arrivals, cold restart and manual scan.

### Remote album polling on a long local batch interval

The worker at `660cb1d` queried the test album at startup. When the peer
refused its Socket.IO routes and added a photo after that query, the photo
stayed on the server for the next 14 seconds of the 120-second local
batch interval. A real filesystem wakeup then delivered the same original.

At `14ffc19` the worker schedules album-only pulls every ten seconds while
idle. A full scan still inventories local files and acknowledges the native
watch generations it observed. An album-only pass retains the local deadline,
pending count and unchecked local failure count. It records errors encountered
during that pass. Native filesystem events can also request a full scan.
The [timing fixture](../../tools/rust-qa/prototype/remote_poll.py) places
the synthetic inbox and mirror outside the range of native watch registrations
to measure each timer independently.

On the packaged Linux worker, two profiles followed one new PNG on an
isolated Immich 3.4.2 instance. Its realtime-capable key received the photo
1.463 seconds after the uploader started. The profile with ten scoped permissions
recorded a refused realtime connection and received identical bytes 10.861
seconds after its first inventory. The signed .NET 3.0.4 test Flatpak also
downloaded an original with a refused socket and a 120-second batch interval.
In a second trial its successful album inventories were 10.060 seconds apart.
A new file in a separate upload folder remained queued during the album pull.
The released worker sent its exact bytes on normal Quit. The Rust prototype
can also wake a full scan on a native local event, and it preserves observed
pending uploads across a normal Stop.
[Real-server comparison](../../tools/rust-qa/prototype/immich_server.py) ·
[Shipping observer](../../tools/rust-qa/prototype/shipping-handover/album_poll.py).

The packaged GNOME editor at `1e88621d` logged a warning when private
Immich 3.4.2 ended the scoped key's subscription after initially accepting
the connection. Its next poll downloaded the original after 10.347 seconds.
The two realtime-capable runs logged the connection at Information and
received their respective originals in under 0.21 seconds. The Debug run
also logged the change event. A subsequent launch reopened the three
asset IDs and the six observed session-log lines.
[Native package results](../status.md#portable-login-and-realtime-album-history-at-1e88621d).

On the local Windows Server 2025 x64 VM, the same native worker at
`14ffc19` received its first polled original after 10.088 seconds. Across
two album polls in a 28-second batch it uploaded the pending local photo
at 28.804 seconds. A previously rejected local upload remained visible and
produced one log entry. The subsequent corrected upload succeeded.

### Keeping a late uploadNew arrival across an orderly Stop

At `14ffc19`, the portable test package could stop after a new local file
arrived but before the next scheduled inventory. With 16 native watches,
the file in the 17th source then became part of the next startup baseline.
The peer received zero uploads for it after either a Stop command or EOF.

At `286048c`, the worker observes its filtered `uploadNew` folders once
more under the existing writer lease. It records pending file identities
before reporting a successful Stop. The next process checks the root,
file identity and change stamp before admitting the upload. A missing
source reports a Stop error after pending work from other sources is saved.
Files first added after Stop, offline replacements and offline edits stay
out of the upload queue.

On GNOME Wayland, a new file in the 17th folder produced no media request
before the user stopped the worker. After two starts, the peer had one copy
of the file and SQLite contained its single mapping. The Ubuntu-built
worker repeated the trial using both ways to stop the process and checked
an unavailable source alongside a healthy source. On Windows Server 2025
x64 with NTFS, Stop returned in 0.120 seconds and EOF in 0.066 seconds.
The peer received one original after each restart and no duplicates.
An abrupt process exit
can bypass the final inventory. A directory can also receive a new file
after its final observation.
[Worker stop and restart trial](../../tools/rust-qa/prototype/upload_new_final_inventory.py) ·
[Ordinary desktop control](../../tools/rust-qa/prototype/gnome_final_inventory.py).

### Showing the saved API key in the x64 prototype editor

The `8ebadc8` Windows and GNOME editors could reveal a newly entered key.
After restart they could not reveal the key already saved in a profile.
On both x64 desktops at `c0ad020`, **Show API key** revealed the expected
saved value. **Copy saved API key** placed that value on the test clipboard.
An external edit to the saved settings required an explicit reload before
the new value could be shown. Normal worker reports and activity logs
omitted the tested keys. The GNOME Flatpak and Windows WPF 3.0.4 donor
profiles retained their mapping history and transfer clocks. The Windows
original kept its NTFS identity and neither Rust launch sent it again.
[Packages, imported profiles and native results](../status.md#show-the-saved-api-key-after-reopening-or-importing-a-profile).

### Manual scans from the x64 prototype editor

The GNOME and local Windows x64 desktops at `8ebadc8` refused a scan after
a separate worker saved different settings. The editors kept the displayed
folder until explicit reload. The first subsequent manual scan uploaded only
the new folder's original. On restart both desktops retained its asset ID and
transfer clock. On GNOME the destination server was also changed and neither
server received a connection from the refused scan. The Windows test used
the real Immich 3.4.2 API. [Packages, controls and native receipts](../status.md#manual-scan-after-a-change-to-the-saved-settings).

### Permission results in the x64 prototype editor

At `e9113400` the local deletion option requires `asset.read` and
`asset.download` for both upload modes. This extends the .NET check to cover
the Rust worker's verification of active server originals. The isolated
Immich 3.4.2 comparison confirmed that each right is necessary. For an
unnamed upload folder, these two permissions and `asset.upload` sufficed.
On GNOME, changing just the cleanup option turned the same permission
denial into a blocking error. The saved watcher, photo and transfer history
survived. The [package comparisons](../status.md#permission-checks-before-local-deletion)
record the GNOME, previous-worker and offline-save results separately.

The package at `9c115b9` continued to display a successful upload permission
after a key edit on both GNOME and the local Windows x64 desktop. A GNOME
trial also observed all ten previous successful rows after changes to the
server, HTTP policy, first album and first sync folder.

On GNOME Wayland at `660cb1d`, a private peer held the last request while
the user edited the draft. Neither the delayed saved-check success nor the
late draft-check denial appeared against the edited settings. A completed
denial cleared after a key edit. Changing recursion or switching tabs kept
the current rows. The worker PID and saved YAML stayed the same until the
user explicitly stopped monitoring. Save and Apply locked the fields both
while monitoring and while paused. A worker check with an older saved
revision opened zero TCP connections. The current revision reached the peer
and returned all ten rows.

On the local Windows Server 2025 x64 desktop, the ordinary editor opened
the successful permission report, then removed its upload row when the key
changed. During a separate check the observer held the actual child process
and edited the key before releasing the private peer. The previous request
finished, the new draft still showed its unchecked state, and a fresh check
at the peer rejected the new key. The original watcher and YAML survived.
[GNOME observation](../../tools/rust-qa/prototype/gnome_permissions.py) ·
[Windows observation](../../tools/rust-qa/prototype/windows_live_apply.ps1) ·
[Saved-revision cases](../../tools/rust-qa/prototype/settings_races.py) ·
[Packages and native receipts](../status.md#local-windows-x64-and-gnome-x64-prototype).

At `32bf9ce` both x64 editors explained a refusal of `album.update`.
The optional case allowed saving an upload-only folder without an album.
The named bidirectional case kept the previous watcher and saved revision.
Both editors reopened the saved upload configuration and discarded an
outdated result after the folder mode changed. On GNOME the package also
uploaded one original with the limited key. A separate GNOME run accepted
the precheck and rejected the key during final Apply. The visible report
showed the final refusal and the resumed watcher used the previous settings.
[Controls, packages and native receipts](../status.md#optional-and-required-permissions-in-the-connection-editor).

The signed .NET connection checker still contacted Immich after the watched
folder was disconnected. At `b6435a0` the saved Rust check stopped on the
local path. The next packaged Linux worker reproduced .NET's twelve requests
for an accepted key and two for a revoked key. The GNOME editor also showed a
denied optional permission with the folder absent. Reattaching the folder
delivered one photo using the same watcher and saved settings.
On the local Windows x64 desktop the saved source disappeared when the
standard user disconnected its private drive letter. The connection
button distinguished the two keys while that path was unavailable. The
reopened profile retained the uploaded file's NTFS identity and transfer
clock and sent zero repeat uploads.
[Disconnected-folder comparison](../status.md#check-the-saved-immich-connection-with-a-disconnected-folder).

### Same-folder renames in a 257-photo x64 prototype

The earlier packaged worker at `245af6b` downloaded 257 distinct originals.
Renaming one of its 256 held photos retained the original row. Renaming
the last arrival instead uploaded the bytes again and reassigned the album.
The peer deduplicated the bytes, but the original and new names occupied
rows 257 and 258 for the same asset. Two independent Linux trials observed
that result through a normal Stop.

At `9c115b9` the ordinary Linux worker retained row 257 and the original
asset ID on tmpfs and Btrfs. It read back the one active remote original.
The peer saw zero media or album writes during the rename. Both controls
showed 256 open photos. A same-length incorrect remote body retained the
old row and the local file. The subsequent correct response allowed the
move. A separate local copy with identical bytes and dates kept a distinct
file identity and did not take the original row. The extra observation
permits a local mapping change and grants no deletion authority.

On the local Server 2025 x64 guest, a standard account repeated the same
257-file trial on NTFS. The extended notification identified both names
directly in the watched root. Matching parent and file references, the
single active original and its contents allowed the original row to move.
One wrong remote body retained the old row, and a byte-identical copy
received its own row. The source account and original album stayed intact.
The guest ran with 2048 MiB. In both desktop packages, missed observations,
unsupported filesystems and conflicting ownership limit move propagation.
[Native trial](../../tools/rust-qa/prototype/large_folder_moves.py) ·
[Desktop packages and target-specific results](../status.md#local-windows-x64-and-gnome-x64-prototype).

### Recoverable local deletion in a 257-photo sync album

The x64 package sources at `1260a87` observe removal of the last name of a
mapped photo within the existing session memory budget. Before sending the
soft-trash request, the worker verifies the local directory, complete album
inventory and exclusive asset ID. The Linux native trials distinguish a
last unlink from a move outside, a surviving hard link, an independently
restored copy and a changed original with matching size and timestamps.
An observed reoccupation of the deleted name invalidates the old proof
through subsequent inventory and retry.

On local NTFS both a cancellable disposition and an ordinary unlink can
report zero accessible names. The standard-account experiment cancelled
the first disposition and read the same file after moving it. The
worker requires a detached volume-relative NTFS name on the open original
and rechecks the accessible and total link counts on that handle. The
conservative refusal releases the pin so Windows can finish a traditional
delete-on-close. The source review also checked restoration of the
original synchronized row after a failed final filesystem check.

At `1260a87` Windows could first acquire the 257th photo on an inventory
after its download. The original staging handle excluded the worker's own
data reader. The revised handoff at `8db87c0` keeps that handle through
the database commit, pins the file identity independently, then reopens
the same single-link object with shared read access. An unsuccessful handoff
reserves the original mapping within the session's existing index budget.
A later scan of the same mapping cannot grant the detected replacement
permission to remove the original asset. The native immediate-move
case checks for the worker's actual file handle at the first successful
download report and again before moving the file outside.
[Large-album and Windows controls](../../tools/rust-qa/prototype/large_folder_deletion.py) ·
[Packages and platform results](../status.md#local-removal-in-an-album-with-more-than-256-photos).

### Remote membership removal in a 257-photo sync album

The `5c2d535` worker binds the active asset and its named album to the
observed local file and its parent. A change to the selected album ID
invalidates earlier membership evidence for that source. Files beyond
the first 256 use the existing bounded observation index. Recovery opens
the original single-link file, verifies the complete album inventory and
compares its bytes with the server original. The final membership read
and filesystem checks run while the worker still holds that file.

With the Linux x64 package and private Immich 3.4.2, removing the memberships for
SQLite rows 1 and 257 retained both original local objects under their
original filenames in recovery. All 257 server originals remained active
and members of a second album. In a separate GNOME Wayland trial, the
restarted watcher read three fresh second pages and reported 256 unchanged,
zero pending and zero failed after the 257th membership was removed.
The .NET 10.0.12 reader also reopened a restored checkpoint after that removal.
On the local Windows x64 VM the original NTFS file moved to recovery.
An independent file matching its bytes, size and timestamp retained its
own name. The editor started a new worker that read three fresh second
pages and reported zero failures. Neither desktop issued a server mutation
for the removal of an album membership.
[Native package results](../status.md#removing-the-257th-photo-from-an-immich-album) ·
[Reproduce the trials](../../tools/rust-qa/prototype/README.md#removing-a-photo-from-a-large-immich-album).

At `5ec834d` the prototype also records a confirmed membership for the next
worker. The GNOME editor recovered former members previously downloaded or
uploaded while preserving the original in its other album. The local
Windows editor recovered the same NTFS object and reported zero failures.
Both workers also recovered file 257. A separate ext4 remount preserved
the recovered file identity. At this revision, a process exit between
the SQLite mark and the move could add the photo back to the album.
[Original x64 results](../status.md#album-changes-while-the-application-is-closed).

At `7de7cdf`, GNOME and local Windows x64 recovered the same file after
the worker stopped before the move. Two subsequent starts kept the other
album membership and sent zero uploads or assignments. Both x64 workers
also made a readable Stop checkpoint after a blocked move was retried
successfully. On Windows, stopping the worker during the subsequent
SQLite commit left the original in recovery and preserved the database
and rollback journal. The next start requested inspection before scanning.
Both x64 packages at `b6435a0` reopened that retained pair and preserved its
four tables, row IDs and account clock. A new termination after the actual
NTFS move also left a 4,612-byte journal. Both restarts of that original
profile kept the recovered file and the surviving album member with zero
repeat transfers. At that revision, hot journals containing changed pages
required inspection. [GNOME and Windows results](../status.md#restart-with-a-rollback-journal-left-by-the-worker).
The later [changed-page recovery trial](../status.md#restart-after-sqlite-has-written-database-pages)
compares the live recovery with the independently rolled-back database,
the original rows and their transfer clocks.
[Native package results](../status.md#recover-an-album-move-across-process-termination).

### Shared originals in overlapping upload folders

With a recursive `uploadAll` parent and a nested `uploadAll` source, the
`84103aa` worker and .NET 3.0.4 sent a common photo once, under the first
eligible source in either order. The next scan kept its SQLite mapping and
added the other album. An isolated Immich 3.4.2 test checked the actual server
bytes, asset IDs and both album memberships. The ordinary GNOME watcher also
admitted one new photo after Stop watching and Start watching. Older Rust
profiles kept both original row IDs through a file edit. A disagreement over
local removal, conflicting saved asset IDs or a matching pending repair
preserves the local original. On the local Windows x64 desktop both folder
orders selected the same photo on NTFS. A new arrival after Quit and relaunch
produced one upload and one additional row. Editing and changing the case
of a historically duplicated NTFS filename kept its original two row IDs.
[Native results](../status.md#uploading-a-photo-watched-by-a-parent-and-a-child-folder) ·
[Reproduce the cases](../../tools/rust-qa/prototype/README.md#one-original-selected-by-two-upload-folders).

### Editing extension and exclusion lists in the x64 prototype

The `57ffd9e` desktop implements the released .NET editor's four separators
for edited lists. GNOME sent only the two allowed JPEG originals where
`c4c56a7` also sent two excluded filenames and two files from excluded
directories. Editing a separate extension list admitted PNG and WebP files.
The lists and their effects on new uploads survived relaunch. Separate model
checks cover untouched arrays containing literal commas or semicolons when
another field changes. On the Windows x64 desktop the same lists survived
three launches. The peer and SQLite identified the four allowed uploads
and all ten original NTFS files kept their identity and bytes. [Native results](../status.md#entering-several-folder-filters-in-the-desktop).

### New upload folders and imported .NET exclusions on x64

Changing a named mirror to another album containing the same asset passed
through **Save and apply** and restart on both packaged `6db0f777`
desktops. The existing file and asset IDs survived, with zero uploads or
server mutations. [GNOME and NTFS results](../status.md#switch-a-named-mirror-to-another-album-containing-the-same-photo).

At `81f5b6b`, a new upload source on both x64 desktops inherits its first
local folder name as the suggested destination album. The native editors
preserved an explicit name or a cleared selection after restart. The
GNOME fixture verified the original bytes and exact album membership of
three photos against a private Immich 3.4.2 instance. The Windows fixture
compared four saved choices with the original NTFS files, SQLite mappings
and album requests after relaunch. A separate local Windows run created
the suggested album on Immich 3.4.2, uploaded one original, and verified
the same server asset and complete membership after a normal restart.
[Package results and native reports](../status.md#destination-albums-for-newly-added-upload-folders).

The `c4c56a7` editor starts a new source with Include subfolders cleared.
Under GNOME the first upload and SQLite mapping belonged to the file in
the selected directory. Enabling the option admitted a new child photo
both before and after restart. A separate imported shipping profile kept
its saved recursion flag, filename and directory exclusions, and existing
SQLite history. The tests identify each uploaded original from its bytes.
On the local Server 2025 x64 desktop the saved checkbox, original NTFS
files and four SQLite rows agreed with the two root uploads, the child
upload after opt-in and the new child upload after relaunch. The worker
also respected both Unicode exclusions from the MSI writer's YAML.
An isolated Immich mirror also checks the same filters on downloads and
verifies excluded server originals and album memberships after restart.
[Native package results](../status.md#new-upload-folders-start-at-the-selected-level-only) ·
[Shipping filter and transfer comparison](../../tools/rust-qa/prototype/README.md#filename-and-directory-exclusions-from-a-net-profile).

### Reserved album titles in the library mirror

The x64 prototype checks each Immich album title against its selected
filesystem. A reserved component or an overlong title prevents using
that album directory. Existing album files and mappings survive while
independently attributable transfers can continue. A working directory
name from a different album does not authorize an old folder's pending
upload. If the local directory of a worker-created album was replaced,
removing its replacement must preserve the original Immich album and its
memberships.
[Platform evidence and package revisions](../status.md#reserved-album-titles-in-the-library-mirror) ·
[Worker and desktop trials](../../tools/rust-qa/prototype/README.md#reserved-album-titles-in-the-library-mirror).

### Handover of distinct Linux album directories

The `8fb49b5` native GNOME desktop kept `Family\2026` and `Family_2026`
separate through upload, download and restart against Immich 3.4.2.
The signed .NET Linux worker produced the two-folder donor and later
resumed a copy of the six Rust mappings. Two new originals arrived, and
the next .NET start kept all eight. Earlier Rust folders were exercised
with outstanding SQLite writes, an aliased source, independent edits and
an occupied destination. The private move receipt identifies the original
after a metadata change and withholds sync when a replacement is present.
The same build on Windows x64 reopened its NTFS folder without creating an
album from its local spelling. With a conflicting album left by the former
Rust build, independent photos continued to arrive. Renaming that album in
Immich delivered its original. The next launch retained all four files.
The guided switches on GNOME and the local Windows guest both retained the
shipping profile's first transfer and uploaded the next original exactly once.
[Native package results](../status.md#literal-backslashes-in-linux-album-directories) ·
[Worker and desktop trials](../../tools/rust-qa/prototype/README.md#backslashes-in-linux-album-directories).

### Independent transfers while two albums share a directory

At `2184247` the local x64 prototype isolates ambiguous first-level album
directories. The native GNOME editor retained its original photo and mapping
through Stop and Start. The packaged worker deferred the disputed local
upload while independent files synchronized and the private Immich 3.4.2
trial retained all four originals. A name conflict in a second album listing
and a same-name local directory replacement both preserved the original album.
All seven worker cases also passed on local Windows x64. After normal Stop
and Start the existing NTFS file and its SQLite row survived the conflict.
Once the second title changed, the desktop downloaded its missing member
and reported four unchanged files and zero failures on the next inventory.
[Native package results](../status.md#independent-transfers-while-two-albums-share-a-directory) ·
[Test procedure](../../tools/rust-qa/prototype/README.md#albums-sharing-a-local-directory).

### Bidirectional source layout and unavailable originals

The `18f3d65` editor describes the folder layout for a named album and
for an entire library. In the GNOME trial against Immich 3.4.2 a remote
original and a new local PNG reached both ends. A nested file stayed local
and reopening the named mirror preserved its two mappings and transfer
clock. An exclusion affecting a literal backslash in a Linux filename
remained editable in the flat mirror after restart. The separate one-file
batch trial observed two missing originals
across two albums. Three new photos downloaded in date order and the
running worker recovered a fourth as soon as the peer served it again.
[Native results and package revisions](../status.md#bidirectional-album-downloads-when-an-original-is-unavailable).

On local Windows x64 the named mirror received an independently published
photo and uploaded a second root photo to the same album. Its nested PNG
stayed local. The fourth desktop launch preserved all three NTFS identities,
the mapped assets and the account clock. With the album field empty, each
x64 desktop downloaded two photos and uploaded two others. Both preserved
the album and unassigned memberships, original bytes, local identities and
mapping rows across a fresh editor and worker process. Neither repeated an
original transfer.
[Native library and album results](../status.md#bidirectional-sync-of-album-folders-and-unassigned-photos).

### Original filenames and partial inventories on x64

The `21ace17` worker checks the entire supplied filename using the native
directory rules before reserving a download. It also checks a selected
leaf when the local album folder is still missing. A reserved or unusable
name retains its asset ID while healthy originals in that source can
download. The isolated Linux worker kept a mapped original through two
scans with incomplete inventory, then recovered the missing download after
a usable name became available. In a separate profile import, the signed
3.0.4 Linux worker's literal backslash filename, asset IDs, complete SQLite
mapping rows and account clock survived two Rust processes.
The local NTFS trials repeated the two incomplete inventories and checked
an older server's POSIX path. The Windows desktop showed the skipped name
and downloaded its ordinary sibling. Replacing the previous prototype pair
on the same Windows profile preserved all three file identities and SQL
rows, including the shortened filename that version had already mapped.
[Native package results](../status.md#syncing-original-filenames-on-windows-and-linux) ·
[Filename and recovery trial](../../tools/rust-qa/prototype/README.md#a-reserved-original-filename-in-a-library-mirror).

### Different camera originals sharing a mirror filename

At `3983dde` a free mirror filename goes to one asset in the configured
download order. The Linux package retained the selected bytes, file identity,
SQLite row and account clock across a new worker process. The ordinary GNOME
editor confirmed the mapping after Stop and Start. Both transfer orders
passed against private Immich 3.4.2. An existing untracked file and an
ambiguous later membership change both preserved the local original.
The same twelve worker cases passed on local Windows x64. Case-only variants
shared one NTFS file, with the original spelling selected by transfer order.
The installed .NET core confirmed the two orders and stable tie. The
ordinary Windows editor restarted its worker and reported two unchanged
files and zero failures after three fresh inventories.
[Native package results](../status.md#different-camera-originals-sharing-a-mirror-filename) ·
[Test procedure](../../tools/rust-qa/prototype/README.md#different-originals-sharing-a-filename).

### Recoverable local deletion with independent upload inboxes

At `91b2f5c` the x64 worker distinguishes a witnessed local deletion from a
move into an upload inbox or another sync mirror. It checks pending transfers,
physical directory identities and cross-source asset IDs. When an inbox file
has the size of the deleted original, the worker compares its held bytes
with the exact active server asset. It rechecks directory membership and
file identities after that comparison and the global album inventory.

On Linux x64 the private API peer observed exactly one soft-trash request
with both inboxes active. The GNOME editor then restarted monitoring with
three unchanged files and zero failures. A later source change during the
membership query preserved the original. The shipping .NET readers reopened
the exported YAML, all four individual mappings, the three source lists and
the account history. On private Immich 3.4.2 the worker left three assets active
and all four PNG originals recoverable. The same twelve worker cases passed
on the local Windows x64 guest. Removing an NTFS hard link or junction that
had prevented the deletion allowed exactly one trash request. After a normal
Stop and Start the editor retained the three surviving files and showed zero
failed and zero pending.
[Native results](../status.md#local-deletion-with-two-independent-upload-inboxes) ·
[Reproduce the trials](../../tools/rust-qa/prototype/README.md#local-mirror-deletion-with-independent-upload-inboxes).

### Pending uploadNew files after a normal Stop

On Linux x64 the `201f47dc` package matched the signed worker for live
in-place and attribute changes in recursive sources with 256 and 1,024
subdirectories. Both sent the same six originals and reopened the same
mapping history. The old Rust package missed three uploads at each size.
[Native coverage and limits](../status.md#edits-in-recursive-linux-upload-new-folders-at-201f47dc).

The x64 prototype at `245af6b` retains observed uploads across a regular
Stop or Quit in the same private profile. On native Linux x64 and the
local Windows x64 VM, the wire peer received the three remaining files
after the first of four had uploaded and all four after a temporary 503.
A file replaced or rewritten during Stop kept its new bytes locally.
The original watcher's four in-place edits were all sent with their new
bytes. Every session exited normally and the original startup file
generated zero upload requests. The result covers a running watcher
that had already observed the arrivals.
[Peer and restart cases](../../tools/rust-qa/prototype/upload_new_stop.py) ·
[Qualified builds and native receipts](../status.md#local-windows-x64-and-gnome-x64-prototype).

The private upload queue is bound to the profile, account, source and
original file observation. The two SQLite/YAML files in an exported
recovery copy remain readable by the shipping application. The queue
stays in the original Rust profile. The review included a temporarily
unreadable file at startup, pruning only after a complete source inventory,
and changing a pending file during the original watch session.

### Opening the original database after a clean WAL shutdown

The shipping .NET store requests SQLite WAL mode. After an orderly last
close the main file can still use WAL format with no WAL or shared index.
The ordinary Rust worker classifies this case inside its private writer
lease. It checks both journal format bytes, the regular file identity and
the associated names. A lone WAL or shared index requires inspection.
Callers must establish that the profile is complete and quiescent. A main
file separated from a lost WAL cannot establish the latest committed state.
[Shipping store](../../src/ImmichFolderWatch.Core/Services/SqliteSyncStateStore.cs) ·
[SQLite WAL file lifetime](https://sqlite.org/wal.html#the_wal_file).

For a clean close, the initializer reads the original through an immutable
SQLite connection. It verifies the catalog and integrity and saves the
full original through the backup API. The profile initializer also seals
the approved YAML and manifest before the writable open can create sidecars.
Under the ensuing write reservation it rechecks the original file identity,
layout, row IDs and values in all present shipping tables against the backup.
An existing WAL and shared index follow the ordinary WAL reader so a
transaction committed only in the WAL is included. After a settings change
the retained writer checks which WAL files remain before the worker restarts.
[Initializer](../../rust/crates/ifw-persistence/src/initialization/stopped_wal.rs) ·
[SQLite immutable reads](https://sqlite.org/uri.html#recognized_query_parameters).

The [integration tests](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
cover clean v0/v1, a newer transfer clock in the WAL, an occupied backup
sequence, incomplete sidecars, unknown catalogs and future versions.
The [worker journey](../../tools/rust-qa/prototype/worker_flow.py) checks
the clock before startup, file retention, the same transfer after restart,
and the editor response while a separate connection reads the active WAL.
These operations use exclusively controlled synthetic profiles. The
installed .NET writer still needs exclusion across upgrades and rollback.

### Portable x64 inbox protection and tray status

The x64 prototype at `2261254` can recover an uploaded inbox file left
behind by a temporary OS error. Both the GNOME and local Windows desktops
showed the recorded transfer time while unlink was blocked. The same
worker later verified the server original and removed the inbox copy.
A second eligible upload
folder receives the freshly confirmed asset ID when a replacement has the
same length and timestamp. HTTP 403 on that assignment preserved the
local replacement and the previous mapping.
[Package trials and results](../status.md#retrying-local-cleanup-after-an-acknowledged-upload).

The two portable archives use `0184a2370ce0d5fe4850fc4cbf9d50348df3015c`.
For an upload folder with deletion enabled, the worker requires an identified
active asset, its complete original and any requested album assignment
before removing a local file. The Linux package preserved the original in
nine independent failure cases. With a verified original it removed the
inbox copy. A normal upload with deletion disabled also succeeded against
a peer that omitted the asset ID. The real Immich 3.4.2 trial retained the
inbox when its key lacked original-read permission.
[Worker scenarios](../../tools/rust-qa/prototype/worker_flow.py) ·
[Real-server trial](../../tools/rust-qa/prototype/immich_server.py).

The GNOME Wayland desktop indicated a lost and restored connection, one
queued upload and its completion while the window was hidden. A second
test used the normal GNOME folder dialog and settings editor against a
fresh Immich 3.4.2 instance. After a full restart the server retained one
378-byte original with the same ID and digest. The worker and desktop
trials used separate disposable instances. The receipt is
`artifacts/rust/prototype/0184a23/real-server-regression-02/verification.json`,
SHA-256 `4b91f83c22b170fe453a7c0b0f191cccf64befba8fe551075b901ceecc3ceb39`.
[GNOME first-launch procedure](../../tools/rust-qa/prototype/README.md#gnome-first-launch-with-immich-342).

On the local Windows x64 guest the same nine rejected confirmations
preserved the inbox file. The worker removed it after a verified original.
At the real Explorer icon the accessibility button under the pointer
reported zero queued files, then one while the HTTP peer held the upload,
then zero and the account's committed UTC time. The original editor
remained hidden during those transitions. Its native tray menu reopened
the editor and Quit exited with code 0. The observation identifies the
button's current status. A separate rendered hover popup remains unverified.
[Explorer observer](../../tools/rust-qa/prototype/windows_tray.py).

Both installed 3.0.4 desktop applications repeated the writable handover
below using fresh exports from this build. Each resumed the latest state
after a remote date correction, downloaded one further original and kept
the account clock unchanged on its second start. The Linux result at
`artifacts/rust/prototype/0184a23/end-to-end/shipping-handover/result.json`
has SHA-256 `6cd33d9546f1876f25b6279b6277c85106d273ecf01473aa26d3a5703b57fc02`.
The Windows archive at
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-0184a23/handover/guest-evidence.zip`
has SHA-256 `f1b7122229b5972bbc0fb62c2284ffafde9e2dc28cd75d68a502a2a55860970f`.

### Installed .NET desktop resumes a current Rust checkpoint on x64

The portable Rust worker at `77977c7` uploaded a photo, downloaded a second
photo, moved the first asset to recoverable trash after its observed local
deletion, and repaired the surviving download's timestamps after a remote
date edit. It sealed settings and SQLite together after that last scan.
The account clock and both mapping row IDs survived the repair. The observer
checked the state through the shipping readers, copied the selected pair
into a private installed profile, and added one new remote original to the
same loopback API fixture.

| Installed 3.0.4 desktop | Evidence on the disposable x64 system |
| --- | --- |
| Linux Flatpak | The signature of OSTree commit `abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da` and the visible X11 process identified the shipping application. Both starts kept the repaired file's modification time at `1623931994000000000` Unix nanoseconds. The first start advanced the account clock to `639316519919932016` ticks. |
| Windows Server 2025 Desktop Experience | Windows Installer installed the original release MSI, whose SHA-256 matched the published asset. The MSI reports Authenticode `NotSigned`. WPF opened the restored profile twice under the standard test account. Both processes exited with code 0 through the Explorer tray. The first start advanced the account clock to `639316522396725012` ticks. The VM was shut down and released its 3072 MiB slot. |

Both installed desktops downloaded the new 44-byte original exactly once.
The second start preserved all three mappings and the first start's updated
clock. The observers verified the original database and repaired file
identities, the tombstone, the unchanged synthetic media and server bytes,
and the original checkpoint. This covers a fresh copy of the latest
checkpoint after a controlled stop. Replacing an existing installed
profile under a cross-session writer lock and reconciling an older state
after intervening local or server changes remain open.
[Linux procedure](../../tools/rust-qa/prototype/shipping-handover/README.md) ·
[Windows procedure](../../tools/rust-qa/prototype/shipping-handover/windows/README.md).

The Linux evidence is `artifacts/rust/prototype/77977c7/linux-x64/handover-04/result.json`
(SHA-256 `48d13d6ebe090cee38d26b7a3cb9ac88d538cbdb97375fd857291a36833943aa`).
The Windows receipt and the returned file archive are in
`artifacts/rust/local-windows-server-2025-x64/20261130/installed-handover-77977c7/test04`.
The archive has SHA-256 `852bcb5ce2899da920e3049ce52d962745f42a1f8c4361b1b7648a820272a6f6`.

### Local x64 prototype with independent sources and GNOME portal paths

The installed `a9cc62d9` GNOME editor repaired an existing chooser-selected
source after the user granted the Flatpak direct access to one folder. It
retained the other row settings and the independent source. Both originals
reopened without a repeat upload. [Stock portal and Immich trial](../status.md#repair-an-existing-chooser-selected-folder-in-the-gnome-flatpak).

At `77977c7` the portable worker used two flat mirrors and an independent
active upload inbox on an isolated Immich 3.4.2 server. Removing one album
membership moved just its local mirror to the recovery directory. The other
mirror, server original, inbox photo and its separate server asset kept
their original bytes. The six additional Linux filesystem trials checked
late file and directory binds, a flat sync alias, a second volume reached
through a directory or file, and a 129-level tree. The worker retained the
originals on ambiguity. A stable unsafe peer caused zero repeat downloads
of the full original. The native Windows run exercises the same ordinary
operations on NTFS, including a directory junction.
[Ordinary worker cases](../../tools/rust-qa/prototype/album_unassign.py) ·
[Isolated server trial](../../tools/rust-qa/prototype/immich_server.py).

The packaged GNOME desktop showed the original host directory for a Documents
grant and reopened the same label after restart. The selected grant stayed in
YAML. Fedora 45 Documents 1.22.1 returned ENOSYS for a shared lock and the
worker explained the refusal. An explicit second selection of the original
host directory transferred the file. With the qualified private Documents
service the worker transferred identical bytes directly through the grant.
Both trials used the same desktop and worker. The observer waited for the
draft to change before saving the second selection because the on-screen
label is identical in both cases.
[GNOME grant trial](../../tools/rust-qa/prototype/README.md#gnome-documents-portal-folder-labels).

The real-server receipt `artifacts/rust/prototype/77977c7/end-to-end/immich_server.json`
has SHA-256 `417b61f0f3aa9251ac1ad40c956673b6e90f78dbaa47fb345da877d83f8db9c7`.
The two GNOME service runs in `gnome-documents/verified.json` have combined
receipt SHA-256 `8f2227a685a9c15e7e2cf78f3408638f34afabacf82cc87dbd152ac982ede1b6`.
The [project status](../status.md) identifies both portable archives and the
standard-user Windows guest report. Distribution of a patched system portal
and migration of installed .NET profiles remain separate decisions and gates.

### Deferred Windows ARM64 tests

The [optional test at `182d21a4`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733246/job/150720254446)
also returned Windows error 998. The separate ARM64 installer build and
inventory passed. The same query remains required on local Windows x64.

The [ARM64 workspace run at `d551680d`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47917418745)
reported Windows error 998 while querying the link count on a newly
opened NTFS original, before any rename or unlink. The watcher discards
that observation as evidence of deletion. The cause on this target is
open. The local Windows x64 tests distinguished the final unlink, a
surviving hard link and a cancelled delete disposition with the same
link-query code.

The November 28 decision deferred these tests pending access to a suitable
desktop. Under the [December 12 decision](#experimental-arm64-builds) they
are optional. The following procedures describe how to collect evidence if
a suitable Windows ARM64 system becomes available.

| Optional observation | Environment and evidence |
| --- | --- |
| Mixed DPI and connected RDP | Move the ordinary editor between two active displays at different scales. Also exercise it in a connected RDP session. Keep the window identity, measured DPI and rendered editor content for each test. [Display procedure](rw02-windows-display.md#required-observations-on-a-disposable-native-desktop) |
| Explorer tray activation | Activate the app through its visible icon on the user's Explorer desktop and observe the original editor. [Shell observations](rw02-windows-services.md) |
| Visible notification | Match the on-screen banner title and body to the ordinary sender in the same session. [Notification observer](../../tools/rust-qa/windows-services/toast-history.md#visible-normal-winrt-popup) |
| System contrast | Observe the editor using the changed contrast scheme and verify restoration of the desktop's original scheme. [Contrast procedure](rw02-appearance.md) |

Same-user writer exclusion and installed WPF handover remain required on
Windows x64. Additional ARM64 observations can use two interactive sessions
of the same standard account. [Writer and handover evidence](rw02-cross-session.md).

At `0e4eda9` GitHub marked the ARM64 desktop assessment as failed.
Its job record has no assigned runner, steps or log. A request to retry
that job was refused while the parent run was pending. This attempt supplies
no desktop observation. [Job record](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46251014138/job/141309025149).

At `bbf7ac1` the ARM64 installed-worker backup and restore passed on the
private input desktop. On the ordinary hosted desktop each sampled point on
the WPF client hit a different process's foreground window. The observer
stopped before the tray Quit. This repeat still needs an unobstructed desktop.
[Both observations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46193732826).
At `9390302` the installed WPF worker trial passed again on the private
ARM64 input desktop. On the ordinary desktop the sampled foreground window
belonged to Windows CloudExperienceHost, and the WPF observation stopped.
[Original job pair](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219708183).
At `5a1afc1` the ordinary ARM64 desktop again reached the live backup
after the installed WPF worker's upload (16 WAL frames). At the physical
Quit position Windows identified its full-screen CloudExperienceHost window.
The ordinary run stopped there. The complete trial passed on the private
input desktop. [Ordinary desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227368214/job/141235325047) ·
[Private desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227368214/job/141235325261).
At `41f4c91` the [ordinary WPF trial](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229948738/job/141243293275)
retained the first upload and its 16 WAL frames. All 16 points sampled before
Quit belonged to the full-screen CloudExperienceHost. The observer stopped
before moving the pointer. The [private desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229948738/job/141243293450)
completed both uploads and normal Quits and returned to the original desktop.

At `854bbdd` the installed WPF backup trial again passed on the private ARM64
desktop. On the ordinary desktop the foreground window belonged to
CloudExperienceHost when the observer attempted the tray Quit. That observation
still requires an unobstructed interactive desktop.
[Original job pair](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46246098439).

At `ea8b464` the private ARM64 desktop again completed the installed WPF
upload and restore. On the ordinary desktop, the foreground window at Quit
belonged to the full-screen CloudExperienceHost in session 2. The original
observer stopped there. [Native WPF jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46268269198).

At `fc86f79` the signed ARM64 WPF worker uploaded the first file on both
desktops. On the ordinary desktop Rust returned a backup with 16 WAL frames.
All 16 sampled points on the WPF window belonged to CloudExperienceHost,
so the observer stopped before sending input. On the private desktop both
tray Quits completed and the restored worker added the second row. Its
original input desktop was restored. Both outcomes repeated at `3c89efc`.
[Original ARM64 observations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46317825712) ·
[Repeat on the corrected revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793357).

### RW-03 transfer history reader

The product crate `ifw-persistence` reads `sync_entries` and the optional
`sync_account_status` from a caller-owned, detached SQLite v1 backup. It
preserves signed rowids, stored keys, nullable asset IDs, tombstone expiry and
100-nanosecond UTC timestamps. The reader checks its SQLite build and the table
layouts before scanning. A historical v1 database can lack the account table.
[Library](../../rust/crates/ifw-persistence/src/lib.rs) · [Reviewed SQLite inputs](rw02-storage-inputs.md#native-sqlite-and-build-boundaries).

On Fedora x64 the product reader matched all 28 entries and 14 account rows
from four C# corpus cases and six original post-Quit backups from the signed
3.0.4 Flatpak on Fedora x64 and Ubuntu x64/ARM64. A historical v1 variant
retained its stored keys and negative rowid. The reader refused a future
schema and a main file whose WAL held the version change. All inputs and
sidecars remained byte-identical. These first comparisons covered transfer
history. [Reproduction and fixture provenance](../../tools/rust-qa/storage/README.md#rw-03-product-snapshot-reader).

The Fedora release executable had SHA-256
`b7e5db91808dc3dbbb3d88fd0b08aefc63b6bb759445105edc754965d8d68166`.
Its full comparison receipt, including the six signed-worker backups, had
SHA-256 `2581ecb3d2804b8be55d32613ebe73c43d8f93c4f8f5366ed57b93e6f48634f9`.
The native Fedora workspace also passed all 46 Rust tests, formatting and Clippy.

At `bbf7ac1` the local Windows Server 2025 x64 VM ran all 12 harnesses from
the original compiler ZIP. All 40 tests passed, including the five Windows
snapshot integration tests. The separate release executable also matched all
four C# fixtures, the six signed-worker backups and the three additional cases.
Its SHA-256 was `133e42d14bc0fa60a52aef5ff6cf0e99a8e3e8e3413847381038eaf351ceb252`.
The VM used 3072 MiB and shut down after the run. The signed-backup comparison
receipt had SHA-256 `6cab66bbbebfec1086cbe9ea0bf806b48d03d3b23199988a08ab5db2e20513ab`.
[Original Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46193732833/artifacts/15283220736) ·
[Guest procedure](../../tools/rust-qa/windows-local/README.md#workspace-and-network).

The same revision passed all 46 workspace tests on each native Ubuntu
architecture and all 40 on Windows ARM64. Each release reader ran the four C# corpus cases
and three additional cases. The two six-backup replays above additionally
used the sealed after-Quit databases on Fedora x64 and Windows x64.
[Three native results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46193732929) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46193737969) ·
[PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46193738061).

### RW-03 album ownership and repair records

The full snapshot reader streams all four v1 tables. It preserves each
ownership tuple, signed rowid and original repair JSON, including the casing
of opaque IDs and the original string escapes. The three optional tables are
detected individually. All eight v1 combinations from the C# corpus were
read on Fedora x64. There were eight ownership rows and four populated
repair records across the four reference databases. All six signed-worker
restart backups also matched, with empty ownership and repair tables.
[Four-table reader and fixture comparison](../../tools/rust-qa/storage/README.md#rw-03-product-snapshot-reader).

The product album adapter borrows the initialized writer's SQLite transaction.
It stores the supplied account and original source and directory keys.
Insertions preserve existing bindings, renames and removals match the exact
album ID, and revocation spans an account's sources. On Fedora x64 the shipping
C# store opened the Rust-written databases in both path modes and found the
moved and new bindings. It performed a wrong-ID removal, revoked the primary
account and added a binding for the control account. Rust read back the two
control-account bindings from the returned backup. Transfer mappings, clocks
and repair rows matched the original row streams. Deployment still needs the
profile writer admission protocol. Typed repair decoding, compare-and-swap
completion and crash recovery remain separate acceptance cases.
[Transaction operations](../../rust/crates/ifw-persistence/src/album_store.rs) ·
[Shipping readback](../../tools/rust-qa/storage/dotnet/ProductAlbumReadback.cs).

At `0fc0be9` the native Ubuntu x64 and ARM64 workspaces passed 55 tests each.
Windows ARM64 passed 49. On each host the Rust/C#/Rust album exchange passed in both
path modes, the SQLite assessment passed 40 C# assertions, and the C# worker
restarted after download, upload, deletion and interrupted timestamp repair.
[Three native jobs and original artifacts](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46211270015) ·
[PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46211274497) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46211274454).

The local Windows Server 2025 x64 VM passed 49 tests in 14 harnesses from
the original workspace compiler ZIP. Its release reader matched all four C#
corpora, eight historical layouts and six signed-worker backups. The separate
storage compiler ZIP passed the 40 C# assertions and both album exchanges on
that VM. Each returned database contained four mappings, two account clocks,
two album bindings and one original repair. The guest used 3072 MiB and shut down.
The local verification receipt has SHA-256
`ca0c9bbd204a838e87232749eab27fbf41bfe5daad18520c921cc1337df4d089`.
[Workspace compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46211270032/artifacts/15290012921) ·
[Storage compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46211270088/artifacts/15289872486).

The Fedora x64 product reader also replayed twelve actual C# worker databases
from the original four-target interruption trial. Each worker supplied a
backup before interruption, with the repair pending and after completion.
Both Rust snapshot views matched the SQLite rows and the repair table held
zero, one and zero rows in that order on every target. The Fedora readback
receipt has SHA-256 `58c04f9e42c59b3a388487dcad4937438cf09639609b19b234aa805dc36ee3f7`.
[Original worker run and database archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45257863767).

### RW-03 timestamp repair decoding

The shipping store read 113 synthetic journal variants on Fedora x64 and
repeated five in a second time zone. It checked each occurrence of a typed
JSON member before applying the final value. A wrong type in an earlier
duplicate caused a read error even when the last value was valid. An earlier
string with an invalid digest could be replaced by a valid digest before
model validation. Missing numeric properties and explicit nulls also behaved
differently. [Development fixture and commands](../../tools/rust-qa/storage/repair-codec/README.md).

The Rust scalar reader matched the C# store on 17 UTC readings and five
New York readings with the winter offset supplied. It handled explicit offsets,
day rollover and fractions through 16 digits with 100 ns precision. A separate
Fedora replay matched 356 UTC observations, including range limits and
malformed inputs. A value with no zone returns a local wall time for the native
caller to resolve. Host offset selection at daylight-saving transitions, full
typed journal comparison and the atomic mapping update remain open.
[Rust scalar](../../rust/crates/ifw-legacy/src/timestamp/repair.rs) ·
[C# comparison](../../tools/rust-qa/storage/repair-codec/compare_times.py).

At `9186965` native Ubuntu x64 and ARM64 each passed 58 workspace tests
and reproduced the 113 UTC and five New York shipping reads and all 22
Rust scalar comparisons. The Windows ARM64 workspace passed all 52 tests.
Fedora x64 passed 58 workspace tests and all 19 steps of the combined
album and repair-codec assessment. The two original Ubuntu ZIPs matched
their Actions digests. Each contained 191 of the 192 original source files.
The archived manifest and the tested Git revision agree on the missing
`rust/.cargo/config.toml` (SHA-256
`b09b43ad0d110cfb35d1029a42a55574b7cce4cacf0c7be9fa80623b8e2ea832`).
The worker artifact upload now includes the hidden configuration.
[Ubuntu x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46212451757/artifacts/15290885071) ·
[Ubuntu ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46212451757/artifacts/15290790724).

The local Windows Server 2025 x64 guest ran the 14 original harnesses at
`9186965`. All 52 tests passed, including the three new repair timestamp
cases. The guest also read the four C# corpora and eight historical layouts.
It shut down and released the 3072 MiB slot. The local receipt has SHA-256
`2493cdd1cfb7ba40da56f4a5c24f4ce48d7f146763343f479676dffa31a0d8dc`.
[Verified original compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46212451810/artifacts/15290437245).

### RW-03 timestamp repair transactions

The product persistence crate compares all eleven fields of the original
mapping before completing an update. An immediate SQLite transaction covers
the mapping update and the pending journal removal. A retry of a matching
save retains the original journal bytes and rowid. Clearing a matching intent
without an update preserves the current mapping. Resolving the stored keys can
require scanning an account's mappings and journals when a profile may contain
more than one historical case table. An unexplained identity prevents a write.
[Product writer](../../rust/crates/ifw-persistence/src/repair_store.rs).

On Fedora x64 the Rust writer and shipping .NET store agreed on 15 operations
in the sensitive profile and 14 in the insensitive profile. Seven rejections
in each mode preserved the rows. A separate SQLite reader verified both
intermediate journals, the final mappings, timestamps, rowids and the other
account across ten closed databases. The initial debug-run receipt under
`artifacts/rust/rw03-repair-transactions/rust-native-01/result.json` has SHA-256
`bdd2b18a24e3545ced7a05f23df7382b0d0932309006ce6e7a6634bbcaf512ea`.
[Native exchange](../../tools/rust-qa/storage/README.md#product-timestamp-repair-transactions).

With a second SQLite reader holding a rollback-journal database open, the
product writer executed its mapping update and journal delete. COMMIT returned
BUSY. Both connections observed the original rows in all four tables, including
mapping rowid -17 and journal rowid 27. After the reader released its lock the
retry succeeded, and repeating completion made no further changes.
In WAL/FULL mode a concurrent reader observed the old snapshot and later both
committed changes. Four unsafe journal/synchronization configurations refused
both operations before either table changed.
[Native rollback test](../../rust/crates/ifw-persistence/tests/repair_store.rs).

At `2898ef2` native Ubuntu x64, Ubuntu ARM64 and Windows ARM64 each passed the
29 repair operations and the 40 original C# storage assertions. The Linux hosts
passed 75 Rust workspace tests each and Windows ARM64 passed 70. The local
Windows Server 2025 x64 VM passed all 70 tests in 18 harnesses, the same 29
operations and the 40 C# assertions. Its original output was checked again
after shutdown. The local `verified.json` SHA-256 is
`bfdaf93abaeb33aa6d82730595ca8bbc735d41360fd4cd9a1294f2afe42eac51`.
Both CodeQL configurations completed with zero findings. The separate ordinary
installed-WPF trial on ARM64 could not reach the original client's Quit menu.
Its private-desktop backup control completed.
[Hosted native tests](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46215084482) ·
[Windows x64 workspace input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46215084479/artifacts/15291497871) ·
[Windows x64 storage input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46215084430/artifacts/15291312954) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46215089037) ·
[Installed-WPF trial](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46215084476).

The frozen product graph contains 22 registry archives. The source audit
checked 1,586 files and 43 original notices, including archives inactive on
the selected targets. Ordinary builds select 16 external libraries or build
dependencies. The repair decoder uses serde_core and serde_json without
derive macros. The Windows path model still needs original-host resolution
for 8.3 short-name aliases, and offset-free dates require a qualified time
zone resolver. Filesystem timestamp changes, worker recovery after interruption
and profile admission have separate product checks.
[Locked inputs](../../rust/Cargo.lock) · [Source and feature checks](../../tools/rust-qa/workspace_sources.py).

### RW-03 backup before initializing an older profile

The product API `PreMigrationBackup` inspects a single read transaction and
uses it to back up the existing v0 or v1 layout. It checks the catalog against
the schema emitted by the shipping store, including constraints and indexes.
It accepts missing optional tables in the combinations recorded by the C#
oracle. The backup retains the original version, catalog, values and row IDs.
Future versions, unknown layouts and failed integrity checks prevent creation
of the backup directory. The caller must already control the profile and its
journal mode. Initialization, migration of settings and admission of an active
application profile require separate evidence.
[Product source](../../rust/crates/ifw-persistence/src/pre_migration.rs) ·
[Native test cases](../../rust/crates/ifw-persistence/tests/pre_migration.rs).

On Fedora x64 the pilot compared 64 configurations from the native C# corpora,
six databases saved after the signed Flatpak worker quit and nine databases
from C# worker restart trials. All 79 backups matched the original catalog,
typed values and row IDs. All source files kept their original hashes.
The independent readback is in
`artifacts/rust/rw03-pre-migration-pilot/independent-replay.json`, SHA-256
`c330c55774108ab6ef7523c23c95f0a66d9aea71fcd34e81628201ca147a0b61`.
The native suite also covers a concurrent WAL schema change, 16 refusals and
C# catalog text with Windows line endings.

On Fedora x64 the shipping C# store initialized separate copies of each
original and Rust backup in all 64 corpus cases. The resulting schema,
four tables and row IDs matched after initialization. A second C# process
reopened the copies after a synthetic change to a mapping's last-sync time.
Account history stayed at its original initialized value. All 128 original
inputs retained their hashes. The paired `csharp-reopen/verified.json`
under the pilot evidence directory has SHA-256
`d0404e125461f293411c549b22e0a1c3e86b3e7c456f0e159c031bf5fdfa4b9e`.

At `e7eb65e` the local Windows Server 2025 x64 guest passed all four new tests
among 82 workspace tests. It also repeated all four worker restarts against
the product backup. The verified guest receipt has SHA-256
`884bc8855933dc5ffc2c386abe2362fe2b0c0f8f0ac3cf7f891b98551df9a577`.
[Workspace compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219580001/artifacts/15292823902) ·
[Storage compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219579977/artifacts/15293930323).

The four pre-migration tests at the same revision also ran on the native
Windows ARM64 runner and on Ubuntu x64 and ARM64. Each Windows workspace
passed 82 tests and each Linux workspace passed 89. The ARM64 worker restart
phase in that run stopped at the separate Windows path assertion. The
independent hosted archive record under `artifacts/rust/rw03-worker-hosted/e7eb65e/verified.json`
has SHA-256 `b8372ba365cca1f9aa4388f8ac2065a040703042f6cf69bf6344b100f9f1ca47`.
[Original native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219579981).

A separate Fedora x64 trial used a Python SQLite writer on disposable copies
to hold `BEGIN IMMEDIATE` across the Rust backup and example schema changes.
In rollback-journal and WAL modes, all five Rust backups completed. A third
process received `SQLITE_BUSY` in all 15 attempts made before, during and after
the backup while the reservation was held. Two constraint failures and a
commit blocked by a reader rolled back the full original state. The original
backups remained available. The receipt in
`artifacts/rust/rw03-pre-migration-pilot/writer-reservation-9390302/verified.json`
has SHA-256 `1c1c6e962ee9eec80205375d9f1352dd5d5d85c666a7915fab64292b595847d1`.
The product initializer below now holds this reservation through commit.
Platform ownership, stable database identity and legacy worker handover
have independent gates.

### Paired recovery after ordinary x64 transfers

At `76381e6` the packaged worker accepted `scan --checkpoint` and
`watch --checkpoint` on private x64 Linux and Windows profiles. An ordinary
upload and download took the SQLite history from zero mappings to two.
After the worker stopped, a new process exported each selected generation
with `restore-copy`. Both shipping .NET 10.0.12 readers reopened both
generations. They reproduced the saved YAML, the list and individual mapping
reads, the empty repair queue and the account clock at 100 ns resolution.
The live files, media and sealed originals retained their original bytes.
[Reproduce the paired transfer trial](../../tools/rust-qa/prototype/checkpoint.py).

Eight recovery cases per host included independent exports with absent live
files and with malformed live YAML. An unknown profile, a prospective watched
export path, an interrupted settings transaction, a foreign profile and an
incomplete generation were refused before any output directory was created.
On NTFS the new directory had a protected DACL for its owner, SYSTEM and
Administrators. Both exported files inherited those entries. An additional
Guests entry granted on the synthetic parent did not reach the copy.
[Damaged-profile cases](../../tools/rust-qa/prototype/checkpoint_recovery.py) ·
[NTFS access checks](../../tools/rust-qa/prototype/checkpoint_acl.py).

On Linux two actual bind mounts exposing the profile through a watch source
blocked export. An unrelated nsfs mount with a non-path kernel root allowed it
in four fresh trials. The earlier `52bf81d` worker rejected that valid export.
In a separate trial the server received the upload but SQLite refused the mapping
write. Stopping the watcher then failed and left only its startup backup.
[Linux mount test](../../tools/rust-qa/prototype/checkpoint_mount.py).

A separate [recoverable deletion trial](../../tools/rust-qa/prototype/checkpoint_deletion.py)
used the same two packaged x64 workers. Moving the uploaded original out of
the watched folder preserved the active Immich asset. After the observer kept
an independent copy of the bytes and removed the original, the server
received one trash request for that asset with `force=false`. Both platforms
exported the before and after generations. C# read back the same mapping
row ID and asset ID, a tombstone with expiry exactly 120 seconds after the
deletion, the unchanged account clock and the untouched control file. Neither
export made an API request. The Linux `checkpoint-deletion/result.json`
has SHA-256 `84d8f2f84f1fd9e26494198996404fd60af332768c037f82188478f5967fcda5`.
The Windows `deletion/guest.json` has SHA-256
`24cdaafeb7110819961cf84661a9ccc12df945a52ada25504e1814359ebf9b3a`.

The Linux receipt `artifacts/rust/prototype/76381e6/checkpoint/checkpoint-result.json`
has SHA-256 `7c03d1a086e284a905739999a076f5334bea34593128649bba317fcb02598ed6`.
In `artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-76381e6/checkpoint/`
the standard-user report has SHA-256
`e2087c8942b4d5892e0fb287017f70ca4b119aec7e919fbc86544dd1273efef1` and its raw
evidence ZIP has SHA-256 `3bed68b046e4f06938d8389b3b5cc963a47d27c5f98e73dd99a248eb210861d1`.
The private copy can be inspected independently. Resuming an installed
writer after intervening server or media changes requires separate trials.

### RW-03 paired configuration and database recovery

`initialize_profile` holds the SQLite writer reservation across backup and
schema initialization. It binds the original single-link `config.yaml` and a
standalone SQLite snapshot from that reservation to a caller-supplied profile
identity and sequence. The 132-byte `IFWREC01` manifest records the v0/v1
layout, byte lengths and SHA-256 of both files. A verifier requires exactly
those three members, compares the actual database schema and runs SQLite's
integrity check. A complete set can survive a subsequent schema rollback.
The manifest identifies the donor and leaves the source transaction outcome
to the recovery caller.

`restore_profile_copy` reopens a verified donor, reserves a fresh directory
in a disjoint private root and copies from the verified file handles. It checks
both files and the SQLite layout before publishing the database at its shipping
name, then reopens the final pair. An occupied destination is preserved.
An interrupted copy remains available for inspection. The caller supplies
exclusive control of the roots, their ancestors and the live profile. Linux
flushes files and directory entries. The Windows path relies on private
inherited ACLs and a volume that supports hard links. Its directory durability
across power loss still requires qualification.

The [native comparison](../../tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together)
checks the original bytes, legacy state, shipping reads and rejected donors.
The application still needs to establish a trustworthy profile identity and
writer ownership across versions, validate the configuration in Rust, select a donor
after interruption and reconcile intervening sync activity before permitting
deletions.

The paired initializer now requires the SHA-256 of the exact configuration
bytes its caller approved. It checks the held file before opening SQLite
or reserving a backup sequence. The synthetic native comparison uses the
shipping loader and validator to supply that digest. It also submits the old
approval after a valid, same-length edit to a comment or the language. Rust
checks the same open file again when sealing the generation. Production
semantic validation and cross-version writer ownership remain open.

The Rust persistence crate checks the five numeric settings used for watch
batches, file readiness and retries. Each value must be positive. Callers
receive every failing field in the order reported by the shipping validator.
The [typed YAML comparison](../../tools/rust-qa/config-validation/README.md)
exercises the values after legacy parsing, defaulting and normalization.
On Fedora x64 the Rust and signed 3.0.4 readers agreed on all 38 UTF-16LE
profiles and the order of all 82 messages. Two inputs failed during typed
parsing. The remaining 36 reached the numeric checks. The comparison in
`artifacts/rust/rw03-config-validation/verified.json` has SHA-256
`a7ffd6be0f12eb5490332cc994832d1d0c5e9800833f65fd90c1676c610f435a`.
Source directory admission, server settings and logging have separate rules.

The production workspace now reads the captured configuration through
`ifw_persistence::config_yaml`. It exposes the normalized sections, original
byte digest, file encoding and decoding-error flag. A document with encoding
replacements can be inspected. The API requires a lossless decode before
granting an editable value. For an independently identified source installation,
callers can select one of three embedded Unicode profiles. The native Fedora
x64 release library matched 39 shipping reads (13 inputs under all three
profiles) for normalization of extensions, names and related fields.
The offline inputs and original notice are documented in the
[profile guide](../../tools/rust-qa/yaml/text-profiles/README.md).
The comparison in
`artifacts/rust/yaml-assessment/runtime-text-34bd4ad/product-adapter/receipts/result.json`
has SHA-256 `6827885e78560cc414a55e8ae23032a78bb9862235afffbe6e2d06c6ef91d886`.

The shared parser now checks indentation on physical continuations of
double-quoted scalars and on plain scalar content in flow collections. On
Fedora x64 the signed 3.0.4 reader and Rust agreed on all 4,146 generated
inputs in both default ICU and managed invariant modes. In each mode 3,221
inputs produced the expected values and 925 failed parsing. The signed reader
also consumed the existing Rust output in 268 editing and runtime checks.
The comparison in
`artifacts/rust/yaml-assessment/physical-break-indent-34bd4ad/verified.json`
has SHA-256 `e19f7929f692297c3e67cc5a44fb350a9735d5a4888c623e897b37d0f188f773`.
Selecting the appropriate rules for an unknown installation, full runtime
validation and replacing the original configuration remain open.

Twelve of the indentation cases now run in the standard native exchange.
Five must fail typed loading and seven check the resulting text. On Fedora
x64 the larger corpus preserved all 122 originals, passed 522 Rust comparisons
including 366 byte checks, and passed 296 signed C# readbacks. Ten documents
with decoding errors remained read-only. An independent review found that
sources inheriting global extensions each copied every default string. The
reader now shares one immutable list and keeps source-specific overrides
separate. The same signed exchange passed with the revised model.
`artifacts/rust/yaml-assessment/shared-extensions-a957181/verified.json`
has SHA-256 `ab6978d58d44d98af8cdac6276fac4423d58e06b76c7f5c8cc188c6e95199719`.

At `649b970` all four native targets agreed with C# on the twelve
configuration inputs, reopened four recovered profiles and refused the
fourteen damaged donors both at verification and restore. Ubuntu x64 and
ARM64 each passed 126 workspace checks. The hosted Windows ARM64 workspace
passed 118. The native Windows x64 guest passed all 117 runtime tests in its
28 compiled harnesses and the four worker restarts. Its standalone YAML
exchange retained 122 originals. The offline 3 GiB guest shut down with its
base image intact and both temporary overlays removed. The three hosted
results in `artifacts/rust/rw03-yaml-admission-hosted/649b970/verified.json`
have SHA-256 `15f5220f8cd3953dfa13f0d0bad0d624b3f648594cbc214b13ac6469cd9e57d6`.
The x64 guest replay in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-native-yaml/verified.json`
has SHA-256 `12f1df87279083e2707c84b538aa903a81188ff1696bba65626dbfc262577057`.
[Native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46237594956) ·
[Local x64 YAML compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46237594981).

The product can prepare a normalized UTF-8 save from a losslessly decoded
editing model. It returns the original file's SHA-256 with the new bytes.
The writer traverses borrowed fields into a bounded buffer and checks that
the resulting document also fits the reader's limits. The explicit save
expands the original global extensions into per-source lists, as the
shipping writer does. The sealed recovery pair retains the original spelling,
unknown properties, comments and encoding. Applying the settings and replacing
the live file still require complete validation and exclusive ownership.

On Fedora x64 the product emitted 148 original and edited variants from
74 writable configurations. The signed 3.0.4 assemblies read every
variant in editing and runtime modes (296 comparisons) and passed another
72 Unicode and control-character comparisons. Ten documents with decoding
errors and 38 rejected inputs produced no output. The 148 output files also
matched the earlier assessment writer byte for byte. The isolated source,
compiler, signed reader and tests in
`artifacts/rust/rw03-yaml-save-649b970/verified.json` have receipt SHA-256
`a002b06de4342f5503765f6d40313ac18f249db6b95f30c4b6511ea3ea2a1092`.
The [paired native test](../../tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together)
also prepares four edits from its own UTF-8 and UTF-16 originals. On Fedora
both shipping read paths recovered retry values 18 and 19 from the four
new copies. The original and recovery files kept their initial bytes.
An independent replay of these four files used the original signed 3.0.4
Flatpak runtime and assemblies. Its receipt in
`artifacts/rust/rw03-prepare-save-readback/signed-readback/verified.json`
has SHA-256 `7ad92791c92de47c908516bffbfbc476898483bd0dc07a4f699f79b2b2fbc3e2`.

The [shipping apply service](../../src/ImmichFolderWatch.App.Shared/Services/ConfigApplyService.cs)
validates and serializes a runtime copy with resolved paths. The Rust
`EditableConfig::runtime_settings` operation retains the draft spellings,
resolves the source and log paths relative to the explicit profile directory,
and preserves the original file identity on serialization. The runtime model
bounds the total size of the resolved paths. The path strings grant no
filesystem authority. Live publication and restart require the remaining
local, access and writer-ownership checks.

On Fedora x64, four synthetic UTF-8/UTF-16 originals passed through the
runtime editing and serialization sequence. The signed 3.0.4 loader
reopened every output from a different directory and recovered the complete
normalized model. Five additional source path spellings were checked on
that host. The [paired comparison](../../tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together)
retains these checks separately from the original byte-preserving backup.
The signed replay in `artifacts/rust/rw03-prepare-save-readback/runtime-signed-readback/verified.json`
has SHA-256 `a9645cc1f94e7b5feb592963e982187e6ed8b5e531b645ad9b5862faa0d6cec8`.

At `e8543b4` the earlier editing-model saves also passed on Ubuntu x64,
Ubuntu ARM64, Windows ARM64 and the local Windows Server 2025 x64 guest. On each host
the original UTF-8 and UTF-16 generations produced retry counts 18 and 19
in both path modes. The local Windows replay verified all 1,014 returned
files and both C# reads of all four edits. Its receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-prepared-save-e8543b4/verified.json`
has SHA-256 `b0175b2553c49db2b08100fc5af458d75fa25668b6d1748d10bd1e3ff8570e32`.
The independent replay checked all twelve saves from the six hosted ZIPs.
Its receipt in `artifacts/rust/rw03-prepared-config-hosted/e8543b4/verified.json`
has SHA-256 `0dabbc11f5db2534472363d78e18a2c0f7fce01f30d5857f4854e9bc2fa7bceb`.
[Hosted comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46239248481) ·
[Local guest compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46239248495).

The runtime-save comparison now opens `config.yaml` through a held profile
directory, keeps that file open through serialization, and rechecks its
current identity, link count and exact bytes before returning the result.
On Fedora x64 all 18 persistence library tests passed, including an editor
replacing the name with a new file containing identical bytes. The guard
does not acquire exclusive ownership or publish a replacement.

On Windows the runtime configuration adapter queries existing short-name
metadata on the source volume. A missing suffix stays attached to the
expanded existing parent. Canonical extended inputs preserve their original
spelling. A lookup stops at the volume or share root and allows at most 64
native queries per path. The native test records the actual short name
issued by the provisioned volume. [Shipping path normalizer](https://github.com/dotnet/runtime/blob/v10.0.12/src/libraries/System.Private.CoreLib/src/System/IO/PathHelper.Windows.cs) ·
[Win32 metadata lookup](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getlongpathnamew).

At `e933eb4` the clean Fedora workspace passed all 135 tests and all 16
validation steps. On Ubuntu x64 and ARM64, each workspace also passed 135 tests.
Both Ubuntu storage runs verified the original held files, four normalized
runtime saves, five further path spellings and four real C# worker restarts.
The Windows ARM64 workspace encountered a different spelling of its temporary
directory. The product expanded the existing short name and the unit test
expected the original alias. The lexical test now uses a synthetic directory
under the volume root. [Native runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46241041976).

The separate Windows ARM64 storage run completed all four held-file saves.
Both Windows architectures matched the two C# loaders on 13 path spellings,
including a real NTFS alias, a trailing separator, a missing descendant
and a slash-spelled device prefix. On the local Server 2025 x64 VM all 127
workspace tests passed, including the three required short-name observations.
The VM also completed the 122-file YAML exchange. The hosted replay has
SHA-256 `f281047ab91ad2f6880e0db122dc405901b72b6421ab3fca4a0cf32ed57128e0`
in `artifacts/rust/rw03-runtime-paths-hosted/e933eb4/verified.json`.
The local guest replay in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-runtime-paths-e933eb4/verified.json`
has SHA-256 `7164b058d1bf932f4bb5965adc676be67e6ace4d7571849ab6ea70bff4cd780d`.

The product runtime model also checks that watch sources are present and
reports each missing path, unavailable directory and empty extension list
in shipping order. The host supplies directory existence. Runtime validation
uses the per-source extensions after inheritance and normalization.
All six Fedora x64 fixtures matched the complete signed 3.0.4 validator,
including eight ordered messages and two accepted profiles. The six original
configurations retained their digests. The signed comparison in
`artifacts/rust/rw03-watch-source-validation/signed/verified.json` has SHA-256
`41183bf52ab848d7e44cb6deb9b864f56f98ccf467c72c12e382b7240dcdd4aa`.
Source grants for synchronization, server and logging validation, checking
Immich permissions and publishing the configuration still require integration.

At `c792aa0` each of the four native targets also passed all six watch-source
profiles with the exact eight C# diagnostics. The two Ubuntu workspaces each
passed 138 tests. Windows ARM64 passed 131, including the corrected TEMP case,
and the local Windows x64 guest passed 130. Both Windows targets passed all
13 path spellings and the four held-file runtime saves. ARM64 also verified
the three short-name observations across its encrypted SMB 3.1.1 test share.
The replay of the six original hosted archives in
`artifacts/rust/rw03-watch-source-hosted/c792aa0/verified.json` has SHA-256
`f18de8f9e83f952605161e3734f888b2bb42af9ec434a4b21a91e6f9bfd56e3e`.
The local x64 receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-watch-sources-c792aa0/verified.json`
has SHA-256 `7a09fd70235e1f820f25fd2d33a616317e549ea78fddbaccc662e9d16aac2b52`.
[Native workspace and storage results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46241852237).

To prepare the server-settings check, the signed Fedora x64 validator
processed 88 synthetic URLs with HTTP enabled and disabled and 21 synthetic
API keys. The existing Rust transport URL parser and path normalizer made
30 different accept-or-reject decisions across the 176 URL trials. The 21
key decisions matched the shipping whitespace and case-sensitive placeholder
rules. Three accepted keys failed later when encoded as HTTP headers. The
original diagnostics and native comparisons in
`artifacts/rust/rw03-immich-settings-oracle/verified.json` have SHA-256
`85d31b2eb3f102511c18d0ecdb20397df1348d18522fc5becd71f2c76f8b5b3f`.

At `58de610` the native workspace passed 118 tests on each Ubuntu target
and 110 on each Windows target. Each host checked four original approvals
and four same-length replacements. Database, WAL, SHM and prior backup
hashes matched across every refusal where those files existed. The two
case modes produced four valid pairs, four parse or runtime rejections,
and fourteen invalid donors, each refused by verification and restore.
The independent replay checked the compiler archives, source hashes,
C# verdicts, embedded manifest fields, SQLite row IDs and committed WAL
state. The three hosted results in
`artifacts/rust/rw03-config-approval-hosted/58de610/verified.json`
have SHA-256 `cc52ed7372e3806be09e7b4e639111cce8bed2635adc38667fd292cc9a99688c`.
The local x64 guest result in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-migration-config/verified.json`
has SHA-256 `1a62187c804647881668c409d0509d8fecb314e5eb76d2592865891542798ecc`.
The 3 GiB guest shut down and released its slot.
[Three native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46234121623) ·
[Windows x64 workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46234121631/artifacts/15299615593) ·
[Windows x64 storage compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46234121734/artifacts/15299302901).

On Fedora x64 at `34bd4ad` the signed 3.0.4 Flatpak assemblies agreed
with all twelve source-built configuration verdicts. They reopened the
four resulting profiles and read the expected language, account history
and all four SQLite tables, including row IDs. The four worker restart
scenarios passed at the same revision. An earlier run on this checkout
compiled the worker at a later Git revision than its recorded start and
the verifier rejected those assembly identities. An interrupted retry
produced a partial result. The completed run in
`artifacts/rust/storage-native/config-34bd4ad-recovery/result.json`
has SHA-256 `c5ae915962ce2918f1fedb12d6283c0ffdac40119bb49c7083a1f2d7d74cd0e3`.
Its signed readback at
`artifacts/rust/rw03-config-approval-signed/native-34bd4ad-01/verified.json`
has SHA-256 `6a81932f2ff0eeb24f69d293ec7237878f30eface4cd41388275625b64eb1c3f`.
The local workspace passed 118 tests at this clean revision.

At `41f4c91` the native Fedora x64 workspace passed 115 tests. Nine cover
the paired recovery API. The Linux-only case uses a second SQLite process
to verify that refusing a configuration hard link to an already reserved
database preserves the first writer's reservation. Each of the four product
dependency graphs matched its reviewed source archives and 62 original notices.

The exact Fedora build produced four verified pairs in the two path case
modes. The packaged configuration and database readers from the signed Linux
x64 3.0.4 Flatpak reopened copies of all four original Rust results. They
read the same languages, sources, mapping sizes and account histories as the
source-built reference. Every resulting table and row ID matched that run.
The observer reverified the OSTree signature, the bundle digest and the
loaded product assembly. The result under
`artifacts/rust/rw03-paired-signed-41f4c91/native-01/verified.json` has
SHA-256 `c775042138b3ca27cb14b5eba195a84da2a146655ea5cddf38ac3e8b7dc1b009`.

Four Fedora runs terminated the initializer after it published the manifest
and before SQLite could commit. The original v0 database kept its rows and
row IDs. A second trial limited the restoring process to 4,096 bytes per
file. The YAML copy completed, the staging database retained the first 4,096
original bytes, and the final database name was absent. A fresh destination
restored both files. The 3.0.4 C# reader then opened a separate copy from
each trial, recovered the original pending timestamp repair and backfilled
the expected history. The original backups remained byte-identical. See
`artifacts/rust/rw03-recovery-native-pilot/interruption/native-02/result.json`
(SHA-256 `dc2c12bd76fea18294d7527d504d8106cb63f5ddf85418dcc0ad6f7bce340934`)
and its sibling `shipping-readback.json`
(`2501786f7506c2acd3e8ed0041ee25a3d90ac1f3caaaeb9e5c9f8b73a2740148`).
Another trial imposed the limit during the initial backup of a large
configuration. The database snapshot survived, the configuration copy was
partial and the verifier refused the directory without a manifest. Its
receipt under `artifacts/rust/rw03-recovery-set-tests/loss-41f4c91/result.json`
has SHA-256 `8c32b98cd04523c3a89e7e7a204c0d550c87ab4fe7629affbf7f7537d19c3558`.

A separate Fedora admission experiment at the same revision compared 14
configurations with the signed 3.0.4 configuration loader and validator.
Two valid BOM-marked inputs reached the paired backup with their original
bytes. An absent file, an empty file and an explicit YAML null produced
distinct startup or loader outcomes. A nonnumeric retry limit failed during
parsing. A numeric zero could be edited but failed runtime validation.
The private prototype also detected a configuration replaced after validation
by comparing its expected digest with the bytes admitted for backup. The
twelve unsuccessful cases preserved the v0 database. The run under
`artifacts/rust/rw03-config-admission-41f4c91/result.json` has SHA-256
`d7fbac292c7d3e9cdca1f2d52f45ef738ff6cceb74952d328ff5ede24a6b71ea`.
Product adoption still requires the reviewed YAML graph, native casing
inputs and runtime validation of paths, URLs and numeric settings.

An isolated copy of the product workspace subsequently compiled the assessed
YAML reader and the existing SQLite library together from reviewed offline
sources. Across the four target resolutions the union added 17 pinned
archive versions. The audit verified 48 original archives and 103 original
notice files. The actual Fedora x64 compiler used all 47 registry packages
in its target graph, including build-time procedural macros. The consumer
decoded the UTF-16LE fixture and refused the mistyped retry setting.
`artifacts/rust/rw03-config-product-graph-41f4c91/result.json` has SHA-256
`4228a138e1617d6298b9e4cab4ec57b4cd5aeff074f4eae8291797595547775a`.
The product branch still uses the original persistence graph.

At the same revision the [hosted native comparisons](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229948803)
passed on Windows ARM64 and Ubuntu x64/ARM64. Each Ubuntu runner passed
115 workspace tests and Windows ARM64 passed 107. On every target Rust
restored four pairs, C# opened each one, and both entry points refused
all fourteen damaged or mismatched donors. Independent replay read the
original databases and WALs, the two file hashes for every restored profile
and the shipping observations. Its report at
`artifacts/rust/rw03-recovery-hosted/41f4c91/verified.json` has SHA-256
`d1802206757eb5098d60512d89a94ebbbf272a9461206640bf0d2fc0f6ea94c7`.
The local Windows x64 VM passed 107 workspace tests, the same four
restores and fourteen negative cases using the original
[workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229948780)
and [storage compilers](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229948702).
It shut down and released its 3 GiB slot. Its independent receipt at
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-recovery-set/verified.json`
has SHA-256 `6303e41ef482c3f596f3ccaa4f917264dbe13f3d951ae6459d88ea5a4ab8b430`.
The [Rust CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46229952341)
analyzed 52 active sources in the Linux configuration and 53 in Windows.
Both completed 40 queries with zero alerts and zero analysis errors.

The ordinary Windows compiler initially rejected the updated first-party
filesystem sources against its previous index. At `84d31f7` both Windows
indexes bind the three changed files to the four-target Fedora selection.
The original package graphs, source archives and notices reproduced exactly.
The [ordinary Windows ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46230889660)
subsequently built and exercised the combined program and editor. The same
ARM64 window became visible again after Close and Open. The storage program
reopened the SQLite value and rewound all five upload bodies. The original
compiler and runtime archive replay under
`artifacts/rust/rw03-ordinary-84d31f7/verified.json` has SHA-256
`e81186b6b929377d3a5798b98a652804d2f487949da9182368a2ae58bf654ed1`.
The two original index comparisons are recorded in
`artifacts/rust/rw03-ordinary-84d31f7/selection-verified.json`
(`8d40da3c0d96ae344713ea0c49ee2974592296702f8d41a4698bb6505ab0f035`).

The local Windows x64 guest ran both executables from the
[same-revision compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46230889689).
The combined executable reopened its SQLite value and retried all five
upload bodies from the held files. The ordinary editor and its wgpu control
showed 209 and 177 changed pixels respectively. All 156 observed GDI mesh
transfers completed. Both windows and workers exited, the original desktop
was restored and the isolated 3 GiB guest shut down. The independent replay
at `artifacts/rust/local-windows-server-2025-x64/20261129/ordinary-dual-84d31f7/verified.json`
has SHA-256 `e215bee246252388342bb36aa74401876e2f32ab8d529a4f7637d18bd583b3ae`.

### RW-03 local Save and Apply validation

The Rust persistence crate evaluates the normalized server URL and API key
before watch sources, numeric settings and logging. It returns typed errors
in the shipping editor's display order. For HTTP the explicit opt-in takes
precedence over the credentials, query, fragment and path checks. An
unresolved URI returns an error before the caller probes watch directories.
The URI reader inspects text locally and produces a settings diagnostic.
Live server access and exclusive replacement of the active profile remain open.
[Shipping validator](../../src/ImmichFolderWatch.Core/Configuration/AppConfigValidator.cs) ·
[Rust validator](../../rust/crates/ifw-persistence/src/config_yaml/local.rs) ·
[Native fixture](../../tools/rust-qa/storage/README.md).

The original Windows x64 MSI and the signed Linux Flatpak supply the 3.0.4
reference libraries. On the local Windows x64 guest both libraries agreed on
all 373 observations from 88 URLs in four modes and 21 API keys. Comparison
with Linux found one platform-specific spelling. For `/fixture/api` the Linux
validator reports a disallowed scheme and Windows reports an invalid absolute
URL. Both reject the setting. The local VM receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-immich-settings-reference/verified.json`
has SHA-256 `597cc8b671c1c12352c2daf17210b90d88b0ac5259a82a4242f93023893add5a`.
The Fedora comparison of 21 key and 11 logging settings in
`artifacts/rust/rw03-local-key-logging-7220ea7/final/verified.json` has SHA-256
`f61e39dd053bc4f5052237529465d26e21006699983ad7afd794c60010abbdf9`.

The signed Fedora x64 comparison passed all 14 full configurations, including
one draft with 13 ordered diagnostics. The paired recovery trial retained its
four generations and all 14 damaged-donor refusals. The signed replay in
`artifacts/rust/rw03-local-settings-native-5197125/paired-02/signed-verified.json`
has SHA-256 `ccfae3ded082b1e0e9b859d44f76dca38f71bc6704b2b316209dd002e72bcca2`.
An additional 396 UTF-8 and percent-encoded path cases used the same original
validator. Both readers accepted 276, returned the API-path diagnostic for
108 and the query diagnostic for 12. The receipt in
`artifacts/rust/rw03-local-settings-native-5197125/iri-01/result.json` has
SHA-256 `5719e45eac362414399430a5bb43398cfca97d2ed373938854c9e4779d66c3ca`.

At `9141965` the native Fedora x64 workspace passed 151 tests and all 16
validation steps with clean product sources. The ordinary Rust executable and
the signed 3.0.4 loader agreed on all 176 normalized URL settings from 88
spellings with both HTTP policies. A further 138 path comparisons passed on
the same executable. The full
[reproduction](../../tools/rust-qa/config-validation/README.md#normalized-server-url-diagnostics-on-linux-x64)
in `artifacts/rust/rw03-server-uri-comparison/final-01/verified.json` has
SHA-256 `7fd5a81a64ab0db565fc8cfcddfbb46c1665f7880eb6c32962c1f371681f1a6c`.
A separate host-name comparison exercised 74,319 Unicode strings. Rust
returned a matching diagnostic for 73,888 and explicitly deferred 431.
In 5,033 other host and port spellings Rust returned 2,840 matching verdicts
and deferred 2,193. The integrated comparison has SHA-256
`04c7524d5fc5b3def70b2c4133666f6e4756ee0fa6033e9d82c96c05f916d4e8`
in `artifacts/rust/rw03-server-authority/integrated-result.json`.
Support for the deferred forms, including extended IPv6 syntax, remains open.

At `854bbdd` both Ubuntu architectures, hosted Windows ARM64 and the local
Windows Server 2025 x64 VM passed all 14 complete settings profiles. The
Ubuntu workspaces each passed 151 tests, Windows ARM64 passed 144, and the
local Windows x64 VM passed 143. All four targets also exercised the four
restored configuration/database pairs. The hosted archive comparison in
`artifacts/rust/rw03-local-settings-hosted/854bbdd/verified.json` has SHA-256
`362c036417d2cb5da77d439ebcc1eaa1bc5df5b376163f168ce248a8553b946b`.
The local guest matched all 176 Windows URL diagnostics and passed the
122-file YAML exchange. It shut down and released its 3072 MiB after the run.
Its receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-local-settings/verified.json`
has SHA-256 `a712da4dad6b31ddcfe4d97aa569f52fc44976e01d886d1af189e89e5279f75f`.
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46246098402) ·
[Local guest procedure](../../tools/rust-qa/windows-local/storage.md).

#### Blocking messages from the access check

At `36a59dc` the Rust Immich adapter preserves the URL and key outcomes, the
permissions summary and the individual permission rows returned by an access
check. Its message iterator reports a failed URL and key first, followed by
each failed required permission in input order. An unchecked result can also
yield an empty list. Save and Apply must obtain a fresh result for the
normalized draft before using these diagnostics to decide whether to write.
[Shipping apply sequence](../../src/ImmichFolderWatch.App.Shared/Services/ConfigApplyService.cs) ·
[Rust result type](../../rust/crates/ifw-immich/src/access.rs).

On Fedora x64 all 1,280 synthetic result objects produced the same 695 messages
as the original signed 3.0.4 libraries, including duplicate and empty
permission labels. Both implementations skipped the same 25 blank characters
when checking failure messages across all 1,112,064 Unicode scalar values.
The comparison in `artifacts/rust/rw03-immich-blocking-errors/product-01/verified.json`
has SHA-256 `cbb8b06a3909a7604d30baee8cf8dfe28d6b57a00f27f8ea48b0ea4dc07d4345`.
The trial evaluated in-memory results. Issuing the access check and connecting
its result to the live writer remain open.

The `e90fa6a` native workspaces added the same three result-model tests on all
four targets. Both Ubuntu architectures passed 154 tests, Windows ARM64 passed
147 and the local Windows x64 VM passed 146. Each set contains all tests from
`854bbdd`. The original hosted archive comparison in
`artifacts/rust/rw03-access-workspace-hosted/e90fa6a/verified.json` has SHA-256
`12e89c2a1beedf64f4a1145d7c0af6a51ce78cdc76f8177c992e57d608a4e6e5`.
The local guest shut down after all 28 original test executables passed.
Its receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-access-e90fa6a/verified.json`
has SHA-256 `1900b6bcc2543aac381f67baa9d4b51987c0841473119ee90feae201e710ddf6`.
[Native workspaces](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46247512314) ·
[Windows x64 compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46247512368).

#### Reachability and first key check on the apply draft

At `0b5bdc7` the product starts the connection check on the same immutable
draft that passed local validation. Album names and synchronization modes
across its normalized watch sources determine which permission rows are
required. A local settings error stops before the first request. A URL or key
failure returns diagnostics for that draft. An inconclusive key requires the
shipping fallback. A recognized key still requires the individual permission
checks, including when the album route returns HTTP 403.
[Product entry point](../../rust/apps/immich-folder-watch/src/lib.rs) ·
[Read-only request sequence](../../rust/crates/ifw-immich/src/access/connection.rs).

The signed Linux x64 3.0.4 libraries supplied 54 synthetic cases for the
reachability and first key decisions, with 90 in-memory GETs. The observer
stopped 15 cases at the transition to further requests. Separately, all 52
permission results matched the original ten rows and their ordered messages
for all four combinations of album and synchronization requirements.
The original public checker can report a URL failure after cancellation.
The Rust entry point returns a distinct cancellation outcome so an abandoned
draft cannot supply the next check's diagnostics.
The local receipts are `artifacts/rust/rw03-get-decision-oracle/trial-02/verified.json`
(SHA-256 `4c5deb61b54e30ed7347ca92098400caaec6534f99d4a425333caf4e27b7eb4d`)
and `artifacts/rust/rw03-immich-permission-requirements/run-02/verified.json`
(SHA-256 `a2bb1ba3a8b1d140a93e76b9d2f6bc33ccee6e8e0134957a1201172972126da1`).

On Fedora x64 the reviewed HTTP client passed 13 synthetic wire scenarios.
The isolated peers observed 22 GETs with the expected path, user agent and
key. The redirect target received no connection, the untrusted TLS peer saw no
HTTP request and a 64 KiB diagnostic returned while the peer held the body
open. The response reader also agreed with the signed reader on 312 cases
and six raw HTTP headers. Credentials reflected in diagnostics are withheld.
Transport failures use bounded, credential-free messages. Control characters,
queries and fragments in the configured API base are refused by this adapter.
Some locally accepted host spellings also require further URI support in the
HTTP adapter, including a numeric final DNS label and IPv6 zone identifiers.
[Native wire comparison](../../tools/rust-qa/realtime/README.md#settings-connection-check) ·
`artifacts/rust/rw03-immich-access-body/verified.json`
(SHA-256 `d62832627456d0f96b158e65b7e8b1a6eccacc4bd67ef1278316d37da703fc66`).

At `10129734` the packaged Linux worker also reached the correct link
using a saved numeric interface index after the interface names changed.
The signed .NET connection action and Rust agreed on both HTTP and HTTPS.
A fresh worker reopened the uploaded photo without a duplicate. The
Windows scoped network result remains open.
[Package, two-link comparison and GNOME first launch](../status.md#ipv6-connections-using-a-saved-interface-index).

At `2c104c74` the packaged Linux worker reached a link-local IPv6 address
with a named interface. Two private interfaces used the same address
and port. For each profile the original .NET client and the Rust worker
reached only the selected peer, over both HTTP and HTTPS. The persisted
upload survived restart. Numeric indices, scoped endpoints on Windows and
forwarding a scoped endpoint through a proxy remain outside this result.
[Source, package and native results](../status.md#linux-ipv6-link-local-addresses-on-a-named-interface).

The frozen Fedora transport run passed its compiler, source audit, format,
30 unit tests, Clippy, release build, 13 access scenarios and 76 existing
transport scenarios. Every first-party file in its source receipt matched
`0b5bdc7`. The receipt is
`artifacts/rust/realtime-assessment/apply-connection-0b5bdc7/result.json`
(SHA-256 `0d3468ced670186903c2a00936032ee72d0116b5c86fd76ed4aea2cfe235730a`).

A separate Fedora x64 process linked the product apply entry point and the
HTTP client against the same Rust connection library. It opened UTF-8 and
UTF-16 profiles from different directories. Two private TLS peers observed
two and three GETs, respectively, with their own key and API path. A third
profile failed local validation and its listener received no TCP connection.
Each result remained bound to its original draft. The trial preserved all
three original YAML files.
[Reproduction](../../tools/rust-qa/config-validation/apply-connection/README.md) ·
`artifacts/rust/rw03-apply-loopback-build/final-run/result.json`
(SHA-256 `7b8f73cf9db48520f57a55848b0fe9084950b4c960ac5924802d5b0ae7654b6d`).

The signed 3.0.4 public checker opened three TCP connections and sent zero
HTTP bytes with a synthetic non-ASCII key. The ASCII control sent two GETs.
The Rust HTTP adapter rejects a non-ASCII key before opening a connection
and returns the original request-header diagnostic. The signed receipt is
`artifacts/rust/rw03-access-header-oracle/trial-02/verified.json`
(SHA-256 `6b0d6cde1a1c9b56a8ed29f62f084531f964541d1f960430aee88c451fea062a`).

At `0e4eda9` the clean native Fedora workspace passed all 166 tests and 16
validation steps. The transport passed 30 unit tests, all 14 access scenarios
and 76 existing transport scenarios. The extra case sent zero TCP and HTTP
traffic and produced the original non-ASCII header diagnostic. The joined
local receipt is `artifacts/rust/rw03-access-connection/native-final-local.json`
(SHA-256 `be7519ef6779f0beddf418f9370a5c937d8f03131c52cb3f790e57b6eca70571`).

An isolated application build at the same revision resolved the original
sources together in a single Cargo graph. The existing reviewed directory
supplied all 173 registry archives. On Fedora x64 the same three-profile
trial passed with this executable. The other three target graphs were
resolved offline. Exposing the HTTP adapter in the ordinary product build
remains an integration step. The comparison is recorded in
`artifacts/rust/rw03-ordinary-https-library/0e4eda9e64d644699b9fa6640b8da24c55e26072/verified-wire.json`
(SHA-256 `9768c19b855bf4b4472892b66dea75ee3833d4b4bc84382dbc499d92ab92554a`).

All four native targets ran the product workspace and the real transport at
`0e4eda9`. The two Ubuntu architectures each passed 166 workspace tests and
76 transport scenarios. Windows ARM64 passed 159 workspace tests and the
local Windows Server 2025 x64 guest passed 158. Both Windows targets passed
24 transport unit tests and 53 transport scenarios. All four peers observed
the same 22 GETs in 14 access cases, including zero requests for the non-ASCII
key. The local guest also passed 16 system-proxy cases, restored its original
settings, exchanged the 122 YAML fixtures with C# and shut down. Its receipt
is `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-connection-0e4eda9/verified.json`
(SHA-256 `6bf4b174fd39b815f4f4e182647f9835a7ba889eb0b97da0f4eda3e9cc03921e`).
[Native workspace jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46251014311) ·
[Native transport jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46251014257) ·
[Local Windows compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46251014271).

The nine original hosted archives for the workspace and transport matched
their GitHub artifact digests at `0e4eda9`. At `0945fc4` the Python TLS
test peers gained an explicit TLS 1.2 minimum. The same 14 settings cases
and all transport scenarios passed again on both Ubuntu architectures and
Windows ARM64. CodeQL reported no new alerts in the PR diff after analyzing
the updated Python fixture.
[Hosted TLS repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46252468868) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46252470430).

The local Windows x64 guest repeated 24 unit tests, all 14 access cases and
all 53 other transport cases from the matching compiler archive. Both test
server contexts reported TLS 1.2 as their minimum at runtime. The guest
shut down and released its memory. Its receipt is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-tls-0945fc4/verified.json`
(SHA-256 `1e11986f99a3bdebd82b4d81db4cce48657e12ff0c58020cd0d1aeb3ae42299e`).
[Windows compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46252468678).

The [key fallback](#shipping-api-key-fallback) now runs in the ordinary Rust
check. Individual permission requests, applying their result in the editor,
configuration replacement and worker restart remain open.

### Ordinary HTTP adapter for Save and Apply

The normal Cargo application exports `check_apply_connection_http`. It checks
the draft locally, builds a client using that draft's URL, API key, scheme and
the OS trust settings, and returns the connection result bound to the same
immutable draft. The default build uses HTTP. The separate Realtime probe
uses the same library with its WebSocket feature enabled.
[Application entry point](../../rust/apps/immich-folder-watch/src/lib.rs) ·
[Native adapter](../../rust/crates/ifw-http/src/lib.rs).

On Fedora the ordinary integration executable read a UTF-8 and a UTF-16 YAML
draft. The private peers observed two and four authenticated GETs respectively.
An invalid retry setting on a third draft produced zero TCP connections.
The test compared the original bytes of each YAML after the check. Both
reachable drafts still required permission checks. The archived executable
also passed under an isolated Python observer. Its result SHA-256 was
`9ca7f660ecf8f384ecb19ce6b05a60218fe6bc1f9a18e28907ef25986853ed33`.
The Fedora Realtime probe passed its original 30 unit tests, 14 access cases
and 76 transport cases after the move. The workspace source check resolved
the ordinary and optional feature sets for all four targets and compiled
the application offline from a fresh directory on Fedora. All 18 steps of the
native Fedora workspace driver passed, including 183 Cargo tests and the
explicit TLS run. CodeQL extraction accounted for all 87 tracked Rust files
in both the Linux and Windows configurations. The combined desktop compiler
inputs matched all 20 original files when regenerated with this adapter.
[Native peer procedure](../../tools/rust-qa/config-validation/apply-connection/README.md) ·
[Locked source and notice review](../../tools/rust-qa/workspace-http/review.json).

The clean Fedora run at `6789414` passed all 18 steps and 183 workspace tests.
Both native Ubuntu architectures also passed the ordinary TLS test with 2/4/0
authenticated GETs across the three drafts. The three hosted transport programs
matched all 14 GET scenarios. Each Ubuntu target passed 30 transport unit tests
and 76 wire scenarios. Windows ARM64 passed 24 and 53 respectively.
[Native workspace runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46254986730) ·
[Native transport runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46254986659).

The first Windows ARM64 workspace at that commit resolved its sources. Its
dependency check could not start the checkout's `rustc.exe`. The run stopped
before the application TLS test. The original Windows CodeQL report identified
two fixed test passwords and two dereferences of the output pointer from
the IP Helper API. The Linux scan also reported fixed test nonces and the
MD5 and SHA-256 calculations for the negotiated HTTP Digest response.
The adapter reads credentials from the selected proxy URL and calculates
the response in memory. When a proxy offers both algorithms the adapter
prefers SHA-256. Captured challenges and responses on an unencrypted proxy hop
can expose weak passwords to offline guessing. The signed 3.0.4 comparisons
include proxies offering either algorithm independently.
[Native proxy comparisons](rw02-linux-basic-proxy.md#digest-for-explicitly-enabled-http-origins) ·
[HTTP Digest protocol](https://www.rfc-editor.org/rfc/rfc7616.html#section-5.7).

[Windows workspace and compiler logs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46254986730) ·
[CodeQL report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46254990259).

The local Windows Server 2025 x64 guest at `6789414` passed 170 tests across
32 workspace executables, 14 access cases, 53 transport cases, 16 system
proxy cases, and the 122-file YAML exchange. The storage readback verified
1,204 files. The interactive import of the temporary public CA timed out in
two trials. Both trials verified its absence afterwards. The guest shut down
and released its 3072 MiB. The local receipt is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-http-apply/verified.json`
(SHA-256 `e652651258ba7fdc35c8fc46800b83b6118f1c370f2dce28eab607bbbdae1fbd`).

At `9a96660` Fedora and Ubuntu x64 and ARM64 each passed 183 workspace
tests and all 18 native steps, including the same 2/4/0 application trial.
Each Ubuntu transport program passed 30 unit tests and 76 wire cases. Windows
ARM64 passed 24 unit tests and 53 wire cases. Each of the three transport
programs passed all 14 API access scenarios. The Windows ARM64 workspace
start succeeded with its pinned compiler. Clippy then stopped on an unused
URL import in the ordinary Windows build before the test for an untrusted
issuer. The import is needed by the Linux and Realtime configurations.
Limiting the import to those two configurations cleared the original Clippy
diagnostic for both Windows target architectures in the isolated module check.
The four ordinary target selections and both Windows source indices
reproduced the previously archived inputs.
[Native workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46256791324) ·
[Transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46256791349).

The local Windows x64 guest ran 170 workspace tests at `9a96660`. The
disposable Windows account confirmed the exact public certificate on import
and removal. The valid application drafts sent two and four authenticated
GETs. The locally invalid draft opened zero connections. In a separate
trial the Windows verifier refused an unknown issuer on all three TLS
handshakes before any HTTP request. The guest passed 24 transport unit
tests, 14 access cases and 53 Realtime scenarios. Its separate WinINet
system-proxy test stopped at the HTTP wildcard bypass. In a repeat that
case passed with 13 direct requests and zero proxy connections. The repeat
record ends after the HTTPS bypass case. The next scheduled case was the
HTTPS wildcard bypass. Its outcome and the source of the extra proxy
activity in the first run are unknown. Both runs verified restoration of
the original proxy settings. The guest shut down and
released its 3072 MiB. The original local result is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-http-guard-9a96660/verified.json`
(SHA-256 `1afca9c1cb6bac77cae63e1e33f8a053e2a67bee009db53b8dbcf47253a4265a`).

At `fdd1daa` the corrected import passed on the native Windows ARM64
compiler. All 18 workspace steps passed, including 171 regular tests and
the separate ordinary application trial. The peer recorded three ClientHellos,
three unknown-CA alerts and zero authenticated requests. The new issuer
was absent from the Windows root store before and after the trial. Fedora
and both Ubuntu targets repeated all 183 workspace tests and the successful
2/4/0 application TLS trial. Realtime passed the 14 access cases with
22 requests on Windows ARM64 and both Ubuntu targets. The three programs
also passed their respective 53 or 76 transport scenarios.
[Workspace and original Windows ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46257896564/artifacts/15309580469) ·
[Native transport run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46257896665).

The local Windows x64 guest at `fdd1daa` passed 170 workspace tests, both
ordinary TLS trials and all 16 Windows system-proxy cases. The two valid
drafts sent two and four authenticated GETs. The invalid draft opened zero
connections. The peer with an unknown issuer recorded three TLS alerts and
zero HTTP requests. The disposable account confirmed the matching certificate
on both import and removal. The final checks confirmed removal of that CA
and restoration of the Windows proxy settings. The same guest also passed
24 transport unit tests, 14 access cases and 53 Realtime scenarios. Its
original report is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-http-native-fdd1daa/verified.json`
(SHA-256 `a7c1d0cf4c0b733313e02c311399f8d12735b12a2bfd1ff2d8c4dc1a60cc9772`).
[Windows x64 compiler archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46257896577).

#### Linux Digest proxy findings

At [f4ddaad9](#hosted-checks-at-f4ddaad9), the two downloaded
reports matched the checked source and the Linux findings persisted.

At [3f704e5f](local-da922da4.md#hosted-checks-at-3f704e5f), both
reports matched the 254 source files. Windows passed and Linux
reported the same two open findings.

At [089b679d](local-089b679d.md#codeql-coverage) both reports
matched all 254 files. Windows passed and Linux reported both
Digest findings again. Both remain open.

The [fcdb686f scan](local-04b07ae3.md#repeat-codeql-scan-at-fcdb686f)
verified all 254 file hashes on both targets. Windows passed
after the coverage correction. Linux still reported both findings.

At [04b07ae3](local-04b07ae3.md#codeql-coverage) both findings
remain open. The separate Windows coverage failure stopped the
reader before it produced a summary. Recheck both targets with
the corrected Linux-only module list.

At [d20952e9](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273533258)
and [2017a1af](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269368124)
both reports matched the Rust trees and 253 source hashes each.
Each platform completed 40 queries. The Linux gate failed on the
same two findings at lines 28 and 29 of `digest_proxy.rs`. Windows
reported zero findings.

At [44fb4fa4](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51203857901)
and [64c50e92](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51198634759)
both reports matched the SARIF checksums and all 252 source hashes.
Each platform completed 40 queries. The Linux gate failed again at
lines 28 and 29 of `digest_proxy.rs`. Windows reported no results.

At [98cc6afe](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51188250791)
and [8d2c576b](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51182381552)
both SARIF reports matched their source trees and all 252 file
hashes. Each target completed 40 queries. The Linux proxy findings
at lines 28 and 29 remain open. Windows reported zero findings.

At [0e273981](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51173638969)
and [76e3fe8e](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51179033442)
both platforms completed 40 queries. Each report matched its SARIF
digest, Rust tree and 252 source hashes. Linux again reported
`rust/weak-sensitive-data-hashing` on lines 28 and 29 of
`digest_proxy.rs`. Windows reported no alerts. The compatibility
requirement and the release gate remain unchanged.

At [844d7f7e](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51160846063)
the [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51160846063/artifacts/17592525403)
still reports `rust/weak-sensitive-data-hashing` on lines 28 and 29
of `digest_proxy.rs`. The [Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51160846063/artifacts/17589704755)
had no findings. Both completed 40 queries. The archive and SARIF
digests, trees and 252 source hashes per platform matched. The
application sources are unchanged from `38ed921d`.

At [25cf97dd](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51147247311)
the [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51147247311/artifacts/17587040758)
still flags lines 28 and 29 of `digest_proxy.rs`. The
[Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51147247311/artifacts/17586206783)
has no alerts. Both analyses completed 40 queries. Each report matched
its SARIF hash, Git tree and 252 source hashes. The Rust tree was
unchanged from `107e3955`. The gate remains open under the
[proxy compatibility decision](../project.md#m-rust-implementation-20261114).

At [c75ceba3](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51110379159)
both reports matched the Rust tree, all 252 source hashes per target
and their SARIF digests. Both completed 40 queries. The
[Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51110379159/artifacts/17570183305)
had no findings. The
[Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51110379159/artifacts/17571555442)
still reports `rust/weak-sensitive-data-hashing` in `digest_proxy.rs`
at lines 28 and 29. The gate failed. The
[compatibility decision](../project.md#m-rust-implementation-20261114) is unchanged.

At [0a77dce0](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51105372675)
the [Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51105372675/artifacts/17567289721)
passed with zero alerts. The [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51105372675/artifacts/17567243758)
still reports both Digest findings at lines 28 and 29. Each ran
40 queries. Both Rust trees and 252 source hashes per target matched
Git. The SARIF SHA-256 values were
`027231e7f2b2807a51a20eb4b835d972541b9db07e31a5ceb2ef5d1dc567d33d`
on Windows and
`f2103f6c574bb172be0d99440c707413c99fa5029bf3c8db7f65ce0fb5f8f54d`
on Linux.

At [20c5c34d](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096082563)
both targets completed 40 queries and matched 252 source hashes each.
The [Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096082563/artifacts/17563208075)
passed with zero alerts. The [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096082563/artifacts/17564177486)
failed on `rust/weak-sensitive-data-hashing` in `digest_proxy.rs` lines
28 and 29. The SARIF SHA-256 values were
`7b0801e3c1fc3b1df58cc8020cfc4738e8424d1d29e1a36418c89ce5ca1bf181`
on Windows and
`802c2a753bec9ec3de44d81f3602b984e742b7b7f7cd1c166ca4aa928003a120`
on Linux. Keep the compatibility decision and both findings visible.

At [c4612411](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088325437)
the [Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088325437/artifacts/16666097871)
passed with zero alerts. The [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088325437/artifacts/16665837268)
failed on the same two open findings at lines 28 and 29 of
`digest_proxy.rs`. Both ran 40 queries. All 241 source hashes per target
matched Git. The verified SARIF SHA-256 values were
`06aedb8dc69dfa103c981380ac1295b42b714d4a855441f5e9e85338ea8e8f07`
on Windows and
`43ea1aa78d7b49d84fa3c890880587ed9cce331c19a56153f82562804df2c064`
on Linux.

At [25221fec](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085531970)
the [Windows analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085531970/artifacts/16664567395)
passed with zero alerts. The [Linux analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085531970/artifacts/16664786455)
failed on the two open Digest findings in `digest_proxy.rs` at lines
28 and 29. Both ran all 40 queries without analysis errors. Both
SARIF digests, the Rust tree and 241 source hashes matched. The
[compatibility decision](../project.md#m-rust-implementation-20261114) still applies.

At [db0ade09](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082292381)
the [Windows result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082292381/artifacts/16663144754)
passed with zero alerts. The [Linux result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082292381/artifacts/16663771633)
failed on the two open Digest findings in `digest_proxy.rs` at lines
28 and 29. Both targets completed 40 queries. Both SARIF digests,
the Rust tree and all 241 source hashes matched. The
[compatibility decision](../project.md#m-rust-implementation-20261114) is unchanged.

At [5f8f3644](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077909637)
the [Windows result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077909637/artifacts/16661252737)
passed. The [Linux result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49077909637/artifacts/16661588359)
failed on the two existing Digest response findings at lines 28 and 29.
Both analyses completed 40 queries. The SARIF digests, Rust tree and
241 source hashes matched. The [compatibility decision](../project.md#m-rust-implementation-20261114)
still applies.

At [6fb3f711](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075582503)
the [Windows result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075582503/artifacts/16660835550)
passed. The [Linux result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49075582503/artifacts/16660328376)
reported the two open Digest findings only. Both SARIF files and the
241 source hashes matched. All 40 queries completed per configuration
without analysis errors. The Linux gate still failed.

At [b97c7ae0](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072755748)
both analyses matched 241 source hashes and completed 40 queries
without analysis errors. The [Windows result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072755748/artifacts/16659077726)
covered 215 active files and skipped 26 with zero alerts. The
[Linux result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49072755748/artifacts/16658744737)
covered 216 active files and skipped 25. Only the two
`rust/weak-sensitive-data-hashing` alerts for the MD5 and SHA-256
responses remained. The Linux gate still failed. The existing
[compatibility decision](../project.md#m-rust-implementation-20261114) leaves both
findings open. Neither target reported a cleartext URL.

At [9c2f5565](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067676108)
the [Linux SARIF](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067676108/artifacts/16657372535)
named all 241 files but counted one extraction error at the Windows
alias assertion in `successor.rs:1040`. It reported both Digest hashes
and no cleartext URL finding. The [Windows SARIF](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49067676108/artifacts/16656889255)
matched all 241 sources and completed 40 queries with zero alerts.
Both jobs failed with a type inference consistency diagnostic.
Require a new complete scan before comparing security results.

At [63f54660](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065233190)
the revised memory allowance let both scans complete 40 queries over
241 verified sources. The [Linux result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065233190/artifacts/16655474634)
reported the two protocol hashes and one synthetic HTTP target. The
[Windows result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49065233190/artifacts/16656780072)
had no findings. Both SARIF files and source hashes matched. The test
at `6000d688` now requires both attempts to reach the proxy and a
separate listener to receive no direct connection. All 52 HTTP tests
passed in an isolated loopback namespace. Recheck both reports on the
next revision. The production Digest compatibility decision stands.

At [`182d21a4`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001738053)
both configurations completed 40 queries over 240 files. The Rust tree
and both SARIF hashes matched their receipts. The
[Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001738053/artifacts/16628368978)
had no findings. The [Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001738053/artifacts/16629548474)
had the same three results and line fingerprints across the two rules
listed below. The Linux gate still fails. The compatibility decision and
the prior loopback observation stand. No rule or finding was suppressed.

At `cf96c667` the [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994764883)
covered 240 Rust source files and ran 40 queries per configuration without
analysis errors. Both retained SARIF hashes and Rust trees matched the
reports. [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994764883/artifacts/16626175392)
reported zero alerts. [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994764883/artifacts/16625899324)
failed the gate with three alerts across two rules.

- The two `rust/weak-sensitive-data-hashing` alerts point to
  [MD5 and SHA-256](../../rust/crates/ifw-http/src/digest_proxy.rs#L28-L29)
  in the Digest protocol. Both remain supported and open for review.
- The `rust/non-https-url` alert at [request construction](../../rust/crates/ifw-http/src/transport.rs#L493)
  traces to the explicit HTTP target in a [Linux proxy replay test](../../rust/crates/ifw-http/src/transfer_tests.rs#L246).
  The test uses a synthetic key, a reserved invalid destination and a
  loopback proxy to challenge and replay an identical multipart request.
  Running `proxy_auth_int_replays_the_exact_multiblock_multipart` alone
  under `strace -f -e trace=connect,bind` passed. One bind and both
  connection attempts used only `127.0.0.1`. The alert remains visible.

At `a2a725f` both CodeQL configurations covered 120 Rust sources and ran
40 queries with zero analysis errors. The Linux results at lines 28 and 29
of `digest_proxy.rs` matched both original fingerprints. Windows reported
zero findings. Both Digest algorithms stay supported and the two Linux
findings remain open for acceptance.
[Linux and Windows reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46339969903). The analysis at
`aa7c895` reproduced both fingerprints on the same 120 sources and
reported zero Windows findings. [Repeat analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46341714830).

At `25249dd`, `5304299` and `a1e11e5` each configuration covered all 118 Rust source
files and executed 40 queries. Both original Linux findings retained their
SARIF fingerprints. Windows reported zero findings. The November 29 decision
keeps both Digest algorithms supported and both findings open for acceptance.
[First analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46329730259) ·
[Selected-name sharing tests](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46331633675) ·
[Native SMB test revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46334860898).

At `3d82948` and `e5978bf` both configurations again covered 116 Rust
sources and executed all 40 queries without an analysis error. Both Linux
results kept the original rule, source locations and SARIF fingerprints
for MD5 and SHA-256. Windows reported zero findings. The gate remains open.
[Analysis before the NTFS change](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46322307244) ·
[Analysis with the NTFS change](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46323150207).

The repeat at `6df95bd` matched both Linux fingerprints and the empty
Windows result with the same query coverage. [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46324882981).

At `3c89efc` both analyses ran all 40 queries on 116 Rust sources with
zero analysis errors. Windows passed with zero findings. Linux reported
only the two original Digest findings at lines 28 and 29 of
`digest_proxy.rs`. The account-logging finding cleared. The original SARIF
ZIPs matched the Actions SHA-256 values `54b80fe91ea37ae1e35f148b9704c86c38cbaa35b94c817c199e5352b4c16696`
for Linux and `2430f4720901952fe3b8b438d75ddbd27ce5f403029894ae190de1eec3d0070c`
for Windows. [Original analyses and coverage](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319799845).

At `fc86f79` Linux detected an additional `rust/cleartext-logging` finding
in the new storage example's editor readback. The example printed the
account identifier derived from its synthetic credentials. It now compares
the identifier in memory with an independent SHA-256 reference for the
fixed test account and reports a boolean match. The fresh-editor observer
requires that boolean and the approved configuration digest. The Fedora
DELETE and WAL shipping-reader comparisons passed with the corrected
output, as did all twelve fresh-editor fault cases. The Windows SARIF from
the original revision had zero findings. Its coverage verifier omitted the
three new Linux-only publication modules from its Windows expectations.
Both original 116-file coverage reports now match the reviewed expectations.
The modules must be active in the Linux analysis. The two Linux Digest
findings remain open.
[Original analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46317830992).

At `767eb8e` Fedora exercised the application's HTTP transport and the
signed C# reference in private network namespaces. The trials recorded 16
cases for an HTTP origin and 16 for a tunneled HTTPS origin. With both
MD5 and SHA-256 the Rust client completed the inventory and received its
realtime event with the correct test credentials. Every wrong-password
control stopped at the proxy. The HTTPS verifier also checked the nonce
counts on the original connections. The two reports under
`artifacts/rust/rw03-settings-reservation/` are
`digest-http-767eb8e.json` (SHA-256 `12f8b02b95c5ec9200918d5bdc2d701ef98f38efb34a5bcd66432c6a903a8d8d`)
and `digest-https-767eb8e.json` (SHA-256 `e564e10c9b08f8f607d745065fc9406e2d37479dabc58b5b16c3f06fbe5fc338`).
[Proxy comparison](rw02-linux-basic-proxy.md).

At `cc3e8a1` both analyses again completed all 40 queries on the 113
tracked Rust sources with zero analysis errors. Linux reported only the two
open Digest findings, and Windows reported zero. The original SARIF archive
digests are `00bb21818665d61ebb1f8928ee307614642c8a8c5ec7a8149b1d2db2c2b02f38`
for Linux and `51a10247e3102455ddbf5c3028d5b4e42e9ac66ad5c6263bd40a1ddbf3a53d2b`
for Windows. The finding rule and acceptance gate retain their original configuration.
[CodeQL for the tested continuation](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46312208052).

At `68c1cfc` CodeQL completed all 40 queries on 113 tracked sources in
each configuration with zero analysis errors. The two Linux findings are
`rust/weak-sensitive-data-hashing` at lines 28 and 29 of `digest_proxy.rs`.
The Windows scan reported zero findings. The Windows-only junction assertion
is now fully scoped to Windows, restoring the Linux extraction diagnostic
that was missing at `2fa06ef`. Each original SARIF archive was checked against
its Actions SHA-256 and every reported source against the Git object.
[Original Linux and Windows CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46308770793).

CodeQL completed all 40 queries on 110 tracked Rust sources on each target
at `767eb8e`. Neither target reported analysis errors. Windows reported
zero findings. Linux reported the two open `rust/weak-sensitive-data-hashing`
findings at lines 28 and 29 of `digest_proxy.rs`. Both original SARIF files
and their Actions archive digests are recorded under
`artifacts/rust/rw03-settings-reservation/codeql/767eb8e581a5/`.
[CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46301295982).

On November 29 the user retained compatibility with existing HTTP Digest
proxies and left both `rust/weak-sensitive-data-hashing` findings open.
They block acceptance. Independent review traced both Linux findings from
the configured proxy password to the digest used in the proxy response.
The proxy authorization header carries the response, username and parameters
for the negotiated challenge. The nonce cache holds a hash of the server
nonce, a random client nonce and a counter. The process computes the
password-dependent protocol hash in memory. A party that observes an exchange
on an unencrypted proxy hop can still try candidate passwords offline.
The adapter prefers SHA-256 when the proxy also offers MD5.
The original client also supports a proxy offering either
algorithm alone. The Linux report at `9a96660` contains exactly these two
findings at lines 28 and 29 of `digest_proxy.rs`. The previous six other
Linux findings cleared. The Windows report has zero findings. Both scans
covered all 87 tracked files and completed 40 queries without extraction
errors. The scan of the Windows import fix at `fdd1daa` reproduced both
results with the same coverage. The two Linux findings keep the overall gate red.
[Protocol definition](https://www.rfc-editor.org/rfc/rfc7616.html#section-3.4.2) ·
[CodeQL rule](https://codeql.github.com/codeql-query-help/rust/rust-weak-sensitive-data-hashing/) ·
[Original Linux scan](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46254990259) ·
[Follow-up scan](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46256796331) ·
[Scan at fdd1daa](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46257901561).

At `2923ac6` both configurations extracted all 88 tracked Rust files and
ran all 40 queries. Windows reported zero findings. Linux reported the
same two protocol hashes at lines 28 and 29. [Original scans](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261503003).

At `0c8a6b9` both scans checked 104 tracked Rust files, ran 40 queries and
reported zero extraction errors. Linux again reported the MD5 and SHA-256
branches at lines 28 and 29. Windows reported zero findings. The verified
SARIF summary in `artifacts/rust/rw03-platform-http-hosted/0c8a6b9/verified-codeql.json`
has SHA-256 `72c33f1a4957189c6e411c069b03f2a450f80a63cb12751abe85b04217a7bab5`.
[CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286224064).

At `9797c78` both scans covered the two new access-check modules and all
104 previously tracked Rust files. All 40 queries ran without extraction
errors on each configuration. Windows reported zero findings. The two
Linux findings still point to the same MD5 and SHA-256 branches. The
verified SARIF summary in
`artifacts/rust/rw03-platform-http-hosted/9797c78/verified-codeql.json` has
SHA-256 `0c078306fffda0161bcdde9fe3cdd88feb13cfe9106eb6d5ed8eff0220839f84`.
[CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46288342020).

At `018151c` both CodeQL configurations analyzed 110 tracked files and
completed 40 queries. Linux reported the two open Digest findings. Windows
reported zero security findings, but the type-inference consistency query
reported an error. Querying its original relation against the Windows
database identified two `Self` references in the Linux-only
`LegacyRuntime::for_current_process` implementation, at lines 37 and 39 of
`linux_launch_path.rs`. The same class of error occurred at `6c2c0bb`.
The implementation now names the receiver type explicitly in both places.
[Original scan](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294409581).

On `091de62` the same query returned zero such references. Both local
Windows-configuration databases contained the exact 110 tracked source
files at their respective revisions. Only the Linux launch-path file
differed. The verified query readback in
`artifacts/rust/rw03-codeql-type-018151c/verified.json` has SHA-256
`4ca9eb366f64eb4a13846a1114d371704ed730f561f6b85186193811a891a2de`.
Both hosted configurations then completed all 40 queries with zero
diagnostic errors. The Windows job passed with zero security findings.
Linux still reported exactly the two Digest protocol hashes. The
two-target SARIF readback has SHA-256
`d702562919155178f06d51aa33d9a6b45a205819c29149dcb8780ce09bfbaf8a`.
[Full scan of the corrected source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46296864339).

#### Editing connection settings before Apply

The product editing model accepts new URL and API key text from the editor.
Both shipping configuration builders trim these two fields and copy the HTTP
opt-in from the loaded profile. Rust preserves the opt-in, the source digest
and earlier runtime snapshots when a later draft changes either value.
The updated TLS fixture starts with an earlier path and key in the UTF-16
file. On Fedora the second peer observed four GETs on the edited path using
the edited key. The Rust reader reopened the serialized edit with the same
values, and the original file retained its bytes.
[Shipping view model](../../src/ImmichFolderWatch.App.Shared/ViewModels/MainWindowViewModel.cs) ·
[Native test procedure](../../tools/rust-qa/config-validation/apply-connection/README.md).

On Fedora x64, the signed 3.0.4 view model and the Rust editing API at
`0cab3e5` agreed on the connection values and local diagnostics in two
sets of 88 edits. Each set included 75 locally accepted and 13 rejected
drafts. The signed reader reopened both writers' YAML. With a stored
`journald` target all typed fields agreed. With the unknown spelling
`journal` the Linux desktop selected `journald` as soon as it loaded
the profile. The core reader gave the normalized value `eventLog`.
The log target accounted for the sole typed difference in those 88 edits.
The original comparisons are in
`artifacts/rust/rw03-edited-connection-reference/{rust-native-01,rust-03}/`.
The Rust desktop now selects the host's supported system log or retains
file logging when creating a settings draft. Generic YAML loading keeps
the original core reader behavior for migration.
[Shipping target selection](../../src/ImmichFolderWatch.App.Shared/ViewModels/MainWindowViewModel.cs) ·
[Rust desktop draft](../../rust/crates/ifw-persistence/src/config_yaml.rs).

At `faf3255` the signed reader compared all typed fields in the serialized
desktop draft for all 176 cases. Both sets passed, including the 88 with
the unknown target. Formatting differed between the YAML writers. The two
readbacks under `artifacts/rust/rw03-edited-connection-reference/` are
`desktop-faf3255-unknown/verified.json` (SHA-256 `69e680b60e36621524d487df60dfda364642c146f484f2605a5acd6987bcd367`)
and `desktop-faf3255-native/verified.json` (SHA-256 `b24cc80a295b01dbb2625c09ef35ed91635a9d21b2cce0b65df7296d86e1c703`).
Two independent offline selections of the final GUI profile reproduced
all 21 files, including the Windows source archives. Both source indices
and the four target reports passed their checks. The final profile receipt
has SHA-256 `63b05863c6bc694c6a1eb83d7a0cb5d2d3c11230927d3fed7c78550e24cb11ae`.

#### Holding the profile through an application check

The Rust application's `SettingsSession` opens the file relative to the
directory handle already checked by its host. It keeps that directory
and the original file open while a check uses its own runtime snapshot.
A profile with decoding errors remains inspectable. The session refuses
to edit it or produce a runtime snapshot. The logical base path is used
for normalization. Platform selection and admission of the user's private
profile still belong to the desktop host.
[Application session](../../rust/apps/immich-folder-watch/src/settings_session.rs) ·
[Profile and file handles](../../rust/crates/ifw-persistence/src/config_file.rs).

On Fedora x64 the original held directory continued to supply its own
configuration after a different directory replaced it at the selected
name. A fresh selection read the replacement. Replacing just the file
with identical bytes also failed the original session's identity check.
The TLS fixture polled the second check until it was pending, changed
the session's URL and key, and observed four GETs for the earlier snapshot.
All sessions verified their original files after the checks.
[Native application fixture](../../tools/rust-qa/config-validation/apply-connection/README.md).

At `d5c51be` Fedora and both Ubuntu targets passed 195 workspace tests.
The archived Ubuntu Cargo logs include all three session tests and the
separate TLS trial. Windows ARM64 stopped in Clippy before the workspace
tests. The temporary directory builder was mutable only in its Unix
configuration. The fixture now uses each host's directory creation API.
The Windows log and both Ubuntu readbacks are recorded under
`artifacts/rust/rw03-settings-session-hosted/d5c51be/partial.json`
(SHA-256 `c1d30ef08d95274fdd1b1be884bc0349f799cc7793325799afbd4651067fab77`).
[First three native runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46263062412).

At `e08a20b` Fedora and both Ubuntu architectures passed 195 workspace
tests each. The local Windows x64 VM passed 181 tests across 32 executables
and the two separate application TLS trials. After another edit the pending
check used the preceding snapshot, and a later check of the original
file succeeded. Windows rejected the untrusted issuer on all three
attempts. The temporary trusted issuer was absent before and after its
trial. The guest shut down and released its 3072 MiB. The local readback
under `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-editor-session-e08a20b/verified.json`
has SHA-256 `ed0017d77db599d8779cd6ae73c15a78f323fe211024d680c48a6710da064f3a`.
[Original x64 workspace archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46263747591/artifacts/15311476864).

Windows ARM64 passed Clippy and the lossy-input session test on that
revision. The file-replacement test stopped when the expanded watch path
used `runneradmin` and the fixture's temporary path used its 8.3 alias.
It had compared the two spellings before reaching the replacement check.
The fixture now creates the watched directory and resolves both paths
through that existing directory. The original archive and failure are
in `artifacts/rust/rw03-settings-session-hosted/e08a20b/partial.json`
(SHA-256 `734d453f32c936ae59d51ecae2c97471894fefa9671055e52dcf9b760404950b`).
[Native ARM64 result](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46263747680/artifacts/15310764359).

At `a8b23f0` the local Windows x64 VM passed 181 regular tests and both
separate TLS trials. It then reran the file-replacement test with its own
temporary directory entered via a genuine NTFS 8.3 alias. Windows resolved
the alias and long name to the same directory. A directory notification
confirmed activity there, and the directory was empty at the end. The
VM shut down and released its 3072 MiB. The result in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-editor-session-a8b23f0/verified.json`
has SHA-256 `2804c5c787c423a7377ccab58adb4aac39a8a5573b4296c73b67e357e9712a1e`.
[Original Windows x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46264899153/artifacts/15311438963).

Windows ARM64 passed all 18 steps on the same commit, including 182
workspace tests. The file-replacement test completed both the identity
and content-change checks. The TLS peer recorded three rejected handshakes
and zero HTTP requests for its untrusted issuer. Fedora and both Ubuntu
architectures passed 195 tests each. The three hosted archives were
checked against their Actions digests. Their readback in
`artifacts/rust/rw03-settings-session-hosted/a8b23f0/verified.json`
has SHA-256 `5c2ec73acb72a59e73adb0e1b3eb182050000e6329302f61e4cad94b7588cd33`.
The Windows and Linux CodeQL analyses covered 89 files each. Windows
reported zero findings and Linux reported the two open Digest findings.
[Native results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46264899171) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46264902929) ·
[PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46264902947).

#### Shipping API key fallback

An in-process HTTP handler exercised the public access checker from the signed
3.0.4 Linux x64 package. Across 72 response sequences the checker accepted
39 keys, reported five rejections and returned its inconclusive diagnostic in
28 cases. For all 68 sequences with an inconclusive album GET it sent a POST
to `assets` under the original API base. The multipart body contained no
media or fields. Its opening and closing delimiters surrounded one CRLF and
used the same fresh boundary as the quoted Content-Type parameter. The
original requests, bodies, responses and CLR provenance check are recorded in
`artifacts/rust/rw03-key-fallback-reference/original-01/`. Receipt SHA-256
`42f6d64e370bed3bbea49e7978d92203685162c60af1e0debb2e17ccca370b49`.
The ordinary Rust checker now performs this request and returns the same
key decision in all 72 cases. On Fedora, 17 native HTTP/TLS scenarios
observed 32 requests. The four upload probes each contained only the
opening and closing delimiters for their own UUID boundary, used the
configured reverse-proxy path and supplied the synthetic API key.
The redirect target received no connection. A peer that held the last
response chunk open still completed the bounded read. The 36 focused
tests and Clippy passed. The Fedora comparison in
`artifacts/rust/rw03-key-fallback/verified.json` has SHA-256
`de9e44ddb2c97075e41c2eb03ab76219fbb55af93d64afb64d81c2289beafa6f`.
[Portable native check](../../tools/rust-qa/realtime/README.md#settings-connection-check).

The independent Fedora system-proxy comparison exercised the empty upload
with a 407 challenge using `auth-int` for both MD5 and SHA-256. Each proxy
verified the absolute request target and response digest. Both attempts
carried the same multipart bytes and boundary within a retry. Both keys
advanced to permission checks, and the direct origin received no connection.
The result in `artifacts/rust/rw03-key-fallback-review/verified.json`
has SHA-256 `65606153c1757f64c8759c6677dfda2918421bc7fae9140708f729fd71dbfe27`.
The ARM64 relink verifier now checks each program's captured boundary and
body, then compares its observable request sequence, result and redirect
outcome. Two independent Fedora runs passed this comparison across all 17
scenarios using eight distinct boundaries for eight empty uploads.

At `0c8a6b9` Ubuntu x64, Ubuntu ARM64 and Windows ARM64 each observed the
same 17 access scenarios and 32 requests. Four POSTs per host used four
distinct UUID-v4 multipart boundaries. The resulting normalized access
report on each host has SHA-256
`4c397fc92d9bd4ccf1e0cf4675f3de65a1b81e651348e538827a29fd32af5ea3`.
Each Ubuntu host also passed 76 Realtime scenarios. Windows ARM64 passed
53. All three original archives matched the Actions digests and their 86
input file hashes matched the source revision.
[Native transport results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286218236).

The local Windows Server 2025 x64 guest passed all 17 access scenarios and
observed four distinct empty multipart POSTs at the original API base. It
also passed 230 workspace tests, both application TLS trials, 53 Realtime
scenarios and 16 Windows system-proxy cases. The guest restored its proxy
settings, removed the public test CA and shut down. The report at
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-upload-probe-0c8a6b9/verified.json`
has SHA-256 `6c46357e0617d6aad63df8ebe6e76c4929da319bda66092fda722b8a6ca87f65`.

#### Individual Immich permissions

The signed .NET 3.0.4 checker
ran 744 request sequences against an in-memory HTTP handler. Across the four
combinations of album and sync requirements it produced 7,440 permission
rows from 9,108 requests. Those requests included 180 retries on alternate
album routes. The overall permission result was Passed in 345 cases, Warning
in 161 and Failed in 238. The receipt at
`artifacts/rust/rw03-permission-requests/signed-01/verified.json` has
SHA-256 `92472f4cd09356e0c515d6b30a2ab25fc44c2075363a974bc5540d19c6cc6448`.

The normal Rust application now checks all ten permissions after accepting
the key. On Fedora the domain checker matched the original methods, paths,
fixed JSON, permission rows, summaries and 238 blocking errors in all 744
cases. An independent HTTP peer also verified 564 requests in 44 of those
cases, including 44 distinct empty multipart uploads. The replay in
`artifacts/rust/rw03-permission-requests/product-01/replay.json` has SHA-256
`02a036bd7f5c326dfd005ed17f3e116aaa4ff6a0d8b49efc70389a57a24ef58e`.

The application returns the report together with the immutable configuration
it verified. The native TLS test changed the editor again before checking
that snapshot. Its peer received fifteen requests with the original key,
including the four album routes. The report identified asset deletion as
the one blocking permission. The original YAML retained its digest.
The result in `artifacts/rust/rw03-permission-requests/tls-01/result.json`
has SHA-256 `32c16e3042ed2d550c8fe396862d4d0695862eedd9e86150ad4083e0906e545d`.
[Repeat the application TLS test](../../tools/rust-qa/config-validation/apply-connection/README.md).

The same fifteen requests reached the private TLS application peer on both
Ubuntu architectures and on the local Windows Server 2025 x64 VM at
`9797c78`. Only `DELETE /second/api/assets` received HTTP 403. All three
peers verified the edited key, body bytes and four album candidates. The
UTF-16 file retained the original URL and key. Fedora and each Ubuntu
workspace passed 248 tests. The x64 guest passed 234 workspace tests and
all three separately invoked TLS tests, including the untrusted issuer.
It removed the temporary CA and shut down. The local report in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-permissions-9797c78/verified.json`
has SHA-256 `5c2eadc82eda9b7c3a562f77559b8d1ae9edcc63994c64f1af04695182d45db4`.
[Native workspace results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46288335056).

On Windows ARM64 the original workspace archive contains 235 passing tests,
including all four new permission tests. With native default trust, the
application refused the private issuer before issuing an HTTP request.
The verified workspace readback at
`artifacts/rust/rw03-apply-permissions-hosted/9797c786940f/checked-workspace-aarch64-pc-windows-msvc.json`
has SHA-256 `0b7412be5ddbb9b1f3a7ab6f65a92c12407b9e982a5e32f9756b74e714f1e683`.

The connection and transport suites passed on Ubuntu x64, Ubuntu ARM64 and
Windows ARM64. Each peer observed 32 requests across 17 access cases.
Both Ubuntu targets passed 76 Realtime scenarios and Windows ARM64 passed
53. The original archives and their 88 source hashes are recorded in
`artifacts/rust/rw03-permissions-implementation/hosted-9797c78/collection.json`
(SHA-256 `b95b50ee14baf6bba49bc6543f3a1a5ab43bd8665d34ce197bd6c341691fd963`).
[Native transport results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46288335037).

On Fedora, two independent synthetic proxies challenged the complete
sequence with Digest `auth-int`. Both the MD5 and the SHA-256 proxy verified
all fifteen authenticated retries, including the five request methods and
original body bytes. Neither trial contacted the direct origin.
The report in `artifacts/rust/rw03-permissions-implementation/proxy-replay.json`
has SHA-256 `f32442c029f0f8bbc90c487de1800cdd6173ec5c69069fcfffc5c81eb46474dc`.

The signed 3.0.4 Linux apply service also ran seventeen synthetic save
and restart sequences. A denied optional permission and a warning on a
required permission both allowed saving. A denied required permission
preserved the original bytes and skipped restart. Cancellation during
the saving callback preserved the original file. An exception or
cancellation during restart left the newly saved file readable. In all
five cases that reached restart, the callback received the same normalized
configuration object as the access checker. These results describe the
shipping reference for the pending Rust write and restart operation.
`artifacts/rust/rw03-checked-apply-sequence/signed-03/verified.json`
has SHA-256 `79d867da433e33c09d3629fcfafbee08a9b151219e32d2cb0bfb61ac50d33a63`.

To repeat the 17 cases on Linux, provide the native SDK 10.0.401, the
3.0.4 Flatpak and its public commit signature in the layout used by the
[signed launch comparison](rw02-instance.md#linux-launch-endpoint-in-the-product).
The observer compiles against the extracted release assemblies, runs on
the package's CoreCLR and records the configuration digest at each callback.
It keeps the original profiles and checks the final file on disk. On
Fedora the rerun matched the previous 17 results, exceptions and callback
sequences, including the five cases that wrote the file and reached restart.
The result has SHA-256 `f343414eccbacae2186479c9da6cd0f0ad62b3357954d6a759774b8809cfc8c8`.

```sh
python3 -B tools/rust-qa/config-validation/apply-sequence/check.py \
  --sdk "$NATIVE_DOTNET_SDK" --inputs artifacts/rust \
  --output "$NEW_EVIDENCE_DIRECTORY"
```

The signed desktop view model also supplied the indicator state for 708
completed permission reports. In 91 cases the checker passed the required
permissions and the view still showed a warning for an optional permission.
An empty passed report displayed as unchecked. An isolated Rust comparison
matched those indicator states, 7,080 ordered rows and 1,828 blocking messages.
Recheck these observations when the editor receives results from a real
permission check for its current draft. The comparison is recorded in
`artifacts/rust/rw03-permission-display-9a96660/trial-03/verified.json`
(SHA-256 `411617524c7e054ed62d03cca9e5cfae6984cce89df02f371b7c37a9deff31b0`).

#### Preparing the checked editor draft

The host can cancel a particular pending attempt while keeping the editor
open. On Fedora, cancellation after a successful complete access report
made the report unusable. Repeating the cancellation or delivering it
after a fresh attempt left the new attempt available. The original file
retained its bytes. A cancellation issued for a different editor with the
same file also left the pending attempt available.

The [settings session](../../rust/apps/immich-folder-watch/src/settings_session.rs)
pins the normalized configuration of each apply attempt. Only the complete
access report for that attempt can prepare the edited YAML. A new attempt,
an intervening edit (including editing back to the same value), or another
session with identical settings cannot authorize the earlier result.
Ordered blocking errors stop preparation. An optional denial permits it.
The prepared value borrows the editor exclusively and rechecks the original
directory, file identity and bytes. A failed recheck consumes the preparation.
The original file stays in place until the separate publication step.

The [application tests](../../rust/apps/immich-folder-watch/src/settings_session/tests.rs)
also cover lossy input and a replacement containing the original bytes.
The signed shipping caller's save and restart outcomes are recorded above.
Publishing under established legacy-writer exclusion and restarting the
worker on the saved configuration remain open.

The native Fedora TLS test ran the complete sequence twice. The peer
returned HTTP 403 for asset deletion on both sets of fifteen requests.
The editor refused the superseded sync attempt and prepared the current
upload-only draft where deletion was optional. In a third trial the
untrusted issuer blocked preparation before any HTTP request. The input
files retained their original digests throughout.
[Native test and reports](../../tools/rust-qa/config-validation/apply-connection/README.md).

#### Reserved settings entry in the active profile

The application reserves the immediate child name `settings-transactions`
in each selected profile. The native lookup is relative to the held profile
directory. A file, directory or link at that name stops normal admission,
including when the YAML still has one link and its approved bytes. A lookup
error also stops admission. An occupied name requires inspection of the
original profile. Its presence alone cannot identify a particular transaction
or authorize cleanup.

The editor checks at open, before starting an apply attempt and when validating
a prepared edit. Storage checks before creating the writer lock, after taking
it and after the first status callback before opening SQLite. Direct database
and paired-profile initialization and post-drain backups also check the
profile. Application startup passes the writer's original directory to
initialization and compares the YAML file used for the recovery set with
the held file from which it derived the sync account. The initialized
connection takes ownership of the writer lock and carries it through the
running worker and its drained state. The Fedora regression observed lock
contention in all three states. A second writer acquired the lock after the
drained connection closed. A marker present before the backup prevents
reservation of its sequence. The host still has to exclude legacy writers
throughout. The separate replacement experiment below used its own private ledger.
[Storage fixture](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

On Fedora x64 the rollback-journal and WAL profiles each ran two starts.
Each start first encountered a pre-existing marker, and in a separate run
the first status callback created one. Tracing all eight refused processes
observed no access to SQLite or the backup directory and no worker thread
creation. After draining, both backup APIs refused the reservation. Moving
the fixture marker aside allowed the same sequence on all four starts. The
shipping store reopened all four post-activity snapshots. The traced results
are in `artifacts/rust/rw03-reservation-native/trace-receipt.json`
(SHA-256 `280ddcbb64bb2daa84946994ee711d63f1a5f8a304413f4c74a30b5b081972cb`).
The application at `94515f9` passed all 266 Fedora workspace tests and all
18 native validation steps. Its four original C# readbacks are recorded in
`artifacts/rust/rw03-startup-oracle-local/reserved-settings-94515f9/product-startup/result.json`
(SHA-256 `4a21d09bd5bf9dc23cb93b1de5f3f30918260eb9a4fb7a172f44b8aaa8e582b6`).

At `982a756` the same eight traced refusals and four C# readbacks passed
with the lease held by the storage object. One parallel Fedora test saw
the lock still busy on immediate reacquisition after refusing a foreign
file. The same test executable then passed 35 isolated and 35 full-suite
runs. The lock-lifetime assertion now runs in a dedicated test process
so sibling tests cannot inherit its file descriptors while spawning.
The trace receipt is in `artifacts/rust/rw03-reservation-native-982a756/trace-receipt.json`
(SHA-256 `0cd83ac150bd5e3cd031df21c8769af8ebce8b17fba428596088da28ed7cfe6c`).
With the isolated lifetime trial, Fedora passed all 266 workspace tests
and all 18 validation steps at `36c3a0a`. On Ubuntu x64 and ARM64,
the ordinary inventory workers built from the 14 reviewed source inputs
at `94515f9` both matched their compiler receipts and were accepted by
the installed-application oracle.
[Native Ubuntu worker builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46299889528).

At `94515f9` all four native platforms exercised the reserved configuration
with both journal modes. On each platform eight startup refusals left the
database and backups intact, four post-activity snapshots reopened in C#,
and the post-drain refusal preserved both backup sequences. On the local
Windows x64 guest the independent NTFS observer recorded 406 name events,
including both parent directory IDs for the fixture's reservation moves.
[Ubuntu and Windows ARM64 results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46299889658).

On Windows x64 the local Server 2025 guest at `767eb8e` ran 36 original
test executables, passed 244 ordinary tests and passed the four separately
exercised TLS cases. The five reservation and lease-lifetime cases are in
the guest logs. The readback is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-settings-reservation-767eb8e/verified.json`
(SHA-256 `c26ad46c6e12a1086eae4e7d319879948c7974be89d172c8675bd5d01c9278da`).
In a separate local guest run at that revision, both journal modes retained
the writer lock after drain and released it after close. All eight refused
starts and eight refused backups preserved the fixtures. C# reopened the four
post-activity generations. The independent NTFS observer recorded 406 events.
The guest shut down and its four base files matched their original hashes.
The readback is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-storage-767eb8e/verified.json`
(SHA-256 `41f594f8a417c5cf7fc5425a0ab3020184564bcf86c26470dc509c8df3676de6`).

The local x64 guest also ran both ordinary executables from the
[combined compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46301290136).
The storage and transport program exercised SQLite, a WebSocket ping and
five upload retries. The ordinary CPU editor showed the file edit on screen
and produced 148 GDI blits containing meshes. Explorer's Open, Restart and
Quit menu selections reopened the editor, retired the original worker and
then stopped its replacement. The guest readback is
`artifacts/rust/local-windows-server-2025-x64/20261129/ordinary-dual-767eb8e/verified.json`
(SHA-256 `6c528bbbfca39a6c89973512b70b8f6781225e29a1c2aef504bb28c01513c63f`).

At the same revision both native Ubuntu workspace archives passed 266 tests,
including the leased worker regression. The ordinary editor opened on X11
and Wayland on both architectures. The Windows ARM64 workspace passed 246
regular tests, including the five reservation cases. Its ordinary editor
rendered through DX12 WARP and retained HWND 590220 across Close and Open.
The companion ARM64 executable read back SQLite timestamps at 100 ns
precision, exchanged a WebSocket ping and exercised five uploads. These
desktop observations do not cover mixed-DPI monitors or a connected RDP
session on Windows ARM64.
[Native workspace and storage](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46301290324) ·
[Ubuntu ordinary editor and transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46301290201) ·
[Windows ARM64 ordinary editor and transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46301290140).

For restart, `verify_generation` takes a private backup root, profile ID
and exact sequence supplied by the caller. The startup backup and a later
settings backup use different sequences for the same profile. Even a sole
valid generation does not identify which edit was interrupted. Abandoning a
stage requires a durable record independent of the reserved profile entry
that identifies the settings generation and the staged file.
[Generation verifier](../../rust/crates/ifw-persistence/src/recovery.rs) ·
[Settings backup](../../rust/apps/immich-folder-watch/src/settings_session.rs).

#### Private copy of a checked settings change

`BackedUpSettingsApply::stage` rechecks the editor and its original file
under the drained worker's private lease. It reserves a fresh directory
next to the specific post-activity backup and writes the proposed YAML there.
`proposed.yaml` and `proposed.witness` are two hard links to the file created
by that operation. The 204-byte `settings.manifest` contains the eight-byte
`IFWSTG01` identifier, the original IFWREC01 manifest, the proposed byte
count and SHA-256, and the file's 24-byte volume and object ID. The sealed
backup retains its original three members.

After restart, `verify_settings_stage` takes the owner's stable private
backup root, profile ID and exact sequence. It verifies the original backup,
the entire stage inventory, both links, the recorded identity and the
proposed bytes. Failure leaves the observed entries available for inspection.
The Linux writer syncs the files and affected directories. On Windows the
host supplies a private inherited ACL and file flushes are part of the
process-restart check. Windows power-loss durability remains unverified.
Writing a stage leaves the live configuration in place. Publication under
exclusion of the installed C# writer remains open.
[Stage format and verifier](../../rust/crates/ifw-persistence/src/recovery/settings_stage.rs) ·
[Native procedure](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

When creating the Windows proposal's second name, Rust checks the ordinary
output handle against `proposed.yaml` in the held staging directory. It
creates `proposed.witness` through that file object and directory with
NTFS replacement disabled. The stage still reopens and verifies both names
before writing its receipt. The native regression cases use the same
write-only creation mode as the application and check an occupied witness
and a source name rebound to a different file containing identical bytes.
[Windows adapter](../../rust/crates/safe-fs/src/windows.rs) ·
[Native file tests](../../rust/crates/safe-fs/tests/handles.rs).

A separate API trial on the local Server 2025 x64 VM used the same
directory access and synchronously reopened the held output for attributes.
NTFS created the second name and returned Win32 error 183 for an occupied
name. The host verified both file identities, contents and link counts.
The original guest ZIP has SHA-256
`653b6f2065973aed135596f1b1db3e46d5557fb5f98db6112b68f3d44e4f365f`.
Independent source review of `1a9bce5` found no blocking defect in the
private stage operation. The installed Windows profile and its recovery
after power loss still require separate evidence.

At `e5978bf` all 18 native workspace checks and 291 regular tests passed
on Fedora x64. The signed 3.0.4 Flatpak and Rust editor ran on a private
desktop with the inventory worker built from the new 14-file source list.
The tray replaced worker 12 with worker 63 and Quit stopped the latter.
The shipping GUI reopened and the disposable user installation was empty
after removal. The Fedora workspace report in
`artifacts/rust/feasibility/rw03-windows-proposal-e5978bf/result.json`
has SHA-256 `30a9168eb6b241681441f71986873e83d68e558f4c336d7217bfc8842e735d5c`.
The installed trial in `artifacts/rust/shipping-flatpak-interop/same-id-joba2tzw/result.json`
has SHA-256 `cbf59125ec66e7768700b697a9d3cdc5b16939e6736d7396d6e49337e4af3d8a`.

Both native Ubuntu compilers also reproduced the previous worker and GUI
binaries from the updated inventory. Each worker receipt matched all 14 Git
sources. The original x64 and ARM64 archives and separate compiler-stream
checks are recorded in `artifacts/rust/rw03-nt-proposal-workers-e5978bf/verified.json`
(SHA-256 `27002702412d24638638833e92156967908bc7dfb770a802489d273738d49c8f`).
[Ubuntu native builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46323143303).

The native Windows x64 workspace at `e5978bf` passed 258 tests and four
separate TLS and permission cases. Both new NTFS tests passed. A fresh
local 3072 MiB guest ran the archived Rust storage executable through
four product stages. Across DELETE and WAL, 28 fresh verifier processes
checked the staged files and their identities. The shipping C# loader
read four staged configurations and reopened all four continuation backups.
The workspace and storage reports in
`artifacts/rust/local-windows-server-2025-x64/20261130/rw03-witness-e5978bf-{workspace,storage}/verified.json`
have SHA-256 `5fc5668202de3eb0c35a2f2db4eeffe6c7c35aba7725cc24d9c1500e3a727c66`
and `710d5caeb30c7b5f8791aa6e42fedb1aa2bc4d678dd90862b804f49eec6ac59e`.
[Native Windows x64 storage procedure](../../tools/rust-qa/windows-local/storage.md).

The same x64 compiler revision passed SQLite, WebSocket and five upload
retries on the held files. The ordinary CPU editor and its wgpu control
changed 209 and 177 filename pixels respectively. Explorer opened the
editor, stopped worker 3480 on Restart and stopped its replacement 3808
on Quit. The offline guest returned to Default and released its slot
after shutdown. Its original 49-member ZIP has SHA-256
`8aae19b286a79d9a91fe2774fc262353fed2e6b60be6f145f223b5d7de2366cf`.
The host replay in
`artifacts/rust/local-windows-server-2025-x64/20261130/ordinary-dual-e5978bf/verified.json`
has SHA-256 `ee21c52935ac45f2c3bb583035343ce29b7f1c452ab734081bef11a0d0f136fa`.
[Local VM procedure](../../tools/rust-qa/windows-local/README.md#ordinary-editor-and-transportstorage-from-one-windows-x64-build).

The three hosted native jobs at `e5978bf` passed. Windows ARM64 ran both
new NTFS tests among its 260 passing workspace tests. Each Ubuntu target
passed 291. On each host the shipping reader reopened four staged YAML
files and four SQLite snapshots in DELETE and WAL modes. The verifier
reopened the proposal 28 times per host and the four worker continuations
preserved the SQLite row IDs. The two Ubuntu hosts also passed the private
Linux publication and restart in each journal mode. The six original native
archives matched their Actions digests. Their combined verification in
`artifacts/rust/rw03-windows-stage-witness-hosted-e5978bf/native-summary.json`
has SHA-256 `83fddf5d0d54654d04dfdc08c125ca0758cc8bb6e8993262419fe8d09b6ee071`.
[Native workspace and shipping reader comparisons](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46323143626).

On Fedora x64 four stages passed 28 fresh-process checks. C# reopened four
copies of the proposed YAML and four corresponding database snapshots.
The original 604-byte YAML and 45,056-byte database compared byte for byte
before and after each stage. In WAL mode the independent reader also compared
the 32,768-byte SHM and the WAL (53,592 or 24,752 bytes). Both rollback-journal
snapshots had no sidecars at those observation points. The result is
`artifacts/rust/rw03-startup-oracle-local/checked-private-stage-03/product-startup/result.json`
(SHA-256 `17912a7fd794babd16d475ee34d03dd53b5513c2fcdcc3bf40b3a7bdfbb3917d`).

At `2fa06ef` Fedora x64 passed all 18 workspace checks and 269 regular
tests. Its separate startup exchange reproduced all four stages and each
C# readback (result SHA-256
`f53c9c25ac4e49922ca8914da89d9f2ac11b5cfca4c1777b738fffd38c1d9104`).
Both native Ubuntu machines passed 269 regular tests. Each independently
produced four stages, 28 verifier calls, four successful C# YAML reads and
four C# snapshot reads. The Windows ARM64 workspace passed 249 regular
tests. On the local 3 GiB Windows x64 VM, 36 native test executables passed
247 regular tests and the four separately executed TLS cases. Each target
exercised the native hard-link identity checks. The original native Plasma
compiler archives also bound each Ubuntu inventory worker to the same
14 reviewed source inputs.
[Hosted native storage and workspace checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46306102483) ·
[Ubuntu worker compilers](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46306102306) ·
[Local Windows x64 procedure](../../tools/rust-qa/windows-local/storage.md).

The Windows ARM64 storage archive at `2fa06ef` passed the same 28 verifier
calls and eight C# reads as each Ubuntu archive. The independent replay
checked the four settings manifests and both PE machine types. The combined
hosted replay is `artifacts/rust/rw03-settings-stage-hosted-2fa06ef/native-summary.json`
(SHA-256 `c56579303526439c13dc864638bfabc988f11cc0055c43f734a23d9f063d46ea`).

The same Windows x64 compiler revision ran the full storage comparison in
the local guest. Four stages passed all 28 restart calls. The shipping C#
reader reopened all four proposed YAML files and all four corresponding
database snapshots. An independent NTFS trace matched 634 events against
the four original pairs, substitutions and restorations. The Windows run
retained the original VM archive (SHA-256
`deaabb92b617cef4977a4c71684c17f6009ad38b64112810fa29141f6790dca4`).
The cross-target record is
`artifacts/rust/rw03-settings-stage-hosted-2fa06ef/four-targets.json`
(SHA-256 `5aa65b4e821ea8178fa3bff8b3f7f5aa620f172d46a540d1e2e37a635cff27b3`).

#### Discarding a private settings proposal

The drained writer or a freshly opened editor can discard the selected
proposal. After restart the editor requires the existing empty profile lock
and the approved live YAML. The host supplies the private backup root, profile
ID and sequence. It protects that root and excludes the shipping writer.
An ordinary resume leaves the proposal available for review. Explicit
discard renames its original link to `discarding.yaml` without replacing an
existing entry. That name records the decision for the next process. The
owner checks the original generation, both aliases, file ID and payload
before it truncates and flushes the file. A completed discard retains both
empty links and the original 204-byte receipt. The original readable
proposal and an already empty file are the two legal payload states after
the rename. Any other contents require inspection.
[Recovery implementation](../../rust/crates/ifw-persistence/src/recovery/settings_stage/discard.rs) ·
[Native startup and restart checks](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

A Fedora x64 fault trial used the production persistence path on seven fresh
stages. Six owners stopped under an external debugger and were killed on
either side of rename, directory sync, truncate or file sync. Each process
held the profile lock at termination. The seventh run was a normal control.
In every case a reader opened before the discard observed EOF on its
original handle after completion, and the original active profile and both
backup generations retained their contents. The captured source hashes,
breakpoint addresses, process exits and file identities are in
`artifacts/rust/rw03-settings-discard-product/death/runs/fedora01/result.json`
(SHA-256 `ffd6e2b052bd863386808ebd102566d22b6d6ada33236bdd79de52f90202e1df`).
The trial covers process termination on that filesystem. Power-loss behavior
on Windows and publication of settings to an installed application remain open.

The release-mode Fedora application also exercised four independent discard
stages with the shipping YAML and SQLite readers. Two proposals were
discarded by the original drained writer. Two were explicitly discarded
after reopening the editor. Eight fresh editor calls checked the prepared
or completed states. All four final inventories bound both empty aliases
to their original identity with exactly two links. The original staged
proposals used for the C# comparison remained separately available.
`artifacts/rust/rw03-startup-oracle-local/discard-owned-01/product-startup/result.json`
has SHA-256 `67a74d049f54805c19291831d72d5c31d367eb4a45756255c24d2b8d28ebafe2`.

At `68c1cfc` a second Fedora supervisor ran those six termination points
against the ordinary `storage_startup --begin-discard` editor entry point.
The debugger controlled only the six fixture processes. Each held the
original profile lock at termination. A fresh editor finished the recorded
discard, or waited for an explicit decision when the interrupted owner had
yet to rename the link. The live profile, three independent backups and the
separate discard stage retained their contents and identities. All seven
readers, including the uninterrupted control, reached EOF. The original
debug executable, compiler input hashes, GDB events and kernel lock probes
are bound by the receipt at
`artifacts/rust/rw03-settings-discard-application-death-68c1cfc/runs/fedora01/result.json`
(SHA-256 `8ef1fc7f87b762615717ac740b2b77fba20126f76c1611cf0a46adb77cc0a075`).

The shipping Apply service invokes its restart callback after successfully
writing the normalized settings. A failed access check, cancellation before
the write, or a write error leaves that callback uncalled. If the restart
itself fails, the written settings remain on disk. At `68c1cfc` all 15
existing C# service tests passed in a fresh build. The internal Rust discard
trial therefore compares the original configuration and store independently
of a successful Apply or a restart in the shipping application.
[Shipping service tests](../../src/ImmichFolderWatch.Tests.Core/Services/ConfigApplyServiceTests.cs).

In the local Windows x64 guest at `68c1cfc`, the NTFS directory notification
reported removal of the original name and addition of `discarding.yaml`.
The observer terminated the still-running editor at that point. A read
handle that permitted rename and denied writing kept the file at its
original 1,125 bytes. Both names identified NTFS file ID 562949953620892
after process exit. Once the reader released its handle, the freshly opened
editor finished the discard. Both names then identified the same empty
file, and the recovery manifest remained intact. The normal guest exchange
had also passed four discard stages and eight fresh editor calls.
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-discard-storage/process-termination.json`
has SHA-256 `454ab2fa78b33af6f0426476d1ba6e39c07786d37c1dd04e2918f9957ec4d4dd`.
[Local Windows storage procedure](../../tools/rust-qa/windows-local/storage.md).

At `68c1cfc` both Ubuntu targets and Windows ARM64 completed the same
four discard trials, 28 original stage verifier calls and eight additional
editor calls as the local Windows x64 guest. On each target the shipping
reader reopened four original proposals and four corresponding snapshots.
The archived terminal inventories identify two empty links to the original
file in each case. All six hosted workspace and storage archives are bound
by `artifacts/rust/rw03-settings-discard-hosted-68c1cfc/native-summary.json`
(SHA-256 `8a5df5caca149244f41c598c0c7e17df7abd7a29cbf5bc79bb0c3dc5b5594cd0`).
[Native workspace and storage run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46308764902).

The local Windows x64 workspace also passed 252 regular tests in 36
executables and the four separately run TLS cases. Both 3 GiB guest runs
shut down and released their overlays. The cross-target receipt
`artifacts/rust/rw03-settings-discard-hosted-68c1cfc/four-targets.json`
has SHA-256 `d6fe5ca0e0fc99b0926b071e7077451d8e7c5e20f215401f6f4770a4ad280e96`.

#### Continuing the original storage session after discard

A storage owner that has drained its queue can explicitly call
`QuiescedStorage::continue_after_discard` while the host still owns the
original logical session. The method checks the active YAML, lock, independent
backup generations and the completed discard of every proposal created by
that drain. A partially created stage requires inspection. When those checks
pass, the new queue takes the original SQLite connection, path comparison
mode, account context, album ownership generation and cumulative write
failure count. The original queue stays closed. An actual host restart performs the normal
last-sync callbacks, tombstone expiry and revocation of owned albums.
[Application entry point](../../rust/apps/immich-folder-watch/src/storage_session.rs) ·
[Ownership and failure tests](../../rust/crates/ifw-persistence/tests/recovery_set/settings_discard.rs).

Four release-mode Fedora trials continued storage on SQLite DELETE and WAL.
The C# reference reopened each corresponding post-activity snapshot. The
comparison retained the schema, all four tables and physical row IDs. It
also checked the original album token and the single startup clock call.
An independent Fedora fault trial exhausted the thread limit before the
new queue could start. The caller recovered its drained owner, retained its
lock and retried using the same database connection. A file-size limit
interrupted a proposal after its directory was reserved. Discarding a newer
complete proposal left the earlier incomplete operation pending. The
release-mode exchange after the callback fix is
`artifacts/rust/rw03-startup-oracle-local/continued-worker-lease-01/product-startup/result.json`
(SHA-256 `aad9d7155bbed0a463081167e3c91a056ca990f5a885d249256bb8447157c2b0`).
The two fault cases are in `artifacts/rust/rw03-resume-drained/native-observed-01/native.json`
(SHA-256 `c5e0a11ec9ac36a234b7034d24a8062d5457c23232a3f911b89982a22dc75315`).

A repair callback can own the last reference to its storage session. If it
closes that session on the database thread, the worker closes admission and
allows accepted work to drain after the callback returns. An explicit request
to wait for that same thread returns `ShutdownError::CalledFromWorker`.
The thread keeps the writer lock with the SQLite connection, including when
a callback panics or the detached thread's return value is dropped. A job
rejected by a full queue drops its callback after releasing the queue mutex.
The Fedora suite exercised all three paths. An independent source review
checked the connection and lease drop order in both normal return and
unwinding.
[Worker lifecycle](../../rust/crates/ifw-persistence/src/worker.rs) ·
[Callback shutdown cases](../../rust/crates/ifw-persistence/tests/recovery_set/settings_discard.rs).

At `e35fa3c` the storage comparison passed on all four targets. In the
local Windows x64 guest the shipping reader additionally opened independent
copies of each generation 301 and 302 from each journal mode. The active
album, synchronization clock, four tables and row IDs agreed with the
original snapshot. The source bound to the native executable transfers the
original SQLite connection to the replacement queue. The Windows ARM64
workspace initially refused a lexical album source derived from its
temporary directory. At `cc3e8a1` the test uses an ordinary native source
label and the corrected Windows ARM64 workspace passed 258 regular tests.
Both Ubuntu workspaces and Fedora passed 279 each. The original four-target
comparison, including the initial workspace failure, is
`artifacts/rust/rw03-contained-resume-hosted-e35fa3c/four-targets.json`
(SHA-256 `2edb979866ecacdf0354864ea04822605ca2fb0d686e85fa762486c631b91bcf`).
[Original native comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46311114821) ·
[Corrected native comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46312201591).

The corrected release-mode native comparison at `cc3e8a1` passed all four
continuations on each target. In the local Windows x64 guest, four additional
invocations of the shipping C# reader opened copies of precisely the
generation 301/302 snapshots. Their tables and row IDs matched. The same
guest passed the original stage and discard cases. Its complete storage
receipt is `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-continued-cc3e8a1-storage/verified.json`
(SHA-256 `3db1fa03e491204a4fa581e815a5411864d1c8b37768ca8f80931042509e3b17`).
The separate Windows x64 workspace passed 256 regular tests and four TLS
cases, including the corrected album case and both callback regressions.
Both guests shut down and released the single 3 GiB slot.
The aggregate receipt for all four native targets is
`artifacts/rust/rw03-contained-resume-hosted-cc3e8a1/four-targets.json`
(SHA-256 `3f4fd1f4b5e8703976d072212f23d854eb72455319b962a2131ee6eee1af8501`).

#### Applying checked settings on a private Linux profile

`BackedUpSettingsApply::publish` consumes the checked edit after its original
worker has drained. The host owns the private profile, separate private rollback
root and their stable names and excludes legacy writers throughout. A normal
startup samples the database identity through a metadata-only descriptor.
The publisher checks that identity again before preparing the replacement.
The separate rollback generation still contains the original YAML and complete
SQLite snapshot. [Application entry](../../rust/apps/immich-folder-watch/src/settings_session.rs) ·
[Publication and recovery](../../rust/crates/ifw-persistence/src/recovery/settings_publish.rs).

The private preparation contains `apply.manifest` and `exchange.yaml`. The
324-byte big-endian `IFWAPL01` record embeds the sealed recovery manifest,
the checked YAML length and SHA-256, and the native identities of the profile,
backup root, live database, writer lock, original YAML and proposed YAML.
Both files and their directories are flushed. A no-replacement rename publishes
the complete directory at `settings-transactions`. An interrupted preparation
stays under its unique `ifw-preparing-<sequence>` name for inspection and
cannot authorize a save. Ordinary startup refuses a pending transaction.

Under the same lock, the Linux adapter atomically exchanges the two ordinary
single-link files using their held parent directories. The old reader retains
the original bytes. The proposed inode becomes `config.yaml`. After comparing
both files again and flushing both directories, a no-replacement rename retires
the reservation to `ifw-applied-<sequence>`. Its private `exchange.yaml`
retains the original inode. The host must protect these history directories
along with the profile and rollback backups, including previous API keys.

After an interrupted call the host supplies the expected profile ID, sequence
and approved YAML digest independently. Recovery reacquires the persistent
writer lock and compares the original rollback generation, file contents and
both identities. It can complete either side of an interrupted exchange and
read back an already completed history while its configuration is still active.
Before the exchange the owner can also withdraw approval explicitly, for
example if the filesystem refuses the native operation. Its private
`ifw-withdrawn-<sequence>` retains the proposed bytes for inspection.
A withdrawn sequence cannot authorize a subsequent exchange.
[Recovery tests](../../rust/crates/ifw-persistence/tests/recovery_set/settings_publish.rs).

After publication `QuiescedStorage::restart_after_publication` verifies the
completed history, closes the old connection and carries the original writer
lock into normal startup. A fresh rollback sequence records the published
configuration before the new worker revokes old album authority, restores
the saved account's clock and expires tombstones. A restart failure leaves
the published YAML in place. The application tests observed lock contention
during the old connection's closure, the new connection's startup and expiry.
The old queue stayed closed and the new worker refused the old album token.
[Application restart tests](../../rust/apps/immich-folder-watch/src/storage_session/published_restart_tests.rs).

On Fedora x64 the native release example applied the checked edit and restarted
the worker with each SQLite journal mode. The original reader still saw the
original inode. A fresh Rust editor and the shipping C# reader opened the
published configuration. Generations 402 and 502 contained the original and
new YAML respectively. Each standalone SQLite image matched the independent
control for the schema and every row ID in the four state tables. In both
cases the old queue and its album token were refused after restart. The
original run is `artifacts/rust/rw03-startup-oracle-local/private-publication-restart-01/product-startup/result.json`
(SHA-256 `e9a1d190c05c54c2b4208dde25c60adc7a1e26df4a556b7e5517d9128e85cc98`).
[Native exchange](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

On Btrfs an external observer killed that release executable ten times across
the reservation, exchange and final archive renames in DELETE and WAL modes.
Four additional fresh recovery processes received a kernel flush error before
the exchange and preserved the active YAML and backups. Subsequent recovery
reopened the correct result. The workspace and the fault trial used the same
release ELF (SHA-256 `cb876228bcd89a20c01f419856408315a8da920c0793a5de1b8d9b96320f7ea3`).
The original observations are in
`artifacts/rust/rw03-linux-publication-faults/final01/result.json`
(SHA-256 `172b9b018d5224c14c2d2e0cbfd6cec1e9e5a4a252d091e60fabc0fc64a69c3a`).
The shipping reader opened the active YAML and separate copies of all twelve
backup controls, preserving their physical row IDs. The detached C# readback
`final01/shipping-after/verified.json` has SHA-256
`2e7723f1a3e3b2735d8b4a2065deafe50f264f7e9c133e686b35089fd12a0ba2`.
[Native process and flush faults](../../tools/rust-qa/storage/publication-faults/README.md).

At `fc86f79` Ubuntu x64 and ARM64 each ran the publication and worker
restart with both SQLite journal modes. The shipping reader opened the new
YAML and its store reopened a rollback copy. An independent reader compared
six databases per case, including both backup generations, against the
expected contents and row IDs. Fedora and both Ubuntu hosts passed 291
regular workspace tests each. Fedora passed all 18 native checks.
Windows ARM64 passed 258 regular tests and exercised its four staging,
discard and continuation cases. The six original hosted archives are
bound by `artifacts/rust/rw03-linux-settings-publication-hosted-fc86f79/native-summary.json`
(SHA-256 `c56b7643d15c5c630477ecbb32f7840bf685273a01f9c842e8dd4daec3c0b83c`).
[Ubuntu workspace and storage archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46317825740).

The corrected editor readback at `3c89efc` matched both journal modes on
both Ubuntu targets. Each report contained the expected boolean and the
approved YAML digest. The six native source and runtime archives were
verified against their Actions digests. The aggregate
`artifacts/rust/rw03-linux-settings-publication-hosted-3c89efc/native-summary.json`
has SHA-256 `16fbc75bf9730c652dd74091d2714c09d10813ee7295217e00d6a34e1939fb33`.
[Corrected native workspace and storage comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793296).

The local Server 2025 x64 VM passed 256 regular tests from 36 native
test programs plus four separate TLS cases at `fc86f79`. On a fresh
3072 MiB guest the storage comparison covered four stages, 28 verifier
calls, four discards and four worker continuations. The shipping C#
reader opened all four returned continuation backups. Both guests shut
down and their base media matched the original hashes. The workspace
and storage validation reports under
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-publication-fc86f79-{workspace,storage}/`
have SHA-256 `8e65fc602e6ba3629b4b537df5f726b228e3c08514b6add8e24f9d9ca4611b72`
and `62f8953e2d5bb9348c701a327c68fa1bab63e2c486ab08258535a15a4956d3c0`.
[Local x64 storage observer](../../tools/rust-qa/windows-local/storage.md).

At `3c89efc` the local Windows Server 2025 x64 guest also verified the
combined SQLite and WebSocket executable, all five held-file upload retries,
and filename edits in both the ordinary CPU editor and its wgpu control.
The native Explorer menu reopened the editor, replaced its inventory worker
on Restart and stopped the replacement on Quit.
[Original x64 guest and compiler receipts](../../tools/rust-qa/windows-local/README.md#editor-uploads-and-explorer-menu-at-3c89efc).

On Fedora 45 x64 the signed 3.0.4 Flatpak and the Rust editor used two
private branches of the same application ID. The tray restarted inventory
worker 12 as worker 63. Both workers scanned the synthetic files and exited
cleanly. The signed GUI reopened after Rust quit, and the disposable user
installation was empty after cleanup. The original observer result in
`artifacts/rust/shipping-flatpak-interop/same-id-0v6xe03w/result.json`
has SHA-256 `707d30c92e871528b0730b8e8dba21b3fa124bd4daf7da45ecc12a7283b181e0`.
[Installed tray observer](rw02-instance.md#restart-and-quit-from-the-installed-rust-tray-with-live-inventory).

Both Ubuntu Plasma archives bound their native GUI and worker to the
same 14 worker sources as Fedora. The installed observer selects the
measured worker for the compiler host. The independent archive readback
`artifacts/rust/rw03-private-publication-workers-fc86f79/verified.json`
has SHA-256 `7516104c3416925a6a0fa9e135d6c7c2e4e3d3310577e3f7730f32a71a910521`.
[Original Ubuntu worker builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46317825975).

Independent review of the product at `342d3ff` covered the private
namespace, pending and archived acknowledgements, both sides of the
exchange, and writer lifetime across the new SQLite connection. The review
found no blocking defect within that scope.

At `3c89efc` a native Ubuntu x64 guest acknowledged a settings save in
each SQLite journal mode. The host terminated its own QEMU process and
booted the same ext4 disks again. In both cases Rust rejected an incorrect
digest, confirmed the original receipt and reopened the edited account.
Both original backups, six bound filesystem identities and every row ID
in the four tables survived. In WAL mode the test committed an edit to
a 4,152-byte WAL while the main database still had its original hash.
A separate offline read of the final disks matched the live database and
both backups to the expected change. The records in
`artifacts/rust/rw03-linux-publication-powercut-91fybr4x/` are bound by
`result.json` (SHA-256 `016b3bad1c3ff7e4873dd9232e5f57a98f44d6cb85eed996c3ba7710879a5987`)
and `offline-result.json` (SHA-256 `5848762d0562402307394e2fda7b992325373ce65b3819d82f1a8764904c260c`).
The host remained powered and the guest device numbering was stable.
[Abrupt guest shutdown and offline disk comparison](../../tools/rust-qa/storage/publication-powercut/README.md).

Installed-profile admission and power loss during the exchange remain open. The separate [NTFS comparison](rw02-cross-session.md#retaining-the-original-reader-across-an-ntfs-settings-replacement)
identifies the tested sharing and replacement flags on the local x64 VM.
The [Windows original reservation](#reserving-the-original-configuration-on-a-private-ntfs-profile)
binds the real writer and configuration handles before replacement.
The [private NTFS apply](#applying-checked-settings-on-a-private-windows-profile)
also binds the replacement and the surviving original after its readers close.

#### Reserving the original configuration on a private NTFS profile

The Windows settings session can reserve the original YAML after checking
the edit, draining the worker and sealing its SQLite and configuration
generation. The host controls both private directories and their ancestors,
supplies the profile ID, sequence and approved proposal digest, and keeps
legacy writers excluded. The profile uses local NTFS. Its canonical name
check has room for 4,096 entries including the witness.

The backup root holds the normal checked proposal and a separate
`ifw-original-<16-digit-hex-sequence>.manifest`. Its fixed `IFWORG01`
record includes the sealed generation, approved proposal digest and seven
native identities in order. These identify the profile directory, backup
directory, writer lock, live database, proposal, live receipt and original
configuration. Rust writes the same record to a unique live receipt,
flushes both copies and reads them back. It hard-links the live receipt
to `settings-transactions` to block ordinary startup, then links the held
original configuration to `ifw-rollback.yaml`. An earlier reservation
for the same unchanged configuration has its own receipt identity.

A fresh process claims the existing writer lock and verifies the sealed
generation, the staged proposal, both receipts and the two pairs of names.
It reads the original bytes through the rollback name. Withdrawal opens
that name itself and removes its link. After checking the surviving
single-link original it removes the guard belonging to the same receipt.
It can also finish withdrawal if the first process stopped between the two
link operations. If both links are absent, withdrawal confirms the surviving original
and receipt. This state also occurs if preparation stopped before the first
link. The confirmation makes no claim about which transition occurred. A partial preparation can leave private files for inspection.
A foreign guard or a mismatch requires inspection under the original ownership.

On the local x64 NTFS guest at `25249dd` both product recovery tests passed,
including two successive saves and a guard left after rollback-name removal.
A filesystem test expected error 32 while another reader denied delete
sharing on the original name. NTFS allowed removal of the other name.
A separate five-case check opened each name in turn. With delete sharing
denied on the witness itself the selected open returned a sharing violation
and both names survived. With sharing allowed on either name removal
succeeded. Marking the file read-only caused disposition to return error 5
and preserved both names. The regression test now checks the original
reader and the witness reader independently.

At `25249dd` the local Server 2025 x64 guest ran the original application
storage executable in both DELETE and WAL modes. Eight process IDs covered
reservation, inspection, withdrawal and confirmation. In each journal mode
the native directory observer saw guard creation before rollback-link
creation and rollback-link removal before guard removal. Both original
file IDs survived with one remaining link. Independent reconstruction
matched both 340-byte manifests to all seven observed IDs and the sealed
generation. Four shipping C# reads reopened the active and sealed copies.
The netless 3072 MiB guest shut down and released the slot. Its
`artifacts/rust/local-windows-server-2025-x64/20261130/rw03-original-reservation-25249dd-storage/original-reservations-verified.json`
has SHA-256 `042809e5170e51604a52147232cbc9d6149a34bd8c63d47321699cc681267bf1`.
[Original x64 compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46329724707/artifacts/15338385365).

On the same disposable x64 guest, `5304299` passed 262 regular tests
and four separately executed TLS and permission cases across 36 native
test executables. The corrected sharing test and both reservation tests
passed. The test certificate was removed and the guest shut down.
The local `artifacts/rust/local-windows-server-2025-x64/20261130/rw03-original-reservation-5304299-workspace/verified.json`
has SHA-256 `5c8c9334fe250255e3d47da557eea888c23f26f42305c49d672616eb35e86fea`.
[Original x64 workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46331627407/artifacts/15337644575).

The local x64 guest also ran the ordinary binaries from the `6f62fab`
combined compiler. SQLite and all five held-file upload cases passed.
After reopening the filename editor the wgpu build showed 209 changed
pixels and the CPU build showed 177. Explorer Open, Restart and Quit
reopened the editor and replaced and stopped the worker. The guest restored
its original desktop and shut down. Its
`artifacts/rust/local-windows-server-2025-x64/20261130/ordinary-dual-6f62fab/verified.json`
has SHA-256 `b501b57192c6c225468c5de8b7e0d3936a1137b0da74b4e7133165f2a4c77820`.

The corrected `5304299` workspace on Windows ARM64 passed 264 native
tests. These included the two selected-name sharing outcomes and both
application recovery cases. Native Ubuntu x64 and ARM64 each passed 291
workspace tests. The ARM64 Windows test log has SHA-256
`6144325a962287abc7c1d323c35d520ceb9d2c985c22adc3e84540b543baf8ee`.
[Original ARM64 workspace archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46331627451/artifacts/15339540439) ·
[Native Ubuntu jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46331627451).

At `5304299` the separate encrypted loopback SMB run on Windows ARM64
returned error 3 when the two local-profile tests tried to reserve a
file on the UNC path. The local NTFS workspace and both journal-mode
storage checks passed. The SMB fixture now checks that an intact single
file stays single on refusal and that both names of a pre-existing pair
survive a refused withdrawal. It requires an observation for each case.
The host removes its private share and backing directory after testing.

At `a1e11e5` the local Windows x64 guest and hosted Windows ARM64 each
passed all 18 file-handle tests on an encrypted SMB 3.1.1 share. Each
log recorded one reservation refusal and one withdrawal refusal. The tests
checked the surviving names, native identities and bytes. On x64
the same executable also passed the 18 cases on local NTFS. It ran as
a standard user. The client's private share and the server's open marker
matched over `::1`. The guest removed the share, its backing directory
and its temporary Microsoft loopback adapter before shutdown. The x64
archive `artifacts/rust/local-windows-server-2025-x64/20261130/smb-handles-a1e11e5/qualified-inputs-and-evidence.zip`
has SHA-256 `7090f4f149d56e11183631b2b37e0475e052cda70482fb21e81288ff031539a4`.
On ARM64 the native workspace passed 264 tests. Its separate UNC run
passed five unit and 18 integration tests and confirmed share and directory
removal. The original ARM64 archive has SHA-256
`cf4f1dd5317018e31b586e0b95a98c27015c3a5c8504be746406376b10c548a6`.
[Windows x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46334852795/artifacts/15339638514) ·
[Windows ARM64 native results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46334852881/artifacts/15340041931).

The Windows ARM64 storage job at `25249dd` also passed. The original
archive matched all 435 selected source files. Independent readback
reconstructed both receipts from the seven native identities, the sealed
generation and the approved proposal. Fresh processes inspected and
withdrew each reservation. The four shipping reads preserved all row IDs
for five mappings, two accounts, an album and a repair in each journal mode.
The local readback `artifacts/rust/rw03-original-reservation-hosted-25249dd/original-aarch64-pc-windows-msvc.json`
has SHA-256 `efd9e4ab1cf51fbec42af2cd5177931b5b776bb03b0e7aea2defde869acde4d1`.
[Original ARM64 storage archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46329724659/artifacts/15338582002).

On Fedora x64 the `5304299` workspace passed 291 tests and all 18 native
checks. The `25249dd` storage comparison covered 32 synthetic
initializations with 64 generations. The original shipping readback
passed all 40 assertions, including committed WAL contents. Its
`artifacts/rust/storage-native/original-reservation-25249dd/result.json`
has SHA-256 `c452abae142da6e1be6b104ee6270b68525855c86bb97690fd94bf10cf5e45d9`.
Both Windows targets type-checked the persistence library, its integration
tests and the application example after the missing seek trait was imported.
The independent review of the corrected private reservation identified no
remaining blocking source defect within its ownership and restart contract.

This original-only operation covers reservation and withdrawal before Windows
replaces the active YAML. The separately versioned application operation below
authorizes a specific replacement. Installed-profile admission and power-loss
durability remain open.

#### Replacing a two-link original through its held NTFS directory

A separate local x64 experiment selected the active name relative to the
held profile directory. The NTFS original already had its rollback link.
The private writer kept its existing lock and directory sharing throughout.
With delete sharing on the active file, replacement installed the native
ID of the candidate at `config.yaml`, removed the candidate name and
preserved the old ID and bytes at the rollback name. A fresh process read
both files after the original readers closed. Denying delete sharing on
the active name made Windows return error 32 and preserved all three names.
Denying it on the rollback name allowed replacement and preserved the
original there. Across the three cases six peer lock attempts were refused
and three fresh processes acquired the same lock after the owner exited.

The fixture used information class 65 and the replace and POSIX flags on
one local NTFS volume. The self-contained
`artifacts/rust/local-windows-server-2025-x64/20261130/ntfs-relative-replacement-01/qualified-inputs-and-evidence.zip`
has SHA-256 `54f5b4b56458d6ed61e41b8cad37917cdcd9a1088e01b4b3fe43037080a6a3f9`.
The product now uses this NTFS operation under the private publication
contract below. Power-loss and installed-profile cutover remain open.
[Windows file information classes](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class) ·
[Rename structure and sharing flags](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information).

#### Applying checked settings on a private Windows profile

The settings session publishes the approved YAML after the original worker
has drained and sealed a generation. The host owns the private directories
and their ancestors, excludes other writers and supplies the profile ID,
sequence and approved digest independently. The profile must reside on
local NTFS. The backup directory may be on a separate volume that supports
the private staging and backup operations.

The backup root contains the sealed YAML and SQLite generation, checked
proposal and `ifw-apply-<sequence>.manifest` (16 lowercase hexadecimal
digits). Its 372-byte `IFWAPW01` record holds the 132-byte generation,
proposal length and SHA-256, followed by eight 24-byte native identities.
In order these identify the profile directory, backup directory, writer
lock, admitted database, staged proposal, live receipt, original YAML and
new YAML. The new YAML is copied onto the profile volume and read back.
The checked names in the profile share the same per-sequence prefix.

| State | Active YAML and rollback | Approval |
| --- | --- | --- |
| Prepared | The candidate has its own ID. The rollback name links to the original. | `.receipt` and `settings-transactions` name the same record. The guard is created first. |
| Replaced, awaiting confirmation | `config.yaml` has the candidate ID. The rollback name holds the original ID and bytes. | The guard still blocks ordinary startup. |
| Applied | Both survivors have one link each. The candidate name is absent. | The guard has been renamed to `.applied` and still shares the receipt ID. |
| Withdrawn before replacement | The active original and the uninstalled candidate each have one name. | The receipt was renamed to `.withdrawn` before removal of the rollback link and guard. |

A fresh owner checks both identities even for identical YAML. It can finish
an acknowledged decision after a process exit. After replacement it may
only confirm that replacement. If retiring the guard fails after the active
file has changed, the caller receives `PublicationUncertain` and can recover
with the same approval. An older approval cannot withdraw a later
save. A successfully drained session can reopen the published settings and
start a worker under its existing lock, with a fresh backup sequence.
The earlier `IFWORG01` format still authorizes only its original reservation.
See the [native storage checks](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

At `86b95dc` the native ARM64 storage trial found a diagnostic error after
replacement. A reader held `settings-transactions` without delete sharing.
The worker kept the approved YAML at the active name, the original at the
rollback name and the guard intact, but reported `InvalidFile`. A fresh
process completed the save in both DELETE and WAL mode. At `a2a725f` the
product reports `PublicationUncertain` if it cannot retire the guard after
confirming the replacement. This gives the caller a specific recovery action
before it restarts the worker.
[Original ARM64 storage archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46338582770/artifacts/15342315848).

At `a2a725f`, Windows ARM64 and the local Windows Server 2025 x64 guest
both returned `PublicationUncertain` for the two actual sharing failures
in DELETE and WAL mode. The first failure left the original active. The
second left the approved file active, retained the original rollback link
and kept ordinary startup blocked. A stale approval was refused and two
fresh processes confirmed the same receipt. In the ordinary save a new
worker held the original lock, refused the old queue and album handle,
read the edited account and sealed generation 502. The shipping editor
read the new configuration, and shipping storage opened a private copy
of the pre-change generation 402. The SQLite catalog and every row ID in
its four tables matched the independent control.

The x64 guest independently reopened all eight native identities in each
journal mode and matched the 372 receipt bytes, the two names of the
archived acknowledgement and both surviving configurations. Its compiler
archive was `15341851913`. The original guest transfer had SHA-256
`df490012feb882c9dcd819e999cfa31e1f293168a153220e9beedc1b342425d0`.
The independent x64 replay under
`artifacts/rust/local-windows-server-2025-x64/20261130/private-ntfs-publication-a2a725f-storage/publication-verified.json`
had SHA-256 `811d4cc9ff1fdb355fd02b7ec7a209e8d9490aa7f4f34475c695ef6a3e2df56d`.
Windows x64 passed 273 regular tests and four separate TLS checks. Windows
ARM64 passed 275 regular tests and the 27 checks over encrypted SMB 3.1.1.
Fedora and Ubuntu x64 and ARM64 passed 291 regular tests each. Both Ubuntu
targets also verified the shipping worker's download, upload, delete and
timestamp-repair restarts from the Rust backups. The combined readback
`artifacts/rust/rw03-windows-apply-a2a725f-evidence/native-summary.json`
has SHA-256 `4c7885f75cf8c2e36fec0c1d283bc4b67a4da2bafdeb8258306263da1b9068cf`.
[Native Windows ARM64 and Ubuntu checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46339963285) ·
[Local x64 compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46339963294).

On the local x64 VM the same recovery test executable also published
settings with the backup on a second NTFS volume. The standard account
could create files with the fixture's initial device permissions but could
neither rename nor delete a control file. SQLite then refused the initial
backup before application. On a second fresh VHD, adding delete access at
the device allowed both controls and the complete product test to pass.
The staged and sealed copies stayed on the backup volume. The new active
YAML and the original rollback file stayed on the profile volume. The
marker survived and both test VHDs were removed. The paired guest ZIP under
`artifacts/rust/local-windows-server-2025-x64/20261130/private-ntfs-publication-a2a725f-volume-rights/`
has SHA-256 `90b3f0dc85b7f9b64f4830affc66de02b19f9eb0539ac3b679f8d07a8112a665`.

The installed Linux interop observer accepts the three worker executables
measured with this change. On Fedora x64 the installed Rust tray restarted
its inventory worker and quit, then the signed 3.0.4 app reopened. On both
Ubuntu architectures the original worker tracked the changed inventory
while its GUI was hidden, then drained on Quit. The ARM64 Plasma menu also
replaced the worker (PID 100 to 280). The x64 Plasma guest could not be
reconstructed in this run because the Ubuntu snapshot returned HTTP 503.
The jobs retained the separate desktop and worker results. All three
binaries were refused by the preceding observer and accepted after pinning
their native receipts. The archive comparison is
`artifacts/rust/rw03-ntfs-application-workers/verified.json` (SHA-256
`e992f094ad491966f7cdb0070466e144158df61023de3d0c10f356148549ce8e`).
[Native Ubuntu worker and menu observations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46338582954).

At `da032b2` both Ubuntu targets completed reconstruction and passed the
physical Plasma Open, Restart and Quit trial with the original GUI and both
workers on each host. [Two completed native menu trials](rw02-plasma.md#native-ubuntu-menu-at-da032b2).

#### Abrupt guest loss after an acknowledged Windows save

**Failed on local Windows Server 2025 x64 at `a2a725f`.** The standard
account used the same native storage executable as the ordinary publication
trial (SHA-256 `f696a1f54fef6dd9737d70f47f5629f8262cadd44447ad46ac10a8c5465d0220`).
Each disposable guest committed a synthetic row edit, applied the known
YAML proposal and acknowledged sequence 402. The host checked its approval,
the receipt and both sealed generations, then terminated its own QEMU process
with SIGKILL. The guest had one private OS overlay, 3072 MiB and no network.

| SQLite mode | Time from observed acknowledgement to SIGKILL | Result after restart |
| --- | ---: | --- |
| DELETE | 33.724 ms | Windows failed to open the rollback name. An independent unmounted NTFS read after that boot found the original bytes at `config.yaml`, the approved bytes in the candidate and no rollback or `.applied` name. |
| WAL | 25.570 ms | Windows saw the original file ID at `config.yaml` with one link and 604 zero bytes. The rollback name, guard and `.applied` were absent. The candidate and stage held the approved bytes. The two surviving receipt copies matched the original acknowledgement. |

For both runs all six file hashes across sealed generations 2 and 402
matched their pre-cut values. The WAL edit had committed in a 4,152-byte
WAL while the main database hash stayed unchanged. The three additional
diagnostic copies in `before-publication` also contained only zero bytes
in the WAL guest. These are separate from the two sealed product backups.
The native observers stopped before invoking application recovery or the
C# reader because the expected rollback file was missing. The DELETE guest
needed a copy of the original test firmware variables to boot the same OS
overlay. Its first recovery boot had stalled before an OS disk read.
The WAL test preserved a copy of the OS overlay before any recovery boot.

The native WAL publication and recovery serial streams have SHA-256
`97a7e1c429c315e38b33c0fb7281bd0c08eb511efbd112db4e51854501e6227f` and
`17d79032d92ef8d13626634d32189c7a2bcd5b5f34b84aedc7ac0482c5ffbc1e`.
The DELETE publication and recovery control streams have SHA-256
`7dbff37e70f7c2179d1587ba841922deef23552ab84ec6d41e705ae160bde15f` and
`6a31e5b9b8363305c37c76fe79598148a90340f67cab9110c7fba76c40eb285f`.
The independent DELETE inventory is retained under
`artifacts/rust/rw03-windows-apply-a2a725f-evidence/delete-post-control-ntfs/result.json`
(SHA-256 `a27ad0f1570c4d9e6e7d2c3c9b94bfbe9fab76e9341d14cdc7f1f4f697475607`).
For WAL, the unmounted reader could not enumerate the synthetic directory
on the untouched pre-boot disk. After Windows had mounted it on the recovery
boot, the same reader on a separate frozen copy found the 604 zero bytes and
the missing rollback name. SQLite integrity, schema and every row ID in all
four tables matched the independent control, including the size of 8,742
committed in the WAL. The two offline results are in `wal-pristine-ntfs-r2`
and `wal-post-control-ntfs` beside the DELETE inventory. Their SHA-256 digests
are `9d7cc4993774804413672d67c6d5420f941ca5142b25a61606c243ab8c208b37`
and `c57cf1af0a04a7655da00016566b665e9bf4b82a406a77ec32f72959c4bfbe34`.
Windows acceptance requires a corrected executable to retain the acknowledged
active YAML, original rollback, receipts and SQLite generations across
both abrupt guest stops and reopen them in Rust and the shipping reader.

The corrected storage path flushes the admitted original, its rollback name
and the guard before replacing the active file. Before returning success it
flushes both surviving files, the decision name and the local backup
directories. A fresh process repeats the checks against the approved digest
and the recorded NTFS IDs. New publication requires both roots on local NTFS.
An existing V1 transaction with a remote backup and an already installed
local replacement can be reconciled explicitly. The return value describes
the observed backup bytes. The remote host controls their durability.
The Windows x64 compiler type check for `recovery_set` and `storage_startup`
and all 29 Fedora recovery tests passed.

**Passed on local Windows Server 2025 x64 at `ab0ea09`.** After a successful
Save, the host terminated two independent disposable guests, 61.231 ms after
observing the acknowledgement for DELETE and 57.699 ms for WAL. At the
first inventory after reboot the approved active YAML and the 604-byte
original rollback retained their expected NTFS identities and
contents. Rust confirmed the saved state and both sealed backup generations.
The shipping reader reopened the active and rollback configurations and
observed the synthetic committed size of 8,742. Before the WAL cut its main
database was unchanged and the committed edit was in the 4,152-byte WAL.
All seven original disk and firmware files retained their full digests in
each trial. This result covers the checked storage publication operation on
the private local NTFS profile.

The two `result.json` files under
`artifacts/rust/local-windows-server-2025-x64/20261130/ntfs-cut-ab0ea09-storage/`
bind the compiler, media, serial and recovery evidence. Their SHA-256 values
are `98693e1007343df55bb38421c7204ffd35bb7277f1585f096f3e68f756531155`
for DELETE and `8948955b44f19efe7ac3de33c7a4e333a7416f0cf7cd5c3631218fa582d8394d`
for WAL. [Local abrupt-restart fixture](../../tools/rust-qa/windows-local/publication-powercut/README.md).

The same local desktop also ran 26 handle tests on NTFS and all 26 on an
encrypted SMB 3.1.1 loopback share. The standard user verified that a remote
profile refuses settings publication before staging and reconciled the V1
record for a remote backup only after the observed local NTFS replacement.
The server independently identified the open marker for the same account.
The supervisor confirmed removal of the private share, its data and the
loopback adapter. The local `ntfs-cut-ab0ea09-smb/verified.json` receipt has
SHA-256 `bf83c1c9bd03d296a29d608a66e60b41a2e32625ac4b157d53dc4006ba932ca7`.

#### Linux configuration replacement after process termination

A separate Fedora x64 experiment applied the proposed replacement to private
synthetic profiles on Btrfs and tmpfs. Recovery opened the profile in a new
process and checked its original sealed YAML and SQLite generation. It could
identify the active YAML after termination before or after rename, including
interruptions while removing either auxiliary hard link. On each filesystem
119 cases included 269 actual process kills. Recovery confirmed 30 original
files, 24 replacements and eight previously completed transactions. All 57
ambiguous cases preserved the observed entries, identities and file contents.
The raw observations under `artifacts/rust/rw03-linux-config-cleanup/native/`
are bound by `result.json` with SHA-256
`085482e308207af0d728eae8b34d71f867d040d793f8d8d4e5f494ea8d3a646e`.

The experiment requires an exclusive writer, a private transaction directory
on the same filesystem, stable file handles on the same mount, and the
filesystem's support for hard links and unnamed temporary files. The product
still requires a durable format decision, evidence across reboot or remount,
and safe admission of an installed profile before it can publish an edit.

### RW-03 initialization of existing databases

The [initializer](../../rust/crates/ifw-persistence/src/initialization.rs)
takes an existing, admitted v0/v1 database and its known journal mode. It
reserves the SQLite writer, publishes a consistent backup from a second
connection, creates missing optional tables, backfills newly created account
history from synchronized entries and commits under the same reservation.
A later failure retains any confirmed backup. The returned error reports
whether the source transaction rolled back or requires inspection. Callers
must own the profile and keep its database and journal names stable throughout
the operation. Establishing that ownership during live application handover
remains a separate requirement.
[Native comparison procedure](../../tools/rust-qa/storage/README.md#initialization-of-existing-databases).

On Fedora x64, the package passed all six new integration tests. Every
one of the 64 C# layouts was exercised under both rollback journal and WAL.
A reader blocked an actual commit after the original backup was published.
Rust reported the rollback and the backup path, and a retry succeeded.
Separately, the shipping C# store and the Rust initializer produced the same
four tables, values and row IDs in 32 native fixture cases. Both starts were
checked, including the account clock after a metadata-only edit. Independent
review verified every original and both generations against the shipping store.
The Fedora receipt under `artifacts/rust/rw03-initialization-local/differential-02/result.json`
has SHA-256 `251f20dcd9e1cb645882f834737852a2ec5e8d98342b8039db479f76ed25effd`.
The same directory retains the Rust executable and both C# assemblies.

At `025a367` the Fedora workspace passed 95 tests. An additional process
interruption trial held a reader until the Rust initializer had published
its backup and created a rollback journal for the pending write. The trial
terminated the Rust process in all 30 layouts that required a write. The two
complete v1 inputs served as controls. After termination, a second Rust start
reported the unfinalized journal and left the original database and journal
bytes intact. In each case a fresh profile restored from the published backup
initialized successfully. The shipping C# store reopened those profiles and
the controls and matched all 32 independently initialized references across
the four tables, including row IDs. The Fedora receipt under
`artifacts/rust/rw03-initialization-interruption/025a367-02/result.json`
has SHA-256 `b401b14d727a848d352847f1e64116cdb3e9c22e3da50129a67b7a125c0e2ec3`.
This trial exercised process termination before commit in rollback-journal mode.

A second Fedora trial at `a93ba03` interrupted a larger backfill after
SQLite had written pages to the main database. The file grew from 37,445,632
to 37,502,976 bytes, and the 5,632-byte journal retained its recovery header.
The initializer refused the interrupted pair without changing either file.
Starting a new profile from the published backup preserved all 80,004 mappings
and produced the same 80,002 account records as shipping C#. On a separate
copy, SQLite replayed the journal and recovered the exact original v0 file
hash. On another copy the shipping C# store recovered the pair and reached
the same v1 state as Rust. Both receipts and the original files are under
`artifacts/rust/rw03-initialization-interruption/`. The
`spill-a93ba03-01/result.json` digest is
`95bdaa24aa12427643174eee7e029ce3c02cd3dc8cc8b3220540692983a1e591`.
The `legacy-recovery-a93ba03-01/result.json` digest is
`1434a82d77f84f9c3ee2b2aea8579861a1656a520d6a4109f28f90be30aedbad`.
Independent inspection verified the journal checksum and reconstructed the
original v0 hash from the saved first page and original 9,142-page length.
Live recovery still needs a durable record tying the profile, configuration
and backup to the interrupted migration under exclusive writer ownership.
Restoring an older generation after transfer activity also requires
reconciliation before deletion resumes. [Cutover protocol](../rust-rewrite-plan.md#cutover-protocol).

On Fedora x64 the shipping 3.0.4 configuration writer replaced `config.yaml`
while another process held `BEGIN IMMEDIATE` on the sibling database.
The second SQLite writer returned `SQLITE_BUSY` before, during and after
the save. A held configuration handle continued to read the original 646
bytes. Reopening the same name returned a different inode with a changed
configuration of the same length. The database hash, row IDs, four tables and schema version stayed
unchanged. This establishes why a migration must own both files and bind the
original configuration bytes to its specific SQLite backup before changing
the schema. The native shipping observation under
`artifacts/rust/rw03-config-generation-5a1afc1/native/result.json`
has SHA-256 `816707562621d16a52eccbbb687264e3bd7c94577e26f84395611f08bdddd818`.

An offline dependency trial added the previously qualified SHA-256 reader's
`sha2` 0.11.1 dependency to a private copy of the persistence package.
The four target graphs reproduced the reviewed features and notices. All
existing registry entries stayed pinned. The trial added nine registry
entries, including the conditional Linux ARM64 `libc` dependency. The
receipt under `artifacts/rust/rw03-recovery-graph-5a1afc1/01/result.json`
has SHA-256 `bb4fe60b55137b1910f519ec5e95aa0bba2460d2ed02dd1f8406f8a304c3ddab`.
The [paired recovery implementation](#rw-03-paired-configuration-and-database-recovery) uses this graph. Exclusive application admission remains open.

Six Fedora backup attempts ran the initializer with per-process file size
limits of 0, 4,096 and 8,192 bytes. Each reported a backup failure and
rolled back, leaving the original file hash and directory contents intact.
Without the limit each retry successfully reused the same backup sequence.
The `file-limit-a93ba03/result.json` digest under the same directory is
`dfc7f9389b4af43b33b53e47aef481cde26021198c913fbddad7f7e085edfd00`.

At `025a367` the three hosted runners selected .NET 10.0.15 by default.
They each completed the first set of shipping reads before the reference
identity check stopped the run. The local x64 VM used its pinned 10.0.12
runtime and completed both generations and all four worker restarts.
Its independent result under
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-atomic-initialization/verified.json`
has SHA-256 `0d38553c577da48f74f3f5aa5cb791b892151f5eb15dc61be04b815873689639`.
At `423e80d` the observer began requesting runtime 10.0.12 explicitly.
Both Ubuntu architectures and Windows ARM64 then completed all 192 backup
generations, 384 C# readbacks and twelve worker restarts across the three
hosts. Independent replay read 864 original database files.
[Original hosted comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46223311397) ·
[Pinned runtime comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46223689157) ·
[Local x64 storage inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46223311350/artifacts/15294139627).

At `a93ba03` the initializer passes only a fixed table definition to SQLite
and backfills history immediately after creating its table. Independent review
traced the previous CodeQL alert to a tuple containing a presence flag and
static SQL. Both new configurations checked all 46 source hashes, with 44
active Rust sources on Linux and 45 on Windows. Each executed 40 queries
and reported zero findings. [Rust CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46224126406).

The local Windows Server 2025 x64 guest ran all 88 workspace tests from
the `a93ba03` compiler archive. Rust and the pinned C# reference agreed on
all 32 native profiles and 64 generations. All four worker restarts passed.
The guest ran with 3,072 MiB and shut down after collection. The verified
result under `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-atomic-initialization-a93ba03/verified.json`
has SHA-256 `07332470ce2112d1e4cd3c72eb19418d3e358dfbb34bf04c22831479dce903d1`.
[Windows x64 workspace archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46224121142/artifacts/15295750073) ·
[Windows x64 storage archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46224121125/artifacts/15295257481).

On the same revision, Ubuntu x64 and ARM64 each passed 95 workspace tests,
and Windows ARM64 passed 88. Each hosted target passed all six initializer
tests, both starts for 32 native profiles and the four worker restarts.
Independent replay checked the original compiler outputs, all 192 backup
generations and 384 C# readbacks across those three targets.
The result under `artifacts/rust/rw03-initialization-hosted/a93ba03/verified.json`
has SHA-256 `72ee0a90c34da34cfb336f8b293e29aa4b507d87d1eabece7e331d0a85dff1fa`.
[All hosted jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46224121137) ·
[Regular PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46224126308).

For the next RW-03 transfer-history write, seven existing C# store tests
passed at `a93ba03`. The shipping worker records successful uploads and
downloads explicitly. Metadata reconciliation and tombstone expiry preserve
that history. A separately inserted timestamp with a nonzero UTC offset
moved the recorded instant backwards when shipping SQL compared it lexically
with a canonical UTC string. The Fedora reference receipt at
`artifacts/rust/rw03-account-clock-a93ba03/verified.json` has SHA-256
`7d91877410561cb979217efcdef7cc39809952234e219a77943e346936787146`.
[Shipping store tests](../../src/ImmichFolderWatch.Tests.Core/Services/SqliteSyncStateStoreTests.cs).

### RW-03 storage startup on the initialized SQLite connection

The Rust application's `StorageSession::start` accepts an existing, admitted
private profile. It claims the persistent empty `writer.lock` and matches the
original YAML bytes against the approved digest. The account comes from the
loaded server URL and key. Startup clears the previous status and hands the
committed SQLite connection directly from paired backup and initialization to
the worker. Its first requests revoke album ownership for this account, read
and report the account clock, and expire tombstones across accounts using the
UTC time sampled after status publication. Each write has its own commit.
An error after migration returns its stage and original recovery receipt.
Normal and implicit shutdown drain accepted jobs and close the connection
while still holding the profile lock.

The caller controls the directory, its aliases, its ancestors and the backup
root for the whole session, supplies private Windows ACLs and excludes legacy
writers. Admission of an installed profile shared with the shipping application
and wiring to its watcher lifecycle remain open.
[Application API](../../rust/apps/immich-folder-watch/src/storage_session.rs) ·
[Native fixture](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

#### Recovery after draining the application worker

The application can stop admission, finish every accepted operation and keep
the original SQLite connection and writer lock while creating a new recovery
generation. The persistence API holds the initialization's configuration file,
database and private recovery destination together through start, drain and
capture. The caller sees the number of failed writes. A recovery generation
contains the committed state, including a successful final operation for
which the caller collected its receipt after drain.

On Fedora x64 four private starts covered both DELETE and WAL. Each repeated
backup sequence collided. A second process still encountered the writer lock.
A different YAML file containing the approved bytes was refused, then
restoring the original entry allowed capture using the same available
sequence. In the second phase of each journal a blank account was rejected
and the drained worker reported one failed write. The shipping C# store
opened copies of all four post-activity snapshots. The checks compared the
original YAML, catalog, every row and its row ID, and preserved all eight
pre-start and post-activity generations across restart. The readback is
`artifacts/rust/rw03-startup-oracle-local/candidate-03-opaque/product-startup/result.json`
(SHA-256 `cc0ae14e51107fe191ae40fa449892ae7917b372ef559ede3061f00707b6b050`).
[Native comparison](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

A prepared settings edit can now request the recovery generation from its
drained worker. The application compares both held directories, both
original file identities and the digests approved by the editor and worker.
The returned value borrows the editor and writer together. On four Fedora
starts, both a same-directory substitution and a second profile with
byte-identical YAML were rejected. The correct editor then used the same
unoccupied backup sequence. All four shipping post-activity reads and
eight original generations passed again. The local result at
`artifacts/rust/rw03-startup-oracle-local/candidate-04-editor/product-startup/result.json`
has SHA-256 `c79bcf152e227cb12f4305a13a33c14049963faefad426c77c5ca86bb498ab43`.

On the local Windows x64 VM at `018151c`, a separate observer recorded
334 NTFS events during the four starts. Every start refused the replacement
at the original name and the copy in a different profile. Both contained
the approved bytes but had different file IDs. Restoring the original file
ID allowed the correct editor to reserve the same sequence. C# reopened
all four post-activity snapshots. The original guest archive has SHA-256
`2402be356e69d2f48b8708a8e39d89472e8f883e046bf185649c497b29a9e30a`.
[Native x64 compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294403576).

At the same revision Ubuntu x64, Ubuntu ARM64 and Windows ARM64 each
completed the four start sequences, preserved eight generations and
reopened four post-activity databases with C#. The synthetic observer in
every start required both editor identity refusals. Ubuntu passed 260
workspace tests on each architecture and Windows ARM64 passed 241. The
independent readback of the six hosted archives has SHA-256
`125c64f5ba03f0f7aeb92b3e6e6cc8096be3f5d8c77d004fca67508e083c83f3`.
[Native workspace and storage results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294403523).

The local x64 Windows guest also passed all 239 ordinary workspace tests
and four separate TLS tests at `018151c`. A progress observer lost a
temporary directory during the first run. A repeat with the same compiler
inputs recorded all test results, workspace exit 0, test CA removal and
guest shutdown. The original repeat archive has SHA-256
`40ec83c896c9a940bc8d2a058320de1985a3193a7772a75ba7f5b0a35ff4fc6b`.
[x64 workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294403564).

At `9ae7773` both Ubuntu architectures and Windows ARM64 each completed
four starts with the drained worker. The C# store reopened all four
post-activity snapshots on each target. All eight original generations
retained their YAML bytes, database digests and sequence numbers. The
independent comparison checked the four tables and every row ID against
the C# readbacks. Both Ubuntu targets passed 254 workspace tests each and
Windows ARM64 passed 240. The verified six-archive readback has SHA-256
`5fd8dbcde973ca85e26e667fbba09257d5622e3be9a8dfe18564ad975f5476fc`.
[Native workspace and storage run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46291641349).

On the local Windows Server 2025 x64 VM at the same revision the workspace
passed 238 tests, three separate TLS tests and four repeated short-path
tests. Both journal families preserved the eight generations and four C#
post-activity readbacks. The writer remained held after drain. The guest
shut down and all four base files retained their original hashes. The
returned archive has SHA-256 `9923b74c68cbe342d26df3bf0fb4880b9bff93df705c32389421bc33f4844cc3`.
[Workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46291641357) ·
[Storage compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46291641386).

At `6c2c0bb` the same native comparison verified all eight generations per
host on Ubuntu x64, Ubuntu ARM64 and Windows ARM64. Both Ubuntu targets
passed 259 workspace tests and Windows ARM64 passed 240. On both Ubuntu
targets and the separate local Windows x64 guest, the TLS peer recorded
15 requests against each checked draft. The sync report marked the 403 on
asset deletion as blocking. The upload-only draft prepared after the same 403. The six
hosted archive readbacks have SHA-256
`def9ea37e5420b098921bcf999b050ba380174cef0e73d6f51a54e8cdef481e2`.
[Native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46292593672) ·
[Windows x64 compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46292593457).

#### Earlier startup observations

| Native host at `18ef06a` | Workspace tests | Storage startup and restart |
| --- | ---: | --- |
| Fedora x64 | 211 | Four starts, including the transfer clock retrieved by a new process |
| Ubuntu x64 | 211 | Four starts and recovery generations |
| Ubuntu ARM64 | 211 | Four starts and recovery generations |
| Local Windows Server 2025 x64 | 196 | Four starts and recovery generations, both TLS trials on the offline guest |
| Windows ARM64 | 197 | Four starts and recovery generations |

Each host ran both journal families. The first process revoked one album
binding and removed two expired entries. The second restored the recorded
transfer time, revoked zero bindings and expired the remaining entry exactly
100 ns later. Both contenders were rejected on each start. The shipping
store, raw tables, row IDs, original configurations and paired recovery
generations agreed. On x64 Windows the 3072 MiB guest shut down and all
four base files retained their original hashes. Its returned archive SHA-256
is `65707665a8c75eade8e995138c097e7d203dd1353be32382cc14d4d6cf6e6ec0`.
[Native Linux and Windows ARM64 runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46271665457) ·
[Windows x64 workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46271665426) ·
[Windows x64 storage compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46271665596).

At `66f3f59` the revised synthetic observer checked all four startups on
each native target. Ubuntu x64 and ARM64 each passed 211 workspace tests
and Windows ARM64 passed 197. Each of these three original storage archives
bound 398 source files, four callback and four separate-process lock
refusals, and four shipping worker restarts. On the local x64 VM the
returned storage archive contained 1,325 verified files and all four
original recovery generations. Its SHA-256 was
`a1a03071140a1a05077152b282bd0ed2a34acce0a53ae3ff71d2c98fb5b070f9`.
The three hosted archive readbacks are bound in
`artifacts/rust/rw03-app-storage-hosted/66f3f59e0f1e/verified.json` (SHA-256
`073ca1d3a8c46797d8f28acd9678776e1b87d32b06f6de32dde9e733f99cd26e`).
[Native workspace and storage run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46273856517).

At `18ef06a`, the signed 3.0.4 worker supplied 76 storage observations across
eleven private startup profiles on Fedora x64. Seven runs reached their first
watch-source query after a watcher I/O diagnostic. For both WAL and rollback
journals, Rust matched the status sequence, all four tables and their row IDs,
including rejection of a future schema, write contention during revocation,
an invalid stored clock and contention during expiry. The expiry failure
retained the published clock and earlier committed revocation. Other accounts
kept their album ownership and clocks.

Four shutdown trials held a competing SQLite transaction while a previously
accepted write drained. Both explicit shutdown and drop closed admission,
retained the original writable file and excluded a second Rust writer until
the queued write finished. Six additional trials covered contention, stale
approval, a same-length configuration edit and unwinding from status or clock
callbacks. Callback panics propagate to the host. In a separate real Linux
thread-creation failure, the OS returned `EAGAIN` after migration. The
original configuration and v0 snapshot verified, the live database was v1
and the process released the database and profile lock.

The independent comparison of 32 Rust invocations is recorded in
`artifacts/rust/rw03-storage-startup-signed/verified-18ef06a.json`
(SHA-256 `10d9ce49245a5a84341d4cf04e34e2fc4945e791eaa5c4c1395a50f3c1a84e9a`).
The thread-refusal observations are under
`artifacts/rust/rw03-worker-startup-thread-refusal/`.

On Fedora, eight further application processes were terminated at observed
boundaries in a v0 profile, four each with WAL and rollback journals. The
boundaries were the initial status reset, the restored clock after revocation,
successful expiry, and a transfer-time commit acknowledged by the worker.
After each process exit, the OS released the lock. A second application run
restored the expected clock and performed exactly the writes still due.
The recovery API restored all fourteen published generations into fresh
directories. The configuration bytes, SQLite catalog, table contents and
row IDs matched their respective original states, including the absent
history table in v0. The six interruptions after migration preserved the first
generation through the retry. These were process terminations, with the
host and storage device remaining powered.
`artifacts/rust/rw03-startup-interrupt/exact-01/verified.json` records the
checkpoints and readbacks (SHA-256
`9883dfadb367492f1eb5268e54a52a478b43b4662cb79117822ad1cdcd2c1d35`).

The signed 3.0.4 worker then opened each of fourteen fresh profiles returned
by the Rust restore API. All reached their first source query after running
the original initialization, revocation, history and expiry methods. In both
journal families the generation captured after the acknowledged transfer
restored its newer clock. The original backups remained byte-identical, the
four final tables and row IDs matched the signed reference, and the transport
observer counted zero calls.
`artifacts/rust/rw03-startup-interrupt/signed-01/verified.json` records each
restore and signed runtime trace (SHA-256
`6bf4a6eca532e78a091108c03bffa8e0c6d016b591be771ed16b9caeca0d0fe7`).

### RW-03 source and file mapping reads

The shipping worker loads state for one configured watch source at a time.
A signed 3.0.4 reference made 90 source queries and 204 individual file
queries on six initialized Fedora profiles in both path comparison modes and
all three SQLite text encodings. The source query returned mappings and
tombstones in stored key order. A malformed timestamp failed the whole
selected source query while a neighboring file remained readable on its own.
All SELECTs left the main and WAL bytes intact through the read, including
failure cases. The comparison data is in
`artifacts/rust/rw03-source-read-signed/signed-02/verified.json`
(SHA-256 `6b3f862eab29ad04197a3d22c6bf49df47a0bc00f3a93573cda1f04984abcdb8`).
For the sync worker, a miss under one uppercase table still requires checking
the stored display identity. For example, an older profile can store `ƛ`
under that same key while a newer writer would derive `Ƛ`. Querying just
the different uppercase forms of `Ƛ` misses the older record. A source
read must report an error if the identity, complete result or resource
bound cannot be established. Stored paths remain database values.

The Rust storage worker now exposes a complete source listing and an optional
single-file result on its original SQLite connection. The application derives
the account from the approved configuration and resolves ordinary relative
source labels against that configuration's directory. Each receipt uses one
committed view, checks the selected records against its row and byte budgets
and decodes all eleven shipping fields. A failed read publishes no rows.
SQLite orders the list in the database's own text encoding. A prior check
of the source identities can serve subsequent indexed file lookups on the
same worker. It checks for external commits on every lookup and revalidates
after a local write that could have changed its conclusions. The worker
retains one source identity and version.
[Rust reader](../../rust/crates/ifw-persistence/src/mapping_read.rs) ·
[Focused storage tests](../../rust/crates/ifw-persistence/tests/storage_worker/mapping_read.rs).

On Fedora x64 the final reader matched all 294 signed queries across the
six original database images. All six copies retained their original bytes.
The five focused Rust tests cover malformed and oversized rows, exact budget
boundaries, historical aliases, external commits in both journal families
and database-native ordering. All 138 persistence tests passed. In three
16,384-entry trials the median of 120 mixed hit and miss lookups following
a complete list fell from 312 ms to 0.236 ms. The initial list took
0.96–1.14 s. A commit on another connection caused one fresh scan before
subsequent indexed lookups. The independent replay rebuilt the reader from the clean
`95e6c19` checkout and verified its input files against the Git objects.
Its receipt is `artifacts/rust/rw03-source-read-replay/exact-95e6c19/report.json`
(SHA-256 `dd09bcd9d595197013e5af34a01649dd5f7a01147f4285162a531418863c82f0`).
The source and timing receipt is
`artifacts/rust/rw03-source-read-implementation/verified.json` (SHA-256
`59d4465190382c043fdd4b9b10d74fc181ec73ff9527319b4e86057a2c620205`).

The permanent Fedora fixture also exercised the native default path mode.
Both libraries ran 411 queries over nine profiles. Rust checked every
returned column, physical key and row ID. The four application starts
resolved a relative source with surrounding whitespace against the approved
configuration and selected the right account when both contained the same
filename. Both observers rejected an intentionally incorrect expected file
size before reporting success.
[Native comparison and commands](../../tools/rust-qa/storage/README.md#reading-a-source-and-individual-files).

Independent source review identified two cases at `10fe134`. The reader
could report an empty result when no qualified uppercase table explained
a source key in the account or a file key in the selected source. It could
also refuse a legitimate file match because it considered a table that
could not have produced the row's source key. The corrected lookup checks
the source and file together under each table. A plausible alternative
spelling still blocks an absence claim. After establishing that a different
source is disjoint under every qualified table, the lookup can skip its files.
The separate migration and repair checks also examine standalone journals.

On Fedora, the original executable failed all three targeted cases and
the corrected executable passed them with identical input database bytes.
The expanded permanent fixture passed 432 queries per language across nine
profiles. All 144 persistence tests passed, including the corresponding
deletion and foreign-account cases. The independent reviewer checked the
corrected source and both example identities. The before-and-after receipt is
`artifacts/rust/rw03-source-read-replay/paired-negative-02/result.json` (SHA-256
`41752acc8283a362418fa006f8ec3482a3bb055ebf1ca22159c7f72e826b49bf`).

At `e1416ec`, eight Fedora trials paused the real worker inside a pinned
SQLite read transaction. The peer changed three rows on a second
connection. Its WAL commit completed while the original source listing
or indexed file lookup was paused. That lookup returned the old values.
The next request saw the committed rows or refused a newly unexplained
file key. With a rollback journal the peer's commit returned SQLITE_BUSY.
After the peer rolled back, both requests returned the original state.
All worker connections reported zero writes. The per-case rows and native
program hashes are in `artifacts/rust/rw03-source-read-replay/inflight/native-02/result.json`
(SHA-256 `5366ea86a996e184de18d05464fa6c16ce93725f331d1472a99c880b6d8a2126`).

### RW-03 album ownership on the active storage worker

The application starts its album session by revoking the configured account's
previous ownership and committing that change. The returned session binds
subsequent requests to the worker, account and selected legacy casing table.
Each request checks the database generation inside its SQLite transaction.
An external commit invalidates the session. A rename requires the exact ID
and preserves the original row ID. A mismatched removal leaves the binding
in place. [Album worker](../../rust/crates/ifw-persistence/src/worker/albums.rs) ·
[Application startup](../../rust/apps/immich-folder-watch/src/storage_session.rs).

On Fedora, the worker exercised the signed 3.0.4 store's 37 operations under
both path modes and all three SQLite encodings. All 222 database generations
matched, including schema, row IDs, transfer history and pending repairs.
The two programs returned equivalent outcomes on 216 calls. The other six
attempted reads from another account. The released store found no match,
and Rust rejected the request because the token belonged to the active account.
All six database states were unchanged. The signed result in
`artifacts/rust/rw03-album-queue-signed/signed-01/verified.json` has SHA-256
`c718624ba3e9d8f9516f8505fffe99ccbd146dc6246b8987002b9457bb526270`.
The Rust replay in `artifacts/rust/rw03-album-queue-signed/reviewed-03/verified.json`
has SHA-256 `9ce486148787e63114ae9a58c503d25dda45cd051552200f9e8d7b0473ddf34c`.

Four Fedora application starts exercised rollback and WAL profiles. The
first process bound a directory from the approved configuration, preserved
its ID through a mismatched removal and moved the binding. The shipping
store reopened that ID. On restart the backup contained the moved row and
the active store revoked it. The other account's original row survived.
All four tables and row IDs agreed with a separate C# control after each
start. The result in
`artifacts/rust/rw03-album-queue-signed/product-startup/reviewed-04/result.json`
has SHA-256 `9ceed62a3060c5ff1b224ccb0e0b095dddb8d3da1bf68ab9b70954019aca2911`.
[Native startup comparison](../../tools/rust-qa/storage/README.md#starting-and-restarting-application-storage).

The independent review also compared invalid arguments during writer
contention. Rust now rejects an invalid ID or directory before reserving
the database. A valid call still reports a busy database. The signed store
confirmed that the supplied `ſ:moved` can produce the stored key `S:MOVED`.
The worker validates the supplied name before applying the casing table.
Its native Windows test also checks that a caller cannot supply a literal
drive-relative name. Fedora passed 165 persistence tests and Clippy on
the application and persistence crates.

At `6bbfe33` the local Windows Server 2025 x64 VM passed 229 workspace
tests and both application TLS trials. In both DELETE and WAL modes,
the second backup retained `S:MOVED` under its original row ID 2.
After restart the binding was revoked and the other account kept row ID 1.
The signed store agreed on both profiles. Four tests also passed with an
actual NTFS short temporary path, including both corrected journal cases.
The verified guest readback in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-owned-albums-6bbfe33/verified.json`
has SHA-256 `6490b319aef48ad732d071cd0ac3478a60ae542485cef4ca443a3f11292a5adb`.

At `0c8a6b9` Ubuntu x64, Ubuntu ARM64 and Windows ARM64 repeated the
DELETE and WAL comparisons. The second backup kept row ID 2 for the moved
album on every host. Its physical name was `ſ:moved` on Ubuntu and
`S:MOVED` on Windows. After restart all three hosts revoked the selected
account's binding and preserved the other owner's row. The six original
compiler and worker archives are bound in
`artifacts/rust/rw03-source-reads-hosted/0c8a6b992382/verified.json`
(SHA-256 `ad389efe0771d22f58573b0814e30999e0c26c244b53b5a8e5400c936eef06eb`).
[Three native runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286218260).

The worker limits identity fields to 128 KiB per supported encoding.
If an oversized index entry belongs to another account, a session whose
account is provably empty can still report missing bindings. Operations
that require updating such an index return a resource-limit error before
changing ownership. The native tests also cover a failed commit, incorrect
session and independently changed database. Album reconciliation with
the remote Immich API remains a separate work package.

### RW-03 queued timestamp repair writes

The initialized Rust storage worker accepts journal saves and completions on
its owned SQLite connection. A retry of an identical pending save retains
the journal. Completion with a replacement mapping checks the original
mapping and commits both the update and the journal deletion together.
Completion without a replacement clears the journal and leaves the mapping
in place. [Queued operation](../../rust/crates/ifw-persistence/src/worker/repair_write.rs) ·
[Worker regressions](../../rust/crates/ifw-persistence/tests/storage_worker/repair_write.rs).

The signed .NET 3.0.4 store ran 19 operations per profile across six Fedora
databases covering both path modes and all three SQLite encodings. Each
operation has its own saved database generation. Across all six profiles,
the store recorded 78 successes, 12 journal conflicts, 12 stale or missing mappings and
12 invalid replacement identities. The signed reference in
`artifacts/rust/rw03-repair-mutations-signed/signed-01/verified.json`
has SHA-256 `e0bfd566b43d6c81c43fb2aefa9aeed261ef8d5497026ab9dc1355b851138913`.

An independent review identified three differences in which records a write
must inspect and which error it returns. The released store cleared a valid
repair despite a disjoint source containing malformed, oversized or offset-free
journal data. Under ICU 17 it accepted a repeated completion for an absent
repair whose replacement filename used an equivalent uppercase spelling. A
conflicting pending repair was reported before reading a large album field in
the selected mapping. Each difference was reproduced in the original binary.
The Rust worker now qualifies physical journal keys before decoding their
payloads, validates the active identity before a repeated completion and checks
the pending intent before reading the mapping for an update.

With the corrected worker, all 114 receipts and database generations matched
the signed reference, including the catalog, row IDs, mapping fields and
journal contents. The 36 rejected writes preserved every table. All six
additional comparisons, including the wrong-file control, returned the same
outcome and final rows in both programs. Fedora passed all 160 persistence
tests. The comparison in
`artifacts/rust/rw03-repair-mutations-signed/final-03/verified.json`
has SHA-256 `8e1c39b43ff8bf830060d4b46189622a3a7e2c20bd71e36012ff3dc1ef6a95dc`.
The six additional results in
`artifacts/rust/rw03-repair-mutations-signed/fixed-controls-final/result.json`
have SHA-256 `282239bb4019f869760467b08875e102edb88102687b166d46b57e79cdac085d`.
The reviewer confirmed closure of all three findings on the corrected worker.
The portable comparison exercises the 29 repair operations through the queued
API and the direct adapter separately. The worker run retains its 29 actual
receipts and 87 before, after and shipping-reference databases. The Fedora
fixture verified 15 successful requests, six journal conflicts, four stale
mappings and four wrong replacement identities. [Native procedure](../../tools/rust-qa/storage/README.md#product-timestamp-repair-transactions).

The signed 3.0.4 release reopened each of the 114 actual Rust database
generations and issued both a file lookup and a journal lookup. All 228
responses matched the signed reference. Every schema, row ID and table
survived the two reads. The result in
`artifacts/rust/rw03-repair-mutations-signed/signed-reopen-01/verified.json`
has SHA-256 `08994cd58b38a92805b379863e2cd5fa74bb65de96e33b4760667a9524043116`.

At `280c62d` the clean Fedora workspace passed 238 tests and 18 checks.
Its offline storage archive bound 309 compiler sources. Both native
executables checked 540 requests each, including 108 journal queries.
The original C# reader checked the 29 queued repair operations alongside
the direct adapter. All 87 closed database generations matched.
[Native comparison](../../tools/rust-qa/storage/README.md#product-timestamp-repair-transactions).
The complete verified receipt in
`artifacts/rust/rw03-source-read-replay/280c62d-local-storage.json`
has SHA-256 `e67808bc4ab60e49fd5532d76f6109b2eda881e27c8af00d8f7cd20540199a9c`.

Both Ubuntu workspaces passed all 238 tests. The local Windows x64 guest
passed 223 workspace tests and both TLS trials. Each of the four native
storage runs passed its 29 queued repair cases and 29 direct controls.
Independent readback checked all 87 archived database generations per
target. The local result in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-queued-repairs-280c62d/verified.json`
has SHA-256 `0bbaa430c1502ff8ce2b50f2bdee9288f5eeeb79cb6057589233bc4b5bc3a0d1`.
The hosted result in
`artifacts/rust/rw03-source-reads-hosted/280c62daeadb/final-observation.json`
has SHA-256 `3ebf4ee7816e3ce57727aaa1d9b6e722bb9edb2a0ab02701b2e9e0a60b224034`.

Two Windows ARM64 workspace tests at this revision failed during fixture
setup. One passed a real temporary directory as a media source and the
other tried to resolve a historical relative label against that directory.
Windows reported `UnresolvedMappingKey` and `UnsupportedSourcePath` before
the intended assertions. The native archive records both errors but does
not record the spelling of TEMP. Both repair suites now use an explicit
native logical working directory for synthetic media labels. The SQLite
files reside in the operating system's temporary directory.
[Original Windows ARM64 run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46282787977).

### RW-03 reading pending timestamp repairs

The storage worker lists a source's pending repairs in a single SQLite read
transaction on its initialized connection. A journal can outlive its file
mapping. Source and account selection therefore use the journal itself. The
reader checks the selected row count and byte sizes before sorting the file
keys and decoding the JSON. A malformed last row fails the entire request.
A relative source in the stored JSON requires the original writer's working
directory. This read returns labels and performs no filesystem operations on
them. [Worker implementation](../../rust/crates/ifw-persistence/src/mapping_read/repairs.rs) ·
[Resource and identity tests](../../rust/crates/ifw-persistence/tests/storage_worker/repair_read.rs).

On Fedora x64, six synthetic databases covered sensitive and insensitive
paths in UTF-8, UTF-16LE and UTF-16BE. The Rust worker agreed with all 108
queries to the signed 3.0.4 store, including the order and contents of 414
returned repairs and 30 rejected requests. The comparison checked every
timestamp at 100 ns resolution. Expected errors distinguished invalid
arguments, malformed JSON and an invalid fingerprint. All six original Rust
database copies retained their bytes. The signed reference receipt in
`artifacts/rust/rw03-repair-list-signed/signed-01/verified.json` has SHA-256
`1354d4b183c7a8c25bf7622d3bc1477557829088471fe1d8e5f23e3887f0db9a`.
The corrected worker replay in
`artifacts/rust/rw03-repair-list-replay/selected-profile-fixed/result.json`
has SHA-256 `62e0311213c39b16b2b4b862a906b35d0f8549900909bebdecbd4d2f2a2bca2c`.

An independent review identified a source identity mismatch. A newer writer
can store the source character `ƛ` under `Ƛ`. A reader whose active table
distinguishes them must refuse a repair from the other source even if the
stored key matches the request. The regression failed on the original
implementation and passed when the selected reader also checked the decoded
source. A historically valid filename from the correct source remains
readable. All 152 Fedora persistence tests passed, including the 2 MiB
SQLite heap test with unrelated 4 MiB records.

The permanent native fixture also runs twelve journal reads on each of nine
profiles alongside the existing mapping reads. On Fedora the two native
executables each checked 540 requests, including 108 journal requests. They
compared normalized UTC values, null fields, original large file sizes and
stored order in each SQLite encoding. The Rust reader refused the marked
relative journal when the original working directory was withheld.
[Native fixture](../../tools/rust-qa/storage/product_journal_reads.py).

The clean `c1f6afb` Fedora build passed all 230 workspace tests and 18
native checks. Its offline storage archive included 307 source files and
1,873 verified evidence files. The two executables each checked 432 mapping
queries and 108 journal queries. The same build also passed four application
starts, 29 direct repair transactions and 16 deletion generations.
The independent readback in
`artifacts/rust/rw03-source-read-replay/c1f6afb-local-storage.json`
has SHA-256 `ad6e2f78e987e14be541810fd616c9f8bfe7c2598c74881e62665b06e3b1020a`.
Two more trials paused the worker at the first repair's local-time conversion.
A WAL writer changed the second record and added a third during the read.
The first receipt returned the two original records and the next returned
the three committed records. With a rollback journal the writer received
SQLITE_BUSY and rolled back. Both receipts then returned the original two.
The observer and per-record results in
`artifacts/rust/rw03-repair-list-replay/concurrent/native-01/result.json`
have SHA-256 `b45eefe702882f15a7b39df428119ab407ef37b93938f167a2c552cdaab0fc86`.

At `c1f6afb`, the two native Ubuntu workspaces passed 230 tests each and
Windows ARM64 passed 216. The two Ubuntu storage jobs checked 537 queries
per language and Windows ARM64 checked 543, including the same 108 journal
queries per target. The local Windows x64 guest passed 215 workspace
tests, both TLS trials, 543 queries per language and four application starts.
The hosted receipt in
`artifacts/rust/rw03-source-reads-hosted/c1f6afb34811/verified.json`
has SHA-256 `8f7108cb03250471fc229625623ebc8ee366fb876823de4207be16d118901283`.
The guest receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-journal-reads-c1f6afb/verified.json`
has SHA-256 `4bae3d0fdb93fd6a5d726626cf567bbae43d196e146091448cf5cec3e687c821`.
[Hosted native tests](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46280321344).

### RW-03 removing one file mapping

The shipping worker calls `DeleteAsync` during a rename or after successful
local upload cleanup. The corresponding Rust operation removes the mapping
identified by its account, source and relative file key. It resolves the key
and mutates the row in a single IMMEDIATE transaction. The receipt returns
true after a committed removal, and false after a committed lookup with no
matching row. A historical alias or a failed commit returns an error. The
operation changes only `sync_entries`. A pending timestamp repair can
therefore outlive its mapping, as it can in the shipping store.
[Shipping implementation](../../src/ImmichFolderWatch.Core/Services/SqliteSyncStateStore.cs) ·
[Rust implementation](../../rust/crates/ifw-persistence/src/mapping.rs) ·
[Transaction and row-preservation tests](../../rust/crates/ifw-persistence/tests/storage_worker/mapping_delete.rs).

On Fedora x64 the signed 3.0.4 store and Rust agreed on 84 database states.
The four sequences contained 28 removals, 32 misses, 20 rejected inputs and
four initial states. The original store opened each Rust database after the
worker closed it. It made 1,008 individual reads, 252 source queries, 252
repair queries, 168 album queries and 168 transfer-time queries. All four
tables, their row IDs and the catalog matched throughout. Rust preserved
the original rollback or WAL journal family. The shipping store selected
WAL on open in both cases.
`artifacts/rust/rw03-delete-signed/differential-final/result.json` has SHA-256
`4ab3a8f5aba2d6f44e172415e76ca62a13db76a1f41d3b0459140c6bbb08142d`.
The same 84 states matched on the reviewed product sources at `e1416ec`.
The signed comparison and the 65 source and manifest hashes are bound in
`artifacts/rust/rw03-delete-signed/bound-e1416ec.json` (SHA-256
`5fc9ad55faae5fbae775318e03071760bc5eba9dad5f400e3d0fef5143c765d2`).

The permanent native comparison extends both writer orders with a repaired
active mapping, a tombstone and their repeated deletions. Each of its 16
closed databases was reopened by the shipping store on Fedora. Eight first
deletions removed a row and eight repeats reported absence. Matching files
in the other account and source, plus the original repair, survived every
operation. An independent SQLite reader compared their physical row IDs,
columns and catalog with the prior generation.
[Native procedure](../../tools/rust-qa/storage/README.md#exchanging-ordinary-mapped-entries).

The directory-rename path in the shipping worker alternates a removal and
an upsert for each moved file. At `10fe134` each operation discarded the
other operation's identity check. The corrected worker can retain its
account check after a successful removal. After an upsert it can retain
the source check for an unaffected account or an unambiguous update under
the same source label. A write failure discards the affected checks.
An external commit still requires reassessing the committed database view.
The asset index spans accounts and has a separate size check.

Each Fedora reference database contained 16,384 file mappings. Sixteen
successive delete/upsert pairs produced the same new row IDs and complete
four-table state before and after the change. Excluding the first full
check, the median pair took 14.2 ms with the rollback journal and 7.46 ms
with WAL, down from 823 and 945 ms respectively in the unoptimized build.
All 146 persistence tests passed. The programs, ordered measurements and
physical rows are bound in `artifacts/rust/rw03-rename-sequence/verified.json`
(SHA-256 `50e62d21efe4ef85523a6221c1a08f773b9a0f8e220943b191fd968142cc6b6d`).

### RW-03 ordinary file mapping writes

The shipping worker uses `SqliteSyncStateStore.UpsertAsync` to insert a
mapping or replace its file metadata. A separate call records a successful
transfer. The Rust storage worker accepts the same eleven typed fields on an
initialized v1 profile. The physical identity consists of the account scope,
source key and relative path key. The writer preserves the row ID when
updating a mapping and returns its receipt after committing. A new key
in case-insensitive mode requires agreement among all three qualified
uppercase tables. An ambiguous historical identity prevents the write.
[Shipping store](../../src/ImmichFolderWatch.Core/Services/SqliteSyncStateStore.cs) ·
[Product implementation](../../rust/crates/ifw-persistence/src/mapping.rs) ·
[Native exchange](../../tools/rust-qa/storage/README.md#exchanging-ordinary-mapped-entries).

The tables for ICU Unicode 15.1, ICU Unicode 17.0 and managed .NET 10.0.12
reproduced the reviewed uppercase data from the pinned Unicode releases. The
managed comparison also decoded the original CoreLib casing table. Native
build receipts bind the three runtime inputs and the original Unicode
notice to their SHA-256 hashes.
[ICU derivation](../../tools/rust-qa/legacy/casing_profiles.py) ·
[Managed profile and provenance](../../tools/rust-qa/legacy-invariant/README.md) ·
[Original notice](../../rust/crates/ifw-persistence/src/config_yaml/profiles/Unicode-LICENSE.txt).

On Fedora x64 the signed .NET 3.0.4 assemblies supplied 66 reference states
across both path modes, including 44 successful writes and 22 refusals.
The reader checked case variants, distinct accounts, sorted source listings,
null and empty asset IDs, UTC offsets and the transition from active to
tombstoned to active. The reference retained the negative row ID of a mapped
file with an outstanding timestamp repair. The reference receipt is
`artifacts/rust/rw03-mapping-upsert-reference/signed-01/verified.json`
(SHA-256 `ae795175ed82609b7ec1c127731830b94e31011bed1973c058a0ff7690610948`).

On its first write to an account the worker checks the stored spellings and
keys of its mappings and repair journals. When every key agrees across the
selected profiles, the next ordinary write on that account can use the
primary key index. The worker checks the SQLite data version under its write
reservation. A commit from another connection requires a fresh inspection.
Accounts with mixed historical casing continue to use the full comparison.
Identity fields are limited to 128 KiB and stored repair JSON to 2 MiB. The
worker checks field lengths before materializing those values. Unresolved
historical paths, including unsupported Windows source spellings, and
out-of-budget records still require migration work.

At `ea8b464` the Fedora x64 build matched all 66 signed reference states.
The independent comparison checked 1,254 single-entry reads, 594 sorted
source lists and 330 account clocks on the Rust-written databases. In 318
historical cases, it checked the catalog and all four tables after each of
two attempts, observing 480 commits and 156 expected refusals. Eight cases
using a second SQLite connection showed that a committed change invalidates
the previous account check. With 16,384 existing rows, the first debug-build
write took 118 ms in sensitive mode and 380 ms in insensitive mode. Median
subsequent writes on the same connection took 2.60 ms and 1.72 ms.
The independent receipt is
`artifacts/rust/rw03-mapping-upsert-reference/verified-ea8b464.json`
(SHA-256 `c075464bc50306047b0c375d38268a3aabda981878361ec1e5252055358a91bd`).

In four separate Fedora x64 trials a test observer stopped the writer after
the first successful write to the original main database. The main-file
bytes had changed, the rollback journal had a valid header and the caller
had received no success result. After process termination, a normal SQLite
reopen recovered the original database byte for byte. The ordinary writer
then retried both an insert and a replacement in each path mode. A second
retry preserved the same rows in all four tables. The raw main/journal
pairs and exact compiler stream are retained with
`artifacts/rust/rw03-mapping-interruption/ea8b464/verified.json`
(SHA-256 `cd25bf3c6edfc25314400ab6ea0d94cbc432df7517f6dece54ea5e54ad38c030`).

The same revision passed 203 workspace tests on Fedora and each Ubuntu
architecture, 190 on Windows ARM64 and 189 on the local Windows x64 VM.
Each target exchanged 24 writes in both writer orders and reopened eight
database generations with the shipping store. Direct SQL readback checked
row IDs and values in all four tables, including the unchanged pending
journal. The local Windows x64 application also passed both TLS trials.
The VM shut down and released its 3072 MiB. CI passed. CodeQL ran 40 queries
over 92 Rust files per configuration. Windows reported zero findings and
Linux reported the two open Digest findings.
[Native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46268269243) ·
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46268273665) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46268273641).

The original hosted archives and their independent SQLite comparisons are
indexed in `artifacts/rust/rw03-mappings-hosted/ea8b464390d9/verified.json`
(SHA-256 `41ed925297870a11fe5ca53f2c01307c51546c4961463817e3a4cc802ce7a73e`).
The local Windows x64 receipt is
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-mapping-ea8b464/verified.json`
(SHA-256 `795595357ca4b5400daa1b9976c21cf93b079a2b87a9e96ebd2328f48e6b9a82`).

### RW-03 expiration of stored tombstones

The shipping worker expires tombstones at startup across all accounts and
sources. The Rust storage worker accepts the same inclusive UTC cutoff on an
initialized v1 database. Its receipt reports the number of expired mappings
after commit. It validates the schema and stored expiry times under the same
SQLite write reservation. A blocked commit rolls back the deletion. A retry
sees the current expiry, including extensions committed by another writer.
The ordinary sync daemon still needs to submit this operation at startup.
[Shipping call site](../../src/ImmichFolderWatch.Core/Services/FolderWatchWorker.cs) ·
[Rust operation](../../rust/crates/ifw-persistence/src/tombstones.rs).

On Fedora x64 the signed 3.0.4 store and the Rust worker agreed on all 24
paired calls across two path comparison modes and two journal modes. The
cutoffs included exact equality, changes of one 100 ns tick, equivalent
instants with different UTC offsets and repeated calls. After each call the
observer compared the catalog, values and row IDs in all four tables.
The permanent worker tests also use the host's original shipping SQL and
operation fixtures. The signed comparison is recorded in
`artifacts/rust/rw03-tombstone-expiry-signed/compare-03/verified.json`
(SHA-256 `b56516225910753024f66a27bd6a7f4790be071c718171dbe91d9b7802354bc6`).
All 114 persistence tests passed on this host, including nine worker tests
and seven account history tests.
[Worker regressions](../../rust/crates/ifw-persistence/tests/storage_worker.rs).

Independent review found that reading a damaged, oversized expiry could
exhaust SQLite's memory before returning the invalid-value diagnostic.
The writer now checks the stored type and byte length before reading the
timestamp. In a separate process with a 2 MiB SQLite heap, two 4 MiB
values (text and blob) produced the expected storage error and both
database files retained their original bytes. Valid timestamps expired at
the same tick in UTF-8, UTF-16LE and UTF-16BE databases. All eleven worker
tests passed on Fedora x64 after the correction.

The same bound also applies to a damaged status field. With a 4 MiB blob
in that column the worker reported the invalid status and preserved the
original file. The 24 signed comparisons also passed with the final
projection (`compare-04/verified.json`, SHA-256
`f79e9b349aab2d5bc9c2cbb7844d89a6b87232e6781af0b7693c71c5adb8f7b7`).

At `2923ac6` a Fedora reader held a shared lock during an actual worker
commit on each of two synthetic databases in rollback-journal mode. The
kernel reported the worker's pending and reserved locks, and a new reader
reported busy. The journal held the original entry and index pages. After
terminating the worker at that point, reopening both databases preserved
all four tables and their row IDs. The next ordinary worker call removed
one expired row per database. A second call removed zero. This trial
observed the commit before the first write to the main database. Its
original process and journal observations are in
`artifacts/rust/rw03-tombstone-interruption-2923ac6/trial-01/verified.json`
(SHA-256 `f352ede4cd6329b0fc565bdc4f85be788bea47a174e9383590fba947e80d5666`).

The same source passed 192 workspace tests on Fedora and each native
Ubuntu architecture, 180 on Windows ARM64 and 179 in the local Windows
x64 VM. The eleven storage worker tests passed on every target. Each
hosted architecture completed four restores followed by a shipping worker
restart. Independent readback checked nine original hosted archives
(`artifacts/rust/rw03-edited-settings-hosted/2923ac6/verified.json`,
SHA-256 `3c3992811c52693f8fbe440aea3d355d998c0708859f3248319e0b2125dbb267`).
[Native workspace and worker results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497687).

The local offline Windows x64 guest also completed the 122-input YAML
exchange, 32 legacy schema initializations, both application TLS trials
and the storage comparisons from its original compiler archives. Its
result under `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-draft-tombstones/verified.json`
has SHA-256 `2923c1443c0847f735625cbc68127471f2791639873309d8accb3df039687c66`.
The guest released its 3072 MiB after shutdown.
[Windows x64 workspace compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497675) ·
[YAML compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497631) ·
[Storage compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497871).

### RW-03 recording successful transfers

The [account history API](../../rust/crates/ifw-persistence/src/account_history.rs)
reads and records the completion time on a caller-admitted v1 connection.
A writer checks the stored time and applies the shipping UTC maximum in the
same SQLite transaction. Account identities retain their original bytes.
A noncanonical timestamp or unexpected storage type in the selected row
stops the write and preserves the value for recovery.
The [storage worker](../../rust/crates/ifw-persistence/src/worker.rs) owns
that connection on a dedicated thread. Up to 16 jobs can wait behind the
active job. Submission returns immediately when the queue is busy. Shutdown
closes submission for every handle, drains accepted jobs in order and
returns the original connection with the count of failed write attempts.
A discarded receipt still contributes to that count if its write fails.

On Fedora x64, seven integration tests passed. These included concurrent
writers in rollback and WAL modes, a reader blocking commit and a successful
retry. Four additional worker tests covered saturation, draining with live
handles, discarded receipts and shutdown after an unsuccessful write and retry.
Rust and shipping C# also exchanged transfer completions in both
directions on four profiles. In two trials, both stores reported SQLite
contention while a third connection held the writer. Once the reservation
was released, both retries finished and the greater timestamp survived.
The observer reopened each database and checked all four tables and row IDs.
[Native procedure](../../tools/rust-qa/storage/README.md#recording-successful-transfers).
The sync worker still needs to call this API at successful transfer boundaries.

At `e1416ec` the Ubuntu x64 clock test observed both competing writers exit
while their last three committed frames remained in the WAL. The later
timestamp existed only in those frames. At `3846fd9` the corrected fixture
retained the original database, WAL and SHM. Independent copies read with the
two original executables returned the later timestamp. A separate copy
checkpointed and retained all four tables and row IDs. Seven incomplete or
damaged generations failed the new check. The original job still records the
standalone-file assertion that failed.
[Original job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46277973173/job/141394926846) ·
[Native clock procedure](../../tools/rust-qa/storage/README.md#recording-successful-transfers).

At `5a1afc1` both native Ubuntu targets passed 106 workspace tests each.
Windows ARM64 and the local Server 2025 x64 VM passed 99 each. The eleven
account and worker tests passed on every target. Each target also ran four
two-language profiles. In both contention cases per host C# reported SQLite
code 5 and Rust reported Busy. On each retry both writers completed and the
later timestamp survived. On every host the ten Rust processes reported
eight shutdowns with zero failed write attempts and two with one each.
Independent replay checked the six hosted archives, including 54 closed
clock databases and the original Cargo and C# outputs.
`artifacts/rust/rw03-account-history-hosted/5a1afc1/verified.json` has SHA-256
`901a83d02e414561317123bbe8dec6d95ba22d5faa1ab5ddda4898f9e5ae4821`.
[Native hosted runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227368237) ·
[PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227372127).

The local Windows x64 run used 27 test programs from the original
[workspace compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227368167/artifacts/15297095417)
and the original [storage programs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227368172/artifacts/15297280154).
Its 3072 MiB guest ran offline, shut down and released the VM slot. The
original guest ZIP has SHA-256
`17464c7de5f1531dcb2b58f589f6542b7c4c2ba3df71d864dea729ba6efcab25`.
The host readback in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-account-clock/verified.json`
has SHA-256 `6d7c9663c023c60a63687d2990795fa4b4ac646cbc022d839bd07edc6580939f`.

At `5a1afc1` the Fedora workspace passed 106 tests. Two native readers also
opened nine databases from the shipping worker's synthetic download, upload,
deletion and interrupted repair runs. Rust and C# agreed on all 18 reads
per implementation. Download and upload populated an empty history. The
deletion and all three repair phases retained their preceding transfer time.
The nine originals and all Rust copies stayed byte-identical. Initializing
each C# copy changed four SQLite header bytes while retaining the schema,
row IDs and all table values. The independent readback under
`artifacts/rust/rw03-clock-worker-profiles-5a1afc1/original/result.json`
has SHA-256 `e61bb9b5cf0b51f5a08d2162282e2d1e79b5451583e14eef70e3a1530ac309dc`.

A separate Fedora process-interruption trial held a read transaction in
rollback-journal mode across an account update and a new account insertion
in each path mode. Once the Rust process had written the journal and before
it acknowledged a commit, the observer killed the process. Both stores
reopened each profile with its preceding value or missing row. Retrying
with both languages produced exactly one row with the new tick. The
observer preserved the interrupted pairs and checked all four tables before
and after retry. The receipt under
`artifacts/rust/rw03-clock-interruption-5a1afc1/trial-02/result.json`
has SHA-256 `7c0834d0be2d8a000aa1e9ad03412fa820987ca1b7ef7aa89892f2b98d4d8cf5`.

Both [Rust CodeQL configurations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46227372123)
checked all 51 source hashes at this commit. The Linux configuration extracted
49 active files and Windows extracted 50. Both returned zero alerts and zero
analysis errors. The two original SARIF results and their Git source bindings
are indexed by `artifacts/rust/rw03-clock-codeql-5a1afc1/verified.json`,
SHA-256 `42d006df7bf1d477c15992f5869010361119b482a1c3eee5d8dcc05dd4d744e1`.

### RW-03 product WAL backup

The product backup reader pins a v1 SQLite read transaction before copying
pages from an admitted source. In the Fedora x64 trial, C# committed an
account clock and album binding into the WAL, then Rust pinned its snapshot.
C# subsequently completed a timestamp repair, changed the binding and advanced
the clock. The first Rust backup reflected the original four tables and the
second reflected the later commits in both case modes.

The source main file stayed byte-identical while the WAL grew from 20,632 to
65,952 bytes. The two WAL generations contained five and sixteen complete
frames. The later WAL started with all five original frames. A separate
process preserved both pairs. SQLite replay of those pairs matched every row
and rowid in the Rust backups. The shipping store read private copies of all
four backups. The initial Fedora receipt under
`artifacts/rust/rw03-backup-2898ef2/cross-03/result.json` has SHA-256
`216c8086cf6317917b87e668d43c538bb01adc582397cb16b65dceb3530b29d4`.
Ten Fedora integration tests also covered native write contention, competing
reservations, rejected versions in the WAL and failed final integrity checks.
[Backup source and requirements](../../rust/crates/ifw-persistence/src/backup.rs) ·
[Native trial](../../tools/rust-qa/storage/README.md#product-wal-backups).

At `e2caa31` the same live-WAL trial passed on Ubuntu x64/ARM64, Windows
ARM64 and the local Windows x64 guest. Both generations were distinguished by
a single 100 ns tick in account history and by the completed repair, asset and
album binding. Each Linux target passed 85 workspace tests. The local Windows
x64 guest passed 78 tests in 20 original harnesses. Its `verified.json` digest
is `671dc06ec1e0cd13e339babb9360d6bf49efbf3410e8ed176eba72b3491cfc0c`.
The separate workspace step on Windows ARM64 stopped at Clippy's unused
mutable directory builder. Its product backup step completed independently.
[Native comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46216322274) ·
[Windows x64 workspace input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46216322691/artifacts/15292545273) ·
[Windows x64 storage input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46216322252/artifacts/15291649564).

On Fedora x64 at `e2caa31`, the existing C# worker test restarted from
a 45,056-byte backup made by the product API after a synthetic interrupted
timestamp repair. The pre-repair donor was rejected. The test received the
product's backup through a hard link, verified the copy in its restart profile
and completed the pending repair without another transfer. The journal row
count went from zero to one and back to zero. The restored file time was
`2004-02-04T06:08:10.0000000+00:00`. The backup SHA-256 was
`77a5177e1cb6f38fa08d0ea451dc56d3080970353efc1c8cfda1863766ad0f22`.
The local `artifacts/rust/rw03-worker-product-e2caa31/product-worker.json`
binds the QA adapter, worker test assembly, returned bytes and original TRX.
Using the same adapter, independent Fedora x64 runs also handed the product
backup to the C# worker after a synthetic download, upload and deletion. Each
case rejected its earlier donor. For all four cases the returned file matched
the product output by inode and SHA-256. The independent comparison read
every column and rowid in the four tables. The per-scenario receipts and
worker TRX files are retained beside the repair result. The four-case
`four-restarts.zip` archive has 428 verified members and SHA-256
`601b7112061dd72b5652aaa3fbce6943b630306b59352b587dcc781bb81eccf4`.
At `6270de9` the checked-in product handoff also passed all four cases on
Fedora x64 and on native Ubuntu x64 and ARM64. The independent Ubuntu replay
verified the Actions digests, compiled executable identities, C# test results
and physical rows in the donor, product backup and returned file. The
Windows ARM64 job stopped in a Python test that compared the expanded
executable path against its Windows short name. That job produced no worker
restart results. The test now compares the resolved paths.
[Original native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46218659467) ·
[Windows path correction](https://github.com/VoltKraft/immich-folder-watch/commit/939030284990f2298fddca3d4abae954d51a7ca6).

The local Server 2025 x64 guest passed all four worker restarts with the
complete storage compiler archive at `2eea43a`. The earlier archive omitted
a hidden file listed by its own manifest and was rejected before boot. NTFS
confirmed the returned file and the product snapshot were the same file
before each handoff. The offline guest also passed all 78 workspace tests at
`6270de9` and shut down after the run. Its verified receipt has SHA-256
`54e2c56b9d45869cfc866848b0e7c32748134514c8d65ad6bd8acb126d3717ed`.
[Local storage procedure](../../tools/rust-qa/windows-local/storage.md) ·
[Windows x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219189389/artifacts/15293079136).

At `9390302` all twelve worker restarts passed on native Ubuntu x64, Ubuntu
ARM64 and Windows ARM64. Each of the three original storage archives binds
304 tracked sources, both native executables and the C# assembly. Independent
replay checked each stale-donor refusal, the catalog and row IDs in every
table, the product file and the exact bytes consumed by the restarted worker.
The corresponding native workspaces passed 89, 89 and 82 tests. Windows x64
passed the same four scenarios at `e7eb65e`; the only change from that commit
to `9390302` was the Python test for equivalent executable paths. The
independent hosted receipt `artifacts/rust/rw03-worker-hosted/9390302/verified.json`
has SHA-256 `a185e8b78b19313a36f10c276e7c74926804706ce678a24c942a35d107bec624`.
The CodeQL analyses retained all 43 tracked Rust sources. Each executed 40
queries with zero findings. [Native worker restarts](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219708187) ·
[Linux and Windows CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46219712125).

The corrected directory reservation at `b87dcf5` passed Clippy and all 78
native Windows ARM64 workspace tests. Ubuntu x64 and ARM64 and Fedora x64
each passed 85. The local Windows x64 guest passed 78 tests, including the
eight backup tests. It also completed the two-generation C# exchange, shut
down and released its memory. The local receipt SHA-256 is
`2d22571af7fadfab0442ace56760c5d47d98275fd84df20f20ec98d22b924fb1`.
Both CodeQL configurations checked 39 source files with zero findings.
All three hosted backup runs passed both case modes. The eight verified
workspace, storage and CodeQL archives are indexed by the local receipt
`artifacts/rust/rw03-hosted/b87dcf5/verified.json` (SHA-256
`28fc3a71be37d0c14536534ea72f11e45d14ce4f01721bc109895b413bc4f2ae`).
[Native workspace and backup runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46217065973) ·
[Local x64 workspace input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46217066028/artifacts/15292485999) ·
[Local x64 storage input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46217065933/artifacts/15292456198) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46217071040).

## Overall acceptance

The ordinary Linux x64 editor and the storage and transport assessment
linked as separate executables from one frozen resolution at `7caa663`.
The original GUI ELF passed native input and lifecycle trials on Fedora
X11 and Wayland. The other ELF passed the five legacy upload-identity
and retry-body cases. [Native compiler, programs and both desktop results](rw02-combined-profile.md#two-native-fedora-x64-executables-at-7caa663).
The five original font files were individually located by their complete
contents within a read-only segment of each executable.
[Ten source-bound ELF offsets](rw02-combined-sbom.md#font-bytes-in-both-ordinary-fedora-x64-executables-at-7caa663).

On Fedora x64 at `1e769b4`, both X11 and Wayland retired the original
window when its native Close coincided with destruction of the Vulkan
device. Its original worker processed a file before explicit Open and a
second file afterward. Both visible-loss controls also recovered the
focused draft and accepted another key.
[Original graphics observations](rw02-graphics.md#native-close-during-device-loss).

At `8357fe7` Windows x64 passed visible, already hidden and simultaneous
Close/device-loss trials on the local guest. Both closed HWNDs were
destroyed before explicit Open. Each original worker continued while
closed and after the new editor accepted input.
[Native windows, frame counts and original archives](rw02-windows-window.md#native-window-destruction-before-an-explicit-open-at-8357fe7).

The same x64 GUI passed 37 native tests, four launch/Explorer cases and the
96/192-DPI edit on one window in a connected RDP session. Eight of eleven
same-host WPF resource limits passed. Idle reopen exceeded its 17.603 ms
limit at 18.6807 ms. All three second calibration reopens finished drawing
before the observer reported the visible window, leaving the two idle
presentation rates unqualified. All 798 bounded scan reopens contained
file-qualified full frames.
[Resource comparison](../../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-8357fe7) ·
[RDP window](rw02-windows-display.md#local-x64-rdp-and-both-displays-at-8357fe7).

A separate comparison of the unchanged x64 executable met all eleven
same-run WPF limits. A direct native observer found the original visible
window before three complete transfers on each of the six calibration
reopens. All six scans completed both 100,000-file passes. Two detached
readbacks produced the same SHA-256 for the complete result.
[Three WPF and three Rust trials](../../tools/rust-qa/windows-local/performance.md#direct-observation-of-the-same-hwnd-during-the-two-calibration-reopens).

On Windows ARM64 the ordinary retained editor at `483283e` passed all
eleven same-host resource limits. Six original file traces cover all
twelve 100,000-file passes. Each Rust idle trial recorded zero presentations
in the visible and hidden intervals and a positive DXGI control at each
reopen. At `483283e` and `3478f92`, private-desktop edits confirmed focus
and the backwards selection on the original HWND after ordinary second
launch. The hidden-HWND query was absent from both originals. Four
Default-desktop trials stopped when another window covered the field.
[Native ARM64 comparison](../../tools/rust-qa/gui/windows-arm64/performance.md) ·
[Private selections](rw02-windows-text.md#backward-selection-on-the-ordinary-retained-arm64-editor) ·
[Native editor crops](rw02-windows-display.md#stationary-frames-from-the-ordinary-retained-arm64-editor).

The second ordinary ARM64 comparison at `19bcd33` also met all eleven
limits. Three idle and three scan records trace the original DX12
renderer. Of 582 successful scan presentations, 561 occurred wholly
inside a qualified reopen interval with file activity before and after
the call. The private keyboard trial at that revision directly confirmed
the original hidden HWND and its owner before reopening. Both private
96-DPI display controls changed 645 pixels on their respective original
fields. The two Default fields remained covered.
[Native ARM64 timing and original ETW traces](../../tools/rust-qa/gui/windows-arm64/performance.md) ·
[Hidden HWND and native input](rw02-windows-text.md#original-hwnd-while-hidden-at-19bcd33).

The ordinary editor and the combined storage/transport assessment have
now each run on all four native targets from the reviewed target-specific
graphs. The x64 Windows guest ran the original programs compiled at
`ecd4ed4`; the native ARM64 console ran the pair built at `0bd198c`.
Ubuntu x64 and ARM64 ran both programs at `2980ed1`, including native
X11 and Wayland editor input. All eight executables contain the five
original font files. A subsequent complete native comparison ran all
eight feasibility executables from `0bd198c` and reproduced all four
original notice bundles. The four candidate packages under RI-AC02/08
remain open. [Same-revision compiler and runtime results](rw02-combined-profile.md#four-native-targets-at-one-revision).
[Windows x64](rw02-combined-profile.md#two-native-windows-x64-programs-at-ecd4ed4) ·
[Windows ARM64](rw02-combined-profile.md#two-native-windows-arm64-programs-at-0bd198c) ·
[Ubuntu pair](rw02-combined-profile.md#native-ubuntu-source-archives-and-desktop-replay-at-2980ed1) ·
[SPDX and original notices](rw02-combined-sbom.md#ordinary-ubuntu-editor-and-combined-executable-at-2980ed1).

On the local Windows x64 guest at `6eb3a12` all eleven WPF resource limits
passed in three paired trials. All 827 bounded reopens recorded a full
editor mesh transfer before the next Close. In 826 intervals a transfer
also met the independent file-activity timing condition.
[Six native trials and the independently replayed intervals](../../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-6eb3a12).

At `3422432` the realtime client stopped retrying a rejected Socket.IO
namespace join and kept reading albums. The local Windows x64 guest and
native Windows ARM64 each passed 20 unit and 53 wire cases. Both native
Ubuntu architectures passed 26 unit and 76 wire cases. The Fedora replay
of the signed client, previous Rust executable and corrected Rust
executable covered 24 cases on the original server libraries.
[Signed 3.0.4 comparison and wire controls](rw02-realtime-transport.md#server-rejects-a-namespace-join).

The Windows startup language uses the Rust reader for shipping YAML and
the process UI culture before the first editor and Explorer menu. Windows
x64 and ARM64 source graphs and compiler type checks passed. At `2e938b1`,
the offline Server 2025 x64 guest displayed German for automatic and
saved German. Both English configurations displayed English in the first
editor and first Explorer menu. Its real account UI culture was `de-DE`.
On Windows 11 ARM64 at `5570c18`, automatic and saved English opened an
English editor on the `en-US` console. Saved German opened a German editor.
The observer verified four accessible controls and password masking in
each fresh window. The ARM64 Explorer menu remains unverified.
[Windows trial](../../tools/rust-qa/gui/windows-language/README.md) ·
[Compiler inputs](rw02-gui-dependencies.md#windows-startup-language-and-compiler-inputs).

For the desktop accessibility requirement, the Fedora x64 private Flatpak
at `9cbbf41` exposed four focused controls to the external reader in each
saved language. Orca spoke all eight labels. The ordinary GUI integrated
the saved startup language at `c361c69`. At `048b0d7` the normal Ubuntu
x64 and ARM64 builds each spoke the four focused controls in German and
English through the installed application's existing proxy. Both test
refs also started and exited with the accessibility bus absent.
[Installed reader and compiler controls](../../tools/rust-qa/gui/flatpak/README.md#installed-reader-from-the-ordinary-compiler-directory) ·
[Ubuntu x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46141403406/artifacts/15262595804) ·
[Ubuntu ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46141403406/artifacts/15262181425).

For RI-AC03, all four native targets at `9d4d550` preserved the complete
original SQLite family for two refused version-99 profiles in the WAL
and checked effective write access on a supported profile. Both Windows
architectures and both Ubuntu architectures independently recovered the
three committed version/value pairs. The x64 Windows trial ran in the
local VM. Live-writer handoff and production migration remain open.
[Quiescent WAL results](rw02-storage-inputs.md#schema-version-in-a-quiescent-wal).

At `fc2738f` the native Windows ARM64 recovery fixture opened each restored
profile through the reviewed adapter. Both readers recovered eight cases,
including two full FAT16 volumes. On the local Windows x64 guest the
reinstalled 3.0.4 WPF editor displayed the original Unicode album edited by
Rust and preserved all four synthetic profile files through Quit.
[ARM64 recovery and detached images](rw02-storage-faults.md#recovery-through-the-existing-profile-opener-at-fc2738f-2026-11-28) ·
[Installed WPF readback](../../tools/rust-qa/instance/cross-session/transaction/rust-return.md#local-windows-x64-result).

The ordinary visible Quit after tray loss passed on Fedora x64 at
`c268a82`. The observer measured the focused button and pressed Space.
The original worker had found a second file while hidden and exited
successfully before the primary drained and released the bus name.
Windows x64 also passed the visible window-Quit trial on the local
Server 2025 VM with a real refusal from the Shell, successful worker
exit, final GUI drain and restored input desktop. The partial-registration
API sequence has separate model coverage. The Windows ARM64 repeat at
`07c0d70` passed the window-Quit trial on its private console desktop.
RW-02 remains open.
[Fedora X11 evidence](../../tools/rust-qa/gui/tray-loss-quit.md) ·
[Local Windows x64 results](../../tools/rust-qa/windows-local/README.md#visible-quit-when-the-windows-tray-is-unavailable) ·
[Windows adapter record](rw02-windows-services.md#partial-windows-tray-registration).

On native Ubuntu ARM64 the same ordinary editor at `245a921` passed all
40 unit tests and four lifecycle cases per desktop. Orca spoke the
focused Quit button in German and English on both X11 and Wayland. The
original primary retained the field, caret and backwards selection after
its second launch. [Original observations and compiler archive](rw02-native-gui.md#ubuntu-arm64-selection-and-quit-focus-at-245a921).

On Fedora x64 the installed portal client at `c7c614f` opened both selected
directory grants and retained the literal percent escape in the second
folder name. After its revocation, a new process read the control grant
and observed `ENOENT` for the revoked URI on both X11 and Wayland.
Native Ubuntu ARM64 reproduced both installed trials with the same sources.
At `3116139` both installed desktops on Fedora x64 displayed the host
label. On Ubuntu ARM64, Documents v4 yielded the grant path on both
desktops. Each client retained grant-relative access.
[Native folder labels](rw02-portal-dialog.md#resolving-the-display-name-inside-the-installed-flatpak).
On Fedora x64 two fresh installed clients also reopened a saved subfolder
through its parent grant. With an unreachable session bus the directory's
own label remained available. Revoking the parent removed subfolder
access on both desktops. Both native Ubuntu ARM64 clients also passed
using the Documents v4 grant label. [Saved subfolder trials](rw02-portal-dialog.md#reopening-a-subfolder-of-an-existing-grant).
The editor at `b71b573` also retained keyboard focus and its directional
Unicode selection after an ordinary reopen on both backends.
Two Windows x64 console runs also recovered the original selection in
the replacement HWND, extended the left edge and replaced the selected
text without refocusing the field. The native ARM64 trial at `d8386a0`
also preserved the selection on its private console and restored the
original desktop. [Windows x64 editor and native input](rw02-windows-text.md#backward-filename-selection-across-an-ordinary-x64-second-launch) ·
[ARM64 editor readback](rw02-windows-text.md#arm64-filename-selection-on-the-private-console).
[Selected grants and revocation](rw02-portal-dialog.md#opening-and-revoking-a-directory-with-an-escaped-name) ·
[Native editor measurements](rw02-native-gui.md#filename-selection-after-a-normal-close-and-second-launch).

Ubuntu x64 and ARM64 passed all eleven paired resource limits during the
native three-trial inventory with the GUI and worker from `9487dbe`.
On Windows ARM64 a normal WinRT send succeeded in application mode and
the Shell retained the notification. The repeat at `bc41f49` covered the
visible foreground window 87 times. Neither screen nor accessibility
observations confirmed the banner.
[Ubuntu resource measurements](rw02-performance.md#retained-worker-budget-on-ubuntu-x64-and-arm64-at-9487dbe) ·
[ARM64 sender and desktop observations](../../tools/rust-qa/windows-services/toast-history.md#foreground-and-desktop-root-coverage-on-windows-arm64).

The local standard user's x64 RDP and console sessions verified a
WPF-to-Rust handover after one committed upload. The original WPF process
exited through tray Quit before the Rust endpoint and writer guard were
acquired. The reverse launch order still permits a WPF upload with Rust
already admitted, leaving RI-AC05 open.
On x64, a read-only preflight identified the still-installed shipping
MSI and returned the same veto both before WPF first launched and while
its editor was open. With WPF already stopped, a private major upgrade
removed the ordinary installed launch paths. Its failure path restored
the original executable through Windows Installer rollback. After reinstall,
the original WPF started and quit normally in RDP using the unchanged
profile. On two fresh x64 guests, the private successor refused to start
its transaction while WPF was already open in RDP. The original window
and tray survived until a normal Quit. A later launch during the transaction
remains unverified.
[Installed WPF during the MSI refusal](../../tools/rust-qa/instance/cross-session/transaction/running-wpf.md#windows-server-2025-x64-results) ·
[Native MSI transaction and limits](../../tools/rust-qa/instance/cross-session/installed-writer.md#server-2025-x64-result-at-2ba4006) ·
[Installed MSI preflight](rw02-cross-session.md#identifying-a-still-installed-wpf-before-the-next-launch) ·
[WPF-first handover](../../tools/rust-qa/instance/cross-session/wpf-handover.md#local-server-2025-handover-at-bfd99b2) ·
[Both launch orders](rw02-cross-session.md#installed-304-worker-in-another-session).

On the local 4 GiB Server 2025 x64 guest, the ordinary Explorer surface
opened the background-start editor and reopened its original HWND after
close. Both cases preserved the inventory worker, acquired keyboard
focus and removed the tray icon on Quit.
[Native callbacks and raw guest archive](rw02-windows-services.md#both-explorer-starts-on-windows-server-2025).

In a separate local x64 session, the three physical Explorer menu selections
at `56b7ae8` focused the original GUI, replaced its worker and drained both
processes on Quit. The observer verified both worker exit codes, the final
empty process job and removal of the original Shell icon. On Fedora x64 the
background GUI accepted only the two current accepting watchers across five
different owners and kept its window hidden through both delayed replies.
[Explorer menu and replay](../../tools/rust-qa/windows-launcher/tray-menu.md#local-server-2025-result-at-56b7ae8) ·
[Linux bus and process observations](rw02-linux-services.md#watcher-handover-in-the-original-background-gui).

At `d4641e5`, the Fedora x64 GUI registered with the original watcher
after its late interface export, reopened the original X11 window and
drained the original worker on Quit. The retained control missed that export.
[Delayed-watcher comparison](rw02-linux-services.md#tray-watcher-that-exports-its-interface-late).

Both Ubuntu architectures repeated the late export and four X11 argument
cases at `f0f1b61`. On Fedora the signed 3.0.4 Linux application and the
Rust GUI both stayed hidden for a nonleading mixed-case autostart argument
when a watcher was present and opened when it was absent.
[Signed and native startup observations](rw02-instance.md#linux-background-arguments-on-the-primary-and-secondary).

Both native Ubuntu desktops passed physical Open, Restart and Quit at
`9487dbe` after KDED reloaded its watcher. Open focused the original
window, Restart replaced the original worker, and each replacement
completed both inventories before Quit. Both panel menus changed from
German to English. Independent readback verified both Actions archives.
[Native Plasma menu, bus and worker observations](rw02-plasma.md#native-ubuntu-tray-menu-and-worker-restart-at-9487dbe).

On Fedora x64 the installed test Flatpak kept its original D-Bus proxy
when the external watcher changed. An independent client's menu Open
restored the original window and Quit ended the GUI, its wrappers and
the proxy. The private installation was empty after uninstall.
[Installed Flatpak menu and process evidence](rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak).

The same GUI-only trial passed on native Ubuntu x64 and ARM64 at
`e772fd0`. Each original ZIP, signed runtime and loaded driver matched
its receipt. The separate installed Fedora trial replaced its live worker
through the exported menu, verified both scans by the new worker and
returned the original profile to the signed 3.0.4 GUI after Quit.
[Ubuntu archives](rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak) ·
[Fedora worker lifetimes](rw02-instance.md#restart-and-quit-from-the-installed-rust-tray-with-live-inventory).

Windows Server 2022 x64 at `47fe26d` showed the registered background-start
icon and its acknowledged color change at the same point. At `3c4d62c` the
same hosted image delivered the Shell callback, showed and focused the
background-start GUI, and preserved the worker. At `29ce1c0` a fresh x64
desktop passed reopening the original window after closing to the tray,
with focus, the same worker and clean Quit. Each second GUI lacked a
usable icon rectangle on its desktop. ARM64 activation remains open.
[Hidden start](rw02-windows-services.md#explorer-activation-after-a-hidden-start-at-3c4d62c) ·
[Reopen after close](rw02-windows-services.md#explorer-reopened-the-original-closed-window-at-29ce1c0).

At `3d55500` on Windows Server 2022 x64, a second ordinary launch opened
the background-start primary when Explorer reported no usable icon rectangle.
The original worker survived, the primary received foreground and keyboard
focus, and the secondary exited zero. The same condition after a manual
close still needs a native observation.
[Original HWND, worker and second launch](rw02-windows-services.md#ordinary-launch-when-the-registered-icon-has-no-rectangle).

At `20dfb10` the x64 Explorer left quiet time after 48 minutes. The
classic sender received a show callback, and WinRT history contained
the normal and suppressed entries with their exact text. None of the
96 classic or 93 WinRT screen samples showed the expected title and body.
A later [local x64 console trial](rw02-windows-services.md#visible-winrt-banner-on-the-local-windows-server-2025-x64-console) captured the expected title and body. Windows ARM64 presentation remains open.
[Original Windows notification archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46034955133/artifacts/15221500889).

On Fedora x64 the Rust realtime adapter kept one application session after
the server ended its namespace or closed the WebSocket. Authenticated
inventory continued. At `d97eb33` the root and named subscriptions also
recovered after abrupt loss against the server versions pinned by Immich
3.4.2. Refused initial upgrades admitted zero events. The Fedora x64
suite passed 35 wire cases and six unit tests. Hosted repeats are pending.
[Paired shipping-client and Rust trials](rw02-realtime-transport.md#server-closes-an-established-websocket) ·
[Initial admission and original server comparison](rw02-realtime-transport.md#pausing-polling-before-the-initial-websocket-upgrade).

On Fedora x64 at `12400d8` all 39 wire scenarios and six unit tests
passed. Rust and the signed shipping assemblies used either an isolated
Linux CA bundle or a hashed directory for authenticated inventory and a
WebSocket session. Both rejected a foreign issuer and an incorrect host
identity, including during the WebSocket upgrade after a valid polling join.
[Private CA and peer results](rw02-realtime-transport.md#linux-platform-trust-with-private-certificates).

On Fedora x64 the HTTPS proxy comparison qualified authenticated REST,
polling and the WebSocket upgrade. Rust and signed .NET 3.0.4 both honored
the configured proxy and the direct-host exception. The fixed relay saw
zero API headers on CONNECT. The Rust suite passed 44 wire scenarios and
nine unit tests. The subsequent [Linux plaintext comparison](rw02-realtime-transport.md#opted-in-plaintext-websocket-through-a-linux-http-proxy) passed all 49 wire cases and thirteen unit tests. At `00443e0` the Linux transport passed 72 wire cases and 24 unit cases, including a UTF-8 Digest realm. The local Windows x64 VM completed 16 system proxy cases and restored its settings at `a2e54f5`. [Linux Digest](rw02-linux-basic-proxy.md#localized-digest-realm) · [Windows guest tests](../../tools/rust-qa/windows-local/README.md#workspace-realtime-and-combined-on-the-same-server-2025-guest).
[Proxy requests and TLS controls](rw02-realtime-transport.md#linux-proxy-selection-for-rest-and-realtime).

At `6cd7757` all five C# multipart retry cases passed on Windows and Ubuntu,
x64 and ARM64. On those four targets and on Fedora x64 the combined Rust
executable independently reproduced every identifier and retry body from
the original open file after each synthetic name was replaced. The Rust
comparison reads the body locally. Installed candidate uploads and migration
remain open.
[C# and Rust comparison](rw02-legacy.md#legacy-upload-identities-from-the-held-file) ·
[Original native upload results](rw02-combined-profile.md#offline-reconstruction-with-the-legacy-upload-comparison).

At `9313f39` the x64 display observer ran the same PE that previously passed
the CPU timing and device-recovery tests. A 640 × 400 GDI frame accompanied
a visible edit on the 96-DPI console. The later [Server 2025 x64 trial](rw02-windows-display.md#local-windows-server-2025-x64-display-trial) passed both RDP and mixed-DPI checks.
[Display evidence](rw02-windows-display.md#display-checks-with-the-measured-x64-cpu-executable).

On Windows and Ubuntu, x64 and ARM64, the YAML comparison at `9313f39`
passed all 87 inputs and 228 C# readbacks per platform. Rust rejects invalid
earlier values in repeated properties. On Fedora x64 the previous 82 cases
also preserved all 112 output files byte for byte.
[Repeated properties and signed 3.0.4 comparison](rw02-yaml.md#repeated-properties-in-the-shipping-configuration).

At `1d9f94d` Rust omitted the API key and private endpoint from debug
output while preserving all 114 emitted YAML files byte for byte on
Fedora x64. All 228 C# readbacks passed. Thirty watch- and log-path
comparisons matched the signed release's editable and resolved values.
[Diagnostic and path checks](rw02-yaml.md#configuration-diagnostics-and-native-path-comparisons).

At `dddb21a` the private Windows x64 CPU renderer met all eleven WPF
limits. All 421 file-qualified reopens drew a complete editor frame
before the next close. The ordinary retained renderer met eight limits
on that host. A second native run at `972adc6` also met all eleven
limits with 171 full frames across 172 eligible reopen intervals.
Automatic WARP selection at `3b488ca` met all eleven limits on a third
host and drew a complete frame on each of 246 eligible reopens. The
separate sampler-handoff example stopped before the first visible sample
on that revision. At `10ab0b8` automatic selection again met all eleven
limits. The example switched from CPU painting to wgpu on the original
window. All three screen captures preserved the expected texture colors.
The separate device-loss trial stopped before requesting destruction.
At `483f053` the same measured executable passed a real WARP device
loss. Its new window showed the existing edit, accepted the next edit
and retained the original worker through another inventory and normal Quit.
[First native CPU trial](rw02-windows-window.md#native-windows-x64-cpu-renderer-at-dddb21a) ·
[Second native CPU trial](rw02-windows-window.md#native-windows-x64-cpu-repeat-at-972adc6) ·
[Automatic selection](rw02-windows-window.md#automatic-warp-selection-on-windows-x64-at-3b488ca) ·
[Visible texture handoff](rw02-windows-window.md#visible-texture-handoff-on-windows-x64-at-10ab0b8) ·
[WARP recovery](rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053).

The native foreground F24 checks at `de3eec4` restored focus on both Windows
architectures and preserved the original workers. The x64 observation
resolved equal resume and SHOW timestamps using the original HWND's
hidden state immediately after resume. Explorer activation remains open.
[Native keyboard observations](rw02-instance.md#ordering-a-fast-foreground-keyboard-launch).

At `c4d05b6` the installed 3.0.4 Windows worker consumed the Rust-returned
database on both architectures. On the x64 Default desktop and the ARM64
private input desktop, the second WPF process preserved ROWID 1 and
uploaded only the new PNG as ROWID 2. Both processes quit through the
shipping menu on each desktop. The ARM64 Default trial verified the
first upload and live backup, then stopped with another process covering
all 16 candidate points for Quit. All three MSIs were removed.
[Native runs and independent SQLite readbacks](rw01-storage-contract.md#installed-windows-worker-restart-at-c4d05b6).

At `d7c084c` the installed WPF secondary reopened the original Rust window
on both Windows architectures. Both Rust inventory workers completed the
two file queries. The opposite order passed on x64. On ARM64 the Rust
secondary reactivated WPF and exited normally, but the observer could
not select Quit on that Default desktop. Both Rust-primary runs passed
again at `69b3ddd`. All four x64 ETW snapshots and the completed trace
reported zero loss. Standard-user cross-session writer exclusion remains open.
[Both launch orders](rw02-instance.md#installed-windows-activation-at-d7c084c) ·
[Native trace evidence](../../tools/rust-qa/windows-msi-interop/file-trace.md).

At `0bb39bf` all sixteen native C# worker restarts used the expected
Rust-returned SQLite backup. Detached replay matched the four original
tables and the external state for each activity on each target.
[Native recovery and archived inputs](rw01-storage-contract.md#native-worker-recovery-at-0bb39bf).

Both native Ubuntu architectures reopened the same signed shipping window
after an ordinary secondary Flatpak launch at `5b6cebf`. All four original
3.0.4 packages also passed installation, repair, removal and retained-profile
readback. The paired Ubuntu Rust desktop measurements at `ead9fb3` met all
eleven resource limits on each architecture.
[Shipping packages](rw01-installed-packages.md#two-signed-launches-on-both-ubuntu-architectures-at-5b6cebf) ·
[Linux measurements](rw02-native-gui.md#ubuntu-native-results-at-ead9fb3).

On Fedora x64 and on both native Ubuntu architectures the installed
Flatpak trial exercised both launch orders. On Ubuntu at `3d67a46`
five observations followed each Rust inventory worker. The signed
3.0.4 worker reopened Rust’s backup after a real upload to the isolated
peer, kept the original row and uploaded only the new image. Independent
replay checked both request bodies, 16 WAL frames and final ROWIDs 1
and 2 on each host. Installed migration of the complete Rust sync engine
remains an RW-07 requirement.
[Native Ubuntu handover](rw01-storage-contract.md#installed-ubuntu-worker-restart-at-3d67a46) ·
[Fedora handover and earlier Ubuntu failure](rw01-storage-contract.md#native-linux-handover-and-backup-observer).

At `2dd5f93` the installed Windows x64 worker reopened its live
Rust backup after a real upload. Only the second PNG was uploaded at
restart. Native ARM64 confirmed the first upload and live backup before
its Quit observer stopped. Both original Windows MSIs were removed.
[Installed Windows recovery and source archives](rw01-storage-contract.md#installed-windows-worker-restart-at-2dd5f93).
The second x64 run at `f8cf6b1` passed the complete installed worker
restart again. The ARM64 observer captured a foreign foreground window
over its selected point before the first Quit.
[Second Windows recovery run](rw01-storage-contract.md#installed-windows-worker-restart-at-f8cf6b1).

At `1d3af9a` a normal start of the installed WPF 3.0.4 executable on
Windows x64 and ARM64 reopened the retained Rust primary in the same
session. Each original Rust inventory worker read the new file twice.
Both installations were removed. On ARM64 the foreground request was
declined. At `ef28520` both start orders reopened the original window on
each architecture. The reverse WPF trials stopped at the subsequent Quit
selection. Standard-user cross-session writer exclusion remains open.
[Native Windows activation and independent readbacks](rw02-instance.md#installed-windows-secondary-at-1d3af9a).
[Both start orders and native Quit outcome](rw02-instance.md#both-installed-windows-launch-orders-at-ef28520).
The installed x64 WPF primary passed through orderly Quit at both
`2dd5f93` and `f8cf6b1`. ARM64 reopened the WPF window at both
commits. With Rust primary the ARM64 worker passed twice and the two
recent x64 kernel traces lost events.
[Repeated native measurements](rw02-instance.md#installed-windows-activation-at-f8cf6b1).

On Fedora x64 the Rust YAML adapter preserved the physical line and paragraph
separators written by .NET 3.0.4 in paths, album names and filters. Known
values retain their own anchors when later unknown properties reuse a
name. All 74 profiles and 204 C# readbacks passed. The Windows and Linux
managed release assemblies each reopened 34 Unicode outputs and 22 alias
outputs on that Linux host.
The correction at `0bb39bf` matched the shipping reader on the three
compact mappings it rejected. Windows and Ubuntu x64 and ARM64 each
passed all 82 profiles and 224 C# readbacks. Independent replay checked
all 448 generated YAML files.
[Physical separators](rw02-yaml.md#physical-unicode-breaks-in-shipping-saves) ·
[Property and alias controls](rw02-yaml.md#anchors-on-recognized-and-skipped-properties) ·
[Four native compact mapping runs](rw02-yaml.md#four-native-anchor-and-compact-mapping-exchanges-at-0bb39bf).

At `e2f161b` each of the four native hosts passed 59 YAML cases including
160 C# readback comparisons. All four preserved the leading U+FEFF in a
saved album and passed 20 realtime scenarios, including namespace
acknowledgement over either transport and peer-observed disconnects.
On both Ubuntu architectures the original and relinked Rust builds read
the expected sub-microsecond timestamp from the held file.
[Four-host YAML](rw02-yaml.md#native-format-mark-exchange-at-e2f161b) ·
[Four-host transport](rw02-realtime-transport.md#four-native-transport-results-at-e2f161b) ·
[Offline relinks](rw02-combined-profile.md).

At `ead9fb3` each Windows host completed all three WPF reference trials.
Both retained ARM64 Mailbox profiles met all eleven same-host limits.
An ordinary second launch reopened the original ARM64 window in the
background. Both retained x64 Mailbox profiles exceeded the scan-close
and scan-reopen limits. On x64 an ordinary second launch focused the
retained window. Both architectures passed the ordinary and reopened
filename trials. Visible tray activation and notification, reversible
contrast, standard-user cross-session ownership, mixed DPI and RDP
remain open.
[Windows timing and archive details](rw02-windows-window.md#windows-results-at-ead9fb3).

The `0bb39bf` repeat gave eleven of eleven limits for both Windows ARM64
Mailbox profiles and eight for each x64 profile. The x64 idle close also
exceeded its limit on this host. Both foreground keyboard trials passed.
The ordinary ARM64 second launch reopened the window without foreground
focus. Both Ubuntu desktop jobs at `3d67a46` passed the eleven resource
limits and the installed handover.
[Windows repeat](rw02-windows-window.md#windows-results-at-0bb39bf) ·
[Ubuntu repeat](rw02-native-gui.md#ubuntu-native-results-at-3d67a46).

At `de3eec4` the focused x64 workflow completed both native DWM trials.
Disabling transitions on the original HWND left scan close and reopen
above their WPF ceilings. The three ordinary retained trials met eight of
eleven limits. RW-02 remains open.
[WPF limits, file activity, editor pixels and archive](../../tools/rust-qa/windows-warm-window/dwm-transitions.md#native-windows-x64-result-at-de3eec4).

At `c52da2d` the x64 GUI processed 238 close requests during a pending
frame wait and hid the original window before the frame was available.
It met nine of eleven same-host WPF limits. Under inventory load, close
p95 was 22.03 ms against 19.77 ms and reopen was 45.88 ms against
21.70 ms. The Rust worker completed two scans of 100,000 files. The
archive also confirms the reopened editor's pixels and clean shutdown.
[Native measurement and original traces](rw02-windows-window.md#one-shot-frame-readiness-on-windows-x64-at-c52da2d).

Every native host at `4e3dbc4` added one case-compatible Rust row in
each of its two C# databases. Both subsequent C# upserts preserved its
ROWID and every existing row. Independent readback covered 32 SQLite
files. This closes the native insertion trial under RI-AC03.
[Four-target originals and runtime versions](rw02-legacy.md#native-sqlite-insert-and-two-c-upserts-at-4e3dbc4).

At `5efe1f1` Rust opened ordinary .NET saves with 100 and 300 watch
folders and wrote unchanged and edited copies on all four targets. The
C# loader read both. The 301-folder result was identical across targets
and the original UTF-8 and UTF-32LE files retained their hashes.
[Four native YAML exchanges](rw02-yaml.md#four-native-saved-folder-exchanges-at-5efe1f1).

On Fedora x64, Rust backed up a configured, signed 3.0.4 process's live
WAL after an upload. A new signed process opened the returned database
and successfully uploaded a second image. The peer observed the original
image once across both lifetimes. This adds installed evidence for a
shipping worker consuming Rust's backup under RI-AC03.
[Installed backup, restart and readback](rw01-storage-contract.md#installed-fedora-worker-resumes-from-a-live-rust-backup).

At `e2f161b` both Ubuntu desktops passed all eleven resource checks. The
GUI answered all 117 x64 and 184 ARM64 requests issued during observed
file reads. [Ubuntu desktop evidence](rw02-native-gui.md#ubuntu-native-results-at-e2f161b).

### Earlier criterion results

These rows preserve previous evaluations, including excluded packages.
Use [the current criteria](#acceptance-at-e2845a6c) for the decision.

| Criteria | Earlier result | Evidence and gaps at the time |
| --- | --- | --- |
| RI-AC01 / PAR-01…10 | Open | The [candidate parity matrix](candidate-56a25007-parity.md) separates verified results from outstanding native comparisons for each requirement. |
| RI-AC02 | Passed at `56a25007` | [Four builds](candidate-artifacts.md#application-paths-at-56a25007) and [independent runtime review](../status.md#verified-package-inputs-at-56a25007) passed. The Windows portable package needs VCRUNTIME140.dll. Linux uses Freedesktop 26.08. ARM64 is experimental. |
| RI-AC03 | Open | [Exact-row updates on copies of three C# writer profiles](rw02-legacy.md#updating-a-known-row-on-finalized-copies), WAL/crash and native full-volume results. [New Rust insertions](rw02-legacy.md#c-readback-of-newly-inserted-rust-rows) showed a lookup mismatch across casing profiles on Linux x64. The [first C# writes after rollback](rw02-legacy.md#first-c-upsert-after-rollback) produced eight duplicate entries across four synthetic copies. A [three-profile insertion check](rw02-legacy.md#inserting-a-new-row-across-three-qualified-rollback-profiles) then preserved 24 new rows through 144 C# upserts without duplicates. [Detached YAML readback](rw02-yaml.md#reading-the-original-yaml-file-bytes) covers BOM selection and malformed data. On all four targets the [shipping worker resumed from a Rust backup](rw01-storage-contract.md#four-worker-restarts-on-each-native-target) after download, upload, deletion and interrupted timestamp repair. Production write policy, migration and rollback after Rust engine activity remain open. |
| RI-AC04 | Open | Independent native safe-fs and integration reviews, adversarial failures and sentinels |
| RI-AC05 | Open | Both start orders passed with active inventory and upload workers on [Fedora](rw02-instance.md#rust-startup-during-a-signed-worker-upload) and [native Ubuntu x64 and ARM64](rw01-storage-contract.md#installed-ubuntu-worker-restart-at-3d67a46). On [both Windows targets](rw02-instance.md#installed-windows-activation-at-d7c084c) the ordinary secondary reactivated the original primary in either order. Both Rust-primary and the x64 WPF-primary trials included orderly shutdown. The [ARM64 private WPF-primary trial](rw02-instance.md#installed-arm64-wpf-activation-and-quit-at-972adc6) completed through the shipping Quit and desktop restoration. On ARM64 Default the Quit was covered. The [Server 2025 x64 guard](rw02-cross-session.md#standard-user-console-and-rdp-handover-on-windows-server-2025-x64) excluded the same standard user's second Rust writer in both directions. With the installed x64 MSI, a new WPF process in the other session uploaded while Rust held both guards. Rust refused admission when WPF owned the pipe first. The [separate config-handle trial](rw02-cross-session.md#an-exclusive-configuration-handle-during-wpf-startup) prevented startup of the configured worker for the observed interval. The [guided two-session handover](../status.md#windows-console-and-remote-session-at-00ef48f4) passed at `00ef48f4` using the retained WPF copy after MSI removal. Keep durable shutdown and the full installed lifecycle review open. The ARM64 standard-user guard trial is optional. |
| RI-AC06 | Open | The installed test Flatpak's notification appeared in GNOME Shell and disappeared from its open message list on [Fedora x64 and Ubuntu ARM64](rw02-portal-dialog.md#visible-gnome-notifications-on-linux-arm64). The [Server 2025 x64 GUI](rw02-windows-display.md#local-windows-server-2025-x64-display-trial) passed mixed DPI and RDP. The [x64 contrast trial](rw02-appearance.md#reversible-windows-server-2025-x64-contrast-on-a-named-scheme) passed both directions with exact restoration. The [x64 console](rw02-windows-services.md#visible-winrt-banner-on-the-local-windows-server-2025-x64-console) showed the ordinary WinRT notification and both labels. The [local x64 Explorer](rw02-windows-services.md#both-explorer-starts-on-windows-server-2025) activated both start modes. At `00ef48f4`, [Orca and Linux graphics recovery](../status.md#native-linux-recovery-and-editor-at-00ef48f4), [NVDA](../status.md#windows-screen-reader-at-00ef48f4), [Japanese input](../status.md#windows-japanese-input-at-00ef48f4) and [Windows mixed DPI](../status.md#windows-mixed-dpi-at-00ef48f4) passed. Keep the remaining x64 resource and graphics checks open. ARM64 display, contrast and Shell observations are optional. |
| RI-AC07 | Passed at `56a25007` | [Windows and independent reuse review](../status.md#windows-snapshot-series-at-56a25007), [GNOME](../status.md#gnome-and-independent-builds-at-56a25007) and [both dependency graphs](../status.md#verified-package-inputs-at-56a25007) passed. The product supplies both paths. The [previous review](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) identified the path selection issue. Passed at `bcb582c1`. The [workspace review](../status.md#independent-runtime-review-at-bcb582c1), [Windows Job Notebook](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) and [GNOME jobs](../status.md#gnome-lifecycle-and-mount-restart-at-bcb582c1) passed. At `d0e8d92e`, [Windows Job Notebook](../status.md#windows-album-names-graphics-and-job-notebook-at-d0e8d92e), [GNOME jobs](../status.md#gnome-activation-and-accessibility-at-d0e8d92e) and [boundary review](../status.md#private-packages-and-runtime-at-d0e8d92e) passed. Previously passed at `bc7b7918`. The [earlier Windows run](../status.md#ntfs-album-recovery-and-job-notebook-at-bc7b7918), [GNOME jobs](../status.md#gnome-activation-and-accessibility-at-bc7b7918) and [boundary review](../status.md#independent-runtime-review-at-bc7b7918) passed. At `00ef48f4`, Job Notebook ran beside the product on [GNOME x64](../status.md#native-linux-recovery-and-editor-at-00ef48f4) and [Windows x64](../status.md#windows-permission-and-login-repeat-at-00ef48f4). [Dependencies and profiles](../status.md#job-notebook-dependencies-and-profiles-at-00ef48f4) passed review. After the [platform interface correction](../status.md#desktop-platform-callbacks-and-system-colors), the [two dependency graphs and dedicated GNOME repeats](../status.md#job-notebook-during-a-second-hidden-job-at-f6ca516c) passed at `f6ca516c`. The [earlier Windows trial](../status.md#job-notebook-on-windows-x64-at-f6ca516c) passed beside the packaged editor. |
| RI-AC08 | Open at `56a25007` | Passed at `bc7b7918`. [Four builds](candidate-artifacts.md#windows-hidden-editor-at-bc7b7918), [Linux reconstruction](../status.md#independent-reconstruction-readback-at-bc7b7918), [Windows ZIP](../status.md#native-windows-offline-compiler-at-bc7b7918) and [Windows MSI](../status.md#native-windows-offline-msi-at-bc7b7918) matched. The [19 installed Flatpak cases](../status.md#live-gnome-menu-and-desktop-returns-at-bc7b7918), [signed Linux returns](../status.md#linux-worker-transfers-and-signed-returns-at-bc7b7918), [two MSI upgrades](../status.md#windows-msi-upgrades-to-022335) and [service rollback](../status.md#windows-service-successor-and-smb-at-bc7b7918) passed. The [Linux](../status.md#portable-update-and-shared-linux-return-at-bc7b7918) and [WPF](../status.md#windows-checkpoint-return-at-bc7b7918) returns covered upload, download, recoverable deletion and date repair. Returning to a compatible client preserves the remote changes. |
| RI-AC09 | Open | [Current file and package conclusions](msi-decisions-e2845a6c.md) retain separate [operator and delivery checks](msi-decisions-e2845a6c.md#still-open). [Four development-build SPDX inventories](rw02-combined-sbom.md) and [corrected notice archives](rw02-combined-notices.md) reproduced from native Cargo logs and original sources. Independent review at `9f68c58` closed the Wayland, Plasma and ring findings. The [ordinary x64 portable packages](../status.md#portable-x64-programs-at-6a25a83f) ship their own SPDX and original notices verified against both sets of executable hashes. For `624609e7` the [Linux x64 source kit](../status.md#offline-build-of-the-portable-linux-archive) reproduced the portable archive and the complete Flatpak tested on GNOME from a clean Cargo build without network access. A GNOME editor relinked with a changed LGPL protocol uploaded to private Immich and reopened its saved mapping. The [private x64 MSI inventory and Windows source kit](../status.md#installed-x64-packages-at-cb1668f9) identify the cabinet, installed message resource and embedded WiX custom action. The extracted Windows source kit matched the original compiler source records. Final candidate inventories, object-level linkage and the remaining targets’ source and relink material are open. |
| RI-AC10 | Open | Independent final review with no unresolved acceptance blocker and truthful complete handoff |

All four native targets confirmed old/new local activation in both directions and exclusion
between two cooperative Rust writers. The shipping coordinator could still
start with the new guard held. Both Windows targets observed both lock refusal
directions and reacquisition in sessions 2 and 0 of the same elevated account.
At `1b95ba0` the system listed Basic User in the original console on both
hosts. Its attempt to start the participant at that level returned exit
code 1 with zero output bytes. Neither hosted trial started an ordinary-user
writer. On November 27 five native Rust writers subsequently demonstrated
refusal in both directions and reacquisition in the same standard user's
console and RDP sessions on Server 2025 x64. The unchanged managed oracle
read the SID. In ARM64 runs at `b0fb23c` and `8505dad`, five native
Rust writers under one standard SID refused in both directions and
reacquired the same file. Session 2 used interactive logon type 2 and
session 0 used batch logon type 4. Both jobs failed their separate
profile cleanup check. Two interactive sessions on ARM64 and the installed
old/new cutover remain open. [Native ARM64 lock events and cleanup](../../tools/rust-qa/instance/cross-session/hosted-arm64/README.md).
[Native process evidence](rw02-instance.md) and [cross-session assessment](rw02-cross-session.md).

At `13e4af8` the private consoles in sessions 2 and 0 listed Basic User
on both Windows architectures. All four launches returned zero from the
utility, but none produced a participant identity or writer event. Each
elevated control recorded the expected eight lock events from five writers.
[Native Basic User results](rw02-cross-session.md#native-basic-user-console-results-at-13e4af8).

On Fedora x64, the installed Rust GUI also kept its original read-only
inventory worker while a signed 3.0.4 launch saw the live Rust socket and
exited. The same worker found a new file before and after that launch.
The two synthetic inputs were read-only inside the Rust Flatpak and absent
from the 3.0.4 sandbox. A subsequent Rust launch reopened the original
window. This covers same-session worker continuity. Installed migration
and recovery after application sync remain open.
[Installed interoperation with a running worker](rw02-instance.md#installed-shipping-launch-during-a-rust-inventory).

On Fedora x64 the configured signed 3.0.4 worker also sent a synthetic PNG
while a worker-enabled Rust launch exited at the occupied endpoint. The
test peer held its response across that launch. The signed process retained
the same TCP connection and persisted the expected asset ID exactly once.
After Quit the row reopened from its SQLite backup.
[Configured upload and process lifetime](rw02-instance.md#rust-startup-during-a-signed-worker-upload).

The `13e4af8` canonical Windows tray and launcher trials stopped before
worker startup on both architectures. Their harness held DELETE access on
the directory the worker needed to open. At `4e3dbc4` both canonical
launchers kept their original workers through reopen and drained on Quit.
The x64 window obtained foreground. The ARM64 window reopened in the
background. Neither tray trial demonstrated an actual Shell activation.
[Original logs and correction](rw02-windows-services.md#canonical-gui-startup-on-the-staged-windows-desktop-at-13e4af8) ·
[Corrected native runs](rw02-windows-services.md#corrected-canonical-windows-launcher-at-4e3dbc4).

At `3b4854d` the [watch adapter](rw02-watch-events.md) passed fifteen
filesystem scenarios on each Ubuntu architecture and thirteen on each
Windows architecture. The Windows nonrecursive watch reported a modification
of the direct child directory, then an addition and a modification of the
direct child file. Its inventory excluded the file below the child directory.
At `7517e3b` both Windows targets also observed a real zero-byte completion
after the notification buffer filled. The replacement registration recovered
all 514 files and took the Windows total to fourteen scenarios. Both Ubuntu
targets repeated fifteen. [Native overflow receipts](rw02-watch-events.md#windows-notification-loss-and-recovery-trial).

At `8091469` all four targets repeated these watch and filesystem checks.
Both Windows architectures also completed the separate direct Rust adapter
trial on FAT16 after their eight recovery cases. The 45-byte file remained
readable through the original handle after rename. Opening the new name and
reading it independently via the volume GUID confirmed the same content.
The independent review matched the four detached images to the expected
database bytes and verified the original backups after cleanup.
[Native FAT16 results](rw02-filesystem.md#ordinary-fat16-adapter-on-native-windows-2026-11-22)
· [Recovery archives](rw02-storage-faults.md#native-windows-fat16-follow-up-at-8091469-2026-11-22).

The Windows
[retained-window variant](rw02-windows-window.md) held the same DX12 device
across an ordinary close and passed the native idle and memory limits on
both architectures in earlier trials. Its Mailbox variant met all eleven
WPF-derived limits on ARM64 four times. Windows x64 met eight, nine, seven
and eight. At `8091469` the x64 scan reopen took 119.95 ms at p95
against 21.987 ms. The dispatch trace located two successful presentations
inside each of 439 independently confirmed hidden-window intervals on x64.
The [native follow-up](rw02-windows-window.md#native-retained-window-results-at-0a2b5ca) qualified the revised retained policy on both Windows targets. Its integration with the actual Shell icon and ordinary activation has separate checks.

At `0a2b5ca` all four hosted C# references matched the 29 baseline files
and 215 semantic assertions. Linux passed 37 Rust workspace tests per
architecture and Windows passed 34, including 19 and 16 filesystem checks
respectively. The ordinary scalar comparison passed 5,844 cases per host.
The managed comparison rejected the hosted runtime patch on all four
targets. Both Windows SMB steps consequently skipped. Each Windows target
still completed its independent eight recovery cases, 208 C# assertions
and FAT16 readback. The corrected two-process runtime selection passed on
Fedora x64. [Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45077818246)
· [C# reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45077818262)
· [Runtime qualification](rw02-legacy.md#managed-globalization-invariant-casing-in-net-10012).

At `93ecc35` the four native jobs passed all fourteen steps with the pinned
10.0.12 scalar oracle. Each architecture passed 5,844 requests in each of
the two casing modes. Both Windows hosts also passed their encrypted SMB
and eight recovery cases. The independent replay checked the published
digests of all ten native archives, the original source and both complete
mapping tables. The separate C# reference run used 10.0.15 and again
matched 29 fixture files and 215 assertions per target. Its TRX results
show 566 passed tests on each Ubuntu host and 557 passed with nine
platform-specific skips on each Windows host. [Native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45083264215)
· [C# reference jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45083264125).

## Native evidence matrix

These are observations from individual revisions. Runtime results in
the ARM64 rows document optional coverage. The [ARM64 package build record](#experimental-arm64-builds)
tracks the two experimental release requirements separately.

At `e2f161b` all fourteen recorded foundation steps passed on every target.
The native workspace ran 34 tests per Windows host and 38 per Ubuntu host.
Separate replay of the downloaded worker-backup archives matched all sixteen
C# restarts to the databases returned by Rust after download, upload, deletion
and interrupted timestamp repair. Each archive included 161 first-party
sources. The four-host exchange index has SHA-256
`ef9ac7d6257c70e0e74bab2bedc4fcf480488c5979c9017ae3661a7cdef68fff`.
[Foundation and backup archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45565563616) ·
[Worker restart contract](rw01-storage-contract.md#four-worker-restarts-on-each-native-target).

At `13e4af8` all four native runners passed the filesystem watch and
rescan checks and restarted the shipping worker from Rust backups after
download, upload, deletion and interrupted timestamp repair. Both Windows
hosts also passed the loopback SMB and FAT recovery checks. All 20 checks
on the draft PR passed for this revision. The separate desktop assessment
covers GUI and platform behavior. [Native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45476186668) · [Desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45476186847).

At `21e794f` both Ubuntu desktop jobs passed. Both Windows jobs finished
with outstanding requirements. A foreground keyboard launch restored the
existing GUI and its keyboard focus on both Windows hosts. ARM64 met all
eleven WPF limits in both retained Mailbox profiles. The default x64 profile
met nine, exceeding idle close and scan reopen. The x64 reader announced
all seven expected cues. ARM64 timed out at the German filename editor.
Both contrast supervisors stopped before the first palette change. The
hosted desktops each supplied one 96-DPI console output. The [local x64 trial](rw02-windows-display.md#local-windows-server-2025-x64-display-trial) followed on November 27.
[Windows keyboard](rw02-instance.md#retained-windows-on-the-original-desktop-at-21e794f)
· [Rendering timings](rw02-windows-window.md#native-results-at-21e794f)
· [Ubuntu desktops](rw02-native-gui.md#ubuntu-native-results-at-21e794f)
· [Windows display requirements](rw02-windows-display.md#required-observations-on-a-disposable-native-desktop).

At `e796d30` the Ubuntu desktops each met all eleven X11 limits and
completed all three portal service comparisons. The Windows desktop jobs
failed. On both hosts the new keyboard-launch trial stopped before its
secondary process started and WinRT stopped before showing a notification.
The separate four-target feasibility jobs passed.
[Ubuntu comparisons](rw02-native-gui.md#ubuntu-native-results-at-e796d30) ·
[Desktop jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45271221266).

On November 23, one offline Ubuntu x64 guest passed the installed
Documents package upgrade and downgrade with the same ordinary Flatpak
user. The original package refused the lock, the backport enforced it in
both directions, and restoring the original package restored its refusal.
The user selected feasibility only. Distribution and the four installed
Rust candidate packages remain open.
[Installed portal evidence](rw02-portal-noble.md#installed-patch-and-rollback-on-the-same-native-guest).

At `6084b23` both Ubuntu desktops and the retained Windows ARM64 Mailbox
GUI met all eleven resource limits. Both x64 Mailbox depths met eight.
The two Windows display observers recorded one 96-DPI console monitor
each. Mixed DPI and RDP remain open. Both WinRT history trials verified
their installed shortcut and cleanup. Each sender stopped before showing
a notification. [Windows timing](rw02-windows-window.md#native-results-at-6084b23)
· [Display and session](rw02-windows-display.md#both-retained-windows-display-inventories-at-6084b23)
· [Notification history](rw02-windows-services.md#native-winrt-senders-at-6084b23).

At `1904be7` both Windows targets passed all three mixed-direction edits
in the ordinary window and after reopening the retained window. All four
glyph images matched. The default retained x64 GUI passed nine of eleven
limits. Its scan close and reopen exceeded the same-host WPF limits. ARM64
passed eleven of eleven at both Mailbox frame depths. RI-AC06 remains open.
[Native timing](rw02-windows-window.md#native-results-at-1904be7) · [Original text and glyph evidence](rw02-windows-text.md#captured-ordinary-and-reopened-filenames-at-1904be7).

At `1904be7` all four native targets passed four shipping-worker restarts
from Rust-produced SQLite backups. Detached replay matched the 16 reports,
including the peer's retained upload and trash, the pending repair journal
and the completed repair after restart. The installed Rust sync engine's own
rollback still requires RW-07. [Original archives and counts](rw01-storage-contract.md#four-worker-restarts-on-each-native-target).

At `653f255`, all four targets passed the shipping reference suite and both
cross-language backup exchanges. In each upload case the separate peer
retained the eight original bytes and asset ID. Each restarted C# worker
reconciled the same album from Rust's backup and made zero further transfers.
All eight readbacks reproduced the reporting process's exact original bytes.
At `e558b42` the C# references also preserved an actual timestamp change
and a peer deletion across database restores on all four targets. The same
revision passed the separate four-target feasibility run. Its eight upload
and download reports reproduced byte-for-byte, including the returned
databases and transfer counts. The four archives retained 156 first-party
sources each. The installed Rust candidate's own sync and rollback
remain open. [Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45220170042).
[Hosted reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45216595572) · [Upload and download](rw01-storage-contract.md#peer-content-after-a-synthetic-upload) · [Repair and deletion](rw01-storage-contract.md#external-state-after-deletion-and-timestamp-repair).

| Environment | Baseline oracle | Rust runtime/security | GUI/accessibility | Install/upgrade/rollback |
| --- | --- | --- | --- | --- |
| Windows x64 | Core and worker reference passed (562 passed, nine Linux-only skips) | [35 local workspace tests](../../tools/rust-qa/windows-local/README.md#workspace-execution-on-server-2025-at-30e2a9c), 16 local filesystem checks, 14 watch scenarios, five traces and 5,844 scalar comparisons per casing mode. Encrypted SMB 3.1.1 passed at `6af7100`. NTFS alias gate, eight recoveries and 208 C# assertions passed. | DX12 recovery, Startup, NVDA, Unicode editing, masking, clipboard and Japanese IME passed. At `4e3dbc4` both retained Mailbox profiles met all eleven WPF limits, both ordinary and keyboard launches restored focus, and the native WinRT history trial passed. At `989bb33` each Mailbox profile met nine limits, and none of the 256 sampled Explorer points showed the registered tray icon’s marker. On Server 2022, Explorer opened the hidden-start GUI at `3c4d62c` and reopened the window after close at `29ce1c0`. Each passed when tested first. [Server 2025 Explorer](rw02-windows-services.md#both-explorer-starts-on-windows-server-2025) passed both starts on one local desktop. The [local Server 2025 test](rw02-windows-display.md#local-windows-server-2025-x64-display-trial) passed RDP and mixed DPI on the archived CPU renderer. The [named-scheme contrast trial](rw02-appearance.md#reversible-windows-server-2025-x64-contrast-on-a-named-scheme) passed. On the [local x64 console](rw02-windows-services.md#visible-winrt-banner-on-the-local-windows-server-2025-x64-console), both WinRT labels were visible 133 ms after the ordinary send. | Original 3.0.4 MSI passed native install, repair and removal with 439 files verified. [Candidate MSI](candidate-artifacts.md) built. Local x64 installation, upgrade and rollback remain open. |
| Windows ARM64 (experimental) | Core and worker reference passed (562 passed, nine Linux-only skips) | 34 workspace tests, 16 local filesystem checks, 14 watch scenarios, five traces and 5,844 scalar comparisons per casing mode. Encrypted SMB 3.1.1 passed at `6af7100`. NTFS alias gate, eight recoveries and 208 C# assertions passed. | DX12 recovery, Startup, NVDA, Unicode editing, masking, clipboard and Japanese IME passed. At `4e3dbc4` and `989bb33` both retained Mailbox profiles met all eleven WPF limits and WinRT history passed. A keyboard launch restored focus. The ordinary WPF and retained Rust windows reopened in the background. At `989bb33` Explorer declined icon registration. Visible notifications, contrast, mixed DPI and RDP remain open. | Original 3.0.4 MSI passed native install, repair and removal with 438 files verified. [Experimental MSI](candidate-artifacts.md) built. Runtime checks are optional. |
| Linux x64 | Core and worker reference passed (571 passed) | 38 workspace tests at `e2f161b`, 19 filesystem checks, 15 watch scenarios, five policy traces and 5,844 scalar comparisons per casing mode. Real grants, distro lock refusal and private upstream repair. Eight native storage fault cases. | X11/Wayland lifecycle, native Orca speech and masks, IME, clipboard, monitor changes and installed Flatpak grants. X11 passed all eleven resource limits. The [Plasma menu](rw02-plasma.md#native-ubuntu-tray-menu-and-worker-restart-at-9487dbe) passed Open, Restart and Quit. The installed Flatpak proxy passed watcher replacement, Open and Quit. Live appearance changes passed separately. | Original 3.0.4 Flatpak installed, repaired and removed on Fedora and Ubuntu. [Candidate Flatpak](candidate-artifacts.md) passed reimport and hosted GNOME with an explicit grant. Native upgrade and rollback after sync remain open. |
| Linux ARM64 (experimental) | Core and worker reference passed (571 passed) | 38 workspace tests at `e2f161b`, 19 filesystem checks, 15 watch scenarios, five traces and 5,844 scalar comparisons per casing mode. Six journal records, eight storage fault recoveries and the combined offline relink. | X11/Wayland lifecycle, native Orca speech and masks, Mozc, integrated text/glyphs, monitor changes and installed Flatpak grants. X11 met all eleven resource limits at `1b95ba0`. At `9487dbe` the [Plasma panel](rw02-plasma.md#native-ubuntu-tray-menu-and-worker-restart-at-9487dbe) passed double activation, watcher reload, Open, Restart and Quit. | Original 3.0.4 Flatpak installed, repaired and removed on Ubuntu. [Experimental Flatpak](candidate-artifacts.md) built and passed reimport. Runtime checks are optional. |

At `6af7100` all four feasibility jobs passed and both Ubuntu desktops met
all eleven limits during independent readback. The original Windows x64
desktop accepted both ordinary launchers and gave the retained HWND keyboard
focus. On ARM64 both ordinary launchers recovered the visible window. The
foreground and keyboard checks failed on that desktop. Private restart and
cleanup passed on both hosts. The elevated cross-session writer check passed.
The standard-user trial requires two eligible sessions.
[Four feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662890) · [Native desktop observations](rw02-native-gui.md#native-follow-up-at-6af7100).

Independent read-only SQL replay at the same revision verified the four
native storage jobs, 32 database files and 296 rows. The 160 shipping
C# assertions, eight committed-WAL backups, eight untouched version-99
controls and 120 stored-key lookups passed. Each OS's two architectures
produced byte-identical files for all eight database comparisons. The
four-host readback SHA-256 at `6af7100` is `40c83d49c55b62d1c2068546c62a8ce5a3a6be1a1590d40175663b3f9e10e68e`.
At `8566f81`, independent replay of all 32 databases again verified the
296 rows, eight online WAL backups and 160 C# assertions. The four-host
readback SHA-256 is `1e5fa911c03d013b6ddb035da86ddfbcc8f48eb520668415c6d6404248b11683`.
[Originals at 8566f81](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45159516037).
[Native storage archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662858) · [Storage checks and schema](rw02-legacy.md#native-desktop-storage-at-93ecc35).

At `93ecc35`, both Ubuntu targets repeated all eleven X11 budgets and the
sixteen transport scenarios. All four native targets passed direct SQL
readback of both WAL backups, 30 stored-key lookups and ten controls per
host. All four native input ZIPs, notice ZIPs and SPDX documents reproduced
byte-for-byte from the archived build evidence. Both Ubuntu jobs repeated
the resource and desktop checks at `1e58541`. All four native feasibility
archives at that revision recorded 5,844 checks against each of the two
casing profiles. The two Windows hosts again observed an encrypted SMB 3.1.1
connection on the synthetic share.
[Ubuntu native results](rw02-native-gui.md#native-follow-up-at-1e58541)
· [Native filesystem and compatibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45124494628)
· [Notice and SPDX receipts](rw02-combined-notices.md#native-notices-at-93ecc35)
· [Four-host SQL matrix](rw02-legacy.md#native-desktop-storage-at-93ecc35).

The [two native launcher archives at `0a2b5ca`](rw02-instance.md#native-desktop-selection-and-ordinary-reopening-at-0a2b5ca)
identify the private window's actual desktop and the worker retained during
ordinary reopening. The [four archives at `8091469`](rw02-native-gui.md#native-follow-up-at-8091469)
and [previous four archives](rw02-native-gui.md#native-follow-up-at-7517e3b)
bind each hosted result to its revision. The [Plasma panel](rw02-plasma.md),
[system appearance](rw02-appearance.md), [native storage faults](rw02-storage-faults.md)
and [four combined offline builds](rw02-combined-profile.md) have separate
source and runtime evidence. Both Ubuntu hosts completed the private Noble
backport, eight WAL recovery cases and offline combined relinks. Both Windows
targets passed the combined build, Clippy and native smoke. Each hosted
console offered one 96-DPI output. Both private Shell hosts refused their
initial icon registration. Their FAT volumes reached zero free bytes and the
storage worker rejected the supervisor's line ending before recovery. Both
Windows targets then restored the database in both path comparison modes at
`7517e3b` and detached their full private volumes. Both Windows hosts also
passed the [IME with profile cleanup](rw02-windows-ime.md). At `1e58541` Windows x64 again exceeded three window-response limits. Windows tray
activation, mixed-DPI/RDP, installed migration and ordinary-user writer
exclusion still need native evidence. [Native launcher and Shell observations](rw02-instance.md#native-windows-launcher-at-1e58541).

The [four verified archives at `8a8adaa`](rw02-native-gui.md#native-follow-up-at-8a8adaa) record both Ubuntu jobs passing. Each Windows host met six of nine measured idle/startup budgets. Visible memory and idle close/reopen exceeded their limits on both. The new [paired workload](rw02-windows-performance.md) adds real Windows scan observations.

At `72fff40`, both Ubuntu hosts again met all eleven X11 limits, and both
Windows hosts passed the private-desktop keyboard and native Event Log checks.
Windows x64 also passed ordinary mixed-direction editing. Separate Ubuntu
and Fedora x64 observations verified actual Orca speech and synthetic
password masking under X11 and Wayland. [Hosted follow-up](rw02-native-gui.md#native-follow-up-at-72fff40)
and [Orca audio receipts](rw02-ubuntu-reader.md).

All four also passed two live WAL backups, 40 production C# readback assertions,
15 native loopback transport cases and six old/new activation and file-lock
observations per host. Windows ARM64 repeated all 15 transport cases after a
confirmed link against the reconstructed import library.
[Four-host archives](rw02-native-gui.md#four-native-assessment-archives),
[native activation](rw02-instance.md#native-results-on-all-four-targets)
and [ARM64 reconstruction](rw02-windows-imports.md).

Both Windows targets passed all 13 filesystem cases over a verified, encrypted
SMB 3.1.1 loopback share. On Fedora x64 the distribution's document portal
returned `ENOSYS` for the required upload lock. The private upstream backport
enforced it across the actual grant and backing views. [SMB results](rw02-filesystem.md#four-native-hosts)
and [portal and tray results](rw02-linux-services.md).

Ubuntu Noble's published portal and its pristine rebuild also refused the
cooperating lock on a native x64 Noble userspace and Fedora kernel. The
private source backport passed all 42 lock operations with both the ordinary
C# and Rust readers. Subsequent tests on native Ubuntu x64 and ARM64
confirmed the original refusal and the backport's lock enforcement. On
x64 the complete package also passed installation and rollback with the
installed Flatpak. Ubuntu package distribution remains open.
[Noble controls and installed results](rw02-portal-noble.md).

Three native Intel-to-software Wayland recoveries preserved editing and
worker progress. The measured visible and hidden idle intervals recorded
zero application buffer commits. [Fedora x64 results](rw02-wayland-recovery.md).

On Fedora x64 an installed test Flatpak selected a real Documents grant
through a parented GTK chooser under both X11 and Wayland. A fresh process
received `ENOENT` after revocation. Private GNOME Shell displayed and withdrew
the notification. The Background portal created and removed the app's autostart
file, then refused a new request after explicit denial.
[Installed Flatpak and GNOME evidence](rw02-portal-dialog.md).

Fedora x64 exercised native Orca speech output and three protected keystrokes
on X11 and Wayland. X11 also produced an actual Anthy composition and Japanese
commit in the Rust filename field. [IME and screen-reader observations](rw02-native-gui.md#native-composition-and-screen-reader-output).

Fedora x64 matched the shipping log file payloads and journal stream for
all six levels. A separate native journal also recovered each priority and
message. The Windows Event Log steps passed natively on x64 and ARM64 at `72fff40`. A private Ubuntu 24.04 journal also passed locally after receiving a read-only view of the test process’s cgroup.
[Platform log observation and scope](rw02-platform-logs.md).

GNOME Wayland on Fedora x64 committed the same Japanese character from Anthy
with Mesa Mailbox. The same window presented 640 × 400, 1280 × 800 and 800 × 500
buffers as its monitor changed. The integrated GUI now selects the observed
surface mode itself for this Mesa software backend. Both Fedora Anthy and
the signed Ubuntu Mozc engine committed `あ` on the Fedora compositor with
the ordinary application settings. [Native protocol, field and buffer observations](rw02-wayland-input.md). Both native Ubuntu hosts then passed the separate Mozc field and monitor-transition checks, plus installed Flatpak grant and revocation on X11 and Wayland. [Hosted results at `8a8adaa`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44941845642).

The released egui 0.37 text editor deleted the wrong visible Arabic character
in two mixed-direction cases. A narrowly scoped upstream correction passed
the same pointer, keyboard and GPU readback tests on Linux x64, including
numbers inside a right-to-left run. The integrated Linux x64 GUI also passed
the tests in its ordinary filename field. Ubuntu x64 and ARM64 subsequently
passed the same checks at `8b071ab`. Windows DX12 rendered the first control
on both hosts. Complete editing evidence on both Windows targets remains
open. [Comparative font tests](rw02-font-coverage.md) and
[integrated source and field observations](rw02-gui-dependencies.md).

The isolated Fedora graphics variant passed 14 cases across X11 and Wayland.
It recovered from a process-local Vulkan device loss and a controlled Intel
to CPU transition while retaining the worker, edited value and focused field.
[Real adapters, driver events and frame evidence](rw02-graphics.md).

The [YAML probe](rw02-yaml.md) passed on all four native targets at
`11e4e6f`. Each produced 183 Rust assertions and 116 production C# readback
assertions across 38 paired cases and the same offline source tar.

Hosted runners can supply native process evidence but are not assumed to provide
interactive screen-reader, GPU, multi-session, UNC or portal/FUSE acceptance.
Record capabilities actually exercised and unsupported checks explicitly.

## RW-01 local execution record (2026-11-14)

Reference application source remains exactly `19dcbaf`; oracle/test additions were
reviewed over selection checkpoint `8d51734`. Platform: native Fedora 45 x86_64,
.NET SDK 10.0.401, runtime 10.0.12. No production application startup or profile access.

| Check | Actual result | Evidence / limit |
| --- | --- | --- |
| Existing Core suite | 503 passed, zero failed/skipped | `artifacts/rust/baseline-results/core-baseline.trx` |
| Existing Linux GUI/protocol suite | 60 passed, zero failed/skipped | `artifacts/rust/baseline-results/linux-reference.trx`; isolated headless views/D-Bus, not real desktop acceptance |
| New behavior corpus | 63 passed, zero failed/skipped | `artifacts/rust/behavior/results/rw01-behavior-linux-x64.trx` |
| New window corpus | Five passed, zero failed/skipped | `artifacts/rust/baseline-results/rw01-lifecycle.trx` |
| Storage/config export and independent verify | 29 files, 215 assertions, all source/payload hashes match | Checked-in Linux manifest; native Windows output pending |
| Architecture negative control | ARM64 requirement on x64 refused before generation | No emulated native-pass claim |
| Reduced Avalonia provenance | Passed | Exact rebuilt package/assembly hashes against Linux test restore |
| Workflow security | Seven passed, four PowerShell-only skipped | Existing and new publication-isolation regressions; native Windows run pending |
| Independent test/workflow review | No open blocking finding | Read-only source/hash audit; actual Rust security review remains open |

Existing obsolete D-Bus/Bitmap API warnings and an unavailable NuGet advisory
fetch during oracle restore are recorded; no dependency update is inferred.
