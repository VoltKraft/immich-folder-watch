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
