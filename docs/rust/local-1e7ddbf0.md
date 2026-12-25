# Local checks at 1e7ddbf0

The private build selects `1e7ddbf0afe509286597cd4ccfcfa2b820c5948f`
after [two Linux data consistency failures](local-089b679d.md#two-linux-data-consistency-failures).
Its tree is `04f45d2846f0bdfa744a31f7c4cca6649ec2d1b6`,
its Rust tree is `9bea485243c0ce98928bdc0c36c1061a8e3ac641`
and its QA tree is `2279bea550408778e1bad40dcddf0f933152d448`.
The first-parent count is 2827. Both ARM64 targets are experimental.

## Sources and automated checks

The private full checkout and a local depth-one clone agreed on
3,760 project files. All 486 external inputs matched, including
the selection for the 14 modified archives. The combined profile
passed 15 checks. The worker inputs and combined inventory matched
[089b679d](local-089b679d.md#sources-and-automated-checks).
This clone tests local recovery only. Public recovery, hosted checks
and access to the actual build inputs remain open for this revision.

The [portable checks](codex-cloud.md#portable-regression-tests)
passed in five groups. The disconnect, installed log, private receipt,
receipt and stop checks covered 5, 9, 8, 1 and 6 cases respectively.
The generated history covered 320,000 rows and 143,680,000 text bytes.
No database reports were compared in that generator check.

| Private record | SHA-256 |
| --- | --- |
| Early project pack | `c0c679346e89a6bf6de0fcc70c5ef4861c9f30e6fb84a47d3246994776e186e3` |
| Build inputs | `98c7e4fbab92b0be58864706f4ca4a5b02cdbac1da0a01843b58d9c328aad1d9` |
| Original input TAR | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker sources | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined result | `819391b17f6af8a86dad9894a25d3ff38bf3e0c6bd768aacaf79bd72014d60c2` |
| Combined inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |
| Portable checks | `b6ff18c0bd5da9cd50d459366f5145e9cd41ffd5347dc43980180568abcb723f` |

## Debug worker

The [startup and publication fixes](local-089b679d.md#local-regression-checks)
passed the local debug regression suite. The .NET export queue observer
first failed to load a sibling module in isolated mode. The next attempt
lacked the revision marker beside the worker. The completed check used
`python3 -B` and the selected revision. The separate atomic download
clock check also passed.

| Private record | SHA-256 |
| --- | --- |
| Debug checksums | `f1198ba1702dfae9988dbac7c954700484437b09fa44589e3832a4aa6c1f6eda` |
| Queue | `755b29f78123f467d9c416574d51e3da3e9e979d5ca90d088d91b872f9300151` |
| Atomic clock | `9c76e12edd65c516e34ff91105957663cab3945630be8b64c83e83c9aa81c39f` |

## Linux x64 worker

The editor and worker in the extracted TAR matched the compiler
receipt and both build outputs byte for byte. All seven entries
in the inner checksum list verified.

In both private startup trials the observer saw `snapshot.partial`
and moved both SQLite companions. The new scan failed and a separate
description refused the incomplete database. Restoring both originals
recovered the saved clock. The next checkpoint found one unchanged file
and the peer still counted just the initial upload.

The [download publication cases](../../tools/rust-qa/prototype/README.md#edits-during-download-publication)
matched the debug worker. The edit before the initial mapping and the
later edit each uploaded once. An unchanged file uploaded nothing.
A replacement failed without a mapping.

All 19 [shutdown cases](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
and ten [export cases](../../tools/rust-qa/prototype/worker_wal_export.py)
matched the debug case arrays. The [queue test](../../tools/rust-qa/prototype/dotnet_export_queue.py)
refused export with unfinished work. The server returned 503 and then
201. A restart found one unchanged file. In the [atomic download test](../../tools/rust-qa/prototype/download_clock.py)
a synthetic schema marker prevented the initial mapping. After recovery,
the quiet restart reported two unchanged files and no transfers or errors.

| Private record | SHA-256 |
| --- | --- |
| Portable TAR | `d0cf98ab71f97e07f459ae468bb40c3b5d450e7dd5558a7c4bca0782cef2a75c` |
| Compiler | `906bdf3c595777eb261dae813974e3267267c4d9dba23ea5cc11fefdac1fa9c3` |
| Editor | `957f39d6d47dd308944c7e75001b80199818aa41cdbf4c1dc250718ceef636b8` |
| Worker | `ac551744770fa029bd0a4efea8f736b8d3e1040a8f41292f7a116c2e5ff34257` |
| Two startups | `7cd77fc7c3ae983793a7b3505e1594dff279a71bc647bd499b54f225125c440a` |
| Download publication | `7a61709b9ecca197a9403b50abee8e42a60af349fc052ed1cd5608d9e2ad38f0` |
| Shutdown | `3e9a556fa92de3774ca87c1056ac38f5e7cb50abc30c193ee5bbf2786431fc71` |
| Export | `bb87b71aa3722db4ac0e53f8812a12ab48134b3d75ed4b5caabb84c9edfb6285` |
| Queue | `9ae1f30fb1f1b9e1a66f98ed8ec089c0223b3af9bf5430eb3c4a4a5ec386c7c7` |
| Atomic clock | `309f2d34c74a6bf3eb9fc3fe2bf46a441ec848168da5f829920552c68bec41a6` |
| Checksums | `57826100a7807d9989d02ee51e604bd828be1ae9e32c7b4305388d7a94f58a14` |

### Startup before snapshot publication

Run the [new observer](../../tools/rust-qa/prototype/README.md#sqlite-files-during-startup-backup)
against each original worker. The private comparison above recorded
the filenames. An intermediate observer required the partial file.
Independent review found a brief interval when both names exist.
The final observer checks for the partial file and absence of the
published snapshot after suspending the worker.

At `089b679d` the scan failed but left no recovery marker. At
`1e7ddbf0` three runs of two profiles each passed and produced
identical reports. Each refused the read until both original files
were restored. All 19 shutdown results remained byte-identical.
Combining the startup and shutdown flags failed with exit 2 as expected.

| Private record | SHA-256 |
| --- | --- |
| Observer | `91407e183d38c4b728477a9895dd908caab87d61c04c4d2a6ce12883ca520ae5` |
| Earlier failure | `df091f33201b7797db89acd5ac4d91290594be6ae91436e72677d490c3614d5c` |
| Two fresh startups | `f3089291b384cbe82e045dc7f3b94368211f85014a6850d68771fb2abb25a9e2` |
| Checksums | `594caadff8704fecf1459d8b8d643df803421055ed0a6eb37e9db22574ff4a75` |

## Linux x64 package

The Flatpak build receipt identifies the [original TAR](#linux-x64-worker)
and the two compiled executables. All 20 native input hashes matched.
The first readback checked the 486 source files, five font matches,
the notice ZIP and its SPDX document. The installation tests below
are separate from this check.

| Private record | SHA-256 |
| --- | --- |
| Flatpak | `fffe638f8319119c3559cbbd78a5cc1cdf2ac0b04f9c33cf2157eb34964e5faf` |
| Build receipt | `e8e9f0e226cddcb8226bc686e7c361250bcaf9d345b3574fa752841d4c00deae` |
| OSTree commit | `165252664ca1c80fcb99f8f404d53d8ac1133c9bc759f55f996bcd44a12bd8ab` |
| Notice ZIP | `01e8bf8ac88711c4fd0f51fa064e2b50822ea95aa8e6ddab49ccdfc960fc3b12` |
| SPDX document | `6fc3d461f33cc9892635bfe665059d7debfd8d0e8c05f2e86414e9428465dbbe` |
| Audit | `118e3b2160794e58f0479c8f71e27a386b506cf57e7bcad1154645020f8418fe` |
| Native inputs | `19f1019c4cc132110a2a0284f91c6c74b1b77aa6ac6b6b83950dcf4c09f71cf1` |

### GNOME tray and menu

The tray refused a restart with the original SQLite companions
missing. One watcher started and stopped. The photo uploaded once.
After restoring the originals the next scan found one unchanged file.

GNOME Shell 51.2 registered the export watch and updated its application
grid in the same process. The [live menu trial](../../tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
activated the installed app before and after repair. In each session
a second activation retained the same editor and worker. The peer
accepted one transfer. The app disappeared on removal and its profile
survived. The test invoked the mapped icon's action. It covered neither
a physical click nor a display manager login.

| Private record | SHA-256 |
| --- | --- |
| Tray result | `a39374f3fb19bdb8802609dd5bf9898b80e2b577b5cfe849130f5d0a52888dce` |
| Tray readback | `1c97b7e8d1640a649538e3fcf58e663737eb9b61702e2425e21f7c1d33673bc7` |
| Menu inputs | `c0cf755f47faf840b36c6adf2a3d893adad2e81b43a8f0e5cb723c36a07fb6f3` |
| Menu result | `85a022ef7012d3c4ed02ef94f4af70e36b1d71b4527e5fb47a48657d8c6261ad` |
| Menu readback | `1377e2533c7aaa6e1b7e394d9f98d7e52851633e12e834c4053a2d21f1a214e5` |

### Fedora guest preparation

The [menu preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
bound the 15 drivers and live inputs to the new build. The signed
Fedora Cloud base verified. All 46,067 filesystem entries in
`media-09` matched. The two [login preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
checked the Workstation image, boot files and runtime exports.
Both selected a 2,048 MiB store. The ordinary and interrupted
upload projections were 6,001,968,116 and 6,002,098,829 bytes.
All three preflights report `verified: false`. They establish
preparation only.

The first package test required its missing private login directory.
The separate checkout also lacked the reference archives. Supplying
the original archives read-only still left no working directory for
the signature check and six additional historical packages were missing.
With temporary storage and all six extra archives mounted read-only
at their original paths, 32 menu, 39 login and 22 logout tests passed.

| Private record | SHA-256 |
| --- | --- |
| Menu inputs list | `4522e07d64be2e0e56a9ee1526aa38e87085fec2b88b728efbf039b67da93506` |
| Menu preparation | `52b6f3c9a3005162361944d7e43f4f61172ab0281ee003f9f8690c7e59f566a9` |
| Login inputs list | `9dac4a7131aa1a1ec73bf2d660c016c930523fa1232dbbd0b4365a93396868c4` |
| Login preparation | `2498a0ee06498609c6259471f428e5a9743007bbfa013fb1b95ae46f93a245d7` |
| Logout inputs list | `0202b8b9ccd42fcb2cdcd156b42dca6f81e2fe21faac8859596c4458b08830b3` |
| Logout preparation | `d24d37dfad19392652c3bc34d3688396a14ef7ae36fd117f20d004f2b633ba52` |
