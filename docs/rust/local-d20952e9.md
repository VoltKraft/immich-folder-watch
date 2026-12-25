# Private package checks at d20952e9

Exclude this revision. The Windows worker failed three times to reopen the
active profile after [power loss following a checkpoint](#windows-power-loss).
The following build and test results remain historical.

The [product revision](https://github.com/VoltKraft/immich-folder-watch/commit/d20952e97b6760df008c3c2ed99d5b7e6c6dc17d)
addresses the [replaced subfolder](local-2017a1af.md#a-replaced-subfolder)
and [imported account history](local-2017a1af.md#imported-account-history)
failures. The following evidence belongs to this revision unless the
text names a separate observer or historical control.

The local notebook holds the private builds. The [operator and recipient
requirements](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
remain open. Keep hosted package uploads disabled in the public repository.

## Source reconstruction

The anonymous checkout and full checkout with 2,783 first-parent
commits agreed on tree `7f4b6ca22fea0c519d9d7cdebb8d17be3124cc9c`.
The Rust tree is `a7f4f9c1b759dc7743631f813cc04693905afca7`.
The plan used 486 downloads. The Windows staging check compared
1,053 retained inputs. The first attempt preceded completion of the
originals archive. The repeat verified the finished archive before
assembling the build inputs.

| Private input | SHA-256 |
| --- | --- |
| Git pack | `c0f168ef8f9c65c8f3e3d11549eb265b00a42811f09f9d35f049a223b923605e` |
| Full-history Git bundle | `783e33e00898d3fd2b5645223d9b3dcf302b708d07347c0c6932d1652e8ae123` |
| Original source archive | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker inputs | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined profile result | `ec66f552c70d6b90aa601e81ba48c2817348f83ef84ec3cad9595b2503d93cc1` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273533137),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273523606),
[Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273523837)
and [Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273523687)
passed. The Cloud setup check and all 27 local steps passed. The
824 Rust tests comprise 335 library, 264 application, 134 desktop,
78 filesystem, nine Job Notebook and four separate TLS cases.
The filesystem group ran under a separate offline account and
included all 32 handle tests. The 36 Python tests, six loopback
comparisons and 320,000-row reconstruction also passed. The
verification record has SHA-256
`d5308cf00c6fdcccc4286aa8d7e22f703452a2172141a1d50df394fe10d27c2a`.

[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51273533258)
verified all 253 source files per platform and completed 40 queries
on each. The two [Linux Digest findings](acceptance.md#linux-digest-proxy-findings)
still fail the gate. Windows reported zero findings. The Linux SARIF
digest is `47bc85bafbfe9c2d41a251d6ebc7ef81d49005cd7b2dbee440539a0701a78d89`.
The Windows digest is `df51160bd5983b874a198bca760e6678606a70c12e7e0a627d99f783245c6665`.

The observer revision `7c8b67f8` also passed
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51279028138)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51279015351).
The [second analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51279028018)
matched both artifact digests, the Rust tree, all 253 source hashes
per platform and both SARIF digests. Each platform ran 40 queries.
Linux still reported the two findings at lines 28 and 29 of
`digest_proxy.rs`. Windows reported none.

At observer revision `5e27b7be`,
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51285593272)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51285582315)
passed. The [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51285593366)
matched their artifact digests, SARIF hashes and 253 source hashes
per platform. Both platforms completed 40 queries. The same two Linux
findings remain open.

The documentation updates at `a8ac62ea` and `3b986a80` passed
[CI on the first update](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51299139587)
and [CI on the second](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51341019416).
The [first analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51299139283)
and [second analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51341019495)
each matched the two downloaded archives, SARIF digests and 253 source
hashes per platform. All 40 queries completed on each platform.
The same Linux findings failed both runs. Windows reported none.

The [installer record at 5bef2892](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51378017117)
passed CI. The [coverage replay](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51378017178)
matched both archives, SARIF reports and all 253 source hashes per
platform. Both analyzers finished 40 queries. The Linux proxy findings
still failed the gate.

The service observer at `10c4cb5d` passed
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51412865932)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51412852600).
The [analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51412865958)
matched both artifacts and 253 source hashes per platform. All 40 queries
ran on each platform. The two Linux findings remain open. Windows reported none.

The diagnostic observer at `75af63a3` passed
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51436289913)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51436279175).
Both [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51436289788)
matched their artifact and SARIF digests. The replay matched 253 source
hashes and 40 queries per platform. The same two Linux findings failed
the gate. Windows reported none.

## Linux x64 package

