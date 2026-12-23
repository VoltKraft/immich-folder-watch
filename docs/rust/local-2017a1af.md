# Private package checks at 2017a1af

Exclude this revision. A [replaced subfolder](#a-replaced-subfolder)
left a photo waiting for a restart. Three supported older database
layouts also failed to open after import with a configured account.

The [product revision](https://github.com/VoltKraft/immich-folder-watch/commit/2017a1aff3f0e925b262652c9d3ffa4b0f95442e)
addresses the [mount alias and Save failures](local-44fb4fa4.md#two-local-regressions).
Distinct paths keep distinct SQLite rows. When two watched paths lead
to the same parent directory and filename, the worker keeps the original.
Save checks the database schema and the selected account's clock before
replacing settings.

Keep the [permissions, delivery and recipient checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
open. The local notebook holds the private builds. The repository is
public and the hosted package workflows retain their visibility checks.

## Source reconstruction

The anonymous checkout and private checkout with 2,782 first-parent
commits agreed on tree `5414094b7a420c7e09c53abef4c6af4beef4741d`.
The Rust tree is `8644f83aa05bed56786ffbbcd6520ebc7b5c91b7`.
All 1,053 archived Windows inputs matched. The four-target inventory
and worker inputs matched [the preceding build](local-44fb4fa4.md#source-reconstruction).

| Private input | SHA-256 |
| --- | --- |
| Git pack | `a5726d93f6b08435735065abc526c13f1c2dd871d5b1fa592f7ac8768bd59ac9` |
| Full-history Git bundle | `c24f7a7428fe301e8aac98bb90f3a7ed09ed1544afa5f11d0468e5035460a926` |
| Worker inputs | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined profile result | `b3d6e7de3f6822cb4f2a84d41053c6faae54d27ef4a7ab636f478b2d4899e773` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269368074)
and the local Cloud setup check passed. Five filesystem tests could
not register inotify watches on the desktop account. The separate
offline test account ran all 78 filesystem checks successfully. The
host limit stayed unchanged.

All 27 local steps passed in the split run. The verified total of 822
Rust tests includes 334 library, 263 application, 134 desktop, 78
filesystem, nine Job Notebook and four separate TLS cases. The
36 Python tests, six loopback comparisons and reconstruction of
320,000 historical rows also passed. The private verification record
has SHA-256 `edec8bfc65c32dfab1d02375eeba51a7361bad448081471af9fa04a395ff65bf`.

[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269358424),
[Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269358321)
and [Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269358334)
passed. Both [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51269368124)
matched all 253 source hashes and completed 40 queries each. Windows
reported zero findings. Linux failed on the two [Digest proxy findings](acceptance.md#linux-digest-proxy-findings)
at lines 28 and 29. The Linux SARIF digest is
`1eca3396e5de939cdc29954d4126071ce840575f084dd0449eb5714454c7f540`.
The Windows digest is
`8433e21568b635bca30630f7ff5c6fc634a92fc41706bbc03a6f8d38e09f8241`.

## Linux x64 package

The extracted worker passed the eight mount comparisons and 15
database checks before Save. The latter start with the current
schema and do not test migration of older databases.

| Private file | SHA-256 |
| --- | --- |
| Portable archive | `fdaa489ce48bda2e871001e86cdaf8ddb68527fbd25e93bf2905b203b0fe27e9` |
| Worker | `672e79244bb67fa4daf369adf7cd7a6a67a363c5f4eaa9810ca787447b10c7c5` |
| Flatpak | `a829e101f9c79116696aafc1831d2bf7086b1823dde7c10f0b71a8c8726c14bb` |
| Flatpak build record | `e5e89654e56c5aed417ffdaf95200cf008f7d5cab2229982f0958dd6a3f2a549` |
| Alias comparison | `8fd4a929b103561ed6a1919ae061d19738bd6b172b534a0bb04bbdc91ab137d1` |
| Save comparison | `547aff2128ba6cf65da748cad58b1c41749d3103d070896aa75fc338891864cb` |

The offline x64 repeat matched 12 outputs and 15 review files.
The comparison digest is
`e46876d4c52be37dc8219a2403f8cb5b3f0ce8fb37f35c9b0960a87e0cd61936`.
The experimental Linux ARM64 Flatpak has digest
`9866159272e9d39b7bc86aa3a63c32922f16899249c4fa377106a273652dcf19`.
The Ubuntu import logged three critical diagnostics. The separate
Debian readback passed with digest
`149b6bff0a18f47e861eb630e4179f22348675d40c764cd168f5eb6e22d787dc`.
Both results are historical.

### A replaced subfolder

The [periodic comparison](../../tools/rust-qa/prototype/README.md#a-different-subfolder-during-an-upload)
used one recursive upload folder with cleanup enabled. During the
first request the second photo's subfolder moved out of the watched
tree. Its replacement held different bytes with the same size and
timestamp. The packaged worker rejected the earlier cleanup decision
but marked the second file as failed. Two more scans repeated the
failure. Only a new process uploaded the replacement. The earlier
`44fb4fa4` worker had acted on the old inventory immediately.

The new unit test reproduced the failure. With the correction, the
debug worker counted one pending photo, checked the directory again
and completed both transfers in the same watcher. The moved original
retained its identity and the restart sent nothing.

| Private result | SHA-256 |
| --- | --- |
| Failed package control | `5748626feb2c290f7457dddfff5ed14be08f03158f9ec7b7a316ef1ab594d754` |
| Corrected debug worker | `b13c8944c0496f63b8fc177a28692e76d3d3c80375fc0d3f740f2e00b1ef2972` |
| Corrected comparison | `17a7cc72d2f5639d73e63072a0cdf02fa0277c20d96d8ed02633dca1a0a13f2b` |

### Imported account history

The debug worker imported four synthetic .NET databases with an
account configured. Describe failed on both v0 layouts and on v1
without account history. Manually running the watcher initialized the
database, but the desktop needs Describe before starting that watcher.
Only v1 with history worked directly. With the key initially absent,
the same three layouts failed at Save when adding the key.

The [new comparison](../../tools/rust-qa/prototype/README.md#older-databases-before-the-first-watcher)
also adds the account key on Save. All eight cases passed with the
read-only preview. When the history table is missing, the preview
uses the same successful rows as initialization. An existing history
table remains authoritative, even if it lacks the requested account.
The first watcher created the backup and retained the original row
IDs and tombstone. All account clocks matched the expected set and
the donor remained unchanged.

### Combined correction checks

The combined debug worker passed the four comparisons below. The
independent migration review agreed with the projection for a missing
table and the existing behavior for an empty table. Four socket tests
failed in the sandbox because the runtime directory or socket operation
was unavailable. With a private runtime directory all 264 ordinary
application and 246 persistence tests passed. Formatting and Clippy
passed. The four TLS cases run separately on each package revision.

| Private result | SHA-256 |
| --- | --- |
| Combined debug worker | `a750ab7c0e53320ddd0bacfc22743738c494c52ec771e0ba203df42efdeda501` |
| Eight imports | `0bfbf8c2de9124c4679ceafc2b75a28706bb6bf644ca06763696f3c6cabec0c9` |
| Subfolder replacement | `dc4b8152136f3c596d343b74b8f5a09ab90a78c81244f3a4f277431a91c0134c` |
| Eight alias cases | `dfead025c19fa82dee5a48bd9b2f1d5a03fa1f3e94da87fda2cdd3f5525b31e5` |
| Fifteen Save cases | `3358e65e284f8732c7941da5d305b07d09576d35080436f90f7c6701203be065` |

## Windows preparation

Both assemblies of the portable Windows x64 ZIP from the same
compiler pair matched. The two Job Notebook installation media
also matched. Both MSI input checks passed. The two diagnostic builds
matched in all 162 compiler units and 39 native objects. The separate
diagnostic comparison has SHA-256
`35d162372044de1151ed85b0796c38002e3c646afc90db91faa4ee1f5976156d`.
No native MSI or diagnostic guest run was started for this excluded revision.

| Private file | SHA-256 |
| --- | --- |
| Windows x64 portable ZIP | `c306615428c72c836091f3764f57daf497e8692e72fdb34b20b444b2fd3d888b` |
| Windows x64 package record | `2cf6fb89e69f2e25cce0fea5de5874095cd432a315d21fddccb02ccb750ef3f6` |
| Windows x64 reconstruction archive | `0a8d2bec52cafd07a870174d809ffd8e5a17d737024601c0f4b4f45a7cf3d377` |
| Experimental Windows ARM64 portable ZIP | `387e837cb69edf63df348de1feca4e5bc857b1ac325f3001a8b8fe783ed51d4f` |
| Job Notebook ISO | `07674edad483883397319a6b47cb0710863b21f1e6bf99ab6b035590c3dc55bf` |
