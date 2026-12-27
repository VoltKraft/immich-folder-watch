# Private package checks at 2953deb7

The [product revision](https://github.com/VoltKraft/immich-folder-watch/commit/2953deb7d2595ba06259705adc97449c282543d2)
includes the [Linux startup flush](local-43976a04.md#linux-startup-correction).
The prior worker refused to retry after an upload response was lost
on ext4. Keep release review open. The
[operator and recipient evidence](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
is still missing. Keep the packages on the private notebook.

## Build inputs

Both source checkouts resolved to tree
`4a293008f24123054bf3633bb73253551da847a6` and Rust tree
`a13f2707edbf5c5d473791305716823640afbfe7`. The full history has
2,798 first-parent commits. The checks covered 486 original downloads
and 1,053 retained Windows inputs. Both Windows ZIPs matched their
individual repeats. The [package record](candidate-artifacts.md#local-packages-at-2953deb7)
separates the builds from the native tests.

| Private result | SHA-256 |
| --- | --- |
| Git pack | `05dbe83463936ab9e8e12fc1d72ccd5e0ab20cf2e0a4502f165190d468c1e033` |
| Full-history Git bundle | `952a18a9744b656b811839b9c7738b264735a9c03a249d70fad321f6c6698d28` |
| Original source archive | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Combined profile | `97556987abe3956a82e5acb445a8088ced42cc2ea104265bdb418d83854485f1` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |
| Windows x64 portable comparison | `a5ed0df7855fe47f26e052ef88fdf47e38ba039e331a3f87be8e2ced70c4cd78` |
| Windows ARM64 portable comparison | `e1cbd5076a32963357734454f83985be89592203d8b2e0aaf153dfb8326f13a7` |
| Linux x64 package audit | `43604c3253001e9cdf5b5bd8514006b6e0aa4dc04e7f1a61107a41878ab46c3f` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461348210)
and the [Ubuntu comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461339053)
passed. The [Windows ARM64 observer](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461338897)
stopped at the source inventory before compilation. Two offline
resolutions reproduced all 20 files. Only the Linux safe-fs adapter
changed in the two Windows project inventories. The
[new indexes](../../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index)
bind both targets to the same receipt. All 25 Windows comparison
tests and 41 workflow tests passed locally with PowerShell 7.7.0.

[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461348188)
listed all 253 paths on both targets. The Windows extractor reported
252 successful files and one file with errors. It failed to expand
two Linux-only assertions in `stopped_wal.rs` at lines 461 and 496.
The follow-up puts the target conditions on blocks containing those
assertions. All 15 stopped WAL cases passed locally. Verify the
Windows summary again. Linux still reported both uses of MD5 for
Digest proxy compatibility. The native [feasibility checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461339016)
passed.

The test-only change against this revision passed 827 ordinary
Rust cases, six separate cases and six loopback comparisons. The
[separate filesystem account](local-43976a04.md#automated-checks)
ran the 78 filesystem tests. The bus reported the same inotify
warning for its configuration directory. The portal test passed.

| Private result | SHA-256 |
| --- | --- |
| Test patch | `383a6609b6c0c2b42ad9164bd3188ec438adf4b49b64e7f5f6f58a16dcd1287b` |
| Portable test log | `fbe6be64a78ae1e5b924d4897dc6c4a2f4be953f66bce492a9a6c9ec448658fc` |
| Mount and socket tests | `ed0b6f863e16b8ac11df41d868d8b6c6d4d1dba74ae4fe5978e62c77dfddf513` |
| Log portal test | `d60fc2626b839f78a00425465c914fa68decce73de47e199ddb6ce8898026224` |

### Follow-up at fe02c947

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465124168),
[Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465113781),
[Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465113727),
[Plasma](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465113734)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465113814)
passed. The two [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465124035)
now cover all 253 files and 40 queries per target. The original source
hashes matched. Windows reported no alerts. The two Linux MD5 alerts
keep the workflow red.

The [optional ARM64 activation](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51465113739/job/159039980371)
reproduced the earlier limitation on the default desktop. The replay
confirmed reactivation of the original WPF window and a zero exit
from Rust. All three foreground samples were unavailable. The trial
did not establish a clean shutdown of the WPF worker. Keep this
observation separate from the build result.

## Linux builds

The disconnected Linux x64 repeat matched all 12 outputs and 15
review files. Relinking reproduced the original hashes. The separate
Microsoft import comparison passed. The experimental Linux ARM64
build completed. The Ubuntu readback logged three diagnostics.
The Fedora and separate Debian checks passed. There was no ARM64
application trial on Linux.

| Private result | SHA-256 |
| --- | --- |
| Linux x64 repeat | `b8145d5089764d013209ba30cca1e47a388808685140140b1ec254f1187e9e47` |
| Linux x64 relink | `f91ea305f9cac50750970bbd7b10b611d743e95aebeef8e51bfe1b1ee0686758` |
| Import comparison | `fa303efb47caffc603750de28c2e522a8fb9f95aec9326d438a0546b3ac4f933` |
| ARM64 service log | `4cd42e0036125c1ff22f5ef13e621ace4ad6b9139e65ef3f17962e9fc0ed463c` |
| ARM64 strict readback | `8720eb8227dfba4c90263ce406bc7d7b7686d11e7bd19734556c70f5db345d17` |

## Portable and Linux x64 checks

All 29 Python tests passed. The history reconstruction matched
320,000 row identities and 143,680,000 bytes of text. The packaged
worker passed the scan and watch checkpoint checks, mixed-mode
comparison, bind mount refusals, recovery controls and independent
.NET readbacks.

| Private result | SHA-256 |
| --- | --- |
| Portable test manifest | `994a1b9c0c42ff4ecf5fdeaab05f8805f9e498b715c81ca43ca6c2ff67718cf1` |
| Historical rows and identities | `1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110` |
| Checkpoint comparison manifest | `11f945b3164827124fc50858b0ecd273bb974990cd6feaca315499b5994298a0` |
| Packaged worker | `43f5cfcee992b36ad8a89f3de05b610349149d606943312318ac4a5e299fcb86` |

## Linux power loss

The [isolated ext4 runs](../../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md)
used separate guests and three boots each. In the first guest the
host cut power 1.19 ms after import and 1.17 ms after the transfer
acknowledgement. Both mappings survived. The next scan found two
unchanged files and made no repeat upload.

In the second guest the host interrupted the transfer 0.27 ms after
the server accepted the body and before any response. A copy of the
stopped database showed one old row before retry. The worker reopened
the original profile and retried. Two complete bodies produced one
new asset. Both files were unchanged on the following scan. There
were no later uploads. The host replay matched on a second invocation.
This covers the observed interruption points. It does not establish
durability at every point during SQLite writes.

| Private result | SHA-256 |
| --- | --- |
| Acknowledged transfer | `7a686c99d0d0970690749f13f91edb3ab892ee5302d3280acaf24a8b1a26a004` |
| Lost response | `fc8122a7a99a0050a21450494d4e18493957674ebe707082951a9b40f2aecbc9` |
| Both host comparisons | `3cf5601ea956ebdd14cf4e0abf0c8f4530affd3c416597c39761110efb198750` |

## Windows preparation

The new source check rejected the two outdated notes in
[the previous inputs](local-43976a04.md#windows-preparation).
Both new notes identify the actual Git pack and revision. The
independent reader checked both MSI recipes and historical controls.
The host verified both Job Notebook media and the installer inputs.
Native installation and execution require separate guest results.

| Private result | SHA-256 |
| --- | --- |
| Both payloads and references | `a24d7f6037128c01d85a70cbe33bac6beba52af6b1aa1cfc4f4957ba5f631658` |
| Media preparation | `c5c3a8a69a2cf284732becf5a5bb9c021b1710b4d804ba7e4b081cb406b1fc75` |
| Power loss preflight manifest | `dd36de30481cbbfd818d89291ae1c98c2587fd05591bee9853c2fe0a24283c53` |

## Windows transfer with a lost response

The first local NTFS guest reached the final boot with the previous
mapping intact on the copy. The repeated import returned the existing
receipt. The worker exited unsuccessfully on the first retry scan.
The original observer captured the assertion in `import_trial.py`
without a reason. The guest supervisor removed the scratch directory
and encrypted disk and destroyed its key. Exclude these packages.

The [extended observer](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md#evidence)
recognizes the separate module loaded by the upload relay. It reports
fixed categories and file metadata for a failed scan and keeps raw
command output off the serial channel. All 20 power loss tests passed.

| Private result | SHA-256 |
| --- | --- |
| First failure | `fb22f8f23575e31d5eac28e8abee845778cfb8de0d0bf2b0af6bb716197a02b3` |
| First guest cleanup | `67ffc023c55a115ab5f58d833f88327287328434a4381f1b8cc9916bdc94bcc1` |
| Extended preflight manifest | `6855c323fd55a3660fcadff7135a3f778a82c1482caaabc3dd4229e4f8bd1ac7` |
| Second guest cleanup | `0e976d8e115b1a44164155088f03ac21fa8d5de358a502a43c96bfad7508fc77` |
| Second comparison | `b9fadcf90339f042855d968dcd6f45faf77e7964e0a0031dfb00cb6211812fbc` |
| Third guest cleanup | `de5c5ff66a6334681e1e5366791c1f3095ff2c4a60ad57138f6f8f2cdc81d4a7` |
| Third failure | `fea4431cbb9bd9e369705a0424959b7d193bbd31e71484baed3fa1aa43cabee3` |

The three cuts followed observation by 27.21, 31.90 and 24.64 ms.
The disk recorded 364, 378 and 373 flushes respectively. The second
guest passed with two requests, one new asset, one duplicate reply
and no later uploads. The third failed at the same scan as the first.
The worker exited with code 1 during journal admission. The observer
found a 45,056-byte WAL-mode database, empty WAL, no rollback journal
and a 32,768-byte SHM with both 48-byte headers zeroed. No settings
reservation was present. The first failure has no such diagnostic.
All three guest disks, keys and scratch directories were discarded.

## Windows startup correction

The private writer now binds both sidecars during initialization on
Windows as well as Linux. Before a transfer it checks the lease, volume,
database and both single-link file identities around the
[initial flush](prototype.md). Windows reopens the pinned
objects and flushes the first index region without changing its size.
Admission still rejects the existing damaged index. Verify write
sharing, link and identity checks, locks, both interruption points
and a repeat of the lost response in new local guests.

The change against `fe02c947` passed 827 ordinary Linux tests, four
TLS tests, the Job Notebook mount test, the log portal test and six
loopback comparisons. The 15 stopped WAL cases include both a
three-byte index and a full zeroed first region with an empty WAL.
The [separate filesystem account](local-43976a04.md#automated-checks)
ran 78 tests. The session bus reported its previous inotify warning
for the configuration directory during the successful portal test.
Formatting and Clippy passed for the changed crates.

| Private result | SHA-256 |
| --- | --- |
| Rust patch | `60c0e8ff1f923d4fa7a3e1a528e61f6a37d337222fb4a0cdfcec31306eaf6833` |
| Portable test log | `02f5119c63c0453ca9cbaca99d7b9c8246b96707f7eedad41fefaa223d8c9f8e` |
| Mount and socket tests | `bebdc1fc22833b76ddaab1dad1584d39754e81b31e398651a1c74761e51dcaa8` |
| Log portal test | `850781ed9d5a29d8c35039bb2a6fb319538bbef7ece336baff15487cae47229a` |

## Additional Linux x64 results

The packaged worker passed 80 cases plus recovery and mapping checks.
The schema comparison covered 63 invocations with 42 expected refusals,
139 database snapshots and ten independent shared index comparisons.
The GNOME subset passed 69 distinct cases across three runs. The first
run passed 22. With privilege elevation disabled, accessibility bus
access succeeded for 45 further cases. The last two folder grant
cases required the isolated mount namespace for FUSE. These checks
apply only to the excluded packages.

| Private result | SHA-256 |
| --- | --- |
| Worker manifest | `3e5a7d554bccd2203f172e9f09a05cf92dd3edb132f92817674368d132a2d28c` |
| Schema comparison | `1a0b695e17b62dfc7d7235cbd7d50dba2840f0ca3cb261e424df134beb9458f8` |
| Stock folder grant | `6e34dc35d21cb4e7934b00a2eade734db3caad38ac6d778e5e02835981903b93` |
| Locking folder grant | `dd8011988a9fd1e00d70e20d6b1ae541529223a0bdc368469b12977fabd61bad` |