The first archive and Flatpak matched the extracted pair and OSTree
commit `8c3b08b7080b9fec6ae2f06c61b4277799df0495775caeb114e4c148e8d7f2c6`.
The packaged worker passed the [eight imported layouts and account states](../../tools/rust-qa/prototype/README.md#older-databases-before-the-first-watcher),
the [subfolder replacement](../../tools/rust-qa/prototype/README.md#a-different-subfolder-during-an-upload),
eight mount cases and 15 Save comparisons. It uploaded the replacement
after a new inventory in the same watcher and sent nothing on restart.
All projected and stored clocks matched across accounts.

| Private result | SHA-256 |
| --- | --- |
| Portable archive | `89f9e5b3a6cf82946f92437714905a40ad74a822b48c8b27e45b4e026eed1023` |
| Flatpak | `3228817dd30548796f8501ea25a132f435896e251a35c4f93232390fc08fdadb` |
| Flatpak build record | `5942339a694ebc90b5c6e230133ff76c721d582259fc36e87d7d8eccb205d4d8` |
| Desktop | `bfec8351732aa5f2dd48eda2f9cd457a6eebdecd8a0a49aa6210149d3f5778e4` |
| Worker | `d0f1604ec388baf59e4c98d149625acf370352b487bddf705bb3b549bcb711df` |
| Job Notebook | `4bb502fedffbe9bbf619aa6d7233a5bf2c73c4a4ed330f58f8cc5b25e25e4831` |
| Import comparison | `2fb1aa32eb637bf677f95e8d6bc14bb39bcc27069822fc1db43d7590fb6d7033` |
| Subfolder comparison | `6bf5d6a4a82bb6da35e3dc9020c2f605a5d586c85eece5e6546c858d13199749` |
| Mount comparison | `ca5537c36f94cfc0bf8f7a26956443c6ca18c1acb6dad1c839e238950160a5d9` |
| Save comparison | `cf6aa27823b77894a58a36bbd11ab6ecc8ac2e2961d3a8141802c24a486278d4` |

### Disconnected Linux x64 reconstruction

The offline repeat matched 12 outputs and 15 review files. A separate
byte comparison confirmed the portable directory, Flatpak bundle,
build record and worker inputs. The Ubuntu 24.04.5 relink check used
`ifw_local_relink` in the desktop and Job Notebook. The modified
programs were not executed. Both comparisons ran on the local notebook.

| Private result | SHA-256 |
| --- | --- |
| Offline comparison | `77f9fcd3e31b07ff50ec1e904ebf74032e11406c734b5979716aaf8370fbfb89` |
| Relink comparison | `c3e8f8ceeb6db49b80760b1567df6367c21165f6d0f274c3939cfd82cd2138d1` |
| Import library comparison | `538ae4d5318c776819c37ca22b94dbbb8d876a5ee8799c296f3c3a37dc960068` |

### Worker recovery and older databases

The Linux x64 package passed 80 worker cases, 24 recovery trials,
12 mapping cases and eight additional controls. The separate test
account could register native watches. The largest active history
had 320,000 rows in 259,747,840 bytes. The large upload trial initially
reported 100,001 pending files. The comparison checked the worker
digest and 1,025 staged files. A separate set of 63 schema profiles
included 42 expected refusals. The reader rechecked 139 database
snapshots. In ten cases only SQLite shared memory changed.

The first historical run stopped during the return to an older worker
when its shell terminated. The complete repeat ran in a new directory.
It passed 99 worker trials, 16 GNOME trials and 24 historical controls.
The GNOME trials covered eight confirmations, four refusals and four
saves. A separate readback checked all 126 evidence files.

| Private result | SHA-256 |
| --- | --- |
| Worker cases | `e47ffdba465df51550b522f950ebe136160395b158d1df154d65f8cbce83d44b` |
| Aggregate manifest | `b83e4d35bfe2762cb1d9d11694f93d88b5845fbcf66fca49ac0ff9855e13f39b` |
| Recovery manifest | `971fc3109edff3d1cc558097a57959283066a4098496b9f28ee0c85f3b828f5a` |
| Mapping manifest | `6983c06f052280fbbc55f74b81f4d51cdd22bcd7e4e7426927fbcbe4d16994f4` |
| Schema comparison | `dd49d6bf4b8869f0d689531f9f45dc9f5ae78fa81e5e8206bfc8a3374547a265` |
| Historical comparison | `ee546dc924fe3977c41b0ffed204d33a0dc8ba828ac6d4febccf79375c5ecef2` |
| Historical manifest | `e980347ab37cd07277ab18b9d8e717f692ea67a4af4c5d2864afdadc0c3b8886` |

### Overlapping upload batches

The [batch comparison](../../tools/rust-qa/prototype/upload_batch_overlap.py)
used an isolated account after the host refused a watch with errno 28.
Rust passed all twelve cases with two watches each. Eighteen originals
produced 18 uploads, 18 mappings and 18 album assignments. All six
two-file batches appeared in a single report each. The first request
arrived after 16.026 to 16.069 seconds for one photo and 1.030 to
1.040 seconds for two. Restart preserved the rows and times with
no repeat uploads or assignments. The independent verification digest
is `d0ce8f4e8254328bb548142ea4a81c98af7b121602ba8a3d8b847df56a8a74e1`.

The strict paired run failed in signed .NET 3.0.4. With the named
`uploadAll` subfolder first, it sent `first.jpg` twice at 16.056 and
16.108 seconds and stored one row. The reference ran in invariant mode
because the isolated image lacked ICU. The signed tree comparison
covered 265 package files and the SDK comparison covered 612 files.
The test stopped before a paired report. The failure record digest is
`ea00a7481a24d1244300ae478bbc4183a9e4b750dd0749d938baa0156f3a0d3e`.

### Independent migration and upload review

The migration reviewer compared the [pre-save checks](../../rust/apps/immich-folder-watch/src/worker/editor.rs),
[account history reader](../../rust/crates/ifw-persistence/src/account_history.rs)
and [legacy store](../../src/ImmichFolderWatch.Core/Services/SqliteSyncStateStore.cs).
Only a missing status table invokes the fallback to the account's
latest successful transfer without tombstones. An existing table
without an entry for that account yields no timestamp. An explicit
Save normalizes the known YAML fields. The backup retains unknown
properties that the rewritten file can omit.

The reviewer found no new discrepancy in 63 schema observations,
20 interruption cases with two restarts each, 16 GNOME trials and
four writable return cases. Three comparisons of 320,000 historical
rows agreed. The next insert received row ID 320001. The signed
adapter exercises .NET libraries. Complete watcher handover, native
Windows trials and power-loss evidence remain separate.

The upload reviewer confirmed the [metadata comparison](../../README.md)
after a successful upload. An edit with the same byte length and
restored modification time stayed local. During a pending upload
or with an advanced timestamp the worker transferred the edit.
The [removal conditions](rw01-security-contract.md) require more
than matching metadata. The private control digest is
`fc9a61a942bfe1fede75cae4391de2e5a00d8d2e162f7ab0adc58abf0f215988`.
The strict batch comparison used only one named album.

The separate [two-album trial](local-44fb4fa4.md#two-distinct-named-albums)
with this worker reproduced the earlier request sequences in both
source orders. Across eight cases and 24 phases the two engines
uploaded eight originals and sent 52 album requests. Both memberships
survived. The 44 updates to existing rows changed the album label and
row time while preserving the original, row ID, asset ID and account
clock. This is a shared limitation of two named `uploadNew` sources
without removal. The private comparison digest is
`c9efcfe8a984a26023c6438deddb6356253f76c38ebd0b071fec3662aa4d6dfd`.

### Signed Flatpak handover

The direct handover from the signed .NET installation passed with
three uploads. The installed update passed with four. The host helper
used a detached private copy with the exact successor bundle, commit
and executable hashes. Its 79 tests and 62 observer tests passed.
The separate portal trial saw one refusal and two grants. All eight
portal observer tests passed.

| Private result | SHA-256 |
| --- | --- |
| Direct receipt | `6d5aab6c37da9a3a724b4f8714aa953e670b8c90ba43ab53d09c2e970c350274` |
| Installed update receipt | `b75a5b4ca443660a340e43083286f6034b76cc4bbcf7665631505394686ee56d` |
| Host helper | `f5adf3b8cdea09ae00b333d0ce4c9f21298237d119f98b58a14fff86e6ed5884` |
| Retired portal result | `a59c098dbff2ccff5bd56017fda05d8364d4033c90440d46d972532d1129bbe7` |

The [ordinary update recovery](../../tools/rust-qa/prototype/flatpak/ordinary_profile_update.py)
trial checked a separate imported profile. The unconfirmed successor
refused a scan. Starting the helper after the update also failed
as expected. A signed rollback to `e2845a6c` preserved both mappings
without another upload. The guarded update to `d20952e9` checked the
replacement marker and retained the profile and database identities.
The return to .NET 3.0.4 carried three mappings. The trial recorded
four distinct uploads, six .NET exits and seven origin refusals.

The private verifier checked the ordinary recovery record separately
from the interrupted helper and rejected six altered reports.
The original result has SHA-256
`50de30176fddaaf497cd6f8573697e69d6c1dcee174e6337c2cb8a42d29b92d9`.
The verification record has SHA-256
`9ea6c35daa6d569a6db96a0640598e1414a511f7f70b0d2f5d5508e09f131b64`.

### Installed Flatpak rollback

The [installed update](../../tools/rust-qa/prototype/flatpak/gnome_trial.py)
used `20c5c34d` only as the earlier Rust package in a disposable profile.
The ten sessions included two rollbacks to that control and two returns
to `d20952e9`. The second cycle followed a folder grant repair and
deletion. The server recorded four uploads and one download. Two
additional reads returned the same 378 bytes from the trashed original.
Changing the installed version did not undo the deletion on the server.

The profile kept the same database inode through repair and both
package changes. Five mappings including the tombstone remained,
with four active server assets. Uninstall retained the profile.
The [menu guest](#gnome-menu) separately exercised Flatpak repair.

| Private result | SHA-256 |
| --- | --- |
| Update inputs | `731ccb0e78442653b1784d72f4ee3dc364c97f904fbfe461c671d05080ec4cff` |
| Ten sessions | `6bc9dc581279a2bebb491cdd609e0e3e952ec4bf758a394f2ca60bcde7b92453` |

### GNOME desktop

The independent reader verified 119 reports, 21 status files and four
preflights. The manifest includes the original desktop run, the paired
Job Notebook trial, nine graphics trials, the installed update with
rollback and the portable updates. The separate Immich comparison
verified all 257 original downloads and 256 active album members
after one removal. The private evidence also retains two exceptions.

The first Documents mount trial passed the initial and disconnected
checks. It timed out after 35 seconds waiting for Overview to show the
restored folder. The same check passed in three fresh directories with
the original time limit. Each recorded two uploads, zero repeated
transfers and a final detach. The manifest uses the first complete
repeat and retains the original timeout separately. Its cause is
unresolved. The native mount and the stock provider's lock refusal
with errno 38 passed separately.

| Private result | SHA-256 |
| --- | --- |
| GNOME manifest | `67c1f7a714ce5352ee6377db6fdc62c02847fc2b4e81ea7abc93ea3708b9b2d0` |
| Immich comparison | `29305d09da19b8c1079b9d263c3cc4f9d63bae50dc383d7bf9153d75c81039ea` |
| Documents timeout log | `f6eba2ebf146db0e468a17a0585b2908f14343b2232f6feff1e32f2e9d6704e7` |
| First complete repeat | `109137a1a5f4bd0f3fdc49c5a76fa6696e6a37fa84e20f3a63841a8ceb5df82c` |
| Second complete repeat | `fe6e1235a6bc4b79fe91de6b6d946c5bdf909d2c593c1311a5b697ed8d69c10a` |
| Third complete repeat | `a93d2ea4d50f5f195e99e0472d30ae5f615efc118e9060e1236218213b6441f0` |

### Plasma X11 panel

The installed Flatpak ran under KWin and a real Plasma panel on
a private X11 display. Three early observer runs failed while
accessing nested processes or referring to the previous bus owner.
The corrected private observer checked a module reload and two
changes of the KDED process and bus owner. The hidden client
registered again. In the background trial, two direct icon clicks
each reopened the focused window. All three complete trials selected
Open GUI, Restart and Quit from the panel. Restart retained the editor
and database while replacing the worker. Quit removed the icon
and stopped both processes. Each run recorded one synthetic upload
and one mapping. The environment had no KWin Wayland session.

| Private result | SHA-256 |
| --- | --- |
| Module reload | `b6411ec38602833529c171fa7381d5652888b2d85cd1fcc0314b8895a3de14a3` |
| New owner after visible startup | `adbf4295a556f09c246b524fb2b93fa2a8d2ec27dc98e05cda92bc760721e69d` |
| New owner after hidden startup | `a4d6c47db1cf4e2fdf2a9cde59b236221c1c85ae7f0d673db11e6eade6632978` |

### Installed Xwayland comparison

After the Windows build guest shut down, the signed 3.0.4 Avalonia
Flatpak and the Rust Flatpak ran three trials each on an isolated
Xwayland display. The installed comparison passed all eleven limits.
The portable close check completed 24 cycles. These measurements
apply to Xwayland only.

| Metric | Rust | Limit |
| --- | ---: | ---: |
| Startup (ms) | 357.096 | 1,229.541 |
| Visible CPU (% of one core) | 0.200 | 2.333 |
| Hidden CPU (% of one core) | 0.133 | 2.400 |
| Visible median RSS (MiB) | 139.926 | 252.291 |
| Hidden median RSS (MiB) | 139.930 | 253.812 |
| Visible damage rectangles per second | 0 | 0.067 |
| Hidden damage rectangles per second | 0 | 0.067 |
| Visible render passes per second | 0 | 0.067 |
| Hidden render passes per second | 0 | 0.067 |
| Close during scan, p95 (ms) | 14.831 | 17.722 |
| Show during scan, p95 (ms) | 9.170 | 20.733 |

Both evidence manifests passed a separate file check. The comparison
report has SHA-256
`4011a9f1fcb193dd0d0462e9e31fecd46d07dee9253a49a1cf7f4de3068219b2`.

### GNOME menu

The running host Shell did not show the installed icon within 20
seconds. The account could not register an export watch (errno 28).
The fresh-Shell comparison passed launch, transfer, repair, removal
and profile retention. Its SHA-256 is
`761cccaceea14762ee78d0f594444a8586c9e1d51d1c2b3d158cfef26c5331de`.
The [Fedora 45 guest](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
confirmed live menu refresh through installation, repair and removal.
The profile remained after removal. The guest observed the live Shell
without a visual click.

The menu and [automatic login](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
trials each recorded one upload and two original readbacks. A third
Fedora guest logged out during an upload. The saved mapping survived
the session change. The late arrival uploaded once in the third
session and the repeated scan sent nothing.

The separate offline Ubuntu x64 guest used 1,536 MiB. The ext4
comparison recorded two distinct mount IDs and two initial downloads.
The cold scan and restart had zero transfers or failures. The observer
recorded no remote mutations, detached the loop device and removed
the test image.

| Private result | SHA-256 |
| --- | --- |
| Live menu | `ab2908e7477452baece517bb75e5c6833b64b0ab6b681b53b4682fab2be6d12d` |
| Login | `c702c433f7d6594f771fd568aeadb0f2eb3f1bee0d0df7b4d27572f45a925bb2` |
| Logout during upload | `d1eef6c24d453a9dff21704dd0eafccf5eff6c6f0b5cb12346ef84c5a2e92315` |
| ext4 receipt | `2f750d0360a07353f3b6523d69d06c98e8ba6ccc1c3371b30b31803eb4ec473c` |

The 80 observer tests covered the private login, logout during upload,
menu, mount and performance checks. Six additional integration tests
for older packages require their original Flatpak and build record.
Neither file was available locally for those six revisions. The same
failures occurred before and after the observer update.

### Linux power loss

The [two cold-boot trials](../../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md)
used separate x64 guests. Each stopped abruptly after acknowledging the
import. The first guest stopped again after acknowledging the transfer.
The second stopped after the server accepted the original and before
the worker received a reply. Only the imported row was present before
the retry. The server received two complete bodies and created one
asset. Across six boots both trials recovered the two expected asset
IDs. Subsequent scans reported two unchanged files and no uploads.

| Private result | SHA-256 |
| --- | --- |
| Acknowledged transfer | `b2bb7569fd5b97f4de5bd289b096ac158bc703329d9e35f46d21e14bd57eac7a` |
| Lost response | `b75a66e0840119cdf9a2210fa09a6da4bf4b3fbd07c222e8711d3bc6096116d6` |
| Host replay | `8ae9495ff17401ed05f57d62335bf6022a8f20b6b953361d7ae444ac3b725443` |

## Experimental Linux ARM64 package

The ARM64 build under QEMU user mode on x64 passed. The Ubuntu
Flatpak import logged three GLib and OSTree diagnostics at lines
6320, 6322 and 6324. The separate Debian ARM64 readback with Flatpak
1.16.6 passed for commit
`da73690de66904c718b4392b3d32b41ad02854324b0da91f7a42f9829ebaee19`.
It checked 16 files, 342 Cargo packages, 456 SPDX packages, 1,934
original notices and five fonts. No ARM64 application was run.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `dbc29d723bcdb41398994f5771b53a727d0909423f86f968a1ff5f7c0f80ba4b` |
| Compiler record | `80916e8b83af61a8a096a762d18ee0c18523a6995b04c4da626bc09b63683e0b` |
| Flatpak | `955d3776d16dbe9243a3447c329cb9dd96a9e7d31d968e213498694915d4aeea` |
| Flatpak build record | `6b0bb88747bf555fa1c6b8fee81fa72f35442fdfcf9f9a48d1db9e856bb9b719` |
| Strict readback | `2bff3e928ccf5c01392c28171d5c070acb5d7c1ae72ed0688cb954f76e84e372` |
| Build log | `92b9b3263a59efbfe60326ebf7aea92468680863f36ced5832c273db583a67d1` |

## Four-target notice review

The comparison covered eight compiler roles and 15,619 compiler
files. The 1,041 program entries represent 269 open Cargo records
and 272 variants. All 193 observer tests passed. The SPDX documents
contain 1,528 packages, 1,725 relationships and 1,006 `NOASSERTION`
values. These checks do not resolve license or distribution decisions.

| Target | Cargo packages | Original notices | SPDX packages | Fonts |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 343 | 1,937 | 457 | 5 |
| Experimental Linux ARM64 | 342 | 1,934 | 456 | 5 |
| Windows x64 | 258 | 1,646 | 309 | 5 |
| Experimental Windows ARM64 | 257 | 1,642 | 306 | 5 |

On Linux x64 the link review found retained code for 140 Cargo
records and verified all twelve generated assembly files. The
additional ARM64 readback logged a D-Bus watch warning. All 16 files
matched the Debian import. On Windows all four link replays matched
the packaged programs. The comparison covered eight import libraries,
three rebuilt GNU LLVM archives and 20,551 signatures. The original
link archives supplied 11 x64 and 12 ARM64 worker archives that the
cache no longer held. Archive identity alone cannot show whether
the linker retained a specific COFF section.

| Private result | SHA-256 |
| --- | --- |
| Combined comparison | `0181421e9ae5683b573da69ec715d85257dc0ea528785a4014f6ac46e6f1a423` |
| Four inventories | `2c64ca0f1d55f1e20f246298b835b2633b4f609d11aee4d6c2de2037139a8100` |
| Digest comparison | `3258c82c3802d241563cce9947f86bbb7606cb644b52929ccc6d3ed453388ea6` |
| SPDX checks | `09cafc4ed94836deff0853c7ed26cd8baedc69b514393947ec96b2750acddcce` |

## Windows preparation

Two independent assemblies of the Job Notebook test media were
byte-identical. The ISO digest is
`cb32bea0a9080746fff86bec0c31dfa0b64860a925a47d62beb297ceab1df021`.
The Windows [NTFS control](local-44fb4fa4.md#interrupted-windows-desktop-batch)
on the older build passed after the observer correction. The
[new batch](#windows-x64-desktop-batch) completed all 22 cases.

Both x64 portable assemblies agreed. Two independent input checks
matched the [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/README.md)
to this worker and the archived test kit. The offline preflight
verified the original 486 downloads and the notice inputs. The
separate reconstruction uses a fresh home directory with only
loopback networking.

| Private file | SHA-256 |
| --- | --- |
| Portable x64 ZIP | `333ffb91e623265422d34946534995d482ff01358bcd032bce3f90df7fe72a07` |
| Portable x64 package record | `bc4b7863710a740895a25f2611f4dbd1e3b36c5830889795e4594501830c3fdf` |
| x64 source archive | `e530881cc63bd24dff6e078046202a44b037d9d3f94ce0c425f66b5d3b28a53e` |
| x64 NTFS inputs | `557346a11575b3b063f79028289c5a3c8069121a9941a13878b6a382b33b98f8` |
| Experimental ARM64 portable ZIP | `33d4dc69a5ddcb59c19a5ac929f19580b08ae69df64cfe916890e269a1ca2a6d` |

### Disconnected Windows x64 reconstruction

The second build reproduced the complete x64 ZIP byte for byte.
The [local replay](local-44fb4fa4.md#disconnected-windows-x64-reconstruction)
procedure used the current package and matching Git pack. The five
digests, eleven archive members, two link records, 1,649 notice files
and four compiler outputs matched. The comparison record has SHA-256
`071b169110a7fc0879f2c98703c4a6bc15d0f139a001f4411f206bc5be67b3a4`.
The portable reconstruction ran on Linux.

### Disconnected Windows x64 MSI reconstruction

A fresh offline Server 2025 x64 guest used 4,096 MiB and two virtual
CPUs. The host supplied the reconstructed ZIP and its four support
files together with the original local build records. The guest built
the reduced SDK again, regenerated the message resource and compiled
the process guard from source. The [native comparison](../../tools/rust-qa/prototype/msi/offline_msi_private.py)
checked both new DLLs, the installer recipe and two MSI links.

The host matched all seven serial digests. A second read compared
the MSI and its build receipt byte for byte with the original exports.
The host confirmed normal shutdown, removal of the encrypted disk
and destruction of its key. The reduced SDK stayed in the guest.
This verifies local reconstruction. The original delivery and
independent recipient checks remain open.

| Private result | SHA-256 |
| --- | --- |
| Local input ZIP | `8d25e56600c295cb5eca2bb917597b50de7a374f9901cef8536d69e6a5b75474` |
| Rebuilt MSI | `20dfc0e34a67adaf0d15e8ced6dc089cd1ae42602112edc8b1cf40796544ef6e` |
| Rebuilt receipt | `6d43ea932d2794be5b7931c4ebfdc1e6b40161fde97f68fd3d42df003470032d` |
| Guest result | `675564f078a6dc6940983c147616757f42e52a749c42957d8e9a21b012c2fbfe` |
| Host shutdown and cleanup | `cbdda1d5c10153b0e4ade9124d7555afe81734b1e4092fe933b47ca9b3445cb5` |
| Verification | `cedf53a6def6500154874469244906857c1af11c4e7567b6c63a7ba9a246e9fa` |

### Windows worker object comparison

The [header comparison](local-44fb4fa4.md#windows-worker-object-comparison)
ran under Linux x64 with Python 3.15.3. Restoring the original build
paths matched all 17 x64 and 25 ARM64 outputs. The comparison covered
13 and 21 compiled objects in the respective workers plus 12 prebuilt
x64 NASM objects. Only the positive control contained the four RBU names.

The original [SQLite check](../../tools/rust-qa/prototype/msi/worker_terms.py)
rejected the new images. All six ranges had moved beyond 65,536 bytes.
The COFF comparison recovered each range from the original object.
Every sequence occurred exactly once in the executable code. A second
comparison against the verified ranges in `44fb4fa4` found the same
bytes and displacements.

| Target | Worker SHA-256 | Displacement in bytes |
| --- | --- | ---: |
| x64 | `77e5987a6d7544d5f363c91feef3e4ad87f532c25b385213e12435e0ce1021ab` | +193856 |
| ARM64 | `7904bb65f9eceb57b424c3c801a3d5ca0ed409dfc9ea059efc2318ee6f963b8f` | +95828 |

The updated observer uses exactly one displacement for each of those
two image digests. Other images retain the original search window.
All candidates must still match each range's hash, length, spacing
and uniqueness. The updated comparison produced identical results
twice. The 118 worker, recipient and native source tests passed with
the Windows source module on the Python import path. The comparisons
leave licensing decisions open.

| Private result | SHA-256 |
| --- | --- |
| Default path | `ae83624854d784b964c7951e812f26da405c302e30034b348ec35495bc0a436d` |
| Original paths | `7d7158a371bb3f82d9127571950bc029b6a404238a5ae9a232ba8a1a8c2a2e34` |
| Independent offsets | `0fc0f0b96fe6d0fd28e5f59ffd5069671246506b1d0f746d72bb5447246cc5e5` |
| Updated observer | `1cee576fd640aa60959807cbf7cdad41627f693203d1cebe2e0d9862a9b3a07d` |
| Compiler and image comparison | `348701bde719ea229d3b46a01354d94dbc8d4d414300a04aa5ff3df34f99596f` |

### Local Windows observers

All 120 targeted observer tests passed. The two diagnostic builds
produced identical executables and compiler records. The separate
diagnostic comparison has SHA-256
`d347d411fc604864f9d7a3a1eb9b095dd8a8bf23ef9d61841f6c8bbba4a171e2`.
The 22-case preflight checked both package inputs, all observers,
the local server images and the video. The reader also reproduced
14 earlier observations and the separate NTFS comparison at
`44fb4fa4`. Its three original session scripts are accepted only
together with the matching historical revision and ZIP.

### Native Windows builds

The local offline Server 2025 x64 guest used 4,096 MiB. Layout
verification, tool installation, both MSI builds and the separate
Job Notebook comparison exited with code zero. The certificate chain
check reported `RevocationStatusUnknown` and `OfflineRevocation`.
The host matched all nine export digests to the console record and
confirmed removal of the temporary disk and destruction of its key.

The independent reader passed 48 tests and four receipt mutations.
It compared the decompressed WiX sources from classic gzip and zlib-ng
and checked both MSI files against the guest's SDK report. Each MSI
has 22 tables, 27 streams, 106 validation rows and 12 cabinet files.
The first manifest check used the ZIP count of 11 for the cabinet
and stopped. The corrected check verified the two counts separately
and matched the [four build records](candidate-artifacts.md#local-packages-at-d20952e9).
Each target still has one open installer package and three open file
decisions. Both Job Notebook builds at the same Cargo root agreed.

| Private result | SHA-256 |
| --- | --- |
| Guest export | `6760dd841c73a5cc0c7faf19238b65a7790a082f297f8d4a19fb00cb7427f53b` |
| x64 build record | `6d43ea932d2794be5b7931c4ebfdc1e6b40161fde97f68fd3d42df003470032d` |
| ARM64 build record | `6db9de4afc47890513310373d45454069afb9fce6bec510db6024eb892b2099c` |
| Installer verification | `4a18dff465832ee777f6a65b99952770e1c7490c3adb33ca26dbbc30f8f23908` |
| Installer observer manifest | `346c01ef25369da09fde84c9634c286e83d78bf045dff897679bea4c19790ead` |
| Notebook comparison | `1ba7c952cedc0cd0cd540daec6668b4727288c1840236eadc6da33330c443ff9` |
| Notebook executable | `4a4402da7055d06fcde53665471d2ffa65476218319969198e54678ba8caaf84` |
| Notebook compiler record | `1d5c53b1e9201ad0a2e4af036e5e2cbe1d813eb956130477cfe87f7236f844cd` |

### Windows x64 desktop batch

The [mixed batch](../../tools/rust-qa/windows-local/desktop-connection/immich_snapshot.py)
and [host replay](../../tools/rust-qa/windows-local/desktop-connection/immich_snapshot_verify.py)
passed all 22 trials without retries. The Server 2025 x64 guest used
3,072 MiB and two virtual CPUs. The guest had no network adapter.
The host relayed the server trials to isolated Immich instances.
All 22 input and installation receipt pairs matched on a second
read. The host confirmed removal of the temporary encrypted disk,
destruction of its key and cleanup of the scratch directory.

The standard NTFS account signed out and back in. The repeated scan
sent no uploads. The batch also covered pipe loss, a missing tray,
offline album membership and an interrupted move, connection history,
permissions, tray restart, log destination, screen reader, language
and notifications. The real server trials covered album selection,
album names, HTTP, HTTPS and video. Device recovery checked the
ordinary editor separately from the retry, limit, visible and hidden
diagnostic cases.

The [in-place edit comparison](../../tools/rust-qa/prototype/shipping-handover/windows/upload_new_ntfs.py)
matched the two workers' admissions. It exercised six commit cases,
five mapping cases and two incomplete inventories. All twelve
overlapping Rust batches completed with 18 uploads for 18 originals.
The [standalone filesystem tests](#windows-x64-file-identity-and-recovery)
use separate guests.

| Private result | SHA-256 |
| --- | --- |
| Host replay | `db3825546aac60a5247537e3eedd46dea5db90b42eb17207b197b61fd7cde20f` |
| Guest preparation and cleanup | `26ef9ed0e59ac71262a264f779ff1e42bdeafdadb99da161aac2763b619e47b9` |
| Second login | `e98f604611a9602118f51d0125b05519b2aba73c1ff8b95c9c6d549161f1fe0f` |
| NTFS edits and upload batches | `e820e602669f7116944c47c724d7704cf9d2994b19241ccb920808e21a303a3a` |
| Video | `a670244a431b86eb02e51f8220288ba627fd46ad4c33fe434377b7c2c05eb7f5` |
| Device recovery | `eee84c75d6de7e6698ded6277e1beb61fa279b8a2bf4ed444c1b1a514142dfe5` |

### Windows x64 file identity and recovery

The offline compiler exported a private workspace archive for the
[NTFS observer](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
and the separate SMB trial. The host reproduced both staging checks
from the original archive and serial report. This local build has
no Actions download receipt.

The 4,096 MiB guest passed all 19 selected NTFS tests under the
standard desktop account. Host replay matched the package, workspace,
compiler receipts, raw serial report and saved result. The trials
included immediate and delayed renames, a surviving link, replacement
of the file and cancellation of deletion on the first and last file.
The worker completed 28 replacement cases, six active history groups,
eleven album history groups and eight transfer groups without an error.

Both large imports preserved their donors and histories. The ordinary
and WAL databases and their snapshots measured 134,397,952 bytes each.
Each first scan uploaded one original. Each subsequent scan counted
one unchanged item and sent no upload. The guest shut down normally.
The host verified scratch removal, disk removal and key destruction.

The [UNC comparison](../../tools/rust-qa/windows-local/desktop-connection/README.md#exercise-a-private-unc-share-on-the-fresh-windows-guest)
ran under a second standard account in a separate 2,048 MiB guest.
The first probe succeeded. The server observed one encrypted SMB 3.1.1
connection to the temporary share over IPv6 loopback. The session-wide
`sessionEncrypted` flag was false. The handle checks, settings refusal
and legacy backup recovery passed. The controller removed the share,
backing directory and loopback device. After normal shutdown the host
confirmed scratch and encrypted disk removal and key destruction.

| Private result | SHA-256 |
| --- | --- |
| Workspace ZIP | `9b612659e50020fdcc49a414183fe00b922976592fd180322a6e18752fdbe674` |
| Compiler and staging checks | `d371653c0555ff848755dcc12ce58021585914b4b9cae66b23a76f05531535b0` |
| NTFS inputs | `8e52b7b0f302333ae42ffcb67e6a19dff93a4c2d6a86899fc82afddf85f9f698` |
| NTFS serial report | `573811dbb09aeb804ac980da134e1dd2844a12f0469fccec0652fbce9bb936d2` |
| NTFS result | `18759429b74aedb576678ae9495590b505c3ee5823fcddafb4ef9a65de47c3b4` |
| NTFS guest record | `77b4580ed004eec19ee54d20d3cb011ce90211c3f050e32bc90420eb9087fb06` |
| SMB inputs | `229037fc5d733a6436d7b0ae4c80de5a832159df92ed8419a627f2871a9727c6` |
| SMB serial report | `47e3d5abb6ff3f025485b6e9e0896f59ca776fa83bf96059e02b8fa6f3ad292d` |
| SMB result | `5470e875c9620f50c09b8a513de3946679bb63aad36334f12cf011cd0c8c00f7` |
| SMB guest record | `c50f1894218b34b50b30fa0947c8590193fbc0c38498a73d184a9e635af521bf` |

### Windows x64 installer trials

The [private MSI comparison](candidate-checks.md#repeat-the-private-msi-upgrade)
upgraded `0.2.2526` and the earlier standalone `0.1.4` to `0.2.2783`
in separate offline guests. Each had two virtual CPUs and 3,072 MiB.
The first guest used the system UCRT with neither VC++ registry view
populated. The standalone predecessor required its own VC++ runtime.

Both trials returned 1603 when an active editor or worker prevented
replacement. Install, repair, upgrade after Quit, repair of the new
version and uninstall returned zero. The history grew from one row
to two and then three. Both serial reports matched their saved results.
The configuration hash, database identity, rows, clocks and three
originals matched between restart and uninstall. Both guests shut
down without retries. The host verified removal of both encrypted
disks and destruction of their keys. These installers exercise Rust
upgrades. The WPF handover uses a separate shipping MSI.

| Private result | SHA-256 |
| --- | --- |
| From 0.2.2526 | `e66cb75c3970771e2c9c927ee1f9e5bd18d543b3155afcb87966e3e486bf00ee` |
| Verification from 0.2.2526 | `27d9af08286b7261f5785a3a8bb0f74d6baafbb162c3bbf6791f62d97f85c230` |
| From 0.1.4 | `a91127fb6696c086b3216e084d809f36f18ff25c9745e6ce9fe3da3ae0dad311` |
| Verification from 0.1.4 | `6f9f10c31c6a8e1d1f8b415159083e2b655d9a35712acbe448c775cd03e8059d` |

### Guided WPF migration and return

The [offline handover batches](../../tools/rust-qa/windows-local/desktop-connection/guided_snapshot.py)
used separate installations of WPF 3.0.4 before first login.
All six tests and both host replays passed without retries.
Each handover uploaded a seed with WPF, a new original after import
and a further original on return to WPF. Refusal and ordinary reopen
in both products sent no uploads.

The first four tests covered checkpoint return, rollback journal
recovery, batch scheduling and high contrast. The checkpoint reader
verified two installed starts and a 120-second trash interval.
The album membership comparison distinguished two native process
stops from three histories reconstructed from the NTFS tombstone.

The other two tests repeated the import. The album check recorded
one upload and two downloads at both 512 and 513 directories.
After restart all three originals were unchanged. The filtered
mirror check compared 100,000 and 100,001 entries and reopened
with two unchanged items, no transfers and no failures.

| Private result | SHA-256 |
| --- | --- |
| First four handovers | `9bfac76f7362e8e2d29e698f7b84dd39ee3c8f5bbe20e8b012486d065a58646d` |
| Two repeated imports | `83caed734b9d29eae366d92dca5a9b2a98c766f37e2b43a371273cd55f2b07d4` |
| Album comparison | `3fb6efc850fa2f1c856550a4d5b35d885136f0eb6c83e70ab68ffcc741025229` |
| Filtered mirror comparison | `2f9797deb19a85e20d4ffdf548bfc9edb70a56b47fb757c4571aff8d5157b537` |

### Same Windows account in two sessions

The [WPF guard](../../tools/rust-qa/windows-local/desktop-connection/wpf_rdp.py)
passed in a separate guest. The standard account had console session 1
and RDP session 2. A retained copy of the installed WPF application
kept the donor open in the console. The RDP import refused to proceed.
After WPF closed, the guided import succeeded. The RDP watcher then
held both NTFS locks with error 33 on both probes. WPF could not take
over. The same watcher sent one more original and released the locks
on Stop. Reinstalled WPF recorded a fourth upload and none on reopen.

The [standalone reader](../../tools/rust-qa/prototype/shipping-handover/windows/verify_fresh_handover.py)
checked both sessions, the installed MSI receipts, shutdown and removal
of the encrypted disk and key. The serial report has SHA-256
`d0dda2e9c0f1d99034e5ce360d657970e1a690c20859c3dd5cee75b9d7a515f4`.
The guest record has SHA-256
`bc3f359edc992b4e7ca64d59fb1c90f0adde3aad16da3e83ba7364dc811e3431`.

### Portable service migration

The [service migration](../../tools/rust-qa/windows-local/desktop-connection/README.md#migrate-the-original-windows-service-profile)
from 1.6.3 used three fresh guests. The first stopped at the quarantine
diagnostic check. Import was refused, but the assertion did not retain
the reason. The second stopped before disabling startup because the
observer found an editor already running. Both guests shut down and
the host removed their encrypted disks and keys. Neither reached the
server transfer. Their upload-new replacement checks passed separately.

The observer now reports the failed quarantine check with its exit
code and diagnostic. An unexpected editor reports the process, session,
package match and autostart flag. The refusal and file preservation
requirements stayed the same. Eleven service tests and PowerShell
parsing passed. In the third guest the host loaded the observer about
200 seconds after desktop readiness. The delay does not establish
the cause of either earlier failure.

The third run passed with console session 1 and RDP session 2 under
one standard account. The specific quarantine refusal preserved the
database bytes and NTFS identity. The registered service, insufficient
source permissions, active editor and enabled login each prevented
import. After migration, both competing workers encountered lock
error 33 on both files. Each normal stop released both locks.
Login repair and the separate upload-new replacement check passed.

Isolated Immich 3.4.2 received one upload. Both server reads matched
the 378-byte sample, asset ID and guest observations. The same mapping,
file identity and clock survived restart. Guest shutdown, scratch and
encrypted disk removal, key destruction and removal of the test
containers, volumes and network were verified.

| Private result | SHA-256 |
| --- | --- |
| First failure | `5ac6a5284fd8c82851e91b3fd3a22eee8ba353274017765ecca12dba6cdd765b` |
| Second failure | `f85e6343c9b72d971b1e1958611df55e873da886220f460777a9477276d3feec` |
| Third serial report | `3e0d8adf91dbaad0757aa96a064b9e3a388a2a398e7ee372514e146f9a997d0e` |
| Third guest record | `324e2da4d8fd309ee2269639713f6c4a8fdfe64dabd5d7b7cdaef8c3fe2b7b20` |
| Server | `6ff1e8c0615a2dda54cacc3eb363bb334963eb85be085cd5f2565b81664a1b53` |

### Portable start and login after relocation

The [fresh start](../../tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop)
passed twice in one guest with system UCRT and neither VC++ runtime
registration. The launcher and runtime hashes were unchanged. In all
three folder modes the six Windows observations matched the private
Immich server. The first upload and download remained the only
transfers through Stop and Pause. On resume the counts reached two
each. A further arrival brought uploads to three. Restart retained
five mappings and sent nothing.

The first [portable update](../../tools/rust-qa/windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled)
stopped when Windows denied the move of the original directory after
Quit. The supervisor terminated the guest without a shutdown acknowledgement.
The host verified scratch, disk, key and private server cleanup.
The failure report has SHA-256
`cd7d7466592869198d7824a60fa82965ac3a6b6bd7f00eda0492fee04221b32c`.

The same package pair and observer passed in a fresh guest after
waiting about 200 seconds before loading the disc. The reason for
the first refusal remains unknown. The predecessor was the MSVC
build at `0caf8165`. With login enabled, Explorer launched the updated
editor from `Portable Größe 50%=Fotos` in the second session.
The five asset IDs and account clock agreed with the server record.
One more photo brought uploads to four and mappings to six. Downloads
stayed at two. Three permission trials passed. No connection or request
went to the changed URL before explicit key entry.

The paired Job Notebook completed its work while hidden, reopened
with its saved setting and left the product profile unchanged.
Both guests that completed the trial shut down normally. Their private
servers retained no containers, volumes or networks.

| Private result | SHA-256 |
| --- | --- |
| System UCRT guest | `64f08abd434115ade68c90a7e0743377eba68934a46b13d0c870cb2854f3a63a` |
| Fresh start server | `4b80eb45888a5601a22b81d3141fac1310476feff248d66aac16e1ccafd84c7f` |
| Update guest | `002486cafa6c8451f3a41c8ea3a080313a70aa95af93c57ce071bc0b8cf23eef` |
| Login and Notebook | `8e61c3b124693a7bec9d4d88e6f6933fc0618d98ebe98e652dd8c9ea23e43bb6` |
| Login server | `688321d5155b9c3d0dbe2c7c7fc76478a8caaa61b699380da46c64f3694222de` |
| Permission and URL checks | `854b05dd6e1ace00c5d4b6f47e2c860abb9c19c15512322c6096392d2d46eecf` |

### Exchange between Windows and GNOME

The [paired desktop verifier](../../tools/rust-qa/prototype/paired_desktops.py)
matched both x64 editor and worker pairs, the native Windows report
and the private Immich server. The desktops exchanged three distinct
378-byte originals in one album. The excluded child remained local.
The GNOME restart recorded zero transfers. The Windows mirror restart
recorded a permission probe, zero uploads and zero original downloads.
The guest shut down normally. The host found no remaining containers,
volumes or network for the private server.

| Private result | SHA-256 |
| --- | --- |
| Windows result | `c4788926a1f5b50d7a954c2458650f34a6bbc1024d80ad1a8761788782a32f22` |
| Windows guest | `1d6aca009a0a2f15ed8d45e2482f90366d5c62974e2d4972b9a60275727e5c38` |
| Immich server | `aef25522cb5f0578e872b0ffdb0be34151b4f628ca6c7f7401c28a0e47f4b450` |
| Paired verification | `6f75ac70f3a4cf39608cdee4f606859c7270bf600a0df5fbcf1fa894d81ae3af` |

### Windows power loss

The first [checkpoint trial](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
recovered the acknowledged import and completed the second upload.
After the second abrupt stop, the host's disk and firmware records
agreed across the transition. The guest verified the executable pair,
original donor, active YAML, both import receipts and staging cleanup.
The first `describe` call then exited unsuccessfully. The failure
preceded checkpoint restoration and duplicate checks. The host removed
the encrypted disk, key and scratch area without a normal guest shutdown.
The failure record has SHA-256
`703b5455e923402530b510953e309a2f806871bff7910e0f0a120f5a498ab2fe`.

The first observer retained no worker error category. The updated
observer records a fixed category, exit code and file metadata only
after a failed call. All 18 host tests passed. The new list of 34
source hashes differs from the original in the guest, its helper and
the host tests. The package and success criteria are unchanged.

The second guest reached the same call. The worker exited with
code 1 and reported that the database journal required inspection.
The main file had a WAL header and measured 45,056 bytes. Both
the 16,512-byte WAL and 32,768-byte SHM were present. There was no
rollback journal or pending settings reservation. The profile marker,
backup directory and persistent lock were present. The host verified
removal of the scratch area, encrypted disk and key. The failure
record has SHA-256
`5e01c9f96f928fb75b30728283f1b410a188f051ef78bb3bb3cf3b6977319459`.
The sizes alone cannot establish the last committed state.

The third guest reproduced the refusal at the same point with the
same file sizes. Both index headers matched and contained only zeros.
The WAL contained whole frames. After the failure the observer copied
the database and WAL to a separate directory. SQLite found both expected
mappings there and passed its integrity check. This result identifies
the missing index state. It does not establish that the product could
reopen the active profile. The host removed the encrypted disk, key and
scratch area. The failure record has SHA-256
`1b627be21b5bcc9ffc9f2f74726dee55153a9b663ab54deaaa8ad0cf78a399d1`.

### Terminal checkpoint correction

The original shutdown sealed a recovery copy and dropped a connection
configured to skip SQLite's checkpoint on close. A local regression
test reproduced a WAL pair after this sequence. The expected state
was a single main database with the updated rows.

The [corrected close](../../rust/crates/ifw-persistence/src/initialization.rs)
keeps the original writer lease while verifying the database identity.
After sealing an explicit checkpoint it requires a complete SQLite
checkpoint, closes the connection, flushes the directory and verifies
the main file and absence of WAL companions. SQLite removes its own
files. A blocked close withholds the receipt even when the sealed
backup exists. Windows uses the same close for successful ordinary
scans and watcher stops without adding a backup. A normal Linux scan
can still return a committed WAL to the shipping application.
The .NET export and the checks for damaged journals are unchanged.

All six new tests passed on Linux. They cover two cold starts with
the editor account read between them, idle and changed databases,
an active reader, an idle reader after truncation, a settings reservation
and ownership in rollback mode. Four socket tests initially failed in
the restricted environment. The two-crate run passed 516 tests under
a private runtime directory. The four separate TLS cases were outside
that run. Formatting and Clippy passed for the changed code.

The debug worker passed the scan and watch checkpoint comparisons,
two prohibited bind mounts, eight recovery cases and the mixed-mode
comparison. The host had no available inotify registrations for the
deletion test. With a separate UID the isolated comparison passed
deletion and date repair through all three shipping readbacks.
The private manifest for this Linux debug run has SHA-256
`453d42b676857cf0331fb5b34425b666dd81c9f3101cd0d7aaf13140a9a4f74c`.
Native package results require fresh builds and cold boots.
