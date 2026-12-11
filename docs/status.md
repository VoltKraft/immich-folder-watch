# Project Status

## Local Windows x64 and GNOME x64 prototype

### Portable login from a new directory at `589014bd`

The Windows ZIP and the Ubuntu archive were built from the same
revision. On GNOME Shell 51.1 the old editor was still running when the
new copy opened. With startup disabled, this left it disabled. With
startup enabled, opening the new copy for the same profile changed the
executable in the login entry and preserved the profile argument. A
background launch and a launch for a different profile left the entry alone.

At the next private Wayland session, GNOME Session started the relocated
editor and worker. The worker reopened database inode 399951 and the
original asset ID. Immich 3.4.2 received the pre-update photo and the
photo added at login once each. The session test starts after authentication.
See `artifacts/rust/prototype/589014b/checks/gnome-portable-session/result.json`
(SHA-256 `69a829c721bf54b681bcbda9a8b183f04d4817f609e3d0712e79c24063e50520`).

A second run used a registered import from the signed .NET Flatpak
and removed the old program directory before opening the update. GNOME
Session launched the new editor with the original import token. The
worker reopened the same database and all four mappings, then recorded
the fifth for the new photo. Immich received each test upload once.
See `gnome-portable-imported-removed/result.json` in the same checks
directory (SHA-256
`d472b5a9291f24f9fb315dce59cbc1179c423c9ba8b11ecfe6bf33a5d1453fec`).

On the local Windows Server 2025 x64 VM the standard user signed out
and back in. The new Explorer session started the editor from
`C:\ifw-ui\Portable Größe 50%=Fotos` with the previous profile. The
worker from that directory reopened all five mappings. Explorer, the
editor and the worker retained their process identities across the sixth
photo. Immich received `all-after-login.png` once in `QA All`. The totals
went from three uploads and two downloads to four uploads and two
downloads. A separate launch with startup disabled left the Startup
folder empty. Job Notebook passed and the 3 GiB guest shut down normally.
See `windows-portable-update/verified.json` in the same checks directory
(SHA-256 `eeeaf7c331dc51e97f1d1a0771e7bf95bf942e592a76df770f16ac41199f242d`).

Two assemblies produced the same Windows ZIP (SHA-256
`2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab`).
Two Ubuntu builds produced the same tarball (SHA-256
`5163c2e1f9b2b6c021e5fe667ee6194f7f561dd7efd2da3a10a0f78798eb1f27`).
See `windows-package.json` and `ubuntu-package-repeat.json` in the same
checks directory. An isolated replay of the Windows source kit verified
both source trees, compiler inventories and the three packaged executable
hashes. The native offline MSVC rebuild for this revision is still open.
See `artifacts/rust/prototype/589014b/offline/windows-current/verified.json`.

### Album inventories served with HTTP compression

The `589014bd` portable worker downloaded the photo when the private
server selected identity. With an already encoded gzip, deflate or Brotli
album list it stopped before requesting the original. The signed Linux
.NET 3.0.4 worker downloaded it in all three cases.

The corrected Linux development worker negotiated each coding, read
the complete original and preserved its mapping. A second photo arrived
on the next launch. A third launch transferred neither again. Damaging
or truncating the follow-up search response preserved the existing photo
and mapping. A complete empty result and a confirmed trashed server ID
then removed it. The peer recorded identity requests for original bytes.
See the [trial](../tools/rust-qa/prototype/encoded_inventory.py) and the
two reports `current-negotiated.json` and `shipping-negotiated.json` in
`artifacts/rust/prototype/589014b/checks/encoded-album-response`.

The Ubuntu x64 package at `170eb55a` passed the same transfer and recovery
checks. GNOME Shell 51.1 then started the relocated editor against private
Immich 3.4.2. An original was published in a named album while both editor
sessions were closed. The new watcher read the album and asset IDs from the
gzip replies and fetched that original once. Immich also recorded the
pre-update photo and the new local arrival once each.
See `artifacts/rust/prototype/170eb55/checks/gnome-portable-compressed-session/result.json`
and `encoded-album-retained.json` in the same checks directory.

### Repair an existing chooser-selected folder in the GNOME Flatpak

The stock Documents portal refuses shared file locks on this host. In
the installed `6db0f777` editor the user could see the original folder
name but could not replace the grant path in the saved row. After granting
the Flatpak access to the single test directory, the `a9cc62d9` editor
let the user choose **Edit folder path manually** for that row. The edit
began with its stored grant. **Save and apply** accepted the original
absolute path and preserved the folder mode, album, filters and second
source. A neighboring host directory remained inaccessible.

Immich 3.4.2 received the independent photo before the repair and the
camera photo in the selected album after it. Both originals matched the
local bytes. The next ordinary launch reopened the same database and
uploaded neither file again. Uninstall preserved the profile. See
`artifacts/rust/prototype/a9cc62d/checks/gnome-flatpak-repair-existing-3/result.json`
and the comparison at
`artifacts/rust/prototype/6db0f77/checks/gnome-flatpak-repair-control-3/result.json`.

The installed editor also received an edit and four Ctrl+Z presses from
the private GNOME seat. Each undo retained or restored the stored portal
path. The displayed host label stayed out of the editable value until
the user entered it. See `gnome-flatpak-portal-undo-final/result.json`
under the `a9cc62d` checks (SHA-256
`22cfccd8fb481ef7dcb0848318fc48f3c3d84910588bb6af9b109b2af2ca94af`).

The host helper built from `5b3bf74e` opened a registered profile after
a direct update from the signed .NET 3.0.4 test installation to this
Flatpak. The desktop started from its GNOME login entry and uploaded the
next original. The returning .NET desktop read those transfers, added a
fourth original and reopened without a repeat upload. See
`artifacts/rust/prototype/a9cc62d/checks/gnome-direct-flatpak-handover/result.json`
(SHA-256 `301bc991f646084c96b1f580e1cdc1b30344cbe2ecea1065d9aa93d88c39c22f`).

A separate run updated the copy already imported into `6db0f777`. After
an interruption during the package transaction, the helper completed the
update to `a9cc62d9`. Its registered login opened that profile. The
returning .NET desktop reopened all five originals without another upload.
See `gnome-existing-flatpak-update-2/result.json` in the same checks
directory (SHA-256
`c76d41710a132382510c444b9133049691e9392a0fcac3ea028a45c466021b57`).

A network-isolated Ubuntu rebuild from a fresh extraction of the source
kit reproduced the `a9cc62d9` portable archive and Flatpak byte for byte.
The Flatpak reimported with OSTree commit
`fa95e8cb5a8493af45bf3292d0f5ff61a7d4f5b44a1432f97ff431f1c001d420`.
See `artifacts/rust/prototype/a9cc62d/offline/linux-current/clean-build/result.json`.

### Edits in recursive Linux upload-new folders at `201f47dc`

In the `6db0f777` Ubuntu package, a recursive source with 256 or 1,024
subdirectories lost native coverage. The signed .NET 3.0.4 worker observed
edits in the last subdirectory even when a write preserved the original
size and modification time. The old Rust package missed that write,
a permissions change and an explicit write of the existing timestamp.
Both workers found the three newly added files.

The extracted `201f47dc` Ubuntu package kept a kernel watch on the last
subdirectory at both sizes. It uploaded the same six originals as .NET,
with matching bytes and no repeats after restart. Reads, an unused write
handle and dropping a hard link outside the source produced no uploads.
The portable archive SHA-256 is
`ebe52633851920713934ecb3018aa559f635327d54bcaa6bd119d6b6c7ecf717`.
See `artifacts/rust/prototype/201f47d/checks/recursive-upload-new-256.json`,
`recursive-upload-new-1024.json` and `upload-new-in-place.json`.

The native debug worker held 4,096 kernel marks and 19 process file
descriptors with a 64-descriptor process limit. At 4,096 child directories
plus the root, one directory was outside the watch limit. A separate
injected quota failure kept existing registrations working and coverage
expanded when the test released quota. Moving a watched subtree outside
the source stopped its subsequent events from triggering an upload.
See `recursive-upload-new-native-controls/receipt.json` in the same checks
directory.

The same archive passed a portable update from `6db0f777` with the old
GNOME editor running. Disabled login startup stayed off. After enabling
it, GNOME Session started the relocated editor in the background. Its
worker reopened the original database (inode 342466). Private Immich 3.4.2
returned the original bytes for both the photo from before the update and
the new login upload. Each was sent once. See
`gnome-portable-session/result.json` (SHA-256
`4dbd27aa54a0bc14d88314e7ae1f4df9302b61707605108624c0d6d498f88a2e`).

### Installed GNOME update and registered login at `6db0f777`

GNOME Shell 51.1 updated the privately installed Flatpak from `d5d06cb0`
to `6db0f777`. The two uploads and one download kept their asset IDs
through restart. Ordinary uninstall retained the same profile and database.
The host Documents portal returned `ENOSYS` when the worker tried to lock
a fourth original in a chooser-granted folder. In a separate private
session with the lock-capable portal, the fourth original also arrived.
The results are `gnome-flatpak-update/result.json` and
`gnome-flatpak-update-locked/result.json` under
`artifacts/rust/prototype/6db0f77/checks`.
With the stock host portal, granting the application direct access to
one external directory allowed its upload. Its sibling stayed hidden.
The installed app reopened the saved folder after restart and ordinary
uninstall retained the profile. See `gnome-flatpak-folder-grant/result.json`.

The Linux x64 host helper from `edf5c22e` also switched the signed .NET
3.0.4 test installation directly to this Flatpak. Launching the GNOME
login entry selected the imported profile and uploaded a new original. After a
return to .NET, the signed worker read the transferred rows, added one
original and reopened all four without repeating an upload. The trial
also resumed an interrupted installation using the originally selected
signed commit. See `gnome-direct-flatpak-import-2/result.json` in the
same checks directory (SHA-256
`c7484c5deceb2bc1713b40b11b359b67b401132fe359634853a1deaec8f87f71`).

A second trial started with the .NET profile already imported into
`d5d06cb0`. After the update to `6db0f777`, the GNOME login entry
opened that copy again. The returning .NET desktop read its Rust
transfers and all five originals arrived once. See
`gnome-imported-flatpak-update/result.json` (SHA-256
`994178b7302be2882d81b5b4effa6a322514a8c280933897f3e1c49e2524bcc6`).

A network-isolated rebuild from a fresh extraction of the Linux source
kit reproduced both the portable archive and the installed Flatpak
byte for byte. The Flatpak SHA-256 is
`f3886cacf470ff6e66535539f5e40189b0795bac652e978585aaf03843e4c1e7`.
The rebuilt bundle reimported with OSTree commit
`3f228449cc03d221cfffeff60abf395dc57fa42923d0810fc8cc57002ddc4e89`.
See `artifacts/rust/prototype/6db0f77/offline/linux-current/clean-build/result.json`.

### Portable login from a new directory at `6db0f777`

GNOME Shell 51.1 reopened the profile from `40f2829a` after the old
program directory was removed. GIO and the generated systemd user unit
started the updated editor and worker. The database kept inode 281582.
Private Immich received the original photo and the two photos added at
successive background starts once each. With the old editor still open,
the new copy preserved disabled startup. After enabling it, opening the
update for the same profile retargeted the login entry. A separate .NET
import kept all four mappings and added a fifth at login. See
`artifacts/rust/prototype/6db0f77/checks/gnome-portable-relocation/result.json`,
`gnome-running-update/result.json` and `gnome-import-update/result.json`.
Two independent Ubuntu builds produced the same archive with SHA-256
`dfed7110386298523dd4cffef1633831ead38bf0d4eed2dfc6ff77a9f15fc024`.
Job Notebook completed its hidden job beside the product, reopened through
the tray and retained its setting on restart. See `linux-package-repeat.json`
and `gnome-job-notebook/result.json` in the same checks directory.

The GNOME 51.0 session manager also read the changed desktop entry itself
when opening a private Wayland session. Its application phase started the
updated editor in the background. The worker opened the same database
(inode 292519), uploaded a new original once and stayed active when the
editor was brought forward. Both server originals matched. This run began
at GNOME session initialization, after the display-manager login boundary.
See `gnome-native-session/result.json` and the run with the old editor
initially open, `gnome-native-session-active-old/result.json`, in the same
checks directory.

On local Windows Server 2025 x64 a new Explorer session started the editor
from `C:\ifw-ui\Portable Größe 50%=Fotos` after sign-out and sign-in.
The editor and worker both used the previous profile. The observer held
handles to Explorer, the editor and its worker across the upload and
compared the executable paths, creation times, parent processes and
complete profile argument. The five existing asset IDs survived. Immich
received `all-after-login.png` exactly once in `QA All`, taking the totals
from three uploads and two downloads to four uploads and two downloads.
The separate disabled-startup check and Job Notebook passed. The 3 GiB VM
shut down normally. See `windows-portable-update/verified.json` (SHA-256
`960ce7fccafa7e1ca9519a470ec9244b5eb85ba2e6cba7f8566bfec38321ae40`).
The native record is `windows-portable-update/native-com1-result.json`
and the independent server record is
`windows-portable-update/immich/attempt-1/login-server.json` in the same
checks directory. The two Windows archives matched SHA-256
`53fa0808f207b2d5c1ebc031c69f288641c7d3649094e9e0b2f504eb1de4b9be`.

### Switch a named mirror to another album containing the same photo

At `42b85db5`, GNOME's **Save and apply** retained the local photo when
its bidirectional folder changed from one Immich album to another that
already contained the same asset. The second launch kept the same inode,
bytes, SQLite row and transfer time. Both memberships survived. Immich
3.4.2 served the original twice, once for the first download and once for
the comparison. The switch and restart sent zero uploads or album writes.
See `artifacts/rust/prototype/42b85db/checks/gnome-album-selection/result.json`.

All 18 packaged Linux worker cases passed with the previous `40f2829a`
worker creating the first mapping. These include different same-name assets,
an identical replacement file, a temporary SQLite lock and an incomplete
remote inventory. The signed .NET 3.0.4 comparison confirmed that the
shipping worker reuses the asset ID for the shared photo. Rust keeps the
original mapping when the new album contains a different same-name asset.
See `42b85db/checks/album-selection-change.json` and
`40f2829/checks/album-selection-control/reference-summary.json` under
`artifacts/rust/prototype`. The later `6db0f777` Ubuntu package also passed
all 18 worker cases and the GNOME editor trial with the shared two-album
fixture.

On the local Windows Server 2025 x64 VM, the same `6db0f777` desktop
switched the saved mirror from **Original album** to **Second album**.
The first download, **Save and apply**, and a normal restart kept the
same NTFS file ID, original bytes and Immich asset ID. Immich served the
original once for download and once for comparison. Restart added no
original request, and the trial sent no upload or album mutation. The
3 GiB VM shut down normally. See
`artifacts/rust/prototype/6db0f77/checks/windows-album-selection/verified.json`
(SHA-256 `2b45b93388c5b08babd30740e7f408825a0dee6965277f97caebebf892b1db63`).

The separate WARP editor and combined x64 executable compiled at
`77f4e4d3` after the audit accepted the typed album settings source.
Local inspection verified both executables, their imports and compiler
inputs. See `artifacts/rust/prototype/6db0f77/warp-77f4e4d3/checks/windows-ordinary-combined.json`.
[Windows build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48658994704/job/149554478823).

### Portable login from a new directory at `40f2829a`

On GNOME Shell 51.1 the update from `b37c2c1d` reopened the same profile
after removal of the old program directory. GIO and the generated systemd
user service each launched the new editor and worker. The database kept
inode 186516, including with literal shell characters in both paths.
Immich 3.4.2 received the photo before the update and the two photos added
at successive background starts exactly once each. A separate registered
.NET profile kept its four mappings, then added a fifth. Opening the new
copy beside the old editor kept disabled login startup off. After enabling
startup, a background start or opening a different profile left the original
registration in place. Opening the new copy for the same profile updated it.
See `artifacts/rust/prototype/40f2829/checks/gnome-portable-relocation/result.json`,
`gnome-import-update-2/result.json` and `gnome-running-update/result.json`.
Job Notebook completed its hidden job beside the product, reopened through
the tray and retained its setting on restart (`gnome-job-notebook/result.json`).
The two Ubuntu archives matched SHA-256
`defd56a8404531818439010870bfbf3265a0159e579d97f79b3dcec89762185c`.

On the local Windows Server 2025 x64 VM, the same update kept disabled
login startup off. With startup enabled, the new Explorer process after
sign-out and sign-in launched the relocated editor from
`C:\ifw-ui\Portable Größe 50%=Fotos`. Its worker selected the previous
profile with all five asset IDs. Immich returned the exact sixth photo
from `QA All`. Uploads rose from three to four and downloads stayed at
two. Job Notebook passed in the same standard account. The 3 GiB VM shut
down normally. Windows had reused a worker PID in the first attempt. The
repeated trial identified processes by PID and creation time, with its own
private profile and server. See
`artifacts/rust/prototype/40f2829/checks/windows-portable-update/verified.json`
(SHA-256 `83c59095816c976b325bfa555c9a141260cc15c52a572d00f71237bc5fee4721`).
The two Windows archives matched SHA-256
`1262c2e8233775062990484911a445f8e08e64e0a35d1fcaaf314c8a07949bde`.

### Portable login from a new directory at `b37c2c1d`

On GNOME Shell 51.1 the portable update from `233e8242` reopened the
original profile after the old program directory had been removed. GIO
and the generated systemd user unit started the new editor and its sibling
worker. The database kept inode 132656 in both launches. Private Immich
received one photo before the update and one after each login. All three
originals matched and each was sent once. In a separate run the new
editor reopened a registered .NET import with its four existing mappings
and added a fifth in the background. Job Notebook also kept its setting
and completed its hidden job beside the product.

With the old editor still running, a foreground launch of the new copy
kept disabled login startup off. After startup was enabled, only a
foreground launch for the same profile changed the registration. The
next login used the new directory and sent one new photo. See
`gnome-running-update/result.json` in the checks directory below.

The two Ubuntu package builds matched SHA-256
`46a06af35177a91023932c9da072c8013003b19f6ec8f8fd572736d94e3031d8`.
See `artifacts/rust/prototype/b37c2c1/checks/gnome-portable-relocation/result.json`,
`gnome-import-update-2/result.json` and `gnome-job-notebook/result.json` in
the same checks directory.

On the local Windows Server 2025 x64 VM, opening the same update with
login startup disabled left the Startup folder without a product shortcut.
With startup enabled, a real sign-out and sign-in started the new editor
from `C:\ifw-ui\Portable Größe 50%=Fotos` under the new Explorer process.
Its worker reopened the same profile with all five asset IDs. Immich
returned the exact original for a sixth photo. Uploads increased from
three to four and downloads stayed at two. Job Notebook passed and the
3 GiB VM shut down normally. The two Windows ZIPs matched SHA-256
`655657102e81d27d7754afea131e8f0c1ac974511ec108c4913cba5d136acd16`.
See `artifacts/rust/prototype/b37c2c1/checks/windows-portable-update/verified.json`
(SHA-256 `2090c88208b766ffad5a9d5a7877ea054b695fd549df827161ceb211d3c81291`).

### Portable login from a new directory at `233e8242`

The local Windows Server 2025 x64 VM updated from `d5d06cb0`. With
startup disabled the new copy kept the Startup folder free of a product
shortcut. With startup enabled the shortcut retained its original profile
argument and selected the editor in `Portable Größe 50%=Fotos` as its
target and that directory as its working directory. After a real sign-out
and sign-in, Explorer started that editor. Its sibling worker reopened all
five asset IDs and the prior account time. Private Immich confirmed the
sixth photo's exact bytes and membership in `QA All`. The totals went from
three uploads and two downloads to four uploads and two downloads.
Job Notebook passed and the 3 GiB VM shut down normally. The two Windows
package builds matched SHA-256
`97a879fbb413086e4b256a432116c16b4948fb49632d7a106032dd384bcc547f`.
See `artifacts/rust/prototype/233e824/checks/windows-portable-update/verified.json`
(SHA-256 `40bdb40588ea30814e2451a3665dceebe890e7ea4c5d8b51d117a4a25265c32b`).

GNOME Shell 51.1 reopened a private profile after the portable update from
`d5d06cb0`. The old program directory was removed before the first launch
of the new editor. GIO and the generated systemd user service each started
both executables from the new directory with the original profile database
(inode 25080). The program and profile paths contained literal shell
characters. Private Immich 3.4.2 received one photo before the update and
one after each of the two background starts. All three original files
matched byte for byte and each was uploaded once. See
`artifacts/rust/prototype/233e824/checks/gnome-portable-relocation/result.json`
(SHA-256 `935b1efa9a9e44be134e1a24f5eb1050e16155c3165117c5237d431a545993c9`).

A second GNOME run reopened a registered .NET import from the new directory.
The login command retained the original profile token. The editor reopened
the database containing the three imported mappings and the pre-update
photo. The watcher then uploaded one new photo in the background. See
`gnome-portable-import-update/result.json` in the same checks directory
(SHA-256 `dd65cd53071648e9460720f56c278d0b61fa2d374a06be9d4b35cf741635ca1d`).

Opening the new program without arguments after removal of the old one
reopened the default database (inode 60001). When the old editor was
still running, opening the update kept disabled startup off. After
enabling startup, only a foreground launch for the same profile retargeted
the entry. The next login transferred one new original. See
`gnome-portable-default-removed-update/result.json` and
`gnome-portable-running-update/result.json` in the same checks directory.
The repeated Ubuntu build produced the same portable archive (SHA-256
`1bfe025861b3232a71ba38282ba112f0891717b922a9b2a008a2552c114051c9`).
Job Notebook completed its hidden job and reopened its saved setting.
Quitting the notebook left the product running in the same GNOME session.
See `gnome-job-notebook/result.json` in that directory.

### Replacement of an existing file in Upload new files

On Linux x64 the signed 3.0.4 watcher and the Rust package at
`3a7713c7` each uploaded the replacement of an unmapped baseline file
while monitoring was active. Its path, four-byte length and modification
time were the same. Its inode and contents changed. Both watchers also
uploaded the control photo, retained both mappings and sent neither file
again after restart. The previous Rust package at `d5d06cb0` uploaded
only the control. See
`artifacts/rust/prototype/3a7713c/checks/upload-new-replacement/packaged-comparison.json`
(SHA-256 `0be36012709dc99b38e958ea72f0337638dd529d001bb13796e5f6c20e0cf630`).

On the local Windows x64 guest the `4b670043` portable worker uploaded
the replacement with its new NTFS file ID, equal size and restored time.
It also uploaded the control photo. Both mappings survived restart with
zero repeated requests. See `artifacts/rust/prototype/4b67004/checks/windows-service-portable/native-ntfs-upload-new.json`
(SHA-256 `5a777dfff05dc5a1c01601a1f419d181f234af6ad8b29b61cad1f082212e36bc`).

On Linux, the signed 3.0.4 watcher also uploaded a baseline photo edited
in place with the original inode, size and mtime. It uploaded a second
photo after chmod and a third after its mtime was explicitly set to the
same value. Rust at `3a7713c7` missed all three. Both workers skipped a
read, an open for writing without a write, and removal of a hard link
outside the watched directory. Both accepted new photos and preserved the
committed rows through restart. Two native runs used the signed assemblies
and the packaged Rust worker. See
`artifacts/rust/prototype/3a7713c/checks/upload-new-in-place/signed-comparison-repeat.json`
(SHA-256 `3cba2e8655dea8c1c54d07b2d1edc61dde5f15d3691e99f5f56af3ca6675596a`).

Linux at `40f2829a` matched the signed worker on those edits and controls.
It also retained an edit immediately before Stop, one during the first
inventory of another source and one after a parent directory replacement.
The next start uploaded each eligible original once. See
`artifacts/rust/prototype/3a7713c/checks/upload-new-in-place/retained-with-boundaries.json`
(SHA-256 `8a8164af6cbf0f843c2f29b669660ee27259d24f539d9cd33069a30af22a3d2a`).

The worker extracted from the `40f2829a` Ubuntu release archive repeated
the comparison with the signed .NET 3.0.4 worker. Both uploaded the same
six originals, skipped the three negative controls and sent zero repeat
requests on restart. The extracted worker also passed all three Stop
runs, the two-source startup and the parent-directory replacement. See
`artifacts/rust/prototype/40f2829/checks/upload-new-in-place-linux/result.json`
(SHA-256 `2743f48dc444baaf60c2fdc8bacf20bbd5fafe46bc562318c8b65dc418950a07`).
The Linux workspace passed 518 tests, including all 69 filesystem tests
under a separate UID. Four other tests were explicitly ignored.

On local Windows Server 2025 x64, the packaged `40f2829a` worker and
the shipping 3.0.4 MSI worker uploaded the same edited NTFS original with
its file ID, size and timestamp retained. Both accepted five files before
restart and one new file after restart. Each retained six mappings and
sent zero repeat uploads. See
`artifacts/rust/prototype/40f2829/checks/windows-ntfs-in-place/native-ntfs-upload-new-in-place.json`
(SHA-256 `e3deb7f42ccd86baae5204f46310a96f09bc469e359c0376f218f09ff80f3b66`).

### Windows 1.6.3 service import with an untouched default profile

In the local standard-user trial, the portable `d5d06cb0` worker
refused to select the service import after confirming the old profile
and its permissions. It reported “An independent Rust profile appeared
before handover.” The original settings and permissions survived.
`233e8242` rechecks the held default profile before publishing the import.
The later `c0482ebd` change also reserves the default profile name during
desktop startup and checks imported media and file-log destinations.
The earlier portable refusal is recorded at
`artifacts/rust/prototype/d5d06cb/checks/windows-service-portable/verified-product-refusal.json`.

The installed `d5d06cb0` control reproduced the same refusal after the
original 1.6.3 service had uploaded a photo over HTTPS to its configured
album. MSI rollback and the subsequent commit completed before the user
import. The 3 GiB VM shut down normally. See
`windows-service-connected-3/installation.json` in the same checks directory.

The private MSI successor at `4b670043` passed this connected upgrade
on the local 3 GiB Windows Server 2025 x64 guest. The standard account
kept its untouched Rust default and selected the service import. The
original 1.6.3 service had uploaded `service-original.png`; Rust added
`windows-camera.png` to the same album. The server returned both original
byte streams. After a second ordinary launch the two asset IDs, NTFS
identities and saved account time matched, with no further upload. The
installer rolled back once before the successful upgrade. Its final
uninstall, private CA cleanup and normal guest shutdown completed. See
`artifacts/rust/prototype/4b67004/checks/windows-service-connected-2/verified.json`
(SHA-256 `35b66e8b9a0ba34924fbe489dc0126aabb976aaa55c6d0d0252027aea16d18b7`).

The direct portable `4b670043` trial also passed on a fresh local x64
guest. While the 1.6.3 service was registered the migration was refused.
After removal, restoring the original ProgramData permissions allowed the
standard account to import the service settings. Its other default profile
stayed intact. The portable editor reopened the import in two ordinary
launches with one new upload, the same saved account time and no repeated
transfer. The guest shut down normally. See
`artifacts/rust/prototype/4b67004/checks/windows-service-portable/verified.json`
(SHA-256 `72324e0f2bc330633a52eefaea2db2150ed4210068e03250e5e5e2e8453fc0ca`).

The follow-up review found two issues in the service migration path.
`dc71b84d` derives the protected default directory from the original
claim across later WPF imports. `9c6c81e1` lets an open standard editor
acknowledge a previously completed migration without authorizing a new one.
The source review confirmed both corrections. The Linux workspace passed
507 tests, with four explicitly ignored. The 32 filesystem unit tests ran
under a separate UID with available inotify quota. See
`artifacts/rust/prototype/9c6c81e/checks/workspace-tests`.

At `40f2829a` the local x64 guest ran the same standard account in an
active console and a connected RDP session. With the console editor open,
the portable import of the retired 1.6.3 service from RDP exited with code
1 and preserved the profile and startup links. After the console editor
closed, the import and its repeat both exited with code 0. Private Immich
received the original once and the worker reopened the same mapping after
restart. Windows shut down normally. See
`artifacts/rust/prototype/40f2829/checks/windows-service-portable-rdp-2/verified.json`
(SHA-256 `bfdd9598a0ac7254b7a5125bc7ccc8b857e9393a1cb5686c4b8c7f3e882aff28`).

A separate GNOME regression trial at `9c6c81e1` reopened the ordinary
second import after the signed 3.0.4 desktop had added a third photo.
The first Rust scan counted three unchanged mappings, the old login entry
was refused, and the next arrival produced a fourth mapping. See
`artifacts/rust/prototype/9c6c81e/checks/gnome-guided-second-import/result.json`
(SHA-256 `4640580a62995ca54bdbb3f991bace054a158dd97c4194133e58b2439d2e01ec`).

### Installed GNOME update at `d5d06cb0`

In a private GNOME Shell 51.1 session, the update from `1311dc8c` to
`d5d06cb0` reopened the same configuration and SQLite database (inode
481). Immich 3.4.2 received one photo before the update and one after it.
The mirror downloaded a third original. The three IDs and bytes matched
after restart. Uninstall preserved the profile. For a fourth photo selected
through the stock Documents portal, the worker reported the unavailable
shared file lock and left the original in place.
See `artifacts/rust/prototype/d5d06cb/checks/gnome-flatpak-update/result.json`
(SHA-256 `ac4986bdf6ed9227a4ba5874cb6c35303dcd684eae706d74f3781d94d2476e5c`).

With the previously tested lock-capable portal bound inside a separate
GNOME session, the same packages also transferred the external photo.
Immich confirmed the bytes for all three uploads, the mirror downloaded
one original and the restart retained all four IDs without another
transfer. See `gnome-flatpak-update-locked/result.json` in the same checks
directory (SHA-256 `b384ec3bc23ef2412a35689e9cf80a6f0cb56c959c8e46bc3ddf3963b5fd15ea`).

The stock GNOME setup also uploaded from one explicitly granted external
directory. The adjacent directory stayed inaccessible. The editor reopened
the saved path and did not repeat the upload. See
`gnome-flatpak-single-folder/result.json` in the same checks directory
(SHA-256 `41dd738b56a85a46c9898ab0d09747b80dc62593d8690489a92de59f145df0b3`).

For a profile imported from the signed .NET 3.0.4 Flatpak, the old host
helper refused the new package before switching the installation. Helper
`f7b404a9` checked the signed private origin and authorized the exact
`d5d06cb0` worker. The private x64 desktop trial started with the .NET
profile imported into `a75c82dc`, then updated through `1311dc8c`.
The final package retained the database identity and the login profile
selection. Its ordinary launch and restart retained four mappings. The
login launch added a fifth. Signed .NET reopened all five with the Rust
transfer time and uploaded a sixth photo. The peer received each photo
once, including across the final .NET restart. See
`gnome-flatpak-import-confirmed-update-2/result.json` in the same checks
directory (SHA-256 `ca52197aaaec10aebeeee580aba7f34382c509b761e07264ea285c6fde336743`).

The Linux x64 host helper from `27b98e9c` also switched straight from
signed .NET 3.0.4 to `d5d06cb0`. In a private installed-desktop trial,
the helper was stopped after Flatpak committed the package and before it
confirmed the profile. The signed origin then advertised the older
`a75c82dc` package. With the original signature unavailable, the helper
refused to finish. Restoring it allowed the helper to confirm the
originally selected `d5d06cb0`. A changed origin URL also prevented the
donor from being parked. The new editor imported the original profile.
Its normal launch and login transferred one new photo each. Signed .NET
reopened all three mappings, uploaded a fourth original and restarted
without another upload. See `gnome-direct-flatpak-27b98e9/result.json`
in the same checks directory (SHA-256
`4668e0fd22c181d0ce4f2b136f996b0501de6847c4714cf0bb070144ef6b42b5`).

A fresh uninterrupted switch gave the same four uploads. Restarting Rust
showed two unchanged originals. After the login upload, the next start
showed three unchanged originals. The helper SHA-256 is
`8e894fb67d5d85e187dfd51af0589b4594932d7762ced0284046a267e90daa71`.
See `gnome-direct-flatpak-27b98e9-normal/result.json` in the same checks
directory (SHA-256 `b3c6bee6d9cdf551699e1ec2f70d58ad1cf4f633d0db0ac0d38b9687a08268a4`).

The same helper reopened the profile using the original authorizations
issued by `418e5113` and `13e470e9`. The two installed updates, login
launch and return to signed .NET completed with six photos and six uploads.
See `gnome-direct-host-27b98e9-historical-grants/result.json` in the same
directory (SHA-256 `4dc408d3c99d3b3c8054bd9be8a8ad1c2bb993b0f46736037ea59ce0603ab048`).

A clean offline build on Linux x64 reproduced both tested packages from
source kit `67ac9fd789d0679640375f855b17f76e371be188dcf1c6af1cc062afc75343a3`.
All eight members and the complete 29,781,680-byte portable tar matched.
The rebuilt Flatpak matched SHA-256
`6af766e9060aa30c8767ed583f520e06045991c8d38d1d1bb271c97e83de1ba6`
and imported the original OSTree commit
`33e9016ba963a9f051306e394189cd14f980b66ac496ca4002e7e05ba4dad769`.
See `artifacts/rust/prototype/d5d06cb/offline/linux-current/clean-build/result.json`
(SHA-256 `fdf22231bd8395d7a3e2b65628e519d2b14dab6cee8a517389c3c84a86b281d7`).

### Portable login from a new directory at `d5d06cb0`

The local Windows Server 2025 x64 VM updated from `1869f8e1`. After a
real sign-out and sign-in, Explorer started the editor in
`Portable Größe 50%=Fotos`. The worker in that directory opened the
original profile. Its five asset IDs and last transfer time matched the
previous session. Opening the update with startup disabled had kept the
shortcut absent and the original watcher running. Job Notebook passed
and the 3 GiB VM shut down normally. The Windows ZIP SHA-256 is
`4b6c2ee1e0c6c39a52749092dedba1ccccca024737ac5efa81b4be4ae4113d88`.
See `artifacts/rust/prototype/d5d06cb/checks/windows-portable-update/verified-signin.json`
(SHA-256 `4fb90d105991a9161d3bb0108910ee7a421ad40982d3193c98fccbf1072c6a8f`).

The same private Immich server stayed online across the second sign-in.
It observed three uploads and two downloads before the new photo, then
four uploads and two downloads after the new worker mapped the sixth
original in the existing album. The server receipt is
`immich/attempt-1/login-server.json` in the same directory (SHA-256
`407fc91834b27fc81f43129750ee6527547bb9661a335e776f9a978c0cd46b03`).
The guest's PowerShell observer returned an empty child exit status,
so this attempt retained the separate sign-in and server reports.

The repeat on a fresh Windows VM retained the observer process handle.
After the second Explorer login, independent guest and server reports
agreed on all five previous IDs and the original transfer time. The
guest recorded the new file's NTFS identity (844424930287326). The host
read the original bytes back from Immich and confirmed the matching
sixth asset ID in `QA All`. The counters rose from three uploads and
two downloads to four uploads and two downloads. The observer exited
with status 0, and Windows shut down normally. See
`artifacts/rust/prototype/d5d06cb/checks/windows-portable-update-2/verified.json`
(SHA-256 `dcd68c9edb4ec980f1e78f22690ec5990ea9671109e32c014bd6b9da39f44d7e`).

On GNOME the explicit test profile kept the same database (inode 1306126) when
updating from `1869f8e1`. The old program directory was removed before
the new editor opened. In a fresh GNOME Shell 51.1 session, both GIO and
the generated systemd user service started the new editor and worker
with that profile. Private Immich 3.4.2 received the pre-update photo
and one new photo at each background launch. The three originals matched
their local bytes and each had one upload. The Linux archive SHA-256 is
`53fb9fecbf44c8bbcdd9d427a1856a34c8b1f6643da1533878eba860524e120a`.
See `artifacts/rust/prototype/d5d06cb/checks/gnome-portable-relocation/result.json`
(SHA-256 `8a8e61cf0bf83efc9f0c3dc6e755d267bfd7239f11d9473a7d9df2fa93e75ab0`).

Opening the GNOME update without profile arguments after removing the
old program directory reopened the default database (inode 1333083).
It retained the pre-update photo and uploaded one new photo at login.
See `gnome-portable-default-removed-update/result.json` in the same checks
directory (SHA-256 `5233de2ba99b6ff095f5b0ca7e544224d6bcc98cb4ca9a6da294ba15317e6830`).

The same update reopened a registered .NET import with its original
selection token. The desktop and worker kept the same database, including
the three imported mappings and one photo uploaded from the old version.
After login the new version uploaded one more photo. Both new photos
arrived once. See `gnome-portable-import-update/result.json` in the same
checks directory (SHA-256
`82b7d278d057f7e97d800f1952507ce7266b0ab322e7ac2f3615de46f29ef429`).
The guided handover with the signed 3.0.4 Flatpak also passed on this
package. See `gnome-guided-handover/result.json` (SHA-256
`f8c47264b1ac2632303ec9ff5244198616ffb4d57662aadb191a2172e916cd4d`).

Opening the update while the old GNOME editor was running kept a disabled
login entry off. After enabling startup, a foreground launch for the
matching profile updated the entry. A background launch and a launch for
another profile preserved the existing selection. See
`gnome-portable-running-update/result.json` (SHA-256
`479855269e28cd3adf6ea1723f95435dad0bdbb2cd4ac63c1cc12e487accc18e`).
An independent Ubuntu build produced the same archive. In GNOME,
Job Notebook completed its hidden job, reopened through the tray and
retained its setting after restart. Quitting the notebook left the
product running. See `gnome-job-notebook/verified.json` (SHA-256
`79977a1529e72d024ce758c7bed4b65e0d607bfc7097dca980d799c16007a1ed`).

### IPv6 connections using a saved interface index

The `10129734` Ubuntu x64 package reopened profiles containing the
numeric scopes `%3`, `%003`, `%5` and `%005`. Two private links served
the same IPv6 address and port. With the interface names exchanged, each
scope reached its original peer. Over HTTP and HTTPS the Rust worker and
the signed .NET 3.0.4 connection action made the same twelve requests.
Each profile uploaded one original, retained its mapping on the next
start and left the other link idle. Unknown indices sent no requests.
The existing named-interface cases passed with the same package.
The Windows network comparison remains open.
[Reproduction](../tools/rust-qa/prototype/README.md#reach-an-ipv6-link-local-server-on-a-named-linux-interface).

The first compiler assessments on `d5d06cb0` rejected the changed
connector source against the previous dependency inventory. At
`f3984084`, offline reconstruction checked the previous and current
inventories across all four targets. The sole source difference was
`hyper-util/src/client/legacy/connect/dns.rs`. All package versions,
selected features, notices and upstream archives matched. With the new
source hashes pinned, the four transport and ordinary-editor graph
checks passed. See `d5d06cb/checks/realtime-graph-review/combined-verified.json`
under `artifacts/rust/prototype` (SHA-256
`904ea0f17b042154bfe68b3a94bdd21a737511ae6566cf97504b6b67d164412b`).
On the subsequent push `09763120`, GitHub reported an internal startup
error before it assigned a runner to the
[Ubuntu editor](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47900643690)
or [Windows tray compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47900643710).

With the same worker still running and its first TCP connection closed,
both indices reached their original peer again after a second exchange
of the interface names. Each HTTP and HTTPS upload returned 201, the
other peer received no request, and the next worker process reopened the
mapping without a second upload. See `live-watch-http.json` and
`live-watch-https.json` beside the archived connection results.

The Linux archive SHA-256 is `75416b145243e8205bc8ddf341acb8aa2060a3d7677cf18b9715cf96b1c6655f`.
See `artifacts/rust/prototype/1012973/checks/ipv6-link-local/verified.json`
(SHA-256 `21d005a5c0d4cf052dbf91b929bcfffcca254f5601b866ed8dcc054c5471ed85`).
The ordinary GNOME editor also passed first launch against a separate
private Immich 3.4.2 server over HTTPS. The untrusted issuer received no
HTTP request. After the test CA was trusted the server returned the
uploaded original, and reopening the editor found one unchanged photo.
See `artifacts/rust/prototype/1012973/checks/gnome-https-first/result.json`
(SHA-256 `c0976245311d23759fd3a4f6d1a1e6a52b5c05e0640f34a65ef6dd58ffe5bc09`).

### Offline Windows x64 build from the `6dc70469` source kit

A standard user in a disconnected 3 GiB Windows Server 2025 guest
compiled the starter, editor and worker. The starter matched the portable
package byte for byte. The editor and worker contained identical code
fragments at different addresses, and their file hashes differed. The
comparison stopped before creating the ZIP. Windows shut down normally.
The [binary comparison and original compiler receipts](../tools/rust-qa/prototype/offline/windows/native-guest.md#result-for-revision-6dc70469)
record the remaining work to identify the first different linker input.

On Linux, a capture of the full Windows x64 editor link reproduced that
build's executable byte for byte. Swapping the order of the unchanged
`desktop-tray` and `safe-fs` libraries changed the executable. Restoring
their order restored its original SHA-256. The two historical Windows
builds retained no such captures, so the cause of their difference remains
open. [Reproduction and input comparison](../tools/rust-qa/prototype/offline/windows/coff-inputs.md).

Comparing the archived `6dc70469` binaries with their native rebuild
found that the byte length of each program's executable code section
matched. Individual code ranges appeared in a different order. A
control compiled two crates in different physical checkout and build
directories. The same logical path mappings produced identical libraries
and executable in that control. The original and rebuilt Cargo
unit lists and linker versions also agreed. See
`artifacts/rust/prototype/589014b/checks/windows-rebuild-diagnosis/verified.json`.

### GNOME login after moving the `3b70decd` portable update

After removal of the `2c104c74` program directory, the new editor updated
the enabled login entry for the existing explicit profile. GNOME Shell
51.1 launched the new editor and worker through GIO and through the
generated systemd user service. Both reopened the original database
(inode 1256118), including when the program and profile paths contained
spaces, quotes and literal shell characters. Private Immich 3.4.2 received
the pre-update photo and one new photo at each background launch. Each of
the three originals matched its local bytes and appeared once. The archive
SHA-256 is `78f92ac448bc797a0521eb01d11a9a4c33e66f11eb621daa0cbfab73e8ef61b1`.
See `artifacts/rust/prototype/3b70dec/checks/gnome-portable-relocation/result.json`
(SHA-256 `21b40549ed43c86cbd3a92c3d98a665b0621102a72617f19cda7e74c60179786`).
The [local Windows sign-in](#portable-login-from-a-new-directory-at-1869f8e1)
verified the move from `6dc70469` to `1869f8e1`.

The GNOME update also reopened a registered .NET import after its old
program directory was removed. The login command kept the import token
and opened the same database. All three inherited mappings and both
photos added around the update were present. Immich received the two
new photos once each. See
`artifacts/rust/prototype/3b70dec/checks/gnome-portable-import-update/result.json`
(SHA-256 `5026543798fcc87c131452ebfd3b9c859e09a1dfee1e4bcb06504be3bc18726e`).

The same Linux archive passed the guided switch from the signed 3.0.4
Flatpak. Ordinary foreground and background starts reopened the imported
profile. The private API peer received each of the two photos once, and
the returning .NET desktop read both committed asset IDs and transfer times.
The importer refused a configured source missing its database and one
containing a quarantined database. See
`artifacts/rust/prototype/3b70dec/checks/gnome-guided-handover/result.json`
(SHA-256 `0142547ee9f6ce02eb4a8b33cf2112dcce2821ba496fed26d71c9d16a8573097`).

### Linux IPv6 link-local addresses on a named interface

The `2c104c74` Ubuntu x64 portable worker opened saved profiles for two
interfaces serving the same IPv6 link-local address and port. Over both
HTTP and HTTPS, each interface received the same twelve access-check
requests as the signed 3.0.4 Flatpak. Each profile uploaded one original
and reopened its mapping without sending the file again. The other
interface and the configured proxy received no requests. An untrusted TLS
issuer received no HTTP request. The later
[numeric-index comparison](#ipv6-connections-using-a-saved-interface-index)
covers saved Linux indices.
[Reproduction with two interfaces](../tools/rust-qa/prototype/README.md#reach-an-ipv6-link-local-server-on-a-named-linux-interface).
The Linux archive SHA-256 is `ecc2152971144f795b47bdd5fe0092f964f88b9d8bc155b61d1ae883e42f8332`.
See `artifacts/rust/prototype/2c104c7/checks/ipv6-link-local/verified.json`
(SHA-256 `b465da888fcb897ad93c0576d40a8080c25312186ddc3a1110a7430677935356`).

The ordinary GNOME Shell 51.1 editor from that archive also passed first
launch against private Immich 3.4.2. With the HTTP exception off, the
unknown issuer saw no HTTP request. After trusting the test CA in the
private session, the editor uploaded the original. The next launch showed
one unchanged file and zero uploads or downloads. See
`artifacts/rust/prototype/2c104c7/checks/gnome-https-first/result.json`
(SHA-256 `d9d6714f790124dd51c4156340ecd2be5f348ccfa3c20af4f8192822420c6a55`).

### GNOME login after moving the `2c104c74` portable update

After the `1869f8e1` program directory was removed, opening the new package
once with the existing profile updated its login entry. GNOME Shell 51.1
then started the editor and its worker from the new directory via both GIO
and the generated systemd user service. Both paths reopened the original
SQLite database (inode 1231027). Private Immich 3.4.2 received the pre-update
photo once and one new photo at each background start. All three original
files matched their saved asset IDs and bytes. The local Windows x64 result
for the preceding package pair is recorded below. See
`artifacts/rust/prototype/2c104c7/checks/gnome-portable-relocation/result.json`
(SHA-256 `2211da05c69f9a289a7cc0786f41191852743d7ba76878d8fdb2a8633623328b`).

### Portable login from a new directory at `1869f8e1`

The local Windows Server 2025 x64 VM updated from `6dc70469` to `1869f8e1`.
After an actual sign-out and sign-in, the new Explorer process started
`immich-folder-watch.exe` from `Portable Größe 50%=Fotos`. The shortcut's
working directory matched the new folder. The worker from that folder
reopened the original NTFS profile with the same five asset IDs and last
transfer time. Private Immich counted three uploads and two downloads
before and after restart. With startup disabled, opening the update left
the setting off and the shortcut absent. Job Notebook passed and the
3 GiB VM shut down normally. The Windows ZIP has SHA-256
`696abbaca2d10cb875bfe5c0f98c180651f591e5aed3f52d503bb3797358805c`.
See `artifacts/rust/prototype/1869f8e/checks/windows-portable-update/verified.json`
(SHA-256 `397cf286194292d94c10bbd910052b1128dcbdd304be29450e8c6199ca8c86ea`).

GNOME Shell 51.1 reopened an explicit profile after updating from
`6dc70469` and removing the old program directory. GIO and the generated
systemd user service each started the new editor and worker with the same
profile argument and SQLite inode (1177942). Private Immich 3.4.2 received
one original before the update and one at each background start. All three
matched the local bytes. The Linux archive has SHA-256
`42bd09e7105f679a4befb18787a3bdd37dd4cb3b84cbc12d10f3ede169b57ca4`.
See `artifacts/rust/prototype/1869f8e/checks/gnome-portable-relocation/result.json`
(SHA-256 `0801926e049bb3c0e8bc24eb07f298647ae47bdf80676cefec01f15ce581e12e`).

Opening the update while the previous GNOME editor was running kept disabled
startup off. Once enabled, the entry changed only when the new copy opened
the matching profile in the foreground. In a separate run, opening a
registered .NET import retained its original selection and database. All
three inherited mappings and the two photos added before and after the
update were present on restart. See `gnome-portable-running-update/result.json`
(SHA-256 `e31fd96fc00fbd5a96b01f4c3333b8e7f90f7010ba171fbe3a5599e479c33e4e`)
and `gnome-portable-import-update/result.json` (SHA-256
`b2c087c92edaa9a3a4cd5e1f01f3a87feb57ae3de9b629c2be9fc86702d3514a`) in the same checks directory.

With the GNOME default profile, opening the new copy without arguments after
removing the old program directory preserved the database inode and both
photos across login. See `gnome-portable-default-removed-update/result.json`
(SHA-256 `d78b040dc7679ca1839f4ad581faaf346cef282a6bbe2637c061d75b11c1ab4c`).

A second Ubuntu build produced the same complete archive. Job Notebook ran
beside the extracted editor in a private GNOME session. Its job finished
while hidden, the tray opened the correct notebook, and its saved setting
survived restart. Quitting the notebook left the product running. See
`gnome-consumer/verified.json` (SHA-256
`96886c4d23aaa98eec485358c0ec624860075a4aaf3fc2e2ad37e315605c6887`).

### From the original Windows 1.6.3 service to the published 3.0.4 desktop

The local 3 GiB Windows Server 2025 x64 VM installed both published MSIs.
The 3.0.4 major upgrade removed the 1.6.3 service and retained its 682-byte
test configuration in ProgramData with the same NTFS file ID and SHA-256.
Both the standard desktop account and LocalSystem still had empty user
configuration and Startup destinations. An explicit `--migrate-legacy-user`
under the standard account copied the YAML byte for byte and registered WPF
with `--autostart`. A second call with a different user YAML preserved that
file's contents and NTFS identity and restored the missing shortcut. WPF
uninstall retained the original ProgramData file. The guest shut down normally.
See `artifacts/rust/prototype/6dc7046/checks/windows-service-migration-reference/verified.json`
(SHA-256 `6e69f87d79df65e5748681a9a50a960a92f7fcc36438033d4cd8f8818e83d15a`).

Windows reported `NotSigned` for both MSIs and the installed WPF executable.
The 3.0.4 release MSI has four custom actions. The service migration and
cleanup actions in the tagged WiX fragment are absent from its action tables.
See `artifacts/rust/legacy-service/1.6.3/wpf-upgrade-tables.json` (SHA-256
`9c4e26c7bb83560ad0655e39a801871c64ab4ab3a748e492dbf8da5ce730604b`).
The service start attempt returned 1053 with the offline test configuration.
The native observations cover a stopped service and both WPF user destinations.

In the separate private Rust MSI trial at `02211ab1`, the released service
logged that it could not reach the deliberately offline Immich endpoint.
The installed Rust editor then refused the service upgrade receipt in the
standard account, before copying the service settings or starting the
transfer test. See `artifacts/rust/prototype/02211ab/checks/windows-service-successor/observer-failure-1.json`
(SHA-256 `d75913944ebdd13779dde955873291730c47db08e1f83b5a199ffde3548e1370`).
Windows returned a capacity of 50 UTF-16 code units for the expected permission
string, whose actual length was 47. The original comparison included bytes
after its terminator. See `native-build/receipt-length-diagnostic.json`
(SHA-256 `263135b90536132765cf52baf9763c01a8a5dc0b98619694d8ec54be2ea0d2a7`).

### From the offline Windows 1.6.3 service to the installed Rust successor

The private `8823dadd` MSI passed this switch in a 3 GiB Windows Server
2025 x64 VM. During startup the original service logged that its configured
Immich server was unreachable and stopped with error 1053. Its 682-byte
ProgramData YAML retained its NTFS identity and contents through rollback,
successful replacement and uninstall. The installer refused the switch
before the standard user made a separate, byte-identical recovery copy.
An intentional MSI failure restored the original service registration.

After the successful replacement, the same standard desktop user ran
`--migrate-legacy-user` twice. Two ordinary editor launches selected the
imported profile. Its login shortcut included the same profile path and
selection token. The editor preserved an independent shortcut and refused
both existing WPF configurations that lacked their synchronization
database, including one with identical YAML bytes.

The service had produced no transfer history. The test switched the
imported profile from the offline endpoint to private Immich and kept the
original `uploadNew` folder, album and filters. Rust uploaded the 378-byte
`windows-camera.png` once. After restart the server returned the identical
original and album membership. The local NTFS file ID, asset ID and
account time were unchanged. The connected-service switch and the direct
portable switch from the old MSI remain separate Windows trials.
See `artifacts/rust/prototype/8823dad/checks/windows-service-successor/verified.json`
(SHA-256 `8b8812c25b46749e4d0077ae9c7bf546adcac0f9af58c3aefc15fd19e54ed41e`).

The direct portable path at `2c104c74` refused the original 1.6.3
configuration after the service MSI had been removed. The standard
user could read all four security descriptors when requesting
`READ_CONTROL` at the initial open. Reopening the three existing
directory handles for that right failed with Windows error 5.
Opening each child relative to its held parent with the right requested
up front succeeded on the original NTFS permissions. The failed import
created no new profile. See
`artifacts/rust/prototype/2c104c7/checks/windows-service-portable/verified-partial.json`
(SHA-256 `df0098fda80d78a576f1bf75aadbc7f7e9c7cf73fdd5d6dc6c116f6d34e57123`).

At `d5d06cb0` the portable importer requests the descriptor access on
the initial machine directory handles and checks the owner and permissions
on the retained objects. It recognizes the observed directory permission
for the built-in Users group while continuing to reject a user-writable
source YAML. The local guest has yet to complete the import on this build.

In a separate connected Windows trial, the running 1.6.3 service uploaded
`service-original.png` once. The original retrieved from private Immich
matched the local bytes and belonged to the configured album. MSI rollback
and subsequent installation succeeded. During the Rust session the host
test relay tried to read an asset ID from a multipart response without
one, then dropped the connection. The second original and its restart
remain unverified in this run. The test removed the guest trust anchor
and Windows shut down normally. See
`artifacts/rust/prototype/8823dad/checks/windows-service-connected/verified-partial.json`
(SHA-256 `a697b572db31f140cc05c90ea4a200ab93e6c940adf82e2167b7dd5d11335a82`).

The repaired relay passed a host comparison against private Immich 3.4.2.
Immich returned HTTP 400 for each of three empty permission probes and
HTTP 201 for each of the two originals. After the simulated restart the
final verification retrieved both originals from their original album.
The Windows switch still needs its own second-original observation.
See `artifacts/rust/prototype/3b70dec/checks/service-peer-multipart/verified.json`
(SHA-256 `dc89b32362fe998c95e8950d37d7549fd26d0ff3381a71d9b023dadaf002b179`).

The first connected run with `d5d06cb0` stopped during test setup.
PowerShell timed out while installing the private TLS root before the
MSI was invoked. The guest shut down normally. See
`artifacts/rust/prototype/d5d06cb/checks/windows-service-connected/verified-setup-failure.json`
(SHA-256 `ccf49d3687ce31e7d69766fada5960acba52f2ff04ff4e1ffaad854c125cb839`).

The connected-service trial compares an original uploaded by the old
watcher with a second photo added after the profile switch. Its Linux x64
control used two packaged Rust workers, separate profiles and the same
private Immich 3.4.2 account over TLS 1.3. The server returned both original
files and their album memberships. Reopening the second profile preserved
the configuration hash, file identities and both asset IDs. The upload
count stayed at two. See
`artifacts/rust/prototype/1869f8e/checks/service-connected-linux/verified.json`
(SHA-256 `d47f71463a2342c28b521ff14d2016bc312ade5cff502a431170cf0f2d0a9e85`).

The Linux portable archive built from the Windows migration revision
`02211ab1` has SHA-256 `ef5be1e500c9d2bf9a8c38552e4db1e833f31ed61351113d3584cdf95e7823c7`.
On GNOME Shell 51.1 an update from `6dc70469` reopened the selected .NET
import after removing the old program path. Its three previous mappings,
database inode, profile selection and English preference survived. Both
new photos arrived once on private Immich and brought the history to five
mappings. See `artifacts/rust/prototype/02211ab/checks/gnome-portable-import-update/result.json`
(SHA-256 `f266de884394901917613f6289ef75c13af086523caa5eeb4e513c002db05800`).

The guided GNOME switch from the signed 3.0.4 Flatpak to `1869f8e1` and
back preserved both asset IDs and transfer times. The private API peer
received each photo once. A previous attempt at `02211ab1` stopped before
the observer sent its second confirmation click. The same interaction
completed on both `6dc70469` and `1869f8e1`. See
`artifacts/rust/prototype/1869f8e/checks/gnome-guided-handover/verified-comparison.json`
(SHA-256 `27701e5d3801a465d488101144fa70fcb27e530b0a167a37a093bc96db9d61dd`).

### Portable login from a new directory at `6dc70469`

On the local Windows Server 2025 x64 VM, opening the updated portable copy
while the previous editor was still running kept disabled startup off. After
enabling startup, opening the update switched the existing shortcut to the
new directory and retained its original profile argument. A real sign-out and
sign-in created a new Explorer process, which started the new editor in
`Portable Größe 50%=Fotos`. The updated worker opened the same NTFS profile
with all five original asset IDs and the same last transfer time. Private
Immich counted three uploads and two downloads through the ordinary restart.
Job Notebook also passed alongside the product. The 3 GiB VM shut down
normally. See `6dc7046/checks/windows-portable-update/verified.json` (SHA-256
`ce7ea5c7d7f6959e95a8914589cc952c9e196069736d17b2a8edf09e8d774139`)
and `native-startup-verified.json` in the same directory (SHA-256
`76b0546a1231c57e76ae0a78b752135859e5c4b5dd805ded09dfb17958e2b65e`).

GNOME Shell 51.1 reopened a private profile after the portable update from
`661a100e` to `6dc70469` and removal of the old program directory. Both GIO
and the generated systemd user service started the new editor and worker
against the original database. The program and profile paths contained quotes,
percent and dollar signs, backticks and a literal backslash. Private Immich
3.4.2 received one photo before the update and one at each background start.
Each original matched its local bytes and appeared once in transfer history.
Both mixed-case login options also started the watcher with its window hidden.
See `6dc7046/checks/gnome-portable-update/result.json` under
`artifacts/rust/prototype` (SHA-256
`2a8f22775a0c0ac2186e23140d1111b5a5c2e3dc6fd2798305d8f7717b6e38ba`).

The default GNOME profile also survived removal of the old program path.
Opening the new copy without arguments updated the login entry. On the next
background launch the new editor and worker reopened the same database inode.
Private Immich received the photos taken before the update and after login
once each, with matching original bytes. See
`6dc7046/checks/gnome-portable-default-removed-update/result.json`
(SHA-256 `85edd88c0b32ec38a8e806d2c19ee1ab2b44137a8009b8864c19eb828d5e97a4`).

A separate GNOME update reopened the registered .NET import with its original
selection token. Its three prior mappings, database identity and English
preference survived the change of program directory. Immich received the two
new photos once each. The new Linux archive has SHA-256
`1e296da5c2fbcf69f3f8f024a32d63319afc5be64f93c3d33f38099a7ab77ba8`. See
`6dc7046/checks/gnome-portable-import-update/result.json` (SHA-256
`86196d4a5afc43f5a53b95689faa8dbb9b5e4369208c0773b3fea83a9691560d`).

With the earlier editor still in the tray, opening the update for that profile
kept disabled startup off and the original watcher running. After enabling
startup again, opening an independent profile or launching in the background
preserved the existing login command. Opening the new copy in the foreground
for the matching profile redirected the next login. See
`6dc7046/checks/gnome-portable-running-update/result.json` (SHA-256
`6e18b505fa840bf07ddc6860fb6b69aa237566544e01e6add9327acbf531b569`).

The worker extracted from the Linux archive also uploaded and downloaded
identical original bytes on private Immich and reopened its state without a
duplicate transfer. Moving one asset to Immich's trash removed its local mirror
copy and kept the server original recoverable. See
`6dc7046/checks/immich-transfers.json` (SHA-256
`0b3a8318b4c6d2ed381299827715858655d318952e43ad99683920382c89f6b4`).

Job Notebook ran beside the extracted product in a private GNOME Wayland
session. Its job finished while hidden, the tray opened and quit the notebook,
and a second launch reopened the saved setting in the correct instance.
Quitting the notebook left the product running. The session used a private
StatusNotifierWatcher. See `6dc7046/checks/gnome-job-notebook/result.json`
(SHA-256 `d5e6fbf5cd410b0e68d822d50d5667dbfb2ee8fad5e7d50b2681f34ffc5115c7`).

The Windows x64 editors, workers and portable starters from two independent
native compiler runs matched byte for byte. Four separate Windows runners
compiled the two pairs. All members of both original artifact pairs matched,
as did the two complete portable ZIPs and the one supplied to the local VM.
The ZIP is 25,736,992 bytes, SHA-256
`3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0`.
See `6dc7046/checks/windows-independent-builds/verified.json` (SHA-256
`acee7d2071aafdf07853f6c741ad8ac3c80ce157a591751f6276bb4728040883`).

The [Windows x64 source kit](../tools/rust-qa/prototype/offline/windows/README.md)
for this ZIP also reproduced twice. Its offline preparation verified all 472
original registry archives, four lockfiles and the editor and worker inputs
with only a private loopback interface. The full native Windows build from
the kit is still open. See `6dc7046/offline/verified.json` (SHA-256
`ffa6824af6e8123a957d6c15c21a56411b6de0d537a4d56ac87f884e4e5547fc`).

### Installed x64 packages at `cb1668f9`

The local Windows guest built the private 0.1.3 MSI twice with SHA-256
`09ec368137a3e4b04446d457c506ac0cab8acd03b89a49db05e2a3d088d2a88c`.
The [MSI inventory](../tools/rust-qa/prototype/msi/inventory.md) verified
twelve cabinet files against the original portable ZIP and the native
message compiler. The installer also embeds a separate 423,704-byte WiX
custom-action DLL in the Binary table. Its entire image matched
`wix-ir/utilca.dll-1` from the pinned 6.0.2 extension. The detached
companion contains both SPDX documents, the event message source and
compiler record, upstream WiX sources, license and binary package terms.
Its two constructions matched at SHA-256
`6758f61faabb7a32fffdbce52fbb687307a6a29eb3b0e2c398cedccb8c38c2a3`.
The verifier rejected a different reported product version, a different
message compiler receipt, an additional stream and a replaced custom
action. See `cb1668f/checks/windows-msi-inventory.json` under
`artifacts/rust/prototype` (SHA-256
`0a5cfe757422befb9cb3e521f0a29fc33c741991d592fae2564531e80b8eb99c`).
The final review of native code linked into the WiX image remains open.

On the local Windows Server 2025 x64 desktop, a standard user read the
installed worker's start and stop messages from the `Immich Folder Watch Rust`
provider and opened Event Viewer from the editor. Repair restored the deleted
message DLL byte for byte. The published WPF package and the Rust MSI
then shared the same event channel and kept separate providers. Removing
either package preserved the other provider and its readable event. Returning
the Rust package restored formatting of the original Rust event. The guest
shut down normally after the seventh installer operation. See
`cb1668f/checks/windows-installed-event-log-2/verified.json` (SHA-256
`0996470e3cc32cb6550c28a762404e4b3f25e04547ef181e23ee2322c68ff565`).

The local GNOME Flatpak updated from `624609e7` to `cb1668f9` on GNOME
Shell 51.1. The three original mappings, saved configuration and database
inode survived. Private Immich 3.4.2 received one further upload with the
updated package. The next launch kept all four asset IDs with no additional
transfers. The external camera folder used a private Documents portal with
working file locks. Uninstall preserved the profile. The installed Flatpak
has SHA-256 `75b4e8745a6ab77ca43b52c257ab6fbbed041ff01a96b27ec4ab871fe02cf5bd`.
See `cb1668f/checks/gnome-installed-update/verified.json` under
`artifacts/rust/prototype`, SHA-256
`023fa5107ce2bdc4bcd016cd075962272220493199300224b029a83bfaa1bfc4`.

A clean Linux x64 build from the source kit reproduced both this Flatpak and
the portable archive with no network access. All eight portable files matched,
including the editor and worker. Both complete archives also compared byte
for byte with the packages used for the desktop trials. The kit is
`cb1668f/offline/linux-final/linux-x64-sources.tar` (SHA-256
`117c3707f7b9666b103fbdc942879c864a024eae264d3c6a525912a5b9737254`).
See `cb1668f/offline/linux-final/build/result.json` (SHA-256
`ee7949bb2ad751f91769d20305b541d999f5c2942d14eb61e84a052f5df3acf1`).

The [Windows x64 source kit](../tools/rust-qa/prototype/offline/windows/README.md)
at `cb1668f/offline/final/windows-x64-sources.tar` reproduced byte for byte
(SHA-256 `20495cc12af100c8d35aba919085d3cd531b5497f209b149803fda0764d2fd11`).
An isolated extraction without network access resolved both frozen dependency
graphs and matched the original Windows worker source receipt. It verified
the compiled editor and tray source lists and the portable starter source.
The three original PE executables contain link-time timestamps. The editor
and worker also include absolute build paths. Reproducing the native Windows
binaries requires the MSVC and SDK inputs in the kit guide. See
`cb1668f/offline/final/verified.json` (SHA-256
`bdff29186b9144322f4e1a208f272583bccd9237a77da23b874a69270a921063`).
The original Windows Rust 1.100.0 distribution is also available locally.
Its compiler, Cargo, standard library and COFF linker were compared with
the upstream component archives and the native resource compiler receipt.
See `cb1668f/offline/rust-windows-distribution.json`.

The original Windows service MSI for a separate, older upgrade check is now
in `artifacts/rust/legacy-service/1.6.3`. Its 40,198,144 bytes matched the
published x64 asset (SHA-256
`70ff2813002b223a9f6a5e9f11ccc90cd8451ec9752b4b5f39c4940822b11319`).
The MSI registers the daemon with its configuration in ProgramData. The 1.6.3
source keeps its upload queue in memory. A fresh service profile therefore
supplies YAML settings and filters for migration, with no SQLite transfer
history. The direct switch to the Rust desktop still needs a native trial.
See `inspection.json` in the same directory and the
[official 1.6.3 release](https://github.com/VoltKraft/immich-folder-watch/releases/tag/v1.6.3).

### Portable login from a new directory at `661a100e`

GNOME Shell 51.1 reopened the existing profile after updating the Linux
x64 portable package from `624609e7` to `661a100e`. The old program
directory had been removed. The new program and the explicit profile
paths contained spaces, a percent sign, quotes, a backslash, a dollar
sign and backticks. GIO and the generated systemd user service each
started the new editor and worker against the original SQLite file.
Private Immich 3.4.2 received three distinct originals, one before the
update and one from each background start. Their bytes matched the local
photos. See `661a100/checks/gnome-portable-update/result.json`
(SHA-256 `0ed126bc6b2ace4e0b2407c0d9cb9a4edc39f8f5c994c4884eca3275d7133828`).

A second update opened the registered import from the signed Linux .NET
Flatpak. The generated login command supplied the original profile selection
token and reopened the same database. All three imported rows survived.
Private Immich received the photos added before and after the move once
each. The reopened editor kept the imported English setting on a German
desktop. See `661a100/checks/gnome-portable-import-update/result.json`
(SHA-256 `7d6405a8a246bb8614226159623a6215eedda6c3b1e40306b9d1c4492fa8e470`).

With the earlier editor still in the tray, opening the update preserved
disabled login startup. After re-enabling it, a background launch and a
launch for an independent profile each preserved the old registration.
Opening the update in the foreground with the matching profile redirected
the next login to the new editor. See
`661a100/checks/gnome-portable-running-update/result.json`
(SHA-256 `bdae4ca46a70f93b50013dc62c35d7193b741b647ea6245d0ab9265405ce5991`).

On the local Windows Server 2025 x64 VM the standard user opened the same
update while the old editor was in the tray. With startup off, the Startup
folder and the running watcher were unchanged. After startup was enabled,
opening the new copy updated the shortcut while retaining its profile
argument. Following a real sign-out and sign-in, the new Explorer process
started the editor in `Portable Größe 50%=Fotos`. The updated worker opened
the original NTFS profile. Private Immich counted three uploads and two
downloads before and after restart. All five asset IDs and the last
transfer time survived. The 3 GiB guest shut down normally. See
`661a100/checks/windows-portable-update-2/native-startup-verified.json`
(SHA-256 `11318e17d3eb770571283406249beb48a861e3ce620e549a52fe38166143c615`)
and `verified.json` in the same directory for the server counts.

| Tested portable archive under `artifacts/rust/prototype/661a100` | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `60bb6ed37f883dd36459f88867fc32ea0a8d72e75495e488523cad8be091e762` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `c12668e5f3c6113d4f6319e7af1c4f234bc97bfebd2e01c273627d4844bf5e2b` |

### Portable login from a new directory at `624609e7`

In GNOME Shell 51.1 the portable update from `1e88621d` reopened the
same SQLite file after the old program directory was removed. GIO and the
generated systemd user service each started the editor and worker from the
new directory. Private Immich 3.4.2 received all three photos once, including
one uploaded in each background session. A separate trial opened the
registered .NET import with its original selection token. The three
imported mappings survived alongside the two photos uploaded before and
after the update.

With the earlier editor still in the tray, opening the update preserved
disabled login startup. After re-enabling startup, opening the update with
the same profile in the foreground retargeted the next login. In the control
steps, opening the update in the background or with an independent profile
preserved the previous login entry. See `624609e/checks/gnome-portable-update/result.json`,
`gnome-portable-import-update-2/result.json` and
`gnome-portable-running-update/result.json` in the same checks directory.

On the local Windows Server 2025 x64 VM the same two releases retained
disabled startup, then updated the enabled Startup shortcut. After the
standard user signed out and back in, the new Explorer process started
the editor from `Portable Größe 50%=Fotos`. The updated worker opened
the original NTFS profile. The profile argument, five asset IDs and last
transfer time survived. Private Immich counted three uploads and two
downloads before and after restart. The 3 GiB guest shut down normally.
See `624609e/checks/windows-portable-update-2/verified.json`, SHA-256
`2a11bf24f3de7449c33f7463fec8badc2c7fa96380d9d6c38877473efd3b5fb6`.

### Native log target when opening a profile from another platform

The portable Linux x64 package at `624609e7` has SHA-256
`f36c6a68d4decb0deaa269473b5743d97acf41dc5bdada800c75c7aeb530c4e5`.
A GNOME Shell 51.1 session opened a profile with the Windows `eventLog`
setting. Settings selected Journal, and a private systemd journal received
the upload from the running worker exactly once at Information priority.
Opening the editor preserved the YAML bytes. Saving a log-level change
wrote `journald` and backed up the original YAML byte for byte. The next
launch showed the same activity, asset ID and account time. The previous
package at `1e88621d` kept the unsupported setting and sent zero transfers
to the native journal. The 14 .NET platform log selection cases also passed.
See `624609e/checks/gnome-log-target/result.json`,
`1e88621/checks/gnome-log-target-old/result.json` and the
[native journal trial](../tools/rust-qa/prototype/README.md#open-a-windows-log-setting-on-gnome).

The same archive passed the guided import from the signed Linux .NET 3.0.4
Flatpak with file logging selected. The .NET daily file retained its
original inode and bytes, and Rust wrote its transfer to its own file in
the configured directory. The returning .NET desktop read the Rust state.
Against private Immich 3.4.2, the packaged worker also uploaded and
downloaded matching original bytes, reopened the profile without a duplicate
and recovered the soft-deleted original. See
`624609e/checks/gnome-import-file-log/result.json` and
`624609e/checks/immich-transfers.json`.

The portable update from `1e88621d` to this archive passed both GNOME
background starts after removal of the old executable. Three originals
reached Immich once each. The private Flatpak also updated from the same
previous release and kept its three committed mappings through restart
and uninstall. The stock Documents portal still refused the fourth,
external test file. See `624609e/checks/gnome-portable-update/result.json`
and `624609e/checks/gnome-flatpak-update/result.json`. The new bundle
SHA-256 is `2386314417b49c6a50c86707414edc0227fadb9919c6c3f9448292fcb66cb033`.
With an explicit grant limited to the external camera folder, the same bundle
uploaded its photo exactly once across two sessions. The neighboring folder
stayed hidden. See `624609e/checks/gnome-flatpak-direct-folder/result.json`.

The Windows x64 compiler inputs at the same product revision produced
two byte-identical portable ZIPs with SHA-256
`c707f367c63732e9c030c25ff9ecdd1551229e81aeab8135f64d93fbd333472e`.
The [local Windows trial](../tools/rust-qa/windows-local/desktop-connection/README.md)
exercises the saved Linux target and the effective Windows file destination
before the first Save. See `624609e/checks/windows-package.json` for the
compiler and package evidence.
On a fresh local Windows Server 2025 x64 VM, the standard user opened
the packaged editor three times. With the imported Linux journal setting
the first upload went to the configured file. The editor displayed Windows
Event Log and preserved the YAML until the user saved a transfer-order
change. Save wrote `eventLog` and backed up the prior bytes. With no
registered event source, the next watcher recorded its startup in the
private session log. It retained the original row ID and transfer time,
and the peer received one original in total. The archived `1e88621d`
worker had used only the private fallback before Save. The 3 GiB VM shut
down normally. See `624609e/checks/windows-foreign-log-target/verified.json`,
SHA-256 `aa0accf277b5a687d58ff2dda59e122d15d265bf8d716974ebf23898af4c68cf`.

The earlier combined guest completed its separate portable sign-in before
the follow-up log-target observer stopped at a combo box. The standalone
replay clicked the visible setting and verified newly appended log bytes
after restart. Both observer failures are retained in the test directories.

### Installed GNOME update at `1e88621d`

In a private GNOME Shell 51.1 session the installed Flatpak updated from
`1311dc8c` to the editor and worker in the tested Linux portable archive.
Both deployments used the exported Wayland application ID. Private Immich
3.4.2 received one original before the update and one after it. The app
downloaded a third original. Reopening the update sent no further transfers.
The YAML, database inode, three asset IDs and account clock survived a
restart and ordinary uninstall. The tested local bundle has SHA-256
`e2c6ae2e862303320fe2a79bec5e3b19bc3bb60492304b83122b7aed7a8e75ac`.
See `1e88621/checks/gnome-installed-update-modern/result.json`.

The stock Documents portal refused a shared lock on a separate external
camera file with `ENOSYS`. Its source file stayed in place. A second
update from the historical installed control at `27f96a54` exposed the
same refusal. With the reviewed Documents portal bound solely inside the
test desktop, the same control also uploaded the external original.
After restart the editor reported four unchanged files and zero failures.
See `1e88621/checks/gnome-installed-update-{stock-2,qualified}/result.json`.
An earlier attempt to use the portable-only editor from `5fae0a1c` as
an installed predecessor stopped on its old D-Bus service name before
the update. The [installed test procedure](../tools/rust-qa/prototype/flatpak/README.md#exercise-an-installed-update)
identifies the working predecessor packages.

### Portable login and realtime album history at `1e88621d`

The Linux portable archive has SHA-256
`0ee4b836a54dd1351ca6c8db98f8a7f658740bea7e13273b2f03642b81371494`.
A GNOME Shell 51.1 session opened the update after the previous program
directory had been removed. The desktop entry and its generated systemd user
service each launched the new editor and worker with the original profile.
The program and profile paths contained literal shell characters. Private
Immich 3.4.2 received three distinct originals, one before the update and
one during each background launch. Both mixed-case launch options also
activated the running profile. See `1e88621/checks/gnome-portable-update/result.json`.
A second, fresh session repeated the removed-directory trial with the same
two archives. The three photos had three distinct Immich IDs, and both
background launch options reopened the same profile.
See `1e88621/checks/gnome-portable-update-repeat/result.json`.

The local Windows Server 2025 x64 VM updated from `e2b012b0` to the ZIP
with SHA-256 `c0ed58806a05c6f39f3ff557e1f9465ae2c9a86ee57fb9974996355f02f062c8`.
With login startup off, opening the update preserved the empty Startup
folder and the original watcher. With startup on, the standard user signed
out and back in. Explorer launched the updated editor and its worker
from `Portable Größe 50%=Fotos` with the original NTFS profile. The three
uploads and two downloads retained their five asset IDs and last transfer
time. Job Notebook passed. The 3 GiB VM shut down normally. See
`1e88621/checks/windows-portable-login-realtime/verified-portable-signin.json`
(SHA-256 `79b3e57f8120da8c1d2ecf4e40a6c1b7981927b522e5cb9ac6e061e7b3bf8264`).

A second GNOME run used the registered import from the signed .NET Flatpak.
The updated login entry passed its original selection token to the editor.
Three imported mappings and the pre-update upload survived. Immich received
one new photo from the hidden watcher, and the original donor files retained
their hashes. See `1e88621/checks/gnome-portable-import-update/result.json`.

With the old watcher still in the tray, opening the updated default profile
activated the existing window and retargeted the next login. A background
launch and a separate profile preserved the old entry in the control steps.
The next session ran the new watcher and retained both asset IDs. Job Notebook
also completed its hidden job, reopened the correct notebook from the tray,
and restored its setting alongside the product. See
`1e88621/checks/gnome-update-old-running/result.json` and
`1e88621/checks/gnome-job-notebook/result.json`.

The old GNOME editor also disabled startup before opening the update.
The checkbox stayed off, the startup directory contained no product entry
and the original watcher stayed active. After enabling startup again, the
next login used the updated copy and retained both photo mappings. See
`1e88621/checks/gnome-update-disabled-startup/result.json`.

The GNOME session log now warns once when Immich ends realtime delivery
and the watcher relies on periodic album checks. With a scoped key the
packaged editor downloaded the exact original in 10.347 seconds. With
realtime access, two other originals arrived in 0.205 and 0.175 seconds.
The editor reopened all three asset IDs and the six observed log lines.
Quit recorded an informational disconnect for each active connection.
See `1e88621/checks/gnome-realtime-history-2/result.json`.
In the same Windows guest, five controlled server cases per worker revision
compared the old and new log history. The new worker emitted one warning
on refusal, including a server disconnect after the initial acknowledgement.
With a working subscription, Stop produced an informational disconnect and
an album change produced a Debug entry. The local and configured file logs
agreed after restart. See
`1e88621/checks/windows-portable-login-realtime/verified-realtime-history.json`.

A separate packaged-worker run against Immich 3.4.2 verified original
bytes at both ends, a restart without duplicate transfers and recovery of
the soft-deleted original. Removing an album membership preserved the other
mirror and a separate upload inbox. See `1e88621/checks/immich-transfers.json`.

In the signed Linux .NET 3.0.4 comparison, the same private server delivered
the scoped-key and full-key originals in 8.761 and 8.395 seconds. The shipping
log showed one connection attempt and reported failure during normal Quit in
both cases. The native Rust client on the same relay received an album change
with the full key. With the scoped key, Immich acknowledged the namespace,
sent an error, then ended the subscription. See the [shipping observer](../tools/rust-qa/prototype/shipping-handover/realtime_history.py)
and `9b4e8e5/checks/signed-realtime-history-2/{result,relay-control,frame-types}.json`.

### Portable update and imported language at `9b4e8e5d`

The editor shows its own compiled version and source revision even when the
stable release lookup fails. It also honors the .NET profile's English or
German language setting regardless of capitalization. The portable Linux
archive has SHA-256 `6ab57cd429b3ceeae9a169b796498a4afee2624f9fe035591a31fa60bc723644`.

In a private GNOME Shell 51.1 session the `e2b012b0` editor registered an
imported Flatpak profile for startup. After removing the old program directory
and opening the update once, GIO launched the new editor and worker hidden
from a path containing quotes, a percent sign, a backslash, a dollar sign and
backticks. Both sessions used the same database inode and selection token.
The three imported mappings and the pre-update upload survived. Immich 3.4.2
received the next photo once while the window was hidden. On opening the
window in the German session, its header showed the new revision in English,
as selected by the donor's `EN` preference. See
`9b4e8e5/checks/gnome-import-language-update/result.json`.

A second GNOME trial refused the GitHub request on loopback. Five profiles
showed the expected version and language in the running editor. Selecting
the system language and then discarding the edit preserved the original
configuration bytes and inode. See `9b4e8e5/checks/gnome-profile-language-2/result.json`.

With an explicitly selected profile, both GIO and the generated systemd user
service started the relocated editor and worker. The original database inode
survived each launch. Private Immich received three originals, one before
the update and one during each hidden login. Opening the existing profile
also activated the correct editor after `--AUTOSTART` and `--BaCkGrOuNd`.
See `9b4e8e5/checks/gnome-systemd-update/result.json`.

The GNOME default-profile test also opened the update while the previous
watcher was still in the tray. That action activated the original editor
and updated the next login. A background invocation and an independent
profile left the registered entry alone. The following GNOME session
started the new program and retained both photo mappings.
See `9b4e8e5/checks/gnome-update-old-running/result.json`.

The local Windows Server 2025 x64 VM updated from `e2b012b0` to the ZIP
with SHA-256 `8c33fb32db3b7389e8b5264e8554c6945d4c7498682daca6dcd23e529a302e0c`.
After a real sign-out and sign-in as a standard user, the new Explorer
process (1240) started the editor in `Portable Größe 50%=Fotos`. The updated
worker watched the original NTFS profile. The three uploaded and two
downloaded photos retained their five asset IDs and the exact account time.
The portable login report is `9b4e8e5/checks/windows-portable-login-language-2/portable-signin.json`
(SHA-256 `682f80f2f2709e1fd07e7b9f54d6b8898b04a956f803e2a3b05f5895e56829e0`).
The adjacent `verified-portable-signin.json` cross-checks the two package
hashes, the private server's transfers, the standard user's processes and
the normal shutdown of the 3 GiB VM. A subsequent Windows language-settings
test reached the local build label but lost foreground input while opening
Settings. The observer now uses Windows UI Automation for the tab and the
language menu. In a separate local Windows run both language cases passed.
With Windows set to German, the registered `eN` import showed English and
the explicit `DE` profile showed Deutsch. Both retained the local revision
after a refused manual release lookup. The saved files retained their
identities and hashes. The four file mappings, two owned albums, two account
clocks and one timestamp repair survived. See
`9b4e8e5/checks/windows-build-language/verified.json`.

### Portable x64 programs at `e2b012b0`

The GNOME tray's **Restart** command now restarts the watcher using the saved
profile while a read-only connection check is running. Two clicks during a
draining upload produced one replacement watcher. The editor kept its unsaved
album name and the three uploads went to the saved album. The previous binary
kept its original watcher in this trial. **Stop** and **Quit** cancelled a
pending restart. See `e2b012b/checks/gnome-tray-restart/result.json` and the
control in `6a25a83/checks/gnome-tray-restart-drain-control`. The independent
Job Notebook also passed its GNOME tray and profile lifecycle trial at this revision.

The portable Linux archive has SHA-256
`aa266f02139d64da56f33d6d79636d7eb2a8b7968f0f59be33bf98a12186ca66`.
The local Windows ZIP assembled twice from the native compiler outputs has
SHA-256 `33f40aa361550cbd6aab6dea37ca5be15f599c4055ff22ac695cb9f2e673b558`.
The tested archives are under `artifacts/rust/prototype/e2b012b/`.

The GNOME portable update from `6a25a83f` to this archive passed after
the old program directory was removed. GIO and the generated systemd user
service each launched the updated editor and worker with the same explicit
profile. Both new paths included literal shell characters. Private Immich
3.4.2 received all three photos once, including one from each background
launch. See `e2b012b/checks/gnome-portable-update/result.json`.
In a second trial GIO launched the same update with the selection token of
a registered .NET import. The three imported mappings and the two newly
uploaded photos were present after login. The original signed Flatpak donor
kept both file hashes. See `e2b012b/checks/gnome-portable-import-update-2/result.json`.

The local Windows Server 2025 x64 VM repeated the same portable update from
`6a25a83f`. After the standard user signed out and back in, a new Explorer
process started `Portable Größe 50%=Fotos\immich-folder-watch.exe`. Its worker
used the original NTFS profile. The three uploads, two downloads, all five
asset IDs and the last transfer time matched the pre-login inventory.
Job Notebook and both background launch aliases passed. The 3 GiB guest
shut down normally. See `e2b012b/checks/windows-tray-restart-portable-update-2/verified.json`
(SHA-256 `3649a44cce9fa0d8d6a619ea08d71088151e5f5720390065656e3be566129cdc`).
The separate Explorer tray restart trial initially failed its final log
count. After the observer accepted the Windows event-log fallback suffix,
the same package passed on a new local guest. Two clicks on **Restart**
while the saved connection check was active replaced the watcher once.
The open window kept the unsaved album edit. The private peer received
each original once in the saved album. The editor logged two watcher starts
and two stops. Job Notebook also passed and the 3 GiB VM shut down normally.
See `e2b012b/checks/windows-tray-restart-c3afd9a7/verified.json`
(SHA-256 `5abc7d8d84170b23b3c57ddc3d969867b0d7f55bdef3102951ca36eb1fca70ec`).

### Offline build of the portable Linux archive

The Linux x64 source kit for `624609e7` also covers the installed GNOME
Flatpak. The previous packager produced different SHA-256 digests from the
same portable input even though the installed OSTree commit and its
contents matched. Two bytes differed in the outer bundle creation time.
Using the Git commit time for that field produced two byte-identical
21,439,504-byte bundles with SHA-256
`e7fd65d01b7e8b56070e72633f4e615ce96d70e8e6d5368be4e79cb7c84024ec`.
Both imported as OSTree commit
`051096a7c62a3839d4d6005d441068a18fb21c608bfdda08b2e963b32ae6a359`.
A control bundle with the same commit and programs but a different origin
URL was rejected before the source kit was written.

The corrected distributable kit, `624609e/offline/current-final/immich-folder-watch-linux-x64-sources.tar`
(SHA-256 `1eef4aed1f988e144a4e71b55f4e2fd2d14f6096b45a0ebc3ba0a550ca9730f1`),
reproduced the portable archive and this complete Flatpak in a single
cold build with no network. All eight portable members matched, including
the editor and worker. Importing the rebuilt Flatpak into a fresh OSTree
repository yielded the same commit. Both archives compared byte for byte
with the GNOME test packages. The build receipt is
`624609e/offline/current-final/build/result.json`
(SHA-256 `0113e140c6929e114e9163997393be9c5299f89e890ac7da4737c9a2aae410dc`).

The original Flatpak (`23863144…b033`) was reproduced from a cold build
of the portable archive, using its recorded creation time. The first
isolated import failed because `/var/tmp` was absent. Repeating the import
with a private temporary filesystem there succeeded. Replaying the packaging
step from the cold build then reproduced the original bundle byte for byte.
See `624609e/offline/historical-final/from-clean-build/result.json`,
`624609e/checks/flatpak-ostree-tmp-2/result.json` and
`624609e/checks/flatpak-foreign-metadata/verified.json`.

The normalized package updated the installed `1e88621d` build on GNOME
Shell 51.1. With the reviewed Documents portal confined to that test
desktop, three uploads and one download retained their four distinct
Immich IDs through restart. With the stock portal and a direct grant for
one camera folder, the same bundle uploaded its photo once in two sessions
and the adjacent folder stayed hidden. See
`624609e/checks/gnome-deterministic-installed-update/result.json` and
`624609e/checks/gnome-deterministic-stock-portal/result.json`.

The `1e88621d` [source kit](../tools/rust-qa/prototype/offline/README.md)
has SHA-256 `fe986cca31595645ad12873fceb1d8118da0ef184b63d75696e3109ba2d9f066`.
A clean offline build reproduced the editor, worker and complete 29,771,147-byte
archive used by the GNOME update trials. See `1e88621/offline/build/result.json`.
For Windows at this revision, a separate check reconstructed the two Rust
registry directories from cached inputs and verified the source pins in the
compiler receipts. A cold rebuild of the Windows executables with MSVC
remains open. See `1e88621/checks/windows-source-inputs/verified.json`.

The `9b4e8e5d` [source kit](../tools/rust-qa/prototype/offline/README.md)
has SHA-256 `354b7d10c4b9d1a90f1c0edfa253fde0299b2b14d3916b16beeb7246beb95f47`.
A clean offline build reproduced the 29,773,369-byte archive used in the
GNOME update trials, including all eight files. Replaying both final native
links also reproduced the editor and worker before and after stripping.
The [linker procedure](../tools/rust-qa/prototype/offline/native-link.md)
records which objects contributed to each executable. The two results are in
`9b4e8e5/offline/build/result.json` and `9b4e8e5/offline/final-native-link/object-index.json`.

The [source kit](../tools/rust-qa/prototype/offline/README.md) for `e2b012b0`
has SHA-256 `f63801d7a1cf5eacd5488618e58023bd5b77005fd4a870450ad60fb1e55ec9e2`.
Two assemblies produced the same 465,786,880 bytes. The kit contains the
tracked Git source, 472 Cargo registry archives, original text and font
inputs, notices, the Rust toolchain, Ubuntu base and 108 native compiler
packages. All 603 input files were checked before the rebuild.

An unprivileged Linux x64 build in a private network namespace, with an
empty home and Cargo target, reproduced the entire 29,772,688-byte portable
archive, including the compiler receipt and the third-party notices with
the embedded SPDX inventory. An earlier package at `7dd1ec55` also
reproduced from a clean build. The host supplied GNU strip and Python/zlib.
The current kit and its cold-build result are in
`artifacts/rust/prototype/e2b012b/offline/final/`. Native Windows toolchain
reconstruction and the final candidate's object-level linkage review are open.

The kit relinked the ordinary GNOME editor with a changed request in the
LGPL Wayland blur protocol. The new request was present in that executable
and absent from the original. The worker kept its original hash. The
relinked editor selected a folder and uploaded a 378-byte PNG to private
Immich 3.4.2. After restarting, it found one unchanged photo and made
zero transfers. Both instances quit normally. See
`e2b012b/offline/relink/relink.json` and `e2b012b/checks/relinked-gnome/result.json`.
The separate `--replacement` trial used a different local copy of the
Wayland crate. Its independently edited protocol request appeared twice in
the new ELF, the original editor contained zero instances and the worker
matched the package. See `e2b012b/offline/custom-relink/verified.json` and
`e2b012b/checks/offline-package.json` for the source and binary digests.

### Portable x64 programs at `6a25a83f`

The Ubuntu and Windows compiler receipts identify the packaged desktop and
worker. Windows also includes the standalone starter. The portable packages
under `artifacts/rust/prototype/6a25a83/portable-inventory` contain the same
program images as the native desktop trials. Each archive reproduced twice
and its embedded SPDX passed the pinned SPDX 2.3.1 JSON schema. The inventories
were generated by the packaging checkout at `7dd1ec55`.

| Portable prototype | SHA-256 | Observed Cargo packages | Original notice and source files |
| --- | --- | ---: | ---: |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `dadbd930df06e85fb9c92dbbd76febc2cc139176aebb936bce0e8fd4e5dd302c` | 343 | 1,804 |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `1d51bcd4ab296b967171081cc5ee30e626a8dc5ebf0f91b8ca146fb0ca4dc179` | 255 | 1,516 |

Each manifest lists the compiler inputs by executable and role. All five
font files match bytes embedded in each desktop. The Linux worker includes
`md-5 0.11.0` for HTTP Digest proxy support. A private GNOME Flatpak rebuilt
the Linux inventory and imported its OSTree commit. Reproduction records
are in `6a25a83/checks/portable-inventory-{linux,windows}.json`. Final
installed-package, relinking and four-target acceptance remain open.

On GNOME 51.1 the portable update from `585aef44` reopened the original
profile through GIO and the generated systemd user service. The old program
directory had already been removed. The three photos added before and after
the move each arrived once on private Immich 3.4.2 with matching bytes.
The archived package with its new SPDX repeated both starts and transfers,
SHA-256 `4e970806f09c0ca7a79cf445c5a11515935998728b35d1067a9c549ff9f488e2`
for `6a25a83/checks/inventory-gnome-portable-login/result.json`. In a separate
empty test profile with logging disabled, Overview showed the local check
time and `server-info: HTTP 503`. Thirty seconds later the same watcher
reported recovery and cleared the error. See
`6a25a83/checks/gnome-connection-details-3/result.json`.


The local Windows Server 2025 x64 VM repeated the folder move from
`8c1996c2` to `6a25a83f`. After the standard user signed out and back in,
the new Explorer process started the editor in `Portable Größe 50%=Fotos`.
The worker used the original profile. Private Immich counted three uploads
and two downloads, all five mapped asset IDs survived. See
`6a25a83/checks/windows-portable-update/portable-signin.json`.
The guest used the ZIP with SHA-256
`18f7ad016d02e13ff88fff5bde1c79b683ee5991fa530a4a3e16be6040316dbd`.
The inventory-enabled ZIP in the table has identical starter, editor,
worker and compiler receipts. In a separate empty profile the same Windows
watcher showed HTTP 503 at 07:53:02 guest time and recovery at 07:53:32 with
logging disabled. The 2 GiB guest shut down normally. See
`6a25a83/checks/windows-portable-update/verified.json` and the adjacent
`connection-details.json`.

Both default packaging commands also reproduced their archives at
`7dd1ec55`. The two inventories validated against SPDX 2.3.1. See
`7dd1ec5/checks/portable-inventory-{linux,windows}.json` for the digests.

### Private Windows x64 installer

The [private MSI](../tools/rust-qa/prototype/msi/README.md) packages the
tested portable ZIP under its own Windows Installer product family. The
test pair uses versions 0.1.1 (`37e3c37`) and 0.1.2 (`d97ff1e`).
The first local guest reached the standard user's desktop but the MSI build
never began. The next guest recorded the SYSTEM account identity in its
German OEM encoding. Reading its SID from the original output fixed the
provisioning check.

The two native builds of the older MSI then differed in four bytes of the
root directory timestamp in the compound file. All 27 internal streams
were identical. Normalizing the timestamp in each original file produced
SHA-256 `474410c5f34979cc6e5c1098614fb8c7f599fef22a7593ebd9362ca25f1d45cf`.
See `d97ff1e/checks/windows-prototype-msi-2/compiler-diagnostic/root-time-verification.json`.

The third local Server 2025 x64 guest built each corrected MSI twice with
identical bytes. All eleven cabinet members matched their source ZIP in
each version. A standard user opened the desktop from its installed Start
menu entry. Windows Installer repaired the removed worker. Updating while
the editor and watcher were open returned 1603 and the original processes
continued. After **Quit**, the update succeeded. The new Start menu launch
used the updated binaries with the same profile. Three different uploads
occurred once each. Ordinary uninstall removed the product registration,
installed files and Start menu shortcut. The original files, mappings,
database identity and account time remained available. The 2 GiB guest
shut down normally.

| Private MSI | SHA-256 |
| --- | --- |
| 0.1.1 | `2c13d4ee7d4ae65523da971e2b34371574f7538c693124fe5ee83f81b60c8c6c` |
| 0.1.2 | `ae65980160834a11b2262589028468befdf570cda1c804250e8296b364e195f9` |

Both installer files are under
`artifacts/rust/prototype/d97ff1e/checks/windows-prototype-msi-3/installer`,
in the `old` and `new` directories. The combined check is
`d97ff1e/checks/windows-prototype-msi-3/verified.json`, SHA-256
`43d4e6477d1de048250596d7dced23d41d6a62e5a82b7210e24560eefca05294`.
A production upgrade of the shipping .NET MSI remains a separate gate.

### Guarded upgrade from the installed Windows x64 WPF desktop

The private follow-up client at `9a826787` refused the 3.0.5 to 3.0.6
update while the installed watcher held its imported profile. Windows
returned sharing violation 32 before the installer ran. After the watcher
quit, the client opened the directory but tried to read its identity with
the regular-file check. It stopped before Windows Installer started.
`81b3af89` now reads the directory identity from the handle it already
holds. Both controls are under
`artifacts/rust/prototype/9a82678/checks/windows-bound-installed-update-2/installer`,
in `minor-active-client.json` and `minor-rollback-client.json`.

The corrected client passed on the local 3 GiB Server 2025 x64 VM. The
requested installer rollback restored all eleven old program files. The
regular update returned 0, installed all eleven new files, and left no
pending replacement at reboot. Two normal Rust desktop starts opened the
same imported profile, SQLite file and three asset IDs. The returning WPF
desktop read the Rust transfer time `2026-12-07T07:05:50.8058325+00:00`,
uploaded a fourth photo and reopened all four IDs without repeating a transfer.
The guest shut down normally. See
`81b3af8/checks/windows-bound-installed-update-1/verified.json` under
`artifacts/rust/prototype`, SHA-256
`45aa5e72e6324dc5df97829e7388f48db6b6a5f7e84100d37241a05b893aa4cc`.

The SYSTEM observer saw a sharing violation on the reserved installation
directory during rollback. The optional second-session task timed out before
signalling readiness, so the linked console launch also did not run in that trial.
This result covers the package-bound client for the private 3.0.5 and 3.0.6
MSIs. The ordinary `msiexec` path uses its existing preflight check.

In the next local VM trial, the standard user opened the installed Start menu
shortcut during the requested rollback and again during the regular update.
Windows Installer event 1025 recorded the running editor in both transactions.
The rollback returned 1603. The update registered 3.0.6 and returned
3010 (restart required). The private client displayed that instruction.
Before reboot, all eleven installed files matched the new package, the profile
retained both asset IDs, and Windows listed no pending rename in the program
directory. The guest then shut down normally. Opening the updated profile
after the required reboot, the complete shortcut timings and a second
simultaneously logged-in desktop still need a native trial.
See `81b3af8/checks/windows-minor-shortcut-1/shortcut-restart-required.json`.

On a fresh local Server 2025 x64 VM with 3 GiB RAM, the private 3.0.6
MSI updated the 3.0.5 installation that had imported the WPF
profile. The hidden editor and worker continued through a refused update.
After they quit, a requested rollback restored all eleven old program
files and the original registration. The normal update installed all
eleven new files without queuing a replacement at reboot.

Two ordinary Start menu launches opened the updated editor and worker
with the same NTFS profile directory, SQLite file and import selection.
The first opened both prior mappings and uploaded the third photo.
Reinstalled WPF opened the exported three IDs with the Rust account time
`2026-12-07T05:23:47.6903544+00:00` and uploaded a fourth original.
Its next start preserved all four rows with zero repeated transfers. The
guest shut down normally. The 3.0.6 MSI and the combined receipt under
`artifacts/rust/prototype/585aef4/checks/windows-installed-minor-2` are
`installer/minor/prototype.msi` (SHA-256 `770409aa34c6364c119dc86fbf08357cd4416ad88b7f75669cfb5d9a342cd62e`)
and `verified.json` (SHA-256 `42e9f57da32192d945e2d3c2fd9ea70a645c40395dc09a185f510546133525f6`).
[Private MSI update instructions](../tools/rust-qa/prototype/msi/README.md#update-the-installed-rust-successor-with-its-imported-wpf-profile).

The first local Server 2025 x64 trial of the subsequent Rust update
retained version 3.0.5 when the watcher was open and after a requested
rollback. The normal Windows Installer transaction registered 3.0.6
(PackageCode `{A1BEEE46-C07F-5848-8650-447030FFA295}`). The observer
then stopped when the system had no pending-file-rename registry value.
The three installer logs and registrations are in
`artifacts/rust/prototype/585aef4/checks/windows-installed-minor/installer`.

The local 2 GiB Server 2025 x64 VM upgraded the shipping 3.0.4 MSI to
the private `e3342ff6` Rust MSI. In the original standard account the
installed editor imported a writable copy of the WPF profile. It reopened
the WPF mapping, uploaded a second photo once, then reopened both mappings
and their saved account time. A separately copied worker was refused.

While the installed worker watched the copy, the original WPF executable
was started from a retained directory. WPF displayed its configuration
read failure, opened defaults and uploaded nothing. The original settings
returned Windows sharing violation 32 on both WPF-style read and write opens,
including after a refused MSI downgrade (1603). After Rust quit, both opens
succeeded. The retained .NET profile preserved its original files.

After exporting the latest pair and reinstalling WPF, the shipping desktop
opened both asset IDs with the original Rust transfer time
`2026-12-07T03:14:40.6239792+00:00`. It uploaded just the third photo.
On the next launch all three IDs survived with no repeat transfers. The
guest shut down normally. This exercises the installed worker with a copied
profile. Direct writable adoption of the original donor remains open.
[Local trial](../tools/rust-qa/windows-local/desktop-connection/README.md#upgrade-the-installed-wpf-desktop-with-the-private-rust-client).

The private MSI has SHA-256 `64fdc39111643fc27f09d8b8a12e743923431fc8fa9e308c6c999ad9cd916864`.
The receipt is `artifacts/rust/prototype/e3342ff/checks/windows-installed-profile/verified.json`,
SHA-256 `a3bb9893debb5e540ae71dfc1dc19fec9e9595fbd36e30fb163a31a86facf929`.

The private shipping-family successor uses the eleven files from the
`8c1996c2` ZIP. Its first native client, `5f845935`, refused an unrelated
MSI and an already running WPF desktop. It also held the installed WPF
image against a second read. Windows Installer then returned error 2
before the rollback action. A read-only check on that guest opened the
same MSI with `MsiOpenPackageW` by drive-letter path and received 1619
using the volume-GUID path. Both paths returned identical original bytes.
The guest shut down normally. See
`5f84593/checks/windows-installed-cutover/observer-failure-2.json`.

The corrected client at `23caf4e4` passed a drive-letter path bound to
that same verified file. On Server 2025 the native Installer provider
recorded event 1013 for the requested failure after `InstallExecute`,
then event 1033 for the private 3.0.5 product with status 1603.
The installed WPF image retained its original NTFS file ID. This run
stopped at the rollback because the first observer expected an MSI text
log. See `23caf4e/checks/windows-installed-cutover-2/observer-failure-2.json`.

The next local 2 GiB Server 2025 x64 guest used the same client and
shipping 3.0.4 MSI. The rollback restored the registered WPF component
with its original NTFS file ID and SHA-256. The standard user reopened
WPF and saw the saved transfer. On the next attempt Windows Installer
returned 0, retired WPF and installed all eleven files from the verified
Rust ZIP. The installed Rust desktop uploaded one photo using a separate
private profile and reopened the same database, mapping and clock with
zero repeated uploads. The original .NET profile retained its files and
account time. Direct writable adoption of that profile by the installed Rust
application remains open. [Local guest procedure](../tools/rust-qa/windows-local/desktop-connection/README.md#upgrade-the-installed-wpf-desktop-with-the-private-rust-client).

The private MSI has SHA-256 `9573ca2cb3384b5c93df2389655deca0e8c113706338e93eba2aa23b3be09687`.
The guest shut down normally. The verifier compared the installed payload
and bound client, checked the native rollback records and confirmed the
VM slot had been released. The archived result is
`artifacts/rust/prototype/23caf4e/checks/windows-installed-cutover-3/verified.json`,
SHA-256 `f7d24104b67dbb2a6b93767a174009a42af36ca68f679cdc8e9e1f5f305c2425`.

### Windows short temporary paths and literal source names

The local 2 GiB Server 2025 x64 guest ran the application library under
both names of the same NTFS temporary directory. In the previous build,
`a99869d`, all 39 upload tests passed under its long name and 18 failed
under its generated 8.3 name. The test fixtures at `311504e` query the
stored long source label. All 39 upload tests passed in both runs and the
complete application library passed all 65 tests with the short temporary
path. See `311504e/checks/windows-temp-alias.json`.

A separate trial used the ordinary portable worker at `bcd0876`. Selecting
the 8.3 alias of an already mapped source retained its database, file ID,
mapping row and transfer time. Selecting a source literally named
`Camera originals~edited` saved its configuration but failed the first scan
before an upload or mapping. The guest verified the original file ID and
bytes after restart. See
`bcd0876/checks/windows-literal-source-history/source-spellings.json`.

The Linux x64 package at `37e3c37` uploaded three different originals from
`Camera originals~edited`, `TEST~7` and a third folder to private Immich
3.4.2. Removing the first two sources from the configuration allowed one
new photo in the remaining folder. Restoring the configuration reopened
all four asset IDs. The four scans uploaded 3, 0, 1 and 0 files. The
shipping .NET 10.0.12 store and the Rust store also exchanged mappings
in both writer orders and agreed on 540 read results in nine Linux
profiles, including 108 timestamp repair queries. See
`37e3c37/checks/linux-literal-source.json` and
`37e3c37/checks/storage-interoperability.json`.

The ordinary Windows x64 worker from the same commit uploaded from
`Camera originals~edited` and retained the original row on restart. The
normal-name directory also retained its mapping when selected through its
generated NTFS alias. While the watcher was running, disconnecting the
private camera drive left the neighboring folder uploading. Reconnecting
the drive resumed the camera upload. Starting the worker with that drive
already disconnected reported the missing configured directory. After
the drive returned, two more starts preserved all four asset IDs and the
account time. See
`37e3c37/checks/windows-literal-source-reconnect/source-spellings.json`.

The packaged-source tests at `d97ff1e` passed all 40 upload cases under
the long NTFS temporary path, its Windows-generated 8.3 name and a directory
with a literal tilde in its name. All 66 application-library tests passed
under the 8.3 name. The disconnected-drive and `TEST~7` timestamp-repair
checks each passed on the local Windows x64 VM. See
`d97ff1e/checks/windows-literal-history/short-temp.json`.

### Install the Rust desktop as a GNOME Flatpak

The private Flatpak from `1311dc8c` remembers which profile GNOME should
start at login. With the previous `f0659bae` package, Settings showed two
profiles as enabled and one could remove the other's login entry. GNOME
also split a profile path containing spaces in the old portal command.
After the update, confirming the desired profile registered a fixed
`--portal-login` command. Selecting B in a second window updated A's
Settings and a stale action from A preserved B's entry.

On GNOME x64, two GIO launches of the actual portal entry started B with
the same SQLite file. The hidden worker uploaded a 378-byte PNG to
private Immich 3.4.2. The downloaded original matched, the second start
reported one unchanged file, and A's photo stayed local. B then removed
the entry from Settings. The older control and updated result are
`f0659ba/checks/login-profiles-control-5/result.json` and
`1311dc8/checks/gnome-flatpak-login-1/result.json` under
`artifacts/rust/prototype`. The updated result has SHA-256
`50f81c3ff4ffe94195f5beb0a42d83c1a9196d7086de49037cc76f93f62dd914`.

The private signed update also passed directly from `a75c82dc` to
`1311dc8c` using Ubuntu helper `d26da4a7`. Two launches from the
GNOME portal entry opened the registered import token and the same database
(inode 4168). After one new upload the second start reported four unchanged
files. The returning signed .NET desktop read those four asset IDs with the
exact Rust account time and uploaded a fifth original. The private HTTP
peer counted five uploads in all. See
`1311dc8/checks/direct-login-ubuntu-1/result.json`, SHA-256
`08c4d91cd2ea297a73a5abaf52c9776317d1d5542608a1db464969a6e64826f4`.

When the origin advanced during an interrupted update through `f0659bae`,
the host waited for that intermediate release's signature to become
available again. It confirmed the intermediate version and then the latest
version. The ordinary editor and the returning .NET desktop reopened the
same transfer history. See `1311dc8/checks/advanced-origin-ubuntu-1/result.json`,
SHA-256 `43df7e83fd00b720f661680d9dd8c57987fc5a6f54e5bd8332185baf8ab8b3c7`.

The Ubuntu helper from `13e470e9` also recovered an earlier direct update
that stopped after saving its first deployment receipt. In between, the
same signed origin offered and installed the intermediate release. The
former helper refused the final upgrade. The repaired helper preserved
the unused receipt with its original inode, verified the completed
intermediate installation, and authorized the final desktop. Two GIO
starts opened the imported database. The returning .NET desktop read four
rows at `2026-12-07T05:53:00.9573204+00:00` and uploaded the fifth
original exactly once. See `1311dc8/checks/resumed-login-ubuntu-1/result.json`,
SHA-256 `365cd5d4f4c20761b29cc3cfaf49fc1ae07bf4e7086c6298ab215eb13fbb5fd1`.

The private signed GNOME x64 update from `a75c82dc` to `f0659bae`
reopened the existing writable Rust profile after its original .NET import.
The host helper refused the update while the old watcher was running. In
a second attempt the Flatpak installer finished replacing the package,
but the host helper was killed before it could authorize the new writer.
The installed worker refused to synchronize. Running the same host command
again verified the installed package and completed the interrupted update.

The selection token, profile directory, SQLite file identity and donor
receipts survived. The new editor uploaded C and reopened A, B and C in
another Flatpak instance. With both new sessions closed, a separate
installation of the old Rust package refused a scan with a new test photo.
The signed .NET 3.0.4 desktop read the exported three IDs with the Rust
account time, added D and reopened all four. The private HTTP peer counted
one upload per photo. [Update and recovery instructions](../tools/rust-qa/prototype/flatpak/README.md#update-the-installed-rust-app-with-its-imported-profile).

A second trial used a normal `flatpak --user update` before running the
helper. The new worker declined to open the imported profile. Reinstalling
the previous commit from the same signed origin reopened both IDs and their
account time. The protected update then enabled the new worker on the same
database, and all four photos transferred once across the return to .NET.
[Recover after an ordinary Flatpak update](../tools/rust-qa/prototype/flatpak/README.md#recover-after-flatpak-updated-the-application-first).

The Ubuntu-built host helper at `20e45810` also recovered after the previous
helper was stopped before the package transaction began. A normal Flatpak
update followed by a signed rollback had given the previous deployment a
new file identity. The corrected helper verified that deployment against
the same origin and retained the unused original receipt. Removing the
historical signature prevented the update. Restoring it allowed the update
on the existing database and all four originals transferred once through
the return to .NET. A separate source review covered the two writer locks,
the historical signature and resuming either side of the receipt exchange.

| Private GNOME x64 update under `artifacts/rust/prototype` | SHA-256 |
| --- | --- |
| `f0659ba/flatpak-linux-x64/immich-folder-watch.flatpak` | `16f9f2ed133ae2a843322cff7ba73897fc3720b2780b83e003aab80756ebb5d6` |
| `3ec1f6a/linux-x64/immich-folder-watch-flatpak-upgrade` | `d7320e269e721041a38dddce1a9dd4faecdd8e8a813dfe344dbce7d1dcc2a7d4` |
| `f0659ba/checks/installed-rust-update-1/result.json` | `a1103c5d77dc858fdfb03c7819f514b6672a8cb103a0f739e9bd4d485f0f5e29` |
| `20e4581/linux-x64/immich-folder-watch-flatpak-upgrade` | `5de5b064319262f71582ba01fd7d0fc60c70f51ec6fde4bb40505f425dca7dd1` |
| `f0659ba/checks/interrupted-source-ubuntu-1/result.json` | `34e9e659223b88725303d59ea450ad8fc5fb09262bf968a627bf3703c16610a3` |

The prepared x64 update from the signed .NET 3.0.4 installation to
`a75c82dc` uses the Ubuntu-built host helper at `418e5113`. In the
private GNOME session the installed editor showed the original and new
profile paths before consent. It reopened the original account time,
uploaded a second photo, then started in a new Flatpak instance with
both photos unchanged. A second deployment of the signed .NET app
could not save over the original configuration while the Rust watcher
ran. The watcher held a shared lock on the parked configuration.
[Host commands and return procedure](../tools/rust-qa/prototype/flatpak/README.md#switch-from-the-shipping-flatpak-in-the-test-account).

The installed worker exported its current settings and database. After
restoring the parked YAML and retaining that donor separately, the signed
.NET app read both asset IDs and the exact Rust account time from the export.
It uploaded a third photo and reopened all three rows. The isolated HTTP
test peer received each photo once across the switch and return.

| Private GNOME x64 components under `artifacts/rust/prototype` | SHA-256 |
| --- | --- |
| `a75c82d/flatpak-linux-x64/immich-folder-watch.flatpak` | `783fae6e1c430d9f0536a28ffdf17583663fca6d9f1fae675925b31293620880` |
| `418e511/linux-x64/immich-folder-watch-flatpak-upgrade` | `e8c463d84ea48aa13882325dc367246079f9a0769eb8ad373390f3ef56e8785c` |
| `a75c82d/checks/installed-handover-2/result.json` | `bff3f503600f02a548b18cde1b1cd5a4ca4723057a1b95b2f1a0793121c4e943` |

The Ubuntu-built updater at `210c03bb` installed the pinned Rust deployment
from the original app's per-user Flatpak origin in a private GNOME test.
The test repository used its own signing key. The updater verified the
signed ref, summary and commit before handing the update to Flatpak.
Eight negative cases covered disabled verification, missing or different
signatures and a ref pointing to the former version. Two concurrent starts
of the retired desktop were refused during installation. A repeated update
recognized the installed deployment while the installation repository was
locked. The Rust desktop opened in English and German. Returning to .NET
reopened the original database and delivered the second photo once.
The public shipping origin separately refused the unsigned candidate.
The public Rust signature remains open. This earlier test returned to the
original donor. [Native test procedure](../tools/rust-qa/prototype/shipping-handover/README.md).

| GNOME x64 receipts under `artifacts/rust/prototype/210c03b/checks` | SHA-256 |
| --- | --- |
| `positive-final/result.json` | `eafa05280e56b1fd3f5db2c0a4d3d83a947ed92c5fc6923558eec9ed0e664178` |
| `bundle-final/result.json` | `a16c37937916cba6c5f7d140d9fef97612c48f603779ebf94702e6f4083b0f73` |
| `shipping-final/result.json` | `972046df2d87b34f7dbeaa4aafb832e04a85a8d29b78043ecc685e32248b449d` |

The x64 host upgrade command at `234ea978` switched a private per-user
installation from the original .NET 3.0.4 deployment to the `4a6d0d91`
Rust bundle. It refused the update while .NET was running. After Quit,
two launches of the old app from separate session buses were refused
while Flatpak installed the verified bundle. A repeat call verified the
same installed Rust files and deployment. The GNOME editor opened in
English and German. Returning to .NET preserved the donor database and
its first mapping. Only the next photo uploaded.

On a second installation Flatpak verified the published 3.0.4 commit
and repository summary using the shipping public key. It then refused the
unsigned Rust bundle. The old deployment, keyring and verification settings
survived. The original desktop reopened its transfer and uploaded the next
photo once. Updating this signed origin requires a candidate it trusts.
Direct writable use of the .NET donor by the installed Rust editor remains open.

| Ubuntu-built host command and GNOME x64 receipts under `artifacts/rust/prototype/234ea97` | SHA-256 |
| --- | --- |
| `linux-x64/immich-folder-watch-flatpak-upgrade` | `6d9728986be42112d63a1c4914adf26ac1c977b350eb2ab043f8fe7cf33ab988` |
| `checks/flatpak-host-upgrade/result.json` | `3f68e2b48373802f48befc01981ab3ef6b485316b2efdf61e609e069e5b693f3` |
| `checks/flatpak-signed-origin/result.json` | `e57aba9f22497f074531207396cb16e46f2b0422e354f5dfb7bec1869a96dbff` |

In a private offline Flatpak installation, updating the verified 3.0.4
deployment to the actual `d97ff1e` Rust bundle
retained the original .NET profile. The installed worker found the source,
but confirming the import returned `No such file or directory`. The sandbox
lacks the host Flatpak CLI used to verify retirement. Rolling back to the
original signed commit reopened the same database inode and transfer time.
The restored .NET desktop uploaded only the next test photo.
See `d97ff1e/flatpak-linux-x64/shipping-update-control/result.json`.

A second trial uninstalled the updated Flatpak with its user data intact.
Immediately after uninstall the portable worker still found a Flatpak
instance and refused the import. Retrying after the instances exited
imported the original profile. Two GNOME sessions opened this copy. Rust
uploaded one new photo and exported a verified pair for .NET. The restored
signed desktop reopened both asset IDs and uploaded a third photo. The
loopback API peer counted one upload per photo across the round trip.
See `d97ff1e/flatpak-linux-x64/shipping-update-control-3/result.json`
(SHA-256 `1cc010e30619cf6bf9a90eaaab5185fe926a16398fd561a197c90a57ee85645b`).

At `4a6d0d91` the installed editor showed the retained .NET profile path
and directions to import it with the portable application. The English
and German dialogs both quit with the donor intact. Terminal confirmation
reported the same recovery procedure. After uninstall, the packaged GNOME
editor reopened the imported history twice and the signed desktop accepted
the exported pair. The API peer received each of the three originals once.
All 55 desktop unit tests passed. The bundle has SHA-256
`f0324cf2f051b7d66c1b5b2a74f38d5eac70225d97ff666b5c05aaa3809e470f`.
The dialog offered **Continue without importing** and **Quit**. The second
run checked the full button list in both languages and again completed the
round trip. See `4a6d0d9/flatpak-linux-x64/retained-profile-2/result.json`
(SHA-256 `d30d6bf13f711d8fe6eb6fd2662cafa2e0649baf4b6a9ade083a0971d8844642`).
Selecting **Ohne Übernahme fortfahren** opened a separate database
with no sources, credentials or transfer rows. The .NET donor remained
intact and the later portable import and return completed. On the first
attempt the accessibility action for **Quit** timed out before the second
dialog. In the completed run the English dialog exited on the subsequent
window-close command and the German editor exited on **Beenden**.
See `4a6d0d9/flatpak-linux-x64/retained-profile-4/result.json`
(SHA-256 `331bce64858165841bed5d34f688ccf9f0d6a63f7cd42ecd30ec45c834aca279`).
In a separate session the ordinary portable editor confirmed the import
after removal of the signed Flatpak, preserved an occupied destination
and resumed an interrupted import. See
`4a6d0d9/flatpak-linux-x64/guided-portable-1/result.json`
(SHA-256 `28daa32660a5fdcd496a00698862642237c1c1c6736fc300552724fa3d93c323`).

The Windows x64 package from the same commit also passed the guided switch
with the published 3.0.4 MSI. In a standard account on the local Server 2025
guest, the Rust editor refused import while WPF was installed. After
removal it copied the WPF settings and transfer and uploaded one new original.
The source retained its original settings and database. Reinstalled WPF
opened the returned pair with the same two IDs and account time, uploaded
a third photo and reopened all three rows. Both restarts sent zero uploads.
The 2 GiB guest shut down normally. See
`4a6d0d9/checks/windows-guided-handover/result.json`
(SHA-256 `e9d95bf3cff75c2de148bae4ca31f98e9b64e767f3c2e34639e9de09b4f78f96`).

The local x86_64 bundle contains both Rust executables, the project
license, the reviewed third-party notices and the desktop entry and icon.
It uses the shipping application ID and Freedesktop Platform 26.08 with
the Wayland socket. Its session bus policy grants access to the tray
watcher. The repository and installation for these trials were private.
[Build and user commands](../tools/rust-qa/prototype/flatpak/README.md).

The original packaged editor at `bcd0876` exited with
`org.freedesktop.DBus.Error.ServiceUnknown` on a fresh GNOME 51.1
installation. The filtered bus refused the portable per-profile name.
The installed editor at `27f96a5` requests its per-profile name under the
Flatpak application ID. The 50 native desktop tests passed. The two
bundle installs and ordinary uninstall retained a test file's original
inode and SHA-256. See `bcd0876/flatpak-linux-x64/gnome-start-control/result.json`
and `27f96a5/flatpak-linux-x64/user-bundle-transaction.json` under
`artifacts/rust/prototype`.

The installed `a99869d` update reported the exported application ID to
GNOME. A second ordinary launch activated the same editor and worker at
each start. Across the update the app uploaded two originals and downloaded
one from private Immich 3.4.2. The next launch repeated zero transfers.
The YAML, database identity, three asset IDs and account time survived
the restart and ordinary uninstall. The stock Documents portal refused
the external folder's shared file lock with `ENOSYS`; that original
remained untouched. The successful transfers in this run used a directory
inside the application's data. The receipt is
`a99869d/flatpak-linux-x64/stock-upgrade/result.json`.

The same package and settings with the reviewed lock-capable Documents
portal in the private test session also uploaded the externally granted
camera photo. Immich returned the original bytes. The next launch retained
all four IDs, including the photo uploaded after the update, with zero
repeated transfers. The receipt is
`a99869d/flatpak-linux-x64/granted-upgrade/result.json`.

On the stock portal a separate trial granted access to a single external
directory with a Flatpak user override. The operator entered its absolute
path in **Folders** and chose **Save and apply**. Immich received the
original once and returned identical bytes. On restart Overview showed
one unchanged file and zero uploads, downloads, pending or failed items.
The neighboring directory remained inaccessible. See
`a99869d/flatpak-linux-x64/direct-folder/result.json`.

The local bundle `a99869d/flatpak-linux-x64/immich-folder-watch.flatpak`
has SHA-256 `5ee70ae2d673664a4fa1a47a040d2188725c4727c845386e33f9ff3edbb8ae90`.
Two independent exports and reimports produced OSTree commit
`3ee8a61bffe27ffcaada1e35fcc8f3e56e421311bf069bb753bdaceadbe48668`.
The outer bundles differed in the eight-byte creation timestamp written
by Flatpak. See `a99869d/checks/flatpak-reproducibility.json`.
The combined package and runtime receipt is
`a99869d/checks/installed-flatpak-x64.json`, SHA-256
`f11ebd93138e6d650b9a83104966b86d5c68ddd38227bb41d9ceb6430f9e25fe`.

### Login startup after moving a portable update

The portable GNOME package from `1311dc8c` also passed the update from
`585aef44`. The old program path was gone before the new editor opened.
GIO and the generated systemd user service each started the new editor
and worker with the original profile and database (inode 782940). The
profile path included spaces, quotes, a percent sign, a literal backslash,
a dollar sign and backticks. The original photo and the two added after
the background starts each reached private Immich 3.4.2 once and matched
the bytes read back from the server. See
`1311dc8/checks/gnome-portable-systemd-1/result.json` under
`artifacts/rust/prototype`, SHA-256
`d97d15a3a118e3980cb2b229c796e0fd9534a5d01af9c866e4ea5f92124902d3`.

The portable x64 packages at `585aef44` passed the
[folder update procedure](rust/prototype.md#update-a-portable-installation).
On GNOME 51.1 the old program directory was removed. GIO and the generated
systemd user service each started the new editor and worker in the background
with the old profile. Every start opened the original database (inode 651098).
The photo added before the update and the two added after the background
starts each reached private Immich once. All three original files matched
byte for byte. The result is `585aef4/checks/gnome-portable-systemd-final/result.json`
under `artifacts/rust/prototype`, SHA-256
`039a57530f83dfb2a5804dd749842b11a88e902db6f549b3cfa4b83b883b5abf`.

The `585aef44` portable package also accepts the shipping desktop's mixed-case
background options. On GNOME the update from `e3342ff6` reopened the selected
profile through the login entry. Both `--AUTOSTART` and `--BaCkGrOuNd` then
started the updated editor hidden. A foreground launch activated that same
editor and worker. The two mapped originals each reached private Immich once.
The [GNOME trial](../tools/rust-qa/prototype/README.md#moving-a-portable-update-with-login-startup-enabled)
wrote `585aef4/checks/gnome-launch-aliases-final/result.json` with SHA-256
`93243e3a729a7f9edc9d84daae83c9eca44ef00d5714b592f39ca8aece706a38`.

The same revision passed on the local Windows Server 2025 x64 VM. After a
real sign-out and sign-in, Explorer started the updated editor from
`Portable Größe 50%=Fotos` with the original profile argument. The
portable starter with `--BaCkGrOuNd` and the editor with `--AUTOSTART`
each started hidden. Foreground activation reused the same editor and
worker. The three uploads and two downloads each occurred once, their five
IDs and the account time survived restart, and Job Notebook passed. The
2 GiB guest shut down normally. The archive SHA-256 is
`045b08965d4706490e462d56253a62b7a1b094b31d1e1fc4374b8774a4e44cba`
on Windows and `cc0dac456afc07be988ee9de8060eae4dfe21de18494862f0de814b5b9c8b35e`
on Linux. See `585aef4/checks/windows-portable-update/verified.json`
(SHA-256 `6a1ee797fbe06b5e76aeb4b7d62260abac1768ba74c81d5b6e90d177133f83fc`).

The portable update from `8c1996c2` to `e3342ff6` passed on both x64
desktops. Open the new package once with the existing profile before
signing out. [Update instructions](rust/prototype.md).

| Archive under `artifacts/rust/prototype/e3342ff` | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `0bee7a1b3f87dbe0a5e4417dce5758d90451813aa08c288f5e6b78e0334c78f8` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `a04e270b51c6812a46720e143e080bd0b69df39b0c1fbbc8db428cf5ae7b73fc` |

On local Windows Server 2025 x64 the standard user signed out and signed
back in. The new Explorer process started the updated editor from
`Portable Größe 50%=Fotos`. The updated worker opened the original
profile. Its five asset IDs and transfer time were preserved. Private
Immich counted three uploads and two downloads, each once. Job Notebook
also passed. The 2 GiB guest shut down normally. The combined receipt is
`e3342ff/checks/portable-update-x64.json`, SHA-256
`2b8abcbc8cf6ff0742cd3497bb7ce224979561c3cf59bddabc15d7debeb043ac`.

The `e3342ff6` Linux package repeated the update from `8c1996c2` on
GNOME 51.1. With the old directory removed, GIO and the generated systemd
user service each launched the new editor and worker with the original
profile. The program and profile paths contained literal shell characters.
Both background launches reopened the same database. Private Immich 3.4.2
returned the exact bytes for each of the three photos, each uploaded once.
Job Notebook also passed its hidden job, tray and restart checks.
See `artifacts/rust/prototype/e3342ff/checks/gnome-portable-update/result.json`
and `gnome-job-notebook/result.json` in the same checks directory.

With the earlier desktop running, an ordinary foreground launch updated
the default profile's entry. A background launch and a launch for a
different profile left it intact. Opening the new package without arguments
also recovered a registered .NET import with the old program directory
already gone. Its selection token, database and three imported asset IDs
survived. The two test photos uploaded once each. See
`gnome-portable-update-default/result.json` and
`gnome-portable-update-imported/result.json` in the same checks directory.

The [CodeQL analysis for this revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47736968143)
reported zero Windows alerts. The Linux gate reported the two existing
HTTP Digest proxy hash findings at `digest_proxy.rs` lines 28 and 29.
Both remain open under the prototype acceptance decision.

The portable packages at `8c1996c2` passed a move to a new directory on
both x64 desktops. Extract the archive and open the new copy once with
the same profile before signing out. [Update instructions](rust/prototype.md).

| Archive under `artifacts/rust/prototype/8c1996c` | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `748edbfd4f5f783ddd4c1b2dae63bf7d41f92864fbe07c22fc6b377cc29b51b2` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `1fc2445220410644e96bd41271b4ec997f5f166417955e70949e0748c83cb294` |

The local Windows Server 2025 x64 VM used 2 GiB of RAM. After a standard
user signed out and signed back in, the new Explorer process started the
editor from `Portable Größe 50%=Fotos`. The updated worker opened the
same profile. All five asset IDs and the exact account time survived.
Private Immich counted three uploads and two downloads, each once. Job
Notebook passed and the guest shut down normally. See
`8c1996c/checks/windows-portable-update/verified.json`.
Both archives were packed twice. The joint receipt is
`8c1996c/checks/portable-update-x64.json`, SHA-256
`58efd48522868bf5a0179f818874cdf5e0798cc60e0ed8fc3d79316454f6662b`.

At `8c1996c2` the GNOME editor also updates the login entry when the new
package and the existing profile each have a backslash, dollar sign and
backtick in their names. With the old directory removed, GDesktopAppInfo
and the systemd user service each started the new editor and worker. Both
opened the original SQLite database. Private Immich 3.4.2 received the
photo uploaded before the move and one new photo per background launch,
each exactly once. With the same paths the preceding `d97ff1e` editor
left its login entry pointing to the missing old executable.
See `8c1996c/gnome-literal-login-2/result.json` and
`d97ff1e/gnome-literal-profile-control-20261207/refused-update.json`.
The first service observer read the process environment during `exec`.
The successful run waited for the packaged editor image before checking
the private GNOME session.

The same archive reopened the default profile after updating with the old
editor running. A separate GNOME run opened a profile imported from .NET
from the new program folder with literal characters in its name. GIO
passed its original selection token to the editor. The worker retained
four existing mappings and both account times and added one photo. Job
Notebook completed its hidden job and reopened its saved settings.
See `8c1996c/checks/gnome-literal-login.json`.

All 56 Linux desktop unit tests passed. The CodeQL run for this Rust tree
reported zero Windows alerts and the two existing Linux Digest-proxy
alerts. Its Linux coverage verifier expected the Windows-only
`repair_model/retired_source.rs` to be active. The expectation and its
regression test now follow the module's `#[cfg(windows)]` declaration.
The verifier still requires active coverage on Windows.

The earlier `d97ff1e` packages were also packed twice with identical results.

| Archive | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `eea68b9c88c3569aaf3f74bc6bb28e711547eee867cd047c4a14e7deadadbeb2` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `237e3bee30ada9730e39e5ecf3f29023ada9f003df1d43813afc865e0e031cd2` |

On the local Windows Server 2025 x64 desktop, a standard user signed out
and signed back in. The new Explorer process started the updated editor
from `C:\ifw-ui\Portable Größe 50%=Fotos\immich-folder-watch.exe`. The worker reopened
the same profile with all five Immich asset IDs and the exact saved
transfer time. The three uploads and two downloads occurred once each.
The shortcut also updated when the old editor was open and when its folder
was gone. Job Notebook completed its background work and the 2 GiB guest
shut down normally. See `d97ff1e/checks/windows-portable-update-2/verified.json`.
The two-platform receipt is `d97ff1e/checks/portable-update-x64.json`,
SHA-256 `de756f369fa3b8154b462fb53d4aa12af1c67d08877f8f8a90ddd9ebfc599070`.

The portable editor at `37e3c37` wrote a GNOME login entry that neither
GDesktopAppInfo nor the systemd XDG generator could launch from
`Aktualisiert "50%=Größe"`. The generator looked for a directory with two
percent signs. The `6216e3c` package passed the package directory as an
argument to `/usr/bin/env -C` and both launch mechanisms opened the new
version. See `37e3c37/gnome-literal-login-control-01/refused-login.json`
and `6216e3c/gnome-literal-login/result.json`.

The `d97ff1e` Linux package opened the same private profile named
`Bilder "25%=Größe"` through GDesktopAppInfo and the generated systemd
service in GNOME Shell 51.1. The checks read the running executable paths,
the worker's open database and the private session environment. Both
background starts uploaded a new original. A subsequent foreground start
from a directory containing a literal backslash kept the working login
entry byte-for-byte, displayed the reason and uploaded another photo.
A user could also disable an entry written there by the old version.
Immich 3.4.2 received all four originals exactly once.
See `d97ff1e/gnome-literal-login/result.json` and `refusal.json`.

The same archive passed three more GNOME updates. Opening the new copy
while the previous editor was running updated the default profile's login
entry. A separate profile reopened after removal of the earlier program
directory. A profile imported from the signed .NET Flatpak retained its
selection token, its three imported mappings and the later Rust upload.
Each fresh session reopened the original database and uploaded one new
photo while hidden. Job Notebook and the startup settings check also
passed. See `d97ff1e/checks/linux-portable-update.json`.

An earlier systemd control used the host session bus when its environment
file failed to load. That temporary unit was stopped and removed. The
final service checks its private runtime before starting the editor and
the observer compares its actual home, runtime directory and bus address.

On the first local Windows run at `d97ff1e`, Overview briefly showed six
pending files while the worker was scanning. The observer read the zero
upload and download counts at that point and exited before sign-in. The
corrected observer waits for all six files to be recognized before the
live arrival and all seven after restart. See
`d97ff1e/checks/windows-portable-update/observer-failure-1.json`.

Two local offline reconstructions of the combined Windows inputs matched
all 20 files. Compared with the previous selection, three source manifests
changed to reflect the same two Rust files. Both Windows targets retained
the original dependency graphs, notices and third-party archives. The
source indices at `535124ac` used that receipt. The
[Windows x64 combined build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47704711005)
then passed. See `d97ff1e/combined-selection/verified.json`.

The separate Explorer tray compiler also rejected its older inventory
worker source pins. Before the correction, the local Windows staging
tool reproduced that refusal. With the two verified source digests at
`e38267af`, it staged all 23 inputs and passed both staging tests.
The same reviewed sources built the Linux inventory worker offline.
The [Windows x64 Explorer tray compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47707383239)
also passed. See `d97ff1e/combined-selection/inventory-worker/verified.json`.

The `37e3c37` Linux package repeated the update from `5fae0a1` on
GNOME Shell 51.1. The default profile updated its entry while the old
editor was running. An explicit profile updated it after the old program
directory was removed. The imported profile retained all three .NET
mappings and its selection token. Each new GNOME session launched the
updated editor and worker with the same database. Two photos reached
private Immich in each test, one before the update and the other while
the editor was hidden after login. See
`37e3c37/checks/linux-portable-update.json`.

The previous `5fae0a1` GNOME package kept its original absolute login command
after a copy in a second directory opened the same profile. A fresh private
GNOME session launched the old editor and worker when that directory still
existed. With the old directory removed, the XDG autostart generator produced
no service for that entry. Both controls are under
`artifacts/rust/prototype/5fae0a1` in `gnome-portable-stale-login` and
`gnome-portable-missing-login`.

The `75d9e5b` packages update the matching login entry on a foreground launch
from the new directory, including a launch that activates an already running
editor. The update preserves the selected profile and its import token. A
background launch cannot redirect startup. The Linux desktop suite passed 47
tests, including a missing old executable, a replaced entry and a disabled
entry. The Windows x64 code compiled with its tests. See
`75d9e5b/checks/portable-login-rust-checks.json`.

The GNOME trial also found that `75d9e5b` left the old login command in place
when the user's XDG configuration home was a symbolic link. The control is
`75d9e5b/gnome-linked-config-comparison/refused-update.json`. The update
at `bcd0876` follows the configured base location and still verifies the
identity of the startup directory and entry underneath it. Its 48 Linux
desktop tests and Clippy passed. See `bcd0876/checks/rust-desktop-tests.json`
and the [operator guide](rust/prototype.md).

The packaged GNOME Wayland trial registered the old version in Settings and
opened the new version from a different directory. Each case then started a
fresh private GNOME Shell session, generated the XDG autostart service and
launched its desktop entry with GDesktopAppInfo. The new editor and worker
used the original SQLite file. The default profile updated its entry while
the old watcher was still running. A separate profile retained its linked
configuration home with the old program directory already removed. The
registered Flatpak import kept its selection token and all three .NET
mappings. Each case uploaded one original before the update and a different
original while hidden after login. Job Notebook and the startup-settings
trial also passed. See `bcd0876/checks/linux-portable-update.json`.

On the local Windows Server 2025 x64 VM, the old editor remained running
while the new copy updated its Startup shortcut. Restoring the original
shortcut and moving the old directory away also recovered the new target.
The updated shortcut kept the quoted profile path, and a neighboring
shortcut remained intact. The first launch through the updated shortcut
uploaded a new photo. The restart repeated none of the three uploads or
two downloads. After an actual sign-out and sign-in, a new Explorer process
started the editor from the new folder. Its worker reopened the original
profile with all five Immich IDs and the exact saved account time. The
2 GiB guest shut down normally. See
`bcd0876/checks/windows-portable-update/verified.json`.

The first Windows Job Notebook run reached the expected NTFS refusal, but
its observer expected an older diagnostic. A second 2 GiB guest checked
the current diagnostic and passed both file and directory refusal tests.
With the product open, the notebook completed all 40 batches while hidden,
reopened from the tray, quit and recovered its saved setting on restart.
The product configuration and database matched the originals. See
`bcd0876/checks/windows-job-notebook/verified.json`, SHA-256
`0cddae22f9dd2633313592011b9d1480ac682e27fa0331d7f38cef1bf21817b4`.

The earlier packages are in `artifacts/rust/prototype/bcd0876`. Each archive
was packed twice with identical results.

| Archive | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `f89ca3025041d8ce45e899dd0968b232c85908be3a96d1124339bcc533fd60dd` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `a211a3d21936ad7bdfeeeb441a91bdb8548ba481d250743e946a3f5a6be9afce` |

The joint receipt `bcd0876/checks/portable-update-x64.json` has SHA-256
`8d961daa859272773ab67e57608033c1dff4a8352ff0f652982fdbf0033721e8`.

CodeQL analyzed 217 Rust files with 40 queries per target. Windows reported
zero findings. Linux reported the two existing HTTP Digest proxy findings.
The portable starter's existing compiler command was missing from the
workflow policy test at this revision. The check at `dfac403` includes the
exact command and its input paths for both compiler jobs. The local release
tooling suite passed its 175 runnable tests. The
[hosted release-tooling check](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47595228413/job/145910528964)
then passed all 202 tests at `b32858e`. See `bcd0876/checks/portable-update-codeql.json`.

### Starting the Windows portable package on a fresh desktop

Both programs in the `232be0d` Windows archive import `VCRUNTIME140.dll`.
The successful earlier VM trials made the QA Python directory available
to the product through `PATH`. They verified synchronization and handover
with the DLL present. A bare Windows desktop also needs a way to open
the prerequisite instructions. The portable starter uses Windows system
libraries for its first dialog and opens Microsoft's x64 runtime download
page on request. The desktop and worker still use the separately installed
Microsoft runtime.

The packaged starter is 6,144 bytes. Independent inspection of its PE
header confirmed twelve imports from three Windows system libraries and
zero delay imports. The native compiler recorded the starter's source
and executable hashes in the ZIP. Packaging the older compiler inputs with
the new packager reproduced the original `232be0d` ZIP byte for byte.

On the fresh local Windows Server 2025 x64 VM, the two `232be0d`
programs exited with loader status `0xc0000135` under the standard
account. The new starter showed the German prerequisite dialog. Cancel
exited with code 2 and left the profile and Downloads untouched. On the
next invocation OK passed the exact Microsoft Learn download address to
the default browser. The browser command line confirmed the destination.
After Windows verified the separately supplied Microsoft installer and
installed runtime 14.52.37029.0, both launches reached the ordinary
editor. The editor and its workers loaded the system DLL from System32.
The first launch used a profile argument containing spaces and the next
used the default selection. The private Immich 3.4.2 server observed three
uploads and two downloads. The second editor queried its inventory twice
and repeated zero transfers. Both editor processes exited normally.
The VM ran with 2 GiB, shut down normally and released its encrypted disk.
The desktop test runner defaults to 2 GiB. It can select 3 or 4 GiB
under the agreed RAM ceiling while retaining the host reserve. In a
separate check, QEMU reported 4,294,967,296 bytes of fixed memory and
zero hot-plugged memory for a paused guest with no disk. The shared slot
stayed locked while the guest was open and was free after Quit. See
`5fae0a1/checks/windows-optional-ram.json`.
The test observer initially read the Win32 dialog before all its child
controls appeared. It retried in the same guest and read the native
labels and button IDs. See `5fae0a1/checks/windows-clean-runtime/verified.json`.

On GNOME x64 the extracted `5fae0a1` editor and worker ran with a fresh
profile against Immich 3.4.2. Two uploads and two downloads produced four
distinct server IDs. The restarted editor queried the album twice, kept
all four originals and sent zero repeat transfers. Both editor processes
exited normally. See `5fae0a1/checks/linux-runtime-mirror.json` under
`artifacts/rust/prototype`.

The local packages are in `artifacts/rust/prototype/5fae0a1`.

| Archive | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `d1220049632578c7892ae838c2d376a0ff9e77eef27bf5b4b3c746a1ebebcc43` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `eb04b64050521451d6ce45adebf1e356754e26cb93927e8c4babd14d1ec02f2d` |

Both archives were packaged twice with identical digests. The joint receipt
`5fae0a1/checks/portable-runtime-x64.json` has SHA-256
`4ae233bc0a4858aeff348828bdb74968070a734b54a76e3142f21f3fad42516b`.
CodeQL analyzed all 216 tracked Rust source files on each x64 target.
Windows reported zero findings. Linux reported the two existing HTTP
Digest proxy findings. See `5fae0a1/checks/portable-runtime-codeql.json`.
Later packages handle the [login entry after a portable update](#login-startup-after-moving-a-portable-update).

### Restart after interrupted first profile creation

The Linux x64 package at `86e5544` left a private profile without its
final marker when a 4 KiB process file-size limit interrupted SQLite
creation. Two cold starts with the limit removed refused the directory.
A separate test refused the directory flush after the worker had written
its 45,056-byte SQLite database and 28-byte configuration. The next
start also refused that directory. The old-worker observations are
`artifacts/rust/prototype/86e5544/checks/first-profile-size-limit-reference.json`
and `first-profile-interrupted-reference.json` in the same directory.

The worker at `479e2c1` writes an initialization receipt before its first
lock file and records the identities and generations of the files it is
creating. An interruption can leave an empty or partially written SQLite
database, YAML or receipt. The next launch verifies the recorded files
and their contents before completing the same profile.

The Linux debug worker recovered an 8,192-byte database prefix in place.
The completed database held 45,056 bytes. A new photo uploaded once,
then a second scan reopened the same mapping and transfer time. The
worker also recovered after a refusal to flush the initial directory
entry and after a refusal to flush the populated active directory. It
preserved an unrelated directory, a directory containing only a foreign
empty or populated lock, and an established profile missing its marker.
On an isolated ext4 image two successive files had the same inode and
different native generation numbers. The receipt test verifies that
changing the generation invalidates a match. See `first-profile-debug.json`
and `ext4-reused-inode.json` in `artifacts/rust/prototype/479e2c1/checks`.

The portable packages use revision `232be0d`, which retains the same Rust
sources and fixes acquisition of the [reviewed egui input](rust/rw02-font-coverage.md).
A clean checkout reproduced all 213 files of the approved GUI source trees.
The [GNOME first-start trial](../tools/rust-qa/prototype/README.md#restart-an-interrupted-first-launch-on-gnome)
reopened the interrupted directory and uploaded a 378-byte PNG to isolated
Immich 3.4.2. The second launch showed one unchanged file and zero uploads,
downloads, pending files or failures. SQLite and the server retained
`bf84ccf3-3629-49eb-b9b8-f36248a21893`. Both desktop processes exited
normally. See `232be0d/gnome-interrupted-first-launch/result.json` under
`artifacts/rust/prototype`.

The installed, signed Linux 3.0.4 Flatpak uploaded the donor photo to the
local API peer. The portable GNOME editor opened the imported history,
uploaded a second original and reopened both mappings with zero repeat
transfers. The returning .NET desktop read the exported generation with
both rows. In a separate GNOME mirror against Immich 3.4.2, two uploads
and two downloads covered the root and an album folder. The next launch
kept all four IDs, original bytes and the account time. Its server log
contained no repeat transfer. See `232be0d/gnome-guided-import/result.json`
and `232be0d/gnome-bidirectional-restart/result.json`.

A second switch imported three mappings after further .NET transfers.
The portable editor uploaded a fourth original. Both an ordinary restart
and a launch from the updated login entry reported four unchanged files.
The GNOME test observer retried a stale AT-SPI node while reading Settings.
See `232be0d/gnome-guided-second-import/result.json`.

The local Windows Server 2025 x64 desktop ran with 2 GiB and a standard
user account. With 24,576 bytes free on a separate NTFS volume, Windows
returned error 112 during first profile creation. After space was freed,
the ordinary editor completed the same zero-byte SQLite file to 45,056
bytes. A second editor reopened it. In a separate process interruption
the database already held all 45,056 bytes when the worker stopped before
publishing the marker. In both cases a photo uploaded once and its
mapping survived the next start. The default profile under LocalAppData also
opened twice with the same protected marker. The installed WPF 3.0.4 app
uploaded one donor photo, Rust uploaded one further photo after import,
and the returning WPF app read both before uploading a third. Neither
reopened desktop repeated an upload. The guest shut down normally. See
`232be0d/checks/windows-first-start/verified.json`.

The second fresh Windows guest exercised all three folder modes against
isolated Immich 3.4.2. Three uploads and two downloads had five distinct
server IDs. In all six phases the server and desktop reports agreed.
The next editor start performed two inventory reads. It reported seven
unchanged files, zero uploads, downloads, pending files or failures.
The original bytes, NTFS identities, mappings and account time were
preserved. The guest shut down normally. See
`232be0d/checks/windows-transfers/verified.json`.

The local portable archives and their SHA-256 values are under
`artifacts/rust/prototype/232be0d`.

| Archive | SHA-256 |
| --- | --- |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `b4231aa36e18099995d0484dc9d4e1beca5db069625b071585a32397099d4aa0` |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `c938d7a057c181399c029331218758768685f7d3cb42443260909367a35d2c42` |

The joint receipt `checks/first-start-x64.json` in the same directory has
SHA-256 `d7e1c51464872494e0a2a50a4467b3cc3dbcbe410d597c8e34b872a3839c2e52`.

CodeQL analyzed 215 Rust sources for each x64 target at the packaged
revision. Windows reported zero findings. Linux reported the two existing
HTTP Digest proxy findings at `digest_proxy.rs` lines 28 and 29. Both
remain open under the recorded proxy compatibility decision. The separate
Windows combined and tray compiler fixtures at that revision still pinned
four older `safe-fs` sources. Two offline reconstructions reproduced all
20 selection files for the corrected manifests in `f9f035b`. Its
[combined compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47530987032)
and [Explorer tray compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47530987061)
use the corrected manifests. The two archives above use the product
binaries from `232be0d`. See
`232be0d/checks/first-profile-static.json` and
`232be0d/combined-selection/verified.json`.

### Upload batch interval and size

On Linux x64, the same saved 16-second interval and batch size of three
produced different HTTP traffic from the signed .NET 3.0.4 watcher and
Rust `0b2bb7c`. With one ready photo, the first upload arrived after
16.04 seconds in .NET and 0.97 seconds in Rust. Both sent three ready
photos within one second. The next single photo reached the server
16.98 seconds after the full batch in .NET and 0.99 seconds in Rust.
Both workers reopened all five saved mappings without a duplicate.
The [timing trial](../tools/rust-qa/prototype/README.md#upload-batch-interval-and-size)
records the HTTP arrivals and account history in
`artifacts/rust/prototype/0b2bb7c/checks/upload-batch-interval-reference.json`.

The packaged Rust worker at `86e5544` sent the first photo after
15.97 seconds, the full batch after 0.77 seconds and the next single photo
16.01 seconds after the full batch. All five asset IDs and the account
time survived restart. A manual scan sent a sixth photo in 0.77 seconds.
The signed .NET worker in the same trial took 17.04, 0.90 and 16.98 seconds
for the three monitored transfers. See
`86e5544/checks/upload-batch-interval-linux.json` under `artifacts/rust/prototype`.

On GNOME Shell 51.1 Wayland, Overview showed one pending upload before
the first request. The partial batch, full batch and next single upload
took 15.87, 0.77 and 16.01 seconds respectively. The second editor
showed five unchanged files and zero uploads. The GNOME session used
a separate unprivileged user for native filesystem notifications after
the host account exhausted its inotify quota.
See `86e5544/gnome-upload-batch-interval/result.json`. Both upload orders
preserved the arrival order of equal-time photos through a retry. Each
reopened editor showed 27 unchanged files. The signed .NET Flatpak
also read the subsequent Rust transfer. After importing the updated
.NET profile again and uploading a new photo, GNOME showed four unchanged
files and zero uploads on the next launch.
See `86e5544/gnome-guided-import/result.json`.

With 16 native watch subscriptions, a 17th folder depended on periodic
scanning. The packaged Linux worker discovered its first photo at
28.00 seconds and completed the upload at 28.76 seconds. A second arrival
during that file's stability check completed at 56.77 seconds. In the
mixed-folder trial the watcher queried the remote album at 10 and 20
seconds while a local upload waited. The two receipts are
`checks/periodic-upload-batch-linux.json` and `checks/remote-poll-batch-linux.json`.

The standard user on the local Windows Server 2025 x64 VM ran both Rust
workers, the ordinary Rust editor and the installed WPF 3.0.4 application.
The old worker sent a single photo in 0.98 seconds. The new worker took
16.00 seconds, sent a full batch in 1.08 seconds and the next single photo
16.03 seconds later. In the Rust editor the first arrival occurred during
an existing batch window. It waited 13.91 seconds, the full batch took
1.12 seconds and the next partial batch waited 16.05 seconds. WPF took
17.00, 1.97 and 16.94 seconds respectively. All four runs retained the
same five mappings and account time across restart. The Rust manual scan
sent a sixth photo in 0.89 seconds.

The WPF observer records its read-only Socket.IO polls separately. The
test peer refused all seven with HTTP 404. The installed WPF application
read the first Rust transfer after a round trip, added a third original,
and reopened without another upload. The 2 GiB guest shut down normally.
See `86e5544/checks/windows-batch-interval/verified.json` and
`86e5544/checks/upload-batch-x64.json` under `artifacts/rust/prototype`.

The four Windows x64 compiler jobs passed. CodeQL analyzed 213 Rust
sources with 40 queries per target. Windows had zero findings. Linux
reported the same two HTTP Digest proxy findings previously left open
for acceptance. See `86e5544/checks/codeql-result.json`.

### Restart after SQLite has written database pages

The x64 product at `0b2bb7c` can reopen a private profile whose main
database contains uncommitted changes. A passive editor read leaves the
interrupted database and journal intact. Its watcher recovers a separate
copy with SQLite, seals the committed state together with the original
YAML, retains both interrupted files and compares the live recovery with
that copy before starting synchronization. A concurrent SQLite writer
keeps its transaction. Ambiguous journals and multi-database transactions
still require inspection.

On GNOME Shell with Immich 3.4.2, stopping the packaged worker at the
main-database sync left three published journal records. The editor's
read-only startup command opened the saved settings and preserved both
original hashes. The normal editor then displayed the original account time at
`2026-12-04T23:21:56.5062166+00:00` and reported one unchanged file,
zero uploads and zero downloads on both launches. The same file object
remained in recovery and the other album still contained the original.
See `0b2bb7c/gnome-hot-journal/result.json` under `artifacts/rust/prototype`.
The signed .NET Flatpak read the Rust transfer. Returning to GNOME with an
updated .NET profile preserved the new account time and reported four
unchanged files after relaunch. The signed-package switch is recorded in
`0b2bb7c/gnome-guided-import/result.json`.

The Linux worker recovered the four archived NTFS transactions. The signed
.NET reader returned the same two account times to the original 100 ns.
A fifth transaction interrupted a running SQLite process after it changed
386 account rows. The worker first refused the live writer, then recovered
the same file after termination. In each case four starts uploaded zero,
zero, one and zero photos. See `0b2bb7c/checks/hot-journal-linux-x64.json`.

On the local Windows Server 2025 x64 VM, the installed .NET 3.0.4 WPF
desktop uploaded one photo. Rust imported that profile and uploaded a
second. A stopped native SQLite writer left a changed 45,056-byte
database and a 5,632-byte journal. The old Rust package refused the pair
twice. The normal Rust editor recovered the same NTFS database and photo,
with zero further uploads. In the returning WPF session, SQLite held the
Rust transfer time at `2026-12-04T23:52:13.5111864+00:00` and the
window displayed `04.12.2026 23:52:13`. WPF then uploaded a third
photo and sent zero when reopened. The same guest passed all four archived
transactions and the 386-row live-writer comparison. Its standard user
ran the tests against a local API peer. The 2 GiB guest shut down normally.
[Windows steps](../tools/rust-qa/windows-local/desktop-connection/README.md)
and `0b2bb7c/checks/windows-hot-handover/verified.json`.

On Linux, two low-space starts of `1b217e4` preserved the live profile
but left a partial backup after a failure writing the YAML or staging the
manifest. The [disk-full trial](../tools/rust-qa/prototype/hot_journal_space.py)
records all four real write failures, including the staging copy and raw
journal. Its control is `1b217e4/checks/hot-journal-space-before-cleanup-linux-x64.json`
under `artifacts/rust/prototype`. With the extracted `0b2bb7c` worker,
both YAML failures returned all 65,536 available bytes. Both manifest
failures returned all 77,824 bytes. After freeing space, each of the four
profiles uploaded one new photo and zero on the next start. The private
Linux tmpfs trial ran as UID 1000 with no effective capabilities. See
`0b2bb7c/checks/hot-journal-space-linux-x64.json`.

With 128 KiB free on a separate 32 MiB NTFS test volume, the previous
worker left 81,920 of 229,376 YAML bytes beside the snapshot. The new
worker returned all 128 KiB after both failed starts. Both retained the
live file identity and uploaded one photo after freeing space, then zero
on the next start. The Windows checks used QA revision `138631f`.
The joint receipt is `0b2bb7c/checks/x64-hot-journal-recovery.json`,
SHA-256 `9d5477d3f9f8db8ec36a25161468b87a80fd76983b74fd3f8f5cc7231cb9555f`.

All four Windows x64 compiler jobs passed for `0b2bb7c`. CodeQL ran 40
queries over 213 Rust source files per target. Windows returned zero
findings. Linux returned the same two HTTP Digest proxy findings that
remain open by decision. [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47445453172).

On GNOME Shell with isolated Immich 3.4.2, stopping the `05fbacc` worker
after a real album removal left a 12,824-byte rollback journal containing
three published records. SQLite recovered the original mapping rows on a
disposable copy. Its recovered database differed from the interrupted
main file. The original Rust profile refused two scans and retained the
same database and journal hashes. Immich saw no further transfer or album
assignment. The [desktop trial](../tools/rust-qa/prototype/README.md#a-rollback-journal-after-sqlite-writes-database-pages)
records the account time, file identity, rows, both asset IDs and the
separate database digests under
`artifacts/rust/prototype/05fbacc/gnome-hot-journal-control/result.json`.

The four archived mapping transactions from `ea8b464` gave the same
refusal on the previous x64 Linux package. Each recovered SQLite copy
matched the original database byte for byte. The signed .NET 3.0.4 clock
reader returned 638447798451234567 and 638447834451234567 ticks. On each
already recovered copy, four normal worker starts uploaded 0, 0, 1 and
0 photos. The first startup backup included the expired 2024 tombstone,
which the subsequent normal scan removed. The other mappings, both album
ownership rows and the pending timestamp repair survived. See
`artifacts/rust/prototype/05fbacc/checks/hot-journal-reference-linux.json`.

### Check the saved Immich connection with a disconnected folder

In `b6435a0`, disconnecting the only watched folder made **Check saved
connection** report a missing local path before the worker contacted
Immich. With the same folder and key the signed .NET 3.0.4 connection
checker and the Rust draft inspector both reached the server and reported
all ten permissions. The old worker succeeded when the folder returned.
The control, including its HTTP requests, is in
`artifacts/rust/prototype/b6435a0/checks/offline-folder-connection-control/baseline-signed.json`.

The saved connection button now checks credentials and the permissions
needed for the saved folder modes independently of the drives' availability.
Logging still checks its destination. Starting a scan or applying folder
settings requires their paths. On Linux x64 the packaged worker at
`05fbacc` and the signed .NET connection checker issued the same twelve
requests for a valid key and two for a revoked key. An outdated settings
revision, Scan and Apply all stopped before HTTP. The same watcher uploaded
one original when its folder returned and the YAML remained byte-identical.
In GNOME Shell 51.1 on Wayland the saved connection button completed two
checks with the folder absent. The second showed the denied optional
`album.update` permission. The restarted editor reported one unchanged
file and the peer received one upload across both sessions. See
`artifacts/rust/prototype/05fbacc/checks/offline-folder-connection-linux.json`
and `gnome-offline-folder-connection/result.json` in the same revision directory.
[Reproduce the desktop and worker comparisons](../tools/rust-qa/prototype/README.md#optional-and-required-immich-permissions-on-gnome).

On the local Windows Server 2025 x64 VM the standard user checked the
saved path `Y:\media`. Windows refused to rename the active folder with
error 32. Disconnecting its private test drive letter then made the
configured path unavailable. With the drive disconnected, the editor
reported success for the valid key and failure for the revoked key. The
same watcher uploaded one photo after the drive returned. After an ordinary
restart the editor showed one unchanged file and zero uploads. The NTFS
file ID, original bytes, asset ID and account time matched both sessions.
The first observer expected a missing-folder diagnostic from the old
worker. The repeat recorded Windows' separate missing-drive diagnostic
and verified zero HTTP requests from that worker in both cases.
[Windows steps](../tools/rust-qa/windows-local/desktop-connection/README.md) ·
`artifacts/rust/prototype/05fbacc/checks/x64-offline-connection.json`.

All four Windows x64 compiler jobs for `05fbacc` passed. CodeQL analyzed
211 Rust sources with 40 queries per target. The Windows target had zero
findings. The Linux job failed on the two previously recorded HTTP
Digest proxy findings, which remain open by decision. The separate,
deferred ARM64 run repeated the same 17 mapping fixture failures as
`7de7cdf`. [CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47436570749) ·
[ARM64 worker comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47436560275).

### Restart with a rollback journal left by the worker

The local Windows guest retained the database and journal from a stop
after the file move in `7de7cdf`. The unarmed journal held the former
contents of SQLite page 11, identical to the page still in the database.
The signed .NET 3.0.4 reader opened a copy and read the original account
clock at 639320169615046988 ticks. The old Rust package refused two starts
on the same bytes. In a separate GNOME run with Immich 3.4.2, stopping the
worker at its first journal sync after the filesystem move left a
12,824-byte journal. The old worker also refused two starts there.
The packaged controls are `checks/linux-native-journal-control.json` and
`gnome-interrupted-journal-control/result.json` under
`artifacts/rust/prototype/7de7cdf/`.

The private writer now compares the journal's saved page bytes with the
original before opening SQLite, obtains a read-only view, checks integrity
and rechecks the original files under its write reservation. Its normal
startup backup covers the whole database. Data with a published rollback
header or changed original pages still requires inspection.
[Reproduce the two restart comparisons](../tools/rust-qa/prototype/README.md#a-rollback-journal-left-before-sqlite-writes-the-database).

On GNOME, package `b6435a0` reopened twice after the same interruption
against Immich 3.4.2. Both starts showed one unchanged file, zero pending
and zero failed. The recovered file retained its inode, the original
remained in the other album and Immich received zero uploads or album
assignments. On a separate copy of the archived NTFS pair, four Linux
worker starts uploaded 0, 0, 1 and 0 photos. All four checkpoints matched
their live database. The signed .NET reader returned the original clock
and the new account's time. The signed Flatpak also completed the guided
profile switch, return to .NET and second import. See
`artifacts/rust/prototype/b6435a0/gnome-interrupted-journal/result.json`,
`gnome-guided-import/result.json` and `checks/native-rollback-recovery-linux.json`.

The standard Windows x64 user reproduced the stop after a real NTFS move
at `b6435a0`. It left a 45,056-byte database and a 4,612-byte journal.
Two starts of that same profile each reported one unchanged file, zero
transfers and zero failures. The recovered file and the copy in the other
album kept their original NTFS file IDs, bytes and modification times.
On the separately retained `7de7cdf` pair, the old worker again refused
both starts. The new Windows worker matched the Linux sequence of 0, 0,
1 and 0 uploads. The installed WPF client reopened the Rust transfer and
its account time, uploaded a third photo and repeated zero uploads after
restart. The MSI install, removal and reinstall ran on the local 2 GiB test VM.
The [Windows trial](../tools/rust-qa/windows-local/desktop-connection/README.md)
and `artifacts/rust/prototype/b6435a0/checks/x64-rollback-recovery.json`
identify the two archives, original files, readbacks and clean guest shutdown.

Four separate Linux controls used actual hot journals from interrupted
mapping inserts and replacements. Two normal starts preserved each file
pair and requested inspection. SQLite recovered the original database
byte for byte on disposable copies, including four file mappings, two
account clocks, one pending timestamp repair and two owned albums.
The SHA-256 comparisons are in `checks/hot-journal-comparison.json`.
The later Linux package `05fbacc` repeated the four refusals, reopened the
archived NTFS pair, and completed both the live GNOME interruption and the
signed Flatpak round trip. The second import reopened four unchanged
transfers. Its receipts use the same paths under
`artifacts/rust/prototype/05fbacc/`.
On a copy of the newly captured NTFS pair, the signed reader reported
639320199374645071 ticks. The old Linux package refused it twice. The
`05fbacc` worker preserved the two original rows and their timestamps,
uploaded a separate photo once and reopened the new mapping. See
`checks/second-native-rollback-recovery-linux.json` in the same directory.

### Recover an album move across process termination

With package `5ec834d`, the GNOME editor on isolated Immich 3.4.2
uploaded the photo again after the worker stopped between its SQLite
mark and its local move. Immich returned the existing asset ID as a
duplicate. The worker added that ID back to the album and the second
launch reported two unchanged files. The [GNOME comparison](../tools/rust-qa/prototype/README.md#album-membership-changes-while-gnome-is-closed)
records the request, response and independent album inventory in
`artifacts/rust/prototype/5ec834d/gnome-interrupted-move-control-confirmed/result.json`.

Product change `fdd5e53` records the intended file in the private Rust
profile before moving it. The storage worker reserves the SQLite writer,
rechecks the full mapping, moves the original through its filesystem
handle, then writes the removal mark. On restart it checks which name
still identifies that original. A previous `5ec834d` removal can use its
verified pre-removal checkpoint and membership record.

In the `7de7cdf` GNOME package, isolated Immich 3.4.2 saw two original
reads across the interrupted scan and the two restarts. It received zero
uploads and zero album assignments. Both editor starts displayed one
unchanged file, zero pending transfers and zero failures. The same file
identity appeared in recovery, and the second album kept the asset.
See `artifacts/rust/prototype/7de7cdf/gnome-interrupted-removal/result.json`.

Ten packaged Linux interruption cases covered both sides of the actual
rename, a replaced file, a restored membership and an edited recovery
copy. The older worker's exact removal mark recovered after 120 seconds
with its checkpoint and membership record. With that record withheld,
both restarts identified the occupied filename and sent zero mutations.
A genuinely new photo at the old name acquired its own asset ID. The
15 live cases and seven 257-photo cases also passed. The ext4 trial
recovered the same inode after unmounting and remounting its private image.
The [Linux reproducer](../tools/rust-qa/prototype/README.md#album-membership-changes-while-gnome-is-closed)
describes the private profiles and individual observations.

A blocked recovery path in package `667821e` left the database rows and
both originals intact but prevented a Stop checkpoint even after a later
successful scan. Product change `329f648` reports a verified failure
before rename on the individual file. After the path was freed, the
`7de7cdf` watcher completed the move and exited with code zero. Its
checkpoint contained both mappings and its next scan performed zero
transfers. An uncertain rename outcome or a failed SQLite write still
requires recovery. A process stopped within the subsequent SQLite commit
can leave a rollback journal requiring profile inspection.

The signed Flatpak 3.0.4 read the transferred rows on return. After a
second import the GNOME editor opened three existing transfers, uploaded
one new original and reopened all four on ordinary and login launches.
A separate signed .NET fixture produced two exactly 120-second tombstones
and one a single .NET tick longer. The Rust worker handled the three launches
with 3, 1 and 0 uploads. The signed donor retained its original bytes.
See `gnome-guided-import/result.json` and
`checks/signed-import-tombstones.json` in the same package directory.

On local Windows x64, the original and the current worker ran as the
standard user on NTFS. The current worker completed two starts after
a real stop before the move, keeping the other album and its file.
It also recovered the older package's removal when the historical row
and membership record agreed. An old mark without the matching membership
record produced a file-specific error and left the originals in place.
After a completed SQLite commit, two native starts of the original profile
and two of a copy repeated zero transfers. A reconstructed pre-commit
database also reopened after the native move. In a separate live run,
clearing an occupied recovery path let the same watcher finish, save a
checkpoint with both mappings and reopen with zero transfers.

The installed Windows 3.0.4 client imported into Rust and then reopened
the Rust transfer and its account time in WPF. WPF uploaded a third
photo, and the next start repeated zero uploads. All three original byte
digests were distinct. The MSI install, removal and reinstall completed
on the local 2 GiB Windows Server 2025 x64 guest.

**Windows restart at `7de7cdf`.** A real stop after the NTFS move caught
the subsequent SQLite commit. The profile contained a 45,056-byte database
and a 4,612-byte rollback journal. The next normal start returned exit code
1 before scanning and reported `the database journal requires inspection`.
The original was already in local recovery. The worker preserved the
database family and made no server changes. The raw before/after observations
and diagnostic are in
`checks/windows-guided-handover/membership-trace-1.json`. Both files
and their digests are retained in `checks/windows-guided-handover/native-after-move-sqlite/`.
The [next comparison](#restart-with-a-rollback-journal-left-by-the-worker)
uses this exact pair and the original account clock.

`checks/x64-interrupted-album-recovery.json` binds both packages to the
GNOME and Windows results. On package revision `7de7cdf`, all five
Windows x64 compiler checks passed. CodeQL analyzed 209 sources per
target. Windows had zero findings. The Linux job reported the two
previously accepted open HTTP Digest proxy findings at
`ifw-http/src/digest_proxy.rs:28–29`. [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47425232079).

### Album changes while the application is closed

The `76d04ef` GNOME package kept a previously downloaded photo in its
mirror after an independent client removed the photo from the named album
while the editor was closed. Both subsequent starts reported one failure
and one pending item. The original stayed in the second Immich album.
The [desktop control](../tools/rust-qa/prototype/README.md#album-membership-changes-while-gnome-is-closed)
used Immich 3.4.2 and a private GNOME Wayland session. Its result is in
`artifacts/rust/prototype/76d04ef/gnome-offline-album-control/result.json`.

Product revision `5ec834d` records a confirmed file and album in
the private Rust profile after download, a successful album assignment
on upload, or observation of an existing mapping. The subsequent
recovery checks the album ID, asset ID, stored mapping, original bytes
and native file identity. A conditional SQLite write refuses a row
changed since the scan. Restoring a failed operation also checks that
the same row still holds the expected tombstone. The journal adds no
columns to the .NET database. See the [operator guide](rust/prototype.md).

On Linux x64, the packaged worker moved the original file into local
recovery for both a previous download and a previous upload. For the
upload, the worker stopped after Immich confirmed album assignment and
before the next album inventory. Both restarts kept the other album and
its file, the account clock and the asset ID. The worker preserved a
same-byte replacement, a recreated album, an older unconfirmed profile
and a file whose membership returned. An incomplete inventory deferred
recovery. The signed .NET 3.0.4 reference also removed the former member
from its local mirror and kept the other copy. The package comparison is
in `artifacts/rust/prototype/5ec834d/checks/cold-album-membership-linux.json`.

The GNOME Wayland editor repeated both directions against isolated Immich
3.4.2. After Quit, another client removed the selected photo from the
configured album and kept it in a second album. On both subsequent
launches, Overview showed one unchanged file and zero uploads, downloads,
pending transfers or failures. The same inode and original filename
appeared in recovery. The worker fetched that original once to verify its
bytes. Receipts and screenshots are in `gnome-offline-download/` and
`gnome-offline-upload/` under the product revision.

On local Windows Server 2025 x64, the standard account exercised the
same seven worker cases on NTFS against a private API peer. The packaged
editor quit before the external membership change. A new editor and
worker recovered the same NTFS file and preserved its second local copy.
Overview showed one unchanged file and zero uploads, downloads, pending
transfers or failures. In a separate 257-photo run, the 257th file retained
its identity in recovery and the other 256 originals stayed in place.
The [local VM procedure](../tools/rust-qa/windows-local/desktop-connection/README.md#album-membership-changed-while-windows-was-offline)
produced `checks/windows-offline-membership/result.json`.
The 2 GiB guest shut down normally. The supervisor verified its COM1
result and removal of the encrypted scratch disk. The cross-platform
comparison is `artifacts/rust/prototype/5ec834d/checks/x64-offline-membership.json`
(SHA-256 `eedca859529b5cf9dafff841c96e67844bb1252b2d46da50a3025750c4a8ef66`).
The [download table](#try-the-local-packages) identifies both tested archives.

The same package also reopened a profile from the signed .NET 3.0.4
Flatpak. After returning to .NET, importing a second time and adding a
new photo, the ordinary GNOME launcher opened the successor profile.
Overview showed four unchanged photos, zero transfers and zero failures.
The earlier login entry was refused. See `gnome-guided-import/result.json`.

A separate ext4 trial unmounted and detached the private filesystem
between starts. After it was attached again, the mount ID changed from
373 to 1741. The recovered file retained inode 38, its bytes and its
modification time. The second local file and its album were unchanged.
Neither restart mutated the server. See `checks/offline-membership-ext4-remount.json`
under the same revision and the [ext4 procedure](../tools/rust-qa/prototype/offline_membership_remount.py).

The three changed Rust packages passed 370 tests both serially and in
parallel. The four tests that require a private TLS peer also passed
in their dedicated runs. An earlier parallel run saw a transient lock
refusal when reopening a settings-discard profile. The original log and
both passing reruns are in `checks/`. The Linux package also passed the
14 album-removal controls, the 12 mixed-folder deletion cases and all
seven 257-photo cases. The shipping reader reopened both checkpoint
generations after one recoverable trash request for the intended asset.

CodeQL checked 206 Rust sources with 40 queries per target. The Windows
target returned zero findings. The Linux target returned the two previously
deferred HTTP Digest findings in `digest_proxy.rs`. Both SARIF reports and
the [run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47406126333)
are identified by `checks/codeql-result.json`. The two optional Windows
compiler fixtures initially rejected the changed filesystem source hashes.
At `df33042` their reviewed inputs match two independent offline builds.

With the `5ec834d` control, the next scan sent the original a second
time after termination between the SQLite mark and the local move.
The peer returned the existing asset ID and the worker added it back to
the album. The second local file survived. The [process termination
comparison](#recover-an-album-move-across-process-termination) follows
this profile through the next two starts.

### Bidirectional sync with 100,000 excluded files

Product revision `76d04ef` counts eligible files when opening a
bidirectional folder. In the packaged Linux x64 worker, adding the
100,000th excluded file to a named album mirror used to prevent the only
JPEG from uploading. The preceding `87319f0` package reproduced that
failure. With the new package, one local JPEG reached the album and one
independently published JPEG reached the folder. The signed .NET 3.0.4
worker transferred the same two originals. Reopening the Rust profile
retained both file identities, both SQLite rows and the account clock.

The local deletion check still counts every entry before sending a trash
request. With 100,002 entries it kept both mappings. Once a complete scan
was possible it sent exactly one soft-trash request for the locally removed
photo. The other original survived. Independently, a missing page of the
remote inventory left the local files and database intact.
The [procedure](../tools/rust-qa/prototype/README.md#bidirectional-folder-with-many-excluded-files)
and `artifacts/rust/prototype/76d04ef/checks/large-sync-linux-comparison.json`
identify both packages, the shipping assemblies and the native results.

On GNOME Wayland, the ordinary editor opened a named mirror containing
100,000 excluded text files against isolated Immich 3.4.2. It downloaded
the independently published PNG and uploaded a different PNG from the
desktop. The server returned the original bytes for both asset IDs. After
Quit and relaunch the same two SQLite rows, file identities and account
clock survived. Overview reported two unchanged files and zero uploads,
downloads, pending transfers or failures. The result is in
`artifacts/rust/prototype/76d04ef/gnome-large-filtered-mirror/result.json`
(SHA-256 `80d14125b698a2bb458c7ec249833e1814be64930295fe06aa449b0a5389d981`).
The unnamed-library regression also passed with 512 and 513 direct album
folders, one root upload and two downloads in each case. Its restart found
all three originals unchanged. See `checks/large-album-directory-regression.json`
under the same revision for the directory ownership and low-handle controls.

The local Windows Server 2025 x64 guest reproduced the old limit on NTFS.
At 100,000 excluded files, the `76d04ef` worker uploaded and downloaded
the same two JPEGs as Linux. After restart it reported both unchanged,
with their original NTFS identities. The worker retained the mappings
when the remote inventory was incomplete. During local deletion it
refused to trash an asset with 100,001 entries still present, then sent
one soft-trash request for the correct ID when 99,999 entries remained.
The same standard account completed both guided imports from the 3.0.4
MSI and reopened the successor profile with all four photos unchanged.
The VM ran with 2 GiB RAM and shut down normally. The combined evidence
is under `artifacts/rust/prototype/76d04ef/checks/windows-guided-large-mirror/`.
The cross-platform comparison of both packages, the transfer bytes, restart
counts and import receipts is `checks/x64-mirror-and-profile.json` in the
same product revision (SHA-256 `a61bac8fb676d42b1d7a4675778f5be0a8a85a89680819fca061178e39d5d8ae`).

The offline membership limitation in this package is covered by the
[subsequent prototype](#album-changes-while-the-application-is-closed).

### Retire the login entry after importing from .NET again

In product revision `87319f0`, Settings shows the previous Rust profile
when its original login entry is still present. The user can keep the
entry or confirm its removal. The desktop checks the executable, profile
path and import token. It checks the observed file again at confirmation.
The worker holds the import registry lock during removal. Leaving Settings
releases the observed files and a later visit reads them again.
[Operator procedure](rust/prototype.md#switch-from-the-installed-net-application).

All 42 Linux editor tests and 20 worker tests passed. The Windows x64
desktop and its tests passed the MSVC type check. A competing third import
was refused while the confirmation helper held the registry and succeeded
with the same offer after release. The process test covered both input-pipe
closure and forced helper exit. Independent review identified the lock
lifetime and Settings re-entry issues in `6a0d093` and verified both fixes
in `87319f0`. The two additional Windows binding features,
`Win32_Storage` and `Win32_Storage_FileSystem`, are already covered by the
[combined source inventory](rust/rw02-combined-profile.md).
The Windows dependency versions and both Linux dependency graphs matched
the preceding desktop selection.

At `87319f0`, Linux CodeQL ran all 40 queries over 205 source paths and
reported the two known HTTP Digest findings. The Windows job stopped
before extraction because the staging script still expected the desktop's
`safe-fs` dependency only on Linux. Staging now requires that exact local
crate as a direct desktop dependency on both targets. Offline metadata
checks passed with 258 packages for Linux and 165 for Windows.
[Original CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47348047934).

At `76d04ef` the Windows extraction succeeded. Each target completed
40 CodeQL queries covering 205 verified source files. Windows produced zero
findings over 66,211 lines. The Linux gate reported the same two HTTP Digest
findings over 66,775 lines. Those two findings remain open. The artifact and
SARIF hashes are in `artifacts/rust/prototype/76d04ef/checks/codeql-result.json`.
[Analysis of the packaged revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47395956947).

On GNOME Shell 51.1 with Wayland, the signed 3.0.4 Flatpak wrote a third
photo after returning from Rust. The second import preserved that transfer
and the previous Rust directory and backups. The trial restored the actual
XDG entry created before the .NET return. Cancel preserved its file identity.
After confirmation, the editor refused a replacement inode with identical
bytes and a different startup command. Returning to Settings in the same
process found the restored entry and allowed its removal after fresh consent.
Launching the newly enabled login command opened the successor's database.
The first scan reported four unchanged files and zero uploads, downloads,
pending transfers or failures.

The initial controls exposed two timing assumptions in the observer.
The revised trial waits for the shipping worker's separate account-clock
commit and for the live editor's accessibility tree after dismissing the
dialog. Its observer source archive, signature check for the Flatpak and native result are under
`artifacts/rust/prototype/87319f0/gnome-guided-dotnet-receipt/`.
The result SHA-256 is `bb6ea245d8955dd437a96f82d5e701888748392904188dea7dbbab67b2cbcd4a`.
The same signed Flatpak round trip and login checks passed with the
`76d04ef` portable package on GNOME Shell 51.1 Wayland. Its second
import and next launch retained all four files without a repeated
transfer. The result is in
`artifacts/rust/prototype/76d04ef/gnome-guided-dotnet-final/result.json`
(SHA-256 `307b3bce6e88db5f27a74bb0e74d54124f2951394a8bea2b343fca8810fa5a6c`).

On local Windows Server 2025 x64, the `87319f0` package completed the
same switch under a standard NTFS account. WPF reopened the transfer
made by Rust, uploaded a third photo and supplied its newer state to the
second import. Rust added a fourth photo and reopened all four without
retransmitting. Cancel kept the original startup shortcut. The editor
preserved both an identical replacement file and a shortcut with different
arguments. Fresh consent removed the restored predecessor. Running the
surviving shortcut's command opened the new profile with the same four
asset IDs. The guest shut down normally. The independent verification is
in `artifacts/rust/prototype/87319f0/checks/windows-guided-retired-login-resumed/verified.json`
(SHA-256 `50bb5825597afd5f981ee361898413d945c880132e5078063c8b301a023095a5`).

### Independent desktop consumer

[Job Notebook](../tools/rust-qa/desktop-consumer/README.md) runs background
jobs with its own desktop identity, settings and log. It shares the
lifecycle, tray, platform log and filesystem crates with the product.
Its separate Cargo graph contains no Immich application,
storage or synchronization crate. Commit `1596ca8` moved the native status
notifier and Windows Shell icon operations into the shared tray library.
Product revision `c96be7e` verifies access to the notebook's private files
and uses the product's presentation mode on compatible Wayland surfaces.

The resolved third-party versions and features of the product matched
`410e26a` on all four target triples. The notebook uses a subset of those
features. Its Linux graph contains 251 external packages and its Windows
graph contains 157. See `artifacts/rust/desktop-consumer/c96be7e/dependency-comparison.json`.
The 38 product editor tests, 31 filesystem tests and four notebook profile
tests passed on Linux. A separate mount-namespace test verified refusal of
bind-mounted directories and files. Independent review confirmed the
directory and member checks before the first profile write on both systems.

On GNOME Shell 51.1 with Wayland, the notebook saved the long-batch setting
and completed 40 batches with its window hidden. Opening the tray item
showed the result, 22140, in the same process. After a hidden restart a
second launch opened the saved notebook. Its Quit action left the product
running. The trial used a private StatusNotifierWatcher and recorded four
compositor screenshots. The separate packaged-worker tests uploaded and
downloaded the expected bytes and observed zero repeat transfers after
restart. Results are in `artifacts/rust/desktop-consumer/c96be7e/` under
`gnome/result.json`, `worker-flow.json` and `sync-flow.json`.

On the local Windows Server 2025 x64 VM, the two applications ran side by
side under a standard account. Explorer's **Open** and **Quit** commands
reached the notebook process. Its hidden job completed once with the same
result as on GNOME. Launching the notebook again opened its existing
background instance with the saved setting. The product window stayed open
and its YAML and SQLite file hashes matched before and after the trial.
Adding a Guests read rule to the notebook's log or to the profile directory
made the next launch refuse the profile before writing. The first observer
attempt could not confirm the window was hidden. The repeat tracked
the notebook window by title, handle and process, and clicked its Hide
button in the same guest. Those two observer changes were tested together.
See `windows/verified.json` in the same evidence directory.

The first installation stopped at the compressed disk's RAM limit. The
completed run used an encrypted local system disk, a 2048 MiB guest and
no network interface. At least 15.46 GB of host RAM remained available.
The host confirmed normal guest shutdown, closure of the disk and its
key, and release of the VM slot. The launcher used in that trial is
`181ac61`. Commit `a947948` added independent disk-space monitoring and
bound the guest's lifetime to the supervisor from startup. Four targeted
host tests and independent source review covered that later change.
The joint receipt `artifacts/rust/desktop-consumer/c96be7e/x64.json`
ties both reproducible archives and all six executable hashes to the
observations. Its SHA-256 is
`68c8c61262f293b8c85d86a16b62e5da05ea82abed5f0f7df852665714babdf5`.
Native ARM64 consumer evidence remains open for RI-AC07.

Two offline resolutions reproduced the same 20 combined-build inputs.
Commit `68f02ab` records both Windows source indexes. Four first-party
filesystem sources changed. The four target dependency graphs, notices and
renderer archives matched the previous selection.
Commit `4c4ae2c` also updated the Explorer input manifest and paired the
product worker and editor builds for changes to notebook sources. The
five Windows compiler jobs and both Flatpak builds passed. Linux CodeQL
reported the two known HTTP Digest proxy findings at lines 28 and 29 of
`digest_proxy.rs`. Windows CodeQL reported zero findings.
[PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47339851168)
and [Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47339851054).

### Prepare a return copy for .NET

In product revision `b4941a2`, **Settings → Prepare return to .NET**
stops monitoring, runs a final scan and makes a verified copy of the saved
YAML and SQLite database. The worker keeps exclusive access through the
export. If a transfer fails, the editor stays paused so the user can fix the
problem and retry. The [return procedure](rust/prototype.md#switch-from-the-installed-net-application)
explains where to put the two files before reopening .NET.

On GNOME Shell 51.1 the signed 3.0.4 Flatpak uploaded the first photo and
the imported Rust desktop uploaded the second. The server refused the
third photo with HTTP 503. The editor reported the failure and produced
no copy. On retry the same editor uploaded the photo and displayed the
verified directory. Both exported files matched the sealed generation.
Overview showed its transfer time, and reloading externally edited settings
cleared the old return instructions. After reinstalling the Flatpak, the
.NET desktop opened all three original mappings and uploaded a fourth
photo. Each of the four accepted upload bodies occurred once. The original
.NET daily log retained its contents through the Rust handover. The
[GNOME trial](../tools/rust-qa/prototype/shipping-handover/README.md#prepare-the-net-return-in-the-gnome-editor)
records the native result at `gnome-dotnet-return-third/result.json`
under the package revision (SHA-256
`8b1b07f89884b9f57c07ba08a6f072d3ff7ff44180d21a2487cb6583f536f421`).
Two earlier GNOME runs reached the export but stopped in the observer
while checking reload. The completed run changed the saved YAML externally
to trigger the real reload action and waited for Settings to appear again.

On the local Windows Server 2025 x64 VM, cancelling the confirmation kept
the same watcher running. A new photo in an **Upload new files** folder
received two HTTP 503 replies. The German editor reported the outstanding
transfer and created no copy. After recovery it uploaded the same bytes
once with HTTP 201 and displayed the export directory in the same window.
Both exported files inherited access for the standard test account, SYSTEM
and Administrators. After reinstalling the original 3.0.4 MSI, WPF read the
three saved mappings and transfer time, uploaded a fourth photo and reopened
with all four IDs and zero repeat uploads. The release MSI matched its
recorded digest and had no Authenticode signature. The
[Windows trial](../tools/rust-qa/windows-local/desktop-connection/README.md#prepare-the-wpf-return-in-settings)
and `checks/windows-guided-return/verified.json` record the exact receipts.
The 2 GiB guest shut down normally. Its temporary storage and guest slot
were released. The joint record `checks/desktop-return-x64.json` ties the
two archives to their native results and exported file hashes (SHA-256
`0763d77e7177b7b562f57a39e8aa66d601592b4603913bba8b7295fcfc5ac17d`).

A separate packaged-worker trial retained an **Upload new files** entry
when its source directory was temporarily replaced. The ordinary scan of
the empty directory reported zero pending. The return action still found
the private queue and refused export. Restoring the source produced one
HTTP 201 and a saved mapping. The next launch sent zero repeat uploads.
See `checks/dotnet-export-queue.json` in the same revision directory.
The shipping Linux readers also verified the pre-transfer and post-transfer
checkpoint generations, and the Linux bind-mount refusal test passed.

The portable x64 packages are ready for a local trial. The broader
candidate still needs native ARM64 desktop evidence, including the
[independent desktop consumer](rust-desktop-standard.md#rds-10-proving-reuse).
At the .NET return trial revision Linux CodeQL reported the two previously
recorded HTTP Digest proxy findings. The ARM64 worker test also reproduced its previous
`UnresolvedMappingKey` failure. Commit `591c883` refreshed the separate
Windows combined-build source indexes. Two offline runs produced the
same 20 files, including identical dependency and license inputs.

### Try the local packages

The [Windows and GNOME update results](#portable-login-from-a-new-directory-at-589014bd)
give the checksums for the tested x64 pair at `589014bd`. Under
`artifacts/rust/prototype/589014b`, use
`windows-x64/immich-folder-watch-windows-x64.zip` or
`linux-x64/immich-folder-watch-linux-x64.tar.gz`. Extract the whole
archive into one directory. For an existing installation, follow the
[folder update instructions](rust/prototype.md#update-a-portable-installation).

For a first test, open **Connection** and enter the isolated Immich server's
HTTPS API URL and test key. Under **Folders**, add an empty test folder and
choose **Upload new files**. Select **Save and apply**, wait for monitoring
to start, then add a synthetic photo. Check its original in the selected
Immich album. After quitting and reopening the desktop, check that it
shows the same folder and last transfer time. The
[operator guide](rust/prototype.md) covers Windows runtime prerequisites,
[known limitations](rust/prototype.md#prototype-limitations) and the
[switch from an installed .NET test profile](rust/prototype.md#switch-from-the-installed-net-application).

### Python checks for the private transfer trials

The PR's Python CodeQL check reported five findings in the test tools.
The album peers now recognize the actual Rust and .NET Socket.IO requests.
The TLS observer prints a fixed completion message, and the isolated Immich
fixture passes its generated database password through the process that
starts its containers. The same three CodeQL queries (CLI 2.27.5) reproduced
all five findings on the earlier sources and reported zero on the corrected
files at `5808025e` and `c7f2a114`.
The [GitHub CodeQL check on `f59cad8c`](https://github.com/VoltKraft/immich-folder-watch/runs/146413554417)
passed after the [Python analysis](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47754062922/job/146413299542).

The native GNOME, .NET and packaged Rust polling results and the URL query
reports are under `artifacts/rust/prototype/585aef4/checks/python-poll-routes`.
The trusted and untrusted TLS runs, Immich 3.4.2 transfer test and both
credential-query reports are under `artifacts/rust/prototype/check-qa-credentials-20261207`.

### Video upload over HTTPS

On GNOME Shell 51.1 Wayland, the native `c7e8505` desktop sent a
six-second 1280 × 720 MP4 to Immich 3.4.2 over TLS 1.3. While the private
receiver held the request at 65,536 bytes, Overview showed **Uploading**,
`prototype-camera.mp4` and **(0 of 1)**. At that time neither Immich nor
the local database had an entry for the video. The completed upload
received HTTP 201 and a single asset ID in the selected album.

The independent API reader identified the asset as a video and retrieved
all 6,078,464 bytes before and after the ordinary desktop restart. Both
reads and the local file had SHA-256
`dd62d79a4caacd040f98ff4d4c28ebc79d0ee66fa305f6d72765b33e2d8e59d4`.
The original file identity, SQLite mapping and transfer time were stable.
There was one upload and zero repeat transfers. The signed .NET worker and
the packaged Linux Rust worker also sent the exact clip to the independent
TLS comparison peer. See the [video test](../tools/rust-qa/prototype/README.md#transfer-a-video-over-https),
`artifacts/rust/prototype/c7e8505/gnome-https-video/result.json`
and `checks/https-video-reference.json` in the same revision directory.

On the local Windows x64 desktop, Overview showed `prototype-camera.mp4`
with **Wird hochgeladen** and **(0 von 1)** while the HTTPS receiver held
the first 32 KiB of the request. The test
relay then forwarded the complete multipart body in 186 chunks to Immich.
The server created one video in **HTTPS Video** and returned the original
6,078,464 bytes through its API. Their SHA-256 matched the GNOME original.
An initial run stopped before opening the desktop because the host observer
resolved its temporary disk relative to the wrong working directory. The
repeat used the disk alongside the verified VM socket and a fresh library.
After Quit and relaunch the German desktop reported one unchanged file,
zero pending and zero failed. The NTFS file ID, mapping and account clock
matched the first launch, and the second independent API read returned the
same complete video. Both launches used TLS 1.3 with the HTTP exception off.
The VM shut down and released its temporary disks and 2 GiB allocation.
The receipt `checks/https-video-x64.json` in the revision directory joins
both package hashes, the visible filenames and the server readbacks
(SHA-256 `d23643ae663caca1713183f8a76c9bf8492bc88bde40ce9b8a8a2211d5ab0fed`).
In this package, returning to .NET after new uploads requires a final
worker scan and export from the command line.

### First desktop upload over trusted HTTPS

The `c7e8505` GNOME Shell 51.1 Wayland desktop connected to isolated Immich
3.4.2 with **Allow an unencrypted HTTP connection** off. On the first
**Save and apply**, the endpoint recorded three unknown-issuer alerts, zero
accepted handshakes and no transfers. The editor kept the proposed settings
for correction. Its private system CA bundle was then extended with the test
issuer. The same open editor applied the same URL and key and uploaded one
378-byte PNG over TLS 1.3. The server returned the original bytes and the
requested album membership. After Quit and relaunch, the original inode,
mapping and transfer clock matched. The overview reported one unchanged file
and zero repeat transfers.

The host CA bundle retained its original digest. Both editor processes used
the default trust location in their own mount namespaces, with a read-only
bundle mount and no certificate environment overrides. The two executable
hashes matched the Linux archive. See
`artifacts/rust/prototype/c7e8505/gnome-https-first/result.json`
(SHA-256 `e25b7d0ff0f45a3e6b3ba6ce1540cf098f8ba48ba4d46fe71a9b2ca76950ea7d`).

On the local Windows Server 2025 x64 desktop, the first attempt in the
standard test account produced three unknown-issuer alerts and zero HTTP
requests. Immich's library was empty. After the same editor's test issuer
was added to the user's Windows root store, the desktop uploaded the
same PNG once over TLS 1.3. After an ordinary restart the file kept its
NTFS ID, Immich asset and album IDs, and last transfer time. The watcher
reported one unchanged file. Windows confirmed removal of the temporary
issuer, shut down normally and released the 2 GiB VM. An earlier observer
stopped at Windows' certificate confirmation dialog. The successful run
repeated the refusal and acceptance in a fresh profile and library.
The joint receipt `checks/https-photo-x64.json` in the revision directory
verifies both archive hashes and the independent server and desktop records
(SHA-256 `6f4a6af6e1600396cd0233a49fb502727e8e5788aec143c9d31c234c22292057`).

In the separate [Linux worker comparison](../tools/rust-qa/prototype/README.md#first-upload-over-https-with-system-trust),
the signed .NET 3.0.4 assemblies and Rust both rejected a trusted issuer's
leaf for a different loopback address. Each attempted TLS and sent zero HTTP
requests. With a matching certificate each uploaded once, selected the album
and saved the mapping. All six successful HTTP requests used TLS 1.3.
The existing HTTP comparison for overlapping upload folders also passed.
See `checks/https-upload-reference-final.json` and
`checks/https-reference-original-http-control.json` in the same revision directory.

### Pause and resume three folder modes in one profile

The GNOME Shell 51.1 Wayland desktop from package `c7e8505` configured
three folders in a fresh profile against a private Immich 3.4.2 server.
**Upload all files** sent its existing photo. **Upload new files** skipped
its existing photo. The named bidirectional folder downloaded the first
mirror original. While monitoring was stopped, a second original was
published to the album and one photo was added to each upload folder.
The desktop retained its two mappings and the transfer clock stood still.

On resume, **Upload all files** sent its second photo and the mirror
downloaded its second original. **Upload new files** skipped the photo
placed during the pause and sent the next photo added while monitoring.
The server received three uploads and served two downloads to the desktop.
After Quit and relaunch, all five asset IDs and their album memberships,
seven local file identities, five SQLite rows and the last transfer time
matched. The reopened Overview showed seven unchanged and zero pending
or failed. The [test procedure](../tools/rust-qa/prototype/README.md#pause-and-resume-all-three-folder-modes)
uses an independent account reader to check the original bytes.

The first GNOME observer lost a temporary accessibility node after resuming.
The second run finished all six checks with two normal editor exits. See
`artifacts/rust/prototype/c7e8505/gnome-three-modes-final/result.json`
(SHA-256 `24370f23d5f214216b6fe017c03e7c420cacdaa9dcc44d2d0673b63e0b81f61b`).
The shipping .NET 3.0.4 worker from the signed Linux Flatpak independently
confirmed the two upload modes against a loopback test peer. It uploaded
the same three filenames in the same phases and kept its last transfer time
at restart. See `checks/shipping-modes-stop-start.json` in the same package
directory.

On the local Windows Server 2025 x64 VM, the German desktop configured
the same three folders and finished all six [checks](../tools/rust-qa/windows-local/desktop-connection/README.md#three-folder-modes)
on the first attempt. The standard account opened the portable editor
twice. The host received three uploads and served two downloads and verified
their bytes and album memberships against the guest's NTFS file IDs and
SQLite mappings. Both editors exited normally. On the second launch the
watcher read the mirror album again. The Overview showed seven unchanged,
zero pending and zero failed. It retained the last transfer time,
`2026-12-04T07:32:55.6862156+00:00`.

The same five original payloads and the same sequence of transfer counts
were verified on both platforms. The [operator guide](rust/prototype.md)
describes what happens in each folder when monitoring resumes. The
joint receipt is `artifacts/rust/prototype/c7e8505/checks/three-folder-modes-x64.json`
(SHA-256 `3f58da235407731b2d9d8dd3701922c59ccddd9c7da2e9e44a2620b5e4fe0cc2`).
The Windows guest shut down normally and released its 2 GiB allocation.
Its temporary disk and the isolated server's containers, network and
volumes were removed. The lowest observed host memory available was 6.36 GiB.
The three-folder trials used explicitly enabled HTTP on isolated test
networks. The [HTTPS first-launch results](#first-desktop-upload-over-trusted-https)
cover the subsequent transfer trial with system trust.

### Bidirectional mirrors with more than 512 direct folders

The archived Linux x64 package `5b4bdbe` stopped its entire mirror before
the first transfer at 513 eligible direct subfolders. The shipping 3.0.4
worker assemblies uploaded the root photo and downloaded an unassigned
original with the same 513 folders. With one empty directory removed the
Rust package also completed both transfers. See
`artifacts/rust/prototype/5b4bdbe/checks/large-album-directories-control.json`.

A second [worker fixture](../tools/rust-qa/prototype/large_album_directories.py)
includes an original in the last album directory. The old package uploaded
one photo and downloaded both originals at 512, then recorded zero requests
and zero mappings at 513. See
`artifacts/rust/prototype/5b4bdbe/checks/large-album-directory-worker.json`.

The `c7e8505` Linux x64 package completed both folder counts. Its watcher
created, renamed and removed another owned album while leaving the original
album on Immich. With the Linux worker restricted to 64 open file descriptors,
unassigned uploads and downloads still completed. At 160 descriptors, an
exchange of 80 directories retained a surviving directory's album ID and
revoked only the displaced ownership. The same watcher downloaded a newly
available album member while a second source's named album was missing.
The [source and trial](../tools/rust-qa/prototype/README.md#unnamed-library-mirror-on-gnome)
are in this revision. The receipt is
`artifacts/rust/prototype/c7e8505/checks/linux-large-album-directories.json`.

The extracted GNOME editor uploaded and downloaded one photo each at the
root and in its existing album against Immich 3.4.2. After an ordinary
restart, all four local files, server asset IDs, album memberships and the
transfer time matched. All 513 original subdirectories retained their inodes.
Two earlier runs counted the private download staging directory as an extra
album directory. The final observer checked that directory's type, ownership,
mode and empty contents separately. The desktop reported four unchanged
photos and zero repeat transfers. See
`artifacts/rust/prototype/c7e8505/gnome-many-album-folders-final/result.json`.

On the same Linux archive the signed .NET 3.0.4 Flatpak returned to a
checkpoint, uploaded its third original and handed its newer profile back
to Rust. Rust uploaded the fourth original and repeated zero transfers at
restart. The prior Rust profile retained all 31 files. The separate WAL
test preserved all nine rows from the four populated shipping tables.
See `gnome-guided-dotnet-repeat-current/verified.json` and
`checks/repeat-import-wal.json` under `artifacts/rust/prototype/c7e8505/`.
All 86 native application and worker unit tests passed, as did Clippy, the
seven duplicate-album cases and the reserved-title regression tests.

On local Windows x64, the previous and current workers ran against separate
synthetic 512- and 513-directory trees on NTFS. The previous worker
failed at 513 before making a transfer or saving a row. At each size
`c7e8505` uploaded the root photo and downloaded the unassigned and album
originals. The same three asset IDs and bytes matched the Linux worker.
After a new owned album was created, renamed and removed, the existing
album remained. A restart retained all three file identities and the clock.

In the same standard account, WPF 3.0.4 and Rust completed the two guided
switches on the first attempt. The first Rust editor showed the exact WPF
time `2026-12-04T07:06:36.0577924+00:00`. The updated import kept all
three previous rows, refused the old startup shortcut with zero watchers
and preserved the 22 original Rust profile files. One new photo uploaded.
The next ordinary launch showed four unchanged and
`2026-12-04T07:08:47.8719010+00:00`. The full host verifier accepted
the four native MSI records, desktop observations and local portable ZIP.
The 2 GiB VM shut down normally. Its memory and exclusive slot were released.
See `checks/windows-guided-repeat-and-albums/verified.json` (SHA-256
`4768e379deb62c4605d18ef47c271b666eb534d268cda9bba068003bb1f7660a`),
the two adjacent `large-album-directories-*.json` files and
`cleanup-confirmed.json`.

The local archives in `artifacts/rust/prototype/c7e8505/` each reproduced
byte-for-byte when repackaged. Windows ZIP SHA-256 is
`3f6d12a6a5c64eb804f54176465835789ffb234ad904de6990dca10d5a896654`.
Linux tar.gz SHA-256 is
`e159653451dc8d3e7e61e70ba472c804e89c712e1540b7f541a5d6b44026b159`.
The [operator guide](rust/prototype.md) covers the test accounts and
current limitations. The [three-mode desktop trial](#pause-and-resume-three-folder-modes-in-one-profile)
records the subsequent exercise of pause, resume and restart.

The [Rust CodeQL run for the package](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47283372351)
reported zero Windows alerts. The Linux zero-alert gate failed on the two
previously deferred Digest proxy findings at lines 28 and 29 of
`digest_proxy.rs`. All five Python QA annotations matched the preceding
PR head `b6075e5`. See `checks/codeql-package.json` and
`checks/python-codeql-comparison.json` in the same revision directory.

### Import again after returning to installed WPF on Windows x64

The local Windows Server 2025 x64 desktop ran the `5b4bdbe` archive
through two guided imports. After returning to WPF 3.0.4, the installed
desktop uploaded a third photo. Rust displayed the source, former Rust
profile and new destination. Cancel left the former selection intact.
After confirmation, the watcher recognized three unchanged photos and
displayed the original WPF clock, `2026-12-04T06:34:25.5328434+00:00`.
Only the fourth photo caused a new upload. An ordinary restart reported
four unchanged photos, zero transfers and `2026-12-04T06:37:08.2197036+00:00`.

All 22 existing files in the former Rust profile, including its backups,
retained their NTFS IDs and hashes. The editor refused the previous
Windows login shortcut with zero watchers. The first observer required a
literal command-line suffix and stopped on one trailing space. The second
observer compared Windows' parsed arguments with the original shortcut.
It resumed after the successful second import. Windows shut down normally
and released the 2 GiB guest.

The [independent verifier](../tools/rust-qa/prototype/shipping-handover/windows/verify_fresh_handover.py)
confirmed the second switch from the four MSI receipts, package hashes,
SQLite rows, desktop observations and original bytes. See
`artifacts/rust/prototype/5b4bdbe/checks/windows-guided-repeat-fresh/verified-second-import.json`.
One sample from the first import in this run read `Inaktiv` instead of
the initial WPF timestamp. The full-run verifier rejected that sample.
The [earlier first-switch trial](#installed-wpf-profile-and-writable-return-on-windows-x64)
captured the expected time on the same package.

### Installed WPF profile and writable return on Windows x64

The Windows x64 archive at `5b4bdbe` completed the guided profile switch
and return to WPF 3.0.4 on a fresh Windows Server 2025 desktop. WPF
uploaded the first photo and created its database in the standard account.
The portable editor displayed both profile paths and refused to import
while the MSI was installed. After uninstall, the first Rust scan found
one unchanged file. Rust uploaded one new photo, quit and found both files
unchanged on the next launch.

The reinstalled WPF application opened the verified final scan checkpoint.
Before a third photo was added, its window showed the time of the Rust
upload. Its live database retained both asset IDs, every transfer field
and the original UTC timestamp `2026-12-04T06:08:38.6008033+00:00`.
WPF uploaded the third photo, then quit normally. A separate WPF process
reopened all three mappings, displayed the new time and sent zero uploads.
The retired .NET settings and database retained their hashes and NTFS IDs.

The [procedure and independent verifier](../tools/rust-qa/prototype/shipping-handover/windows/README.md#guided-round-trip-on-a-fresh-windows-desktop)
use the original release MSI and a guest-local HTTP test peer. The three
successful transfer phases each sent one distinct original. Two observer
retries were needed. The first setup had already uploaded a seed photo
when its tray test script failed to start from DVD. The next observer
completed the fresh seed and refusal, then stopped on Windows PowerShell's
encoding of an absent executable hash. The final observer reused those
completed phases. Windows shut down normally. The 2 GiB guest and its
memory-backed disk were removed, with at least 6.00 GiB of host RAM
available throughout.

See `artifacts/rust/prototype/5b4bdbe/checks/windows-guided-wpf-fresh/verified.json`
(SHA-256 `0a86f8361fdf35761f99f32d8771e4da20c5ae2ca0a59f44c170988b9baabe3d`).
The second Windows import is recorded above. The corresponding GNOME
switch follows below.

### Return to .NET and import its newer transfers on GNOME

The current Linux x64 package `5b4bdbe` completed the guided switch to
Rust, return to the signed 3.0.4 Flatpak, and a second guided switch to
Rust on private GNOME desktops. The returning .NET application reopened
the Rust transfer and uploaded a third photo. The second Rust import showed
those three files as unchanged and kept the .NET transfer time. Rust then
uploaded a fourth photo. An ordinary restart showed four unchanged files,
zero uploads and the new transfer time. The peer received four distinct
originals across the complete sequence. All 31 existing files in the prior
Rust profile retained their identities and contents, and its old login
command refused to restart a watcher on that profile.

The [repeat-import procedure](../tools/rust-qa/prototype/shipping-handover/README.md#import-an-updated-net-profile-on-gnome)
uses the packaged editor and worker. The result at
`artifacts/rust/prototype/5b4bdbe/gnome-guided-dotnet-repeat-current/result.json`
has SHA-256 `a1981d1cc29e4a837e10246f2dc2499576313a275c07749706a5b938571a3635`.

A separate Linux worker import exercised all four populated .NET tables.
Four mapping rows, two account clocks, one pending timestamp repair and two
owned albums retained every field and row ID. A repeat import recognized the
existing destination. The source database hash stayed unchanged. See
`artifacts/rust/prototype/5b4bdbe/checks/all-four-legacy-tables.json`.

The same packaged Linux worker imported a second generation whose changes
were present only in SQLite's write-ahead log. A synthetic writer updated
all four tables and exited after committing. Another commit between the
offer and confirmation invalidated the first token. The refreshed offer
imported all nine rows with their original IDs and the latest account time
(`2026-03-01T12:00:00.0000002+00:00`). The first Rust copy retained the
earlier rows. The .NET database, WAL, SHM and settings retained their bytes
and filesystem IDs across refusal and import. The
[repeatable WAL test](../tools/rust-qa/prototype/shipping-handover/successor_wal.py)
confirmed the same nine rows and account time in a fresh private namespace.
See `artifacts/rust/prototype/5b4bdbe/checks/repeat-import-wal-replay.json`.

The [return instructions](rust/prototype.md#switch-from-the-installed-net-application)
now explain why the final scan must finish. When the peer refused one new
photo with HTTP 503, `scan --checkpoint` exited with code 1 and issued no
receipt. Stopping `watch --checkpoint` sealed the committed transfers.
The original Flatpak worker opened that export and uploaded a later photo.
The refused photo remained local and was uploaded once when the original
Rust profile resumed. The completed generation could then be exported with
the server stopped. See `artifacts/rust/prototype/5b4bdbe/checks/upload-new-handover.json`.

### First upload and restart on both x64 desktops

The local Windows and GNOME packages at `5b4bdbe` passed the first upload
and restart against isolated Immich 3.4.2 servers. Unpack the matching
archive listed [below](#connection-history-after-a-temporary-immich-outage)
and follow the [prototype guide](rust/prototype.md) to start the editor.

On GNOME 51.1 Wayland the user selected the folder in the native chooser.
On the fresh German Windows Server 2025 x64 desktop a standard user entered
the folder path in the editor and accepted the suggested **Windows Camera**
album. On each system, the saved folder and transfer time survived Quit
and relaunch. The server still had exactly one original with the uploaded
378 bytes. Windows retained the same NTFS file ID, Immich asset and album
IDs, and settings revision. The restarted watcher reported zero uploads
and one unchanged file. Both editors and their workers closed normally.
The German Overview still shows the scan counts in English.

The [local Windows trial](../tools/rust-qa/windows-local/desktop-connection/README.md#first-launch-with-a-private-immich-server)
used 2 GiB of guest RAM and no network adapter. A private serial relay
connected the packaged application to the official Immich API worker.
Background processing was disabled on this server. An initial run reached
the upload, then the observer failed to resolve the worker executable path.
The corrected observer repeated both launches with a fresh profile and
empty library. Windows shut down normally. At least 5.41 GiB of host RAM
remained available during the run.

The joint receipt at `artifacts/rust/prototype/5b4bdbe/checks/windows-real-immich-fresh/verified-x64.json`
has SHA-256 `5e1a6f6ae386ea9953df80df980909401d1cd0d7e59635f00001fea67e898608`.
It identifies the archives, both independent server reads on Windows and
the GNOME result. The subsequent profile switches on
[Windows](#installed-wpf-profile-and-writable-return-on-windows-x64) and
[GNOME](#return-to-net-and-import-its-newer-transfers-on-gnome) used the same Rust archives.
The [acceptance record](rust/acceptance.md) tracks the broader release candidate.

### Connection history after a temporary Immich outage

The portable package revision is `5b4bdbea2eba616ace125510d5477f28bc962ae0`.
The background monitor records which ping or fallback endpoint responded,
the HTTP status for a rejected request and the outcome of a transport error.
Open logs can show a previous outage after Immich recovers and after
the desktop restarts. The [prototype guide](rust/prototype.md) describes the
log levels. The [native checks](../tools/rust-qa/prototype/README.md#read-connection-history-after-a-server-outage)
exercise synthetic failures and check the saved history.

| Platform | Archive under `artifacts/rust/prototype/5b4bdbe/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `02a6987b07d44f0d8dde9b211c2f86bed022a590e29999dc6b97c1a5e4da1eea` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `e963b9922d29823379dff1078201f0b897e7f927be5d6a6dbc36f8fdf9783108` |

Both archives reproduced byte for byte. Their executable hashes match the
native compiler receipts. See `checks/verified-packages.json` in the
package directory.

On GNOME 51.1 with Wayland, a user-level session log showed the two ping
warnings, a fallback HTTP 503 error, and the next successful ping in the
same window. After Quit and a new desktop launch, the viewer showed the
same original timestamps. The empty folder made no uploads and the
account had no transfer time. See
`artifacts/rust/prototype/5b4bdbe/gnome-connection-history/result.json`.

The Windows x64 desktop passed the same test on local Server 2025 Desktop
Experience, build 26100. The standard user selected Connection and opened
the session log. Both warnings and the final HTTP 503 error were visible.
After recovery, Quit and a fresh launch, the second window showed the
same five timestamped records. Both sessions exited normally. The loopback
peer confirmed the recovered connection and the profile had zero uploads,
mappings and account clocks. See
`artifacts/rust/prototype/5b4bdbe/checks/windows-desktop-connection-final/result.json`
and `standard-session-log-outage.png` in the same directory.

The packaged Linux worker reported reachable, unreachable, recovered via
the server information fallback, and reachable via the second ping, in that
order. A later launch retained the first session. Debug, Information,
Warning, Error and None produced 11, 8, 4, 1 and 0 connection records
respectively, counting the healthy restart. The worker's log command,
private activity and configured file agreed. They contained none of the
private URL prefix, key, response headers or body markers.
See `artifacts/rust/prototype/5b4bdbe/checks/connection-history.json`.

When the first ping timed out, the round ended after 120 seconds with a
Debug diagnostic. Two HTTP 404 responses followed by a timeout on the
last fallback produced an Error and a final Debug entry. A peer closing
all three connections before sending headers produced two warnings and
an error. A separate stop test held the response to a fully received upload.
Stop closed the pending ping socket before the upload was acknowledged.
The worker then recorded exactly one confirmed upload and a subsequent
scan kept the same mapping and time. See the same directory under
`connection-deadline.json` and `connection-stop.json`.

The previous package `8a37872` correctly updated live connectivity but
left no connection entries in any of the five log levels. It also
published a late ping result after Stop while an upload waited for its
response. The signed .NET 3.0.4 file logger retained the outage and
recovery. Its monitor also distinguished first-ping and fallback timeouts.
See `artifacts/rust/prototype/8a37872/connection-history-control/`.

The private GNOME desktop also reopened a previous upload in its log viewer,
displayed a second upload in the same window and opened the saved relative
log directory in GNOME Files. The signed .NET 3.0.4 Flatpak reopened the
Rust transfer rows after a guided switch, a new transfer and return to .NET.
The original .NET daily log kept its inode and bytes.
See `gnome-live-transfer/result.json` and `gnome-guided-dotnet-final/result.json`
under `artifacts/rust/prototype/5b4bdbe/`.

The packaged Linux worker also imported the shipping 3.0.4 default settings
from a synthetic profile that had never created a synchronization database.
The offered destination reopened in a new worker process. The original YAML
kept its bytes, and the imported database contained zero mappings and zero
account clocks. This was a CLI check. See `checks/gnome-empty-shipping-import/result.json`
under the same package directory.

The regular Linux worker and HTTP suites passed 143 tests. The four
additional application tests passed against the private TLS fixtures.
Formatting and Clippy passed. The archive guide is from
`d560a4a7ab498592f7a816ea1959c917b8448a20` and documents the x64
Visual C++ runtime used by the Windows executables.

On local Windows Server 2025 x64 Core with NTFS the packaged worker passed
all four trials. The five log thresholds matched Linux, including the
empty history with logging disabled. Stop closed the unanswered ping
while the upload waited for its reply. The two timeouts took 119.97 and
120.00 seconds. The empty inbox kept its transfer clock unset. The earlier
`8a37872` guest controls reproduced the missing history and late status.
The offline Core guest used two CPUs and 2 GiB of RAM, shut down normally
and released 7.11 GiB of temporary storage. See
`checks/windows-connection-history/` and `checks/windows-core-shutdown/cleanup.json`.

The [regular PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47263415264),
including Ubuntu and both Flatpak builds, passed. Both Linux hosts passed
the [feasibility checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47263405627)
and [ordinary Ubuntu editor checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47263405748).
The five high Python QA annotations matched the previous package in location,
severity, message and details. See `checks/other-hosted.json`.

The [Rust CodeQL package checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47263415136)
verified 199 source hashes on each x64 target with zero extraction errors.
Windows reported zero alerts. Linux failed the zero-alert requirement on
the two provisionally accepted HTTP Digest proxy findings at
`digest_proxy.rs` lines 28 and 29. Only the rule indices changed in the
two SARIF results since `8a37872`. See `checks/hosted-5b4bdbe-verified.json`
and `checks/sarif-field-comparison.json`. The deferred Windows ARM64
feasibility run reproduced the same 17 mapping-key fixture failures as
the previous package.

The Windows GUI test uses a newly installed, offline Server 2025 Desktop
Experience guest. The initial setup was interrupted after 63 seconds.
A second installation reached 52% with a 10.79 GiB temporary disk before
the host RAM guard stopped the guest. The host still had 4.62 GiB of RAM
and 3.55 GiB of tmpfs available. The process exited, the guest slot was
free and the temporary disk was removed. See
`checks/windows-desktop-connection-retry/installation.json` and
`cleanup-confirmed.json` in that directory.

A separate installation with [compressed in-memory disk storage](../tools/rust-qa/windows-local/desktop-connection/README.md)
booted the same Windows image and opened the packaged editor as a standard
user on NTFS. The test process located `VCRUNTIME140.dll` version
14.51.36247.0 in the verified test runtime directory. The guest still had
2 GiB of RAM. The disk backend peaked at
9.18 GiB of additional host RAM, used zero swap and left at least 6.04 GiB
of host RAM available. The first UI observer lost foreground input. Its
first retry stopped on an unsupported PowerShell 5.1 constructor. See
`checks/windows-desktop-connection-ram/installation.json`.

The final run used the same Windows image and RAM budget. The observer
used the visible controls' UI Automation patterns. Both executable hashes
matched the ZIP. The guest requested shutdown, the disk backend exited
normally and the temporary guest was removed. Its disk used at most
9.17 GiB of host RAM with zero swap, and at least 6.23 GiB of RAM
remained available on the host. See
`checks/windows-desktop-connection-final/installation.json`.

The [GNOME first launch](../tools/rust-qa/prototype/README.md#gnome-first-launch-with-immich-342)
against isolated Immich 3.4.2 also passed on this archive. The user chose
the folder in the native dialog and uploaded a 378-byte PNG. After Quit and
relaunch, the saved folder and transfer time matched. The test account
contained one original with the uploaded bytes. Both sessions exited
normally. See `artifacts/rust/prototype/5b4bdbe/gnome-real-server/result.json`.

### Upload new files from a large folder

The preceding package revision was `8a3787200bb1df41a398841fdb8eea4abafc7215`.
**Upload new files** now establishes its baseline in folders larger than
100,000 entries. During monitoring it transfers new arrivals. An orderly
Stop also records eligible arrivals that appeared after the last scan.
At restart it checks their saved identities and contents before upload.
The [native trial](../tools/rust-qa/prototype/README.md#upload-new-arrivals-in-a-large-local-folder)
covers both paths. The bidirectional deletion checks and the separate
limit of 1,048,576 pending identities still apply.

| Platform | Archive under `artifacts/rust/prototype/8a37872/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `b9cc443e95582cfa99d70ad8d2f36e8fce0f0e463d5973da78b424a6789dce44` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `e851d0197618ef327f6f3c03d4ea244fd5bbd47d5dfed1fa36accbda466c82fa` |

Both archives reproduced byte for byte from the native compiler outputs.
See `artifacts/rust/prototype/8a37872/checks/verified-packages.json`.

On Linux x64 the previous package failed both the live scan and Stop above
100,000 entries. With the new package a live arrival reached the test peer
in 1.34 seconds. Four further arrivals in a periodic-only source were
present at Stop, before its next scheduled scan. After an offline
replacement, edit and removal, only the fourth, surviving original
uploaded on restart. The next restart kept its mapping and account
clock. Another trial started with 100,001 matching JPEGs. After 7.39
seconds the worker reported all unchanged, with zero uploads. It transferred
the next JPEG in 2.53 seconds. Peak worker resident memory was 73.1 MiB.
See `artifacts/rust/prototype/8a37872/large-upload-new/`.

The local Windows Server 2025 x64 Core guest used NTFS, two CPUs, 2 GiB
of RAM and a loopback test peer. The old package failed the live scan and
Stop above the limit. The current worker uploaded the live arrival in
16.10 seconds and reopened its mapping twice with zero duplicate uploads.
In the periodic-only folder, four JPEGs arrived before Stop. Stop finished
in 6.01 seconds with zero uploads. The next process uploaded only the
surviving original. A further restart retained its ID and transfer time.
The same guest exercised stop by command and by closed input, normal
queue restart, reordered filters and legacy account/source queues.
The current change was exercised through the packaged Windows worker.
See `artifacts/rust/prototype/8a37872/checks/windows-large-upload-new/`.
Both the previous-package control and the six current-package tests exited
successfully. An earlier setup preflight had failed in its working directory
before these runs. Windows did not complete ACPI shutdown within 240 seconds,
so QEMU ended the disposable guest. The standalone disk passed its integrity
check, the guest slot was released and cleanup freed 6.86 GiB. See
`artifacts/rust/prototype/8a37872/checks/windows-core-shutdown/cleanup.json`.

On the private GNOME desktop, the ordinary folder chooser selected a
source with 100,000 excluded files and one existing PNG before Save and
apply. The initial scan left the isolated Immich 3.4.2 account empty.
The new PNG became its only original. After Quit and relaunch both files
kept their identities, the account clock stayed the same and Overview
showed two unchanged files, zero transfers, zero pending and zero failures.
See `artifacts/rust/prototype/8a37872/gnome-large-upload-new-final/result.json`.
The original **Upload all** desktop case also passed with 100,001 entries,
one server original and two orderly desktop exits. See
`artifacts/rust/prototype/8a37872/gnome-large-upload-all-control/result.json`.
The signed .NET 3.0.4 Flatpak also reopened the rows written by this Rust
package after a guided import and return. See
`artifacts/rust/prototype/8a37872/gnome-guided-dotnet-final/result.json`.

The regular Linux suites for the worker and editor passed 100 tests.
Four additional application tests passed using their private TLS fixtures.
Formatting and Clippy passed. The packaged Linux worker reopened older
pending queues after reordered filters and rejected queues belonging to a
previous account or source. The GNOME editor also recovered the pending
original after saving the reordered filters. See
`artifacts/rust/prototype/8a37872/checks/` and
`artifacts/rust/prototype/8a37872/gnome-pending-filters/result.json`.

The [regular PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47256009960)
passed, including Linux build/test and both Flatpaks. The five high
[Python QA annotations](https://github.com/VoltKraft/immich-folder-watch/runs/144783588917)
match the previous two revisions in location, message, severity and details.
Both [native Linux feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47256002213)
passed. The [deferred Windows ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47256002213/job/144783311024)
reported the same 17 test names failing with `UnresolvedMappingKey` in the
fixture as the previous two revisions.
The [Rust CodeQL run for the package](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47256009919)
verified 199 source hashes on each target with zero extraction errors.
Windows reported zero alerts. Linux failed the zero-alert check on the two
provisionally accepted Digest proxy findings at `digest_proxy.rs` lines
28 and 29. Only the SARIF rule index changed between the two package runs.
See `artifacts/rust/prototype/8a37872/checks/hosted-8a37872-verified.json`.

This package still had a difference in the activity log. A running Rust
watcher correctly reported a temporary HTTP 503 outage and recovery.
After restart its file log and activity viewer had no record of that
outage. With the same empty upload folder and log level, the signed
.NET 3.0.4 monitor logged the failed ping routes and the HTTP status.
See `artifacts/rust/prototype/8a37872/connection-history-control/`
under `rust.json` and `signed.json`. The [following package](#connection-history-after-a-temporary-immich-outage)
covers this connection history.

### Upload all from a large local folder

The preceding package revision was `f44b0aecdc06553a388ea48446b56f81bf2f3dca`.
**Upload all** can scan an existing local folder with more than 100,000
entries and reopen a source with more than 100,000 saved mappings. The
[desktop guide](rust/prototype.md) covers setup. The
[three native trials](../tools/rust-qa/prototype/README.md#upload-all-from-a-large-local-folder)
cover extension filtering, transfer order and saved history.

| Platform | Archive under `artifacts/rust/prototype/f44b0ae/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `27020a1bd7f6cafaaf46e756ada6bad0a0a8601c2fbab855407c430af06b0d5d` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `501d6c49684fbe6d82574813b5015faae7f2e7a662e14821f6901dc79ce68749` |

Both archives reproduced byte for byte from the native compiler outputs.
GitHub built the Windows executables. The Windows worker ran on local NTFS.

The worker visits each entry through the open directory and retains the
files matching the configured filters. It finishes the source inventory
before offering an upload. With many matching photos, memory use grows
with their number. A manual scan now gives newly observed files time to
settle after their first inventory completes. When reopening a history,
the worker validates the complete source before returning paths in pages of
up to 512 paths or 1 MiB. A stale page cannot authorize a mapping removal.
Bidirectional deletion and remote inventory retain their existing limits.

The previous package `0892ad1` stopped at 100,001 entries before its first
transfer on Linux and local NTFS. At exactly 100,000 entries the same
eligible photo uploaded and stayed mapped on restart. The signed .NET
3.0.4 Linux worker uploaded that photo with all 100,001 entries present.
The earlier Rust package also refused to reopen a source with 100,001
mapping rows. See `artifacts/rust/prototype/0892ad1/upload-all-local-limit/`
and `artifacts/rust/prototype/0892ad1/checks/windows-large-inventory/`.

On Linux x64 the filtered folder uploaded four distinct originals, including
one discovered by a manual scan with a one-second file readiness timeout.
The all-JPEG trial reported 100,001 pending, uploaded the oldest photo
first and left 100,000 pending when the test stopped. The worker's peak
resident memory in that trial was 72.9 MiB. The history trial retained
100,000 complete SQLite rows including their row IDs, removed the absent
photo's mapping and uploaded the new original. A cold scan preserved the
new asset ID and account clock with zero repeat uploads. See
`artifacts/rust/prototype/f44b0ae/large-upload-inventory/`.

On local Windows x64 the filtered source also uploaded four originals and
kept its two earlier mappings and clock on the intermediate cold restart.
The history scan took 22.76 seconds. It removed only the missing mapping,
preserved the other 100,000 rows and added the new photo. The next process
reopened that state in 17.91 seconds with zero repeat transfers.
See `artifacts/rust/prototype/f44b0ae/checks/windows-large-inventory/`
under `filtered.json` and `history.json`. This was a worker trial on a
fresh offline Server 2025 Core x64 installation with 2 GiB and local NTFS.

The Windows folder with 100,001 matching JPEGs needed a longer first scan.
The first 300-second trial ended before any scan report. In a separate
fresh guest overlay, the worker reported all 100,001 pending, uploaded the
oldest original at 767.77 seconds and left 100,000 pending. Its peak
working set at that report was 69.8 MiB. The peer bytes, album ID, saved
mapping and account clock matched the selected original. The trial stopped
after this first batch. Use `--timeout-seconds 900` for this Core guest.
See `artifacts/rust/prototype/f44b0ae/checks/windows-large-inventory/eligible.json`.
The worker and test program exited successfully. After the ACPI request,
the host ended this disposable overlay at its 75-second shutdown deadline.
The earlier filtered trial recorded a guest-initiated shutdown on a separate
overlay. The earlier Desktop Experience backing image with reported
checksum errors was not used for these tests.

On GNOME the ordinary folder chooser selected a directory containing a
PNG and 100,000 excluded files at first Apply. The isolated Immich 3.4.2
server returned the 378 original bytes. After Quit and relaunch, Overview
reported one unchanged file, zero pending, zero transfers and zero failures.
The same server asset, local file identity, folder and account clock survived.
See `artifacts/rust/prototype/f44b0ae/gnome-large-upload-restart/result.json`.

The signed .NET 3.0.4 Flatpak supplied the profile for a guided GNOME
switch. Rust reopened that profile, and the shipping desktop could read
the post-transfer rows on return. See
`artifacts/rust/prototype/f44b0ae/gnome-guided-dotnet-final/result.json`.
The extracted worker also passed the overlapping upload-source trials
in both source orders and the final inventory on ordinary watch exit,
including an unavailable source alongside a healthy source. See
`artifacts/rust/prototype/f44b0ae/checks/` under
`overlapping-uploads.json` and `upload-new-stop-inventory.json`.
The three-mode GNOME desktop trial sent one recoverable trash request
for the removed mirror asset. The subsequent restart reported three
unchanged and zero transfers, pending items or failures. See
`artifacts/rust/prototype/f44b0ae/gnome-three-modes/result.json`.

The native Linux storage, filesystem and worker suites passed 366 tests.
Four further tests passed against their required private TLS peers, including
the system's refusal of an untrusted issuer. Clippy passed for the three
packages. The large SQLite test read 100,001 mappings with 72,000,720 bytes
of album names alone, including the smallest and largest signed row IDs.
An independent review identified a stale read incorrectly counted against
worker shutdown. The regression checks the refusal, a fresh retry and a
clean stop. See `artifacts/rust/prototype/f44b0ae/checks/`.

The [PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47247616882)
passed, including Linux build/test and both Flatpaks. Both Linux
[native feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47247607323)
passed. The [deferred Windows ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47247607323/job/144754768481)
reported the 16 previous test failures plus the new incomplete-inventory
test. All 17 stop while constructing the fixture with `UnresolvedMappingKey`.
The new test's assertions were not reached on ARM64. The five
[Python QA annotations](https://github.com/VoltKraft/immich-folder-watch/runs/144755078053)
match the parent revision in location, message and severity.

[Rust CodeQL for the exact package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47247616855)
checked 199 source hashes on each target. All 11 changed Rust files were
active in both analyses and neither target reported an extraction error.
Windows has zero alerts. Linux still fails its zero-alert check on the two
provisionally accepted Digest proxy findings at lines 28 and 29 of
`digest_proxy.rs`. Both complete SARIF findings match the previous
package. See `artifacts/rust/prototype/f44b0ae/checks/hosted-f44b0ae-verified.json`.

The same package still encountered a limit in **Upload new**. On a running
Linux x64 watcher with 99,999 excluded files and one existing JPEG,
adding a second JPEG reached the separate 100,000-entry limit. Its
upload waited and Stop returned exit 1. Removing one excluded file and
restarting recovered the pending photo. A further arrival also recovered
in the same running watcher once the source returned to 100,000 entries.
The signed .NET 3.0.4 worker uploaded above the boundary and stopped
normally. Both comparisons exercised periodic observation. See
`artifacts/rust/prototype/f44b0ae/large-upload-new-control/` under
`rust.json`, `small.json` and `shipping.json`.
The [following revision](#upload-new-files-from-a-large-folder) covers both
the running worker and its final inventory at Stop.

### Remove a watched folder without changing its neighbor's album

The preceding package revision was `0892ad1b16299840a7522444361119e1e55644af`.
Each folder in the open editor has its own undo history. Removing a row
keeps the neighboring folder's edits with that folder. A freshly opened
draft starts a new history for each row, even when the saved settings
have the same revision.

Extract the full [portable package](rust/prototype.md) and start the
desktop executable. Both archives reproduced byte for byte.

| Platform | Archive under `artifacts/rust/prototype/0892ad1/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `e06ac77f0281123fad89471e06ea4358437ca378932841a157debe0025209ad2` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `5c3e35eea96f606a6f517b4a67ca8b72f5e0383a9e2004d74a403635551a0164` |

The previous package `3aa402b` reproduced the same error on GNOME and
local Windows x64. After editing A's album and removing A, editing B's
album and pressing Ctrl+Z copied A's album into B. Saving and uploading
a photo from B put the original in A's album. The GNOME control recorded
the upload, its album assignment and the SQLite mapping. See
`artifacts/rust/prototype/3aa402b/gnome-folder-undo-transfer/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261204/folder-undo-3aa402b-01/`.

The previous GNOME editor also sent an Immich access warning when
**Save and apply** rejected an empty folder list before making any
HTTP request. A real HTTP 403 followed in the same 7.65-second trial
and received no desktop warning. The saved settings, transfer
clock and running watcher survived both refusals. The new package uses
the worker's actual access report to trigger the warning. A proxy or
TLS setup error has its own failed URL result. See
`artifacts/rust/prototype/3aa402b/gnome-folder-local-rejection/result.json`.

The shipping WPF and Avalonia 3.0.4 handlers remove the selected object
from the draft. The shipping validator requires a source for Apply, and
the shared apply service checks the draft before saving or restarting.
The 21 selected .NET navigation, apply and SQLite tests passed. The
Rust desktop passed 38 tests and Clippy, and the worker library passed
66 tests. See `artifacts/rust/prototype/folder-removal-qa/` under
`shipping-reference.trx`, `desktop-test.log`, `desktop-clippy.log`
and `worker-library-test.log`.

The corrected archive on GNOME kept Beta with folder B through four undo
operations. The subsequent upload went only to Beta. Removing the watched
folder through the editor preserved the original files, mappings and
transfer clock. Only the remaining source supplied the two new photos
across the next launch. An empty folder list made zero HTTP requests and
showed zero access warnings. A genuine HTTP 403 in the same 7.59-second
trial produced a clickable warning. See
`artifacts/rust/prototype/0892ad1/checks/gnome-folder-removal.json`.

The local Windows Server 2025 x64 guest also kept Beta through four
Ctrl+Z operations, sent B's photo to Beta and reopened that album.
Canceling the removal preserved both folders. After confirmation and
Apply, only A supplied new photos, before and after restart. An empty
draft generated zero HTTP requests and zero Explorer warnings. The
real HTTP 403 produced one Explorer warning during the same 10.05 seconds.
The previous Windows package had shown its only warning on the local
rejection. A real Windows automatic proxy setting also produced the
specific URL diagnostic for both the draft check and paused Apply.
The control restored the original proxy settings. See
`artifacts/rust/local-windows-server-2025-x64/20261204/` under
`folder-review-0892ad1-01/verified.json` and
`folder-rejection-3aa402b-02/verified.json`.

The local WPF 3.0.4 test profile from the SHA-256-verified release MSI
retained the original NTFS file ID, mapping and account clock during
guided import. Rust recognized that original on its first scan and sent
one new photo. The next ordinary launch reported two unchanged and zero
uploads, downloads, pending items or failures. See
`artifacts/rust/local-windows-server-2025-x64/20261204/guided-import-0892ad1-reserve-01/verified.json`.

The Windows first launch and named-album mirror against isolated Immich
3.4.2 sent two different originals and received one independently
published photo. A new desktop session reported three unchanged with
zero repeat transfers. The server returned the three expected original
digests and album memberships. Both runs completed the application check.
During the first guest shutdown Windows displayed
`KERNEL_DATA_INPAGE_ERROR (0x7A)`. On a fresh overlay, QEMU reported two
read errors on the virtual system disk during shutdown. The guest then
signaled shutdown and QEMU exited normally. Host Btrfs reported 18
checksum failures on three inodes during the two runs. Three involved
inode 28192160, the retained `prototype-dqucjn_x/overlay.qcow2` backing
shared by the test guests. The filesystem's reported corruption counter
rose from 700 to 717 during the observed interval. The cause of the
checksum mismatches is unresolved. The VM is stopped. For subsequent
Windows trials use a verified healthy image and storage. Both complete
portable archives were reread after these errors. The archive digests
and every payload digest matched the recorded builds and the manifests
inside the packages. See
`artifacts/rust/prototype/0892ad1/checks/` under `windows-local-x64.json`
and `windows-shutdown-host-btrfs.json`.

Against isolated Immich 3.4.2, a local change and a remote change waited
while their bidirectional folder was removed. Adding it back sent one
original in each direction. All five originals, both album assignments and
the two original file identities were verified. The final restart had
five unchanged and zero transfers. GNOME first launch against a second
isolated Immich instance kept one 378-byte original after restart.
The signed .NET Flatpak 3.0.4 profile also completed the guided switch.
The shipping desktop could read the post-transfer rows on return. See
`artifacts/rust/prototype/0892ad1/` under `remove-readd-immich.json`,
`gnome-first-launch-immich` and `gnome-guided-dotnet-final`.

On GNOME a denied album update was optional for the upload-only case.
It uploaded one original with zero membership writes. For the mode
requiring album updates, the denial preserved the running watcher and
saved YAML. See `artifacts/rust/prototype/0892ad1/gnome-permission-scope/result.json`.
All three modes also ran in one GNOME profile. Deleting a synchronized
file issued one recoverable trash request for its asset ID. The restarted
watcher reported three unchanged and zero uploads, downloads, pending
items or failures. See `artifacts/rust/prototype/0892ad1/gnome-three-modes/result.json`.

This package exposed an issue with more than 100,000 entries in
**Upload all**. With one JPEG and 100,000 empty
files excluded by extension, two starts of this Linux package both
reported `directory enumeration limit reached`. No upload or mapping
was created. Removing one excluded file let the unchanged JPEG upload
once and stay mapped across restart. The shipping worker from the signed
Linux x64 .NET 3.0.4 Flatpak uploaded the same JPEG with all 100,001
entries present. It saved the album mapping and account clock and stopped
normally. The [subsequent package](#upload-all-from-a-large-local-folder)
addresses the local upload inventory and its saved mapping history.
See `artifacts/rust/prototype/0892ad1/upload-all-local-limit/`
under `result.json` and `shipping.json`.

GitHub's separate [default CodeQL check](https://github.com/VoltKraft/immich-folder-watch/runs/144725092369)
lists five open findings in Python QA tools. Their file names, lines and
rules are the same as in the
[previous check](https://github.com/VoltKraft/immich-folder-watch/runs/144716525195).
The portable archives contain the desktop, worker, notices and package
metadata. The annotated Python tools run in the test environment.

The [regular PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47240083814)
passed, including the x64 Linux build and tests and both Flatpak
architectures. The [native Linux x64 feasibility job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47239750724/job/144727983925)
also passed. Windows x64 runtime checks used the local 2 GiB guest.
The deferred [Windows ARM64 feasibility job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47239750724/job/144727984335)
reproduced the same 16 mapping-key failures as the previous package.
The [ARM64 editor run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47239750631)
stopped at the same source-index check.

[Rust CodeQL for the exact package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47240083807)
accounted for all 199 tracked Rust files on each target, with zero files
reporting extraction errors. Windows had zero alerts. Linux still fails
its zero-alert check on the two agreed Digest proxy findings at lines
28 and 29 of `digest_proxy.rs`. Both findings retained their locations,
messages, fingerprints and data flows. Only their numeric rule indexes
in SARIF changed. See
`artifacts/rust/prototype/0892ad1/checks/hosted-0892ad1-verified.json`.

### Keep the selected folder when a profile is reordered

The preceding [local prototype](rust/prototype.md) used
`3aa402bbfd6a7b32063b07924e14886b3250b376`. Reloading saved settings
keeps the selected folder by its exact path. If that path disappears,
the selection moves to a neighboring row. An outstanding folder chooser
or removal confirmation is discarded if its original target cannot be
identified unambiguously.

Extract the entire archive and follow the [desktop instructions](rust/prototype.md).
Both archives reproduced byte for byte from the compiler outputs.

| Platform | Archive under `artifacts/rust/prototype/3aa402b/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `990eceb563d55b6d4ca135b2fd60f732c6b3aa12463022b3198a38e7c892bfd6` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `6f40fcfca3c6eec450709852a50a00c5a077bf24778b15abea14d90ad98bf49e` |

In the preceding package `2ed9f69`, the GNOME editor selected folder B
and its album Beta. An external save reordered the same folders from A, B
to B, A. **Reload saved profile** then selected A. Editing the album and
saving in the ordinary editor uploaded A's photo to the edited album.
B's photo remained in Beta. The same edit in the preceding Windows x64
desktop also sent A's photo to the edited album. The mismatched
destinations survived restart on both hosts. See
`artifacts/rust/prototype/2ed9f69/gnome-folder-selection-control/result.json` and
`artifacts/rust/local-windows-server-2025-x64/20261203/folder-selection-control-2ed9f69-02/verified.json`.

On GNOME, repeating the edit with `3aa402b` kept B selected. The peer
received A's original in Alpha and B's original in the newly selected
album. Both file identities, SQLite mappings and remote assignments
survived restart with zero repeat uploads. On this same package the
two warning types arrived within 3.76 seconds in either order. The
GNOME Shell updated the unread warning after 300.27 seconds, returned
its original ID and kept one visible entry. A real click opened the
diagnosis in the original editor. See `artifacts/rust/prototype/3aa402b/`
under `gnome-folder-selection`, `gnome-distinct-{access,sync}-first` and
`gnome-distinct-retained`.

The local Windows Server 2025 x64 desktop also kept Camera B selected
and showed its original album Beta immediately after the reload. Changing
the album sent only B's photo to the edited destination. The two
originals had the same digests, asset IDs and album IDs as on GNOME.
The next launch retained the NTFS identities, mappings and account clock
with zero repeat uploads. See
`artifacts/rust/local-windows-server-2025-x64/20261203/folder-selection-fixed-3aa402b-01/verified.json`.

Explorer showed exactly two warnings per trial, 3.737 seconds apart
for access first and 4.254 seconds apart for synchronization first.
The original watcher completed its control transfer after recovery.
See `artifacts/rust/local-windows-server-2025-x64/20261203/notification-order-fixed-3aa402b-01/verified.json`.

The ordinary GNOME editor on first launch uploaded a 378-byte original
to isolated Immich 3.4.2. After restart the server still held one
original, and the saved folder and transfer clock matched. See
`artifacts/rust/prototype/3aa402b/gnome-first-launch-immich/result.json`.
On the Windows first launch and named-album mirror, Immich accepted two
different uploads and served the independently published original once.
The next desktop launch reported three unchanged and zero repeat transfers.
See `artifacts/rust/local-windows-server-2025-x64/20261203/shared-album-spot-3aa402b-01/verified.json`.

The same Linux package ran all three modes in one profile. The upload-all
inbox sent its existing photo, the upload-new inbox sent its new arrival,
and the mirror received two originals. Removing one mirror file issued one
recoverable trash request for its ID. The restarted watcher reported three
unchanged and zero uploads, downloads, pending items or failures. A separate
run against Immich 3.4.2 compared four different PNG originals and confirmed
that only the removed mirror asset was in the trash. See
`artifacts/rust/prototype/3aa402b/{gnome-three-modes/result.json,three-modes-immich.json}`.

The shared three-mode profile also passed on local NTFS. The Windows
editor sent one soft-trash request and restarted its watcher with three
unchanged and zero repeat transfers. The worker passed all twelve
mixed-source cases and preserved the remote original when another inbox
held a hard link or a junction exposed the same file. See
`artifacts/rust/local-windows-server-2025-x64/20261203/mixed-mode-final-3aa402b-04/verified.json`.
On an earlier run Windows displayed `KERNEL_DATA_INPAGE_ERROR (0x7A)`
during shutdown after writing its passing application result. An
intermediate repeat also passed the product trial, but the host recorder
stopped at the first power event. The final run on a fresh 2 GiB overlay
using the same test DVD recorded the guest-requested shutdown 8.093
seconds after the power button, followed by QEMU exit zero. The backing
images were intact and the guest slot was free. The earlier stop code's
cause remains undetermined. The [Windows test procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md)
and `artifacts/rust/prototype/3aa402b/checks/windows-local-x64.json`
identify all five native trials and their outcomes.
The first combined run exposed an obsolete check that prohibited the
uploaded filename anywhere in the private activity history. Its Linux
control failed the same check. The updated trial requires the exact
successful upload line, rejects the filename on other lines and checks
that neither test key appears in the activity or command output. The
Linux file-log trial also exercised the three configured log levels
and a key embedded in a synthetic path. See
`artifacts/rust/prototype/3aa402b/{worker-flow,transfer-log-settings}.json`.

The signed .NET 3.0.4 Flatpak wrote a private one-photo profile. The
guided switch refused the still-installed package, then recovered an
interrupted import after its removal. The ordinary Rust desktop reopened
the chosen copy, recognized the existing photo and uploaded a second.
Starting in the background recognized both originals. After switching
back, the shipping desktop read both mappings and the later transfer clock.
Both shipping sessions exited normally. See
`artifacts/rust/prototype/3aa402b/gnome-guided-dotnet-full-retest/verified.json`.
The first two attempts stopped in the test observer, once while reading
a process that had exited and once before its pointer acquired focus on
the confirmation dialog. The successful run checked the visible hover
and revalidated the same dialog before each of its nine clicks.

On Windows, the WPF desktop from the SHA-256-verified 3.0.4 release MSI
had already uploaded one 47-byte original. The guided import retained its
NTFS file ID, asset mapping and account clock. The first Rust scan
recognized the original. After one new upload, the next ordinary session
recognized both files and reported zero failures. See
`artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-3aa402b-reserve-01/verified.json`.

The shipping .NET view model looks up the selected path with an ordinal
comparison. Its source is identical to `v3.0.4`. All 11 navigation cases
passed when rebuilt from the local package cache, including both source
orders. The combined Rust desktop passed all 37 tests, formatting and Clippy.
The action-target tests cover duplicate paths in either snapshot, removed
paths, empty lists and renamed paths. See
`artifacts/rust/prototype/separate-notifications-qa/{dotnet-navigation-rebuilt,desktop-test,desktop-clippy}.log`.

The [PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228740816)
and the Windows x64 [desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727718),
[worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727775),
[storage](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727690)
and [WARP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727930)
compiler jobs completed successfully. The native Windows x64 product
trials ran on the local 2 GiB guest. The deferred Windows ARM64 runs
reproduced the predecessor's [source index mismatch](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727755)
and [16 mapping-key failures](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228727741).

[CodeQL on the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47228740849)
extracted all 199 tracked Rust sources on each target with zero extraction
errors. Windows reported zero findings. Linux still fails its zero-alert
check on the two known Digest proxy calculations in `digest_proxy.rs` at
lines 28 and 29. The full SARIF findings match those of `2ed9f69`, including
their data flows. The two Linux findings remain open under the agreed
proxy compatibility decision. See
`artifacts/rust/prototype/3aa402b/checks/hosted-3aa402b-verified.json`.

The subsequent [folder removal trials](#remove-a-watched-folder-without-changing-its-neighbors-album)
exercise **Remove watched folder?** in the running editor and check the
[account transfer history](configuration.md#last-sync-across-sessions).

### Independent folder and connection warnings

The preceding [x64 prototype](rust/prototype.md) used package commit
`2ed9f697fc44fabf39519e73d544c63001f321f8`. A synchronization failure
and a failed connection or permission check each have their own five-minute
interval. A successful manual scan can post its completion at any time.
When both problems are active, **View connection check** on Overview takes
the user to the permission details in the same editor.

The preceding package `1d00741` produced only the first warning in either
order on both desktops. The GNOME 51.1 session observed the failed album
inventory and two real HTTP 403 responses within twelve seconds. On the local
Windows Server 2025 x64 VM, Explorer showed a single banner in each order
while one watcher observed both conditions. Once the peer recovered, the
Windows watcher downloaded the 65-byte original once. See
`artifacts/rust/prototype/1d00741/gnome-distinct-{access,sync}-first/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/notification-order-control-1d00741-02/verified.json`.

GNOME delivered both warning types within 2.98 seconds for access first,
and within 2.03 seconds for sync first. Two denied permission checks and
three additional failed album queries produced exactly two warnings per
trial. Opening them in reverse order reached the corresponding editor pages.
After a successful permission check the shortcut disappeared while the folder
error stayed visible. The same watcher downloaded the control original once.
See `artifacts/rust/prototype/2ed9f69/gnome-distinct-{access,sync}-first/result.json`.

After 300.237 seconds, the real GNOME Shell updated its single unread
warning with the original ID. The editor addressed the issuing service and
the shell returned the same ID. The private service comparison also checked
a dismissed warning and a service restart. Both received a fresh submission
with a zero replacement ID. The preceding package created another notice
even for the warning left open. See `artifacts/rust/prototype/2ed9f69/`
under `gnome-distinct-retained` and `notification-repeat-{retained,restart}`.

The local Windows guest delivered both banners within 3.328 seconds for
access first and 4.279 seconds for sync first. Each trial recorded two
Explorer show callbacks while repeated failures continued. Clicking the
banner with both problems active opened Overview at the affected file.
**View connection check** then opened the `album.update` denial.
The same watcher recovered the original and the guest shut down normally.
See `artifacts/rust/local-windows-server-2025-x64/20261203/notification-order-fixed-2ed9f69-01/verified.json`.

### When the desktop cannot send a notification

The [prototype](rust/prototype.md) at
`1d0074113277d51f0a44d642b03950c187c07bc6` reports a rejected
notification on every editor page. An accepted later notification clears
the message. The delivery state belongs to the running editor. It survives
hiding the window, switching pages and successful file transfers.

Extract the entire archive and follow the [local launch instructions](rust/prototype.md).
Both archives reproduced byte for byte from the compiler outputs.

| Platform | Archive under `artifacts/rust/prototype/1d00741/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `f2e7f9f5813e06ffb0efd4a96604fe991a4b5cac74470034740b0c2a6ba1f948` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `d69fc1760d4e48351314e6af7da4e55b4242d7e002f807f55205bc1bb2f0ec1c` |

The GNOME Shell 51.1 trial denied only the editor's notification request on
its private session bus. Connection still showed the specific
`album.update` denial. The watcher downloaded the newly published
36-byte original once while the editor retained the unsaved logging change.
Restoring the bus policy left the message in place. The same editor's
next successful manual scan produced a visible Shell notification and
cleared the message. The original file identity, SQLite mapping and transfer
clock survived restart. GNOME then displayed a new permission warning.
The previous package received the same refusal and showed no delivery
message. The [GNOME trial](../tools/rust-qa/prototype/gnome_notification_delivery.py)
recorded both results in
`artifacts/rust/prototype/{1d00741/gnome-delivery-refusal,49c8737/gnome-delivery-refusal-control}/result.json`.

A separate private D-Bus service returned a zero ID, withheld a reply and
released it after a later refusal. The running editor detected the timeout
after 3.04 seconds. Settings and Folders remained usable and the obsolete
reply left the failure visible. A new accepted ID cleared it. Removing and
restoring the service worked in the same editor. The three-profile
activation trial also passed after the service reused a numeric ID. See
`artifacts/rust/prototype/1d00741/{notification-replies-tabs,profile-notifications}/result.json`.

The local 2 GiB Windows Server 2025 x64 VM returned a real rejection from
`Shell_NotifyIconW` while its user shell restarted. The same editor showed
the delivery message and the separate failed permission check. The original
watcher downloaded one 65-byte photo and the editor retained the logging
draft. Explorer showed the requested scan completion in that session and
the message cleared. After a cold start, Explorer displayed a new permission
warning and the NTFS file identity, mapping and clock were intact. The old
package logged the rejection and kept syncing without displaying the delivery
message. See the [Windows procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#a-windows-desktop-notification-was-refused)
and `artifacts/rust/local-windows-server-2025-x64/20261203/{notification-delivery-fixed-1d00741-04,notification-delivery-control-49c8737-01}/`.

One Windows limitation from source review remains. While the tray context
menu is held open, outgoing notifications wait for it to close. The editor
and its separate worker process continue running.

The GNOME first launch against Immich 3.4.2 left exactly one 378-byte
original after restarting. Both action tests opened the original editor on
the specific synchronization or permission diagnosis. The signed .NET
Flatpak profile passed the guided switch and reopen checks with the new
desktop and worker. See `artifacts/rust/prototype/1d00741/` under
`gnome-first-launch-immich`, `gnome-click-sync`, `gnome-click-access`
and `gnome-guided-dotnet-final`.

On the local Windows Server 2025 x64 VM, clicking a real synchronization
warning opened Overview in the hidden editor. Its original watcher
finished the download after the test peer recovered. The separate guided
switch from WPF preserved the 47-byte photo and its NTFS file ID. The
first Rust inventory found it unchanged. One new upload followed, and
the next launch reported two unchanged files and zero failures.
See `artifacts/rust/local-windows-server-2025-x64/20261203/` under
`notification-action-fixed-1d00741-01` and `guided-import-1d00741-reserve-01`.

The Windows first launch against Immich 3.4.2 uploaded one original.
After restart the editor reported one unchanged file. In the named mirror
a second local photo uploaded once and an independently published original
downloaded once. The next launch reported three unchanged files, zero
failures and no repeat transfers. The VM shut down cleanly. See
`artifacts/rust/local-windows-server-2025-x64/20261203/shared-album-spot-1d00741-01/verified.json`.

All 31 Rust desktop tests and seven shipping Linux .NET notification
reference tests passed. The Rust desktop also passed formatting and Clippy.
See `artifacts/rust/prototype/notification-delivery-qa/`.

The [Windows x64 WARP compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47219304238)
also built both assessment executables. Its 82 selected inputs match
the preceding qualification. The automatically triggered
[ARM64 assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47219304136)
stopped at its older source index. The same five source hashes differ
as in the preceding assessment. ARM64 requalification remains deferred.
See `artifacts/rust/prototype/1d00741/combined-selection/verified.json`.

The [CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47219315386)
accounted for all 199 tracked Rust sources under both target configurations.
Windows reported zero findings. The Linux gate failed on the two previously
deferred Digest proxy findings at lines 28 and 29 of `digest_proxy.rs`.
The complete SARIF findings match those of `49c8737`, including the
locations, messages, fingerprints and flows.
See `artifacts/rust/prototype/1d00741/checks/hosted-1d00741-verified.json`.

The subsequent [overlapping-warning trials](#independent-folder-and-connection-warnings)
cover both warning orders and the separate five-minute intervals.

### Open the running editor from a synchronization warning

The [prototype](rust/prototype.md) builds from
`49c8737872e9fc8a18eb1791d6f89100ba328b32`. A synchronization warning
contains generic text. The running editor shows the affected folder or file
and keeps its unsaved settings. An ordinary tray activation keeps the
selected page.

Unpack the complete archive from `artifacts/rust/prototype/49c8737/`.
Repackaging each desktop and its matching worker reproduced the archive.

| Platform | Local package | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `478f963a1ac80adf98347350028ef9417e9a9ab6c446cbfe2d44685c8f5ee121` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `ee2775030664272b2c65d82a24a0d10e9f017b044688eff266ef03015d637cfc` |

On GNOME Shell 51.1 the previous package displayed a warning after a watched
album disappeared. Clicking it dismissed the warning and left the editor
hidden. The new package opened Overview with the missing album name and
recovery options after two failed inventories. The same editor kept the
unsaved Connection change and the same watcher downloaded the original
once the album returned. The cold restart retained its inode, mapping and
transfer time. There was one original request across both sessions.
See `artifacts/rust/prototype/{a46f9ad,49c8737}/gnome-failure-notification/result.json`.

On the local Windows Server 2025 x64 VM (2,048 MiB), a physical click on
the previous package's Explorer banner reopened Settings. The same click
on the new banner opened Overview in the original window and identified
the NTFS photo and HTTP 503. The banner exposed only the generic message.
The same watcher continued to use its saved HTTP setting, while the
editor kept the user's unsaved change to that setting. After 13 refused
requests, the server returned the 54-byte original once. The database
contained its asset ID and transfer time. The following scan found one
unchanged file. Both editors quit normally. See
`artifacts/rust/local-windows-server-2025-x64/20261203/{notification-action-control-a46f9ad-10,notification-action-fixed-49c8737-01}/guest.json`
and the adjacent `observed-shell.jpg` screenshots.

A second test started two hidden editors with independent profiles. Only
the editor for the selected notification opened. After the private
notification service restarted and reused the first ID for a third editor,
only that third editor opened. See
`artifacts/rust/prototype/49c8737/profile-notifications/result.json`.

The private GNOME Shell also delivered the separate access warning after
the test server denied `album.update`. Clicking the message opened Connection
on the specific denial. The running watcher, the saved profile and an
unsaved logging change all survived. See
`artifacts/rust/prototype/49c8737/gnome-denied-album/result.json`.

Independent review found two ways a manual scan could lose its diagnosis.
If another process had saved a new profile revision, the scan could stop
before its first report. The final editor showed the reload instruction
in Overview with zero server connections and the original database intact.
After an explicit reload it transferred only the file from the new folder.
If an album was missing, the worker returned its name and recovery options,
then exited with a generic process error. Package `d4d8b4b` overwrote the
album diagnosis. The final editor kept all three recovery options after
the process exited and cleared the warning after the album returned.
See `artifacts/rust/prototype/49c8737/{gnome-scan-revision,gnome-failure-notification}/result.json`
and `artifacts/rust/prototype/d4d8b4b/gnome-reported-scan-negative/reported-scan-overview.json`.
On Windows the ordinary editor displayed the reload instruction and
**Sync error** in the original window. The stale scan left the server and
SQLite empty. After reloading, the editor uploaded the new folder's
original, showed **Inactive** and reopened with one unchanged file. See
`artifacts/rust/local-windows-server-2025-x64/20261203/stale-manual-scan-49c8737-01/verified.json`.

Against isolated Immich 3.4.2 a fresh GNOME profile selected its folder
in the native chooser, uploaded a 378-byte PNG and reopened with one server
original. See `artifacts/rust/prototype/49c8737/gnome-first-launch-immich/result.json`.
The Windows first launch uploaded its selected original. After a second
upload and an independently published album download, the restarted editor
reported three unchanged files. The server retained all three distinct
378-byte originals, their IDs and their album memberships. See
`artifacts/rust/local-windows-server-2025-x64/20261203/shared-album-spot-49c8737-01/verified.json`.
The signed .NET Flatpak 3.0.4 test profile switched to Rust, imported its
original and transfer history, uploaded a second file and returned both
rows to the shipping reader. See
`artifacts/rust/prototype/49c8737/gnome-guided-dotnet-final/result.json`.
The corresponding Windows handover used the installed WPF 3.0.4 test
profile. The guided import retained the original 47-byte photo's NTFS
identity and history. After one new upload, the next Rust launch found
both originals unchanged. See
`artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-49c8737-reserve-01/verified.json`.

All 28 Rust desktop tests passed. The separate [Windows x64 WARP compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47213391143)
also passed with its existing 82-source selection. The [ARM64 assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47213390719)
stopped at its older source index. Five recorded source hashes differ
from the current sources. ARM64 requalification remains deferred.
See `artifacts/rust/prototype/49c8737/combined-selection/verified.json`.

The [CodeQL run for the package commit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47213401114)
covered all 199 tracked Rust sources under both target configurations.
Windows reported zero findings. The Linux gate failed on the two
previously deferred Digest proxy findings at lines 28 and 29 of
`digest_proxy.rs`. Both findings matched the previous package in rule,
message, location and fingerprint. Only the rule's numeric position in the
SARIF report changed. See
`artifacts/rust/prototype/49c8737/checks/hosted-49c8737-verified.json`.

The subsequent [delivery failure trial](#when-the-desktop-cannot-send-a-notification)
covers the previously missing editor state after a service rejects a request.

### Waiting for free space while other folders sync

Unpack the complete archive from `artifacts/rust/prototype/a46f9ad/` and
start the desktop following the [prototype guide](rust/prototype.md).
Repacking each archive from the same compiler outputs reproduced its bytes.

| Platform | Package | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `a9e04544db1effd013cb3e6c35b4b5d6fcde199d9f56ebfaff0670ce7c7c4dba` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `138416ff47b145f8fd3f8320953da69ec2a1ebd1375cf8a8404359844a20c51b` |

The packages were built from `a46f9ad34168511732be3b8ea53f49732ce73d67`.
The watcher checks the affected drive about every ten seconds. An original
that ran out of space partway through can retry once the known prefix fits.
After a minute it can also discover that the original has become smaller,
provided at least 1 GiB is free. Other folders keep their transfer slots.

| Packaged desktop | Requests for the blocked original while below reserve | Independent album and recovery |
| --- | --- | --- |
| Local Windows Server 2025 x64, 2,048 MiB | One in 19.46 s (German), one in 16.97 s (English). The preceding package made 79 in 20.18 s. | The healthy photo was served within 0.05 s. The same watcher recovered 0.60 and 3.09 s after space was freed. |
| GNOME Shell 51.1 x64 | One in 12.67 s with 14 filesystem changes. The preceding desktop made 13 in 12.75 s. | The second drive received the healthy photo in 1.04 s. The same watcher recovered the original 20.02 s after the first request. |

Both editors showed the affected path and 1 GiB guidance in English and
German. After restart the file identities, mappings and transfer clocks
survived without another download. Windows source 17, on periodic scans,
recovered 5.97 s after space was freed. One early Windows observer tried
to hash the new NTFS file while its writer still held it. The repeated
trial checked the committed row before reading the file. See
`artifacts/rust/local-windows-server-2025-x64/20261203/{reserve-retry-old-27e52c1-02,reserve-retry-new-a46f9ad-02}/verified.json`
and `artifacts/rust/prototype/a46f9ad/{gnome-paced-reserve,gnome-download-free-space}/result.json`.

With the Linux worker started directly, package `27e52c1` made 27 requests
in 12.5 s. The new package requested the blocked original once before
space returned despite 26 filesystem changes. Its healthy download arrived
at 0.248 s. Under the same pressure the signed .NET 3.0.4 worker requested
the blocked original twice and received the healthy photo at 10.02 s.
The new periodic-source control also recovered in the same worker. See
`artifacts/rust/prototype/27e52c1/reserve-retry/signed-and-worker.json`
and `artifacts/rust/prototype/a46f9ad/{reserve-retry,reserve-retry-periodic}.json`.

After a stream ran out of space at byte 81,921 the Linux watcher discarded
the partial file. It retried 7.54 s after space was supplied. A new asset
ID under the same name arrived in 1.05 s. A shorter original under the
same ID arrived at 60.08 s. A fresh photo could take the only batch slot
on recovery with one pending and zero failed downloads. Independent
source review identified this last case before the builds. The seven
.NET reserve and HTTP controls passed, as did download ordering,
server-refusal recovery, album polling and 155 Rust tests. See
`artifacts/rust/prototype/a46f9ad/{partial-retry,partial-retry-with-reports,reserve-stream,download-order,download-retry,remote-poll}.json`
and `artifacts/rust/prototype/download-reserve-retry-qa/{native-worker.log,recovered-batch-slot.json}`.

Against isolated Immich 3.4.2, the Linux worker uploaded an independent
photo while the mirror waited. Removing the blocked photo from its album
cleared the warning and retained the server original. A new ID published
under the same name downloaded correctly. A fresh GNOME profile selected
its folder in the native chooser and uploaded one 378-byte PNG. On Windows,
two uploads and an independent album download produced the same three IDs,
bytes and memberships after restart. See
`artifacts/rust/prototype/a46f9ad/{reserve-immich.json,gnome-first-launch-immich/result.json}` and
`artifacts/rust/local-windows-server-2025-x64/20261203/shared-album-spot-a46f9ad-01/verified.json`.

The guided imports from the retired WPF and signed Flatpak 3.0.4 test
profiles preserved the existing photo and its history. Each Rust desktop
added a photo and reopened both mappings. Windows retained the first
file's NTFS identity. The returning Linux .NET desktop read both rows.
See `artifacts/rust/prototype/a46f9ad/gnome-guided-dotnet-final/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-a46f9ad-reserve-01/verified.json`.

CodeQL verified 198 sources per x64 configuration. All five changed Rust
files were active in both. Windows had zero findings. The Linux gate
failed on the two previously deferred Digest proxy findings at the MD5
and SHA-256 calls. Both full result sets matched the preceding package.
See `artifacts/rust/prototype/a46f9ad/checks/hosted-a46f9ad-verified.json`
and the [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47201201550).

Two Windows x64 assessment compilers initially rejected the changed
`safe-fs/src/lib.rs`. Two independent resolutions reproduced all 20
selection files. One of 82 Windows x64 project sources and one of 23
inventory-worker inputs had changed. Commit `b1b0949` bound both checks
to the verified inputs. Two clean Fedora 45 x64 builds produced the same
inventory worker. A third build reproduced the previous worker. The four
Windows adapter staging tests passed locally. See
`artifacts/rust/prototype/a46f9ad/{combined-selection/verified.json,combined-selection/source-index-controls.json,inventory-qualification/measured.json}`.

The [Windows x64 Explorer tray compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47205684319)
passed the previously blocked step. Its compiler artifact contained all
50 expected files and the 28 recorded compiler inputs matched the checkout.
The [Windows x64 WARP compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47205684109)
also passed. Its 15 outputs, seven selection files and 82 archived
project sources matched the verified selection. See
`artifacts/rust/prototype/a46f9ad/checks/b1b0949-assessments.json`.

The [Plasma control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47205683999)
passed on Linux x64. Both architectures accepted the worker source
receipt. The separate ARM64 test timed out waiting for its initial
editor window. That desktop result remains open for the later candidate.

This package exposed the hidden-editor behavior addressed in the
[notification trial](#open-the-running-editor-from-a-synchronization-warning).
GNOME sent a generic failure message with an empty action list.

### Downloads at the free-space reserve

Unpack the complete archive from `artifacts/rust/prototype/27e52c1/`
and start the desktop following the [prototype guide](rust/prototype.md).
Both archives reproduced byte for byte from the same compiler outputs.

| Platform | Package | SHA-256 |
| --- | --- | --- |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `076fd40f9b89ca47645803a91199dc427e3370ca7d03e6abd659043981c7fafc` |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `68f4080f6c70d2ce528cbe82351b08ed0b3f415529846387ddcb953098bd1ac6` |

The signed 3.0.4 Linux worker refused an empty original when the watched
volume had less than 1 GiB free. It accepted the same original at exactly
1 GiB. Rust package `e581dd7` recorded the empty original below the limit.
With a nonempty file it refused the download but reported a transport error.
See `artifacts/rust/prototype/download-reserve-qa/signed-and-previous.json`.

The updated worker checks the watched volume after Immich accepts the
request and again as it writes. Overview names the file and explains the
reserve in the selected language. A genuine HTTP refusal retains its
status code. The native Linux HTTP, worker and desktop suites passed
169 checks, including four explicit TLS tests. See
`artifacts/rust/prototype/download-reserve-qa/native-test-summary.json`.

The package from `27e52c1f04b6fb208b27ff4e3ff0ab1c4e753e64`
matched the shipping worker in seven Linux trials. A short HTTP response
reported a transport failure and HTTP 503 kept its status. When a chunked
response ran out of room after 81,920 bytes, both workers removed the
partial original and left its mapping and account clock empty. See
`artifacts/rust/prototype/27e52c1/download-reserve-stream.json`.

On GNOME Shell 51.1, the open editor showed the affected path and the
1 GiB requirement in both English and German. Increasing the private
filesystem from 128 MiB to 1.5 GiB let the same watcher finish. After
restarting the editor, the file identity, SQLite row and transfer time
were unchanged, with zero further downloads. On a separate first launch,
the editor selected a watched folder through the native chooser. The
worker uploaded one 378-byte PNG to Immich 3.4.2. The server still held
one original after the desktop reopened.
See `artifacts/rust/prototype/27e52c1/{gnome-download-reserve-observed/result.json,gnome-first-launch-immich/result.json,download-retry.json,download-order.json}`.

The isolated Immich 3.4.2 worker trial confirmed the original bytes at
both ends, remote album removal while another mirror kept its file, and
recovery of the original from Immich trash. See
`artifacts/rust/prototype/27e52c1/real-immich-worker.json`.

The guided GNOME switch imported the retired 3.0.4 Flatpak's photo and
account clock. Rust added one new photo. The second ordinary Rust launch
and the returning .NET desktop read both rows. Two initial trials stopped
before the confirmation click because the visible dialog did not react
to pointer motion after a second launch. The observer now focuses a
visibly empty area of the same dialog, then checks the target button's
hover before clicking it. The complete switch passed with the packaged
programs. See `artifacts/rust/prototype/27e52c1/gnome-guided-dotnet-focus/result.json`.

The local 2,048 MiB Windows Server 2025 x64 guest used a separate NTFS
volume. With 1,065,349,120 bytes available, the English and German editors
showed the full path and reserve guidance. The failed transfer left no
original, partial file, mapping or account clock. After freeing space, the
same watcher received one more original response and recorded the file.
Both cold restarts recognized one unchanged file with zero further transfers.
See `artifacts/rust/local-windows-server-2025-x64/20261203/{download-reserve-old-e581dd7-03,download-reserve-new-27e52c1-01}/verified.json`.

The guided Windows switch from the retired WPF 3.0.4 test profile retained
its 47-byte original, NTFS identity and transfer time. Rust uploaded one
new photo. Its second launch recognized both files and sent neither again.
On the first guest boot the donor's loopback port was unavailable. The
repeat used a fresh VM overlay, the original address and the same donor.
See `artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-27e52c1-reserve-02/verified.json`.

CodeQL verified all 198 source files in both target configurations. All
seven changed Rust files were active. The Windows configuration had zero
findings. The Linux gate still failed on the two previously deferred
Digest proxy findings. Both complete results matched the preceding
package. See `artifacts/rust/prototype/27e52c1/checks/hosted-27e52c1-verified.json`
and the [CodeQL run for the package](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47194833266).

The Windows watcher retried frequently while the volume stayed full. The
test peer served the 27-byte original 18 times in 4.149 seconds in the
German trial and 15 times in 3.455 seconds in the English trial, with a
one-second batch interval. In a separate eight-second Linux trial with a
60-second batch interval, both
Rust packages requested the original twice with a native watch on the
target and once with the target on periodic scanning. Windows creates and
removes a staging directory in the watched root for every attempt.
Filesystem notifications from that directory could trigger the short
retry interval. The test recorded the HTTP requests but did not trace
individual NTFS events. This led to the
[two-drive retry comparison](#waiting-for-free-space-while-other-folders-sync). See
`artifacts/rust/prototype/27e52c1/reserve-retry/result.json`.

### Photo exchange between the GNOME and Windows desktops

The two packaged editors synchronized one album on the same disposable
Immich 3.4.2 server. GNOME downloaded the first Windows photo, published
one of its own for Windows to download, then received a third original
from the running Windows mirror. Independent reads through the API found
the same three asset IDs and the same three 378-byte originals as the
GNOME and NTFS mappings. After a normal Quit and restart on both sides,
each desktop counted three unchanged files, zero uploads and zero downloads.

The Windows editor also checked its permission to read originals using an
invalid asset ID. The first test counted that HTTP 400 response as a file
download. The repeated test recorded the permission check separately and
confirmed zero requests for original bytes on both desktops after restart.
The guest shut down cleanly with its backing files intact. See the
[test procedure](../tools/rust-qa/prototype/README.md#exchange-photos-between-gnome-and-windows)
and `artifacts/rust/local-windows-server-2025-x64/20261203/desktop-exchange-27e52c1-02/verified.json`.

### Stable upload order across folders and batches

The local archives in `artifacts/rust/prototype/e581dd7/` contain the
desktop and worker from one commit. Repackaging each pair produced an
identical archive.

| Platform | Package | SHA-256 |
| --- | --- | --- |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `b5f09df45ec60dc83d169f62273cf330450c506c8e72fff38371ae53fffe171c` |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `50db319b24ba837dd590962c57ca9a088654ddf381f92f6a1d28d9d80e6803e3` |

The 3.0.4 Flatpak worker admitted two equally dated arrivals in separate
scans while another folder had a backlog. After both were queued, the
test edited the first photo and gave it a modification time one hour less
favorable to its selected order. A third, higher-priority photo arrived
while the peer held a different upload. The shipping worker finished that
transfer, sent the higher-priority photo, then sent the two tied arrivals
in admission order. It sent the edited bytes and stored the current file
time. Both oldest-first and newest-first produced the same result.

The previous Rust package `f881c67` sent the second arrival first in both
cases. Each worker retained all 27 original mappings across restart. See
`artifacts/rust/prototype/upload-queue-edits-qa/signed-and-control-refactored.json`.
The original unedited-file and retry comparison is recorded
[below](#missing-named-album-on-overview).

Independent review identified another ordering difference within one
three-file batch. After the peer received the first upload, the test
changed the second file's contents and timestamp. The released .NET
worker sent its edited bytes next. The previous Rust worker uploaded the
third photo first in both sort directions. See
`artifacts/rust/prototype/upload-queue-edits-qa/selected-batch-oracle.json`.

The fix at `e581dd7649281132d55694a34c761c8917df1f6a` keeps the
admission sequence and sort timestamp while the file waits. The worker
rechecks the current contents and file identity at its turn. For an edit
inside a selected batch, it gives the file one 750 ms interval to settle
and inventories the folders again. A continuing writer then yields to
other ready files. The independent re-review closed the finding after
checking both sort directions, three reopened rows, and the continuously
written-file test. The subsequent [free-space trial](#downloads-at-the-free-space-reserve)
covers a download error seen on this revision.

On GNOME Shell 51.1 Wayland, Overview showed the two new admissions
separately. In both sort directions the server received the first arrival,
the second arrival and finally the previously refused file. Each cold
start recognized all 27 original mappings and sent zero upload requests.
The packaged worker and signed Flatpak worker also agreed on the edited
photo in separate watched folders and within one three-file batch.
See `artifacts/rust/prototype/e581dd7/{package-verified.json,gnome-upload-queue/result.json,upload-queue-order.json,upload-queue-edits.json,selected-batch.json}`.

The Linux fresh-start GNOME editor selected a synthetic folder through the
native chooser. Immich 3.4.2 held exactly one 378-byte original after
restart. The worker passed the overlapping-folder, progress, stopped-queue
and final-inventory trials. The final-inventory fixture used a separate
Linux UID for its 16 native subscriptions and periodic fallback. The
Linux application, desktop and TLS suites passed all 124 tests.
See `gnome-first-launch-immich/result.json`, `overlapping-uploads.json`,
`operation-progress.json`, `upload-new-stop.json`,
`upload-new-final-inventory.json` and `native-test-summary.json` under
`artifacts/rust/prototype/e581dd7/`.

The guided GNOME import picked up the signed 3.0.4 Flatpak's existing
photo and transfer time. Rust uploaded one new original. The next Rust
start and the returning shipping desktop both read the two mappings.
The host had a newer system Flatpak runtime, so the trial mounted the
previously verified Platform and graphics commits read-only in a private
namespace. A separate worker run against isolated Immich 3.4.2 verified
original bytes after download, album membership, recoverable trash and
zero duplicate transfers after restart. See
`artifacts/rust/prototype/e581dd7/{gnome-guided-dotnet-return/result.json,real-immich-worker.json}`.

The local Windows Server 2025 x64 VM reproduced the old order on
`f881c67`. With `e581dd7`, the ordinary editor showed each admission
before the eligible HTTP 503 retry. Both sort directions sent the first
arrival, then the second, then the retry. Editing the first arrival in a
separate NTFS folder and editing the second file in an open three-file
batch both retained its place and uploaded the edited bytes. The saved
file time, asset IDs, NTFS identities, 27 success entries and cold restarts
matched the observations on the peer. Both 2,048 MiB test guests shut
down cleanly. See `artifacts/rust/local-windows-server-2025-x64/20261203/{queue-order-prior-f881c67-02,queue-order-fixed-e581dd7-01}/verified.json`.

After MSI removal, the guided Windows import recognized the WPF
profile's 47-byte original on the first scan. The transfer time and
NTFS file ID survived. After one new upload a second ordinary launch
recognized both files and made zero transfers. See
`artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-e581dd7-queue-01/verified.json`.

Two separate Windows reference setups stopped with guest bugcheck
`0x1E`. The direct comparison instead launched the original MSI-installed
WPF executable. Its Windows Application and .NET Runtime events recorded
`0xc0000006` in CoreCLR 10.0.12 during tray Quit. The underlying cause
is open. In a separate attempt the tray observer failed before it could
confirm Quit. The extra ordering comparison with the installed WPF
desktop lacks a verified restart. The Rust desktop and the Windows guest
both shut down normally in the product trial. The WPF exit and event are retained in
`artifacts/rust/local-windows-server-2025-x64/20261203/queue-order-installed-e581dd7-04/guest.json`.

[CodeQL for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47187396244)
matched all 198 Rust sources in each target configuration. All four
changed modules were active. Windows x64 had zero findings. The Linux
gate reported only the two previously deferred Digest proxy findings at
`digest_proxy.rs` lines 28 and 29. Both findings and their data flows
matched the prior revision. The Linux x64 and Linux ARM64 workspace jobs
passed. The deferred Windows ARM64 workspace and editor jobs retained the
16 previously recorded mapping-key failures and the source-selection
failure respectively. See `artifacts/rust/prototype/e581dd7/checks/{hosted-e581dd7-verified.json,supplemental-ci.json}`.

### Missing named album on Overview

The local packages at `f881c67c1a951f437d252e81a14b132b0dac06f1`
identify a missing named bidirectional album on Overview in German and
English. Users can select an existing album, clear its name to mirror the
whole library, or add a new local photo to create it. The watcher retains
existing files and mappings while the album is missing. Both portable
archives reproduced byte for byte under `artifacts/rust/prototype/f881c67/`.

| Platform | Local package | SHA-256 |
| --- | --- | --- |
| GNOME Linux x64 | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `0d2dc44b8204bb7f47148e6cf48c607b1f0bf82f287fee704fe28870a7d4c8b3` |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `61b8aca8100542ac3f0c0d861805be7488cd33a31808b76c87a51a0dd3108889` |

The previous package `289cac0` showed an inactive watcher and a successful
empty scan on both desktops. The shipping .NET 3.0.4 worker identified
the missing title and explained how to recover.
See `artifacts/rust/prototype/289cac0/{missing-album-control,gnome-missing-album-prev-03}/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/missing-album-control-289cac0-02/verified.json`.

On GNOME Shell 51.1 Wayland and the local Windows Server 2025 x64 VM,
publishing the requested album delivered one photo to the running watcher.
Withdrawing the album and restarting preserved the file identity, SQLite
row and transfer time. Restoring it cleared the notice without another
download. In German, adding a new local photo caused one upload, one album
creation and one assignment. Restart preserved that photo on each platform.
See `artifacts/rust/prototype/f881c67/gnome-missing-album-{external,upload}/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/missing-album-fixed-f881c67-01/verified.json`.
[User procedure](rust/prototype.md) and [GNOME trial](../tools/rust-qa/prototype/README.md#a-named-album-is-missing-on-gnome).

Independent review found that an upload folder configured for local deletion
could hide the missing-album message, and a third folder's successful
upload could clear it. After correction, the isolated Immich 3.4.2 trial
retained the primary cause throughout the independent upload. The first
mirror upload created the album. Immich received exactly two upload bodies,
and only the mirror photo belonged to the album. Both mappings survived
restart. Review closed the finding. The packaged worker also distinguished
a missing album from a denied list (HTTP 403), unavailable contents (HTTP
503) and a duplicate title. A different album continued downloading.
See `artifacts/rust/prototype/missing-album-qa/immich-before-cause.json` and
`artifacts/rust/prototype/f881c67/{missing-album-immich,independent-albums}.json`.

The guided .NET handover on GNOME and the local NTFS guest recognized the
existing photo. Both uploaded one new original, then reopened two unchanged
photos and their transfer history. The returning Flatpak read both mappings.
A fresh GNOME launch against Immich retained a single 378-byte original.
See `artifacts/rust/prototype/f881c67/{gnome-guided-dotnet-return,gnome-first-launch-immich}/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-f881c67-album-01/verified.json`.

With the album field empty, each native desktop uploaded two photos and
downloaded two against isolated Immich 3.4.2. The two root photos stayed
unassigned and the other two belonged to the expected album. A second
launch found four unchanged originals with the same IDs, bytes and local
file identities. It sent no more transfers.
See `artifacts/rust/prototype/f881c67/gnome-library-mirror/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/real-immich-library-f881c67-01/verified.json`.

With the host inotify quota exhausted, the GNOME editor recognized a
corrected upload on its next local scan. The test reads **Last scan** and
uses the worker's inbox subscription to select the expected deadline.
Under a separate local UID with 16 native subscriptions, the same worker
received a disconnected album update in 10 seconds, met the 28-second
local batch deadline and recovered from a denied upload. See
`artifacts/rust/prototype/f881c67/{watch-coverage-host.json,gnome-upload-failure-final/result.json,remote-poll-container.json}`.

The Linux application passed 89 tests, the portable desktop passed 25,
and four TLS cases ran separately with private and default trust. The
packaged worker passed the ordinary sync, cross-source download order,
album removal and overlapping cleanup trials. See `native-worker-tests.log`,
`tls/result.json`, `tls-untrusted/result.json`, `package-verified.json`
and `checks/windows-album-package.json` under `artifacts/rust/prototype/f881c67/`.

The [static analysis of the packaged revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47180075874)
matched all 198 source files on both targets and analyzed all five changed
modules. Windows x64 reported zero findings. Linux x64 reported the same
two deferred Digest proxy findings at `digest_proxy.rs` lines 28 and 29.
The Linux gate remains red. The deferred Windows ARM64 runs still have the
previous source inventory mismatch and the same 16 mapping-key failures.
See `artifacts/rust/prototype/f881c67/checks/{hosted-f881c67-verified,supplemental-arm}.json`.

The next x64 issue identified at this revision was upload order when
modification times match (PAR-03). With an existing backlog, the workers from the shipping
3.0.4 Flatpak and MSI uploaded two equally dated arrivals in the order
they entered the queue. Rust had seen the first file in an earlier scan
but sent the later arrival first because its filename sorted earlier. This occurred with
both oldest-first and newest-first selected. Each run recorded all 21
photos with the expected asset IDs and bytes. Fresh uploads preceded the
eligible retry in all six runs. These comparisons ran on Linux, including
the assemblies extracted from the Windows MSI. Repeat on native NTFS when
fixing the queue order.
See `artifacts/rust/prototype/f881c67/upload-retry-order/{summary,stable-ties}.json`.

A second known issue affects the reason shown for a stopped download.
On a private volume with 128 MiB free, the shipping Linux worker identified
its 1 GiB free-space reserve. Rust preserved the same reserve but reported
a transport failure after the server returned HTTP 200. Neither worker left
a local file, mapping or transfer time. Both recovered on the same volume
after it grew to 1.5 GiB and retained the photo on restart.
See `artifacts/rust/prototype/f881c67/download-free-space/results.json`.

### Download dates without a UTC offset

On both x64 platforms, worker `8d415dc` discarded dates without an offset
in the Immich inventory. Four of seven photos kept the download time and
sorted behind the three photos with explicitly zoned dates. The .NET 3.0.4
worker interpreted all four dates in the configured Berlin time zone.
See `artifacts/rust/prototype/remote-timestamps-qa/linux-control.json` and
`artifacts/rust/local-windows-server-2025-x64/20261203/remote-time-8d415dc-02/verified.json`.

The Linux x64 package at `289cac03b18a168014c4303bb42b8476f55056c2`
matched the signed .NET worker on all seven original requests and file
times. In the GNOME Shell 51.1 Wayland session these same files kept their
contents, filesystem identities and SQLite mappings after restarting the
desktop and worker. The second launch requested no originals.
Opening a profile populated by `8d415dc` corrected all four affected file
times and SQLite modification times on the first scan. Both scans retained
the seven original inodes, mapping rows and transfer times without fetching
asset details or file contents. See
`artifacts/rust/prototype/289cac0/{linux-remote-dates-upgrade.json,gnome-remote-dates/result.json,remote-time-upgrade/profile-run/result.json}`.

The guided handover imported the retained Flatpak profile into a writable
copy. After one Rust transfer, the signed .NET application reopened both
mapping rows. A separate first launch against Immich 3.4.2 registered one
378-byte original through restart. The packaged worker passed the cross-source
download ordering trial. The GNOME desktop retained its source settings after
restart and its secondary launch issued no update request.
All 145 Linux application, HTTP and legacy tests passed,
as did the four separately invoked TLS cases. Repackaging the extracted
Linux pair reproduced the archive byte for byte, SHA-256
`f4e80ad38976c43e63e7113d668ee7cee92ada1e8fbb9f214ba8fac2a6067d57`.
See `artifacts/rust/prototype/289cac0/{package-verified.json,gnome-guided-dotnet-return/result.json,gnome-first-launch-immich/result.json,gnome-startup-settings/result.json,download-order.json,native-app-tests.log,tls/result.json,tls-untrusted/result.json}`.

The local Windows Server 2025 x64 guest compared the same seven downloads
with the original 3.0.4 MSI worker. The request order and the NTFS creation
and modification times matched exactly, including their 100 ns fractions.
On a profile populated by `8d415dc`, the corrected worker repaired the four
offset-free dates. All seven files and SQLite rows retained their identities
and transfer history through a further restart. Neither new scan uploaded
or downloaded any file. All three native Windows timezone tests passed.
Repackaging reproduced the ZIP, SHA-256
`12549b6cf21d9db12960f9e8dd955d8c6e5596fe229447793ff5625712bd92ae`.
See `artifacts/rust/local-windows-server-2025-x64/20261203/remote-time-289cac0-01/verified.json`
and `artifacts/rust/prototype/289cac0/checks/windows-pending-package.json`.

On a second clean local Windows guest, the guided desktop imported the
retired WPF profile. The first Rust scan recognized the shipping photo
and preserved its NTFS identity. One new photo then uploaded once, and
the second launch found both photos unchanged. See
`artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-289cac0-dates-01/verified.json`.

The separate WARP editor [compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47167961443)
stopped at its pinned x64 first-party source inventory. Two independent
offline selections of the corrected sources reproduced the same 20 files.
The two timestamp source files were the only changed entries among the
82 x64 inputs. The updated index accepted both selections and rejected the
previous inventory. All eight compiler and index tests passed. See
`artifacts/rust/prototype/289cac0/combined-selection/{verified,source-index-controls}.json`.
The [corrected Windows x64 compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47171897158)
at `e61dfb0` built both the WARP editor and the companion executable.
The local x64 guest opened both 640 × 400 test windows. Editing changed
209 pixels in the reference window and 177 in the ordinary CPU renderer.
Both returned to the default desktop and the separate companion test
passed. See
`artifacts/rust/local-windows-server-2025-x64/20261203/ordinary-dual-e61dfb0-01/verified.json`.

The transport now resolves each offset-free value through the local system's
zone rules before comparing dates or publishing the download. An explicit
UTC designator or offset bypasses this lookup and retains the original
100 ns precision. The Linux adapter uses the existing reviewed libc archive
and the Windows adapter uses the time-zone functions of the existing
windows-sys package. [Native comparison](../tools/rust-qa/prototype/README.md#remote-timestamps-without-an-offset).

The existing dependency and license checks passed for all four configured
target graphs. Linux adds a direct edge to the previously reviewed libc
0.2.191. On Windows the only additional selected feature is
`Win32_System_Time` in windows-sys 0.61.2. The normalized package identities,
original archive hashes and notices are unchanged. See
`artifacts/rust/prototype/remote-timestamps-qa/transport-graphs/review-delta.json`.

The [product revision's CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47167975235)
passed. [Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47167974824)
accounted for all 198 tracked sources on both x64 targets, with the shared
time conversion active on both and each native adapter active on its target.
Windows had no findings. The Linux job failed solely on the two previously
deferred HTTP Digest proxy findings. See
`artifacts/rust/prototype/289cac0/checks/hosted-289cac0-verified.json`.

The supplemental [Windows ARM64 build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47167961361)
stopped at its pinned project-source index before compilation, as in the
[previous revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47158982691).
The [ARM64 workspace run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47167961715)
also reported `UnresolvedMappingKey` in the upload-worker test setup. The
Linux x64 and Linux ARM64 jobs in that run passed. The Windows x64 prototype
desktop and worker have separate compiler receipts.

A Linux comparison with .NET 10.0.12 in 21 IANA zones included Dublin's
negative daylight adjustment, Lord Howe's half-hour change and Samoa's
date-line shift. Of 52,747 sampled wall-clock values, 204 differed. Those
values were in Nuuk from 2038 onwards, where libc uses a different future
transition than this .NET runtime. Two separately measured 100 ns boundary
instants also differed at the October 2020 Berlin clock change. These
compatibility cases remain open. See
`artifacts/rust/prototype/local-time-qa/{zone-comparison,boundaries}.json`.

### Pending photos from an interrupted older settings save

Two older Rust versions could each save the same filter order in one
profile. If the second save stopped before completing, its v1 receipt
identified the YAML change but did not identify which save had produced a
queue entry. The Linux control at `4bb6e6b` sent a withdrawn original and
recorded its ID. See
`artifacts/rust/prototype/4bb6e6b/legacy-repeated-filter-save/result.json`.

During recovery of a v1 save, the worker now carries forward only entries
from the previously active folder configuration. It records that decision
before removing the remaining settings file. A photo recorded only under
the replacement configuration stays local. This can include a legitimately
waiting photo that an older worker had already reassigned. The
[prototype guide](rust/prototype.md) explains how to upload it deliberately.
Current settings receipts identify the exact queue before and after the
change and can resume either stage automatically.

The local package revision is `8d415dccab325d48b9eee894d19bf73372782f42`.
The independent source review found a missing profile-directory flush when
reopening a previously written approval. The worker now flushes that entry
before retiring the remaining settings file. The reviewer confirmed the
ordering in the final source. The targeted application tests use artificial
queue entries for both accounts, a mixed queue and two identical earlier
generations. No per-photo message is shown for an unconfirmed v1 entry.

On GNOME Shell 51.1 (Wayland), the packaged application delivered the waiting
PNG after a filter reorder. The next JPG also uploaded once and both
mappings survived relaunch. The signed .NET Flatpak profile was imported
through the ordinary desktop. After one additional Rust transfer, .NET
reopened both rows and the original daily log was intact. A separate fresh
profile against Immich 3.4.2 had exactly one original after restart and its
378 bytes matched the local file. The Linux archive was repackaged byte
for byte, SHA-256 `b9cb89db43eaf5ba2764734c4769ff42536a4e084dc4bb6aae48bde23c841585`.
See `artifacts/rust/prototype/8d415dc/{package-verified.json,gnome-pending-filters/result.json,gnome-guided-dotnet-return/result.json,gnome-first-launch-immich/result.json}`.

All 88 ordinary Linux application tests and the four local TLS integration
cases passed, alongside formatting and Clippy. The packaged worker also
passed four stop/restart scenarios. The desktop account did not reach the 16
native watch registrations required for the final-inventory trial. The trial
passed under the isolated Linux test UID, with one additional periodic
source and no duplicate transfers after restart. See `native-app-tests.log`,
`normal-stop.json` and `normal-final-inventory.json` under the same revision.

On the local Windows Server 2025 x64 VM, the guided import kept the
shipping photo and its NTFS identity. The first Rust scan found it unchanged,
and one new file uploaded. An ordinary second launch found both unchanged.
The first attempt ended before import when the loopback test peer could
not bind its port. The same DVD passed on a fresh VM overlay.
See `artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-8d415dc-pending-02/verified.json`.
The eight Windows payload files matched their manifest. Packaging the two
compiler archives twice produced SHA-256
`08d3058d6d6b84a11b445e54d6e2e09ad91821afdf113bb91c5ccab4e6204670`.
See `artifacts/rust/prototype/8d415dc/checks/windows-pending-package.json`.

The Windows folder editor saved the reordered extensions with **Save and
apply**. The previously refused PNG and the subsequent JPG each uploaded
once, with matching SQLite IDs. The PNG kept its NTFS identity. Two more
desktop launches sent no further originals. All 47 native Windows application
library tests passed, including the artificial legacy-queue case. The first
editor test DVD omitted a test helper. The corrected DVD ran with the same
product archive and test executable. The 2048 MiB guest shut down normally.
See `artifacts/rust/local-windows-server-2025-x64/20261203/pending-filter-ordinary-8d415dc-02/verified.json`.

The local archives are `linux-x64/immich-folder-watch-linux-x64.tar.gz`
and `windows-x64/immich-folder-watch-windows-x64.zip` under
`artifacts/rust/prototype/8d415dc/`. The
[prototype guide](rust/prototype.md) covers launching the desktop and
importing a test profile.

The [product CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47158996373)
confirmed 195 source hashes per target and ran 40 queries with zero extraction
errors. Windows reported zero findings. Linux reported only the two deferred
HTTP Digest proxy findings at `digest_proxy.rs:28` and `:29`, so that job
remains red. See `checks/hosted-8d415dc-verified.json`.

The next known x64 behavior difference concerns timestamps without an offset.
On the packaged Linux worker, seven downloaded originals were compared with
the signed .NET worker. All three explicitly zoned timestamps matched.
The four dates without an offset kept the download time in Rust and used
the historical local time in .NET. Their download order also differed.
See `remote-time-comparison/result.json` under the same revision.

### Returning to a previously configured upload account or folder

These trials used revision `4bb6e6b0bf797e3e4ab26387fd59ab013800a33b`.
Unpack the complete archive and start the desktop alongside its worker as
described in the [prototype guide](rust/prototype.md).

The settings transaction now records the input and output digest of each
affected upload queue. Changing accounts retires pending photos for both
accounts. When only the filter order changes, the worker carries forward
photos from the previously selected folder policy. A second recovery can
recognize a queue already saved before interruption. For an interrupted
older settings transaction, the worker checks the two journal generations
and records the approved transition before writing a changed queue.

The Linux development worker passed all three previously failing upgrade
cases and still delivered the pending photo after a filter reorder. Two
further starts sent no duplicates. Four interruption trials used actual
settings saves from the two older workers. Recovery preserved the three
approved uploads. All 55 application library tests passed. See
`artifacts/rust/prototype/pending-filter-qa/v1-debug-02` and
`legacy-scope-fixed-debug.json` in the same QA directory.

On GNOME Shell 51.1 (Wayland), the packaged application sent the waiting
PNG once after **Stop**, reordering the file filters and **Save and apply**.
A later JPG uploaded once and both mappings survived the next desktop launch.
Returning to an earlier account, completing an unconfigured profile and
returning to a former folder all left the withdrawn photo on disk. Two
additional starts in each case sent no duplicate. The `9bada23` worker
could also read the saved queue. The four ordinary stop scenarios and
the final inventory with up to 18 sources passed. A separate first launch
against Immich 3.4.2 returned the original 378 bytes and one asset after restart.
See `artifacts/rust/prototype/4bb6e6b/gnome-pending-filters/result.json`,
`pending-native/` and `gnome-first-launch-immich/result.json`.

Seven packaged Linux trials interrupted the workers nine times during
saves by the current worker and by the two previous workers. Each
profile recovered the three permitted photos and their album assignments.
Two further launches per trial sent no more data. The local Ubuntu x64
archive matched a second packaging byte for byte, SHA-256
`9fe451160c01eab822be973662973e4ffb63a721ef88b924e6e82152cbfdc8ba`.
See `interrupted-profile-switch.json` and `package-verified.json` under the
same revision.

The guided GNOME import opened the signed shipping Flatpak profile and
preserved the original daily log. Following one new Rust transfer, the
shipping application reopened both transfer rows. The normal desktop
also resumed the registered profile. See
`gnome-guided-dotnet-return/result.json`. Both trusted and untrusted
loopback TLS trials passed with the native application integration binary.

On local Windows Server 2025 x64, all three older profile cases left the
withdrawn photo on NTFS. The previous package sent it in each control.
The worker also resumed two interrupted account changes with four original
file identities intact. Only one newly added photo transferred, and the next
two starts were quiet. The 2048 MiB guest shut down normally. See
`artifacts/rust/local-windows-server-2025-x64/20261203/pending-filter-fixed-4bb6e6b-01/verified.json`.

### Pending uploads after editing folder filters

The portable worker at `9bada23` omitted a previously observed photo after
the editor saved the same extensions in a different order. It also uploaded
a queued photo after the operator changed its destination album and then
restored the former album before starting the watcher. Both behaviors were
observed on Linux x64 and on the local Windows Server 2025 x64 guest.
The [restart trial](../tools/rust-qa/prototype/upload_new_stop.py) checks
the received bytes, album assignments, SQLite rows and two further starts.

At `9bf70e5`, Save checks the old queue before publishing settings. After
publication it carries receipts across equivalent filter orders, retires
receipts for changed policies, and flushes the profile directory before
retiring the settings transaction. The old worker can read the resulting
queue. The saved order of all three filter lists stays visible to the editor.

On GNOME Shell 51.1 with Wayland, the operator stopped after an HTTP 503,
reordered the extensions in the folder editor and restarted monitoring.
The packaged worker sent `queue.png` once. The existing photo and the file
added during the pause stayed local. The next arrival uploaded once, and
the second desktop launch reopened both IDs. A separate upgrade from the
`9bada23` worker checked exclusion lists, album changes, an independent
source and a same-size replacement. Returning to the original account before
restart also kept its withdrawn upload out of the queue. The earlier worker
read the edited queue and produced the same three expected mappings.
See `artifacts/rust/prototype/9bf70e5/gnome-filter-reorder/result.json`
and `pending-native/{reorder,stop,final,account,legacy-readback}.json`.
The checked-in GNOME trial repeated the change with **Save and apply**.
See `gnome-pending-filters-apply-02/result.json`.

Three Linux process interruptions covered the settings exchange and the
publication of the changed journal. Before the settings exchange the first
journal generation survived. After the exchange, recovery either published
the second generation or reopened it. Two subsequent starts sent no
duplicates in each case. The separate first launch against Immich 3.4.2
returned the original 378 bytes and one asset after restart. The signed
Flatpak profile switch also passed, including reopening both transfer rows
with .NET and preserving the original daily log. The Linux archive was
repacked byte for byte, SHA-256 `32dd7754f24ff80980d3a9bdd2694119ab9eefbf35d720410779676773a48ac8`.
See `pending-save-interruption/verified.json`, `gnome-first-launch-immich/result.json`
and `gnome-guided-dotnet-return/result.json` under the same revision.

On the local Windows Server 2025 x64 guest, the older worker left five
refused uploads. With the new pair, `keep.png` reached its original album
once, the control photo kept its assignment and the new photo reached
its selected album. The replacement, offline arrival and the withdrawn
album assignment produced no uploads. Two subsequent starts were quiet.
The four ordinary stop scenarios and the final-inventory trials also
passed. With a held NTFS settings file and a populated older queue, the
worker recovered on both sides of the settings replacement. Each profile
sent its queued photo once. The 2048 MiB guest shut down normally. See
`artifacts/rust/local-windows-server-2025-x64/20261203/pending-filter-fixed-9bf70e5-01/verified.json`.
All eight Windows package entries matched the hashes from the two
compiler archives or the selected project files. Packaging twice produced
SHA-256 `dddb5f33ca38c84a85788129cd4db68c57dba1ac86d6168bf4038f50bdccd3d8`.
The ordinary Windows editor saved the reordered list and uploaded
the queued photo once. The control editor at `9bada23` skipped it.
All 45 Windows application library tests passed in the guest, including
the conflicting file-stamp test. See `pending-filter-editor-9bf70e5-03/verified.json`.

The guided handover on a separate Windows overlay kept the installed WPF
profile intact when the import was cancelled. After confirmation, Rust
reopened the original NTFS photo and mapping, transferred one new photo
and found both unchanged after restarting. Both packaged x64 desktops
therefore ran with an imported shipping profile at this revision.
See `guided-import-9bf70e5-pending-01/verified.json` in the same VM evidence directory.

The x64 [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47149047819)
covered all 195 Git source files, including all four changed modules.
Each target ran 40 queries with zero extraction errors. Windows reported
zero findings. Linux reported the two deferred HTTP Digest proxy findings.

An upgrade trial subsequently found a stale queue at `9bf70e5`. The old
worker queued a photo for account B and its editor switched to A. Saving B
again with the new editor sent the old photo. Restoring settings without
an account or revisiting an older order of the same source filters also
revived an old upload. All three reached the test peer and SQLite.
See `pending-native/legacy-scope-control.json` and the
[upgrade fixture](../tools/rust-qa/prototype/upload_new_legacy_scope.py).

A separate seven-photo download comparison found an open timestamp case.
UTC and explicit offsets produced identical file times in Rust and .NET,
including an offset timestamp with 16 fractional digits. If the server
omitted the offset, the Rust worker downloaded those files last and kept
their download times. The signed .NET worker used the local time zone for
the date. The Linux trial covered winter, summer and both 2020 clock
changes in Europe/Berlin. See `remote-time-comparison/result.json`.

### Windows contrast themes and x64 compiler inputs

The previous portable Windows editor at `7ae4fb7` retained its ordinary
palette under two Windows Server 2025 contrast themes. The local guest
observed the same label, selected tab and disabled button through both
switches and the return to ordinary mode. The Rust desktop now reads
the system colors for its editor and profile dialogs. Four egui render
tests cover selection, disabled text, numeric entry, hover and restoration.

On the local Windows Server 2025 x64 VM, the portable editor at `9bada23`
kept the same window through both contrast themes. The connection label,
selected tab and disabled Save button took the exact window, highlight
and button backgrounds reported by Windows. The observer counted 82,
79 and 99 text pixels matching their respective system colors in the
dark theme, and 84, 52 and 99 in the light theme after minimizing and
restoring the window. A separate .NET profile prompt opened in the dark
theme with 521 matching heading pixels. The three ordinary editor crops
matched their original bytes after contrast was disabled. The test
restored all eight system colors and the guest shut down normally at
2048 MiB. The receipt is `artifacts/rust/local-windows-server-2025-x64/20261203/contrast-fixed-01/verified.json`
(SHA-256 `f1d98844f98e8430edafcfd8a7db9d6908153934374aa1ef724b8a2fc03cf60f`).
The older control yielded a verified screen observation before shutdown.
A repeat control encountered a guest stop code, `0x1E`, before its result.
The host retains the color counts, histograms and hashes of the Windows
crops. The individual bitmap files were measured on the guest. In the
disabled state Windows retained the last contrast theme's name.

The guided Windows profile switch then passed on a fresh WPF test overlay
using the same ZIP. Cancelling preserved the donor. After confirmation,
the first Rust scan found the existing photo unchanged, one new photo
uploaded and the restarted watcher found both unchanged. The original
database row and NTFS photo identity survived. The account clock advanced
from `2026-11-30T20:49:15.7572055Z` to `2026-12-03T06:42:58.4366344Z`.
See `artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-9bada23-01/verified.json`
(SHA-256 `5892c1071feee3d36572d96c3e5b378092d6b05eea8337799af345fdf9dc394e`).

On GNOME Shell 51.1 with Wayland, the packaged editor at `9bada23` showed
the same connection label through light, dark, high-contrast dark,
high-contrast light and restored light. The observed panel/text gray
levels were 248/80, 27/140, 0/255, 255/0 and 248/80. All five label crops
matched the previous package byte for byte. The original watcher stayed
alive through the switches and uploaded one photo. In a separate first
launch against Immich 3.4.2, the native chooser selected the media folder.
The server returned the original 378 bytes and still had one asset after
restart. The GNOME startup settings and signed .NET import also passed.
The returning shipping reader reopened the Rust transfer and the original
.NET daily log kept its inode and bytes.

These receipts are under `artifacts/rust/prototype/9bada23/`:
`gnome-appearance/result.json`, `gnome-first-launch-immich/result.json`,
`gnome-startup-settings/result.json` and `gnome-guided-dotnet-return/result.json`.
All 85 enabled application tests and 24 desktop tests passed on Linux.
The four TLS tests requiring a private peer passed separately, including
the system's refusal of the untrusted issuer before any HTTP request.
With a private UID, native watches detected the nested upload in 1.01
seconds. With the desktop UID's watch quota exhausted, the worker
reported the OS error and uploaded by periodic scan. Both Clippy and
format checks passed. A second packaging reproduced the
Linux archive, SHA-256 `aa6459fe37dc29c62a8b295ecbbae82fec7036f831bb91952dd3f4e1f715a9a1`.
The eight Windows manifest entries matched the compiler outputs and the
repacked ZIP reproduced SHA-256 `7c3e80af146b5ca33d8e5556afaa89c7b353cdd6b9f32219749f1fc647c546a1`.

CodeQL verified all 195 Rust source hashes at the packaged commit. Both
target configurations ran 40 queries with zero extraction errors. Windows
reported zero findings. Linux reported the two deferred HTTP Digest proxy
findings on lines 28 and 29 of `digest_proxy.rs`. The original archives
and their comparison are in `checks/hosted-9bada23-verified.json`.
[Analysis results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47049162432).

The Windows x64 combined compiler rejected three stale safe-fs source
hashes. Two independent source selections and two inventory worker builds
agreed on their replacements. Under private X11 the rebuilt inventory
worker discovered a new photo in 4.60 seconds while hidden, then
reopened the original window and quit. A separate unprivileged,
read-only container observed the leaf directory read through inotify
while the host UID's watch quota was exhausted. See
`artifacts/rust/prototype/7ae4fb7/combined-selection/hidden-native-uid65532/result.json`.
[Build inputs](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index).

Both [Windows x64 combined builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47049156412)
and the [tray compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47049156396)
passed at `9bada23`. The two independent combined executables ran on the
local Windows VM. SQLite, the YAML round trip, mesh generation, WebSocket
ping and all five legacy upload cases passed in both. The guest sent the
results before the separate renderer comparison. The original archive is
`artifacts/rust/local-windows-server-2025-x64/20261203/ordinary-dual-9bada23-02/native-smokes.zip`
(SHA-256 `78b339845effab7b6d9260c726deba67bd63dc7d0e8be6c90b4a75fc809ee102`).
The first renderer comparison lost the guest during capture. Windows
recorded a `0x1E` bugcheck with parameter `0xC0000006`. On a fresh
2048 MiB overlay the ordinary CPU editor changed 209 field pixels and
performed 139 full GDI transfers. The wgpu control changed 177 pixels.
Both returned to the original input desktop and the VM shut down normally.
See the [native integration receipt](../tools/rust-qa/windows-local/README.md)
and `ordinary-dual-9bada23-02/verified.json` (SHA-256
`f3fdb51cf05b26cd4edf7a94f91c91c85d8803f308719eb796f71a039a3b5815`).

The original SPDX generator refused the witnessed `ifw-http` manifest
because the standalone integration program uses its own HTTP client. The
corrected generator matched all 250 compiled Windows crates and 338 Linux
crates to the native compiler receipts. For each target two offline generations
produced identical SPDX documents and notice ZIPs. The separate Windows
editor and combined build also passed. The portable product archive still
uses the earlier reviewed notices. Its executable-specific inventory remains
open. [Native component results](rust/rw02-combined-sbom.md).

### Live activity in the open session log

The portable x64 desktop at `7ae4fb7` displays newly saved transfers
while its internal session log is open. Reading the log preserves the
running watcher, unsaved settings and earlier desktop messages. Closing
the viewer releases its read-only worker. Paths in live progress and file
errors now mask the configured API key and keep each message on one line.
[Operator guide](rust/prototype.md) · [Native checks](../tools/rust-qa/prototype/README.md).

On GNOME Shell 51.1 with Wayland, a new upload's full path and asset ID
appeared once in each of six observations of the original window. The
first was 0.124 seconds after the observer saw the entry on disk. The
test peer received each photo once. SQLite contained the same ID, the
watcher kept its PID and the unsaved URL stayed in the editor. Closing
and reopening the log and then restarting the desktop preserved exactly
one copy of each entry. GNOME Files opened the configured relative log
directory on the fourth launch. The previous package at `2261254` missed
the new entry in all 18 observations over 7.323 seconds. See
`artifacts/rust/prototype/7ae4fb7/gnome-live-log-restart/result.json`
(SHA-256 `5180945ef2abb0810a9330188629a2049e78e31a621984105050c2331b4370ad`).

A second GNOME run saw the saved upload after 0.635 seconds. Hiding the
editor with the log open stopped the reader and kept the watcher running.
Launching the desktop again restored the same editor with a new reader.
Quitting directly from that open log stopped both processes and preserved
the configuration and SQLite state. See `gnome-live-log-shutdown/result.json`
(SHA-256 `5d060fbf5265f1071340c26534a1bf4db5f101cc7e55f0758d761dde46375bd5`).

On the local Windows Server 2025 x64 VM, the internal log showed the
full path and Immich 3.4.2 asset ID while the watcher was still running.
The observer found the line and checked SQLite within 989 ms of seeing
it on disk. Reopening the window used a new reader and showed the exact
line once. The previous package at `2261254` missed the entry throughout
the 9.455-second observation. After relaunch, Immich still held one
378-byte original in Windows Camera with the same ID and NTFS mapping.
Explorer opened the configured folder. Event Viewer opened the project's
registered channel and the channel contained the saved settings event.
The separate refused upload of `Café am See.jpg` kept the file. Overview
and saved activity both reported its full NTFS path and HTTP 403.

The first Windows attempt stopped at a combined comparison of the
reopened row and saved history. Its diagnostics did not identify which
comparison failed. The repeated test checked each condition separately
and counted one matching entry both on disk and through a fresh worker
read. After that successful product test the guest reported Windows stop
code `0x7A` during shutdown. The complete results before shutdown are in
`artifacts/rust/local-windows-server-2025-x64/20261203/live-activity-fixed-02/verified-before-shutdown.json`
(SHA-256 `560d36cdb57a48ced523617c27c3f074cd13434576d1b7d20ae58d3fdc9e1b85`).
On a fresh 2,048 MiB guest overlay the same package passed the live-window
check again in 734 ms. This time the observer also retained the counts in
its receipt. One of the six worker history entries matched the upload,
and the daily file contained it once. See `live-activity-fixed-04/verified-live-window.json`
in the same Windows evidence directory (SHA-256
`325713dc718916655a4d2b5181f70fa5f2348d2d553aa2e81192c81ab7aa3459`).
Event Viewer finished loading and closed normally, the independent HTTP
403 trial passed and this guest shut down cleanly. The original guest
images retained their metadata. The complete result is
`live-activity-fixed-04/verified.json` (SHA-256
`8e23659db45de5f705d18a75810efe8fa82b90f7a290e3cd6b1ca0cab58160de`).

The packaged Linux worker reported the first committed upload while the
peer was still holding the second upload's response. Each success appeared
once with its own local path and returned ID. The reader retained complete
lines across a UTC day boundary and a partially written UTF-8 character.
Temporarily replacing its active directory made the reader report that
the log was unavailable. Restoring the original directory recovered the
history. With a synthetic API key embedded in a refused filename, both
manual scan and monitoring masked the key in live progress, the error
report and saved activity. The OS filename and original bytes survived.
See `checks/live-history-batch.json` in the revision directory and the
[packaged worker comparison](../tools/rust-qa/prototype/live_log.py).

All 85 application and worker tests, 20 desktop tests and four separately
configured TLS tests passed. Rustfmt, first-party Clippy and the workspace
dependency check passed. The Documents portal test verified the displayed
filename after restart and the saved grant in the worker's log. Upload,
download, recoverable trash and restart passed on isolated Immich 3.4.2.
See `checks/native-checks.json`, `gnome-grant-label/result.json` and
`checks/immich-342.json`. Independent review covered the lifetime of the
reader, a stale profile query and masking in live diagnostics.

On the ordinary GNOME desktop, two uploads and two downloads against
Immich 3.4.2 had distinct original bytes and IDs. All four saved entries
were present after restart, with zero repeated transfers. The signed
.NET 3.0.4 Flatpak also imported into Rust and read both mappings on return.
Each application sent one photo. The .NET daily log kept its inode and
contents. On the first attempt the test driver could not confirm the
pointer was over **Import profile**. The unchanged programs and driver
completed the full run on the next attempt. See
`gnome-transfer-logs-real/result.json` and
`gnome-guided-dotnet-return-02/result.json` in the revision directory.

Both archives in `artifacts/rust/prototype/7ae4fb7/` reproduced byte
for byte from their compiler outputs. All seven Linux manifest entries
and all eight Windows entries matched.

- `linux-x64/immich-folder-watch-linux-x64.tar.gz` has SHA-256 `25f1cbef47a5a26756d3a1113cecaad20acd2e7ae9f1c1c22692b295290dbd9c`.
- `windows-x64/immich-folder-watch-windows-x64.zip` has SHA-256 `25b02581307fd1cc64a3c2473792172e28c8ae778a71ba91f649c46e65090922`.

CodeQL analyzed the packaged Git revision with 40 queries per target.
All 193 Rust source hashes matched. Windows reported zero findings and
Linux reported only the two previously deferred HTTP Digest proxy findings
at lines 28 and 29 of `digest_proxy.rs`. The latter keep the Linux check
red. Both extractions completed with zero errors. See
`checks/hosted-7ae4fb7-verified.json` (SHA-256
`62233562cd581cddf79321f65a62f7e246678813d89bc41441b0b83afffcf479`).
[Static analysis for the packaged source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47043752352).

At `7ae4fb7` the separate Windows x64 integration compiler still used the source
selection from `b74fa23`. Two fresh offline resolutions of `7ae4fb7`
reproduced all 20 files, including all 82 entries in the x64 project
inventory. The only changes in the three inventories were the Git hashes
of `safe-fs/src/lib.rs`, `linux.rs` and `windows.rs`. Both an independent
review and the source-index generator checked the original files. The
new receipt has SHA-256
`a71bbf279c11668bfa2a0d59a41f01c5866577989071157e444fbc81f8188ffe`.
See `combined-selection/verified.json` in the revision directory and the
[subsequent Windows and GNOME work](#windows-contrast-themes-and-x64-compiler-inputs).

### Retrying local cleanup after an acknowledged upload

The portable x64 worker at `2261254` records a successful upload and
displays its time even when the OS prevents the subsequent local deletion.
With monitoring active, it retries after about five seconds. Before removing
the inbox copy, it uploads the current file, checks the returned asset's
original bytes, confirms the album assignments and checks that the file
still identifies the same object. **Scan once** reports the OS error and
returns. [Operator guide](rust/prototype.md) ·
[Native test procedures](../tools/rust-qa/prototype/README.md#retrying-local-deletion-after-a-verified-upload).

The signed .NET 3.0.4 Linux worker recovered after 5.67 seconds and the
published WPF desktop recovered on NTFS after 5.81 seconds. The older
Rust watcher stayed stuck on each OS. Ten deletion tests against the
released Linux assemblies also passed. See the [earlier package controls](#individual-uploads-and-downloads-in-the-activity-log),
`artifacts/rust/prototype/aba0d93/checks/shipping-cleanup/verified.json` and
`artifacts/rust/local-windows-server-2025-x64/20261203/cleanup-wpf-03/verified.json`.

On GNOME Wayland, the ordinary desktop showed one upload and one failed
cleanup. Its transfer time agreed with SQLite while the folder was still
read-only. After write access returned, the same watcher removed the file
in 4.61 seconds. Immich 3.4.2 returned one creation and one duplicate for
the same original. After a normal desktop restart the album still held
one photo and no transfer ran. See `gnome-cleanup/result.json` in
`artifacts/rust/prototype/2261254/` (SHA-256
`66f812654ea4a1ddc47eb3c3645342f98cc726f715e0c8d22f4732bf68c6ef8f`).

On the local Windows Server 2025 x64 desktop a reader held the file open
without delete sharing. Overview reported the upload, the saved time
and the NTFS error. The same watcher cleared the error after the reader
closed. The native worker recovered in 5.06 seconds for **Upload all**
and 5.03 seconds for **Upload new**. A replacement kept its own NTFS
identity until its bytes and album were confirmed. A refused second
album assignment retained the file and SQLite state until recovery.
The 2,048 MiB guest shut down cleanly. The receipt is
`artifacts/rust/local-windows-server-2025-x64/20261203/cleanup-final-01/verified.json`
(SHA-256 `cef3f551ecbc5889617bfcb45811c6f34542cde002f551aeb21bf3f900d982d4`).

A separate ordinary first launch on that VM uploaded one 378-byte photo
to disposable Immich 3.4.2. After the second desktop launch the Windows
Camera album retained one asset with the original bytes. Its NTFS identity,
stored transfer time and configuration stayed the same. Both desktops
quit normally. See `cleanup-final-immich-01/verified.json` in the same
Windows evidence directory (SHA-256
`3e3fe23508b9955feef1f637770db40a9d74cba279dbdf77f033ea13517bde5a`).

With native Linux filesystem notifications, both upload modes recovered
in about five seconds. A replacement with the same size and timestamp
stayed until its own confirmation, including a byte-identical replacement
with a new inode. An unavailable remote original (HTTP 503) left the
stored transfer time intact and was retried after 5.01 seconds with a
120-second scan interval. With a one-file batch, a still-blocked older
file let a second overdue cleanup finish after the worker resumed.
The packaged worker also passed the ordinary stop, final inventory,
signed overlapping-folder and older duplicate-mapping regressions.
See `checks/cleanup-retry-linux.json`, `checks/reopened-cleanup-unavailable.json`
and `checks/fair-cleanup.json` in the revision directory.

On disposable Immich 3.4.2, two named folders selected a photo and its
same-size, same-time replacement. The parent album kept both photos and
the child album received only the replacement. Both remote originals
matched the input bytes. On `aba0d93` the child had received the earlier
photo. A separate peer refused the second assignment with HTTP 403. The
new package retained the local replacement, the old SQLite mapping and
the account clock until a later successful scan. See
`checks/overlap-albums-immich.json` and `checks/overlap-albums.json`.

The guided GNOME import also passed. The signed .NET 3.0.4 Flatpak
uploaded one photo, Rust reopened the imported profile and uploaded a
second, and the returning .NET desktop read both mappings. Each original
was sent once. The original .NET daily log kept its inode and bytes.
See `gnome-guided-dotnet-return/result.json` (SHA-256
`27ac54139d08a4bd5535b985473c7ee22f3a251ff3707d599ca64b5073460aa3`).

All 84 regular application tests and the four separately configured TLS tests
passed. Rustfmt, first-party Clippy and the workspace dependency check passed.
An independent review checked the confirmed ID, file verification and refusal
path. It found no blocking issue in this change.

Both archives are under `artifacts/rust/prototype/2261254/`. Repacking the
same inputs reproduced each archive byte for byte. All seven Linux and
eight Windows manifest entries matched.

- `linux-x64/immich-folder-watch-linux-x64.tar.gz` has SHA-256 `7a8e26dee5cce20b4077b9df2ea4d2f1540c4f771d483c28904d294f531a3025`.
- `windows-x64/immich-folder-watch-windows-x64.zip` has SHA-256 `7438ad01ed03e760099f6fde02f53b91383cce5d8037a26d40388aee1317e8c9`.

CodeQL analyzed the exact packaged revision with 40 queries per target.
The source digests matched all 193 Rust files on both targets and extraction
reported zero errors. Windows reported zero findings. The Linux gate failed
on the two previously deferred HTTP Digest proxy findings at lines 28 and
29 of `digest_proxy.rs`. See `checks/hosted-2261254-verified.json`
(SHA-256 `7d1221789340b453a9eafb364e851889aa60af870448d35fafe74735b1bb7204`).
[Static analysis for the packaged source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47039689724).

The separate combined Windows integration profile still stops at its
older pinned first-party `project-sources.json`. Both x64 and ARM64
reported the same selection mismatch at `a4696af` and `2261254`.
The portable x64 worker and desktop used their own compiler runs.
[x64 combined-profile run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47039682220) ·
[ARM64 combined-profile run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47039682315).

An earlier test exposed a stale session log on GNOME. With
**Open logs** already showing the previous session, a new upload reached
the peer and the worker saved its path and asset ID. The open viewer
missed the line in eight observations over 7.4 seconds. Closing and
reopening the viewer displayed the exact saved line with the same watcher
and unsaved settings draft. The shipping GNOME viewer refreshes the session
buffer every second. See `gnome-current-log/result.json` and
`gnome-current-log/screens.json` in the same revision and the
[subsequent fix](#live-activity-in-the-open-session-log).

### Individual uploads and downloads in the activity log

The `a4696af` worker writes an Information entry after it commits a
transferred file's mapping and account clock. An upload names the source
path, album and asset ID. A download names the asset ID and destination.
This also applies to downloads initiated by album polling. An unchanged
file, adoption of an existing local original and a rejected mapping
produce no success entry. Logging follows the user's saved target and
threshold. [Operator guide](rust/prototype.md) ·
[Desktop tests](../tools/rust-qa/prototype/README.md#read-individual-transfers-after-restarting-the-desktop).

On the previous package, both the private GNOME desktop and the local
Windows x64 VM transferred four distinct originals to or from Immich
3.4.2. After restart the activity still showed the completed batch, with
no per-file success entries. Both editors reported a subsequent refused
mapping. See `artifacts/rust/prototype/d11bd8f/gnome-transfer-logs-control-02/result.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/file-log-control-03/verified.json`.

On GNOME Wayland, the new desktop received two different `received.png`
originals and uploaded two different `camera.png` originals from the root
and an album folder. After a normal restart, **Open logs** displayed all
four original records with their matching paths and Immich IDs. The fifth
photo reached the album (HTTP 201) before the controlled mapping refusal.
Its error appeared alongside the four earlier successes. See
`artifacts/rust/prototype/a4696af/gnome-transfer-logs/result.json`
(SHA-256 `c52dcff220099314d1832674fd4f79b28db6215b7616ac8133d7252b87fd38d9`).

On the local Windows Server 2025 x64 guest, the desktop uploaded one
`outgoing.png` and downloaded one `incoming.png` in each of two named
albums. The four originals had distinct bytes and IDs. After restart the
four lines visible in **Open logs** matched the private activity and
configured daily file. A subsequent refused mapping produced a file
error and preserved all four records and the account time. The 2,048 MiB
guest shut down cleanly. See `file-log-fixed-02/verified.json` in the
Windows evidence directory (SHA-256
`8986b8beed7706bf0ad1076a9a59ce3c7a5a14c9380f343d3bfd136a01c1bfc3`).

After guided import from a signed 3.0.4 Flatpak, the separate daily files
showed one upload by .NET and one by Rust. The returning .NET desktop read
both mapped photos from the checkpoint. The original .NET daily file kept
its content and inode. See `gnome-import-file-logs/result.json` in the
same package directory (SHA-256
`b292dadb77633c7f6c869a66b95149f79bec3b35710ab4db3e860d5ff182bf81`).
On the local Windows guest, Open logs opened both the imported WPF log
directory and a separately configured relative directory in Explorer.
The original WPF daily file kept its 2,232 bytes, digest and NTFS identity.
See `file-log-wpf-01/verified.json` in the same Windows evidence directory
(SHA-256 `e48c87461d02b8e12783fb52e0f62b3f5e7eaff262addf3aab73c0ec44a05148`).

The new Linux package logged an upload and a download at Information.
At Warning and None the same operations completed with zero success
lines. The private history and configured daily file agreed. A synthetic
key embedded in the folder name was redacted and its Unicode line separator
was reduced to a space. The next process found both files unchanged in all
three cases. See `artifacts/rust/prototype/a4696af/checks/transfer-log-settings.json`.
After an upload was accepted but its mapping refused, one upload-only retry
produced one success line for that file. A bidirectional folder recognized
the existing bytes and added no download-success line when adopting them.
See `checks/transfer-log-settings-recovery.json` in the same revision.
For a 257-photo album the daily activity contained all 257 correct download
paths and IDs. A new process returned the last 120 complete lines from
that file. See `checks/large-transfer-history.json`.
All 79 regular application-crate tests, four separate private TLS tests,
Clippy, rustfmt and the workspace dependency check passed.

The native packages are under `artifacts/rust/prototype/a4696af/`.
The Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz` has SHA-256
`a24bb5f181047812097988a44c0b0b4cd27de629a64ab007c3159f2820525099`.
The Windows archive `windows-x64/immich-folder-watch-windows-x64.zip` has SHA-256
`fc68fcf40564b8a8d00e913ccd03076860f0f38bd65c140f47da69c1d772314f`.
The seven Linux and eight Windows manifest entries matched their archives.

CodeQL analyzed this packaged revision with 20 security rules and 40 queries per
target. The two official archives matched all 193 source digests. Both analyses
completed without extraction errors. The Windows configuration reported zero
findings. The Linux job failed its findings gate on the two previously recorded
HTTP Digest proxy hashes in `digest_proxy.rs` at lines 28 and 29. See
`checks/hosted-a4696af-verified.json` (SHA-256
`2b047fc6c25f26b98805f197c6001773ffbed7a1eaff7bc0c530064c40dee98c`).
[Static analysis for the packaged source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47034232732).

The earlier x64 packages could get stuck on **Permanently delete local files
after verified upload**. On Linux, with one attempt configured, both `a4696af` and the
preceding package retained the matching file and SQLite row when the
directory temporarily lost write permission. After permission was
restored, the new worker still reported the failure for 15 polls over
14.26 seconds with native watching active. Its overview also kept the
previous transfer time while SQLite had recorded the upload. Restarting
monitoring reuploaded the original, received the same ID, verified the
server bytes and removed the file. With the same transient OS error, the
signed .NET 3.0.4 worker retried and cleaned up after 5.67 seconds in
the same process. See `checks/cleanup-permission-native-uid.json` and
`checks/cleanup-signed-live/verified.json`.

On local Windows x64 an NTFS reader denied delete sharing through the
first cleanup attempt. After closing that reader, the same worker still
reported the sharing violation for four more one-second intervals. The
restart received the same asset ID, checked its original bytes and removed
the local file and mapping. The peer retained one asset. See
`cleanup-retry-01/verified.json` in the Windows evidence directory
(SHA-256 `1738fb7fe68fbf202ce7eb072af070d36a4d89ce8eafbcb12e6bdcfbd35f632c`).
The [subsequent cleanup trials](#retrying-local-cleanup-after-an-acknowledged-upload)
cover the same watcher, an independent replacement and the account time
while cleanup is pending.

### Transfer history after an acknowledged upload

The `d11bd8f` prototype commits a completed upload or download, all
applicable mapping rows and the account's latest transfer time in one
SQLite transaction. An overlapping source can change its mapping during
an upload. The old worker reported zero completed uploads in that case
but advanced the account clock. The same test on the revised worker
preserved the previous time and both original mappings. After a successful
retry it updated the rows and clock together. Both versions use the
shipping version 1 database layout.
[Operator guide](rust/prototype.md) ·
[Native recovery procedures](../tools/rust-qa/prototype/README.md#transfer-history-after-immich-returns-the-asset-id).

On Linux x64 and on the local Windows Server 2025 x64 guest, a separate
SQLite connection took the writer reservation immediately after the
`8fb49b5` worker committed its account time. It verified that the new
mapping was absent, then terminated the worker. On both systems the
upload-only folder retried the same original, received the original asset
ID and reopened quietly. The Linux probe covered all three modes and an
inbox with local deletion enabled. On Windows the seed was the retained
profile and NTFS photo from the WPF 3.0.4 MSI. Its original data survived.
See `artifacts/rust/prototype/8fb49b5/checks/accepted-clock-live.json` and
`artifacts/rust/local-windows-server-2025-x64/20261203/accepted-clock-split-01/verified.json`.

The new Windows worker imported that WPF profile. A refused write kept the
original row and transfer time. On retry the new row and account recorded
the same time, and an ordinary desktop launch found both photos unchanged.
The donor YAML, database, NTFS original and import receipt survived. Fresh
NTFS profiles passed the same four modes as Linux, plus a download whose
mapping was refused after the original appeared on disk. Two later launches
verified the original and reopened the new mapping. See
`accepted-clock-atomic-03/verified.json` in the same Windows evidence directory
(SHA-256 `3747ffa8d3889c8712cb960f1b1308b2a139a2749930dfc437a384119e18eaac`).

The Windows upgrade trial then stopped the old worker after a controlled
mapping refusal in each of the four modes. The new worker reopened each
same NTFS profile against its original peer. Upload-only retries received
the original asset ID. The bidirectional folder verified the existing photo
with one original request. The final starts saw two unchanged files in the
first three modes and one in the cleanup inbox. See
`accepted-clock-atomic-06/verified.json` (SHA-256
`c75f5aa467672d0b5ca9346b6d9f0e3119fb841d60c30b0e3bafe0f2a9c31acc`).

The GNOME Wayland desktop selected a folder and uploaded two PNGs to a
named album on isolated Immich 3.4.2. After Immich accepted the second
album assignment, the observer made the disposable mapping table
ineligible for a write. The ordinary editor reported one failed item.
The old package had already advanced the clock. The new one kept the
first photo's time and row. After the worker was killed and the refusal
removed, Immich recognized a second body for the same original and
returned HTTP 200 with its first asset ID. The next editor start reported
two unchanged files. Both files retained their identities and bytes.
See `gnome-upload-clock-control/result.json` under `8fb49b5` and
`gnome-upload-clock/result.json` under `artifacts/rust/prototype/d11bd8f/`.

The ordinary Windows editor uploaded two distinct PNGs to a named album
and downloaded a third original from isolated Immich 3.4.2. The next
launch found three unchanged photos. Their NTFS file identities, bytes,
Immich IDs, complete album membership and account time matched the first
session. The local guest ran with 2,048 MiB of RAM. See
`artifacts/rust/local-windows-server-2025-x64/20261203/real-immich-d11bd8f-mirror-01/verified.json`
(SHA-256 `644a4121d1f78a5b9ff6a3faa19328de753b62583c5ecc41cd87444b64203ffc`).

The extracted Linux worker also recovered four old, interrupted profiles
with their original SQLite schemas. Upload-only sources repeated the
original once. An inbox configured for cleanup verified the server bytes
before it removed the local file. In bidirectional mode the asset was
already listed in its album. The worker read its original once, verified
the local bytes and adopted the existing file with the shipping Download
direction. This preserved the previously committed account time. The
corresponding download test refused the mapping after receipt of the file
and verified the same on-disk identity across two restarts. See
`checks/accepted-clock-confirmed-upgrade.json`, `checks/accepted-clock-refusal.json`
and `checks/download-clock-confirmed.json` under the new package revision.

The signed .NET 3.0.4 Linux worker also kept its previous time when SQLite
refused a new upload's mapping. It received the same asset ID on retry and
kept both mappings and its clock on the next launch. Both generations of a
separate Rust checkpoint passed the shipping mapping and clock readers.
See `checks/signed-worker-clock.json` and
`shipping-checkpoint/checkpoint-result.json`. The real-server response-loss
and missing-ID trials also passed (`checks/real-immich-accepted-upload.json`).
The shipping readers also opened three generations around the removal of
one local original and a subsequent remote date correction. Each retained
the same account clock. Immich received one recoverable trash request and
the surviving local photo kept its identity and bytes. The Linux probe used
an isolated user because the host account had exhausted its inotify quota.
See `checkpoint-dates-verified/run/result.json`. The 257-file rename and
independent-copy controls passed in `checks/large-folder-moves.json`.
Native Rust tests passed for the two changed crates, including 285 regular
tests and four private TLS cases. Clippy, rustfmt and the workspace
dependency checks passed.

In a separate GNOME handover, the signed Flatpak 3.0.4 produced the
donor profile. The import dialog identified both paths and refused the
switch while the Flatpak was installed. After its removal the first Rust
scan showed the imported photo as unchanged. The returning .NET desktop
read the Rust transfer from its restored checkpoint. See
`gnome-guided-flatpak/result.json` (SHA-256
`1c09c7c3790493879a0cbb620435d47c2ec7a9daabe6ab8737f1a1460a2d8e3f`).

Both native archives are under `artifacts/rust/prototype/d11bd8f/`.
The Linux archive is
`linux-x64/immich-folder-watch-linux-x64.tar.gz`, SHA-256
`0c641d272884256eb5f3a3b73d0d21aa741198141d53bd35774b83c5cf2ad3c5`.
The Windows archive is `windows-x64/immich-folder-watch-windows-x64.zip`,
SHA-256
`02a688475bb6d3d3e099d281194a329848d42ad167bcd54ca588def9971f8b73`.
All seven Linux and eight Windows manifest entries matched.

CodeQL analyzed the exact packaged source on Ubuntu for both target
configurations. The Windows configuration passed. The Linux job failed
on the two deferred Digest proxy findings at `digest_proxy.rs` lines 28
and 29. Both archives matched the 193 source digests and contained
40 executed queries with zero extraction errors. See
`checks/hosted-d11bd8f-verified.json` (SHA-256
`59af1103d3142d6e274e197ba30107ab88cd65f71f62c43cd38d62e546b61638`).
[Static analysis for the packaged source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47029428699).

The [next prototype revision](#individual-uploads-and-downloads-in-the-activity-log)
adds the individual transfer records previously missing from the batch log.

### Literal backslashes in Linux album directories

The Linux prototype now selects a native subfolder for each distinct
backslash or underscore spelling. For existing Rust mirrors, automatic
migration compares the mapped files with the Immich originals and checks
the memberships again before renaming. A private profile receipt bridges
the filesystem move and SQLite commit. Recovery verifies the selected
folder, files, content and account mapping before sync continues.
[Operator guide](rust/prototype.md#prototype-limitations) ·
[Native comparison and recovery trials](../tools/rust-qa/prototype/README.md#backslashes-in-linux-album-directories).

The GNOME x64 desktop from `8fb49b5` downloaded the two distinct album
originals and an unassigned photo from isolated Immich 3.4.2. Two local
additions reached their respective album IDs. After Quit and relaunch the
overview reported five unchanged files and zero failures or transfers.
The local Linux archive is
`artifacts/rust/prototype/8fb49b5/linux-x64/immich-folder-watch-linux-x64.tar.gz`,
SHA-256 `f3b8f2088e5b6b81da85fce3fa4ccd468245df4d27542b06e39bb320fcb2fd0e`.
All seven manifest entries matched the extracted files. See
`gnome-album-separators/result.json` and `checks/tested-linux-package.json`
under the same revision directory.

The Windows x64 ZIP from the same commit is
`artifacts/rust/prototype/8fb49b5/windows-x64/immich-folder-watch-windows-x64.zip`,
SHA-256 `661688650e68b26be2d30aebe3ce58711df73f438f2b723ba2e2492c0a3dff02`.
On the local Server 2025 x64 desktop a fresh Rust profile downloaded the photo
from `Family\2026` into `Family_2026`. The current editor reopened it without
creating an album. The previous Rust worker created an empty second album
from that NTFS directory name. A different photo added to the second album
then exposed the collision. The current editor preserved the first NTFS file
and its SQLite row while two independent originals arrived. After the second
album was renamed in Immich, the missing original arrived and the last
restart reported four unchanged files and zero failures. Across eight desktop
starts the only successful server mutation by either desktop was the old
worker creating the empty album. The single-file move and 257-photo rename
controls also passed. See the [native procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#a-backslash-and-an-underscore-in-windows-album-titles)
and `album-separators-03/verified.json` under
`artifacts/rust/local-windows-server-2025-x64/20261203/`
(SHA-256 `8c0ed3ba242512162f8b4f714a206cba61c196d42c9ac4d99682715f1f3dec23`).

The released .NET 3.0.4 Linux worker created a donor with two original
`photo.jpg` files. Rust imported the original rows and clock, downloaded
a new original into each album and uploaded a different local file from
each directory. A stopped copy of those six mappings opened in the signed
shipping worker. It fetched one more new original per album. All eight
rows and the account clock survived a fresh .NET process with no repeated
transfer. The donor retained its original settings, database family and
file identities. See `checks/signed-album-separator-return.json`.

The same package also passed the ordinary guided switch from a privately
installed, signed 3.0.4 Flatpak. The GNOME editor refused the switch
while the Flatpak remained installed. After its removal, the editor opened
the confirmed import and uploaded the second photo. Restart retained the
selected profile, and the reinstalled Flatpak opened the post-transfer
checkpoint. The peer received one upload for each of the two photos.
See `gnome-guided-flatpak/result.json`.

On a fresh Windows overlay, closing the guided import before consent made
no changes. The confirmed switch reopened the transfer time, photo and
mapping written by the installed WPF 3.0.4 application. The Rust desktop
uploaded one new photo. The next launch reported two unchanged files and
zero failures. The original WPF profile and NTFS photo identity survived.
Both local Windows trials used 2048 MiB and shut down normally. See
`guided-import-8fb49b5-01/verified.json` under the same Windows evidence
directory (SHA-256 `5712a53ff7c5e54dc2f4e8206caa6be12f6e294ec19d9dfe833395736a7604d8`).

The older Rust package populated the test mirror used for the in-place
upgrade. The new worker moved its verified directory and retained the
directory ID, file IDs, mapping row IDs and transfer times. Independent
edits, an occupied destination and an aliased source preserved the originals.
With SQLite busy, the old paths remained in place and the next start retried.
Recovery recognized the wrong bytes at the right size and timestamp, as
well as the original after a permissions change. Receipt replay covered a
completed database commit and a modeled intermediate filesystem rename.
The latter reported the exact private staging path. These two scenarios
were exercised without cutting power to a machine.

All nine Linux worker suites passed, including the 257-photo rename
controls, existing album ownership and reserved names. The manifest,
per-suite digests and corrected Python invocations are retained in
`checks/verified-packaged-album-suite.json`. The ordinary library mirror
and GNOME startup settings also passed on this package. See
`gnome-library-mirror/result.json` and `gnome-startup-settings/result.json`.

On GNOME against isolated Immich 3.4.2, the `c432f31` package treated
`Family\2026` and `Family_2026` as one conflicting directory. It
downloaded only the unassigned photo. Restart reported one unchanged file
and one failure. See `gnome-album-separators-control/result.json` under
`artifacts/rust/prototype/c432f31/`.

The signed .NET 3.0.4 worker downloaded a different `photo.jpg` into each
of these two directories. An actual Rust profile import retained both
SQLite rows, source files and the account clock. Four scans with the old
Rust package kept refusing the directory conflict, including after a new
original was added to each album. See
`checks/signed-album-separator-control.json` in the same revision directory.

The CodeQL scans checked all 193 Rust sources against the tested commit.
Linux had 178 active files and Windows had 177. Each scan executed 40
queries with zero extraction errors. Windows reported zero findings.
The Linux check failed on the two previously recorded HTTP Digest proxy
findings in `digest_proxy.rs` at lines 28 and 29. The local comparison of
both original SARIF archives is `checks/hosted-8fb49b5-verified.json`
under the `8fb49b5` directory (SHA-256
`aa4d9e8d050d7135d12c289d7a42d88f5651fd35c4083dea11134e12bdf29a82`).
[CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47024813661).

The [next recovery trial](#transfer-history-after-an-acknowledged-upload)
exercised the old clock-only state and its replacement on the x64 prototype.

### Reserved album titles in the library mirror

The `c432f31` GNOME editor opened an unnamed bidirectional source against
isolated Immich 3.4.2. It downloaded the original in `Family` and the
unassigned photo, named the skipped album and displayed how to resume its
sync. Renaming that album in Immich delivered the third original to the
same watcher. The second launch kept all three file identities, mapping rows
and transfer time. The server observed exactly three original downloads
across both sessions. See `gnome-reserved-album/result.json` under
`artifacts/rust/prototype/c432f31/`.

The Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz` in
that directory has SHA-256
`a1777d2137c83cc97142dd51220ead89430f75af96d8cb6ef3cf2f2e0623aeab`.
All seven files in its manifest verified after extraction. The ordinary
worker also passed its existing upload, download, album ownership, rename
and timestamp repair tests. See `checks/sync-flow.json`.

The ordinary GNOME library mirror downloaded two originals and uploaded
two new photos, one in an album and one at the library root in each
direction. Restart repeated zero transfers. See
`gnome-library-mirror/result.json`. The host account had exhausted its
inotify quota. The packaged worker passed its periodic fallback there and
its native recursive filesystem tests under a separate UID. See
`checks/native-watch-host-fallback.json` and
`checks/native-watch-isolated-uid.json`.

The archive passed all nine Linux worker suites, including seven album
conflict cases, three filename trials and twelve deletion cases using
independent upload inboxes. During a cold restart, a new album claiming a
previous title could neither use its files nor receive its pending upload.
In the live post-creation relist, the eventual upload went to the original
album ID. Both independent remote renames finished after the occupied
destination was freed. A parked directory, an independently created
replacement and a pair of crossed album names preserved the original
file identities. Removing the replacement of a newly owned folder left
its Immich album and membership intact. See
`checks/reserved-album-watch.json` and `checks/verified-album-suite.json`.
The separate real Immich trial with two matching album titles also passed
(`checks/duplicate-album-titles-immich.json`).

The Windows archive in `windows-x64/immich-folder-watch-windows-x64.zip`
has SHA-256 `ae2f50d44fb4f357094c5113a620b25af6d22b43c9c442663d8f6b6f2e80fbed`.
Two builds produced identical archives and all eight manifest entries verified.

On the local Windows Server 2025 x64 desktop, the first launch retrieved
the unassigned original and the healthy album member. After correcting
the held title in Immich, the second launch downloaded the third original.
The third launch reused the NTFS file IDs, SQLite rows, account clock and
remote memberships. The observer checked the download count on the transfer
scan and the pending count after the other two files completed their
readiness checks. [Windows procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#downloads-alongside-a-reserved-album-title-on-windows).

The same Windows worker passed the reserved-title trials, the existing
album conflict and three remote filename cases on NTFS. The pending
upload went only to its original album ID, both eligible renames
completed, and removing the independent replacement preserved the
original remote album and its member. The guest returned passing results
in `reserved-album-fixed-03/passed-guest.json` before an ACPI timeout.
The full rerun passed and the 2,048 MiB guest shut down normally. Its
original backing disks remained intact. The final report under
`artifacts/rust/local-windows-server-2025-x64/20261203/reserved-album-fixed-04/verified.json`
has SHA-256 `6e47a17208edf504d43d8e54137ce5a1713a8765b5c3c348445c80bb110cb078`.
Independent review of the final code and packaged Linux evidence closed
the reported directory and album ownership findings for these scenarios.

The [CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47015905068)
completed both analyses. Windows returned zero findings. The Linux job
failed on the two previously deferred HTTP Digest proxy findings at lines
28 and 29 of `digest_proxy.rs`. Both reports matched all 191 tracked source
hashes against this commit, with zero extraction errors and the same
coverage as `32bf9ce`. See `checks/hosted-c432f31-verified.json`.

The `32bf9ce` GNOME editor opened a fresh bidirectional source against
isolated Immich 3.4.2. One album was named `.ifw-internal-test`. The first
scan showed one failure, downloaded zero photos and committed zero rows.
Renaming the album to `Recovered` allowed the same watcher to download
all three originals. Restart kept their identities and mappings.
See `artifacts/rust/prototype/32bf9ce/gnome-reserved-album-control/result.json`.
The ordinary Linux worker also stopped independent downloads when a
previously mapped album acquired a reserved title. See
`checks/reserved-album-watch-control.json` in the same revision directory.

On an empty grouped mirror the signed Linux .NET 3.0.4 worker skipped a
reserved title and reserved components after either slash. It downloaded
the unassigned original and all three healthy album originals. It preserved
the literal backslash in `Family\2026`, kept `Family_2026` separate and
used `Trips_2026` for `Trips/2026`. The private peer observed four original
requests and zero mutations. See `checks/signed-reserved-albums.json`.
The `c432f31` Rust package still flattened ordinary backslashes in album
directory names. The [Linux album directory comparison](#literal-backslashes-in-linux-album-directories)
records the subsequent work on Rust and .NET profile handover.

The local Windows Server 2025 x64 desktop reproduced the first-scan
failure with the same three-photo inventory. Correcting the title and
restarting the editor left three mapped originals on NTFS. See
`artifacts/rust/local-windows-server-2025-x64/20261203/reserved-album-control-02/verified.json`.

On the intermediate `104e1c5` Linux package, a reserved title returned
only by the inventory after an unrelated album creation allowed a pending
local photo to be sent to the wrong album ID. The private peer recorded
the membership request and refused it. In a separate run, one of two
remote renames remained blocked after its destination became available.
Both observations are recorded in
`artifacts/rust/prototype/104e1c5/checks/reserved-refresh-control.json`.

### Optional and required permissions in the connection editor

The `32bf9ce` editor shows the Immich operation, the cause, and what the
result means for the current folders. Unexpected HTTP responses also show
the status code. An upload folder without an album can be saved with a
warning when Immich refuses
`album.update`. For a named bidirectional folder the same refusal blocks
the change. An inconclusive response for a required operation is also
identified. Save and apply returns the result of its own check. The
diagnostic text comes from the application and excludes server-supplied
response text. [Operator guide](rust/prototype.md).

On GNOME Shell 51.1 (Wayland), the extracted editor showed both outcomes
in English and German. The optional case transferred one original and
reopened its mapping after restart. The refusal kept the saved YAML and
watcher process. A separate trial changed eight draft settings while
observing the permission report and the original watcher. The older
`c0ad020` desktop reproduced the missing explanation. See the
[GNOME procedure](../tools/rust-qa/prototype/README.md#optional-and-required-immich-permissions-on-gnome)
and `gnome-permission-scope-exact/result.json` and
`gnome-permission-draft-final/result.json` under
`artifacts/rust/prototype/32bf9ce/`.

The full GNOME desktop trial accepted the precheck and rejected the same
synthetic key at final Apply. The editor showed the final refusal, resumed
monitoring with the previous settings and uploaded a newly added photo
from the original folder. Bidirectional transfer and foreground restart
also passed. In a separate first launch, the GNOME file chooser selected a
test folder and the desktop uploaded a 378-byte PNG to isolated Immich
3.4.2. The second launch kept a single original with the expected bytes.
See `gnome-live-apply/result.json` and `gnome-real-server/result.json`.

The local Windows Server 2025 x64 guest opened three native editor
processes from the same package. The private peer returned ten HTTP 403
responses for the album update probe. The user could save the upload-only
edit with a warning and reopen it in a new process. A named bidirectional
edit displayed the missing required permission and kept the saved revision
and original watcher. A delayed result after a mode change stayed out of
the new draft. This test transferred zero originals. The 2,048 MiB guest
shut down cleanly. [Windows procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#optional-and-required-album-permissions-on-windows).
The reports are `permissions-control-02/verified.json` and
`permissions-fixed-02/verified.json` under
`artifacts/rust/local-windows-server-2025-x64/20261203/`.

The ordinary Windows desktop also uploaded a 378-byte PNG to the
`Windows Camera` album on isolated Immich 3.4.2. The second launch
kept the same server original, album membership, NTFS identity, SQLite
mapping and transfer clock. Immich received a single upload. See
`real-immich-32bf9ce/verified.json` under the same Windows test directory.

The packaged Linux worker replayed all 704 HTTP cases from the signed
.NET 3.0.4 permission fixture. All 8,628 requests, 7,040 permission rows
and decisions matched (224 passed, 264 warnings and 216 failed). The
remaining 40 reference cases inject an in-process transport exception.
Four native private-TLS tests also passed. On isolated Immich 3.4.2 all
ten checks passed, the delivered bytes matched, restart produced no
duplicate, and the original was recoverable from trash. The 17 worker
tests, three profile integration tests, 20 desktop tests, formatting,
Clippy and workspace dependency checks passed. See
`checks/signed-permission-replay-final.json`, `checks/permission-diagnostics.json`,
`checks/tls-run/result.json`, `checks/tls-untrusted/result.json`, `checks/real-immich.json` and
`checks/native-checks.json` in the revision directory.

The Linux archive is `linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `8dec31918bcff3e0dc2632446353b6095d3905938ca696f4c41ddd7e3364cd63`).
All seven packaged files verified after extraction.
The portable Windows ZIP is `windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `98a0c89eaf78b68d787327b95fe62160e482aab3386ca2864d26c37ffc0bb451`).
Two builds produced identical archives and all eight manifest entries verified.

The [CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47008655307)
completed both analyses. Windows passed with zero findings. The Linux job
failed on the two previously deferred HTTP Digest proxy findings at lines
28 and 29 of `digest_proxy.rs`. Both reports matched all 191 source file
digests in Git and had zero extraction errors.
See `checks/hosted-32bf9ce-verified.json`.

The [reserved-title control](#reserved-album-titles-in-the-library-mirror)
was reproducible with the packaged Linux worker. Adding one album named `.ifw-internal-test` to an unnamed
bidirectional source stopped downloads from a healthy album and the
library root. Changing that single title allowed all three queued originals
to download. The existing mapping survived and the peer received zero
mutations. See `checks/reserved-album-control.json`.

### Show the saved API key after reopening or importing a profile

The `c0ad020` desktop can reveal the saved API key in Connection after
the user selects **Show API key**. A separate **Copy saved API key** button
copies it to the clipboard. The editable field keeps any unsaved replacement
separate. If another process changed the saved settings, the editor asks
the user to reload before it can show the new value.
[Operator guide](rust/prototype.md).

The Linux x64 package is
`artifacts/rust/prototype/c0ad020/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `f323ebd6e0677a4a4b90138ce21a12652f4c27611c028fbceed0417ab7fb23b6`).
All seven files in the manifest verified after extraction. The 17 worker
unit tests, three profile integration tests, 18 desktop tests, both format
and Clippy checks, and the workspace dependency check passed. The desktop
test for dismissing two pending key reads verified that both child processes
were reaped before shutdown. The worker integration test checked the
displayed revision, physical profile identity and omission of the key from
ordinary responses. See `checks/native-checks.json` and
`checks/workspace-boundaries.json` in the same revision directory. The
52 persistence and 44 application library tests also passed
(`checks/persistence-and-app-tests.log`).

The extracted Linux worker checked all ten permissions against an isolated
Immich 3.4.2 server. The downloaded original matched the uploaded bytes,
restart produced no duplicate, and the original remained recoverable after
the trash trial. The local worker also refused a stale save and retained the
previous YAML after a rejected Apply. See `checks/real-immich.json` and
`checks/cli-worker-flow.json`.

On GNOME Shell 51.1 (Wayland), a fresh profile and a profile imported from the
signed .NET 3.0.4 Flatpak both reopened with the key masked. The observer
revealed the expected value, copied it, pasted it into the masked input and
discarded the edit. Switching pages, closing to the tray or focusing a
second application hid the value again. An external edit was detected both
while monitoring and while paused. **Keep editing** preserved the original
watcher and draft. An explicit stop and reload left monitoring paused.
The Flatpak donor, all three imported mappings and their account clocks
survived. The test values stayed out of ordinary status and logs. See the
[GNOME procedure](../tools/rust-qa/prototype/README.md#show-the-saved-api-key-on-gnome)
and `gnome-saved-key-02/result.json`, `gnome-saved-key-import/result.json`
and `gnome-permission-draft/result.json` in the revision directory.

On the local Windows Server 2025 x64 desktop, showing the saved value kept
the clipboard intact until the explicit copy. Navigation and closing the
window hid it again. The native observer discarded an unsaved replacement,
saved another replacement and reopened the editor. An external rotation
required an explicit reload before the new key could be shown. The isolated
Immich endpoint received zero requests during this test. The 2048 MiB guest
shut down normally. See the [Windows procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#show-the-saved-api-key-on-windows)
and `artifacts/rust/local-windows-server-2025-x64/20261203/key-display-fixed-01/verified.json`.
The portable ZIP at `artifacts/rust/prototype/c0ad020/windows-x64/immich-folder-watch-windows-x64.zip`
has SHA-256 `f1a92454c8fc55e2d6b03414e054862e749034c2de43b5639ca4303661f591ff`.
Building the ZIP twice produced identical bytes. All eight manifest entries verified.

A separate Windows trial imported the retired profile used by the signed
WPF 3.0.4 application. Two normal launches reopened it in German. Both
showed the imported synthetic key only on request and copied the expected
value. The original NTFS file and its identity, the donor YAML and database,
the imported mapping, account clock and the import receipt survived. Neither
launch uploaded the original again. The test guest shut down normally at
2048 MiB. The native reports are `key-display-import-03/verified.json`
and `stopped.json` in the same Windows test directory.

The [CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47004039178)
completed both analyses. The Windows configuration passed with zero
findings. The Linux configuration failed on the two previously deferred
HTTP Digest proxy findings at lines 28 and 29 of `digest_proxy.rs`. Both
reports matched the 191 source digests in Git and showed zero extraction
errors. See `checks/hosted-c0ad020-verified.json`.

The control for the [permission explanation](#optional-and-required-permissions-in-the-connection-editor)
reproduced the missing cause in Connection. The same HTTP 403 for `album.update` allowed an upload-only
folder without an album and blocked a named bidirectional album. In both
cases the packaged Linux worker reported nine passed permissions and one
failed permission, but provided no explanation for the row. The .NET
[connection view model](../src/ImmichFolderWatch.App.Shared/ViewModels/MainWindowViewModel.cs)
also distinguishes an optional failure in its visible warning. The
Linux control is `checks/optional-permission-control.json`.

### Manual scan after a change to the saved settings

On GNOME Shell 51.1 with the `21ace17` package, the paused editor showed
folder A and server A after a second worker saved folder B and server B.
**Scan once** uploaded `only-in-second.jpg` to server B while the editor
still displayed A. The original account's mapping and transfer clock
survived. The control report is
`artifacts/rust/prototype/21ace17/gnome-scan-revision-final/result.json`.

The `8ebadc8` editor passes the displayed settings revision to the worker.
The worker checks the loaded YAML before starting sync. A revision-bound
scan also requires the selected profile to exist. An ordinary terminal
`scan` still uses the current saved configuration.
[Operator guide](rust/prototype.md).

With the new package on GNOME, the refused scan opened zero TCP connections
to either test server. The original account's mapping, its transfer clock
and all seven backup files matched the snapshot before the click. Explicit
reload showed folder B and server B with monitoring still paused. A second **Scan once** uploaded
only the photo from B. Quit and a new process preserved both mappings and
transfer clocks. A separate GNOME first launch against Immich 3.4.2 left one
378-byte original with the same asset ID and bytes after restart.
[Native desktop procedure](../tools/rust-qa/prototype/README.md#manual-scan-with-externally-saved-settings).
The receipts under `artifacts/rust/prototype/8ebadc8/` are
`gnome-scan-revision/result.json` and `gnome-real-server/result.json`.
The portable Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz`
has SHA-256 `c18e6b7d5b9ee3e8e59b1988272fd1523b13a8c6e15fd5f720f9c44894208779`.

The Linux import of a synthetic profile from the signed 3.0.4 .NET worker
passed two revision-bound scans. Both reported two unchanged photos and zero
transfers. The donor's YAML and database, both original file identities,
the mapping rows and the account clock were preserved. The packaged terminal
worker also passed its plain scan and stale checkpoint trials. The 17 worker
unit tests, two profile integration tests, 17 desktop tests and both format
and Clippy checks passed. See `checks/scan-import-signed.json`,
`checks/settings-revision.json`, `checks/cli-worker-flow.json` and
`checks/native-checks.json` in the same directory.

On the local Windows Server 2025 x64 VM, the `21ace17` control uploaded
the second folder's photo to Immich 3.4.2 while the editor showed the first
folder. With `8ebadc8`, the refusal and the explicit reload took place in
the same window. Immich received zero requests through those two actions.
The next manual scan uploaded only `external-original.png`; its bytes
matched the NTFS source and the SQLite row contained its Immich ID.
After a normal Quit, a new editor showed one unchanged file. Both NTFS file
identities and contents, the mapping and transfer clock matched. The
2048 MiB guest shut down normally. The two
[Windows trials](../tools/rust-qa/prototype/shipping-handover/windows/README.md#manual-scan-after-an-external-folder-change)
are recorded in `scan-revision-control-02/verified.json` and
`scan-revision-fixed-01/verified.json` under
`artifacts/rust/local-windows-server-2025-x64/20261203/`.
The Windows ZIP at `artifacts/rust/prototype/8ebadc8/windows-x64/immich-folder-watch-windows-x64.zip`
has SHA-256 `139cf2d60ef451963fadb7b971af7e031b60c5bfad3896832926defa13c2158e`.

The [CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46998454627)
completed both analyses. The Windows configuration passed with zero findings.
The Linux job failed on the two previously deferred HTTP Digest proxy findings
in `digest_proxy.rs` at lines 28 and 29. Both reports matched the 191 source
digests from `8ebadc8` and contained zero analysis errors.
See `checks/hosted-8ebadc8-verified.json` in the package directory.

On the `8ebadc8` GNOME desktop, the API key visibility control
revealed a newly typed replacement and hid it again. With a saved key and
an empty replacement field it did not reveal the stored value. The
3.0.4 [shared view model](../src/ImmichFolderWatch.App.Shared/ViewModels/MainWindowViewModel.cs)
loads the saved key for both .NET frontends. A separate native X11 trial of
the signed Linux Flatpak reopened a synthetic profile. The private clipboard
matched the saved value only while the eye control was active. The
comparison outcomes are in `gnome-key-display/result.json` for the
GNOME Rust editor and `gnome-key-display/reference-05/result.json` for the
signed desktop under `artifacts/rust/prototype/8ebadc8/`.

### Syncing original filenames on Windows and Linux

The `21ace17` worker preserves a Linux filename such as
`Roll One\Slide Two.jpg` as one file. On Windows the editor reports a name
that cannot be represented on NTFS and the worker continues downloading
other photos. It checks the complete original name even when an older
Immich response supplies only its POSIX server path. A skipped name keeps
its asset ID in the inventory and counts toward its limits. Changes that
depend on a complete view of a mirror wait.
[Operator guide](rust/prototype.md#prototype-limitations) ·
[Cross-platform worker trials](../tools/rust-qa/prototype/README.md#a-reserved-original-filename-in-a-library-mirror).

On the signed 3.0.4 Linux worker, the backslash original and a regular
sibling both downloaded with their exact bytes and separate asset IDs.
The Rust worker imported the synthetic .NET profile. Its first scan and a
new process both reported two unchanged files and zero transfers. Both
file identities, the transfer clock and the donor's YAML and database
hashes survived. The receipt is
`artifacts/rust/prototype/21ace17/checks/filename-import-reference.json`.

The prior Linux package `18f3d65` stalled an entire library with a reserved
internal filename. The intermediate `f073d00` package downloaded its healthy
siblings. In a separate trial, a 300-byte filename was listed before its
album directory existed. That worker processed a previously mapped local
photo whose peer was in the remote trash before determining the inventory
was incomplete. The `21ace17` package kept the local photo and its mapping
through restart, downloaded both healthy photos and made zero trash or asset
detail requests while the new name was unusable. When the fixture supplied
a usable name, only the previously skipped original was downloaded.
`checks/new-album-long-filename.json` and `checks/reserved-filename.json` in
the new package directory record both cases through recovery.

On GNOME Shell with Immich 3.4.2, the named mirror received an independent
server photo with a literal backslash and a regular sibling. After Quit and
relaunch all five asset IDs, file contents and mappings survived. The editor
reported five unchanged photos and zero failures. A separate library mirror
placed two photos in an album and two in the unassigned library. Both
sessions completed without a repeat transfer. The reports under
`artifacts/rust/prototype/21ace17/` are `gnome-linux-backslash/result.json`
(`abb74aa7d9a3ffd0ae5df3510d85338351ebd69a123984dd9d27e5bc91323622`)
and `gnome-library-mirror/result.json`
(`36e50b3541ca7875883f166bea56dc3e969fbecddce9fa7afb30f4bbd2535efb`).
The earlier `18f3d65` editor left both new originals on the server while
the backslash name remained in the album.
[GNOME reproduction](../tools/rust-qa/prototype/README.md#named-bidirectional-album-on-gnome).

The Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz` under the
same directory has SHA-256
`d2c39f36a777ffba5e2afd3541499803d2270f23f4252bc81b9bf6fafd77ab20`.
All seven files in its manifest verified after extraction. The packaged
worker passed the earlier ordering, one-file retry and filename collision
trials. The host checks passed 411 distinct workspace tests including the
four cases with private TLS peers, and 17 desktop tests. All 29 filesystem
tests also passed under an isolated user ID. Both Clippy runs, both format
checks and the dependency boundary check passed. The test log digests are
in `checks/linux-workspace-verified.json`.

On the local Windows Server 2025 x64 desktop, Immich 3.4.2 supplied
`Roll One\Slide Two.png` and a regular sibling in the same album. The old
`18f3d65` editor downloaded the first photo as `Slide Two.png`. On a fresh
`21ace17` profile the editor named the skipped original in both sessions.
The server saw exactly one download of the sibling and none of the skipped
photo. The next editor and worker queried the album again with no original
requests. All three server originals retained their bytes and membership.
NTFS also passed the reserved-name, new-folder length limit and POSIX
`originalPath` worker trials. Both incomplete inventories preserved the
existing local file and its mapping through restart. The 2048 MiB guest
shut down cleanly. The receipt is
`artifacts/rust/local-windows-server-2025-x64/20261203/remote-name-fixed-02/verified.json`
(`8f02bc28e547502fdaee15984abca3eb1905ff3ea03cd8fe229e0d21344a8ad3`).
The Windows ZIP at `artifacts/rust/prototype/21ace17/windows-x64/immich-folder-watch-windows-x64.zip`
has SHA-256 `72c500c1a195ea83c1043567c857654dfc10a8fddde0a18e65abadac8f5dc964`.
[Windows reproduction](../tools/rust-qa/prototype/shipping-handover/windows/README.md#receive-a-photo-alongside-a-linux-only-filename-on-windows).

On a second disposable Windows profile, the old package first downloaded
the Linux original under its shortened name. Only the two executables were
then replaced. Both subsequent `21ace17` launches preserved the existing
`Slide Two.png` file and its original asset ID. All three NTFS identities,
file contents, mapped rows, saved configuration and account clock matched
the old session. The new processes queried the server again and sent or
retrieved no originals. The receipt is `remote-name-upgrade-02/verified.json`
under the same guest evidence directory
(`cf1ae7043f39b953a8495074f5c55add8ca672ac92d657e367bb082c2b831c3f`).

The [CodeQL run for the tested revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46993695196)
analyzed both target configurations with 40 queries and 20 security rules.
The Windows job passed with zero findings. The Linux job failed on the two
previously deferred HTTP Digest proxy findings at lines 28 and 29 of
`digest_proxy.rs`. Both analyses reported zero analysis errors. All 191
source digests in each result matched Git revision `21ace17`. The receipt is
`artifacts/rust/prototype/21ace17/checks/hosted-21ace17-verified.json`.

### Bidirectional sync of album folders and unassigned photos

With the album field empty, the `18f3d65` desktop mirrors unassigned photos
in the selected directory and album members in a subdirectory named for the
album. On GNOME Shell with an isolated Immich 3.4.2 server, an independent
client published one remote original in each location. The watcher downloaded
both and uploaded two different local PNGs, one from each directory. The API
returned four originals with the expected bytes, two in the album and two
unassigned. After Quit and relaunch the same four local files, SQLite mappings,
asset IDs and account clock survived. The desktop reported four unchanged files
and zero failures, and the server observed no repeated original transfers.
Requests were counted through the exit of each desktop process. The receipt is
`artifacts/rust/prototype/18f3d65/gnome-library-mirror-closed-session/result.json`
(`bad1e74f6d2c588e88c7e602ea31646780eb8102f7268a95b97feed2dfc511a0`).
The [GNOME library trial](../tools/rust-qa/prototype/README.md#unnamed-library-mirror-on-gnome)
and the [named-album control](../tools/rust-qa/prototype/README.md#named-bidirectional-album-on-gnome)
used separate instances of the same Immich version.

The local Windows Server 2025 x64 desktop passed the same library trial
with its own isolated Immich 3.4.2 instance. Two GETs returned the original
bytes and two uploads created assets. Independent API reads placed only
the two album photos in `Window Archive` and only the other two in the
unassigned library. A new editor and worker reopened the same profile.
All four NTFS file identities, SQLite rows, asset IDs, config digest and
transfer time matched. The next inventory reported four unchanged files and
made no further original requests. The 2048 MiB VM shut down cleanly.
The [Windows library trial](../tools/rust-qa/prototype/shipping-handover/windows/README.md#sync-unassigned-and-album-originals-on-the-windows-desktop)
produced `artifacts/rust/local-windows-server-2025-x64/20261202/real-immich-library-18f3d65/verified.json`
(`e54a528aa687581beb93ab28d9cbcb247aab22bdb66c37597d7dfbef2de663f0`).

A remote filename containing a literal backslash held up other downloads
from the same source on Linux at this revision.
[Subsequent filename handling](#syncing-original-filenames-on-windows-and-linux).

### Bidirectional album downloads when an original is unavailable

The `18f3d65` desktop shows which files a bidirectional source will sync.
A named album takes files from the selected folder itself. Leaving the
album empty maps Immich albums to subfolders and unassigned media to the
selected folder. The editor retains the user's recursion preference when
switching back to upload mode. The `81f5b6b` control on both x64 desktops
previously showed an enabled subfolder checkbox for a named album, even
though a nested PNG stayed local. On Linux, **Excluded folders** also
remains editable for a flat source. The .NET-compatible filter treats a
literal backslash within a Linux filename as a directory separator.
[Operator instructions](rust/prototype.md) ·
[GNOME trial](../tools/rust-qa/prototype/README.md#named-bidirectional-album-on-gnome) ·
[Windows trial](../tools/rust-qa/prototype/shipping-handover/windows/README.md#receive-a-newly-published-album-original-on-the-windows-desktop).

On GNOME Shell 51.1 Wayland, an independent client placed an original in
a new album on an isolated Immich 3.4.2 server. The packaged editor
downloaded it and uploaded a second PNG from the root. A third, nested PNG
stayed local. After Quit and relaunch, both local file identities, SQLite
rows, asset IDs, album membership and the account clock matched. No original
was transferred again. Both scope messages appeared. In the reopened flat
mirror the user could edit the exclusion that kept `private-folder\inside.png`
out of Immich. Clearing that rule admitted the exact original on upload.
The next inventory refused its backslash as unsafe for a download. With the
watcher stopped, the test removed that asset's album membership, kept its
original on the server and restored the local exclusion. The restarted
watcher downloaded another regular photo from the same album and preserved
the first two mappings and files. The native receipt is
`artifacts/rust/prototype/18f3d65/gnome-named-mirror-linux-exclusion/result.json`
(`c2ffd7e14f6a82aadaf4f1a43cec494674281e68be3ac8621bc72e37cbdb20bb`).
The separate `gnome-startup-settings/result.json` records the folder settings
after restart and one release check per primary desktop launch.

On the local Windows Server 2025 x64 guest the packaged desktop opened the
same named album across four launches. A photo published by a separate
client arrived on NTFS. A new root PNG then appeared in the album and a
nested PNG stayed local. On the fourth launch the editor reported three
unchanged files, zero transfers and zero failures. The three asset IDs,
original bytes, NTFS identities and account clock survived. The editor
displayed both layout descriptions when the album field changed. The 2048 MiB
guest shut down cleanly. The receipt is
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich-mirror-18f3d65-03/verified.json`
(`d676596295ac42869ec5858aee1b9437c3b090ca881b116cf2da6950d2f3d457`).

The `81f5b6b` watcher repeatedly fetched the same missing original when
the batch size was one. Five consecutive HTTP 404 responses prevented
other available photos in a second album from reaching disk. The revised
watcher preserves the selected date order for fresh photos and rotates
retries for unavailable originals behind them. In the packaged Linux
test two originals initially returned HTTP 404. Three newly offered photos
downloaded in date order, followed by the restored original. Each scan
requested at most one original. The fourth successful transfer produced
the fourth SQLite mapping. The permanently unavailable photo had no file
or mapping. The signed 3.0.4 .NET worker also downloaded the three
available originals after a 404. It retrieved the restored fourth original,
recorded its mapping and stopped normally. The signed comparison with
the final package is in
`artifacts/rust/prototype/18f3d65/checks/shipping-download-retry.json`.
[One-file batch trial](../tools/rust-qa/prototype/README.md#unavailable-originals-in-a-one-file-download-batch).

On the local Windows Server 2025 x64 guest the final packaged worker made
the same seven attempts as on Linux. Each successful original had a matching
NTFS file and SQLite row. Both date orders, the twelve filename collision
cases including case folding, album membership changes and overlapping
sources also passed. The previous Windows worker fetched only the first
missing photo during the first five attempts. The guest reports are under
`artifacts/rust/local-windows-server-2025-x64/20261202/download-retry/` in
`before/guest.json` and `corrected/candidate-18f3d65/guest.json`. The latter
has SHA-256 `7b5a9e6b8b473ab8d102d0ee120fb8f76c8c232d61c7d8e7e2c4fe0a2382767d`.
The top-level `download-retry/verified.json` binds both trial DVDs and workers to their
portable packages and records shutdown of the 2048 MiB guest.

The packaged Linux worker also passed both transfer orders, concurrent
local edits, overlapping sources and the competing-filename trials. Its
desktop passed 17 unit tests and Clippy. The unchanged worker and library
sources passed 406 distinct workspace tests across the ordinary run, an
isolated user for four filesystem tests affected by the host inotify quota,
and the private TLS peers. Both format checks, workspace Clippy and the
dependency boundary check passed. The compiler inputs and test log digests
are recorded in `artifacts/rust/prototype/18f3d65/checks/linux-verified.json`.
The Linux archive is `linux-x64/immich-folder-watch-linux-x64.tar.gz` under
`artifacts/rust/prototype/18f3d65/`. Its SHA-256 is
`a541401e9b8b73be9634592c07613fbcea1ae85819b76c9867417938967b083a`.
The Windows archive is `windows-x64/immich-folder-watch-windows-x64.zip` in
the same directory. Its SHA-256 is
`d88d0d71e0d773f78b0a0dcad4f823da0669075a69693d883b39228330bea1b7`.
Both packages contain the guide at `d65a3a2`, which documents the Linux
filename limitation.

Two later assemblies from the same Windows compiler archives, notices and
guide produced identical ZIPs with different staging times, timezones and
umasks. SHA-256 for both was
`17f037686fc72f1f2fddd4b720330f517e0c82c52b9b65e7bcc69bebebe06bcb`.
All nine members, including the checksum file, match the portable ZIP tested
on the VM. The archived comparison is `checks/windows-repack.json` under the
same prototype directory. [Windows packaging procedure](../tools/rust-qa/prototype/README.md).
Reassembling the Linux package from its retained executables and compiler
receipt also reproduced the original tarball byte for byte.

The full Rust CodeQL run at the binary revision verified all 191 tracked
Rust source files and ran 40 queries per target configuration. Windows had
zero findings. Linux reported only the two previously deferred HTTP Digest
proxy findings in `digest_proxy.rs`. Its acceptance check remains open.
The source and archive verification is in
`artifacts/rust/prototype/18f3d65/checks/hosted-18f3d65-verified.json`.
[CodeQL run on the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46949350983).

### Destination albums for newly added upload folders

The `81f5b6b` desktop fills the album field with the name of the first
local folder selected for a new upload source. Choosing another path keeps
that album. Users can supply a different name or clear the field for a
library-only upload. Switching to bidirectional sync clears an untouched
suggestion. Both x64 desktops previously left the album field empty at
`cbf4e11`. All 19 tagged 3.0.4 folder model tests passed against the
two retained assemblies from the signed Flatpak.
[Operator instructions](rust/prototype.md) ·
[Native reproduction](../tools/rust-qa/prototype/README.md#album-names-when-adding-a-folder).

On GNOME Shell, choosing two different paths kept the first folder's
suggested name. A disposable Immich 3.4.2 instance received three distinct
PNGs. One belonged to the suggested album, one to a custom album and the
explicitly cleared source uploaded to the library alone. After Quit and
relaunch, the desktop reported three unchanged files. The server returned
the original bytes, the same asset IDs and the same album memberships.
The SQLite mappings and last successful sync time also survived restart.
The same package passed the GNOME settings, file filter and subfolder
trials. Changing a blank album to a named album cleared the previous
permission result. Renaming that album preserved the verified permissions
without another HTTP request. The observations are in
`gnome-folder-permissions/result.json`.

On the local Windows Server 2025 x64 VM a loopback peer recorded one
album assignment each for the suggested `Travel Camera` and the custom
`Family archive`. An explicit blank and a switch to bidirectional sync
followed by a return to upload mode both kept the original in the library
alone. Each of the four cases reopened the editor after transfer, reported
one unchanged file and zero uploads, and retained its SQLite rows, account
clock and NTFS original. The native report is
`artifacts/rust/local-windows-server-2025-x64/20261202/source-album/product/guest.json`
(`561c7dfe10f409f09162d37f5f0fe4a60c6db74f7731a106f2ef742a677f18b0`).

A second Windows trial connected the ordinary editor to a fresh Immich
3.4.2 instance through the offline guest's serial port. Immich created
`Windows Camera`, accepted one 378-byte PNG and added that asset to the
album. After Quit and relaunch the desktop reported one unchanged file
and zero uploads. An independent API client retrieved the same original,
asset ID and complete album membership after each launch. The Windows
file identity and transfer time matched both times. The 2048 MiB guest
shut down cleanly. The report is
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich/verified.json`
(`51783a27eb08bd8860031fd71318957bc68442a580e86ea66daacee4122bd07e`).
[Windows real-server procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#windows-first-launch-against-immich-342).

The local Windows desktop also passed the adjacent subfolder, multi-value
filter and connection-permission trials. The subfolder and live settings
tests explicitly selected a library-only source. The filter list and
recursion choice survived relaunch. The receipt is
`artifacts/rust/local-windows-server-2025-x64/20261202/folder-album-regressions/coverage/guest.json`
(`2a301c49c75cdcdf35ee2422b7971452170a843f77cb8f71a31a7e58180279da`).

The packages and results are under `artifacts/rust/prototype/81f5b6b/`.
The SHA-256 of `linux-x64/immich-folder-watch-linux-x64.tar.gz` is
`ddaac825dfd11f571914370da14d29ab0190229a48d7ed0cabbd3a2e288c8451`.
The SHA-256 of `windows-x64/immich-folder-watch-windows-x64.zip` is
`babc80080652aaaebb4b30c0fbc5ef9756111fffcacbb10217a31d3a44df9122`.
The GNOME report is `gnome-folder-album/result.json`
(`d2dd6a768f6dc883305df96dc094dda35bcb40e2999f7bd743b824d1ca7dc923`).
The signed model comparison is in `checks/shipping-folder-model.json`.
At this revision 406 distinct Rust workspace tests passed across runs,
including five filesystem cases repeated under an isolated UID after
the host user reached its inotify quota, and four process-local TLS cases.
All 17 desktop tests, both Clippy and format checks, and dependency
boundaries passed. Details are in `checks/verified.json`.

The standalone Linux CodeQL query `rust/cleartext-storage-database`
reproduced one alert at `legacy_import.rs:381` on the previous package
and returned zero alerts on the revised SQLite import check. The local run
covered the persistence code and its dependencies. Its comparison is in
`checks/codeql-import-query.json`. The subsequent
[full hosted Rust scan at `fd12ec3`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46939268225)
used the same Rust and YAML source trees as the package. Both archives
matched GitHub's digests and all 191 source files matched the repository.
Both targets ran 40 queries. Windows passed with zero alerts. Linux
reported only the two deferred Digest proxy hashes and its gate remains
red. See `checks/hosted-fd12ec3-verified.json`.

### Import again after newer .NET transfers

The `cbf4e11` prototype can import a .NET profile again after returning
to the released .NET application and synchronizing more photos. A normal foreground
launch shows the .NET directory, the previous Rust directory and a fresh
destination. After confirmation the new copy becomes the selected profile.
The previous settings, database and backups remain at their original paths.
Its `active/settings-transactions` retirement record prevents a former
watcher or login entry from resuming writes.
[Operator instructions](rust/prototype.md#switch-back-to-rust-after-further-net-transfers).

On GNOME Shell Wayland the signed 3.0.4 Flatpak uploaded the first photo,
the imported Rust desktop uploaded the second and the reinstalled Flatpak
uploaded the third, using the settings and database exported from Rust.
At `84103aa` a subsequent Rust start showed a changed-profile error. At
`cbf4e11` the user could cancel, reopen and confirm the second import. The
new editor initially reported three unchanged photos, uploaded the fourth
arrival once and reported four unchanged after relaunch. The .NET database
and previous Rust files retained their contents and identities. The earlier
login command was refused. Two native runs covered both manual and guided
initial imports, including the first offer and its interrupted publication.
The upload peer was isolated on loopback.

The Linux archive is
`artifacts/rust/prototype/cbf4e11/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `d27eb25cfab22b73935097fce7c58cae3b491e275342438d6524c55bd0da6501`).
The reports are `gnome-second-import/result.json`
(`60d61630f882142fd1307cb0ade290b418058d0910c50a665ea428e2522712c9`)
and `gnome-guided-second-import/result.json`
(`ba29656fd97f906d46fbdab081ccef28982f799c16c3ab4617f00c6cb2cddf15`)
under the same revision directory.

On the local Windows Server 2025 x64 VM, the WPF application from the
published 3.0.4 MSI wrote
the third mapping after the return from Rust. Cancelling the next import
left the prior selection intact. Confirming opened the three original asset
IDs and the WPF account clock. Rust uploaded one fourth photo. After Quit
and relaunch, the editor reported four unchanged files and zero uploads.
All 23 files in the previous Rust profile retained their NTFS identities
and contents. The previously bound login command was refused. The guest
ran with 2048 MiB of RAM and shut down after the test.
The [Windows reproduction](../tools/rust-qa/prototype/shipping-handover/windows/README.md#import-again-after-returning-to-wpf)
identifies the control and native report. The SHA-256 of
`artifacts/rust/prototype/cbf4e11/windows-x64/immich-folder-watch-windows-x64.zip`
is `e9d7793a707845c9702e35d31d252021676e27aea79053fbd0c9e896ab2faf9c`.

A third GNOME run resumed the original `52b44ec` staging generation before
completing both switches. One earlier attempt timed out while locating a
dialog button. The complete rerun is in `gnome-guided-legacy-second-import-02/result.json`.
A separate GNOME first launch against a private Immich 3.4.2 instance
retained exactly one server asset and the original bytes after restart
(`gnome-real-server/result.json`).

An independent migration review found a missing registration could admit
a second root and a missing destination parent could invalidate valid consent.
Both fixes passed re-review. With the packaged Linux worker, removing and
restoring each registration in turn exercised foreground, background and
explicit import. A destination inside the previous profile remained untouched,
and an approved missing parent was created. Injected directory flush failures
at retirement, registration and final rename each refused acknowledgement.
Reopening recovered the same directory identity and the selected generation.
See `checks/successor-flush.json` in the revision directory.

The package revision passed 406 distinct Rust workspace tests across runs
and 14 desktop tests. Five Linux filesystem tests first hit the desktop
user's inotify quota and passed with the same executable under an isolated
UID. Four private TLS cases used the local peers. Both Clippy runs, both
format checks and dependency boundaries passed. The full test receipt is
`checks/verified.json` (SHA-256 `275b221211fd973fc8d4c72462c0d76e1dcbe549b3b0a612a80fd63f21538811`).

Both hosted CodeQL extractors recorded all 191 Rust files at the package
revision. The Windows coverage verifier expected the Linux-only file
`unlink_linux.rs` to be active. Replaying the corrected expectation with
both original artifacts verified 175 active files on Windows and 176 on
Linux, including the shared successor importer on both. Both scans flagged
the read-only SQLite field-size check. The Linux scan also reported the
two previously deferred Digest proxy hashes. See
`checks/codeql-coverage-replay.json` and the
[original run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46596271446).

### Uploading a photo watched by a parent and a child folder

At `57ffd9e`, two nested `uploadAll` sources posted the shared photo twice
and created two local mappings. A request to delete after upload in just one
source could remove the local original. The GNOME and NTFS controls, and
both source orders against Immich 3.4.2, reproduced this behavior.

At `84103aa` the first eligible source in configuration order owns the upload.
The next scan can add the other source's album to the same asset. Each source
still applies its recursion and file filters. Conflicting deletion preferences
keep the original. The worker rechecks stored rows and previously absent keys
after HTTP before recording a shared result. Unit tests inserted a mapping or
an orphan repair during the upload and confirmed that the independent state
and original file survived. With two opt-ins and a fresh mapping, one verified
upload removed the synthetic original as requested.

On GNOME Shell 51.1 Wayland the packaged worker posted three different
originals. The signed .NET 3.0.4 worker produced the same three in either
source order. Both workers reopened the initial mappings without a new upload
and added the shared asset to the second album. With the child source first,
the ordinary GNOME editor stopped and restarted its watcher. One newly
arriving photo produced one upload and one additional row. The filter-entry
and imported-.NET-exclusions desktop regressions also passed.

The packaged worker posted the same three originals to a private Immich 3.4.2
in each source order. The account held three distinct asset IDs, and downloading
them returned the original bytes. Restart preserved the original row IDs and
completed the album memberships with zero additional uploads. The package
also passed the overlapping deletion, download order, file move and guarded
257-photo move regressions.

The complete guided switch also passed on this GNOME package. The signed
3.0.4 Flatpak uploaded the first synthetic photo, Rust imported the profile
and uploaded the second, and the reinstalled Flatpak reopened both rows from
the post-transfer checkpoint. Across the entire switch the peer received each
original once. An attempt to reopen Rust after replacing the donor was refused.
The receipt is `gnome-guided-dotnet-return/result.json` in the revision directory
(SHA-256 `17c466668e94d8e718136be95e0f7b1a201497c47770dfe522dd5c0bb893ac28`).

Using a profile created by the actual `57ffd9e` Linux worker, an edited
original needed one upload. Both existing SQLite row IDs were preserved and
pointed to the returned asset. Restart sent zero bodies. Setting deletion
in both historical sources still kept the local photo. Conflicting saved asset
IDs stopped the upload and left the file and database intact.
The packages and native reports are under `artifacts/rust/prototype/84103aa/`.

- `gnome-overlapping-uploads/result.json` and `overlapping-uploads-signed.json` record the ordinary watcher and shipping comparison.
- `overlapping-uploads-immich.json` and `overlapping-upload-history.json` record the real server and older-profile trials.
- `gnome-filter-entry/result.json` and `gnome-imported-exclusions/result.json` record the saved editor filters and shipping profile.
- The Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz` has SHA-256 `1d31c5d74c0a1267533fad3994cc1bc9aca86d5e2e23649333faeb56e4e1c3bf`.

On the local Windows Server 2025 x64 desktop at `57ffd9e`, the shared photo
was posted twice on first launch, and a new arrival was also posted twice
after Quit and relaunch. At `84103aa` the same initial three photos produced
three uploads and three mappings. Relaunch completed the second album with
zero additional uploads of those originals. A newly arriving photo produced
one upload and a fourth mapping. The two NTFS spellings `Pictures` and
`pictures` selected the same directory. With two historical rows from the
actual older Windows worker, a case-only rename and edit updated both original
row IDs after one POST. Another start posted nothing. A conflicting asset ID
or two historical owners requesting deletion left the NTFS original in place.
For a fresh file, two deletion opt-ins removed the verified original after
one upload. The filter-entry trial passed on all three editor launches.
The Windows archive `windows-x64/immich-folder-watch-windows-x64.zip` has
SHA-256 `b26a545b74bbf64f86ddbb601059bb818d4a6bd51a48944fe790251655708f9c`.

The local Windows report is
`artifacts/rust/local-windows-server-2025-x64/20261201/overlapping-uploads-native/verified.json`
(SHA-256 `2893f59cecafa7e7147244db452272e5a1230fbf6a24fc7fc02a70f11c2ac483`).
The Server 2025 x64 VM used 2048 MiB. The first run also selected the older
mirror expectation for three independent regression cases. Using the current
documented mirror policy, the entire guest run passed, including downloads,
file moves, mixed inboxes, a hard link and a junction. See
`product-current/guest.json` in the same directory (SHA-256
`c89cca3f73d87e301bcdc71304c95f7d655ce5cb83bb1a18ba40483e42a02c81`).
Linux passed the same 12 mixed-inbox worker cases. The local guest shut down
through ACPI and released its slot and 2048 MiB allocation.

The Linux x64 package revision passed all 401 workspace tests in both serial
and parallel runs, all four private TLS cases, 13 desktop model tests, Clippy
and the dependency boundary check. An earlier parallel run observed a busy
writer immediately after rejecting startup. The individual test passed 20
repeats and the full concurrent application harness passed 15 repeats.
The cause of that observation is open. See `checks/verified.json`.
The original revision's formatter identified one import ordering difference,
corrected at `a2fb81b`.

Both hosted Ubuntu combined jobs at the package revision stopped at the
source audit. Its qualified hashes omitted the YAML casing change from
`3610486`. At `a2fb81b` all four dependency and license reports carry the
verified reader digest. The local reconstruction using the original source
archives reproduced all 20 previously selected files and both subsequent
Linux graphs. See `checks/gui-source-requalification/verified.json` and the
[original failing comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46586481226).

The complete hosted Ubuntu x64 and ARM64 comparisons passed on the
[corrected branch revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46587627709).
A separate [native assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46587627853)
recorded three failed jobs with zero test steps. The local package trials
provide the x64 observations above.

At `84103aa`, returning to .NET and accumulating newer transfers led to
a changed-donor refusal. The [repeat handover](#import-again-after-newer-net-transfers)
records the subsequent prototype behavior.

### Entering several folder filters in the desktop

The `c4c56a7` GNOME editor saved `private.jpg;passport.jpg` as one
filename pattern and `Hidden,Archive` as one directory pattern. Four
unintended originals reached the loopback peer and appeared in SQLite.
The exclusions entered on separate lines worked. The native control is
`artifacts/rust/prototype/c4c56a7/gnome-filter-entry-before/result.json`.

At `57ffd9e` the Rust editor accepts CR, LF, commas and semicolons when
editing these lists. Saving, applying and checking the connection use the
same parsed values. Editing another field preserves the literal punctuation
in a previously saved array. The signed 3.0.4 Flatpak shared editor produced
the same three lists from the mixed input for both its save and connection
check. See `artifacts/rust/prototype/editor-filter-reference/shipping.json`.
All 13 Rust desktop tests, formatting and Clippy passed on Linux x64.

On GNOME Shell 51.1 Wayland the same inputs uploaded only `root-ok.jpg`
and `Vacation/visible.jpg`. After editing the extension list to include
PNG and WebP, five allowed photos reached the peer across Quit and restart.
SQLite contained the same five IDs. A new PNG under `Archive` stayed local.
The [procedure](../tools/rust-qa/prototype/README.md#filename-and-directory-exclusions-from-a-net-profile)
also covers the signed .NET import and its literal YAML list entries.
The native GNOME reports are `artifacts/rust/prototype/57ffd9e/gnome-filter-entry-02/result.json`
and `gnome-imported-exclusions/result.json` in the same revision directory.
The Linux archive `linux-x64/immich-folder-watch-linux-x64.tar.gz` there
has SHA-256 `4e99836e0714cd89661ce308c2f0aeb370040748adc8c9a6a8a5516949618bd5`.
The isolated Immich 3.4.2 upload and download regression passed with this worker.

On the local Windows Server 2025 x64 desktop, three launches preserved the
entered lists. The peer and SQLite agreed on four allowed uploads. All ten
synthetic NTFS files retained their original identity and bytes, including
the excluded files. The portable ZIP at `artifacts/rust/prototype/57ffd9e/windows-x64/`
has SHA-256 `70414c47af315f0667df920d9c9d50abd7d7e2973405795937ee10031db898f3`.
The guest receipt is
`artifacts/rust/local-windows-server-2025-x64/20261201/filter-editor/verified.json`
(SHA-256 `67e370424e951a2c89c78c6cb83d93014cdaf229afcb5bc555736db3a63b2a59`).

### New upload folders start at the selected level only

The desktop at `c4c56a7` uses the shipping .NET default for Add watched
folder. It starts with Include subfolders cleared. A saved source retains
the choice in its profile. At `df94325` the GNOME editor selected the
checkbox automatically and uploaded both a root photo and a child photo.
The source factory in the released 3.0.4 Flatpak returned `uploadNew`,
65 extensions, recursion off and deletion after upload off. Its result
is in `artifacts/rust/prototype/c4c56a7/checks/shipping-new-folder.json`.

On GNOME Shell 51.1 Wayland the packaged editor uploaded only `root.jpg`
when the two files arrived together in a new upload folder. SQLite
contained that single mapping. The user then enabled subfolders. The worker
uploaded a newly added child photo, and another after Quit and restart.
The photo already present in the child before opting in stayed local.
The ordinary importer also preserved explicit recursion, the shipping
exclusions and the existing mapping in a separate .NET profile. The stock
GNOME Documents portal and saved startup settings passed with this package.
On the private locking-capable Documents service the saved grant uploaded
the original after restart. The ordinary desktop showed `local.jpg` during
upload and `remote.jpg` during download and reopened with its German UI.
The reports are in `artifacts/rust/prototype/c4c56a7/gnome-new-folder-scope/`,
`gnome-imported-exclusions/`, `gnome-stock-grant/`, `gnome-patched-grant/`,
`gnome-transfer-progress/` and `gnome-startup-settings/`.

On the local Windows Server 2025 x64 desktop a newly added folder also
opened with Include subfolders cleared. The two arriving root photos
reached the peer. The child photo stayed on disk. After the user enabled
subfolders, a new child photo uploaded once. After a normal Quit and
relaunch, the checkbox was still selected and one more child photo uploaded
once. SQLite contained the four transferred files. The same package
admitted only the two permitted originals from the MSI writer's six-file
filter trial and showed the expected active filename and final NTFS error path.
The VM shut down and released its 2048 MiB allocation. Its receipt is
`artifacts/rust/local-windows-server-2025-x64/20261201/folder-default-c4c56a7/verified.json`
(SHA-256 `45d8e408a90104c93a345d5c47fb4f7920c88d5d376c9c1c0e1b477e08ed76fd`).

The Linux archive is
`artifacts/rust/prototype/c4c56a7/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `ebd505ef095b7454596a38c25b32fc9b45d78a9d888c39b7a24ade99033e26ba`).
The Windows archive is
`artifacts/rust/prototype/c4c56a7/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `b1fc5fcd34f1602cfd56e845211e6003844dfeb0fb09aa80deef1bbb34133061`).
Every file in both archives matched the package manifest.
With private Immich 3.4.2, the packaged worker uploaded two permitted originals
and downloaded both into a fresh mirror. The excluded remote-only originals
retained their bytes and memberships. See `immich-filter-transfers.json`
under the same revision.
All 393 Linux workspace tests, four private TLS scenarios and 12 desktop
tests passed, as did Clippy, formatting and the dependency boundary check.
The receipt is `artifacts/rust/prototype/c4c56a7/checks/verified.json`.
The separate [hosted desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46581213262)
reported failures for Linux x64 and both ARM64 jobs before running any steps.

### File selection after importing .NET exclusions

The `babaf4d` worker uploaded two files excluded by a 3.0.4 profile on
both native x64 systems. The shipping rules `??.jpg` and `Trips/??`
exclude `🦊.jpg` and `Trips/🦊/inside.jpg`. Each question mark matches one
UTF-16 code unit. The original signed Flatpak filter and the filter from
the released Windows MSI agreed on all six test files. The Windows writer
used CRLF and the Linux writer used LF.

At `df94325` the Rust worker matches these rules before selecting files
for transfer. On GNOME 51.1 Wayland the ordinary importer opened the
shipping YAML and SQLite history. Exactly two permitted originals reached
the private peer. Both mappings and the donor's original entry survived
the second launch. The six local files retained their identities. An
isolated Immich 3.4.2 instance received the two permitted JPEG originals.
A second camera supplied an excluded filename and an excluded album.
The mirror downloaded the two permitted photos and preserved the two
remote-only originals and their album memberships. Reports are in
`artifacts/rust/prototype/df94325/gnome-imported-exclusions/result.json`
and `immich-filter-transfers.json` in the revision directory.

On Linux, two independent sets of unusual physical filenames covered 411
and 1,145 paths, each with 13 directory exclusion patterns. The original
.NET filter and Rust file selection agreed in both sets. The packaged
worker also passed a multipart test for the directory with trailing
separators where `77ac953` still admitted an excluded file. The signed
.NET regex and the pinned Rust mapping were compared across all 65,536
UTF-16 code units. The Linux workspace passed 393 tests, four additional
private HTTPS scenarios and 12 desktop tests. Clippy, formatting and the
dependency boundary check passed. See the [reproduction instructions](../tools/rust-qa/prototype/README.md#filename-and-directory-exclusions-from-a-net-profile).

The Ubuntu archive is
`artifacts/rust/prototype/df94325/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `3e33cf4644070dcdd2e029c268a720d54feeab37f23f31a5fbe6be811c8b5699`).

On the local Windows Server 2025 x64 VM the packaged `df94325` worker
read the original MSI writer's CRLF YAML. Only `allowed.jpg` and
`Trips/abc/allowed-nested.jpg` reached the peer. Both mappings survived
restart and all six original files remained in place. The same package
passed the 257-file rename, conflicting album titles, local replacement,
overlapping sources, GUI file error and Stop/Start trials. The Windows ZIP
has SHA-256 `5a8164482cd853e706e0d4c194bee1ee58235a1b8516be40abee4c9d76d11662`.
The receipt is `artifacts/rust/local-windows-server-2025-x64/20261201/unicode-filters-df94325/native-verified.json`.

### GNOME grant paths and native transfer filenames

The `babaf4d` overview uses the resolved host folder for a sync error.
On GNOME Shell 51.1 Wayland, an automatic scan after cold start showed the
host path to `granted.jpg` before the operator opened Folders. A manual
scan then showed `manual scan.jpg`. Both saved activity lines contained the
grant path and the original diagnostic. With the stock Documents service,
selecting the direct folder allowed the upload. A private locking-capable
service uploaded the same bytes from the saved grant. The reports are
`artifacts/rust/prototype/babaf4d/gnome-stock-grant/result.json` and
`gnome-patched-grant/result.json` under the same revision.

GNOME showed the basename during a paused upload and download. On the local
Server 2025 x64 desktop the in-flight label was `Café am See.jpg`. After the
private peer refused the upload, the overview showed the full native path
and HTTP 403. The original file ID, bytes and configuration survived. The
saved error matched the visible Windows diagnostic. Twelve native Linux
desktop tests and ten shipping .NET status comparisons passed. The Windows
package and guest evidence are bound in
`artifacts/rust/local-windows-server-2025-x64/20261201/gnome-path-windows-control/verified.json`.

### Independent transfers while two albums share a directory

At `3983dde`, two albums called `Holiday` could stop every transfer for the
subfolder source. The `2184247` worker identifies conflicting directory names
before requesting their members. Unassigned photos and a separate `Family`
album continue to synchronize in both directions. The worker preserves
existing rows and local files in the ambiguous directory. A new file in `Holiday`
is deferred until the two titles select distinct directories. A real failure
to read an independent album still pauses local uploads.

The Ubuntu x64 package is
`artifacts/rust/prototype/2184247/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `3b27594f2c28a30ef31d0dfb028470087fe9afe8010ac69a8cc45c5fe7b16c84`).
All seven worker cases passed. Under GNOME Shell 51.1 Wayland, Stop and Start
left the original file and its mapping intact. The UI showed two unchanged
files and one conflict. After the second title changed to `Holiday 2` it
showed four unchanged files and zero failures. On private Immich 3.4.2 all
four server originals stayed active and byte-identical across the conflict,
rename and restart. See `artifacts/rust/prototype/2184247/duplicate-album-titles/`.

Independent review identified two folder identity risks. The packaged Linux
worker preserved the original photo and directory when two album IDs briefly
shared a title in the second listing after an album creation. Replacing a
separate owned directory during a conflict revoked its authority. Removing
the replacement left the original remote album intact. The only server change
was the initial test album creation. The receipt is
`artifacts/rust/prototype/2184247/album-title-ownership/packaged.json`.
The .NET reference downloaded the unassigned photo and the independent album
photo. Six .NET tests, 389 Rust workspace tests, four private HTTPS scenarios,
formatting, Clippy and the dependency boundary check passed.

The Windows x64 package is
`artifacts/rust/prototype/2184247/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `0988c78d35f9d3d5097ac01aabbcd9d7006e54ddae18da177793f8b5f5bb8561`).
On the local Server 2025 x64 VM all seven worker cases passed. It uploaded
two independent local files during the collision and the deferred file after
the second title changed. An HTTP 503 on the independent album inventory
prevented uploads until that query succeeded. Removing an independently
replaced local directory kept its old remote album. The Linux and Windows
archives both passed their complete internal manifests.
The ordinary Windows editor replaced watcher 6060 with 1924 through Stop
and Start and reported the conflict after three fresh album listings. The
second album's new title caused exactly one download, followed by four
unchanged files and zero failures. File moves, 257-file rename protections
and the overlapping-source tests also passed. The VM shut down and released
its 2048 MiB allocation. The independent package and guest receipt is
`artifacts/rust/local-windows-server-2025-x64/20261201/album-titles-2184247/verified.json`
(SHA-256 `fb9115c44d0d39713dc3f424e7d07ddb74601e553cde8821d5a2d6430126534e`).

The initial reference run at `2184247` rejected a modified shipping test
file. At `cb19d29` the added album tests compile through an explicit
test-only MSBuild import. The default .NET suite and worker sources now
match the baseline used by all three backup readers. The isolated album
comparisons passed. Fresh Linux x64 download, timestamp repair and deletion
backups passed their original independent readers. Their receipts are in
`artifacts/rust/prototype/2184247/shipping-readback/`.
The corrected [hosted compatibility reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46577257668)
also passed on Linux x64, Linux ARM64 and Windows ARM64.

The separate [hosted desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46575742830)
returned a failure for three jobs before starting any steps. At 04:32 UTC on
December 1, each affected concurrency group had one running job and 100
pending jobs, all from older runs. That is GitHub's documented limit for
the configured queue. GitHub supplied no failure message for the jobs.
[Actions concurrency](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idconcurrency).

At `2184247` a user-interface gap affected GNOME Documents grants. In
the same private GNOME session the folder editor showed the resolved host
directory, while the Overview error for a file inside it still displayed
the internal `doc/<token>/` path. The shipping UI displays the resolved path
in the error and keeps the access path in the saved settings and activity
log. See `artifacts/rust/prototype/2184247/gnome-portal-error/overview-path-result.json`.

### Different camera originals sharing a mirror filename

The `91b2f5c` worker left `IMG_0001.jpg` absent when two cameras supplied
different originals with that name. At `3983dde`, a free name participates
in the configured download order. The selected asset ID survives a restart
and reordering of the remote inventory. The other original remains active.
An existing untracked file at the shared path is retained, even if it is
byte-identical to one contender.

The Ubuntu x64 archive is
`artifacts/rust/prototype/3983dde/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `54dbd14833f2794244850a568d29528d1b61f9ab6e05898cea083e60d7d653cc`).
The archive uses the updated operator guide at `fedc359` and the tested
executables from `3983dde`.
All twelve worker cases passed. Case-only variants on the Linux filesystem
produced two separate mappings. The GNOME Shell 51.1 Wayland editor stopped
and restarted the watcher. Three new inventories left both local files and
the account clock unchanged, with zero failed or pending transfers. Both
configured orders selected the expected original on private Immich 3.4.2.
All three server originals remained available byte-for-byte. The live
membership trial preserved the local copy, file ID and entire SQLite row
when the selected photo left the album and the other contender stayed.
The activity log reported the ambiguous name again on restart.

See `artifacts/rust/prototype/3983dde/duplicate-names/` for the worker,
GNOME, real-server and membership observations. Seven Linux .NET reference
cases passed, including three checks of ownership after changing download
order across restarts. The .NET 10.0.12 readers reopened a restored Rust
checkpoint while both contenders were still in the album. They read the
selected camera ID, the control photo and the original account clock.
See `artifacts/rust/prototype/3983dde/duplicate-checkpoint/result.json`.
The Rust workspace passed 389 tests and four private
HTTPS scenarios. Formatting, Clippy, dependency boundaries, GNOME first-run,
startup settings, seven large-album membership regressions and twelve
mixed-mode deletion cases passed.
Independent source review found no blocking issue in the filename change.

The Windows x64 archive with the same operator guide is
`artifacts/rust/prototype/3983dde/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `4da457f7b118b9b64e73a5d667403d0096c9dd7191a854f6256f78ebe19c8dbf`).
All twelve portable cases passed on the local Windows Server 2025 x64 VM.
With case-only filename differences, oldest first kept the winning uppercase
spelling and newest first kept the lowercase spelling. Both spellings reached
the same NTFS file in each run. Removing the selected membership preserved the
file and original mapping across restart. The installed .NET 3.0.4 core also
passed the three selection and restart cases on that VM.
Using the normal Windows editor, Stop and Start replaced watcher 4876 with
6104. Three new inventories showed two unchanged files, zero failed and
zero pending. The worker requested only the selected camera original and the
control. The VM shut down and released its 2048 MiB allocation. Both final
package manifests, including the updated guides, passed checksum verification.
See `artifacts/rust/local-windows-server-2025-x64/20261201/duplicate-names-3983dde/verified.json`
(SHA-256 `326cb020fd91ba4855d1d2249d2139e6fb701c3b0143be3b433cd6922c73af35`).

The separate [hosted desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46573138891)
finished with a start failure when retried. GitHub returned no job steps or
failure log for that attempt. This assessment remains open.

The follow-up x64 regression at this revision concerned two different albums with the same
title. In subfolder mode the Linux package skipped an independent album and
an unassigned photo too. Startup and restart both downloaded zero files.
Renaming one album at the test peer let all four photos download.
See `artifacts/rust/prototype/3983dde/duplicate-album-control/result.json`.

### Local deletion with two independent upload inboxes

The `5c2d535` Windows and GNOME desktops kept the mirror asset active and
reported a failure even after both independent inboxes had finished uploading.
The `91b2f5c` worker checks the actual inbox files and mappings before moving
a witnessed local deletion to the Immich trash. A pending transfer, duplicate
asset ID or local copy of the exact original protects the server asset.

The Ubuntu x64 package is
`artifacts/rust/prototype/91b2f5c/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `d63278f6931c7c9a1a77cdb880bbaf0519907ff6ddee38dae96368c93df9f168`).
All twelve [worker cases](../tools/rust-qa/prototype/mixed_mode_delete.py)
passed. A new copy in a second mirror during the global album query retained
the original. An intermediate build sent the trash request during that test.
The Linux package also retained the asset when a 32 MiB copy entered a
previously checked inbox during a content comparison, or a bind mount
exposed the same empty mirror through a second source. With the conflict
removed, each trial observed one recoverable trash request for the mapped ID.
The GNOME Shell 51.1 Wayland UI stopped the old watcher and started a new
one. After three fresh inventories it displayed three unchanged files, zero
pending and zero failed.

On private Immich 3.4.2, two uploads and two mirror downloads produced four
distinct mapped IDs. After the local unlink only the selected mirror asset
was in the trash. The API served all four original PNGs byte-for-byte, and
a new worker transferred zero files. The .NET 10.0.12 readers reopened the
restored YAML and SQLite checkpoint, checked all three source lists, four
individual rows and the account clock, and found a 120-second tombstone
only for the deleted photo. See `artifacts/rust/prototype/91b2f5c/mixed-mode/`
and `mixed-checkpoint/result.json` in the same revision directory.
The native Linux workspace passed 389 tests and four private HTTPS cases.
Formatting, Clippy, dependency boundaries and three .NET reference tests
passed. The GNOME first-run, large-album and overlapping-source regressions
passed. The independent review closed the secondary mirror and content
comparison findings.

The Windows x64 package is
`artifacts/rust/prototype/91b2f5c/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `cfe2bc5a3d9fd16d72b608ca6eb52d3b58a8a0af3b80ff96832e6daf7d16d8bf`).
On the local Server 2025 x64 VM all twelve mixed-mode cases passed against
the private API peer on NTFS. A hard link or junction in an inbox kept the
original active. Removing that ambiguity allowed exactly one soft-trash
request. The ordinary editor stopped watcher 3972 and started watcher 2332.
After three new inventories it displayed three unchanged files, zero failed
and zero pending. The three surviving local files retained their NTFS IDs
and contents. Seven additional local unlink regressions and the large-folder
rename checks passed with the same worker. The .NET-compatible mapping in
row 9 also survived a move between two sync sources. The original guest run
used a stale diagnostic assertion for this move. A separate native rerun
checked the specific source path, same NTFS file ID, complete SQLite row,
original bytes and zero additional DELETE requests. The Linux package passed
the same strengthened test. The consolidated Windows result is
`artifacts/rust/local-windows-server-2025-x64/20261201/mixed-modes-91b2f5c/verified.json`
(SHA-256 `8c8b0d3fe47635b27aebedea5013e1aa782a7757c3079f39d030877425ac4e53`).
The guest shut down and released its 2048 MiB allocation. Both packages
passed their internal checksums for every included file.

The follow-up x64 regression at this revision affected a named album containing two distinct
photos with the same original filename. On an empty mirror the Linux
package reported two errors for `IMG_0001.jpg` after both startup and restart.
It downloaded the uniquely named control. The .NET reference uses the
configured transfer order to fill the available name and preserves its mapping.
See `artifacts/rust/prototype/91b2f5c/duplicate-name-control.json` and the
[operator notes](rust/prototype.md#prototype-limitations).

### Removing the 257th photo from an Immich album

The worker records membership for additional files in the bounded index it
uses for observed local moves and deletions. When a photo leaves the named
Immich album, the worker can move the same local file into recovery. An
edited file or an independent replacement can remain at the watched path.
In the earlier `8db87c0` package the 257th member remained at that path
even when the local original was unchanged.

The Ubuntu x64 package built from `5c2d535` is
`artifacts/rust/prototype/5c2d535/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `d92b63a956f885f1c657f609c4d41169e182434c5eb85f8c7421acdeb409b3d5`).
The GNOME Shell 51.1 Wayland editor stopped and restarted its watcher.
The new watcher read the second album page three times after Start, then
showed 256 unchanged, zero failed and zero pending. The 257th file was in
its local recovery directory.
The [seven worker cases](../tools/rust-qa/prototype/large_album_unassign.py)
checked both ends of the album, a same-timestamp edit, a separate identical
file, an album recreated under the same name, removal during a stopped
watcher and late writes through an open handle. No case sent a server
mutation. See `artifacts/rust/prototype/5c2d535/large-album-unassign/worker-readback.json`
and `gnome-readback/result.json` in the same directory.

On a private Immich 3.4.2 server the same worker downloaded 257 PNGs in
two albums. Removing the memberships for SQLite rows 1 and 257 from one
album moved both original local objects into recovery. The other 255 files
and mappings stayed in place. All 257 assets remained active, byte-identical
and present in the second album. Restart transferred zero files and
reported zero errors. See
`artifacts/rust/prototype/5c2d535/large-album-unassign/real-immich-first-and-last.json`
(SHA-256 `3291b2e4abe12131bbe5981d45b8dc32b63fd6d592dba6e5f12a3c6080a8be35`).
With two local mirrors and an independent active upload inbox on a separate
private Immich server, removing one membership preserved the other mirror,
the upload inbox and its server original. See
`artifacts/rust/prototype/5c2d535/separate-inbox-immich.json`.

After the worker sealed its post-removal checkpoint, the .NET 10.0.12
readers reopened the restored YAML and SQLite database. They compared
all 257 individual mappings, the complete source listing, the empty repair
list and the account clock. Only `photo-256` had a 120-second tombstone.
See `artifacts/rust/prototype/5c2d535/album-unassign-dotnet/result.json`
(SHA-256 `9769edd8846eadaf3a5a348272c7b5f485ee8098d65787f2f0becc7f198695d5`).
The native Linux workspace passed 389 tests and four optional private
HTTPS cases. Clippy, formatting and the workspace dependency check passed.
The separate .NET reference tests passed three cases covering a missing
or recovered album and a watch root changed during deletion.

The Windows x64 package built from the same commit is
`artifacts/rust/prototype/5c2d535/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `c44bd83eaa379ebd3613fa17db60597cf97e3c73455bfd981f37ef51929c4ff0`).
The local Windows Server 2025 x64 guest ran both executables from the
verified package against its private API peer. All seven large-album
cases and fourteen existing membership cases passed on NTFS. The first
and 257th files retained their file IDs in recovery. A 28-byte independent
replacement with the exact original modification time stayed in place.
The ordinary editor stopped watcher 6104 and started watcher 5132. After
three fresh second pages, it showed 256 unchanged, zero failed and zero
pending. The peer received no mutation and served the same original.
The seven local-deletion regression cases passed with the same worker.
See `artifacts/rust/local-windows-server-2025-x64/20261201/album-unassign-5c2d535/verified.json`
(SHA-256 `e598797195aea17af4b45642f103382139a55f5786d7e19c7912e0e9c9f5a70e`).
The guest shut down normally and released its 2048 MiB allocation.
Both archives passed their internal checksums for every included file.
The independent review closed the membership, open-writer and desktop
restart findings.

The control for the mixed-mode fix above reproduced a problem with local deletions in
multiple folder modes. Starting with a named sync mirror, adding two
separate empty `uploadNew` and `uploadAll` folders caused the same local
unlink to keep the remote asset. With only the mirror configured, the
worker sent one recoverable trash request. Both results were reproduced
with the `8db87c0` and `5c2d535` Linux packages.
See `artifacts/rust/prototype/5c2d535/mixed-local-removal-control.json`.

### Local removal in an album with more than 256 photos

The package sources at `8db87c0` include the NTFS handoff for a freshly
downloaded file. The worker keeps the original object pinned while opening
its shared reader. It can follow the same object outside the watched
folder and send the exact recoverable trash request after the last unlink.
An observed replacement keeps the remote original active, including on a
retry with matching bytes and timestamps.
[Operator behavior and observation limits](rust/prototype.md#prototype-limitations).

The Linux x64 package is
`artifacts/rust/prototype/8db87c0/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `cba6bad2d15c1fb94be3f3c17994b15d8ee4c50ab5fbbfcb6a679acc102159db`).
All eleven native Linux package trials passed. On private Immich 3.4.2
the only trashed asset was `5ee74aac-7d49-4dab-ad86-8e5ee55df6bf`.
All 257 originals matched byte for byte and 256 stayed in the album.
The GNOME Wayland editor reported 256 unchanged, zero failed and zero
pending after Stop and Start. Its separate first-launch test retained
one original after restarting the editor. Results are in
`artifacts/rust/prototype/8db87c0/{large-deletion-real-immich,gnome-large-deletion,gnome-real-server}/result.json`.
The real-server deletion result has SHA-256
`2cc9eb91e476ea7d6c22e2104487d9178c1824741c76ca3aabc7a472354bb9cc`.
The same Linux worker passed the overlapping-folder and replacement
trials, ordinary renames, and the .NET readback of its deletion and
date-repair checkpoints. The workspace passed 389 tests and four
private HTTPS cases, formatting, Clippy and the architecture check.
The [hosted desktop assessment at the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46560841656)
was marked failed. GitHub recorded no runner or steps for its Linux x64
job. The result above comes from the local x64 package and GNOME session.

The Windows x64 package is
`artifacts/rust/prototype/8db87c0/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `254afe7275c010e406c09ce01b495989283d07e6c69a0bc38f9c40f9b943e35b`).
Both archives passed their internal checksums for every included file.
On the offline Windows Server 2025 x64 guest, the worker held the 257th
file when it reported the first successful download. The native process-ID
query identified the worker again immediately before moving the original
out of the watched folder. The peer received one `force:false` request for
that asset only after its last name was removed. The next watcher reported
256 unchanged and zero errors. The .NET readers also reopened all three
deletion and date-repair checkpoints from this worker. Results are in
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-8db87c0/{first-report,checkpoint}/guest.json`
(SHA-256 `021b35a7290aeea5c4b3a12ec4c0e13f8f562a4a88a21f5b9529047f72f76f55`
and `45f3ed9591e2edbd5e678ca0a8741bf039e40b3f001d81b48434995079471d59`).
The complete Windows package trial passed with no failed steps, including
the replacement, surviving-link and cancellable-disposition controls.
The ordinary editor stopped watcher 2156, started watcher 4144, then
reported 256 unchanged, zero failed and zero pending. The exact binaries
in the ZIP matched those on the guest medium.
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-8db87c0/product/guest.json`
has SHA-256 `9d53621770e8788593e21ffefea3eb74249bcc7319220d2626895ca039e0a810`.
The original Windows workspace test executable also passed
`published_download_replaced_before_observation_cannot_rebind_on_retry`.
The first attempt encountered the Windows Store Python alias during
SQLite fixture setup. Repeating the same executable with the guest's
Python installation first on its process path ran the case successfully
(1 passed, 0 failed, 24 filtered).
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-8db87c0/workspace-unit/guest.json`
has SHA-256 `dd41383feb92c803d9497620251c0cc82138c2802533bcec22f6957b2d6774d4`.

#### Earlier comparisons

The x64 prototype at `1260a87` follows a live two-way sync file beyond the
first 256 observations. When its last name disappears, the worker can move
its exact asset ID to the recoverable Immich trash. An outside move or a
surviving hard link keeps the asset active. The watcher revokes its previous
deletion evidence if a different file reoccupies the mapped name.
[Operator behavior and observation limits](rust/prototype.md#prototype-limitations).

The Linux archive is
`artifacts/rust/prototype/1260a87/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `eb358d0192fc64cd75d3de63a1e8221d6a9f565274056c23deee8e787bff7f76`).
On GNOME Shell 51.1 Wayland, a new watcher started from the same editor
reported 256 unchanged, zero pending and zero failed after the deletion.
The desktop result is `artifacts/rust/prototype/1260a87/gnome-large-deletion/result.json`
(SHA-256 `e8cb3e5faa1611bf9272ee1f233afaa075b32c586f03160d7246033f2a168692`).
On a private Immich 3.4.2 server the same worker moved only asset
`25ed7621-7dc3-4bf8-9806-e2bf3fd28806` to trash. All 257 originals
matched byte for byte, and the other 256 assets stayed in the album.
Restart transferred zero files and reported zero failures.
`artifacts/rust/prototype/1260a87/large-deletion-real-immich/result.json`
has SHA-256 `e304338646b679ea71d36e8d3045f211a93d5f14ae32df3b1d61075c37adbcee`.
In a second private Immich instance, the ordinary GNOME editor selected
a synthetic folder and retained one 378-byte original under the same ID
through Quit and restart. Both desktop exits returned zero.
`artifacts/rust/prototype/1260a87/gnome-real-server/result.json`
has SHA-256 `059f3aaf1e3373ee3f947604b775fc81e403049a12efabfa09da1a86fa7b9031`.

The native Linux workspace passed 389 tests, plus all four private HTTPS
cases. Formatting, Clippy and the workspace dependency check passed.
With a second source downloading, returning a byte-identical copy under
the old name caused `ae21e02` to trash the asset on a later pass.
The packaged worker at `1260a87` kept the asset through three further
inventories after the same copy was moved outside. The results are in
`artifacts/rust/prototype/{ae21e02/reoccupied-during-pull,1260a87/overlap-delete}.json`.
The .NET deletion-backup test passed. The .NET 10.0.12 reader reopened
the package's pre- and post-deletion backup generations. The subsequent
date-repair check is in `artifacts/rust/prototype/1260a87/checkpoint-deletion/result.json`
(SHA-256 `ec0e2cc4b613887023921491bdcb274d60496add42fb89b4aaa0885eafb619bb`).

On local NTFS the standard account could cancel a classic delete disposition
even after the open file reported zero accessible links. The original bytes
were still readable after cancellation and a move outside the watched root.
A real final unlink placed the held file in NTFS's protected deletion directory.
The worker checks the number of accessible links again after reading that name
from the same handle. It releases the handle without a trash request when the
disposition is ambiguous. The independent filesystem review closed the stale
replacement and NTFS observation findings at `1260a87`. See
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-ae21e02/ntfs-guid/guest.json`
(SHA-256 `e757389a27f7db5c008563d388db29670dd135f7383afdeec42e4a575465af43`).

The Windows x64 ZIP is
`artifacts/rust/prototype/1260a87/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `3f3d7de3014df5ddf4eda4e8b90223936bd11ce18c15307affa202b44d7907e9`).
Its eight listed files passed checksum verification. The worker and desktop
are from `1260a87`; the guide at `249256a` explains when Windows first
observes a newly downloaded file. The two compiler archive digests and
Actions IDs are in `artifacts/rust/local-windows-server-2025-x64/20261201/large-album-1260a87/compiler-downloads.json`.
The original Windows .NET readers reopened the pre-deletion, post-deletion
and date-repaired generations. The private peer received a single
`force:false` request, and the repaired checkpoint required no duplicate
media requests. The Windows result is
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-1260a87/checkpoint/guest.json`
(SHA-256 `0e98c071d9236810380daac7a7324c9eceb030e0b0b9701f6b1245cded607a91`).
The local NTFS watcher sent exactly one recoverable request for the 257th
asset after an observed final unlink, including a final unlink outside
the watched folder. A surviving outside link, a replacement after a network
error and a cancelled disposition on either the first or the 257th photo
preserved the remote asset. In the desktop, Stop and Start changed the
watcher PID from 4116 to 2104. The new watcher reported 256 unchanged and
zero failed after three fresh inventories.

One strict Windows case failed. When the test moved the 257th photo
outside immediately after its first download, the calibrated native query
found no worker handle on it. Deleting the moved file kept the Immich
original and mapping. With the worker handle present after three further
inventories, the same operation sent exactly one soft-trash request and
the next watcher reported zero errors. The full product result, including
the failing case, is
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-1260a87/product/guest.json`
(SHA-256 `564032df0c0dea3565473b68fc17fc19a88b72519a51ccb0862e1b5842f376e6`).
The guest shut down normally and released its 2048 MiB allocation.

The `f283d0e` native packages preserved the 257th asset after a real local
unlink. The packaged GNOME watcher reported 256 unchanged and one failed entry
after restart. Its independent Immich 3.4.2 trial verified the original bytes
of all 257 assets and their album memberships. The Linux controls are under
`artifacts/rust/prototype/f283d0e/{large-folder-deletion-control,gnome-large-deletion-control,large-deletion-real-immich-control}`.
The original Windows x64 result on local NTFS is
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-f283d0e/product/guest.json`
(SHA-256 `7750d1740e694e99c1157aeae65383c95776f09b8803cda24a113d622398034d`).

On the local Windows standard account, FileStandardLinkInformation reported
zero accessible links after the actual last unlink and one accessible link
when another name still reached the same delete-pending file. The result
held for DeleteFileW and classic disposition as well as a moved original.
`artifacts/rust/local-windows-server-2025-x64/20261201/large-album-f283d0e/link-info/guest.json`
has SHA-256 `4ea763de3842525154f35607411609ffab14a6fc1577bc2a4928d36cd92c45b5`.
[Native link-count fields](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-file_standard_link_information).

The x64 prototype at `1260a87` was also checked for album removal initiated
in Immich for a synchronized file beyond the first 256. Its recovery-folder
path required the file and membership to have been observed
together in one of those first 256 entries. In two separate Linux runs,
removing the first photo from its album moved the local file into recovery.
Removing the 257th left its original bytes and synchronized row at the
old path through five inventories and restart. Both assets stayed active
on the server. See `artifacts/rust/prototype/1260a87/large-album-unassign/{photo-0,photo-256}.json`.

### First .NET import through the desktop

The portable packages at `f283d0e` offer the first .NET profile import on
ordinary foreground launch. The user sees the source and proposed destination
before choosing to import. Quit .NET and uninstall its MSI or Flatpak while
retaining the application data. After confirmation, Rust opens its own
writable copy and watches the configured folders.
[How to switch and return to .NET](rust/prototype.md#switch-from-the-installed-net-application).

The x64 Linux workspace passed 382 tests and the desktop passed nine.
All four opt-in HTTPS cases passed and the architecture check found zero
violations across eight workspace members. The logs and receipts are
under `artifacts/rust/prototype/f283d0e/{workspace-tests.log,desktop-tests.log,workspace-boundaries.json,loopback-tls,system-untrusted}`.
The GNU/Linux archive is
`artifacts/rust/prototype/f283d0e/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `519f90991ab0fcbb70d1620f1327c198ee1e94442a1a2a5a260b3b7147a139cc`).
With a fresh profile the extracted GNOME editor selected the synthetic folder
through the native chooser, enabled and disabled autostart, synchronized in
both directions and reopened its saved settings. Its receipt is
`artifacts/rust/prototype/f283d0e/gnome-independent-profile/result.json`
(SHA-256 `39976b81607ef1a671f8d3d09823dd6f357953b09b40f54fe07c82d81c09809d`).
On a disposable Immich 3.4.2 server each of five interrupted-upload cases
ended with one asset and the intended album. The five final scans had zero
pending or failed transfers. The receipt is
`artifacts/rust/prototype/f283d0e/accepted-upload-real-immich/result.json`
(SHA-256 `1d9ec3e30243307bab4647d02975ab26eac609e32ac62812eff8aa9a60d51984`).

An independent GNOME Shell 51.1 Wayland trial started the packaged desktop
without arguments after removing the signed 3.0.4 Flatpak. The visible
offer named both paths. After confirmation the Rust worker recognized the
photo uploaded by .NET and showed the original account clock. It uploaded
one new photo. The second launch reported two unchanged files, zero pending
and zero failed transfers. The original YAML and database retained their
contents. The observer read the active copy with its SQLite WAL and matched
both transfers to the local API peer. The receipt is
`artifacts/rust/prototype/f283d0e/gnome-first-import-independent-03/result.json`
(SHA-256 `73128d120266ba775890caead71f98648a4d7468a4e228f86543dcd12e74ca90`).

A second GNOME run checked the installed-Flatpak refusal and cancellation,
replacement of the donor between preview and confirmation, and an occupied
destination. **Review paths again** selected the free `-2` sibling. The
test interrupted two real workers at directory flush before publication.
One came from `52b44ec` and wrote an older receipt. Both rejected changed,
missing or unrelated SQLite files and finished the original verified copy
while a separate editor was open. After the Rust upload, the signed .NET
desktop reopened both mappings from the restored checkpoint. The final
run used the visible buttons for both cancellation and path review.
An earlier GNOME run had needed Alt+F4 to close the offer after refusal.
The completed report is
`artifacts/rust/prototype/f283d0e/gnome-guided-import-10/result.json`
(SHA-256 `88cdff071f1f009e9134a2a65b7087a5ed8c084e2aa725bbb312e37591156e14`).

In a separate GNOME diagnostic, a native pointer press and release reached
the center of Quit after a refusal. In one run the button activated and
the dialog closed. In a paired run both the instrumented package source
and an experimental change to the close handler received the input but
neither activated the button. Both then exited through D-Bus Quit. The
experiment did not resolve this intermittent behavior. The diagnostic is
`artifacts/rust/prototype/f283d0e/gnome-import-close-diagnostic-05/result.json`
(SHA-256 `6202a5816427757364933f816e1f2fc4f1e3c56ffb69329d9185c0181786cae6`).

The Windows ZIP is
`artifacts/rust/prototype/f283d0e/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `ca008c58baf841c7273744eaca6bbbdaecc0f65658f55e16ac36fb16001036d8`).
On the offline 2048 MiB Windows Server 2025 x64 VM, a second ordinary
launch restored the same minimized import window to the foreground. Quit
left the source, destination and registry as they were. Confirming the next
offer retained the original WPF account clock and mapping. The real worker
uploaded one new photo and the next desktop launch reported two unchanged
files and the later clock. The retired-MSI test and COM1 replay are in
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-f283d0e/verified.json`
(SHA-256 `7a2f9612ccf5c66380c93e052a92eed43d18f46f0eb9bf4ce817d2795651ada9`).
On a second disposable copy with the MSI still installed, the visible
refusal left the registration, destination and watcher absent. **Continue
without importing** opened the separate default profile. The peer received
zero uploads and the WPF settings and database retained their identities
and contents. This replay is
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-installed-f283d0e/verified.json`
(SHA-256 `bbb5b016efe65fa5bc1b7d296247708fb702d1116f7d1e7f421cd5a3c62df60e`).
On a third NTFS copy the original `52b44ec` worker produced a real older
receipt. Before any Rust scan the test renamed the freshly closed destination
to the receipt's staging name. A foreign mapping and a separate committed
WAL-only edit were each refused by discovery, confirmation and manual retry.
Restoring the original WPF-identical copy recovered its directory identity,
account clock and mapping through the earlier receipt. This was a staged
rename simulation. The host replay and its inputs are in
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-old-stage-f283d0e/verified.json`
(SHA-256 `65a0a655e876d2aa522caa55ea59b7e2bd74623594a50e64e2012950f6a86688`).
[Windows test procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#first-import-offered-by-the-ordinary-windows-desktop).

The independent review verified that reopening an already published
older profile preserves its later synchronization history. An unpublished
older copy without a database digest now requires an unchanged standalone
.NET database and a byte-for-byte match. A retained WAL or unverifiable
copy requires a new import from the original profile kept on disk.

The native feasibility run for the package revision passed on Linux x64 and
Linux ARM64. Its Windows ARM64 Clippy job found a Linux-only `Path` import
in the worker's recovery code. A follow-up scopes its use to the Linux
branch. The pinned Linux workspace Clippy run passed with warnings denied.
[Hosted feasibility run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46548148871).

At this package revision a local deletion outside the first 256 observed
files still preserved the Immich original. The subsequent
[large-album trial](#local-removal-in-an-album-with-more-than-256-photos)
uses a uniquely mapped file and separate rename controls on both desktops.

The `52b44ec` package reopened a confirmed import on both platforms. On a
fresh GNOME account with a real signed Flatpak 3.0.4 donor and no prior
registration, the ordinary launch had no control for starting the import.
The native control log is
`artifacts/rust/prototype/52b44ec/gnome-guided-import-control/run/guide-session-installed.log`
(SHA-256 `4f2a29c5ca3d86e55480ca07fa80ce7d1fbe9a8f08e554d5a43ed56a2b3ab197`).
On the local Windows x64 VM the same build opened an empty prototype profile
while the retired WPF donor was available. Its original settings, database
and transfer time survived the attempt. The host replay is
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-52b44ec/verified.json`
(SHA-256 `2d73291f8ed58e6167277fb6d96c2951e42b89bc3dbe249fea84c159a2eb8694`).

At `56dfbd8` the foreground editor displayed both paths and required a
button press to import. GNOME Shell 51.1 on Wayland first refused the
installed Flatpak and opened a separate ordinary profile when requested.
After uninstall, the user could cancel, reject a replaced donor and select
a new destination after the original suggestion became occupied. The
imported watcher recognized the first photo and uploaded one new original.
The signed .NET desktop then reopened the returned checkpoint. GNOME also
resumed a genuinely interrupted import in an independent home. The archive
at `artifacts/rust/prototype/56dfbd8/gnome-guided-import-03/result.json`
has SHA-256 `896a431aa3607e37d483b20e51837dc1dd4370343f62d254b64407c335f850d0`.
On Windows x64, the GUI imported a retired WPF profile and opened both
transfers on the following launch
(`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-56dfbd8/verified.json`,
SHA-256 `2186360114217053803d70049134cb62d322067b04655dc6b64f60401e57cf54`).

The independent review found two recovery cases. A covered window can
receive an import result or a Quit command while eframe is only running
application logic. At `5dffb59` the dialog handles both in that phase.
An earlier prototype's unpublished registration also lacks the SQLite
digests used by current imports. The directory identity in such a
registration alone cannot establish the history inside it.

### Opening the imported profile from the normal desktop launcher

On both native desktops the `5586e83` editor opened an empty default profile
after a successful explicit import. The GNOME Wayland trial used a profile
from the signed 3.0.4 Flatpak. Its retained failure is
`artifacts/rust/prototype/5586e83/ordinary-import-baseline/run/gnome-session.log`
(SHA-256 `c6c72b2a614f8336a48b7c81c6113d7dcdd2e61a8b223fee5fe805fee4e55175`).
The local Windows x64 VM reproduced the same launch with a retired 3.0.4 WPF
profile. The imported database still contained the original WPF transfer time.
The Windows control is
`artifacts/rust/local-windows-server-2025-x64/20261201/ordinary-launch-5586e83/verified.json`
(SHA-256 `f4f513e89565b12b25e00b32d0515d2b6ed4f8252b6f36c17be67b494647ef8b`).

The packaged Rust desktop at `52b44ec` resolves the current user's import
before single-instance election. New login entries and subsequent worker
commands carry the selected import's receipt digest. The worker opens the
registered directory by identity. If the selection fails, a foreground
window displays the error and lets the user retry, including at login.
The [operator guide](rust/prototype.md#switch-from-the-installed-net-application)
describes the initial explicit import and older login entries.

The Linux archive is
`artifacts/rust/prototype/52b44ec/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `d816dad5906ba16e4a48a25a48cd9627f6a272ba48d94f097ec6252ce24bba8c`).
On GNOME Shell 51.1 Wayland, a foreground launch and a background launch
both opened the imported database. Both forms of secondary activation
returned to the original process and watcher. The first editor displayed
the .NET account clock and uploaded one new photo. The second showed the new
clock and two unchanged files. The generated XDG login command reported a
temporarily unavailable destination. A queued worker call also rejected a
different valid profile placed at that path. Restoring the original and
selecting **Try again** reopened it in the same GUI process. A separate
default profile remained usable and retained its database and YAML through
a damaged registration. The reinstalled .NET 3.0.4 Flatpak reopened both
transfer rows. The [GNOME procedure](../tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
produced `artifacts/rust/prototype/52b44ec/gnome-ordinary-import/result.json`
(SHA-256 `d425526540282a96d27952c390275fa70d4992b698f1498010819484b513dd27`).

The separate first-run GNOME trial passed with a fresh explicitly selected
profile, including toggling its login entry on and off, a bidirectional
transfer and a normal Quit. Its receipt is
`artifacts/rust/prototype/52b44ec/gnome-independent-profile/result.json`
(SHA-256 `4004abaf42548dc9a6856d55ee0d4e7b070ee18d53d2d213d2aa5d85225694c3`).
The packaged worker recovered the same asset ID and album across all five
accepted-upload cases against a disposable Immich 3.4.2 server
(`artifacts/rust/prototype/52b44ec/accepted-upload-real-immich/result.json`,
SHA-256 `6d3ddb1f27ca40d769dd9079b7af8450afe1fc6fb423806987a5e700470de10c`).

The matching Windows archive is
`artifacts/rust/prototype/52b44ec/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `60f7bd81bf5a0d6d166564b01f321bab6b454d1440838a39c8a1158b4f9f6323`).
On the local 2048 MiB Windows Server 2025 x64 VM, the ordinary launch showed
the original WPF transfer time and one unchanged file. Two foreground
activations preserved the original window and watcher. Enabling startup
created a real Windows Startup shortcut bound to the import receipt. The
test read its command line through the Shell and disabling startup removed
the shortcut. With the destination moved aside, both a normal launch and
the login command displayed a visible error. An explicitly selected separate
profile remained usable. Restoring the import receipt in the destination and choosing
**Try again** reopened the WPF state in the same process. No empty default
profile was created and the guest shut down normally. The
[Windows test and host replay](../tools/rust-qa/prototype/shipping-handover/windows/README.md#ordinary-launch-after-a-manual-profile-import)
produced `artifacts/rust/local-windows-server-2025-x64/20261201/ordinary-launch-52b44ec/verified.json`
(SHA-256 `9aa726b008bc6669e59d1bdd79325cbc7b45f4fde9fc80eed084d30d71fc90c6`).

The workspace passed 380 tests. All four opt-in HTTPS tests also passed
with the workspace test binary. The desktop passed its eight unit tests.
The [hosted assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46542722571)
reported failures for Linux x64, Linux ARM64 and Windows ARM64 before any
job step ran. Those jobs supplied no platform results for this revision.
The independent source review confirmed the selection, private directory
handles, secondary activation and new login binding. Two limits remain.
An older login entry with only a path cannot identify its former import if
the registration is unreadable and another valid profile occupies that path.
Startup waits for the filesystem and installed-application check before the
first window appears.

At `52b44ec` the initial import used the explicit worker command after the
.NET installation was retired. The foreground import is covered in the
[newer desktop trial](#first-net-import-through-the-desktop). ARM desktop
evidence and installer-managed cutover remain open for the full candidate.

### Keeping the .NET and Rust daily logs in the same folder

The `5586e83` prototype writes external file logs as
`immich-folder-watch-rust-YYYYMMDD.log`. The released .NET desktop can
already have written `immich-folder-watch-YYYYMMDD.log` that day. Both
sets of files remain visible in the selected directory. The private Rust
activity history retains its existing names and format.

On the preceding `11351e8` Windows build, the imported editor showed the
history after MSI removal. Switching the same profile to relative file
logging then fell back to the private history because that day's .NET file
already existed. The offline NTFS observation is
`artifacts/rust/local-windows-server-2025-x64/20261201/open-logs-01/collision.json`
(SHA-256 `4420163c1c2fadc2f8ceddb6222cdd918429fc2d84f01a20b033469ff6bba928`).
The signed .NET Flatpak reproduced the same collision under GNOME in
`artifacts/rust/prototype/11351e8/gnome-import-file-logs-baseline/result.json`
(SHA-256 `7f60942087cdae957b1ab491a8c601ad62504317847a1d8d87ec84906dcb4fdc`).

The Linux package is
`artifacts/rust/prototype/5586e83/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `910294cf4d7c65846bf31aadb4cff5794fa653173adc07acf5908cfd563057c8`).
The signed .NET 3.0.4 Flatpak wrote a 2,602-byte daily log in its configured
relative folder. The Rust GUI opened the imported profile twice, uploaded
one new photo and kept both mappings. Its new daily log was 774 bytes after
the checkpoint. The original .NET file retained its inode and SHA-256.
The reinstalled .NET desktop read the returned checkpoint. The final hashes
of both files also matched the preserved copy of the retired donor.
[GNOME switch procedure](../tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net).
The receipt is `artifacts/rust/prototype/5586e83/gnome-import-file-logs-02/result.json`
(SHA-256 `6d052800758812ae83137ddbd8da4ac3efdd035963bd3bb6f58b533829326833`).
The GNOME Wayland history and GNOME Files tests passed with this package
(`artifacts/rust/prototype/5586e83/gnome-logs/result.json`, SHA-256
`95cc1fdcd1e92b28e5513b710ace2ed98f428cacf5005a6d1569868a9e36eb4c`).
The packaged worker recovered the existing asset and album in all five
real Immich 3.4.2 cases
(`artifacts/rust/prototype/5586e83/accepted-upload-real-immich/result.json`,
SHA-256 `2d638170d76dfb5f6d1fe45989fa662675d19e0f4d66ca4065be91d939b119a3`).
The workspace passed 379 tests, including preservation of a foreign file
and a hard link occupying the new Rust log name. All four opt-in HTTPS
tests passed separately.

The matching Windows package is
`artifacts/rust/prototype/5586e83/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `027f8e29bd41277be3fd82c5bff050681283bfd2de5bcdde39ce5937f107dfc1`).
On the local 2048 MiB Windows Server 2025 x64 VM, the imported profile
showed the previous upload entry after removal of the MSI event source.
Explorer opened the original .NET configuration's `logs` directory for
the imported profile and `active\logs` for a separate portable profile.
The three editor processes kept their watchers during each action and
quit normally. The actual 2,232-byte WPF daily file kept its NTFS file ID
and SHA-256. A distinct Rust file contained the new entries. The first
host supervisor exited on SIGTERM before it produced a complete result.
The same test DVD passed on a fresh overlay, including ACPI shutdown and
release of the guest slot. The independently replayed Windows result is
`artifacts/rust/local-windows-server-2025-x64/20261201/open-logs-5586e83/verified.json`
(SHA-256 `ca0ee28e9a7b75a36185b2432b1883daa93b0eb1a394047ffe5933c1c97ceaa7`).
[Windows test procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#open-the-saved-log-destination-on-windows).

Both archives support a manual switch from a retired .NET installation.
Installer-driven profile migration and the release-candidate platform
matrix remain open.

### Opening the saved log destination

The `11351e8` prototype reads the saved logging target when the user
chooses **Open logs**. Relative file logging paths resolve against the same
configuration directory used by the worker. Journal logging on GNOME and
an unavailable Windows event source show saved worker activity together
with current desktop messages. The private history contains up to 120
complete lines and 256 KiB. No database or writer lock is needed to read it.
[Operator guide](rust/prototype.md).

On GNOME Shell 51.1 Wayland, a first editor uploaded a synthetic photo and
quit. The reopened editor displayed the exact timestamped upload entry from
the prior process. An edited, unsaved API URL, the saved YAML and the running
watcher all survived the click. A third launch opened a saved relative log
directory in GNOME Files. Its D-Bus service reported the expected directory
URI. The preceding `7599ce2` GUI had failed the same history assertion.
The native GUI result is `artifacts/rust/prototype/11351e8/gnome-logs/result.json`
(SHA-256 `3b97cdb96195f6e52daab17287a027e2b4aea554f1b9bf9f3a23815ba14acaf4`).
The tested Linux archive is
`artifacts/rust/prototype/11351e8/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `4dc76f3e6627b165e21f420746a23572c595e98abfb7139492219027d58cb176`).

The same Linux package passed the signed .NET 3.0.4 Flatpak switch, two
GNOME launches and return to .NET. It also repeated all five accepted-upload
cases against Immich 3.4.2. The receipts are
`artifacts/rust/prototype/11351e8/gnome-import/result.json`
(SHA-256 `27ed3055bccf11d4e3c7e2f7057b23318b51d3a253438fc3315e3d95d57cf548`)
and `artifacts/rust/prototype/11351e8/accepted-upload-real-immich/result.json`
(SHA-256 `0296b71079f00877f1406962c9e8421cc713c6d86e8e07fa6510899f7a51cf1b`).
The Ubuntu x64 VM also passed the server-accepted upload cold-boot trial
with this archive. Its receipt is
`artifacts/rust/prototype/11351e8/linux-x64/import-powercut-5ms8ul28/result.json`
(SHA-256 `947f0fc8f29cebb21677b497aa3e02c89d3685715a59d9659db5e5ba70fa7768`).
The local Windows x64 VM passed the matching two-boot trial with the
`11351e8` ZIP (SHA-256 `9cad8b17c75a93af8bb61215d8378a967c6858d9fa991c3e559faca30d25d565`).
The repeated upload matched the host's first asset. The next two scans sent
zero originals. An earlier attempt to bind the synthetic peer's port on
reboot failed before a request. The successful replay used the same frozen
disk and recovery DVD in a fresh guest overlay. Its receipt is
`artifacts/rust/local-windows-server-2025-x64/20261201/accepted-before-mapping-11351e8/verified.json`
(SHA-256 `74f5ac8a6ef4f378f27b1d1511b5347bb24cf84aa8386f3c216e7bd67fc12a8b`).
The native workspace passed 377 tests. The four opt-in HTTPS tests and
eight desktop tests passed separately. Clippy passed for the worker and GUI.
The ordinary GNOME editor also passed live settings changes, failed apply
and recovery, upload and download progress, background watching, restart,
notifications and German localization. The first run recorded all checks
before its outer process received SIGTERM during cleanup. The repeat exited
successfully. Its result is
`artifacts/rust/prototype/11351e8/gnome-sync-regression-02/result.json`
(SHA-256 `e0418d289e3009a61aaa957a79cd933f0d3aa8b5d94b829a6ab706d7f3f24ce1`).

### Recovering an upload accepted before its local mapping

The resumed `M-RUST-IMPLEMENTATION-20261114` goal continues from the two
confirmed post-checkpoint cuts at `c78ba4b`. The `7599ce2` prototype also
retries a successful upload whose response omitted the ID needed for its
album. The previous `5418da6` worker stopped after that response. The
shipping .NET 3.0.4 client repeated the same original, accepted the ID in
the second response and assigned the album once. The signed-client receipt
is `artifacts/rust/prototype/accepted-upload-retry-signed-oracle/result.json`
(SHA-256 `8a76d3c183e6f10dc1ce61fa21ecd1c23d84e5c2fdc22c64020c699b7269f544`).

The Linux archive is
`artifacts/rust/prototype/7599ce2/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `df073f60ca4991e493d4f1b36302debaaf2d40660406386310598e8019153013`).
The pinned Immich 3.4.2 server accepted each complete original before the
test killed the ordinary worker. A fresh process posted identical bytes and
received HTTP 200 with the original asset ID. The server contained exactly
one matching photo and its requested album membership. The next scan sent
zero uploads. This passed in all three modes and with delete-after-upload.
A fifth case kept the watcher running and omitted the first reply's ID. It
kept the local original and prior database state until it recovered the ID,
completed the album assignment and verified the original. The result is
`artifacts/rust/prototype/7599ce2/accepted-upload-real-immich/result.json`
(SHA-256 `ff5ce4eefa9c609678fbe3f6e8596eae18383a928797c55e2e57f8d4863fb59d`).
[Real-server procedure](../tools/rust-qa/prototype/README.md#retrying-an-upload-already-accepted-by-immich).

The extracted desktop also passed the signed Flatpak import and return under
GNOME Shell 51.1 on Wayland. Two GUI launches recognized the old and new
photos with zero duplicate uploads. Its result is
`artifacts/rust/prototype/7599ce2/gnome-import/result.json`
(SHA-256 `2d7bc0bb2be5e2e828a7ce2dc5333a3d443895c8dcebb89f7a5806018e26b45f`).
The native Rust workspace passed 373 tests and the four opt-in HTTPS tests
passed separately. Clippy passed for the product crate.

The local Ubuntu x64 VM imported the signed Flatpak donor with its registry
and destination on separate ext4 disks. The host retained the complete new
original and withheld the first HTTP response, then stopped QEMU. Before the
next worker started, the old .NET mapping and clock were still the only
transfer state. The repeated multipart request matched the complete original
and its metadata. The host-owned test peer returned the same ID as a
duplicate. The next restart found two unchanged photos and sent zero upload
or deletion requests. The native result is
`artifacts/rust/prototype/7599ce2/linux-x64/import-powercut-i76qx66c/result.json`
(SHA-256 `e442a2875cd59004bc73d469e62004250b4dfb1012b4dd99a4b810ba0f6a0ec6`).
[Cold-boot procedure](../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md#upload-accepted-before-its-local-mapping).

The corresponding Windows archive is
`artifacts/rust/prototype/7599ce2/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `97130eaa52bb179d0e89ba07d2d88d44570025d223eeaf3f111c7dc5e8d2933b`).
On the local Windows Server 2025 x64 VM the host accepted all 68 bytes of
the new photo, withheld HTTP 201 and cut power. The cold NTFS profile still
had the shipping WPF mapping and account clock. The host received the same
photo a second time and returned its original ID as a duplicate. The next
two scans found both photos unchanged. The GUI exited normally. Its separate
empty multipart permission probe contained zero photo bytes. The two
same-process missing-ID controls also passed, with cleanup enabled and
disabled. The cleanup case fetched the original before removing the file.
Both guest boots used 2048 MiB. The Windows result is
`artifacts/rust/local-windows-server-2025-x64/20261201/accepted-before-mapping-03/verified.json`
(SHA-256 `61006129323b7f3f7cfd233831322de1bc7f0f27a1f3e7dd786c952bb1365727`).
[Windows cold-boot procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#power-loss-after-the-peer-accepts-an-upload-before-the-local-mapping).

### Abrupt guest loss after the installed-profile switch

The portable programs at `5418da6` flush the per-user registry's parent
before reserving the import. Linux publishes the staged directory with one
no-replace rename. On both platforms a retry flushes the visible claim and a
fresh application process flushes the directory containing the imported
profile before using it. The two native guest trials cover abrupt loss after
the import acknowledgement and after a later transfer checkpoint.

The Linux archive is
`artifacts/rust/prototype/5418da6/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `5f8714770c72a4edc30323dc19dcb2254486e831e98b6ed47d88a8d2938fa6d7`).
The extracted application passed the signed .NET 3.0.4 Flatpak switch on
GNOME Shell 51.1 with Wayland. Its first scan recognized one original and
its second launch recognized both photos. The peer received each photo once
across the switch and return to .NET. A separate copy of the retired donor
exercised six directory flush failures. Each failure withheld success. A
healthy retry returned the same claim and directory identity. The previous
`b559a55` worker returned success in the registry-parent control. The new
result is `artifacts/rust/prototype/5418da6/gnome-import/result.json`
(SHA-256 `e89f6c270183e79faa312a496be0fd5513b4a4ea3517b729005bcfa25c9301c3`).
The Linux workspace passed 372 tests and all four opt-in TLS tests passed
separately. Clippy passed for the product and filesystem crates.

The Ubuntu 24.04 x64 guest used separate ext4 filesystems for the per-user
registry and the destination, with a donor created by the signed GNOME
Flatpak. The host killed the running VM after each acknowledgement. Across
three boots the worker reopened the registered destination, refused a second
one, and restored checkpoint `639316745695204858`. Its four SQLite tables
and row IDs matched the live database. The acknowledged account clock, the
two original media identities and both mappings survived. The next scan
reported two unchanged photos and zero uploads. An independent replay matched
the host's acknowledgements with both guest receipts. The native result is
`artifacts/rust/prototype/5418da6/linux-x64/import-powercut-xysj1a61/result.json`
(SHA-256 `05317fc1283d89a2c036e49deefb3ba5a53fc01b052821c6a91f950a2b326430`).
The preliminary guest exited before import because its Flatpak inventory
failed. The passing run used the installed Ubuntu packages and a private
D-Bus session. [Linux cold-boot procedure](../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md).

The Windows ZIP is
`artifacts/rust/prototype/5418da6/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `7ade8e3c4be61d8c18e04083da49cf89f27aa62d957e396af6ca8a8f317f5b2c`).
On the local Windows Server 2025 x64 VM with 2048 MiB RAM, the host stopped
QEMU after the successful import and again after the first new upload and
checkpoint. The third boot reopened checkpoint `639316747790252066` with
its original profile ID, YAML and database digests. The retained .NET files
and both photos kept their NTFS identities and contents. Two scans and a
normal editor launch sent zero repeat uploads. On the third boot Windows
Recovery offered Continue, which resumed the normal OS boot. The editor
quit normally and the guest shut down. Independent replay of the three boot receipts and two
cut records passed. The native result is
`artifacts/rust/local-windows-server-2025-x64/20261130/installed-profile-powercut-01/verified.json`
(SHA-256 `8329d571f9201b44d1f60eeeb949fa85bd8e1e11d471eef0c0396657556951ee`).
[Windows cold-boot procedure](../tools/rust-qa/prototype/shipping-handover/windows/README.md#power-loss-after-the-acknowledged-import-and-the-first-rust-transfer).

Both tested interruption points passed on both x64 platforms. The subsequent
server-accepted upload case is recorded above. Automatic installer migration
and the wider release-candidate checks remain open.

The Windows builds for the two packaged executables passed on GitHub at
`5418da6`; the runtime trials ran locally. The initial x64 combined and tray
compiler checks rejected the old filesystem source digests. Both offline
resolutions reproduced the updated indexes at `3801795`.
[Source comparison](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index).
An auxiliary ARM64 feasibility build reported existing Windows-only
`unused_mut` diagnostics in `profile.rs` and `activity.rs`.

### Installed-profile switch on x64

The Linux x64 package at `b559a55` is
`artifacts/rust/prototype/b559a55/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `df09c4baea75b4e391c9fcdfecef38b98f4fbc7393fa2ebfac804e506f5dbdbd`).
The signed .NET 3.0.4 Flatpak created the test database and uploaded the first
photo. After normal Quit and uninstall, the packaged GNOME Wayland application
used the byte-identical YAML, its relative media path, the existing mapping
and the account clock. It uploaded the second photo once. A second GUI launch
and the return of the post-transfer checkpoint to the reinstalled Flatpak
produced zero duplicate uploads. Both asset IDs and the advanced clock survived.
The observer also exercised an interrupted publication, a changed donor and
an old GUI running under a different Flatpak runtime. Its package receipt is
`artifacts/rust/prototype/b559a55/installed-profile-gnome/verified.json`
(SHA-256 `7ae7d3f079ce23e4696256e23566f0024f75c0f091d77abb2af5995f45f1df2a`).

The native Linux workspace passed 371 tests. The four opt-in HTTPS tests
passed separately with the compiled native HTTP test binary. The ordinary
private-profile regression trials recorded one upload and one download with
zero repeats after restart. Independent review of `b559a55` found no remaining
blocker for the manual x64 switch while the previous package stays uninstalled.
The packaged Linux worker refused a configured profile with a missing or
quarantined database, an unsafe destination ancestor, and a later attempt to
watch its retained settings directory. The negative-suite receipt is
`artifacts/rust/prototype/b559a55/installed-profile-gnome-guard-tests/verified.json`
(SHA-256 `f8cb0f192e9a192c336d3aa980e8a9c469b3e36169ae0e5d8e07c3b4d97cb21f`).

The Windows x64 ZIP is
`artifacts/rust/prototype/b559a55/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `1dc47565c1412368123b627f8587f950a00b15bdbbf27b1e8275217f1c0ba542`).
The installed WPF 3.0.4 application on the local Windows Server 2025 x64 VM
created its own state and uploaded one original. Rust refused admission
until MSI removal. The packaged Rust worker uploaded zero, one and zero
photos in its three scans. The ordinary packaged editor opened and quit
under the standard user. The original source bytes and NTFS identities
survived. The original MSI reinstalled successfully. WPF opened the current
checkpoint, retained both mappings and uploaded one additional test photo
with zero duplicate transfers. The VM shut down and released its 2048 MiB.
The native receipt is
`artifacts/rust/local-windows-server-2025-x64/20261130/installed-profile-import-02/verified.json`
(SHA-256 `2921ce3dc8daa3763391180e203a2c93764a7123aedd45c281bc0017b98acb83`).

Both archives include the instructions from `e080a3d`. The manual prototype
switch on these two platforms is verified. Automatic installed-package
upgrade, repair and the remaining native release-candidate checks stay open.
[Operator procedure](rust/prototype.md#switch-from-the-installed-net-application).

### Portable profile protection at `16f8c53`

The Windows x64 package is
`artifacts/rust/prototype/16f8c53/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `6ab0cea1385926c9231c088fa9ad5775ce5e5a39768efae3e96f156babc3956e`).
On the local Windows Server 2025 x64 VM with 2048 MiB RAM, the standard user
expanded the ZIP, verified its checksums and opened the editor. The second
launch and Quit exited normally and the saved default profile reopened.
The installed data folder and tested aliases, including NTFS junctions,
were protected before profile creation. Inspection reported one folder from
a synthetic active WAL profile and preserved the original files and their IDs.
The package and guard observations are in
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-16f8c53/{ordinary-package,profile-guard}/guest.json`.
All 16 native worker test groups passed on the same guest, including an
upload and a download with zero duplicate transfers after restart, live
file changes, album updates, retry handling and Stop during an unanswered
status ping. See `product/guest.json` alongside the package observations.
The guest shut down normally and released the shared VM slot. The consolidated
Windows `verified.json` has SHA-256
`e0418289bf71453313afabd1aade4dbc2f02f814a083ae23751f939588ef3179`.

The Linux x64 package is
`artifacts/rust/prototype/16f8c53/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `56e5f05dfe55a2d1e3c69885e9569d20147fc0df0e47c4bac7924a1cd61e5708`).
On GNOME Wayland, a user selected a folder in the native chooser, applied
the connection and uploaded a 378-byte PNG to an isolated Immich 3.4.2
server. Relaunching the packaged editor recovered the folder and last sync
time with exactly one asset on the server. Both processes quit normally.
The packaged worker's two-way trial completed an upload and a download,
preserved both originals after an incomplete inventory, and repeated
neither transfer after restart. An orderly Stop and EOF each preserved a
newly arrived photo. A Stop also completed during an unanswered status ping.

The corrected protection passed on a casefold-enabled tmpfs, including
the origin of a mount inside each protected profile. The signed Flatpak
3.0.4 read back both mappings after the controlled handover using this
packaged worker. The Linux native receipt is
`artifacts/rust/prototype/16f8c53/native-tests/verified.json`
(SHA-256 `18ffa33774485b08097a5a4d8272b975039b1303b94760c2fb6ba08df470eb99`).
The Linux workspace passed 366 tests. Its separately exercised native HTTPS
test binary matched the rebuilt executable byte for byte across the
Linux-only directory change. All four private TLS cases passed.
[First launch and known limits](rust/prototype.md).

The complete Windows CodeQL configuration for the package revision
extracted all 174 files and reported zero alerts. The Linux configuration
reported the two previously deferred Digest proxy findings and zero SQLite
cleartext-storage alerts. It extracted 173 of 174 files successfully.
The remaining diagnostic was a macro expansion in the Windows-only
junction test helper. The follow-up places the respective test functions
under their platform attributes. Both Linux profile-location unit tests
passed. The new extraction result is pending.
[Full CodeQL run for the package revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46502873741).

### Read-only inspection before a profile handover

The normal worker now checks the selected location before creating a private
profile. The Linux x64 CLI refused missing and empty XDG and Flatpak data
directories and descendants reached through symbolic links or bind mounts.
The original YAML retained its inode and bytes, and a private sibling
started normally for each layout.
[Ordinary startup trial](../tools/rust-qa/prototype/linux_profile_location.py).

Review found two other ways of reaching these directories on Linux.
The regression trial reproduced creation through an alternate case spelling on
a casefold-enabled tmpfs and through the original location of a subtree mounted
inside the protected directory. The corrected worker checks directory identities
and mount origins before creating the first missing component.

The worker now accepts an explicitly selected .NET test directory with
`inspect-legacy DIRECTORY`. It reads the bounded YAML through the original
file handle and reports the number of configured folders and occupied
database names. The command runs before private profile setup.
The Linux x64 CLI trial observed all four original files beside an active
SQLite WAL writer, including the WAL and SHM. Their contents and identities
matched after the inspection. Closing the writer left two files. The trial
also covered missing, malformed, lossy and hard-linked settings.
[Command and output](rust/prototype.md#inspect-a-net-test-profile).

The signed .NET 3.0.4 Flatpak created a second synthetic profile with one
upload. The debug worker inspected it after Quit. The controlled handover
then performed zero transfers on the first Rust scan, uploaded one new
original on the next scan and returned both mappings to the signed desktop.
The result is `artifacts/rust/prototype-profile-inspection/shipping-desktop-02/result.json`
(SHA-256 `b5d3ed056ea852458dece7517b3bf451b0fa2d30a2e3a244c8bf98cc1b8c18e8`).
Installed-profile writer admission remains open.

### Native packages at `286048c`

In this revision, an orderly Stop or Quit makes a final local inventory of
the `uploadNew` folders. After reopening the same profile the worker uploads
a verified arrival once. A file first added during downtime stays part of
the startup baseline. The disposable Linux trial also removed a configured
folder before Stop. The worker reported the unavailable source and still
resumed the good source's upload. The Linux workspace passed 362 tests
and four separately invoked HTTPS tests passed with the private trust fixtures.
[First launch and folder settings](rust/prototype.md) ·
[Final inventory and restart trial](../tools/rust-qa/prototype/upload_new_final_inventory.py).

| Platform | Archive under `artifacts/rust/prototype/286048c/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `68b76229a06181c97dce26231bf5e557cd47a101a274c28ecec2def731b6b5c6` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `50ac75928a77916036f6a8e72ccab6b6e33c2e25a33d5d87129547d68d4ef5bd` |

A standard user extracted the ZIP on the local Windows Server 2025 x64 VM
with 2048 MiB RAM. The editor opened its default profile, handled a second
launch and quit normally. All 15 worker groups passed, including the
independently repeated album suite with its updated expectation for a
refused NTFS junction. All 14 album cases preserved the expected files and
server state. The pending-original trial recorded one upload after each
kind of orderly stop. The disconnected album arrived after 10.099 seconds,
and two album polls left a 28-second local batch due at 28.797 seconds.
The English and German editors held one open local failure across the
album poll and cleared it when the same watcher uploaded the corrected file.
The guest shut down normally and released its slot. The Windows record is
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-286048c/verified.json`
(SHA-256 `aab0e1545970ea5cf260c1f38ad007af6b0c0b5c36ed75f981b10fdf6c4521c1`).

On GNOME 51.1 Wayland, a new photo arrived in the 17th source after the
last scan. The user selected Stop and the editor confirmed it in 0.725
seconds. The private peer received the original once across two subsequent
starts. A second photo created after the editor confirmed Stop stayed
local. The original configuration and single SQLite mapping survived Quit.
The native record is `artifacts/rust/prototype/286048c/gnome-qualification/verification.json`
(SHA-256 `e14e52d644ef08d8f9f9ac242087845f6dbf7321965458bf99aca761e43577bd`).

Against isolated Immich 3.4.2, two receiving profiles downloaded identical
originals from one upload. Realtime delivery took 1.008 seconds from upload
start. With a scoped key and a 120-second local batch, the download arrived
10.774 seconds after the initial album inventory. The restart retained a
single asset. Removing it from the test album preserved the server original.
Moving it to the Immich trash left a recoverable original. The combined
Linux record is `artifacts/rust/prototype/286048c/linux-verification.json`
(SHA-256 `2ce7a268eef9b188c6eded327d01674a02bbbebf8a246c1d345aa7cbf63d02bf`).

The original album suite expected every Stop to succeed. Its intentional
symlink outside a source now produces the final-inventory error. The updated
fixture checks the exact refusal, source, two complete mapping rows, file
identities and original bytes. All 14 default Linux album cases and the
separate depth-limit case passed against the same executable.
[Album safety trial](../tools/rust-qa/prototype/album_unassign.py).

Use synthetic media with a separate test account and prototype profile. A
local deletion outside the 256 held files per source preserves the Immich
original. A permanently purged remote asset returning HTTP 404 preserves
its local copy. Installed-profile migration, ARM and the remaining desktop
and release-candidate checks are open. [Known limits](rust/prototype.md#prototype-limitations).

On the binary revision, both CodeQL configurations listed all 172 expected
Rust source files and verified their bytes against Git. They reported 171
files extracted successfully and one extraction error at the worker's
Tokio `select!` macro. The earlier portable version showed the same error.
Both targets also reported two cleartext-storage alerts on the SQLite
read queries used to compare original and backed-up rows. These need
separate review. The previous decision covers only the two additional
Linux HTTP Digest proxy findings.
[CodeQL run for the prototype](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46494616305).

### Native packages at `14ffc19`

Extract the entire archive and open `immich-folder-watch.exe` on Windows or
`immich-folder-watch` on GNOME. The worker must stay beside the desktop
executable. Use a separate test account and synthetic photos.
[First launch and folder modes](rust/prototype.md).

| Platform | Archive under `artifacts/rust/prototype/14ffc19/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `3143e1b43f1c20ed78b2ae5e822eec51d40d29e0105000e5fd2af52ab0d1fab6` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `0853233607d5793173eab71a21f38608016bc33ef9a6bbdbeee8692744b0dabf` |

With an idle 120-second local batch, an album now gets a ten-second poll
even when the API key cannot connect to the realtime service. Two packaged
Linux watchers received the same PNG from an isolated Immich 3.4.2 instance.
The realtime watcher received it 1.463 seconds after the upload started.
The scoped-key watcher received it 10.861 seconds after its initial album
inventory. The signed .NET 3.0.4 Flatpak also queried a disconnected album
at ten seconds. An album-only pass preserves pending local uploads, their
batch deadline and any unresolved local errors. Native file events can
still start an earlier full scan.
[Rust and .NET comparisons](rust/acceptance.md#remote-album-polling-on-a-long-local-batch-interval).

The Ubuntu-built editor and worker ran in three private GNOME Shell 51.1
Wayland sessions. The editor uploaded a synthetic PNG through the ordinary
folder chooser and reopened the same unique original after restarting. Both
languages displayed a rejected local upload through the next album poll.
Correcting the file cleared the error on the same worker. Tray, autostart,
notifications and both transfer directions also passed. All 16 packaged
worker test groups passed. The Linux workspace passed 360 tests, the
separate TLS fixtures four more and the desktop seven unit tests.
The receipt is `artifacts/rust/prototype/14ffc19/linux-verification.json`
(SHA-256 `a275d904351d006c036cf75f3fa21d46fdbf59b1e1f866caaf94e7ab6e0dffeb`).

A local deletion outside the 256 held files per source leaves the Immich
original intact. The packaged Linux worker preserved row 257 and the active
asset through two full inventories after that unobserved unlink. A permanently
purged remote asset returning HTTP 404 keeps its local original and mapping.
Migration of an installed profile and full release-candidate qualification
remain open. [Prototype limits](rust/prototype.md#prototype-limitations).

On this revision a new `uploadNew` photo can miss the next restart if the
worker stops before it first inventories the file. On the 17th source with a
120-second interval, the Linux package left the local file intact but
uploaded it zero times after either an explicit Stop or end of input. A
control photo added while the restarted watcher was running uploaded once.
When testing this build, wait until the overview shows the transfer before
quitting. A subsequent Linux development worker performed a final local
inventory and sent the surviving file exactly once across two restarts.
Changing an original during downtime excluded it. Detaching one of two
periodic sources produced a path-specific Stop error and preserved the
healthy source's new file. [Shutdown fixture](../tools/rust-qa/prototype/upload_new_final_inventory.py).

### Native packages at `660cb1d`

Extract the entire archive and launch the desktop executable as a normal user.
Both local packages contain the worker, notices, instructions and compiler
receipts for `660cb1df9a72e54da937725585012669216bf88d`.

| Platform | Archive under `artifacts/rust/prototype/660cb1d/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `0eba8a74828ca15cf5ab88e7bd3697028d90bf62642b080f5e701e3656bc7a6c` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `78263b092c7ddf4015794e15db67d471a6cadc61a29fb4b6872697109a9c26a7` |

The editor clears permission results after a change to the URL, key, HTTP
policy or permissions required by the folders. It accepts edits during a
read-only connection check. A saved check with an outdated configuration
revision made zero TCP connections. The current revision reached the peer
and returned all ten rows.

On GNOME Shell 51.1 with Wayland, the ordinary packaged editor opened
the native folder chooser and uploaded a synthetic PNG to an isolated
Immich 3.4.2 instance. After a normal restart the same single original
was byte-identical. Four independent desktop sessions covered this journey,
tray and autostart, permissions and startup settings. The packaged worker
passed 14 scenarios, including the real server. The Linux workspace passed
360 tests, the private TLS fixtures four more and the desktop six unit tests.
The receipt is `artifacts/rust/prototype/660cb1d/linux-verification.json`
(SHA-256 `d9cffa89f8b93124324c505da976cfee2b256921a4e52ebd831149fd62c3a40f`).

On the local Windows Server 2025 x64 VM with 2048 MiB RAM, the native editor
cleared the previous result when the API key changed during a live permission
check. The private peer observed both drafts. After the delayed response,
the editor still showed that the new key needed checking, and a fresh check
reported the new key's rejection. The active watcher kept its PID and the YAML
kept its original hash. Both interactive GUI sessions exited normally.
All 13 guest worker test groups passed, including a 257-photo folder, restart
with pending uploads and both sides of the saved-revision check. All 14
native watcher tests passed. A standard user verified the unpacked ZIP,
opened the default profile twice and quit normally. The VM shut down and
released its slot. The Windows receipt is
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-660cb1d/verified.json`
(SHA-256 `18cf9d8b32b47d938c5df193198d42476440f5d6836f515b3acb559b43ab0543`).

Use synthetic media and a separate test account. The prototype retains the
remote original after a local deletion outside its 256 held observations per
source. In the other direction, a permanently deleted asset that returns
HTTP 404 retains its local original and mapping. Separate single-album
trials on Windows and Linux verified the file identity, bytes, full SQLite
row and account clock after this refusal. With scoped credentials on Immich 3.4.2, remote
changes can wait for the configured batch interval. Migration of an installed
profile and the broader platform matrix remain release-candidate work.
[Launch instructions and known limits](rust/prototype.md) ·
[Permission results](rust/acceptance.md#permission-results-in-the-x64-prototype-editor) ·
[Purged asset trial](../tools/rust-qa/prototype/purged_asset.py).

### Native packages at `9c115b9`

The new source revision `9c115b9` checks an existing photo's identity and
active Immich original before following a same-folder rename beyond the
256 open-file limit. On Linux the 257th photo kept its original SQLite
row on tmpfs and Btrfs, with no upload or album change. The portable
desktop also retains the cleanup preference when changing a folder to
sync and back. The primary desktop process now checks the stable project
release at startup against the .NET 3.0.4 baseline.

The Ubuntu-built [GNOME desktop and worker](rust/prototype.md) are in
`artifacts/rust/prototype/9c115b9/linux-x64/immich-folder-watch-linux-x64.tar.gz`
(SHA-256 `2d9ec45a5db248d845327c05c8ed36beaad6fab8f6f5348b8b780026280dad21`).
The binaries come from `9c115b9`, and the included guide is pinned to
`6d1564f`. The native GNOME Wayland test selected the folder, applied the
settings and verified a single byte-identical original against an isolated
Immich 3.4.2 server after restart. The full Linux workspace passed 360
regular tests, four private TLS tests and five separate desktop unit tests.
The packaged worker passed eleven existing scenarios, the large-folder
controls on both filesystems and the real-server worker test. Three fresh
GNOME Wayland sessions verified the ordinary upload journey, background
controls and the two startup/settings changes. The Linux verification
record is `artifacts/rust/prototype/9c115b9/linux-verification.json`
(SHA-256 `66cd77709238c25bd3caf1a3cabebf3d8544165548dc5e1607557b70cb640099`).

The local Windows x64 package is
`artifacts/rust/prototype/9c115b9/windows-x64/immich-folder-watch-windows-x64.zip`
(SHA-256 `97146e3da74aab5d82a8700463bcc5030b30c33c3c2f6adb4f1adc81c3ebb974`).
The offline Server 2025 Desktop Experience guest ran with 2048 MiB.
On its NTFS volume the worker followed the rename of the 257th photo in
the watched root. It kept the same asset ID and row with a single read
of the active original. A wrong remote body retained the old row, and
an independent byte-identical copy received a new row. All 13 guest
worker checks and all 14 native watcher tests passed. A standard account
verified the ZIP contents, opened the ordinary editor, reopened the
default profile and quit normally. The primary desktop attempted one
release check at a private refusing proxy. A secondary launch added
none. The VM shut down through ACPI and released its guest slot.
The Windows verification record is
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-9c115b9/verified.json`
(SHA-256 `9460b0e6eb2281c78988b13a99a100bbca3a212f02da084898686d26bb7ab4c6`).

Use an isolated Immich account and synthetic media for both archives.
Automatic trash propagation after a local deletion still requires one
of the 256 held observations. Additional rename observations cover the
same folder and album while monitoring. Overlapping sources, complex
NTFS event sequences or multiple album memberships can keep the old
mapping. Existing-profile installation and the remaining native targets
belong to the release candidate. The desktop's last permission report
describes the draft from the previous check. Apply checks the current draft.
[Start and test the prototype](rust/prototype.md).

## Earlier x64 packages at `245af6b`

Extract the whole archive and start the desktop as your normal user.
For the first test use an isolated Immich account and a folder of synthetic
photos. The desktop creates a separate private profile.

| Desktop | Local archive under `artifacts/rust/prototype/245af6b/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `75afa791ac56c5dd98a0210ce674e843f4d865d5b2ef7b3d1169af49762212a8` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `89df412c9e90055a7389970ed3fd3f40c8c6e8e09d3606f8950b91fcda06090a` |

At `245af6b` both native x64 workers resumed pending `uploadNew` files
after normal Stop and after a temporary HTTP 503. With the batch size
set to one, the server received all four observed arrivals exactly once.
Replacements made while the watcher was stopped stayed local. Files
finished during the running watch kept their updated contents through
restart. The original startup file stayed local in all four trials.
[User guide](rust/prototype.md) · [Test and exact peer checks](../tools/rust-qa/prototype/upload_new_stop.py).

On GNOME Shell 51.1 with Wayland, the user picked a media folder in the
native dialog and saved the connection to an isolated Immich 3.4.2 server.
The server returned the same single 378-byte original after the desktop
quit and restarted. A separate private desktop verified bidirectional
sync, tray activity, XDG autostart, scan notification and German after
restart. Eleven packaged worker scenarios, the separate real-server
worker run, 356 regular workspace checks and four private TLS tests
passed. The signed 3.0.4 Flatpak also reopened its original database
after the Rust transfer and read both asset IDs. See
`artifacts/rust/prototype/245af6b/linux-verification.json` (SHA-256
`5f9e5aa019cb1a51fd41cc2a029fce79409433e9d45f342f55e86a8b7b2e3b5b`).

On the local Windows Server 2025 Desktop Experience VM, a standard
account exercised the queued upload cases on NTFS. The guest had no
network adapter. Its local HTTP peer observed the expected bytes and
zero uploads of the original startup file. The same worker passed the
ordinary sync, file move, album, settings, native watcher and transfer
progress scenarios. The guest verified the extracted ZIP contents,
opened the ordinary editor and reopened its default profile with the
packaged worker. The GUI quit with exit code zero and the VM released
its 3072 MiB slot. The test receipts and compiler artifact digests are in
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-245af6b/verified.json`
(SHA-256 `bb9bd67ea061931c79434548c88f0b9de19c170339e18198806c9cd977e810d2`).

Updates are checked manually. In a large two-way source, the worker can
follow local renames and deletions for up to 256 mapped files at a time.
An unconfirmed local change can leave a copy on the server. Use a private
test profile for this portable build. Installed upgrades, the remaining
native platforms and the final integration review belong to the release
candidate.

## Earlier x64 packages at `4807f00`

These earlier portable desktop packages contain the GUI and worker from
`4807f00`. Extract the whole archive, open the desktop as your normal
user and use a synthetic media folder and an isolated Immich account.
[First launch and the three sync modes](rust/prototype.md).

| Desktop | Local archive under `artifacts/rust/prototype/4807f00/` | SHA-256 |
| --- | --- | --- |
| Windows x64 | `windows-x64/immich-folder-watch-windows-x64.zip` | `f1cd09f90f1ef539b0d85dfe1d362c8e3d2406d81955b36a382462c7c40e28aa` |
| Linux x64 with GNOME | `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `0728d27db060068932812872ae5619bb1aff833b29286ef1a9c800d81270047c` |

The GNOME Wayland test selected a folder in the native dialog and applied
the connection to a real isolated Immich 3.4.2 server. After Quit and a
fresh desktop start, the server returned the same single 378-byte original.
Ten additional scenarios exercised the packaged Ubuntu worker, including
upload, two-way sync, file moves, album membership, the native watcher
and settings changes. A separate real-server worker run verified transfer
contents in both directions, realtime delivery, recoverable deletion and
retention of an inbox file when the test key could not read the original.
The GNOME desktop also verified autostart, background tray status, live
settings, desktop notifications and German after restart. See
`gnome-qualification/verification.json`, `packaged-worker-tests/results.json`
and `packaged-worker-tests/immich-server.json` beside the Linux package directory.
On Windows Server 2025 Desktop Experience, a standard account verified the
files inside the ZIP, opened the desktop, reopened its default profile
and quit. The local VM exercised upload and sync, rejected duplicates on
a WAL restart and passed all five stopped-WAL integration tests. Its
receipts are in `artifacts/rust/local-windows-server-2025-x64/20261130/stopped-wal-4807f00/verified.json`.

For `uploadNew` in this build, wait for uploads to finish before stopping
or quitting. A file already pending at shutdown can be treated as an
existing file on the next start. With four observed arrivals and a batch
size of one, the original worker skipped the three remaining files. After
a temporary HTTP 503 it skipped all four. A new file after restart uploaded
normally in both cases. [Normal stop and restart regression](../tools/rust-qa/prototype/upload_new_stop.py).
In large two-way folders the worker
retains observations for up to 256 files per source for local renames
and removals. Beyond that limit some changes can leave a server copy in
place. Update checks are manual. Installed upgrades and remaining native
targets follow this portable prototype.

The subsequent Rust worker keeps observed `uploadNew` candidates in the
original private profile. In native Fedora tests, four files observed at
batch size one reached the peer exactly once across Quit and restart.
Four pending originals also resumed after a temporary HTTP 503. When
three of those files were replaced, rewritten or removed during downtime,
only the unchanged queued original resumed. When their contents changed
while the first watcher was running, it sent the four updated originals.
In every case the pre-existing file stayed local and later arrivals
uploaded normally. The independent review checked profile, account,
source, file identity and inventory boundaries. The separate export of
YAML and SQLite does not carry the private queue.

## Earlier portable x64 prototype with verified inbox cleanup

The earlier `0184a23` [Rust desktop prototype](rust/prototype.md) also
supported all three sync modes. Its desktop could run in the background
and kept the last successful transfer time across restarts.

The Linux x64 archive at
`artifacts/rust/prototype/0184a23/linux-x64/immich-folder-watch-linux-x64.tar.gz`
has SHA-256 `177251c6f86dae34933e662bb2482c306c21e47ce4784bc139365cccf9485cc2`.
Its ELF binaries were built in the native Ubuntu 24.04 x64 userspace and
tested under GNOME Shell 51.1 on Wayland. With the window closed, the
StatusNotifierItem reported a lost and restored connection, a queued upload
and the committed transfer time. GNOME delivered four live tooltip signals.
The desktop reopened with the same worker, and a later restart picked up
the saved German language. In a separate GNOME first launch, the tester
chose a folder in the native dialog and applied a real isolated Immich
3.4.2 account through the editor. After restart the server still had one
asset with the original 378 bytes, and the saved folder and transfer time
matched. The receipt for this run and the separate real-server worker run
is `real-server-regression-02/verification.json` beside the package.

The Windows x64 archive at
`artifacts/rust/prototype/0184a23/windows-x64/immich-folder-watch-windows-x64.zip`
has SHA-256 `4ac40d38afa6e9edc4b9bfe61ab947fab99bea171a0e61c3378c247c3f720cf6`.
The guest verified the unpacked checksums, opened the default profile,
reopened it and quit normally from this ZIP as a standard user.
The local Server 2025 Desktop Experience guest exercised all three modes,
album membership, file moves, settings changes during a transfer and the
nine inbox refusals. The Explorer accessibility button under the pointer
reported queue 0 with the editor open and hidden, 1 during a held upload,
then 0 with a last-sync time matching the SQLite account clock. A separate
visible tooltip window was not observed. GitHub compiled the two Windows
executables. The native product tests ran on the local guest.
The product and ordinary package receipts are in
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-0184a23/`.
Their respective SHA-256 values are
`7768b9825ff3e76991a4cac604f2e3dbcdc53088bf60a5fe11b468ad6b6d2d33`
and `8145e323197334c66cfe3e84aac5a5decbbdc3881b46d5079ec0bdc05ad9ebae`.
The separate UTF-8 capture preserved both complete Explorer titles and
matched the post-upload time to SQLite again. The guest shut down and
released its 3072 MiB slot. The consolidated `verified.json` in that
directory has SHA-256 `1d8dc11a46bcc58af5933e17ad006d61263c57c173ec1ba38100661fe5cd7b47`.

All eleven packaged Linux worker scenarios passed. The real isolated Immich
3.4.2 server verified complete transfer bytes, realtime delivery, recoverable
trash and retention of the upload inbox when the key lacked access to the
original. On the loopback API fixture the worker kept the local file in nine
cases involving absent or padded IDs, missing assets, wrong sizes, different
bytes, mismatched IDs or trash. It removed the file when the same active asset
returned the complete original. A conventional upload with local deletion
disabled continued to support a successful response without an asset ID.
An independent code review also followed all nine refusal paths to their
early returns. On Linux, use completed files for inbox cleanup. A program
holding a writable descriptor can ignore the advisory lock and write between
the last content check and unlink. The nine server cases cover remote
confirmation. Concurrent writers still belong to the filesystem review.

The installed Linux Flatpak and Windows MSI of 3.0.4 each resumed a private
copy after an upload, download, recoverable deletion and byte-preserving
timestamp correction. Each first start downloaded one new 44-byte original.
Each second start retained the same three mappings and account clock. The
original profiles remained intact. On Windows both WPF processes exited via
the real Explorer tray. The Windows handover evidence archive has SHA-256
`f1b7122229b5972bbc0fb62c2284ffafde9e2dc28cd75d68a502a2a55860970f`.
The Linux reports are under `artifacts/rust/prototype/0184a23/end-to-end/`
and the adjacent `linux-x64/gnome/` and `gnome-documents/` directories.
The native Fedora Rust workspace passed 348 default checks and all four
private TLS cases on the same test executable. The retained historical
desktop/worker selection and performance source inventories do not contain
the changed product sources.

For this portable delivery, update checks are manual. If another program
edits the saved settings, use Reload before restarting monitoring. During
a transfer GNOME can show the grant path in progress text. Windows users
can enter the desired album name in the folder editor. The broader
release candidate still requires an installed upgrade, exclusive handover
of existing profiles, rollback after intervening changes, remaining native
target qualifications and independent reviews. Windows ARM64 desktop
tests and other Linux desktops follow the first x64 delivery.

## Installed-profile migration following the portable x64 delivery

The ordinary worker now recognizes a cleanly closed SQLite WAL profile
and an existing WAL with committed transactions. It preserves the original
YAML and database before opening a closed WAL for writing. The editor
reads the saved clock without creating sidecars, including after saving
settings under its existing writer lock. Both `4807f00` portable packages
include this change. [WAL startup and evidence](rust/acceptance.md#opening-the-original-database-after-a-clean-wal-shutdown).

On Fedora x64 the native workspace passed 355 regular tests. The worker
opened a profile whose name contains Unicode, a percent sign and a number
sign. It retained the transfer time and sent one upload across the two
starts. The earlier `0184a23` editor created sidecars when it inspected
the closed WAL. The new editor left both names absent. The worker receipt
at `artifacts/rust/rw03-stopped-wal-x64/worker-special-path.json` has
SHA-256 `96cc4a825c5120a2c1fdeba221d63a20374fec3e6d0a6f1cda438ee207027c7b`.

All four private TLS tests passed separately on the same Fedora test binary.
The frozen Ubuntu 24.04 release worker at `4807f00` also uploaded the original
exactly once, reopened its account clock in both WAL states and retained
the local file on all nine rejected inbox responses. The Fedora test log,
private TLS runs and Ubuntu compiler and worker receipts are identified in
`artifacts/rust/rw03-stopped-wal-x64/verified.json` (SHA-256
`9f6dd4adfa36e0bd1e3c505ea3f1ba96441e27a885d08c60359ca84bba36805f`).

On the local Windows x64 VM the installed WPF image remained launchable
after MSI's initial process check. Holding the verified executable open
in the MSI client excluded new launches of that file through both rollback
and commit. Rollback restored the original file identity and launch worked
after releasing the handle. A successful replacement removed the old
registration. The trial used one registered 3.0.4 WPF executable and a
private successor MSI. The production installer still needs to verify its
installed components and acquire the profile writer before admitting Rust.
[Native MSI observations and archive](../tools/rust-qa/instance/cross-session/transaction/image-sharing.md).

On Linux x64 a signed 3.0.4 Flatpak created its own synthetic database and
uploaded one original. After normal Quit, the test held its deployment
lock, updated the same Flatpak ID and gave the complete profile to the
`4807f00` worker. Rust backed up all four original tables and the settings.
The first scan uploaded nothing and a later scan uploaded one new original.
That second transfer existed only in the 16,512-byte WAL when the signed
desktop received the original directory back. It read both asset IDs and
the advanced account clock and issued no further upload. The database,
settings and original media retained their file identities throughout.
The test controlled both package changes and the same-filesystem moves.
A separately running 3.0.4 instance had continued uploading after a plain
Flatpak update in the earlier trial. The installer must exclude that
writer before handing over an existing profile.
[Same-profile procedure and receipts](../tools/rust-qa/prototype/shipping-handover/same-profile.md) ·
[Live predecessor trial](../tools/rust-qa/prototype/shipping-handover/README.md#switching-a-running-flatpak-deployment).

## Earlier x64 prototype with independent sources and GNOME folder labels

The [portable Rust prototype](rust/prototype.md) at `77977c7` predates the
inbox verification added in `0184a23`. Keep deletion after upload disabled
on the older packages, including `b608df3`. A successful HTTP response
without an asset ID could allow removal of an unconfirmed local original.
Extract the entire archive into one directory, start the desktop as your
normal user and select an isolated Immich test account and media folder.
The desktop creates its own prototype profile.

| Local archive under `artifacts/rust/prototype/77977c7/` | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `44f1b80278fb604fd391f50610e98c7732973ec9fc3987a2502dae25f948fc17` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `eca47d221a8069830193f4733022a5d9520bd21d8f3f952b74df37e328eb4be6` |

The same commit passed eleven packaged Linux worker scenarios, a full GNOME
Wayland desktop trial and fourteen album cases. On Immich 3.4.2, removing
one membership from two mirrored albums preserved the other mirror, the
server original and an active independent upload inbox. On Windows Server
2025 the extracted package ran as a standard user in the local 3072 MiB
guest. Its desktop, native watcher, Explorer, tray and three sync modes
passed on the first full run. An optional three-case DVD initially lacked
a Python test helper. The corrected DVD passed all three cases with the
same worker. The ordinary workers on both hosts sealed settings and
SQLite before and after a recoverable deletion. The shipping .NET readers
reopened both generations.

GNOME showed the original folder name on reopening and kept the selected
Documents grant in YAML. Fedora 45's stock Documents 1.22.1 refused a shared
lock. The worker explained how to select the original folder directly, and
the subsequent upload succeeded. With the private locking-capable Documents
service the same package uploaded directly through the grant. The host
package distribution decision remains open.
[Paired folder checks and native results](rust/acceptance.md#local-x64-prototype-with-independent-sources-and-gnome-portal-paths).

The Windows report `artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-77977c7/verified.json`
has SHA-256 `fa31085e191189abc2066c6e214f8f24eb588cd52c07796c22bf5aa044fa62b4`. The Linux recovery and GNOME
reports are retained beside its package. Fedora x64 passed 345 Rust
workspace checks with four private TLS tests ignored. Two independent
offline resolutions and recorder builds reproduced the historical source
selections at this revision; their receipt is in
`artifacts/rust/prototype-77977c7-selection-01/source-replay.json`.
The two supplemental Windows x64 compiler jobs at `77977c7` rejected
stale filesystem-source hashes. The corrected indexes are in `2c5f6a1`.
The Windows ARM64 feasibility job also rejected an unused mutable binding
in a test-only directory builder. The Unix permission setup now owns that
binding. The release-candidate CI matrix remains open.

The installed 3.0.4 desktops on Linux x64 and Windows x64 both resumed
a copy of the latest checkpoint after Rust uploaded, downloaded, sent an
asset to recoverable trash and corrected the surviving photo's timestamps.
Each downloaded one new original exactly once and reopened the same three
mappings and account clock after Quit. The Windows MSI was identified by
its release digest and the Linux Flatpak by its OSTree signature.
[Installed writable restart results](rust/acceptance.md#installed-net-desktop-resumes-a-current-rust-checkpoint-on-x64).

For a release candidate, switching an existing installed profile under
exclusive writer ownership and rollback after intervening changes still
need native evidence. Windows
high-contrast colors, ARM and additional desktops remain open. The two
Linux HTTP Digest proxy findings remain open by user decision. Use a private
test profile for these packages. [Prototype limits](rust/prototype.md#prototype-limitations).

## Earlier checkpoint and deletion build

The [portable Rust prototype](rust/prototype.md) at `76381e6` added
paired recovery for ordinary transfers and deletions.
Extract the complete archive for your system and start the desktop with a
private test profile. The packages contain the desktop, worker, notices,
compiler receipts and SHA-256 checksums.

| Local archive under `artifacts/rust/prototype/76381e6/` | SHA-256 |
| --- | --- |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `1bcdcfa6e6cdaf783932a71d1888dfaa98c45acfbdacb4b18226afebf84a3c2b` |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `f4c1ebc183d1ad25b9eb6d5f4425d795b24f09d1b26384d694d1fc1efd897a9e` |

The packaged GNOME Wayland desktop and eleven Linux worker scenarios passed.
An isolated Immich 3.4.2 server preserved the original after upload,
returned the same bytes on download and kept one asset after restart.
The Fedora x64 workspace run passed 344 checks with four private TLS cases
ignored. A standard user extracted and launched the Windows package in the
local Windows Server 2025 desktop VM. Its default profile reopened.
The Windows worker, tray and editor trials passed. The first live editor
observer timed out looking for Explorer after Open logs. A repeat on the
same desktop and worker executables identified the Explorer window for the
private log directory. Connection checks, a rejected live edit and the
subsequent restart also passed in that repeat.

On both x64 systems the ordinary worker sealed the settings and database
after an upload and download. Two shipping .NET readers reopened the
original and later generations. A selected copy remained accessible if the
live database was missing or the live YAML was malformed. An interrupted
settings save required inspection. The Linux worker also exported with a
container network namespace mounted and refused two mounts exposing the
private profile through a watched directory. Both x64 workers preserved
the server original while a photo was only moved. After the observer
removed that original, the worker requested recoverable trash for the
single asset. A new shipping reader reopened each generation and
confirmed a 120-second tombstone with the same row ID and account clock.
[Recovery commands](rust/prototype.md#recover-a-saved-state-after-transfers) ·
[Native recovery results](rust/acceptance.md#paired-recovery-after-ordinary-x64-transfers).

In this build a separate upload inbox or a source mapping subfolders to
albums keeps a local file in place when it disappears from a named album.
The subsequent `77977c7` build qualifies independent sources and displays
the original folder name when GNOME returns a document grant.
Windows high-contrast colors remain open. [Prototype limitations](rust/prototype.md#prototype-limitations).

The full release candidate remains open. A later storage milestone is
writable handover to the installed application after deletion or timestamp
repair on a disposable profile. The two HTTP Digest proxy findings remain
open by user decision. The `ab0f9a8` CodeQL database also missed an expansion
in the async watch loop. A private source experiment expanded all three
Tokio selection macros on both configurations. Full analysis of the product
change is pending. ARM and additional desktops are deferred for the prototype.

## Earlier x64 prototype

The [first Rust prototype](rust/prototype.md) has portable Windows x64
and GNOME Linux x64 builds at `549db5ffff642fa3fbe07f41f0403fcb5dd4110c`.
Each archive contains the ordinary desktop, its worker, compiler receipts,
notices and checksums. Extract the entire archive into one directory and
start the desktop with a separate test profile.

| Local archive under `artifacts/rust/prototype/549db5f/` | SHA-256 |
| --- | --- |
| `linux-x64/immich-folder-watch-linux-x64.tar.gz` | `66eefc9a3689f39b43fc0dffe0a0078c83ac7dec4744439ce15d4b89c112c568` |
| `windows-x64/immich-folder-watch-windows-x64.zip` | `5b3d21e9cd94af57f7e904b4fddec9718bad586de55aef11da877d0550d4db2c` |

The Ubuntu 24.04 x64 package passed eleven worker scenarios and ran on
GNOME Shell 51.1 with Wayland. The ordinary editor exercised all three
modes, opened a native folder picker and its session log, showed live
progress, changed autostart, sent a desktop notification and reopened
in German. Two rejected live edits kept the original configuration in use.
In eleven album cases the worker checked the remote membership and
preserved local changes, including later writes through the original open
file. Confirmed album removal retains the file under
`.ifw-internal-album-removals/<generation>/` beside its previous location.
When a watched root was replaced, the Linux kernel released the old watches.
The packaged worker also recovered from exhausting its native directory budget.
The desktop requires Vulkan and glibc 2.39. The offline Rust workspace tests
on Fedora x64 passed 337 tests with four private TLS tests ignored.
The native Linux x64 realtime workflow passed its format and lint checks,
37 HTTP unit tests, 17 access checks and 76 loopback transport scenarios.

On Windows Server 2025 Desktop Experience, a standard user extracted the ZIP,
verified every checksum and launched it without arguments. The default profile
reopened and Quit returned exit code zero. Tests on NTFS exercised all eleven
album cases. A second edit through a previously opened handle reached the file
in the recovery folder. Live connection checks kept the original watcher running,
the editor opened its log directory in Explorer, and the native tray reopened
the same window. A scan notification reached Explorer. During concurrent
removal of 255 synthetic directories the initial observer rejected a transient
Win32 file-not-found result. A corrected observer captured it, verified the
next uploaded bytes and saw a clean scan with two unchanged files and the
same single native registration. Both observations used the same executable.
The combined guest report in
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-549db5f/verified.json`
has SHA-256 `bbb496c5d050d594a69aded9f65a31b6d601a587ce0f5d80e74b1f1fc124731b`.
The VM used 3072 MiB of RAM. GitHub supplied the
[desktop compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46434065603)
and [worker compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46434065606).

At `cc8e020`, both desktops exercised live configuration changes and global
download ordering. A failed inventory retained a nested original through
three scans. A new local copy created during a download prevented a remote
trash request until the copy was withdrawn. In the Windows guest the standard
user also started that extracted package without arguments.

An isolated Immich 3.4.2 server accepted a PNG from the packaged Linux
worker and returned an identical original to a second profile. Restarting
both profiles left one server asset. With a 120-second scan interval a
WebSocket notification delivered a new asset in 1.211 seconds. Removing
one album membership preserved the other mirror and the active server
original. Trashing the remote asset removed the matching local copy while
Immich retained its recoverable bytes. An inbox configured for removal
after upload kept its local file until the server confirmed album placement.
[Real server fixture](../tools/rust-qa/prototype/immich_server.py).

The `d592d65` worker preserves separate database rows and original bytes for
`Straße.jpg` and `Strasse.jpg` on both hosts. Save records the original and
proposed files, their digests, the writer and the backup before replacement.
After interruptions on either side of replacement, two successive worker
restarts selected the correct settings. A different file with matching bytes
could not authorize recovery. The Unicode filename, NTFS settings tests and
ordinary ZIP launch ran on the local Server 2025 x64 desktop as a standard
user. Its ZIP has SHA-256
`967ef2e2a404391f394ff0dbe08fd1e6b4c5f230fe4f470fb231abc721692ac4`.
The Linux archive has SHA-256
`3863d0dc3811e40a90998e772e183cdc1d57a594442a0d0f649410856be0417e`.

At `3461d26` the packaged GNOME desktop displayed the actual path, direction
and candidate position while a private peer held each media response. The
existing CLI returns one scan result unless live events are requested.
The first desktop test observer looked for a command ending in `watch`.
The rerun identified the complete `watch --progress` command and passed
both transfers, close/reopen, notification, chooser and autostart checks.
The isolated Immich 3.4.2 server accepted an inbox upload while refusing
the requested album assignment. The worker retained the local original
until a permitted retry assigned the same asset ID. A restarted scan found
one server original with its initial bytes. [Real server fixture](../tools/rust-qa/prototype/immich_server.py).

The [release candidate requirements](project.md#m-rust-implementation-20261114)
remain open. On Fedora x64 two independent, offline resolutions at
`549db5f` reproduced the same 20 input files and both Windows source
indexes. Only the first-party source lists changed. Two builds from fresh
compiler directories also reproduced the performance worker and all 19 Git
source identities. [Offline source comparison](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index).
The [earlier CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46415542901)
covered all 157 source paths with incomplete macro expansion in two Linux and
three Windows files. With the reviewed standalone desktop sources,
CodeQL's extractor diagnostics on the same revision (`f49a54c`) report
157 successful files and zero semantic extraction errors in each configuration.
Each extracted product file matches its Git blob. On both configurations all
40 queries and 20 security rules completed. Linux reproduced the same two
HTTP Digest proxy findings. Windows had zero alerts. The Windows analysis
needed 6000 MB for four of its statistics and quality queries. These memory
figures apply to static analysis on the host. The Windows test VM uses 3072 MiB.

## Current Rust implementation goal

Milestone `M-RUST-IMPLEMENTATION-20261114` is selected on `rewrite/rust` in chat
`01a1db8f-b8ef-7903-8dfc-932f9b39c743`. RW-01 is accepted. On November 28
the user authorized independent Rust implementation while the remaining
Windows ARM64 desktop tests await a suitable system. RW-02 continues desktop
qualification. RW-03 is implementing persistence and the settings checks that precede migration.
The shipping reference is .NET 3.0.4. [Fixed contract](project.md#m-rust-implementation-20261114) ·
[Acceptance matrix](rust/acceptance.md#work-package-gates) · [Draft PR 46](https://github.com/VoltKraft/immich-folder-watch/pull/46).

Two abrupt stops of the local Windows Server 2025 x64 guest reproduced a
storage defect at `a2a725f`. Rust had acknowledged the save. After reboot,
the expected rollback name was missing in both SQLite journal modes. With
DELETE the active YAML still held its original bytes. With WAL the original
file ID remained active but all 604 bytes were zero. Both sealed backup
generations survived in each case. An independent offline reader also
recovered the committed SQLite rows in both modes. After the storage fix at
`ab0ea09`, both abrupt guest stops passed. In each journal mode Rust and
the shipping C# reader reopened the active settings, original rollback and
the committed SQLite mutation after reboot. Generation 402 and its
predecessor matched their pre-cut digests. These observations cover the
private Windows storage operation.
[Crash evidence and scope](rust/acceptance.md#abrupt-guest-loss-after-an-acknowledged-windows-save).

The application storage worker can now inherit the writer acquired before
the editor opens. The Fedora application tests exercise a competing process
and reject an unrelated profile or a newly reserved transaction before
callbacks or SQLite access. The native storage fixture also tries to acquire
the lock at four points from initial acquisition through worker restart.

On private NTFS profiles, ordinary process restart exercised settings
replacement, preservation of the original and worker restart under the original lock.
At `a2a725f` the local Windows x64 VM and native Windows ARM64 verified
both SQLite journal modes. In both modes a reader blocked replacement,
then separately blocked the confirmation after replacement. Each failure
reported `PublicationUncertain`. Two fresh processes confirmed the same
save. The shipping C# readers reopened the active settings and the rollback
copy. The local guest passed 273 regular tests, Windows ARM64 passed 275
and Fedora and both Ubuntu targets passed 291 each. With the required delete
access on a second private NTFS volume, the actual x64 save kept its
rollback file beside the original profile and the sealed backup on the
second volume. CodeQL ran 40 queries
on 120 sources per target. Windows reported zero findings. The two Linux
Digest findings retained their original fingerprints and still block
acceptance. Installed-profile cutover remains open. [Application and native results](rust/acceptance.md#applying-checked-settings-on-a-private-windows-profile).

RW-03 can reserve the original Windows configuration and safely withdraw
that particular save after every original reader has exited. In native
Windows x64 and ARM64 storage trials at `25249dd`, fresh processes verified
the original file IDs, both SQLite journal modes and four shipping C# reads
per target. A stale approval for an earlier save left the later guard in
place. On the local x64 VM at `5304299` all 262 workspace tests and the
four separate TLS and permission checks passed. Windows ARM64 passed
264 native tests. Fedora and both Ubuntu targets passed 291 tests each.
A separate local NTFS trial replaced the active name through its held
directory and preserved the rollback ID after every reader closed. That trial established the replacement flags
used by the private Windows application path.
[NTFS reservation and evidence](rust/acceptance.md#reserving-the-original-configuration-on-a-private-ntfs-profile).

At `a1e11e5` Windows x64 and ARM64 each passed all 18 native file-handle
tests over encrypted SMB 3.1.1. Refusing a reservation preserved the
single original. Refusing withdrawal preserved both names of an existing
pair, their identity and their bytes. The local Server 2025 x64 guest
also passed the 18 tests on NTFS as a standard user. The guest shut down
and released its 3072 MiB. [Original ARM64 workspace and SMB results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46334852881/artifacts/15340041931).

At `a1e11e5` both CodeQL configurations covered 118 source files and
executed all 40 queries. The two original Linux Digest findings remained
open with matching fingerprints and still block acceptance. Windows had zero findings.
[CodeQL evidence](rust/acceptance.md#linux-digest-proxy-findings).

RW-03 now creates the second NTFS name of a staged proposal through its
held file and directory. At `e5978bf` the local Windows x64 VM passed all
258 regular tests, including a successful link, an occupied witness and
a source path rebound to a different file with identical bytes. All four
separate TLS and permission checks passed. Windows ARM64 passed 260 tests,
including the same two NTFS tests. Fedora and both Ubuntu targets passed
291 regular tests each. On both Windows architectures and both Ubuntu
targets the shipping reader reopened four staged configurations and four
SQLite snapshots. Explorer Open, Restart and Quit passed on the local x64
VM, which shut down and released its 3072 MiB.
[Stage and native checks](rust/acceptance.md#private-copy-of-a-checked-settings-change).

At `e5978bf` the native Ubuntu and Windows ARM64 combined editors passed.
All three installed Windows activation jobs stopped while formatting the
retained GUI source tree. That fixture now copies the Linux endpoint module
which rustfmt follows on Windows and checks its bytes against the selected
checkout. At `6df95bd` all three native builds passed. The installed WPF
primary reopened on both desktops. Its tray Quit passed on the private
desktop. On the ordinary desktop all 16 Quit positions hit a foreign window.
The opposite launch order passed through reopening the original Rust window
and quitting it.
[ARM64 activation evidence](rust/rw02-instance.md#formatting-the-retained-project-for-installed-windows-activation) ·
[ARM64 editor and transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46323143333).

The ARM64 display observer verified the filename edit on a private desktop
for both the canonical and retained GUI. On the ordinary desktop the field
center failed the window-ownership check in both trials. Mixed DPI and a
connected RDP session still require a suitable ARM64 desktop.
[Original source-frame observations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46324877998/artifacts/15336422175).

Two Ubuntu x64 guests at `3c89efc` recovered an acknowledged settings save
after abrupt termination, one in each SQLite journal mode. The next boot
confirmed both generations. A separate offline read of each ext4 disk
verified the SQLite schema and row IDs, both configurations and all six
recorded identities. Installed-profile migration and durability during the exchange
remain open. [Storage trials and scope](rust/acceptance.md#applying-checked-settings-on-a-private-linux-profile).

Fedora and both Ubuntu architectures passed 291 regular workspace tests at
`fc86f79` and `3c89efc`. All three verified Linux settings publication and worker restart
with the shipping C# readers in DELETE and WAL modes. Windows ARM64 passed
258 regular tests at both revisions. At `fc86f79` the local Windows x64 guest passed 256 plus four separate
TLS cases. The original Ubuntu Plasma archives also qualified the two new
inventory workers. On Fedora the installed tray restarted the worker and
returned to the signed 3.0.4 GUI. [Native evidence](rust/acceptance.md#applying-checked-settings-on-a-private-linux-profile).

The account-logging finding cleared at `3c89efc`. At `6df95bd` both
CodeQL configurations again ran all 40 queries across 116 Rust sources.
Windows reported zero findings. The two Linux Digest results matched the
original fingerprints and still block acceptance. MD5 and SHA-256 proxy
compatibility remain enabled.
[CodeQL evidence](rust/acceptance.md#linux-digest-proxy-findings).

At `fc86f79` the Windows combined builds detected two changed Rust source
hashes in the checked-in compiler inventories. Two independent offline
resolutions reproduced the complete updated selection. At `3c89efc` both
Windows compilers accepted it. The ARM64 editor retained its original
window through hide and show. The other native executable passed SQLite,
WebSocket and five held-file upload cases. The local Server 2025 x64 guest
also passed those cases. Both x64 renderers showed the filename edits.
Explorer's Open, Restart and Quit commands reopened the editor, replaced
its worker, then stopped the replacement. The 3072 MiB VM shut down and
released its slot.
[Local Windows x64 evidence](../tools/rust-qa/windows-local/README.md#editor-uploads-and-explorer-menu-at-3c89efc) ·
[Native compiler inputs](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index) ·
[Original Windows ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793108/artifacts/15334245526).

The native Fedora comparison applied the Linux edit and restarted the worker
under the same lock with SQLite DELETE and WAL. Fresh Rust and shipping C#
readers opened the active YAML. Both startup generations matched the four
tables and row IDs in an independent SQLite control. Ten killed release
processes and four refused recovery flushes exercised both sides of the
exchange. Independent source review of `342d3ff` found no blocking defect
in this private Linux operation. [Results and raw receipts](rust/acceptance.md#applying-checked-settings-on-a-private-linux-profile).

RW-03 now applies a checked configuration on an exclusively controlled
private Linux profile. It exchanges the two original file identities, keeps
the rollback generation and can finish an interrupted exchange or withdraw
a pending approval while the original is still active. The replacement
worker opens the saved account under the same persistent writer lock.
On Fedora the recovery suite passed 29 tests and the application library
passed 15, including the new account, rejected old album token and a failed
restart after saving. Installed-profile writer exclusion and power-loss
qualification remain open. [Private publication](rust/acceptance.md#applying-checked-settings-on-a-private-linux-profile).

On the local Windows x64 VM an NTFS handle-based POSIX rename replaced
the open synthetic configuration in both cases with delete sharing. The
separate observer confirmed the old reader and new filename identities
and bytes. All ten refusals preserved both files. On Fedora x64, while a
non-truncating write handle held the signed 3.0.4 Flatpak apphost on private
tmpfs, two normal launches using different runtime directories stopped with
`ETXTBSY`. Both opened the editor after release. Installed-profile cutover
still requires package replacement and exclusion of every legacy writer.
[NTFS comparison](../tools/rust-qa/instance/cross-session/retained-rename/README.md) ·
[Flatpak apphost comparison](../tools/rust-qa/instance/flatpak-apphost/README.md).

The corrected source at `cc3e8a1` passed the four native worker
continuation comparisons. Each target ran four cases and checked the C#
state of all four SQLite tables with their row IDs. The local Windows x64
guest additionally reopened the four generation 301/302 snapshots directly
in the shipping C# reader. The Ubuntu workspaces passed 279 regular tests
each, Windows ARM64 passed 258, and the local Windows x64 workspace passed
256 plus four TLS cases. The 3 GiB guest shut down and released its slot.
Both CodeQL analyses completed 40 queries on 113 sources. The two Linux
Digest findings remain open for acceptance. Windows reported zero findings.
The installed writer handover and live settings publication remain open,
along with the two deferred Windows ARM64 desktop tests.
[Continuation](rust/acceptance.md#continuing-the-original-storage-session-after-discard) ·
[Proxy decision](rust/acceptance.md#linux-digest-proxy-findings) ·
[Hosted native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46312201591).

At `e35fa3c` Fedora passed all 18 native checks and 279 regular tests.
Both Ubuntu architectures passed the same regular test count and all four
worker continuations with the C# storage control. The Windows ARM64
workspace found an unresolved mapping while preparing an album authority
test, before draining the worker. Its two callback shutdown tests passed.
The test now builds its lexical source key against an ordinary absolute
fixture base on each OS. The real profile, database and writer still use
the disposable temporary directory.
[Native comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46311114821).

RW-03 can now continue the original worker after the owner explicitly
discards every checked settings proposal from its drained session. The new
queue keeps the same SQLite connection, writer lock and album ownership.
Four Fedora runs compared the continued store with C#. A genuine thread
start refusal returned the still-locked connection for retry, and an
incomplete stage prevented continuation even after a later successful discard.
[Continuation results](rust/acceptance.md#continuing-the-original-storage-session-after-discard).

A callback that owns and closes its storage session now releases the
SQLite connection before the writer lock, including after a panic. A
callback rejected by a full queue drops outside the queue mutex. The
Fedora recovery and worker suites covered these cases, and independent
review confirmed the drop order.
[Worker continuation and callback tests](rust/acceptance.md#continuing-the-original-storage-session-after-discard).

At `68c1cfc` the clean Fedora workspace passed all 18 checks and 275
regular tests. Both Ubuntu targets also passed 275 regular tests and Windows
ARM64 passed 254. The local Windows x64 VM passed 252 regular and four TLS
tests. Each native target also verified four explicit discards and eight
additional editor calls. On Fedora the ordinary editor itself recovered after six
process kills. All seven open readers, including the uninterrupted control,
observed EOF on their original handles. Fifteen C# tests also verified the
shipping Apply service's successful save and its error and cancellation paths.
The native Ubuntu compilers qualified both inventory workers against the
14 sources of the discard revision.
[Native discard evidence](rust/acceptance.md#discarding-a-private-settings-proposal) ·
[Ubuntu worker compilers](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46308764905).

At `0341214` all 18 Fedora workspace checks passed on a clean source
tree, including 275 regular tests. The release-mode startup exchange kept
the four original proposal stages and verified four separate discarded
stages on both SQLite journal modes. The two native Windows source selections
were reproduced from `740a617`. On the preceding hosted Linux CodeQL run
the additional extraction diagnostic came from expanding a Windows-only
junction assertion on Linux. The test now scopes the complete assertion
inside its Windows block.
[Discard evidence](rust/acceptance.md#discarding-a-private-settings-proposal).

RW-03 now supports explicit discard of a checked proposal, both from the
drained writer and after opening the editor again. Six Fedora process kills
exercised the persistence path between the rename decision and final flush.
The active profile and original backup generations survived all six and a
normal control. The fresh editor also refuses recovery when its persistent
writer lock is missing. Publishing an approved edit into the live profile
under exclusion of the shipping writer is still open.
[Private settings discard](rust/acceptance.md#discarding-a-private-settings-proposal).

The filesystem adapter can rename one private settings link without
replacement and clear the original file through its held identity. Fedora
passed the collision, refused-content and existing-reader regressions.
[Filesystem contract](rust/rw02-filesystem.md#acquisition-and-lifetime).

At `2fa06ef` the witnessed YAML stage passed 28 restart checks on each of
Fedora x64, both Ubuntu targets and both Windows targets. Each also reopened four
proposals and four database snapshots with the shipping C# reader. The
local Windows x64 workspace passed 247 regular tests and four TLS cases.
Windows ARM64 passed 249 regular tests. Both original Ubuntu compilers
bound their inventory workers to the 14 reviewed inputs.
The Linux SARIF contained the two open Digest findings. Its verifier also
rejected the extraction diagnostic inventory. The Windows CodeQL job passed.
[Native settings results](rust/acceptance.md#private-copy-of-a-checked-settings-change) ·
[Original CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46306108002).

The new filesystem operation can read a prepared settings file through its
two hard links. It checks the recorded file ID on metadata handles before
opening either name for data. Fedora passed the 21 filesystem tests,
including wrong identity, a third link and a byte-identical replacement.
[Filesystem acquisition](rust/rw02-filesystem.md#acquisition-and-lifetime).

The filesystem change at `f6d3f0d` reproduced the ordinary editor's full
dependency selection twice offline. Both Windows inventories changed only
the three filesystem source hashes. The Fedora inventory worker matched
all 14 of its reviewed inputs. The private settings stage is part of the
application at `b9ee0e4`.
[Windows source receipt](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index).

At `767eb8e` Fedora passed 266 workspace tests and all 18 validation steps.
Ubuntu x64 and ARM64 each passed 266 workspace tests and exercised the
ordinary editor on X11 and Wayland. The local Windows Server 2025 x64
guest passed 244 regular tests and the four separately executed TLS cases.
The same x64 VM ran the ordinary editor through Explorer's Open, Restart
and Quit actions and observed both worker exits.
Windows ARM64 passed 246 regular tests. Its ordinary editor kept its
original window when reopened.
[Native editor and storage evidence](rust/acceptance.md#reserved-settings-entry-in-the-active-profile).

The native Rust transport and original C# assemblies ran 32 proxy cases with
HTTP and tunneled HTTPS origins. The Rust client passed with MD5 and SHA-256
and both proxies refused the wrong test credentials. The two Linux CodeQL
findings remain open for candidate acceptance.
[Digest proxy evidence](rust/acceptance.md#linux-digest-proxy-findings).

RW-03 now refuses a reserved settings transaction on the original profile.
On Fedora x64, four starts stopped before opening the lock or YAML. Four
more stopped after the first status callback created the reservation. The
system-call traces recorded no database or backup access and no worker
thread creation in all eight refusals. After the fixture owner moved the
reservation aside, all four normal starts and C# snapshot readbacks passed.
At `94515f9` Fedora passed 266 workspace tests and all 18 native validation
steps. The leased initializer now transfers the lock to the storage object
until its SQLite connection closes. A Fedora regression contested the lock
after initialization, while the worker ran and after it drained.
At `36c3a0a` the isolated lock-lifetime test and all 18 Fedora checks
passed. Both native Ubuntu architectures passed 266 workspace tests at
`94515f9`. The Windows ordinary editor build detected an obsolete source
inventory. Two offline resolutions reproduced the updated
[Windows source indexes](../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index).
[Admission, evidence and remaining recovery work](rust/acceptance.md#reserved-settings-entry-in-the-active-profile).

The editor now stages its checked YAML beside the drained worker's sealed
backup. On Fedora, four stages passed 28 fresh-process checks with both
SQLite journal modes. The shipping configuration reader opened each proposal.
An independent process verified the active database, YAML and sidecars
before and after each stage. The next operation is cancellation after restart,
including the removal of the proposed credentials from private staging.
Publishing to an installed profile still requires exclusion of the shipping
C# writer through restart.
[Private settings stage](rust/acceptance.md#private-copy-of-a-checked-settings-change).

On Fedora a checked edit now takes its backup from the same drained storage
worker. Four starts rejected editors holding another profile or a substituted
file with identical bytes. The original editor subsequently captured the
same sequence and the shipping C# store reopened all four resulting snapshots.
[Profile identity checks](rust/acceptance.md#recovery-after-draining-the-application-worker).
Cancelling a particular settings check also discards a successful report that
arrives late. A late cancellation for an older attempt preserves the newer edit.
At `018151c` Fedora passed 260 workspace tests and all 18 validation steps.
The [signed apply observer](../tools/rust-qa/config-validation/apply-sequence/check.py)
reproduced the same 17 .NET outcomes from the released Flatpak with a fresh
profile per case. Five wrote the checked configuration and reached restart.
At `7ac0bf0` the Fedora workspace passed 259 tests and all 18 validation
steps, including both trusted fifteen-request TLS permission trials.
At `9ae7773` each of the four native targets preserved eight recovery
generations. On each target the shipping store reopened four post-activity
snapshots. The local Windows x64 VM passed 238 workspace tests and released
its guest slot. [Native storage results](rust/acceptance.md#recovery-after-draining-the-application-worker).

The Linux application now shares its launch socket implementation with the
installed Rust GUI. On Fedora the signed 3.0.4 coordinator and the original signed GUI
each ran in both launch orders with Rust. The same configuration could
still start a second signed primary using another runtime directory.
[Linux launch endpoint and signed comparison](rust/rw02-instance.md#linux-launch-endpoint-in-the-product).
At `6c2c0bb` the product and Plasma GUI on native Ubuntu ARM64 each
refused the linked runtime path. CodeQL checked 110 tracked Rust files per
target. Windows reported zero findings. On Linux the two Digest findings
remain open and block acceptance.
[Original CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46292599050).
The Windows scan also emitted an error from the type-inference consistency
query at `6c2c0bb` and `018151c`. Both Windows jobs consequently failed.
All 110 files were extracted. The diagnostic is separate from the two
Linux security findings. [Scan at 018151c](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294409581).
On `091de62` the same CodeQL relation returned zero ill-formed type
references in the Windows configuration. It had identified two uses of
`Self` in the earlier Linux-only implementation. All 260 Fedora tests
and all 18 validation steps passed. The released Linux coordinator and
Rust also passed both launch orders again.
The full Windows CodeQL job then passed. Both configurations completed
40 queries on 110 tracked files with zero diagnostic errors. Linux
reported exactly the two open Digest findings, which keep acceptance blocked.
[CodeQL at 091de62](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46296864339).
The local Windows x64 VM at the same revision completed both fifteen-request TLS
trials. A 403 on asset deletion allowed the upload-only edit to proceed. The
untrusted peer received zero HTTP requests, and the guest removed its temporary CA.
[Compiler inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46292593457).

The combined editor build at `6c2c0bb` stopped before the desktop test on
both Ubuntu targets. Its archive contained the shared launch socket, but
the isolated compiler could not see that file. The corrected driver verified
all 73 selected files and the frozen lockfile inside its mount namespace on
Fedora. Changing either expected digest for the socket or the lockfile
caused the check to fail. [Compiler procedure](rust/rw02-combined-profile.md) ·
[Original Ubuntu jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46292593460).
At `018151c` both corrected Ubuntu builds passed. The original x64 and
ARM64 executables ran on X11 and Wayland, each with four lifecycle cases,
AT-SPI input, focus, selection and clipboard checks. Each architecture
also completed five held-file uploads and the storage and transport checks.
[Verified Ubuntu builds and desktop runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294403535).

On the default Windows ARM64 desktop at `018151c`, the installed WPF
worker uploaded and Rust captured its 16-frame WAL. The Windows welcome
experience covered all 16 tray probe locations. The test stopped before
clicking. On the private desktop both original WPF instances quit through
their trays and the restored worker uploaded the second file, preserving
row IDs 1 and 2. Quit and restore on Default remain open.
[Original ARM64 jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46294403541).

At `9ae7773` Fedora passed 254 workspace tests and all 18 validation steps.
CodeQL ran 40 queries per target and verified all 107 source files in each
configuration. Windows reported zero findings. The two Linux Digest findings
remain open and continue to block candidate acceptance.
[CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46291646058).
A subsequent private TLS trial prepared an edited upload-only draft after
an optional permission denial. Superseded and untrusted attempts were refused.
The settings editor now binds a complete access result to a single apply
attempt and its original file. Independently, the drained storage worker
can back up its committed database with the original YAML while retaining
the writer lock. On Fedora x64 the shipping C# store reopened four
post-activity snapshots from DELETE and WAL profiles. A conflicting
backup sequence and an identical-byte YAML replacement were both refused.
Installing the checked configuration and restarting under exclusive
ownership of the shipping profile remain open.
[Editor preparation](rust/acceptance.md#preparing-the-checked-editor-draft) ·
[Post-activity backups](rust/acceptance.md#recovery-after-draining-the-application-worker).

At `9797c78` Fedora and both Ubuntu architectures passed 248 workspace
tests each. Windows x64 passed 234 in the local guest. On these Linux hosts
and the x64 guest the private TLS peer verified the complete edited draft,
including its four album routes and its single required permission denial.
The local VM removed its public test CA and shut down. Windows ARM64 passed
235 workspace tests and rejected the untrusted issuer before any HTTP request.
[Application and native results](rust/acceptance.md#individual-immich-permissions).
CodeQL ran 40 queries against 106 tracked Rust files in each configuration.
Windows reported zero findings. On Linux only the two Digest findings remain.
They block candidate acceptance, and the independent Rust work continues.
[Original CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46288342020).

Save and Apply now resolves an inconclusive album-list response using the
shipping client's empty multipart request. All 72 key decisions matched
the signed .NET release. On Fedora the native HTTP and TLS peers verified
17 scenarios including the key, request body, route and redirect behavior.
Both MD5 and SHA-256 Digest proxy trials verified the entire empty upload
again after a 407 challenge. At `0c8a6b9` all 244 Fedora workspace tests
and 18 validation steps passed. Ubuntu x64, Ubuntu ARM64 and Windows ARM64
each verified the same 17 access scenarios, 32 requests and four empty uploads.
[Native transport results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286218236).
CodeQL checked 104 Rust sources with 40 queries per configuration. Windows
reported zero alerts. The two Linux HTTP Digest findings remain open and
block candidate acceptance.
[CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286224064).
On the same revision the local Windows x64 VM passed all 17 access scenarios,
230 workspace tests, two TLS trials and 16 system-proxy cases. The Ubuntu
workspaces passed 244 tests each, and Windows ARM64 passed 231.
[Native workspace results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46286218260).

The Rust application now checks the ten individual permissions for the
edited draft. On Fedora all 744 cases, 7,440 permission rows and 238 blocking
messages matched signed .NET 3.0.4. A loopback HTTP peer verified 564 requests,
and a private TLS peer exercised all four album routes and a refused delete.
The MD5 and SHA-256 proxies each verified all fifteen authenticated retries.
The application retains the exact draft with its report. Replacing the live
configuration after a successful check remains open.
[Individual permission checks](rust/acceptance.md#individual-immich-permissions).

At `6bbfe33` the Fedora workspace passed 243 tests and all 18 validation
steps. On Windows ARM64 the two corrected journal fixture cases passed
at `2612d5b` along with the full 224-test workspace.
[Windows ARM64 repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46284260891).

The Rust storage worker now manages album bindings for the configured
account. On Fedora all 222 database generations matched the signed .NET
release. Four application starts verified the moved binding, its backup
and its revocation after restart. All 165 Fedora persistence tests
passed, including 51 storage-worker tests. The local Windows Server 2025 x64
guest at `6bbfe33` passed 229 workspace tests and both TLS trials. Rust and
the signed store agreed on the moved album in both DELETE and WAL profiles.
[Ownership and interoperability](rust/acceptance.md#rw-03-album-ownership-on-the-active-storage-worker).

At `280c62d` Fedora passed 238 workspace tests and all 18 validation
steps. Signed .NET 3.0.4 reopened all 114 Rust repair generations and
returned the expected results for 228 reads. Both Ubuntu workspaces passed 238 tests each and the local Windows x64
guest passed 223 plus both TLS trials. All four native storage runs verified
29 queued repairs, 29 direct controls and 87 archived database generations.
The native Windows ARM64 workspace found two tests that used the host temporary directory as a
logical media path. The fixtures now supply an explicit historical working
directory. CodeQL checked 102 source files and ran 40 queries in each
configuration. Linux reported both open HTTP Digest findings, Windows zero.
[Storage comparison and Windows test failures](rust/acceptance.md#rw-03-queued-timestamp-repair-writes) ·
[CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46282794257).

The Rust worker now queues saves and completions for pending timestamp
repairs on its initialized SQLite connection. On Fedora all 114 write
receipts and resulting database generations matched the signed store.
Six additional comparisons verified source isolation, equivalent historical
spellings and the ordering of error checks. All 160 persistence tests passed.
[Queued repair writes](rust/acceptance.md#rw-03-queued-timestamp-repair-writes).

At `a54b2b7` Fedora passed all 238 workspace tests and 18 native validation
steps. All 294 signed source and file queries and 84 signed mapping deletion
states matched the revised worker. All 67 compiled source and manifest
inputs for the signed repair comparison are bound to this Git revision in
`artifacts/rust/rw03-repair-mutations-signed/bound-a54b2b7.json`
(SHA-256 `8f7d7da40e7b363dffd3cd288a20e145f888f725f2a6f7176c52e8f9126fd4ba`).

The Rust storage worker can now list pending timestamp repairs, including a
journal that survived removal of its file mapping. On Fedora x64 all 152
persistence tests passed. The signed 3.0.4 comparison agreed on 108 queries,
414 returned records and all 30 error cases. A separate regression covers
a source name that newer and older Unicode tables interpret differently.
[Pending repair reads](rust/acceptance.md#rw-03-reading-pending-timestamp-repairs).

At `c1f6afb` all 230 Fedora workspace tests and 18 native validation steps
passed. A clean offline build matched 540 queries per language, including
108 journal queries in nine profiles. A separate WAL trial read the same
snapshot across a concurrent change and observed the new repairs on the
next call. The rollback-journal control refused the concurrent commit.
CodeQL ran all 40 queries over 100 sources in each configuration. Windows
reported zero alerts and Linux reported the two existing Digest alerts.
[CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46280326975).

At `d87e879` the clean Fedora build passed all 224 workspace tests and the
native storage fixture verified 16 closed deletion generations with .NET.
CodeQL analyzed 98 files with 40 queries per configuration. Windows reported
zero findings and Linux reported the two open HTTP Digest findings. At
`e1416ec` an Ubuntu x64 clock trial had both writers' final committed
timestamp in a WAL with three frames. Its fixture required a standalone
database and consequently failed. The corrected fixture preserved those
originals and both original native readers recovered the final clock from
separate copies. A third copy checkpointed with every table and row ID intact.
Seven damaged or incomplete file sets were rejected.
[CodeQL results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46278808355) ·
[Original Ubuntu x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46277973173/job/141394926846).

At `e1416ec` the Ubuntu x64 and ARM64 workspaces each passed 224 tests,
Windows ARM64 passed 210 and the local Windows x64 guest passed 209.
The two ARM64 storage runs passed, including 429 mapping queries on Ubuntu
and 435 on Windows per implementation. The local x64 guest also passed both
TLS comparisons, 435 mapping queries and four application starts. The
local receipt `artifacts/rust/local-windows-server-2025-x64/20261129/rw03-mapping-reads-delete-e1416ec/verified.json`
has SHA-256 `c077475b900d041eaa457cffe1cd4ee95ec6d38a30da1bf79c7551ce3e5fafa6`.

At `d87e879` all four native storage runs passed. Each reopened all 16
deletion generations in the shipping store. Each language checked 429 file
and source queries on each Ubuntu architecture and 435 on each Windows
architecture. The Windows x64 storage suite ran on the local 3072 MiB VM.
Its independently checked archive receipt in
`artifacts/rust/local-windows-server-2025-x64/20261129/rw03-mapping-reads-delete-d87e879/verified.json`
has SHA-256 `9ffc5fcfe0a38ec633dd4538c772951dff9c564d7c88503cc43204561c6d382e`.
[Hosted native results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46278800715).

At `95e6c19` the Rust storage worker reads a complete watch source and looks up single
files. Its Fedora x64 results match all 294 signed .NET 3.0.4 queries across
six databases, including the failure of a whole source query when its final
row is malformed. With 16,384 entries, subsequent individual lookups took a
median of 0.236 ms. All 216 Fedora workspace tests passed, including 138 in
persistence. The application TLS comparison passed with the process-local
test CA after the sandbox refused to open its loopback socket. The independent Windows
ARM64 desktop observations and the two Linux Digest findings remain open.
[Source and file mapping reads](rust/acceptance.md#rw-03-source-and-file-mapping-reads).

The Rust worker can now remove an individual mapping and report whether the
transaction removed a row. On Fedora x64, 84 intermediate and final database
states matched the signed store, including repeat requests and a pending
repair for a removed mapping. All 142 persistence tests passed.
[Single-mapping deletion](rust/acceptance.md#rw-03-removing-one-file-mapping).

At `10fe134`, CodeQL ran all 40 queries over 98 Rust sources in each
configuration. Windows reported zero alerts. The Linux check reported
the same two open findings in the MD5 and SHA-256 Digest branches.
[CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46276800541).

A review found two edge cases in the historical Unicode key comparisons.
Rust now requires a single writer profile to explain both parts of a saved
key. On Fedora all three reproduced discrepancies passed with the corrected
reader. The full native fixture ran 432 requests per library. The actual
directory-rename sequence alternates a deletion and an insertion for each
file. With 16,384 stored files, each following pair took a median of
14.2 ms with a rollback journal and 7.46 ms with WAL after retaining
applicable identity checks. The previous medians were 823 ms and 945 ms.
[Mapping consistency review](rust/acceptance.md#rw-03-source-and-file-mapping-reads).

At `e1416ec` Fedora passed 224 workspace tests and all 18 native validation
steps. Both the 294 signed source and file requests and the 84 signed
deletion states agreed with the revised worker. Eight more trials paused a
source or file read during a concurrent write. WAL readers retained their
original snapshot, and the rollback journal prevented the competing commit.
The permanent two-writer deletion fixture now reopens all 16 closed
generations with .NET on Fedora.
[Read isolation](rust/acceptance.md#rw-03-source-and-file-mapping-reads) ·
[Deletion and rename comparisons](rust/acceptance.md#rw-03-removing-one-file-mapping).

The Rust runtime now checks normalized server settings, API keys, watch
sources, scheduling and logging together before Save and Apply. An unresolved
URI stops this check before directory lookup. At
`9141965` Fedora x64 passed all 151 workspace tests and 16 validation steps.
The signed 3.0.4 reference agreed on 14 complete configurations and all 176
URL diagnostics. Extended host spellings still have explicit deferrals.
[Local configuration validation](rust/acceptance.md#rw-03-local-save-and-apply-validation).

At `854bbdd` the same 14 settings profiles passed on Ubuntu x64 and ARM64
and Windows x64 and ARM64. Workspace counts were 151 per Ubuntu target,
144 on Windows ARM64 and 143 on the local Windows x64 guest. The guest
matched the Windows reference on all 176 URL settings, passed the 122-file
YAML exchange and released its 3072 MiB. CI and Rust CodeQL passed. The
ordinary ARM64 desktop again had CloudExperienceHost over the WPF Quit target.
[Native runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46246098402) ·
[Interactive ARM64 observations](rust/acceptance.md#deferred-windows-arm64-tests).

The Rust access-result model at `36a59dc` also matched all 695 blocking
messages in 1,280 result objects from the signed 3.0.4 libraries. The clean
Fedora workspace passed all 154 tests and 16 steps. The three new result
tests then passed on every target at `e90fa6a`. Each Ubuntu workspace passed
154 tests, Windows ARM64 passed 147 and the local Windows x64 VM passed 146.
The 3072 MiB test VM shut down after the run.
[Result semantics and signed comparison](rust/acceptance.md#blocking-messages-from-the-access-check).

At `0b5bdc7` the product checks server reachability and the first API key
route for the same normalized Save and Apply draft. The Fedora HTTP client
passed 13 loopback scenarios with 22 GETs. The signed .NET reference
also agreed on 52 permission result objects and 312 response-reader cases.
A separate Fedora process opened two different YAML drafts and reached
each draft's own TLS peer. An invalid draft produced zero TCP connections.
At `0e4eda9` the clean Fedora workspace passed 166 tests. The HTTP client
also passed a fourteenth access case, refusing a non-ASCII key before opening
a connection, and all 76 existing transport scenarios.
The Ubuntu x64 and ARM64 workspaces each passed 166 tests, Windows ARM64
passed 159 and the local Windows x64 VM passed 158. Each target passed all
14 access scenarios. The local guest also completed the 122-fixture YAML
exchange and released its 3072 MiB after shutdown.
At `0945fc4` all four native targets repeated the transport suite with a
TLS 1.2 minimum on the test servers. The Python CodeQL finding cleared.
The ordinary Cargo application now uses the native HTTP adapter for Save and
Apply connection checks. On Fedora two YAML drafts reached their own TLS
servers with two and four GETs. A locally invalid third draft opened no TCP
connection and all three files retained their original bytes. The native
tests at `6789414` passed on both Ubuntu architectures. The Windows ARM64
transport suite also passed. Its separate workspace run stopped before the TLS
test when the checkout compiler was missing. CodeQL reported four findings
on Windows and eight on Linux, including the two protocol hashes used to
authenticate to a Linux Digest proxy. The user retained proxy compatibility
and left both findings open for acceptance. [Decision](rust/acceptance.md#linux-digest-proxy-findings).
At `fdd1daa` the corrected Windows ARM64 workspace passed 171 tests and
refused the untrusted TLS issuer on all three connection attempts.
Fedora and both Ubuntu targets passed 183 workspace tests each. Both Ubuntu
targets and Windows ARM64 passed the access and Realtime suites. Linux
CodeQL reported exactly the two Digest findings and Windows reported zero.
The local Windows x64 guest passed 170 workspace tests, both application
TLS trials and all 16 system-proxy cases on the same commit. The wildcard
discrepancy from the earlier `9a96660` run is recorded with its original
and repeat observations.
[Native evidence](rust/acceptance.md#ordinary-http-adapter-for-save-and-apply).
The product now accepts edits to the Immich URL and key before Apply.
The Fedora TLS peer received the edited values, and reopening the serialized
draft preserved the loaded HTTP policy.
The signed reader confirmed all connection values and diagnostics across
176 draft edits. The comparison also found that the Linux desktop mapped
an unknown log target to `journald` on load. The Rust desktop draft now
applies this host selection and keeps the original file digest.
At `faf3255` the signed reader found matching values in every typed field
of all 176 serialized desktop drafts.
[Edited connection](rust/acceptance.md#editing-connection-settings-before-apply).
The signed application now provides a [72-case reference for the API key
fallback](rust/acceptance.md#shipping-api-key-fallback). Next, implement the
individual permission checks before the editor can replace
the configuration and restart the worker.
[Connection decisions and test evidence](rust/acceptance.md#reachability-and-first-key-check-on-the-apply-draft).

The Rust storage worker can expire tombstones at the cutoff used by the
shipping sync worker. On Fedora x64 its removal counts and all four SQLite
tables matched the signed 3.0.4 store after each of 24 paired calls.
The ordinary daemon startup hook remains open.
[Tombstone expiry](rust/acceptance.md#rw-03-expiration-of-stored-tombstones).

At `2923ac6` Fedora x64 passed all 18 native validation steps and 192
workspace tests. The TLS peer saw four requests using the edited URL and
key, two using the original first profile and none from the invalid draft.
Two interrupted SQLite commits preserved all four tables. Each ordinary
retry expired one entry and the second retry expired zero.
Both Ubuntu architectures passed the same 192 workspace tests. Windows
ARM64 passed 180, and all three targets passed the transport suite.
The local Windows x64 guest passed 179 workspace tests, both TLS trials,
all 122 YAML fixtures and the native storage comparisons. It released its
3072 MiB after shutdown.
CodeQL checked 88 Rust sources in both configurations. Linux has the two
open Digest findings and Windows has zero.
[Native runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497687) ·
[Transport](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261497607) ·
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46261503003).

The Rust application now holds its original config file and admitted profile
directory across an asynchronous check. On Fedora the TLS peer received
the selected snapshot after a later edit, and a session on a renamed
directory kept reading its original configuration.
At `d5c51be` Fedora and both Ubuntu architectures passed 195 tests. The
Windows ARM64 test build stopped at an unused mutable binding in the
fixture's directory setup. The corrected fixture preserves the private
Unix directory mode and uses ordinary directory creation on Windows.
At `e08a20b` Windows ARM64 passed Clippy and the lossy-input case.
A later assertion compared a short temporary path with its expanded
spelling. The fixture now checks both against the actual directory.
Windows x64 passed 181 workspace tests and both TLS trials on this source.
At `a8b23f0` both Windows architectures completed the file-replacement
check. Windows ARM64 passed 182 tests and the untrusted-issuer trial.
The local x64 guest passed 181 tests, both TLS trials and a separate
file-replacement run under a real NTFS 8.3 temporary path. The guest
shut down. Fedora and both Ubuntu architectures passed 195 tests each.
CI passed. CodeQL reported zero Windows findings and the two open Linux
Digest findings. The visible settings dialog, the remaining key and
permission checks, live save and the ordinary daemon startup hook remain
open in the candidate.
[Application settings session](rust/acceptance.md#holding-the-profile-through-an-application-check).

At `ea8b464` the Rust worker inserted and updated mappings on all four
native targets. Each exchanged 24 writes with the shipping store and checked
all four SQLite tables and row IDs across eight reopened generations. On
Fedora all 66 signed reference states matched. Four interrupted commits
recovered the original database bytes after a write to the main file.
Fedora and both Ubuntu targets passed 203 workspace tests each, Windows
ARM64 passed 190, and the local Windows x64 VM passed 189 plus both
application TLS trials. The VM shut down. CI passed. The two Linux Digest
findings continue to block acceptance.
[Mapping implementation and native trials](rust/acceptance.md#rw-03-ordinary-file-mapping-writes).

The application's storage session now takes ownership of the initialized
SQLite connection and holds the private profile lock through worker shutdown.
The signed 3.0.4 worker supplied eleven startup references, including a
malformed stored clock and contention during revocation and expiry. At
`18ef06a` the startup and restart matched on every native target. Fedora
and each Ubuntu architecture passed 211 workspace tests, Windows ARM64
passed 197 and the local x64 guest passed 196 plus both TLS trials. Eight
Fedora process terminations preserved the expected committed state and all
fourteen backup generations restored into fresh profiles.
[Storage startup](rust/acceptance.md#rw-03-storage-startup-on-the-initialized-sqlite-connection).

The ordinary Windows combined compiler at `18ef06a` stopped when its
recorded inventory no longer matched the three changed `safe-fs` sources.
The x64 Explorer compiler and Plasma worker checks also detected the change.
Two offline reconstructions produced the same four dependency graphs and
new first-party inventories. The Windows compiler records and the measured
Fedora and Ubuntu worker identities now match those inputs. Sixty-two focused
compiler and interoperability checks passed. At `c9f60a2` the ordinary
Windows ARM64 editor retained and reopened its original HWND, and the
combined storage executable passed its native check. The Plasma and Orca
trials passed on both Ubuntu architectures. On the local Windows x64 guest
both editor renderers displayed the filename edits. Explorer Open, Restart
and Quit reached the original GUI, replaced the inventory worker, and then
removed the icon and drained the process job. All five synthetic upload
retries started again at the first byte. The guest shut down and released
its 3072 MiB.
[Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46273081832) ·
[Ubuntu Plasma](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46273081866).
Native reproduction uses the
[updated source selection](../tools/rust-qa/combined-profile/ordinary/windows/README.md).

At `18ef06a`, CodeQL also traced a tuple of schema properties into the
synthetic startup observer's output on both configurations. The observer now
checks those properties against the specific fixture inside the process and
emits the fixture's documented layout. At `66f3f59` all four Fedora
startup cases passed. A valid v0 database with the optional repair table
absent received a recoverable backup and produced no success receipt from
the test program. CodeQL analyzed 94 Rust sources with 40 queries in each
configuration. Windows reported zero findings. Only the two Linux Digest
findings remain open.
[Original CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46271672365) ·
[Corrected CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46273860461).

At the same corrected revision the startup observer passed on both Ubuntu
architectures, Windows ARM64 and the local Windows x64 guest. Each hosted
storage archive contained four normal starts, eight writer-lock refusals
and four restarts of the shipping worker. The x64 guest returned all
four original recovery generations. [Native workspace and storage](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46273856517).

The ordinary Rust persistence crate now reads legacy YAML and exposes its
original encoding and digest. The Fedora x64 product API matched 39 signed
reference reads using three explicit text profiles. The shared parser also
matched all 4,146 indentation cases on the signed reference in each of two
globalization modes. Live file replacement and source profile selection remain open.
[Configuration and recovery evidence](rust/acceptance.md#rw-03-paired-configuration-and-database-recovery).

At `a957181` the native Fedora workspace passed 125 tests and all 16 validation
steps. The recovery executable and the shipping reader agreed on twelve original
YAML files and the four restored profiles. A later .NET test-project restore
exited before starting the worker comparison. Its isolated single-process
retry restored the project successfully. The subsequent YAML change shares
inherited extension lists across sources and the signed 122-input corpus
passed on Fedora x64.
At `8c795b9` the clean Fedora workspace passed all 126 tests and 16 validation
steps. The ordinary editor source selection includes the revised YAML reader
on both Linux and both Windows architectures.
[Ordinary source selection](../tools/rust-qa/combined-profile/ordinary/windows/README.md).

At `649b970` the Ubuntu x64 native run passed 126 workspace tests. Its
recovery executable matched the twelve C# configuration verdicts, restored
four pairs and refused fourteen damaged donors at both verification and restore.
The separate transport format check stopped before the tests on both Ubuntu
architectures. Cargo could not find the product workspace's registry alias
while following a local path dependency from the transport fixture. Running
the same format check from the product workspace with the transport manifest
selected now passes. The corrected Fedora x64 driver passed 26 Rust unit tests
and all 76 loopback transport scenarios. On the hosted ARM64 desktop,
CloudExperienceHost again occupied the physical Quit coordinate during the
installed-WPF trial. The corresponding private-desktop trial passed.
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46237594956) ·
[Transport run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46237594970) ·
[Installed WPF comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46237594949).

The same twelve configuration verdicts and four recovered pairs passed on
Ubuntu ARM64, Windows ARM64 and the local Windows x64 VM at `649b970`.
The local guest passed 117 runtime tests, returned its 122 original YAML
fixtures and shut down after using 3072 MiB. The hosted Windows ARM64
workspace passed 118 checks. The interactive ARM64 desktop cases remain open.
At `80eff8e` the corrected transport suite passed on Ubuntu x64, Ubuntu
ARM64 and Windows ARM64. [Native transport results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46238254135).

The Rust editing API also prepares normalized UTF-8 save bytes in memory.
On Fedora x64 the signed 3.0.4 loader passed 296 editing/runtime readbacks on
148 product outputs and a further 72 Unicode readbacks. At `47b8db2` the
clean Fedora workspace passed 129 tests and all 16 validation steps. Four
additional edits from the recovery fixture changed the retry count from 5
to 18 or 19. The signed 3.0.4 reader recovered each value through both
loading paths. The original and backup bytes were preserved.
On the previous reader revision `8c795b9`,
the four Fedora worker restarts passed with local loopback enabled. The signed
reader confirmed twelve config verdicts and reopened four recovered pairs.
The signed replay in `artifacts/rust/rw03-product-yaml-signed/paired-8c795b9-final/verified.json`
has SHA-256 `65721336f54312302e7c1fca06b2eb1399b6ac69caa8afefcaecfe5353904a7c`.

The Rust persistence crate can now prepare the runtime configuration that
Save and Apply inspects. It resolves source and log paths on a copy of the
draft and serializes that copy with the original file digest. Its 14 library
tests and Clippy passed on Fedora x64. Local validation, Immich permission
checks, exclusive file replacement and worker restart are the remaining
steps in the shipping apply sequence.
Four runtime saves reopened with the same complete model in the signed
3.0.4 loader. Five more Linux path spellings matched that reader, and the
122-file Fedora YAML exchange passed at `8f2709e`.
At `e8543b4` the earlier editing-only saves also passed on the local Windows
x64 guest, native Windows ARM64 and both Ubuntu architectures. Their two path modes retained
the original files and returned retry counts 18 and 19 in both C# views.
[Native writer comparisons](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46239248481).

The runtime-save path also holds the original configuration file and checks
its identity and bytes after serialization. Four new guard tests passed on
Fedora. Independent review identified a Windows difference for existing
8.3 aliases. The native adapter now resolves the existing name and preserves
any missing suffix. The Windows run must observe a distinct alias on the
test volume. [Configuration and recovery evidence](rust/acceptance.md#rw-03-paired-configuration-and-database-recovery).

At `e933eb4` Fedora x64 and both Ubuntu architectures each passed 135 workspace
tests. The Ubuntu runners also passed the held-file runtime saves and the
worker restart trials. On Windows ARM64 the compiler, formatting and Clippy
steps passed. A workspace test expected the short TEMP spelling after expansion.
Its expectation now uses a synthetic profile under the volume root.
The Rust runtime model also checks watch directories and per-source
extensions. Six synthetic profiles matched all eight diagnostics from the
signed 3.0.4 validator on Fedora x64. The Fedora desktop passed a fresh real
tray restart and returned to the installed shipping GUI.
[Native comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46241041976) ·
[Fedora tray handover](rust/rw02-instance.md#restart-and-quit-from-the-installed-rust-tray-with-live-inventory).

The native storage trial at `e933eb4` also passed on both Windows
architectures, including all 13 path spellings. The local x64 VM passed
127 workspace tests and all 296 C# readbacks in the separate YAML exchange.
At `c792aa0` the clean Fedora x64 workspace passed all 138 tests and all
16 validation steps. The six new source-validation profiles subsequently
matched C# on both Ubuntu and both Windows architectures. Each Ubuntu
workspace passed 138 tests, Windows ARM64 passed 131, and the local Server
2025 x64 VM passed 130. The Windows ARM64 run also observed the three
short-name markers on the encrypted SMB 3.1.1 share. The local VM released
its 3072 MiB after the run. [Native source validation](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46241852237).

The CodeQL coverage check found an outdated Linux expectation for the
Windows-only path adapter. Both original reports include all 69 files.
The adapter has semantic coverage on Windows and the shared watch-source
validator has semantic coverage on both targets. The verifier now requires
exactly one row per tracked file with the expected target-specific status.

The first RW-03 product adapter reads transfer mappings, tombstones and the
account sync times from detached SQLite v1 backups. On Fedora x64 the reader
matched every field in four C# fixtures and six backups taken after the signed
3.0.4 worker quit. Three additional cases covered an older v1 layout and refusals
for a newer schema and a detached WAL set. At `bbf7ac1` the local Windows x64
VM passed the same 13 comparisons and all 40 native workspace tests. The
checked-in corpus and refusal cases also passed on native Windows ARM64
and Ubuntu x64/ARM64. The installed WPF backup trial passed on the private
ARM64 desktop. Its ordinary desktop had another window covering the client.
On November 29 at `0fc0be9`, all four native targets passed the Rust/C#/Rust
album exchange in both path modes. Linux x64 and ARM64 each passed 55 Rust
tests, and Windows x64 and ARM64 each passed 49. The local 3072 MiB Windows
x64 guest shut down after both original compiler archives passed. On Fedora the
product reader also matched twelve worker databases across the before, pending
and completed stages of a repair.
At `9186965` the Rust scalar matched all 17 UTC cases and five New York
cases with a supplied local offset on Fedora x64 and Ubuntu x64/ARM64.
Both native Linux architectures passed 58 workspace tests. Windows ARM64
and the local Windows x64 VM each passed 52, including the three new scalar
cases. The product writer now saves and completes typed repair intents.
On Fedora x64 the shipping C# and Rust stores agreed on all 29 operations
in the two path case modes. The independent readback checked all four
tables in ten closed databases. At `2898ef2` the same 29 operations passed on
native Ubuntu x64/ARM64, Windows ARM64 and the local Windows x64 VM. The Linux
targets passed 75 Rust tests each and the Windows targets passed 70 each.
The local guest shut down and released its 3072 MiB slot.
At `e2caa31` the product's WAL backup comparison passed on Fedora x64,
Ubuntu x64/ARM64, the local Windows x64 VM and the native Windows ARM64
runner. SQLite replay and C# readback distinguished both generations in
both path case modes. At `b87dcf5` both Windows architectures passed 78
workspace tests after the Clippy correction and the Linux hosts each passed
85. The Windows combined-profile
selections also include the legacy timestamp sources introduced at `9186965`.
The shipping C# worker restarted from Rust product backups after a download,
upload, deletion and interrupted timestamp repair on all four target platforms.
Each run checked the stale donor refusal and the exact backup consumed by the
second worker. The native hosted runs passed at `9390302`; the local Windows
x64 guest passed at `e7eb65e` with the same Rust product sources.

The new pre-migration backup preserves known v0/v1 layouts, including missing
optional tables. All four native platforms passed the 64 corpus configurations
and the refusal and WAL tests. Windows passed 82 workspace tests per target
and Linux passed 89. The local Windows guest shut down after its run with
3072 MiB. On Fedora the C# store also initialized and reopened all 64 backup
copies with the expected account history.

The Rust initializer now holds one writer reservation across backup, creation
of missing tables and the one-time account history backfill. At `025a367`
the Fedora workspace passed 95 tests. After terminating the initializer during
30 pending schema writes, the shipping store reopened all 30 recovered profile
copies and the two complete v1 controls. The original interrupted journals
remained available for inspection.
At `a93ba03` all four native targets passed the Rust/C# comparison for
32 profiles in both generations and four worker restarts each. Windows
x64 and ARM64 each passed 88 workspace tests, and Ubuntu x64 and ARM64
each passed 95. The local Windows x64 VM shut down and released its 3 GiB
slot.
[Initialization and recovery evidence](rust/acceptance.md#rw-03-initialization-of-existing-databases).

At `5a1afc1` the Rust storage worker records the last successful transfer
per account, drains accepted writes on shutdown and reports failed attempts.
Ubuntu x64 and ARM64 each passed 106 workspace tests. Windows ARM64 and the
local Windows x64 VM each passed 99. Each target also passed four two-language
profiles, including two real SQLite lock failures followed by successful
retries. The 3 GiB local guest shut down. On Fedora the product read the
original transfer times from nine shipping-worker databases and recovered
the preceding state after four pre-commit process interruptions. In the
configuration trial a shipping save replaced the file even while
SQLite held the writer. The sync engine still needs to report its own
successful transfers to the storage worker.
[Account transfer history and native checks](rust/acceptance.md#rw-03-recording-successful-transfers).

At `41f4c91` the initializer seals both original files before the first schema
change. The Fedora x64 workspace passed 115 tests. Readers from the signed
3.0.4 Flatpak opened four Rust-restored profiles. Both verification and
restore refused all 14 damaged or mismatched donor cases. Four interrupted
initializers also preserved the original database and the complete backup.
Ubuntu x64 and ARM64 each passed 115 workspace tests, Windows ARM64 and the
local x64 VM each passed 107. All four native targets repeated the four
shipping reads and fourteen refusal cases. The local memory limit was 3 GiB.
The paired initializer now requires a digest from its caller's prior
validation. In four Fedora x64 trials a same-length save after approval
was refused before the first SQLite change or backup reservation. Restoring
the approved bytes allowed all four generations to complete.
Rust now validates the five watch and retry integers. The ordinary migration
caller still needs to apply all configuration rules to the original bytes
and establish exclusive ownership across old and new writers.
At `58de610` Ubuntu x64 and ARM64 passed 118 workspace tests each.
Windows ARM64 and the local Windows x64 guest passed 110 each. Each target
also refused all four stale approvals before SQLite opened, recovered four
valid profiles and rejected fourteen damaged or mismatched recovery sets.
The local 3 GiB guest shut down. On the hosted ARM64 default desktop a
full-screen WWAHost window covered the installed WPF Quit target. The
private-desktop upload, backup and restore passed.
[Paired recovery protocol](rust/acceptance.md#rw-03-paired-configuration-and-database-recovery).
At `84d31f7` the ordinary ARM64 editor reopened the same HWND, and the
local x64 guest ran the ordinary editor and its wgpu control. Both Windows
architectures passed the combined storage trial and five upload-body retries
with the updated filesystem sources. The 3 GiB guest shut down after testing.

Windows ARM64 desktop observations remain required. [Pre-migration backup](rust/acceptance.md#rw-03-backup-before-initializing-an-older-profile) ·
[Product WAL backup evidence](rust/acceptance.md#rw-03-product-wal-backup) ·
[Repair transaction evidence](rust/acceptance.md#rw-03-timestamp-repair-transactions) ·
[Timestamp observations](rust/acceptance.md#rw-03-timestamp-repair-decoding) ·
[Four-table readback and album writes](rust/acceptance.md#rw-03-album-ownership-and-repair-records).
[Storage result](rust/acceptance.md#rw-03-transfer-history-reader) ·
[Deferred Windows ARM64 observations](rust/acceptance.md#deferred-windows-arm64-tests).

The signed 3.0.4 Flatpak on Fedora x64 and native Ubuntu x64 and ARM64 supplies a restart reference for an
offline edit that keeps the original path, inode and size. The second worker
uploaded only the changed file. Its mapping and account history advanced,
and the unchanged control kept its original SQLite row. On the same three
captured uploads, the native x64 Rust held-file code matched the shipping legacy
IDs and both request-body hashes. The product worker comparison belongs to
RW-04. RW-02 also records the estimated work to integrate the tested realtime
adapter. [Restart and multipart evidence](rust/rw01-behavior-contract.md#equal-size-edit-between-two-installed-worker-runs) ·
[Realtime integration estimate](rust/rw02-stack-decision.md#realtime-adapter-integration).

The local Windows Server 2025 x64 VM passed the connected RDP and
mixed-DPI trials with 96- and 192-DPI displays. Windows ARM64 still
needs both observations. Its runner reported a single 96-DPI console
display, and the user currently has no separate ARM64 test system.
[Local x64 display trial](rust/rw02-windows-display.md#local-windows-server-2025-x64-display-trial) ·
[ARM64 console](rust/rw02-windows-display.md#native-arm64-editor-frames-after-the-selection-fix).

On the hosted Windows ARM64 console at `3b53bd7`, Explorer and the WinRT
sender ran as the same user at high integrity. Windows accepted both test
messages on each console and exposed them in notification history. The
screen observers found no matching banner in 76 sweeps with Do not disturb
on or 89 with it off. The latter console restored the original setting.
[Original observations and both archives](../tools/rust-qa/windows-services/toast-history.md#reading-sender-and-explorer-integrity-on-arm64).

The local Windows guest has a 3072 MiB ceiling and one shared QEMU slot.
The latest boot reported 3,221,225,472 base bytes and no hotplugged RAM.
Three closed QA overlays moved from the host's memory-backed temporary
directory to its private VM directory on SSD, freeing 3.38 GiB of tmpfs
space. The five launch-limit tests passed. [Local VM setup](../tools/rust-qa/windows-local/README.md).

The same limit held during the install, rollback and reinstall at
`1199b53`. After the private upgrade the standard user's process list
contained the observer itself (PID 7292) and no WPF process. The separate
administrator inventory was empty and the Rust preflight kept its writer
veto (exit 21). The guest shut down through ACPI, released the exclusive
slot and removed both overlays. [Installed path and process inventory](../tools/rust-qa/instance/cross-session/installed-writer.md#installed-path-and-process-snapshot-after-commit).

The ordinary Windows x64 GUI build now includes the CPU painter previously
measured in a separate retained-window executable. It selects the GDI path
when DX12 reports the Microsoft Basic Render Driver for a compatible root
surface. The first ordinary build recreated its window on every reopen. The
local VM comparison uses this compiler output and a stock wgpu control
with the same source revision and inventory worker.
At `f997ee8` the archived native compiler source matched the Fedora offline reconstruction byte for byte. The local guest passed all 32 tests in five executables. The ordinary editor delivered 146 complete GDI frames and the wgpu control displayed the same two edits. The same ordinary executable passed connected RDP and mixed DPI at 96 and 192 DPI. [Native display result](rust/rw02-windows-display.md#ordinary-x64-editor-on-two-rdp-displays-at-f997ee8).
[Guest procedure](../tools/rust-qa/windows-local/cpu-painter.md) ·
[Earlier retained-window measurements](rust/rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053).

The complete same-host comparison of `f997ee8` measured all eleven WPF limits.
Seven passed. The Rust editor exceeded the visible working set (183.80 MiB
against 141.97 MiB), idle close and reopen (25.28 and 228.25 ms) and scan reopen
(363.67 ms against 30.92 ms). Each of six runs completed both 100,000-file passes.
[All medians, limits and original archives](../tools/rust-qa/windows-local/performance.md#complete-repeat-with-the-file-observer).

The ordinary x64 compiler now builds the editor with a retained HWND and
the DX12 memory-usage hint. Two independent offline preparations reproduced
the same compiler sources, notices and 158-package graph. Fedora passed all
46 GUI tests including the three autostart argument cases. Cross-Clippy passed
for the projected Windows x64 editor. On the local VM `4176ed7` passed all
eleven same-host WPF limits. Its visible job used 55.13 MiB. Idle and scan
reopen p95 were 10.73 and 18.32 ms. All 726 file-qualified reopens bounded
by another close delivered a full editor mesh transfer during that interval.
The five test executables from that build passed 35 native tests. The
ordinary editor ran beside the wgpu control on the isolated console. It kept
the draft and focus across actual WARP device replacement. Over connected
RDP its original HWND rendered edited text at both 96 and 192 DPI.
[Console tests and controls](../tools/rust-qa/windows-local/cpu-painter.md#retained-ordinary-editor-at-4176ed7) ·
[Visible device replacement](rust/rw02-windows-window.md#device-recovery-in-the-ordinary-x64-editor-at-4176ed7) ·
[Two RDP displays](rust/rw02-windows-display.md#retained-ordinary-x64-editor-on-two-rdp-displays-at-4176ed7).
[Compiler source and graph](rust/rw02-gui-dependencies.md) ·
[Local WPF comparison](../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-4176ed7).

On the local x64 guest `6eb3a12` passed 36 native tests, visible WARP
device recovery and four activation trials using the ordinary executable.
It again met all eleven same-host WPF limits. Each of 827 bounded
reopens included a full GDI transfer. In 826 cases the transfer also
met the independent file-activity timing condition.
[Original performance measurements](../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-6eb3a12).
The same executable drew the edited field at 96 and 192 DPI in a connected
RDP session. [Local dual-display result](rust/rw02-windows-display.md#local-x64-rdp-and-both-displays-at-6eb3a12).
Explorer opened it both from hidden startup and after a normal Close.
After loss while hidden, the device was released and the worker completed
six further inventories. The observer timed out waiting for destruction
of the original HWND. On Fedora x64 the editor at `c15b0aa` also retained
the user's Close when the device was destroyed during its native callback.
The X11 window retired before another inventory and explicit activation.
The original Wayland surface was still mapped under Mutter after eight seconds.
At `1e769b4`, Mutter retired the original surface before explicit activation.
Both Fedora desktops recovered the focused editor, and the same worker in each
trial inventoried a new file while closed and another after reopening. Separate
visible-loss controls also passed on both desktops.
With an Intel Iris Xe the same Wayland Close retired the original window.
Explicit Open rendered the recovered editor on llvmpipe.
At `8357fe7` the local Windows x64 guest also passed all three device-loss
cases. Both the already hidden HWND and the HWND receiving WM_CLOSE were
destroyed before explicit Open. The same worker completed another inventory
while closed and after reopening. [Three original native trials](rust/rw02-windows-window.md#native-window-destruction-before-an-explicit-open-at-8357fe7).
At that same revision all 37 x64 GUI tests passed on the 3072 MiB local guest.
The ordinary and stock display controls each changed 177 filename pixels.
The ordinary renderer completed 157 GDI transfers. The second process,
foreground keyboard launch and both Explorer actions returned to their original
GUI and worker. [Native tests and edits](../tools/rust-qa/windows-local/cpu-painter.md) ·
[Four activation cases](../tools/rust-qa/windows-local/activation.md).
In connected RDP the same x64 GUI drew the edited filename on both 96- and
192-DPI monitors. Eight WPF resource limits passed, idle reopen exceeded its
limit by 1.08 ms, and two idle presentation rates lacked a positive control.
The three Rust scans completed all 798 bounded reopens with file-qualified
editor frames. [Local WPF results](../tools/rust-qa/windows-local/performance.md#retained-ordinary-x64-editor-at-8357fe7) ·
[RDP and mixed DPI](rust/rw02-windows-display.md#local-x64-rdp-and-both-displays-at-8357fe7).
[Earlier Windows recovery](rust/rw02-windows-window.md#visible-and-hidden-device-loss-in-the-local-x64-editor-at-6eb3a12) ·
[Linux results](rust/rw02-graphics.md#native-close-during-device-loss).

In a separate three-WPF/three-Rust trial on the same 3072 MiB guest, the
unchanged `8357fe7` GUI met all eleven limits. All six deliberate reopens
produced three complete editor transfers after a direct native reading
of the original window's visibility. Idle reopen p95 was 12.53 ms against
18.68 ms. Scan reopen p95 was 16.37 ms against 25.94 ms. Two independent
readbacks of the original archives produced the same result. The guest
shut down and released its shared slot.
[Same-run limits and original archives](../tools/rust-qa/windows-local/performance.md#direct-observation-of-the-same-hwnd-during-the-two-calibration-reopens).

The ordinary ARM64 compiler at `1dc36ee` now applies the measured retained DX12
settings to the current editor. Offline reconstruction, graph verification
and ARM64 cross-Clippy passed. At `483283e` the ordinary native editor
met all eleven limits in three paired WPF/Rust trials. Startup was 210 ms
and inventory reopen p95 was 4.40 ms. All six subjects completed both
100,000-file passes. The original archive records the idle presentation
controls. A second comparison at `19bcd33` also met all eleven limits
and recorded 582 successful DXGI presentations during the scans. In 561
of the 582 reopens a complete presentation occurred after confirmed
visibility and before the next Close, with file activity on both sides.
Both the earlier build and `3478f92` retained the backwards selection
and focus across ordinary second launch on their private 96-DPI desktops.
On each Default desktop another window covered the editor field. The
updated selection observer at `19bcd33` directly observed the original
hidden HWND and its owning thread before second launch restored the selection.
The user currently has no separate Windows ARM64 desktop for mixed DPI or RDP.
[Native ARM64 performance comparison](../tools/rust-qa/gui/windows-arm64/performance.md) ·
[Original selection observations](rust/rw02-windows-text.md#original-hwnd-while-hidden-at-19bcd33).

The four-target offline resolution at `620b86f` combines the ordinary GUI
with the reviewed storage and transport sources. Three independent
reconstructions matched all 20 outputs. The x64 painter adds three packages
and enables the previously reviewed `syn/extra-traits` feature. ARM64 keeps
the selected DX12 renderer. [Source selections and original notices](rust/rw02-combined-profile.md#ordinary-editor-with-the-combined-transport-and-storage-graph).

At `7caa663` one offline Fedora x64 compiler invocation built both the
ordinary editor and the storage and transport executable from this graph.
The latter passed all five held-file cases. X11 and Wayland ran the same
editor ELF, restored the backwards selection on the focused filename
field after second launch and accepted its replacement. Both desktops
also completed the four tray and lifecycle scenarios. Each of the two
native executables contained the full original bytes of all five reviewed
fonts in a read-only load segment.
[Programs, compiler and desktop originals](rust/rw02-combined-profile.md#two-native-fedora-x64-executables-at-7caa663).
[Native font bytes and licenses](rust/rw02-combined-sbom.md#font-bytes-in-both-ordinary-fedora-x64-executables-at-7caa663).
On native Ubuntu at `b8cd1ad` x64 compiled 340 packages and ARM64 compiled
339. Both original archives passed the independent ELF, X11, Wayland,
AT-SPI and embedded-font checks. [Native Ubuntu measurements](rust/rw02-native-gui.md#ordinary-editor-and-combined-native-build-on-ubuntu-at-b8cd1ad).
The Ubuntu builds at `2980ed1` also archived the same 66 source files as the
Fedora reconstruction. Both detached desktop and embedded-font reports
matched the originals byte for byte on x64 and ARM64.
[Native source archives and replay](rust/rw02-combined-profile.md#native-ubuntu-source-archives-and-desktop-replay-at-2980ed1).
Both native Ubuntu archives also produced reproducible per-target SPDX documents
and original notice bundles. They identify both programs, all five embedded
fonts in each, and the SQLite and ring symbols in the combined executable.
[Native Ubuntu SPDX and notice bundles](rust/rw02-combined-sbom.md#ordinary-ubuntu-editor-and-combined-executable-at-2980ed1).

The Windows x64 two-program build at `ecd4ed4` passed its storage checks
and five held-file retries on the local 3072 MiB guest. The editor showed
the next filename edit on the original window after reopening. It completed
151 full GDI transfers. Both this program and its separate wgpu control
drained their workers and returned to the original desktop.
[Compiler, fonts and local guest originals](rust/rw02-combined-profile.md#two-native-windows-x64-programs-at-ecd4ed4).

The first ordinary two-program Windows ARM64 job at `f10f327` reproduced the
source selection, then stopped before Cargo build. Its Python launcher looked
up a differently capitalized output-directory key. At `0bd198c` the
corrected launcher compiled 251 packages and produced both native ARM64 PEs.
The editor hid and reopened its original HWND with one DX12 device. The
combined program passed the storage checks and five held-file retries.
Both Windows architectures now have compiler-bound SPDX inventories and
original notice bundles for their dual builds.
[Original compiler failure](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46185552934) ·
[Corrected native ARM64 result](rust/rw02-combined-profile.md#two-native-windows-arm64-programs-at-0bd198c) ·
[Windows SPDX results](rust/rw02-combined-sbom.md#ordinary-windows-compiler-outputs).

All four platforms subsequently ran the editor and combined assessment
at the identical `0bd198c` revision. The x64 VM again completed both
programs with 3072 MiB, shut down and released its slot. All eight images
contained the five original fonts. Two offline runs from each target's
compiler archive reproduced its SPDX and original notice bundle.
[Four-target runtime results](rust/rw02-combined-profile.md#four-native-targets-at-one-revision) ·
[Four target-specific inventories](rust/rw02-combined-sbom.md#four-native-notice-bundles-at-0bd198c).

At `4176ed7` the installed Windows ARM64 worker returned a live backup on both
hosted desktops. The private desktop passed the full two-upload restore.
The Default desktop stopped before the first Quit because another window
covered all sixteen sampled points. At `7105262` each of those points hit
one full-screen `WWAHost.exe` window. The private desktop again completed
both uploads and both real Quit actions. [Native observations at 4176ed7](rust/rw01-storage-contract.md#installed-arm64-worker-and-foreground-at-4176ed7) ·
[Full-screen window and original archives](rust/rw01-storage-contract.md#full-screen-window-covering-the-installed-arm64-client-at-7105262).

On ARM64 at `19bcd33` the held foreground window covering the WPF client
belonged to Microsoft's CloudExperienceHost. Rust returned the backup
from 16 WAL frames. The private desktop completed both uploads and menu
Quits. In a separate notification trial the runner left quiet time after
52 minutes and 30 seconds. The Shell's Show Desktop action did not expose
a stable Explorer surface. The sender never posted the test banner and
the observer restored the original Do Not Disturb state.
[AppModel identity and private restart](rust/rw01-storage-contract.md#appmodel-identity-of-the-covering-arm64-window-at-19bcd33) ·
[Notification trial](../tools/rust-qa/windows-services/toast-history.md#show-desktop-result-at-5ab3940).

At `19bcd33` the Ubuntu CI job passed 572 C# core tests and failed the
existing reconnect-stop test when its final TCP accept returned. The
unmodified 3.0.4 test then passed in five fresh local Linux x64 processes
using SDK 10.0.401. Thirty-two earlier native reports also passed. The
failed job did not time the start of the accepted connection. CI and both
CodeQL workflows completed successfully on the following `b8cd1ad` PR revision.
[Original Ubuntu job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46181266554/job/141091123985) ·
[Following CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46182646377).

At `3422432` Windows x64 and ARM64 each passed 20 realtime unit tests and
53 wire cases. Ubuntu x64 and ARM64 each passed 26 unit tests and 76 wire
cases. Windows x64 ran on the local 3072 MiB guest. All four targets
continued reading albums after Socket.IO rejected the namespace and
avoided the extra event previously observed at `57cd937`. Fedora also
replayed all 24 comparisons with the signed 3.0.4 client and the original
server libraries. The Windows ARM64 display prerequisites above still apply.
[Server observations](rust/rw02-realtime-transport.md#server-rejects-a-namespace-join).

The Windows startup reader now uses the account's UI language and shipping
configuration for the first editor and tray. All four dependency graphs
passed source and feature checks. The signed 3.0.4 reference and the
updated Fedora reader agreed in all 22 startup cases. Linux-hosted Clippy
passed for both Windows targets. Seven processes on Server 2025 x64
compared the Shell and .NET 10.0.12 known-folder lookup. Redirecting
both profile variables made the Shell call fail and .NET select the
redirected LocalAppData directory.
[Compiler evidence](rust/rw02-gui-dependencies.md#windows-startup-language-and-compiler-inputs) ·
[Windows desktop trial](../tools/rust-qa/gui/windows-language/README.md).

At `2e938b1` the first physical Explorer menu and the first editor on
Server 2025 x64 agreed in four fresh starts. Automatic and saved German
used German. Saved English and the redirected English profile used
English. All four processes exited through the real menu. The guest
passed 32 GUI tests and all 15 native
YAML tests, including reader behavior with a live writer. The 110
synthetic cases supplied 475 comparisons, 330 byte checks and 268
.NET 10.0.12 readbacks. Fedora x64 passed 43 GUI tests and four
private X11 editor/tray comparisons with the signed 3.0.4 reference.
[Original Windows GUI and worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867609/artifacts/15267267153) ·
[Settings compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867756/artifacts/15266677048).

At `5570c18` three fresh Windows 11 ARM64 editors showed the expected
language on the private input desktop. The native UI culture was `en-US`.
Automatic and saved English displayed English, and saved German displayed
German. All three workers stopped and the original console was restored.
Five separate selection and display checks in the same job failed.
[ARM64 observations and archive](../tools/rust-qa/gui/windows-language/README.md#windows-11-arm64-result).

At `0b006b9` all five ARM64 display checks reached their real windows.
On the private desktop the selection survived reopening and both native
GUI variants showed the edited pixels. On the default desktop another
window covered both fields. The two observers stopped before input.
[Original ARM64 images and selection](rust/rw02-windows-display.md#native-arm64-editor-frames-after-the-selection-fix).

At `0b006b9`, the 3072 MiB offline x64 guest repeated Japanese filename
composition on the ordinary GUI built at `2e938b1`. UI Automation
confirmed the committed あ after Enter. The original keyboard and
language list returned, and the guest shut down with the temporary
capability removed. [Local composition trial](rust/rw02-windows-ime.md#local-x64-composition-after-the-startup-language-change).

At `b6844c1` all three ARM64 MSI trials installed and removed 3.0.4.
The installed secondary reactivated the original Rust window and worker.
In the opposite order Rust reopened WPF on both desktops. WPF's own menu
Quit passed on the private desktop. On the default desktop another
window covered all 16 tested points. An isolated interpreter test now
covers the missing GUI source import that stopped the `0b006b9` jobs.
[Three native activation results](rust/rw02-instance.md#installed-arm64-activation-after-the-startup-language-change).

At `d4641e5` the ordinary Fedora x64 GUI passed 42 native tests and
registered with the same tray watcher after five replies reporting a missing
method. The tray menu reopened the original window and Quit drained the original
worker. The retained control failed to register after the same delayed export.
At `e81d712` both native Ubuntu jobs repeated the five rejections, reopened
the original window and passed Quit. Both original archives were verified.
[Wire observations and executable comparison](rust/rw02-linux-services.md#tray-watcher-that-exports-its-interface-late).

At `047ed14` the Linux GUI matched the signed 3.0.4 Flatpak for a nonleading,
mixed-case autostart flag with and without a tray. The Fedora Rust executable
passed 43 native tests, four X11 and four Wayland argument cases. Three X11
secondary launches preserved the original window and worker.
Ubuntu x64 and ARM64 repeated the four X11 launches and 43 tests.
Two Ubuntu snapshot errors interrupted the separate ARM64 Plasma panel
setup. At `7d31a07` the ARM64 fixture can recover the identical,
digest-pinned binary package from the official Ubuntu Ports archive.
At `0397d58` both native desktops completed all panel, startup and
late-watcher trials. The snapshot supplied the complete package sets.
[Both native panel archives](rust/rw02-plasma.md#panel-activation-and-artwork).
[Signed reference and Rust results](rust/rw02-instance.md#linux-background-arguments-on-the-primary-and-secondary).

The local Server 2025 x64 guest passed all 30 native GUI tests at `f0f1b61`
in five executables. QMP confirmed 3072 MiB, zero hotplug and no network
controller. The guest shut down and released its slot.
[Guest readback and both compiler archives](../tools/rust-qa/windows-local/README.md#native-gui-tests-at-f0f1b61).

The Windows ARM64 runner at `f0f1b61` again exposed one 1024 × 768,
96-DPI console display. On the default desktop both filename checks stopped
before input because a foreign HWND covered the field. Both private-desktop
frame comparisons, selection restoration and both Quit checks passed.
Mixed DPI and connected RDP on Windows ARM64 remain open.
[ARM64 source-display run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146597981) ·
[Original archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146597981/artifacts/15264417989).

At `048b0d7`, Orca spoke the four focused controls of the ordinary installed
Flatpak in German and English on both Ubuntu x64 and ARM64. Both targets
used their existing application accessibility proxy. The separate unpackaged
x64 language trial found the test watcher's bus name before its object was
available. At `68a8123` each native job passed its four language starts
and its installed Orca comparison. [Original Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46141403406) ·
[Repeat with the watcher correction](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46142640444) ·
[Compiler and installed controls](../tools/rust-qa/gui/flatpak/README.md#installed-reader-from-the-ordinary-compiler-directory).

Both Ubuntu targets repeated the four starts, installed Orca and all
40 native GUI tests at `fd14d4c`. Each original ZIP preserved the ELF
and its matching compiler, registry and unit-test evidence under the
public filenames. [Ubuntu build and archive readback](rust/rw02-gui-dependencies.md#offline-compiler-inputs-for-the-ordinary-linux-gui).

The ordinary Fedora x64 ELF passed all 40 native GUI tests and spoke all
eight focused labels in the installed ref. On X11 it followed four
accessibility settings on the same window. On Mutter, Orca announced the
password field and masked its input. A concurrent build had truncated
the compiler stream during the first local attempt. The repeat used
separate staged evidence, a per-directory build lock and a freshly
compiled AccessKit library. [Fedora compiler and desktop evidence](rust/rw02-native-gui.md#ordinary-linux-compiler-and-orca-in-the-installed-flatpak).

The combined Fedora x64 profile at `f47753b` linked 403 units across
338 packages, passed Clippy, its renderer smoke test and all five
held-file uploads. Two independent readbacks reproduced its native ZIP,
SPDX inventory and notice archive byte for byte.
[Combined result and original licenses](rust/rw02-combined-profile.md#linux-accessibility-adapter-in-the-combined-profile).

On Windows 11 ARM64 at `e610d61`, three Tab presses moved native focus from
the filename through the protected password and language button to Quit.
Space closed the original GUI and its inventory worker and restored the
original desktop. The separate default-desktop display checks in the same
job failed. [Keyboard, process exit and original archive](rust/rw02-windows-services.md#keyboard-activation-of-the-visible-windows-arm64-quit-button).

At `446fc1f` the local Server 2025 x64 guest passed all 30 GUI tests in
five native test executables as the standard user. QEMU reported 3072 MiB
of RAM. The guest shut down through ACPI and released its slot.
[Local run and original compiler archives](../tools/rust-qa/windows-local/README.md#native-gui-tests-at-446fc1f).

The Fedora x64 Flatpak check recorded at `70f9713` used the staged
editor built from `c63d91c`. Two launches of the same installed commit
showed the respective saved German and English languages.
All eight visible labels and both initial tray menus matched. The
unmodified Unix accessibility adapter did not expose those windows to
the external AT-SPI client. A GTK control was visible on the same test
desktop. On unpackaged X11 and Mutter the private German-first trials
now set the editor's language independently of Orca and the desktop.
[Installed Flatpak](../tools/rust-qa/gui/flatpak/README.md) ·
[Desktop and Orca controls](../tools/rust-qa/gui/tray-loss-quit.md#starting-the-german-editor-on-an-english-test-desktop).

In the private Flatpak build at `9cbbf41`, Orca spoke all four
focused controls in each saved language. The external reader matched
both applications to the original Flatpak proxies. The same ref also
started and exited with no accessibility bus. At `1862b75` the ordinary
Fedora GUI compiled from 372 authenticated archives, matched all 289
compiler units to its native graph and passed all 40 tests.
[Installed screen reader comparison](../tools/rust-qa/gui/flatpak/README.md#screen-reader-comparison-on-installed-refs) ·
[Ordinary Linux compiler inputs](rust/rw02-gui-dependencies.md#offline-compiler-inputs-for-the-ordinary-linux-gui).

At `9d4d550`, the SQLite preflight read the committed version from the
WAL on all four native targets. Two newer profiles retained every original
byte and filename. A supported read-only file was also refused, and the
writable control passed a real update and rollback. The 3 GiB Windows x64
guest ran both Rust and C# and shut down after the trial. The separate
Windows ARM64 recovery fixture failed to compile its copied storage source.
At `fc2738f` both native readers recovered all eight cases, including
two full FAT16 volumes, and C# passed 208 assertions. The local reinstalled WPF editor
also showed the exact Unicode album from a returned native Rust document
and preserved all four input files through an orderly tray Quit.
The Fedora YAML reader matched the signed 3.0.4 reference for all 34
ordinary profiles at `d9b9e72`, then for the 89 comparisons including
explicit scalar tags at `c63d91c`.
[Database evidence](rust/rw02-storage-inputs.md#schema-version-in-a-quiescent-wal) ·
[ARM64 recovery repeat](rust/rw02-storage-faults.md#recovery-through-the-existing-profile-opener-at-fc2738f-2026-11-28) ·
[Returned Windows profile](../tools/rust-qa/instance/cross-session/transaction/rust-return.md#local-windows-x64-result) ·
[YAML comparisons](rust/rw02-yaml.md#explicit-scalar-tags-on-typed-properties).

At `bb3afd5`, the Fedora YAML reader also passed all 45 signed float
comparisons and all 14 scalar-alias comparisons. The signed 3.0.4
assemblies reopened, validated and saved 20 Rust outputs. Separately,
a Linux GUI built from the staged `c63d91c` sources selected the
correct initial editor and tray language on all four Fedora desktops.
The running inventory worker honored the same profile. The ordinary GUI
integrated the current settings library at `c361c69`. Replaying the four
complete source reports reproduced all four target digests.
The ordinary binary subsequently passed all 40 Fedora tests, the four
signed language comparisons and both installed Flatpak startup cases.
Mutter retained the selected filename range after a normal second launch.
[Ordinary editor and installed Flatpak](rust/rw02-native-gui.md#ordinary-linux-startup-language-at-c361c69).
Both native Ubuntu architectures repeated all four language starts at
`17437d0`. Each first editor and first tray menu used the expected
language and all eight sessions exited normally.
[Ubuntu x64 and ARM64 jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46139648505).
An independent review matched the GUI and compiler sources to `446fc1f`,
traced the single Linux primary's language read to both the editor and the
first menu, and checked the four Fedora settings against the signed reader.
With the same ordinary sources, the private Flatpak adapter also passed
all eight Orca focus checks under the original package permissions.
[Installed screen reader on the current sources](../tools/rust-qa/gui/flatpak/README.md#orca-with-the-ordinary-gui-and-current-settings-reader).
[Typed YAML values](rust/rw02-yaml.md#grouped-floats-and-untagged-scalar-aliases) ·
[Linux startup language](rust/rw02-native-gui.md#saved-language-at-linux-editor-and-tray-startup).

At `14541fb` the local Windows x64 VM also executed the complete synthetic
YAML exchange. The two native programs preserved all 110 original files,
passed 330 byte checks, 475 Rust comparisons and 268 C# comparisons.
All 14 Rust tests and three source-filter tests passed. The host verified
the 255 files returned from the guest. A clean Fedora x64 run at
`cdfd328` passed the same comparison counts.
[Windows guest run](../tools/rust-qa/windows-local/yaml.md) ·
[Fedora readback](rust/rw02-yaml.md#grouped-floats-and-untagged-scalar-aliases).

At `c268a82` the Fedora x64 editor showed the German and English notice
after its tray watcher exited. A normal second launch reopened the same
window after the worker found another synthetic JPEG. Pressing Space on
Quit ended the original worker and GUI and released the D-Bus name.
The Windows editor exposes the same action when its tray is unavailable.
At `a7d42dc` the Windows tray adapter also preserves the running GUI and
tracks the outstanding icon after a failed version handshake and withdrawal.
The three partial-registration API responses were exercised in the model.
The local Windows x64 VM ran the ordinary GUI at `245a921` and passed
all 30 native GUI tests. After Explorer refused the icon on a private
input desktop, UI Automation invoked the visible Beenden button.
Worker and GUI both exited successfully and the original desktop returned.
The first x64 and ARM64 observations recorded the worker exit before tray
cleanup. The observer at `07c0d70` accepts either completion order before
the final drain and passed the x64 repeat on the same binaries.
The native ARM64 repeat also passed the visible button and shutdown
check. The two separate editor observations on the runner's Default
desktop failed. Mixed DPI and connected RDP on ARM64 remain open.
[Fedora desktop record](../tools/rust-qa/gui/tray-loss-quit.md) ·
[Local x64 console and original logs](../tools/rust-qa/windows-local/README.md#visible-quit-when-the-windows-tray-is-unavailable) ·
[ARM64 repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46128570840/job/140928524047) ·
[Windows tray and shutdown trial](rust/rw02-windows-services.md#partial-windows-tray-registration).

On Ubuntu ARM64 at `245a921`, X11 and Mutter both retained the backwards
filename selection after an ordinary second launch. The Tab key reached
Quit on both desktops and Orca spoke both translations. The paired
Fedora render comparison also passed at 100% and 150% scale with the new
button. [Ubuntu editor and speech](rust/rw02-native-gui.md#ubuntu-arm64-selection-and-quit-focus-at-245a921) ·
[Six-frame pixel measurements](../tools/rust-qa/windows-cpu-paint/headless/README.md#editor-with-a-window-quit-button).

The local Server 2025 x64 guest also repeated the ordinary private MSI
transaction at `2e7a0f3`. Two process queries found no WPF worker after
commit, the installed WPF path was absent, and the private successor
still refused writes. Four profile digests matched across the measured
transitions, including restoration of 3.0.4. This checks the installed
paths on the observed host. Full writer exclusion remains open.
[Original transaction, data digests and rollback](../tools/rust-qa/instance/cross-session/installed-writer.md#installed-path-and-process-snapshot-after-commit).

The Fedora x64 portal client now decodes a selected directory URI into
the original Unix filename bytes. At `c7c614f` two installed Flatpak trials
opened `Grüße #2 %2F` and lost access after revocation while the control
grant remained readable. Both native host chooser trials also passed.
Both installed trials passed again on Ubuntu ARM64 at the same revision.
On Fedora the installed client then resolved the exact host label through
the portal attribute and the v5 interface while accessing the selected
directory through its grant. At `3116139` the Ubuntu ARM64 client displayed
the grant path under Documents v4 on both X11 and Wayland. Both fresh
clients verified revocation and read the surviving control grant.
[Display-name readback](rust/rw02-portal-dialog.md#resolving-the-display-name-inside-the-installed-flatpak).
On Fedora x64 both installed clients also opened a saved subfolder and
read its label through the held directory with the session bus unavailable.
After the parent grant was revoked, both returned `ENOENT` while the
original marker remained on the host.
The Ubuntu ARM64 repeat at `5aeb45f` passed under X11 and Wayland with
Documents v4. The saved FUSE path remained the label with the bus offline.
[Native subfolder trials](rust/rw02-portal-dialog.md#reopening-a-subfolder-of-an-existing-grant).
The editor at `b71b573` retained its focused field, backwards selection
and first keystroke after reopening on Mutter and X11.
The ordinary Windows x64 executable from `03b0b8e` also retained the
selection across close and a second launch. Without resetting focus,
Shift+Left extended the left edge and typing `x` produced
`Gx – Sommer.jpg` in both native text interfaces.
[Two x64 console runs](rust/rw02-windows-text.md#backward-filename-selection-across-an-ordinary-x64-second-launch).
[Folder results](rust/rw02-portal-dialog.md#opening-and-revoking-a-directory-with-an-escaped-name) ·
[Editor results](rust/rw02-native-gui.md#filename-selection-after-a-normal-close-and-second-launch).

Both Ubuntu worker-budget trials at `d118426` passed all eleven limits
using the native pairs from `9487dbe`. The ordinary Windows ARM64 sender
posted successfully in Shell application mode. A repeat observed the
foreground window in all 87 screen sweeps. A second observer completed
92 passes without finding the notification title and body. Windows retained
both messages and restored Do not disturb. Banner visibility remains open.
[Ubuntu budgets](rust/rw02-performance.md#retained-worker-budget-on-ubuntu-x64-and-arm64-at-9487dbe) ·
[ARM64 original send and screen observations](../tools/rust-qa/windows-services/toast-history.md#foreground-and-desktop-root-coverage-on-windows-arm64).

Two offline builds on native Ubuntu ARM64 at `378b36a` produced identical
executables and identical modified Wayland relinks. Both passed all five
held-file upload cases. Independent reconstruction reproduced the 446-package
SPDX inventory and the notices archive byte for byte.
[Native ARM64 compiler and archive comparison](rust/rw02-combined-profile.md#native-ubuntu-arm64-digest-inventory-at-378b36a).

The local 4 GiB Windows x64 VM passed all three physical Explorer menu
selections with the GUI from `56b7ae8`. Open focused the original editor,
Restart drained worker 3412 before spawning worker 6396, and Quit ended
both processes and removed the icon. Offline replay passed. The same VM
previously refused an ordinary NTFS replacement of two open synthetic
configuration files at `fa337fa`. Independent readback confirmed the
original names, file IDs and bytes.
[NTFS save trial](rust/rw02-cross-session.md#ordinary-replacement-of-two-rust-owned-config-files-on-ntfs) ·
[Explorer menu trial](../tools/rust-qa/windows-launcher/tray-menu.md#local-server-2025-result-at-56b7ae8).

On Fedora x64 the hidden Linux GUI registered with five successive private
watcher owners. Only the two current accepting owners made its tray
available. The GUI stayed hidden through both late replies and drained on
desktop Quit. On two isolated Plasma desktops the x64 GUI registered
again after a KDED module reload. Physical Open, Restart and Quit worked.
The English editor button updated the visible menu. All 31 GUI compiler
inputs in these local Plasma runs match `c1171b9`. The native Linux GUI suite passed
39 tests. Clippy passed on native Linux x64 and for both Windows targets,
including the separate Windows worker allocation adjustment.
[Five watcher owners](rust/rw02-linux-services.md#watcher-handover-in-the-original-background-gui) ·
[Original panel captures and worker results](rust/rw02-plasma.md#native-linux-x64-menu-and-watcher-reload).

The local 4 GiB Server 2025 guest ran all 28 Windows x64 GUI cases at
`02d4460`. The 11 tray cases and the two worker restart cases passed.
The Quit-during-restart case received Winsock error 10035 on its private
test socket. The observer now sets blocking mode on the accepted socket
before reading the child's PID. The tray owner also joins its worker
thread on early return. The two ownership tests passed on Fedora and
both Windows targets passed Clippy. On the same 4 GiB VM all 29 cases at
`cdb69d4` passed, including close during a restart and dropping the owner
with a sender still alive. All five original test logs verified.
[Native result and compiler inputs](../tools/rust-qa/windows-local/README.md#gui-worker-quit-during-restart-at-02d4460).

On a native Windows ARM64 console the notification state changed from
quiet time to `QUNS_APP` after 49 minutes and 30 seconds. None of the
131 samples in 65 minutes reported `QUNS_ACCEPTS_NOTIFICATIONS`. The
strict test stopped before sending and restored Do not disturb.
[Original ARM64 traces](../tools/rust-qa/windows-services/toast-history.md).

The installed 3.0.4 WPF worker on the local x64 guest completed one
upload before its ordinary tray Quit in RDP. Its process (9076) exited
with code 0 before Rust acquired the endpoint and writer guard in the
console. The config and single SQLite upload row survived. Replay at
`b1e8fb2` verified the original guest ZIP and a separate source supplement.
The opposite start order still allows a legacy writer to run.
[Orderly handover](rust/rw02-cross-session.md#ordinary-wpf-shutdown-before-rust-writer-admission) ·
[Rust-first result](rust/rw02-cross-session.md#installed-304-worker-in-another-session).

Two Windows ARM64 hosted runs observed eight ordered lock events from
five Rust writer processes using one standard SID and two distinct logons.
The interactive and batch sessions each refused a competing writer and
later reacquired the file. Both jobs failed profile cleanup. After 720
seconds in the repeat Windows reported the synthetic profile loaded,
with all seven case processes exited and the temporary account, task,
task folder and staging data removed. An ARM64 console/RDP pair remains open.
[Original writer archive at 8505dad](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46121262901/artifacts/15254108999).

A fresh 4 GiB x64 guest ran the read-only MSI preflight at `3913061` as
a standard user in RDP. Both before first launch and while the WPF
editor was visible, it returned exit 20 for the exact installed 3.0.4
machine package. Independent replay matched both raw outputs, the
installer log and the ordinary WPF Quit. The VM shut down and its
temporary disks were removed. A later x64 MSI trial on the 3584 MiB guest
replaced the installed launch paths after WPF had stopped. Forced failure
restored the original executable. Success removed its shortcut and executable,
and reinstall restored both. The returning WPF opened and quit in RDP
session 2. The YAML, SQLite database and its two sidecars stayed byte-identical.
At `1c5bc66` the private MSI also refused the upgrade when WPF was already
open in RDP. The original window and tray survived until the user selected
Quit. This passed again in the 3072 MiB guest, including rollback, retry
and return to the installed WPF. RI-AC05 still requires exclusion across
the remaining launch window.
[Running WPF and the 3 GiB repeat](../tools/rust-qa/instance/cross-session/transaction/running-wpf.md#windows-server-2025-x64-results) ·
[MSI rollback and return to WPF](../tools/rust-qa/instance/cross-session/installed-writer.md#server-2025-x64-result-at-2ba4006) ·
[Installed MSI preflight and guest archive](../tools/rust-qa/instance/cross-session/installed-writer.md).

Both native Ubuntu runners at `9487dbe` passed the five-owner D-Bus trial,
two ordinary panel activations and all three physical menu selections
after KDED reloaded its watcher. Each replacement worker found two new
files then two unchanged files. Quit left KDED's tray list empty.
Independent readback matched both original Actions ZIPs and the six popup
images. On Fedora the same-host Avalonia budget repeat stopped before
the first scan when inotify refused the first synthetic directory watch.
[Ubuntu x64 and ARM64 results](rust/rw02-plasma.md#native-ubuntu-tray-menu-and-worker-restart-at-9487dbe) ·
[Fedora scan preflight](rust/rw02-native-gui.md#fedora-reference-measurement-after-the-tray-worker-change).

On Fedora x64 the installed Rust test Flatpak re-registered with the new
watcher through the original bus proxy. A separate peer opened the same
X11 window through the exported menu and Quit ended all four original
processes. Both installed second launches and the final uninstall passed.
[Installed Flatpak menu and native identities](rust/rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak).

At `e772fd0` the installed GUI-only trial also passed on Ubuntu x64 and
ARM64. Both original archives matched their Actions digests. On Fedora
the separate worker-enabled trial replaced the original worker through
the installed menu, observed two scans and returned to the signed 3.0.4
GUI after Quit. The Ubuntu installed handover now requests this additional
worker trial.
[Ubuntu artifacts](rust/rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak) ·
[Fedora worker result](rust/rw02-instance.md#restart-and-quit-from-the-installed-rust-tray-with-live-inventory).

On the 4 GiB Server 2025 x64 VM, Explorer activated the retained Rust
GUI from a background start and reopened its original window after close.
Both windows gained keyboard focus and kept their inventory worker.
Independent replay verified the color changes, two native callbacks and
clean Quit for both starts. On Fedora x64 the combined profile at
`2f63c15` passed Clippy, its native smoke test, five upload cases and
the offline Wayland relink. Its SPDX inventory contains 447 packages.
[Explorer results](rust/rw02-windows-services.md#both-explorer-starts-on-windows-server-2025) ·
[Combined build and notices](rust/rw02-combined-profile.md#native-linux-x64-digest-inventory-at-2f63c15).

The same x64 VM passed 35 workspace tests, 18 realtime unit tests, 49
network scenarios and 16 Windows system proxy cases at `a2e54f5`. It
restored the original proxy settings. Five held-file uploads at `6c4a364`
passed and the host reproduced the guest's 258-package SPDX inventory
byte for byte. On Ubuntu x64 and ARM64, each proxy accepted all thirteen
Digest nonce counts from the HTTPS adapter for both SHA-256 and MD5.
[Three native x64 archives](../tools/rust-qa/windows-local/README.md#workspace-realtime-and-combined-on-the-same-server-2025-guest) ·
[Original Ubuntu relay observations](rust/rw02-linux-tls-basic-proxy.md#native-nonce-counts-on-ubuntu-x64-and-arm64-at-a2e54f5).

On Fedora x64 at `00443e0` the Rust adapter passed 24 unit tests and 72
wire cases. For explicitly allowed HTTP origins the relay verified Digest
responses for the original inventory, polling and CONNECT targets, the
exact POST bytes with `auth-int`, and the UTF-8 realm `München`. The
signed 3.0.4 client sent no Digest response for that localized realm.
At `85936d4` Ubuntu x64 and ARM64 each passed the same 24 unit and
72 network cases. Windows ARM64 passed 18 unit and 49 network cases.
[Signed comparison](rust/rw02-linux-basic-proxy.md#localized-digest-realm) ·
[Three original native archives](rust/rw02-linux-basic-proxy.md#native-ubuntu-and-windows-comparison-at-85936d4).

On Windows ARM64 at `ee0bcd2` the ordinary and quiet WinRT sends and
history checks passed on two fresh consoles. Neither physical observer
found a matching popup, including when Do not disturb was off. Independent
readback verified restoration. The Shell reported quiet time. At `c0dd89c`
both installed launch orders reactivated their primary. WPF Quit and
desktop restoration passed on the private desktop. On Default all 16
points hit another window before the menu could open.
[Notification trial](../tools/rust-qa/windows-services/toast-history.md#first-notification-on-a-fresh-windows-arm64-console) ·
[Three installed ARM64 trials](../tools/rust-qa/windows-msi-interop/reverse/README.md#native-arm64-activation-at-c0dd89c).

Two native ARM64 runners displayed filename edits in both Rust GUI
variants at 96 DPI on their private desktops. Each restored its original
desktop. On Default the fields were covered. The runner at `0ae5d1c`
reported no connected RDP session. Native ARM64 mixed-DPI and RDP
measurements remain open. On November 28 the user confirmed that they
currently have no separate Windows ARM64 test system. [Original frame and session observations](rust/rw02-windows-display.md#arm64-source-monitor-focus-at-3d55500).
At `b0fb23c` the current ordinary and retained GUI each produced a
645-pixel filename edit on the private ARM64 desktop. The two Default
trials timed out before capturing the field. The ARM64 console still
reported one 96-DPI monitor and zero connected RDP sessions.
[Compiler, frames and session readback](rust/rw02-windows-display.md#native-arm64-editor-frames-after-the-selection-fix).
The selection trial at `d8386a0` used the archived `b0fb23c` executable.
After the ordinary second launch the first Shift+Left grew the selection
from `üße` to `rüße` and the next `x` yielded `Gx – Sommer.jpg`.
[ARM64 filename selection](rust/rw02-windows-text.md#arm64-filename-selection-on-the-private-console).

New Windows x64 tests for the rewrite run on the local Server 2025 VM.
The GitHub x64 build supplies native executables. Windows ARM64, Linux x64
and Linux ARM64 still have hosted test jobs. Already started mixed runs may
finish. At `30e2a9c` the local guest passed 35 workspace cases, 14 transport
unit tests and all 49 loopback scenarios. The GitHub x64 compiler job
succeeded, and PR CI skipped its Windows test job. At `a8828b5` GitHub
scheduled the two ordinary ARM64 activation orders and the private desktop
trial. [Workspace and guest evidence](../tools/rust-qa/windows-local/README.md#workspace-execution-on-server-2025-at-30e2a9c)
· [Compiler job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46066266349)
· [ARM64 activation jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46066405965).
The guest also showed the expected WinRT notification title and body on the
original Shell window. The console observer retained the screenshot and the
original Do Not Disturb setting was restored. [Local Windows evidence](rust/rw02-windows-services.md).

The local Server 2025 guest now uses 3072 MiB, down from 3584 MiB.
All twelve desktop, workspace, MSI, tray, setup and proxy launchers
now use the same [host launch helper](../tools/rust-qa/windows-local/README.md).
At `62219be` two successive 8 MiB QEMU processes each held the slot
after daemonizing, refused a second start and released it on exit. Host
readback verified the installed helper, the RAM arguments in all twelve
launchers and the base launcher's refusal while the slot was occupied.
Three host kernel
OOM events ended QEMU processes before the reduction. A fresh
SSD-backed guest reported 3,221,225,472 bytes of base RAM and zero
hot-plugged memory through QMP.
The three .NET test images and nine other completed Windows test DVDs
now reside on the SSD. The twelve original paths resolve to copies
verified by SHA-256, freeing 3,901,890,560 bytes on the host's tmpfs.
The standard user
also completed Japanese IME composition in the filename field with the 4 GiB
limit. [Native IME result](rust/rw02-windows-ime.md#standard-user-console-result-at-065ae57).

In the ARM64 Default desktop trials at `f69065e`,
the installed WPF window reopened and the separate backup run logged its
first upload. A different foreground window covered all sixteen sampled
Quit menu anchor points in both runs. The private desktop trials passed.
[ARM64 activation run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46067133157) ·
[ARM64 backup run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46067133243).

QEMU reported 4,294,967,296 bytes of base memory and zero hot-plugged
bytes from the running local x64 test guest. On Windows ARM64 at
`1910195`, detached replay verified the first worker's live backup on
Default and the complete installed restart on the private desktop. On
Default all sixteen Quit points still hit one other window. Its process
name remains unknown.
[Backup and desktop observations](rust/rw01-storage-contract.md#installed-arm64-worker-and-foreground-at-1910195).

On the 4 GiB x64 guest, all 20 Rust GUI cases across five native
executables passed at `1660aeb`. At `343ebd3`, the shipping .NET
solution built locally. Its three TRX files report 646 passes and 28
Linux/Unix-specific skips, with no failures. The 39 Python regression
cases also passed.
[Original native GUI results](../tools/rust-qa/windows-local/README.md#gui-tests-on-server-2025-at-1660aeb) ·
[Local .NET reference](../tools/rust-qa/windows-local/README.md#local-shipping-reference-at-343ebd3).

On November 27 the archived Windows x64 GUI passed the RDP and mixed-DPI
checks on a local Windows Server 2025 Standard Evaluation VM. Windows
measured 96 and 192 DPI and the observer verified visible edits in the same
window on both displays. Both checks passed again after a cold start.
The same native executable also followed both contrast transitions on a named
Windows scheme and restored the original desktop palette and text pixels.
[Contrast measurements](rust/rw02-appearance.md#reversible-windows-server-2025-x64-contrast-on-a-named-scheme).
A clean guest required the Microsoft Visual C++
x64 runtime before the GUI could start. Windows ARM64 still needs a suitable
native display session. The next packaging check is to verify the runtime
prerequisite during a clean candidate installation.
[Server 2025 reports and runtime](rust/rw02-windows-display.md#local-windows-server-2025-x64-display-trial).

The Windows x64 file guard passed in two active sessions of the same local
standard user on Server 2025. Five Rust processes demonstrated refusal in
both directions, release and reacquisition of the same file. The managed
reference read the account SID. Old/new cross-session exclusion during
candidate migration and the ARM64 standard-user trial remain open.
[Cross-session guard](rust/rw02-cross-session.md#standard-user-console-and-rdp-handover-on-windows-server-2025-x64).

On November 28, the installed 3.0.4 WPF process uploaded a synthetic PNG
from RDP while Rust held both the endpoint and writer guard in the console.
When WPF started first, Rust identified the WPF pipe server and refused
admission. In a separate trial Rust held the existing configuration file
exclusively. A fresh WPF process remained visible for 12 seconds without an
upload or SQLite file. After release, a new WPF process uploaded the PNG and
committed one row. At `92b26c2` the same installed window also tried to
save an edited draft under the lock. Windows returned sharing violation
32. The original 416-byte config remained intact. After release, the same
window saved the draft, uploaded the 69-byte test PNG and committed one
matching row. QEMU confirmed 4 GiB base memory and zero hot-plugged
memory. The guest shut down and released its slot. Handling an already
active worker and replacing the guarded file during a Rust save remain open.
[Both launch orders and original archives](rust/rw02-cross-session.md#installed-304-worker-in-another-session) ·
[Held and released configuration](rust/rw02-cross-session.md#an-exclusive-configuration-handle-during-wpf-startup).

The Fedora x64 Rust transport at `51f7bf2` passed 54 loopback scenarios and
17 unit tests. For an explicitly allowed plaintext connection, HTTP polling,
REST and the WebSocket CONNECT matched the signed 3.0.4 client's Basic proxy
challenge. The direct-route control sent no proxy credentials to the origin.
[Native suites and paired observations](rust/rw02-linux-basic-proxy.md#first-party-linux-transport).

The Fedora x64 transport suite passed all 62 wire scenarios and 17 unit
tests with the reviewed CONNECT change. An HTTPS tunnel now starts
anonymously. The client sends Basic credentials on one retry when the
selected proxy offers that scheme. Ten paired runs compared the Rust
client with signed 3.0.4. Digest authentication remains open.
[TLS proxy cases and original receipts](rust/rw02-linux-tls-basic-proxy.md).

The Ubuntu x64 and ARM64 runs at `bbd1b73` each repeated all 62 wire
cases and 17 unit tests. Windows ARM64 passed 49 wire cases and 18 unit
tests. In a separate sixteen-case Fedora comparison, the signed client
completed SHA-256 and MD5 proxy authentication when the fixed relay
accepted the client's `/` Digest URI for CONNECT. The Rust client
stopped at the proxy challenge in each Digest case.
[Three native archives](rust/rw02-linux-tls-basic-proxy.md#native-hosted-transport-at-bbd1b73) ·
[Digest comparison](rust/rw02-linux-tls-basic-proxy.md#connect-digest-in-the-shipping-linux-client).

At `1910195`, Ubuntu x64 and ARM64 each passed all 54 wire scenarios and
17 unit tests. Windows ARM64 passed its 49 wire scenarios and 18 unit
tests. All three original archives matched their Actions digests. On the
local Windows x64 guest, `79bcd3f` passed 17 unit tests, 49 wire scenarios
and 16 Windows system proxy cases. Both the fixture and its supervisor
verified restoration of the standard user's settings.
[Three native transport jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46098223475)
· [Local x64 system proxy](rust/rw02-realtime-transport.md#windows-per-user-system-proxy-on-the-local-x64-guest).

The Windows x64 shipping assemblies passed six proxy wire trials using
HTTP and HTTPS on the offline guest. The Rust environment adapter at
`3104009` passed 49 Fedora wire scenarios and 14 unit tests. Windows
environment routing and system proxy resolution have separate native
checks. [Network observations](rust/rw02-realtime-transport.md#windows-environment-proxy-selection-with-the-shipping-client).

On Server 2022 x64 an ordinary second launch at `db1f126` reopened the
previously closed window 16 ms after the secondary process resumed, with
keyboard focus and the original inventory worker. This complements the
earlier hidden-start result on a separate desktop. The Shell action and
callback on the latest desktop shared a clock tick.
[Native tray and ordinary-launch observations](rust/rw02-windows-services.md#ordinary-launch-when-the-registered-icon-has-no-rectangle).

On native Noble x64 an installed test Flatpak staged, published and cancelled
downloads through a Documents grant on the stock package, private backport
and restored stock package. An independent read of the stopped guest disk
matched all six expected file identities and contents. The stock upload read
lease still returned `ENOSYS`; distribution of the backport remains undecided.
[Installed download and rollback results](rust/rw02-portal-noble.md#installed-download-publication-and-cancellation-on-noble-x64).

On Fedora x64 the normalized Rust config now formats diagnostic summaries
without its API key or endpoint. All 114 serialized YAML files matched the
previous native run byte for byte, and the shipping C# reader passed 228
checks. Thirty further signed 3.0.4 profiles matched Rust for both watch
and log paths with dot components and repeated or trailing separators.
[Configuration diagnostics and native comparisons](rust/rw02-yaml.md#configuration-diagnostics-and-native-path-comparisons).

The native Fedora x64 transport suite passed 39 cases and six unit tests.
Rust and the signed .NET 3.0.4 assemblies accepted the same private CA
through a Linux trust bundle or a hashed directory. Both rejected a foreign
issuer and a wrong endpoint at initial connection and at the subsequent
WebSocket handshake. The four native feasibility jobs, regular CI and Rust
CodeQL passed at `d97eb33`.
[TLS comparison](rust/rw02-realtime-transport.md#linux-platform-trust-with-private-certificates) ·
[Four native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46039459327) ·
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46039467065) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46039466914).

The signed Linux 3.0.4 client honored a configured proxy for authenticated
inventory, polling and the subsequent WebSocket upgrade. The Rust build
at `3d55500` sent those requests directly. The corrected Linux HTTPS
adapter sent all nine authenticated requests through the fixed proxy,
including the WebSocket upgrade. Its CONNECT requests carried no API key.
The direct and `NO_PROXY` controls bypassed the relay. The native Fedora
x64 suite passed 44 wire scenarios and nine unit tests. Proxy use for
opted-in plaintext WebSockets subsequently passed on Fedora x64. The signed
reference and Rust used the same proxy request forms and direct-host exception.
The Rust suite passed 49 wire scenarios and thirteen unit tests.
[Plaintext proxy readback](rust/rw02-realtime-transport.md#opted-in-plaintext-websocket-through-a-linux-http-proxy). The most recent four-host transport
readback at `47fe26d` passed 22 wire scenarios and four unit tests per
target.
[Proxy comparison](rust/rw02-realtime-transport.md#linux-proxy-selection-for-rest-and-realtime) ·
[Four native hosts](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025437251).

On Fedora x64 the combined Rust subject matched the shipping client's five
legacy upload identifiers, including an empty file and a 70,679-byte file.
Each retry used the original open file after its name was replaced. The C#
multipart reference passed all five cases on native Ubuntu and Windows x64
and ARM64 at `6cd7757`. The realtime subject also passed
22 loopback scenarios after correcting the namespace of encoded API paths.
Ten URL comparisons against signed 3.0.4 assemblies matched. On native
Ubuntu x64 and ARM64 the 22 scenarios and four unit tests passed at
`6cd7757`. Both Ubuntu hosts also reproduced all five Rust upload
identifiers and retry bodies from the open file. Their upload reports
match the Fedora report byte for byte. The 22 transport cases and four
unit tests passed on Windows x64 and ARM64 as well. Both Windows builds
reproduced all five held-file identifiers and retry bodies. Their upload
reports were byte-identical, and each architecture's 23 archived files
matched the corresponding desktop archive. Windows ARM64 also reproduced
the 22 wire cases after offline reconstruction of its import library.
[Upload comparison](rust/rw02-legacy.md#legacy-upload-identities-from-the-held-file) ·
[Realtime transport](rust/rw02-realtime-transport.md).

The local realtime comparison found that Rust resubscribed after the server
explicitly ended the namespace. On Fedora x64 the corrected client
preserved the original session through Stop and kept periodic inventory
running through transport loss. All 27 transport scenarios and four unit
tests passed. Native hosted repeats are pending.
[Signed C# and Rust server-disconnect comparison](rust/rw02-realtime-transport.md#server-ends-the-selected-namespace).

A longer comparison on Fedora x64 also found that .NET 3.0.4 kept a
single application session after WebSocket close code 1001. Its REST
client could still read inventory 77.8 seconds later. Rust now acknowledges
the peer's close, keeps inventory running and retries after an abrupt TCP
loss. Both namespace paths passed the three clean-close variants and their
abrupt-loss controls. All 29 strict wire scenarios and five unit tests
passed. The signed client reconnected directly over WebSocket, while Rust
still used polling and upgrade at `20dfb10`.
[Signed observations and Rust comparison](rust/rw02-realtime-transport.md#server-closes-an-established-websocket).

The Rust client now opens a direct WebSocket after losing an upgraded
connection. Native Fedora x64 passed all 33 wire scenarios and five unit
tests. Root and named subscriptions recovered, including after a refused
direct request. A redirected direct request sent zero traffic to the other
origin. The original polling-only path also recovered.
On an initial upgrade refusal the signed client delivered zero events.
Rust at `91ca61b` delivered one on polling and a second after a later
transport loss. Pausing polling during promotion corrected this difference
on Fedora x64. Six refusal trials across both namespaces delivered zero
events and completed 59 REST requests each. Both successful promotion
controls recovered after abrupt loss.
[Direct reconnect and signed reference](rust/rw02-realtime-transport.md#opening-the-next-session-after-an-abrupt-disconnect).

The signed 3.0.4 client accepted both the initial and direct WebSocket
reconnect handshakes when the server omitted `maxPayload`. Rust now
accepts this input with the local 4 MiB bound. All 34 transport cases
and six unit tests passed on Fedora x64.
[Original packets and limits](rust/rw02-realtime-transport.md#opening-a-session-without-maxpayload).

The revised upgrade passed the 35-case native wire suite and six unit tests
on Fedora x64. A separate comparison used the original Socket.IO and
Engine.IO server versions from Immich 3.4.2. Both signed .NET 3.0.4 and
Rust connected, received an event, reconnected after abrupt loss and
received another event in both tested namespaces. Hosted repeats for
these changes are pending.
[Upgrade, refusal and recovery](rust/rw02-realtime-transport.md#pausing-polling-before-the-initial-websocket-upgrade).

On Fedora x64 the full offline build reproduced the same five Rust upload
results. All 78 source inputs matched `6cd7757`. The modified Wayland
binding was rebuilt and its new interface version observed. The native
feasibility matrix, regular CI and both Rust CodeQL configurations also
passed for that commit.
[Offline build and SBOM](rust/rw02-combined-profile.md#offline-reconstruction-with-the-legacy-upload-comparison) ·
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46021242485) ·
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46021250087) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46021249956).

In the desktop run at `9313f39`, Ubuntu's snapshot server returned HTTP 503
for one pinned package on each architecture, before either Plasma panel
started. Fresh downloads matched both package digests. The acquisition helper
now retries a transient 503 within the existing limit of three attempts.
The preceding matrix at `cd15d1c` had passed on both architectures. In an
offline x64 replay with the prepared Noble guest and the current GUI sources,
two panel clicks reopened the original window, and Quit removed the item.
[Desktop run for 9313f39](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46017375691) ·
[Noble x64 replay](rust/rw02-plasma.md#two-panel-activations-with-the-current-gui-at-6cd7757).

The same matrix finished on both Windows targets with outstanding desktop
checks. Both retained Mailbox profiles on x64 met all eleven same-host
WPF limits. The ordinary GUI exceeded five. The x64 Japanese input trial
showed composition, committed U+3042 and restored the original input
settings. The ARM64 trial stopped before composition.
[Original Windows measurements](rust/rw02-windows-window.md#windows-x64-profiles-at-9313f39).

The pre-fix run at `6cd7757` also received HTTP 503 during both Ubuntu
panel setups and during the ARM64 portal package setup. Both integrated
Linux inventory trials stopped at the worker-receipt check in that run.
The subsequent source pins and retry fixes are on `47fe26d`.
[Ubuntu x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46021242330/job/140581122907) ·
[Ubuntu ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46021242330/job/140581122971).

On Windows Server 2022 x64 at `47fe26d`, Explorer displayed the registered
Rust tray icon and its color change at the same physical point. The
accessibility lookup found no item to invoke. The GUI received no Shell
activation callback. Both trials retired their icon and drained the worker.
The four-target native feasibility run, regular CI and Rust CodeQL passed
at that revision.
[Windows Server 2022 observation](rust/rw02-windows-services.md#visible-background-start-icon-on-windows-server-2022-at-47fe26d) ·
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025437145) ·
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025454532) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025454701).

The installed Windows activation run at `47fe26d` finished with four of
five jobs passing. Both Rust-primary trials passed, as did WPF-primary on
x64 and on the private ARM64 input desktop. In the ARM64 Default-desktop
trial, Rust's secondary exited successfully and the original WPF window
(HWND 131434) changed from hidden to visible. During Quit, the menu helper
could not find a sampled point on that window's client area. The fixture
confirmed cleanup and MSI removal. Normal Quit on that console remains open.
[Five native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025437341) ·
[ARM64 Default-desktop original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46025437341/artifacts/15212717516).

At `3d55500` the installed WPF worker backup and restore passed on Windows
x64 and on the private ARM64 desktop. On the ARM64 Default desktop all 16
sampled points inside the original WPF client hit a different foreground
window. The test stopped before Quit, then removed its MSI and synthetic
profile. The four native feasibility jobs passed at this revision.
[Installed worker jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105278) ·
[ARM64 Default original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105278/artifacts/15220713764) ·
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105356).

The x64 Server 2022 trial at `3c4d62c` opened the hidden-start Rust GUI
through Explorer. The registered icon's default action produced one
`NIN_KEYSELECT`, one GUI Open and immediate keyboard focus. Worker 7208
continued in the original process job. In the separate visible-start trial,
Explorer returned `S_FALSE` for the icon rectangle both before and after
the original window was closed. All four original native library and metadata
files were present in this run's archive and matched their compiler receipts.
[Background-start activation and original archive](rust/rw02-windows-services.md#explorer-activation-after-a-hidden-start-at-3c4d62c).

In the visible-first repeat at `f148e30`, Explorer activated the original
closed-to-tray window and its inventory worker survived. The callback and
window SHOW had the same Windows timer tick. Their order was unresolved in that run.
Explorer did not expose the background-start icon in the second case.
The repeat now samples that root on its UI thread as it consumes the
identified callback. Both the ordinary and retained sources passed
Windows x64 and ARM64 compile checks. On Fedora all 18 editor image
files matched the original captures. At `29ce1c0` the native x64 GUI
confirmed its original root was hidden when it consumed the Shell Open.
Explorer reopened and focused that window and its original worker survived
through normal Quit. The second GUI still lacked a usable icon rectangle.
[Visible-first original](rust/rw02-windows-services.md#visible-start-first-on-windows-server-2022-at-f148e30) ·
[Qualified reopen on x64](rust/rw02-windows-services.md#explorer-reopened-the-original-closed-window-at-29ce1c0).

For a registered icon without a usable rectangle, the native observer now
starts the ordinary executable on the same desktop while the original GUI
and inventory worker are running. It records whether that launcher opens
and focuses the window and checks both processes through Quit. Across
123 local launcher tests, 120 passed and three platform cases skipped.
At `3d55500` a second launch opened and focused the original background-start
GUI on Windows Server 2022 x64 when Explorer exposed no usable icon rectangle.
Windows showed the window 171 ms after the second process was released.
The original worker survived and the secondary exited zero. The same
condition after closing a visible window is still open. The next run
starts the background GUI first on a fresh Explorer desktop.
[Native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105453) ·
[Ordinary launcher when the icon has no rectangle](rust/rw02-windows-services.md#ordinary-launch-when-the-registered-icon-has-no-rectangle).

The ARM64 IME observer lost its filename field during Japanese layout
selection at `9313f39`. At `3d55500` the bounded lookup found the focused
filename on its first attempt. The native observer saw preedit before Enter,
commit after Enter and U+3042 in the filename. The original layout, language
list and capability state returned, and the private profile was removed.
[ARM64 source and archive](rust/rw02-windows-ime.md).

The remaining Windows desktop tests cover ARM64 Explorer activation,
visible notifications, a restorable contrast setting, a move between two
outputs with different DPI, and rendering in an actual RDP session. The available
hosted consoles each report one 96-DPI output. The user currently has
neither a dedicated Windows installation medium nor an additional approved
test desktop. The standard-user cross-session test also needs two sessions
for the same user. The Ubuntu portal package was qualified for installation
and rollback only. Its distribution is undecided.
[Windows display trial](rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop) ·
[Shell observations](rust/rw02-windows-services.md#native-notification-observations-at-5efe1f1) ·
[Writer exclusion](rust/rw02-cross-session.md) ·
[Ubuntu portal decision](rust/rw02-stack-decision.md).

On Windows Server 2022 x64 at `db1d33a`, the original Explorer reported
quiet time and acknowledged the classic notification. Both WinRT requests
succeeded, and independent processes read and selectively removed their
history entries. The observers completed 97 classic and 93 WinRT samples
without finding the visible title and body. In a separate run at `20dfb10`
the original Explorer reported that notifications were allowed after 48
minutes of quiet time.
The classic sender received a show callback and the exact WinRT entries
appeared in history. None of the 96 classic or 93 WinRT screen samples
showed the expected title and body. Visible presentation remains open.
[Earlier observations](rust/rw02-windows-services.md#classic-and-winrt-notifications-on-windows-server-2022-at-db1d33a) ·
[Original archive after quiet time](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46034955133/artifacts/15221500889).

At `6cd7757` two source digests in the inventory worker's review still
referred to the files preceding the Windows last-write timestamp adapter.
Local replay of the Windows staging check rejected the new sources before
building the worker. The reviewed list now covers both changed files. Detached verification
matched all 13 entries, and the Linux worker built with the original 25
registry packages. On private X11 the worker found a new file while the GUI
was hidden. Both second launches reopened the original window with the same
worker. The ordinary Windows Server 2025 and Windows 11 ARM64
matrix retains its existing checks. An additional Server 2022 x64 job
builds the same tray subject and checks the original contrast setting.
[Worker sources](../tools/rust-qa/performance/worker-inputs.json) ·
[Server 2022 Shell comparison](https://github.com/VoltKraft/immich-folder-watch/blob/a051d46abf139c33bcd4e7c1f74f229b7fe5d6fe/.github/workflows/rust-windows-shell-2022.yaml).

At `9313f39` the archived x64 CPU executable from `483f053` rendered
a real filename edit on a second hosted console. Both original field
images reproduce 646 changed pixels. The console reported a single 96-DPI
monitor. Mixed-DPI and RDP qualification still require those environments.
[Archived x64 test](rust/rw02-windows-display.md#display-checks-with-the-measured-x64-cpu-executable).

The Rust YAML reader now checks each recognized property before a later
occurrence replaces it. At `9313f39`, Windows and Ubuntu on x64 and ARM64
each passed 87 inputs with 228 C# readbacks. Rust and C# both reject an
invalid integer or malformed section followed by a valid replacement.
[Repeated YAML properties](rust/rw02-yaml.md#repeated-properties-in-the-shipping-configuration).

The desktop matrix for `cd15d1c` finished with both Ubuntu jobs passing.
Both Windows jobs recorded outstanding standard-user, tray, notification
and contrast checks. On x64 the ordinary retained GUI regained focus on
second launch, but the canonical and two retained Mailbox comparisons
exceeded WPF limits. On ARM64 both retained Mailbox comparisons passed.
Ordinary retained activation remained in the background and the separate
GDI control did not capture its first complete frame. The tested x64
CPU renderer has its own successful timing and recovery run at `483f053`.
The regular CI, C# compatibility and installer references, and Rust
CodeQL passed at `cd15d1c`.
[Desktop matrix](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980883765) ·
[Windows x64 CPU renderer](rust/rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053) ·
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980891775) ·
[C# reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980883821) ·
[Installer reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980883855) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980891768).

At `dddb21a` the first native Windows x64 CPU-painter trial passed all
eleven same-host WPF limits. Under inventory load, close/reopen p95 was
5.71/9.66 ms and every one of the 421 eligible reopens drew the full
editor before the next close. From the request to a completed GDI flush
the p95 was 24.04 ms. The ordinary retained renderer met eight limits.
The repeat at `972adc6` also met all eleven limits. Scan close/reopen p95
was 7.11/8.32 ms. Of 172 eligible reopens, 171 had a complete transfer
after the visible sample and before the next close.
[First native archive](rust/rw02-windows-window.md#native-windows-x64-cpu-renderer-at-dddb21a) ·
[Second native archive and frame coverage](rust/rw02-windows-window.md#native-windows-x64-cpu-repeat-at-972adc6).

The private x64 build at `3b488ca` selects CPU painting from the actual WARP
adapter and root surface. It retains wgpu's texture state across CPU
frames so a later unsupported sampler can switch renderers without
losing a partial texture update. Local frozen reconstruction and
Windows x64 cross-Clippy passed. Both Rust CodeQL configurations, all
eight regular CI jobs and all four native feasibility jobs passed. On native
Windows x64 automatic WARP selection met all eleven WPF limits. All 246
eligible reopens received a complete editor frame, with request-to-flush
p95 of 17.39 ms. The separate example compiled but stopped before the
first of three visible texture samples when Cargo reported the application
library under its internal path. The larger desktop matrix passed on both
Ubuntu architectures. Both Windows jobs reported outstanding desktop checks.
[Native timing and compiler evidence](rust/rw02-windows-window.md#automatic-warp-selection-on-windows-x64-at-3b488ca) ·
[Desktop matrix](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45908644176) ·
[Renderer comparison](../tools/rust-qa/windows-cpu-paint/README.md) ·
[Texture handoff and readback](../tools/rust-qa/windows-cpu-paint/handoff/README.md) ·
[Four native feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45908644102) ·
[Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45908649768) ·
[Regular CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45908649763).

At `de3eec4` the foreground F24 launch restored keyboard focus to the
original window on both Windows architectures. On x64 a hidden-window
sample after resume resolved the tied 7,585,140 ms timestamps. On ARM64
SHOW followed resume by 16 ms. The original workers survived and both
input desktops were restored.
[Native keyboard observations](rust/rw02-instance.md#ordering-a-fast-foreground-keyboard-launch).

At `10ab0b8` the Windows x64 CPU renderer again met all eleven WPF limits.
Of 423 eligible reopens, 421 had a complete editor frame after the
window became visible and before the next close. The separate example
switched to wgpu when a texture required nearest filtering. Its original
red texture and green partial update remained visible next to the new blue
texture on the same window. Detached replay matched all 225 sampled pixels
and both copies of the application library. The recovery observer stopped
before requesting device destruction. The original log contains two
complete CPU frames and two empty inventories.
The original recovery observer required exactly two job members. The
timed GUI on the same host also had a Windows console host attached to
its worker. Recovery now checks each member's actual image and parent
against the original GUI, worker and Windows system directory. The first
recovery run did not retain the membership list that failed its check.
[Native comparisons and original archive](rust/rw02-windows-window.md#visible-texture-handoff-on-windows-x64-at-10ab0b8) ·
[Library evidence](../tools/rust-qa/windows-cpu-paint/handoff/README.md) ·
[Device-recovery trial](../tools/rust-qa/windows-cpu-paint/recovery/README.md).

At `483f053` the revised Windows x64 run passed. After destruction of
the original WARP device the replacement window displayed
`recoverydraft` and accepted the edit to `recoverydraftafter`. The
same worker completed another inventory and exited normally. The three
original screen captures and the 177 changed pixels passed independent
readback. In the separate timing trial, the same GUI binary met all
eleven WPF limits and completed an editor frame on all 436 eligible
reopens. All three texture-handoff observations passed again.
[Windows x64 recovery and original archive](rust/rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053).

At `10ab0b8` the installed Ubuntu ARM64 Flatpak delivered its exact
notification and withdrawal to the real GNOME Shell. The private
WirePlumber session stopped before producing any monitor images, leaving
visible delivery open. The Fedora x64 control verified the visible text
and its withdrawal on the same revision. An isolated Ubuntu 24.04 x64
control reproduced the failure with WirePlumber 0.4.17. With the unused
Bluetooth seat monitors disabled in that private profile, the same sender
produced all three captures. The title and body disappeared from the
still-open message list after withdrawal. At `1a62d5c` the native ARM64
run passed with the same Rust ELF as the first trial. All three original
GNOME screen captures and both portal messages passed detached replay.
[ARM64 notification trial](rust/rw02-portal-dialog.md#visible-gnome-notifications-on-linux-arm64).

Ubuntu ARM64 at `10ab0b8` committed both restored upload mappings, then
the signed application disconnected before its Quit reply reached the
observer. Both Ubuntu hosts completed the original test at `1a62d5c`.
On Fedora x64 the revised test bound each of four menu replies to the
original signed GUI's Flatpak proxy. Both configured workers logged
shutdown, the two mappings survived restart and the installation was empty
at the end. A private bus test covered the precise disconnected-recipient
reply. At `cd15d1c`, both native Ubuntu hosts also passed all four Quit
observations. Each restarted worker kept ROWID 1, uploaded the new PNG as
ROWID 2 and exited normally. Both private installs were empty after removal.
[Installed Quit observations](rust/rw01-storage-contract.md#menu-shutdown-after-an-installed-linux-restore).

The installed Windows 3.0.4 worker restarted from its Rust-returned live
backup at `c4d05b6` on x64 Default and on an owned ARM64 desktop. The
original database included 16 WAL frames. In both trials a new WPF worker
kept the first mapping and uploaded only the second PNG. On ARM64 the
original input desktop was restored. The separate ARM64 Default trial
verified the live backup, then stopped before a covered Quit. The three
MSI uninstalls passed. At `69b3ddd` both installed WPF secondary launches
reactivated the Rust primary. The x64 recorder captured both native file
queries and reported zero losses at all four snapshots and in the finished
trace. Ordinary ARM64 WPF-primary shutdown and standard-user cross-session
writer exclusion remain open.
[Windows restore archives](rust/rw01-storage-contract.md#installed-windows-worker-restart-at-c4d05b6) ·
[Native Windows file traces](../tools/rust-qa/windows-msi-interop/file-trace.md).

An independent review found that the x64 CPU renderer reader accepted a
late WARP device loss when the process then quit. The reader now checks
the first device's attempt, memory policy and readiness in order, and
rejects an active loss, error or retry. Twelve ordinary native log files
passed the device check. A native device-recovery log was correctly
rejected for this timing trial. All 18 portable checks and three Rust
raster tests passed.
[CPU measurement and readback](../tools/rust-qa/windows-cpu-paint/README.md).

At `972adc6` the argument-free Rust secondary reactivated the original
installed WPF window on the ARM64 private desktop. The same WPF process
then quit via its own menu, and the supervisor restored the original
input desktop in session 2. The separate ARM64 Default trial reactivated
WPF and stopped before the covered Quit. Both MSIs were removed.
[Both native archives and process identities](rust/rw02-instance.md#installed-arm64-wpf-activation-and-quit-at-972adc6).

At `0bb39bf` the native Windows and Ubuntu jobs on both architectures
each passed 82 YAML profiles and 224 C# readbacks. Independent replay
verified all 448 output files, including edits to profiles with Unicode
separators and shared anchors. On Fedora x64 the two 3.0.4 release
assemblies agreed with Rust on all 27 additional compact profiles.
[Four native archives](rust/rw02-yaml.md#four-native-anchor-and-compact-mapping-exchanges-at-0bb39bf) ·
[Original package comparisons](rust/rw02-yaml.md#anchored-scalars-in-compact-mappings).

All four native feasibility jobs passed at `0bb39bf`. Independent replay
matched all 16 restarted C# workers to the backup returned by Rust after
a download, upload, deletion or interrupted timestamp repair. Files,
peer requests and SQLite history matched their expected state.
[Four native worker archives](rust/rw01-storage-contract.md#native-worker-recovery-at-0bb39bf).

At `5b6cebf` the Fedora x64 YAML adapter preserved U+2028 and U+2029 in the watch
path, album name, log directory and filters. It also resolves aliases
against declarations on recognized configuration values when an ignored
property reuses the name. All 74 profiles and 204 C# readbacks passed.
The two managed assemblies from .NET 3.0.4 each read and resaved 34
Unicode outputs and 22 alias outputs from the same frozen Rust build.
Windows and Ubuntu each passed all 74 profiles on x64 and ARM64.
Independent replay verified the 102 unchanged and edited Rust outputs per
target against the native C# observations.
[Original archives and replay](rust/rw02-yaml.md#four-native-yaml-exchanges-at-5b6cebf) ·
[Local result and package readbacks](rust/rw02-yaml.md#physical-unicode-breaks-in-shipping-saves) ·
[Alias scope and compact mapping controls](rust/rw02-yaml.md#anchors-on-recognized-and-skipped-properties).

At `5b6cebf` both native Ubuntu hosts reopened the original signed 3.0.4
Flatpak window on an ordinary second launch. Both processes exited zero
and the private uninstall completed. All four reference packages also passed
installation, repair, removal and retained-profile readback.
[Installed launch and repair results](rust/rw01-installed-packages.md#two-signed-launches-on-both-ubuntu-architectures-at-5b6cebf).

At `3d67a46` the installed worker handover passed on Ubuntu x64 and
ARM64. In both launch orders the active worker kept its identity. The
signed 3.0.4 worker restarted from Rust’s live backup, kept the first
asset and uploaded only the new PNG. Independent replay checked all
16 WAL frames, both original request bodies and the final ROWIDs on
each architecture. This repeats the Fedora x64 result. Both earlier
Ubuntu runs at `0bb39bf` had stopped in the Python 3.12 directory-read
observer. All 24 PR checks outside the separate desktop assessment
passed at `3d67a46`. Both Ubuntu desktop jobs also completed successfully.
Both targets met all eleven resource limits. All 173 x64 and 178 ARM64
Rust window requests counted during file activity also finished within it.
[Ubuntu resource measurements](rust/rw02-native-gui.md#ubuntu-native-results-at-3d67a46) ·
[Two native Ubuntu archives](rust/rw01-storage-contract.md#installed-ubuntu-worker-restart-at-3d67a46) ·
[Original observer failure](rust/rw01-storage-contract.md#native-linux-handover-and-backup-observer) ·
[PR checks](https://github.com/VoltKraft/immich-folder-watch/pull/46/checks).

At `ead9fb3` all 20 regular PR checks passed, including all four native
feasibility jobs. The two Ubuntu desktops met all eleven resource limits.
All 120 x64 and 186 ARM64 window requests issued during file reads completed
while reads were still in progress. Both Windows hosts completed all three
WPF reference trials and passed the native child-exit control. Both retained
ARM64 Mailbox profiles met all eleven limits. Both x64 profiles exceeded
the scan-close and scan-reopen limits.
[Ubuntu observations](rust/rw02-native-gui.md#ubuntu-native-results-at-ead9fb3) ·
[Windows observations](rust/rw02-windows-window.md#windows-results-at-ead9fb3) ·
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45865602415) ·
[Desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45865602688).

At `e2f161b`, all 20 regular PR checks passed. Both Ubuntu desktop
assessments passed all eleven resource limits. Each of the four native
hosts passed 59 YAML cases with 160 C# readbacks and all 20 realtime
scenarios. Both Ubuntu offline relinks preserved the exact SQLite timestamp
read from the held file. [YAML originals](rust/rw02-yaml.md#native-format-mark-exchange-at-e2f161b) ·
[Realtime originals](rust/rw02-realtime-transport.md#four-native-transport-results-at-e2f161b) ·
[Ubuntu measurements](rust/rw02-native-gui.md#ubuntu-native-results-at-e2f161b) ·
[Four-target feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45565563616).

Both Windows desktop assessments failed. On ARM64 both retained Mailbox
profiles met all eleven WPF limits. An ordinary second launch reopened the
original window in the background. On x64 the third WPF trial failed while
opening a process to sample idle resources. Two complete trials survive,
but no x64 reference budget was produced. Both Windows filename
editors passed. Visible Shell activation and notification, a reversible
contrast change, mixed DPI, RDP and standard-user cross-session ownership
remain open. A dedicated Windows medium or test VM is currently unavailable.
The Ubuntu package trial establishes feasibility. Distribution is undecided.
[Windows receipts and failure](rust/rw02-windows-window.md#native-results-at-e2f161b) ·
[Completed desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45565563795).

The Windows resource recorder now samples the original trial job and verifies
a complete set of live working sets. Its portable timing and membership tests
passed. At `ead9fb3` independent replay verified 4,340 Windows working-set
snapshots across 70 idle intervals on the two hosts. Independent review covered CPU after member exit, incomplete
samples, and the canonical and GDI callers. The earlier native worker-backup
archives also reproduced all sixteen C# restarts at `e2f161b`.
[Recorder](rust/rw02-windows-window.md#process-accounting-for-the-same-host-wpf-budget) ·
[Native backup replay](rust/acceptance.md#native-evidence-matrix).

The earlier Windows x64 full-GDI scan spent a median 50.92 ms from window
reopen to first full transfer and 0.14 ms in the transfer and flush. The
private GDI presenter now reuses its readback buffer for frames with the
same dimensions. The native observer separately times preparation, mapping
and display. Eleven Python tests, five Rust controls, x64 MSVC-target Clippy
on Linux and independent source review passed. The twice-reconstructed
source archive has SHA-256
`5016b74fe6aab44510535574d4f50d39c0bb57c293a84653581f0bdb797002a4`.
At `ead9fb3` the x64 scan reused one buffer 354 times. During the 341
observed reopens the median wait for CPU-readable pixels was 42.59 ms.
Only five reopens completed their first blit before the next close.
[Native GDI timings](rust/rw02-windows-window.md#native-gdi-readback-phases) ·
[Original measurements and new trial](../tools/rust-qa/windows-gdi-present/README.md#reusing-the-mapped-readback-buffer).

The Windows x64 transition recorder compares the same retained executable
with the ordinary window policy and with DWM transitions disabled on its
original HWND. Each leg requires native file reads, completed DXGI presents
and a visible edit after reopening. The source review, five portable
regressions and x64 MSVC-target Clippy passed. Replaying the three original
Mailbox scans at `ead9fb3` found 584, 553 and 585 qualifying reopens
with complete presents. At `de3eec4` the native workflow and detached
replay passed. The ordinary and disabled windows closed in 41.40 and
41.34 ms and reopened in 30.41 and 30.49 ms. Both exceeded the WPF
limits of 30.71 and 21.94 ms on this host.
[Comparison and readback](../tools/rust-qa/windows-warm-window/dwm-transitions.md#native-windows-x64-result-at-de3eec4) ·
[Native x64 workflow](https://github.com/VoltKraft/immich-folder-watch/blob/a051d46abf139c33bcd4e7c1f74f229b7fe5d6fe/.github/workflows/rust-windows-transitions.yaml).

On the `ead9fb3` x64 foreground keyboard trial, the original HWND obtained
focus, but Windows timestamped its SHOW and the secondary process resume
in the same millisecond. The keyboard observer now queries the window’s
visibility immediately after resume. Historical tied events remain
unqualified. A native repeat must record the new sample.
[Input timing and original archive](rust/rw02-instance.md#ordering-a-fast-foreground-keyboard-launch).

At `0bb39bf` both Windows foreground keyboard trials passed. ARM64 met
all eleven resource limits in both retained Mailbox profiles. Both x64
profiles exceeded three limits, including idle close on this host.
None of 144 GDI reopens during verified file activity delivered a full
frame before the next close. The ordinary one-frame Mailbox trial did so
in 257 of 276 reopens. The per-window transition comparison at `de3eec4`
uses the ordinary DXGI renderer.
[Windows receipts](rust/rw02-windows-window.md#windows-results-at-0bb39bf) ·
[Focused native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45885538844).

In the x64 trace at `0bb39bf`, the observer issued 59 close requests while
the window thread was already in the DX12 wait that dominated their
latency. The new private build waits for the next frame inside winit's
message loop. Offline reconstruction matched all 136 feature rows.
Seven portable Rust lifecycle tests and the Windows x64 target Clippy
check passed. Independent review replayed 744 original Windows job
resource samples and rejected all twelve controls with a foreign PID.
The detached comparison preserves a measured idle present rate over
budget. At `c52da2d` the original x64 window hid before
the frame was available on 238 requests. The private GUI passed nine of
eleven WPF limits. During the scan its p95 close and reopen were 22.03 and
45.88 ms against 19.77 and 21.70 ms. Both processes exited cleanly.
[Native one-shot result](rust/rw02-windows-window.md#one-shot-frame-readiness-on-windows-x64-at-c52da2d).
[Original timing and planned native observation](rust/rw02-windows-window.md#closing-the-window-during-a-dxgi-wait).

At `1d3af9a`, starting the installed Windows 3.0.4 application reopened
the original Rust window on x64 and ARM64. Each inventory worker kept its
identity and read the new synthetic file on two successive passes.
Both Rust jobs drained on Quit. Both original MSIs uninstalled cleanly.
Independent replay verified the two archives. The ARM64 foreground request
was declined even though the window became visible.
[Native activation, file observations and installer receipts](rust/rw02-instance.md#installed-windows-secondary-at-1d3af9a).

At `ef28520`, both Windows x64 and ARM64 passed the activation check
in both directions. The Rust secondary reopened the original installed
WPF window in 16 ms on both hosts. Its process exited zero each time.
UI Automation failed to confirm the Quit command at its native menu
point on both architectures. The observers terminated their own WPF
processes and both MSIs uninstalled. Detached replay confirmed two full
Rust-primary runs and two WPF activations before Quit. The next test
uses the original 3.0.4 upgrade fixture's verified native menu click.
[Original archives and process identities](rust/rw02-instance.md#both-installed-windows-launch-orders-at-ef28520).

The installed Windows upload trial now has a native Rust helper for
the original WPF profile and a separate loopback PNG peer. On Fedora x64,
the rebuilt helper returned byte-identical backups from the two original
Ubuntu main/WAL pairs at `3d67a46`. The four tables and ROWIDs matched
each archived return. The Windows entry point passed type checking on
both MSVC targets. At `f5322ff` the native builds and 40 C# checks per
host passed. On both Windows architectures a portable test opened its
UTF-8 fixture with code page 1252 and failed before MSI installation.
At `2dd5f93` both installed Windows workers uploaded a PNG and Rust
returned their committed history from 16 WAL frames. On x64 the restarted
WPF process opened that backup and uploaded only the second PNG. On ARM64
the native menu helper declined the first Quit selection during its hit
and ownership check. The ARM64 restore and second upload remain open.
[Both native Windows backups and the x64 restart](rust/rw01-storage-contract.md#installed-windows-worker-restart-at-2dd5f93) ·
[Original Windows build and test logs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45896231136) ·
[Native commands](development.md#installed-windows-worker-backup) ·
[Original Ubuntu databases](rust/rw01-storage-contract.md#installed-ubuntu-worker-restart-at-3d67a46).

At `2dd5f93` the full installed WPF-primary activation passed on Windows
x64 and the full Rust-primary repeat passed on ARM64. The x64 Rust
repeat lost 134 kernel file events. The ARM64 WPF primary reopened but
the shipping helper refused the covered Quit item. At `f8cf6b1` the x64
worker again restored its live upload history and uploaded only the new
PNG. The ARM64 backup passed. A different foreground window covered the
selected point on the WPF client. The observer now samples up to 16
interior points and only moves the cursor after verifying the original
WPF root and UI thread. The native ARM64 restart is still outstanding.
[Activation results](rust/rw02-instance.md#both-installed-windows-launch-orders-at-2dd5f93) ·
[Second upload and restore run](rust/rw01-storage-contract.md#installed-windows-worker-restart-at-f8cf6b1).

The Fedora x64 offscreen CPU painter reproduced all six real editor frames
within two color levels. An independent rebuild reproduced all 18 raw
images byte for byte. Both modes used the pinned font atlas, including
the partial texture update during the edit. The native x64 trial stages
a separate executable and retains its compiler stream, library outputs
and original sources. Its window response under inventory remains open.
[Pixel counts and native trial](rust/rw02-windows-window.md#cpu-rendering-of-the-original-editor-meshes).

At `d7c084c` both WPF Quit selections and the return of the live
backup passed for a third time on Windows x64. On the ARM64 runner all
16 tested points in the original client hit the same foreign foreground
window. The first upload and 16-frame backup passed. Restore remains open.
[Native originals](rust/rw01-storage-contract.md#installed-windows-worker-restart-at-d7c084c).

The `f8cf6b1` x64 Rust-primary activation recorded 1,273 lost kernel
events after an earlier repeat lost 134. The new single-file diagnostic
records its own session counters at four points and checks the finalized
ETL header. Both query passes must still complete without event loss.
[Original activation receipts](rust/rw02-instance.md#installed-windows-activation-at-f8cf6b1) ·
[Native observation and acceptance](../tools/rust-qa/windows-msi-interop/file-trace.md).

The additional installed-worker trial for Windows ARM64 selects a new
input desktop on its own hosted runner. It uses the two original WPF
processes, the original menu helper and the existing synthetic peer.
The private desktop and return to the unlocked console require native
readback. The two ordinary desktop trials retain independent results.
On Fedora x64 the five-crate Rust workspace passed 38 frozen tests
and its Cargo dependency boundary check. Clippy passed for all workspace
targets with warnings denied.
[Native run and evidence](development.md#installed-windows-worker-backup).

At `d7c084c` the installed Rust-primary runs passed on both Windows
architectures. The x64 worker produced both required file events with
the original recorder, before the changes to ETW collection. The x64
WPF-primary run passed. ARM64 WPF reactivated but all 16 tested Quit
points were covered by the same foreign window. All four MSIs were removed.
[Four original archives and native outcomes](rust/rw02-instance.md#installed-windows-activation-at-d7c084c).

## Compatibility fixes and earlier desktop runs (2026-11-25)

On Fedora x64 the signed .NET 3.0.4 assemblies confirmed three RW-02
compatibility findings. A saved album beginning with U+FEFF now survives
Rust read, edit and C# save at `83fd2d0`. At `c51491b` Rust matched all
six Linux file modification times read by the shipping worker's handle
adapter, including one nanosecond before the Unix epoch. At `bcacfaf`
the Rust realtime client sent the same disconnect packets as the shipping
client on both polling and WebSocket. All 18 local transport cases passed.
[Album name](rust/rw02-yaml.md#leading-ufeff-in-a-saved-album-name) ·
[File timestamps](rust/rw02-legacy.md#linux-file-modification-times) ·
[Realtime shutdown](rust/rw02-realtime-transport.md#stopping-an-established-session).

At `ff55f52` the realtime client accepted the namespace acknowledgement
over polling or over the upgraded WebSocket. If the WebSocket probe
stalled, the client kept receiving polling events and answering heartbeats
on the original session. All 20 Fedora x64 transport cases passed. The
signed client and Rust also received the subscribed event from the same
synthetic server in both namespace configurations.
[Wire traces and native controls](rust/rw02-realtime-transport.md#namespace-acknowledgement-during-a-transport-upgrade).

The `5efe1f1` desktop matrix passed on Ubuntu x64 and ARM64 and failed
on both Windows hosts. Both Ubuntu GUIs and both retained Windows ARM64
Mailbox profiles met all eleven same-host limits. The two x64 profiles
each met nine. Both exceeded the close and reopen limits during inventory.
The ordinary and reopened filename editors passed on both Windows hosts. NVDA spoke the expected cues
and the native Japanese IME committed U+3042 on both Windows hosts.
Actual Windows tray activation, a visible notification, a reversible
contrast change and ordinary-user cross-session exclusion remain open.
The hosted consoles supply one 96-DPI display each. Mixed DPI and RDP
require a suitable disposable Windows test desktop, currently unavailable.
The next native acceptance run needs that environment and a visible Shell
on the test account. The Ubuntu portal package decision remains limited
to the completed feasibility trial.
[Windows timings](rust/rw02-windows-window.md#native-results-at-5efe1f1) ·
[Ubuntu desktops](rust/rw02-native-gui.md#ubuntu-native-results-at-5efe1f1) ·
[Completed matrix](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45548715758).

All 20 regular PR checks at `f155b65` passed, including native feasibility
on Windows and Ubuntu x64 and ARM64. Independent replay of the four
worker-backup archives matched all 16 C# restarts to the databases returned
by Rust. [Four-target feasibility run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45525937394) ·
[Worker restart evidence](rust/rw01-storage-contract.md#four-worker-restarts-on-each-native-target).

In the `f155b65` x64 Windows trials two staged filenames initially returned access denied
after disposition and then returned file-not-found on the eighth and seventh
reads. Both retained Explorer trials proceeded through cleanup. On both Windows
hosts the native icon bitmap was correct and both WinRT notices reached
history. The independent popup observers found no visible matching alert.
Actual Shell tray activation and standard-user cross-session exclusion remain open.
[Ubuntu](rust/rw02-native-gui.md#ubuntu-native-results-at-f155b65) ·
[Windows launcher](rust/rw02-instance.md#native-staged-image-readback-at-f155b65) ·
[Icon pixels and popup](rust/rw02-windows-services.md#native-icon-pixels-and-winrt-popup-at-f155b65).

At `f155b65` neither Windows contrast trial verified restoration after
changing an unnamed original scheme. With the guard at `5efe1f1`, both
recorded the original pixels and the same eight colors before and after
capture. Both returned unavailable with `settingChangeAttempted=false`
and verified cleanup. [Contrast results](rust/rw02-appearance.md#native-read-only-contrast-baseline-at-5efe1f1).

Both x64 source-display captures and all four ordinary and reopened
filename trials recovered after fixing the shared PNG digest helper.
Each filename trial distinguished eight glyphs and verified three edits
through both native text interfaces. The ARM64 display observers still
could not obtain foreground focus for their separate source-display
pictures. [Native text](rust/rw02-windows-text.md#ordinary-and-reopened-filenames-at-5efe1f1) ·
[Displays](rust/rw02-windows-display.md#source-monitor-capture-at-5efe1f1).

On Fedora x64 the shipping C# loader accepted ordinary synthetic profiles
that exceeded the Rust YAML probe's initial limits. The 100-folder profile
failed when edited, and both 300-folder forms failed on admission. At
`0468771` all six original profiles passed the full cross-language round
trip. The native regression includes a 330,124-byte UTF-32LE C# save and
verifies the edit through folder 301. All four hosts at `5efe1f1` passed
57 cases each, with 171 byte comparisons, 277 semantic checks and 152 C#
readback assertions per host. The edited 301-folder file had the same
byte digest on each host. The delivered Linux x64 3.0.4 Flatpak assemblies
also read, validated, saved and reopened both Rust outputs. Saving the
unchanged 300-folder case reproduced the original C# file byte for byte.
[Folder lists and native evidence](rust/rw02-yaml.md#four-native-saved-folder-exchanges-at-5efe1f1) · [Signed package assemblies](rust/rw02-yaml.md#reading-the-rust-output-with-the-delivered-304-flatpak-assemblies).

All 20 regular PR checks passed at `5efe1f1`, including the four native
feasibility jobs. The combined desktop assessment covers both Windows
observer fixes and the larger YAML cases. The intermediate desktop runs
at `e23fd9f` and `210291d` were cancelled before their Windows contrast
trials. [Four-target feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45548715810) ·
[Combined desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45548715758).

## Windows retained launch and test profile cleanup (2026-11-25)

At `989bb33` ordinary second launches reopened the original retained HWND
and kept the same worker on both architectures. It gained keyboard focus
on x64. On ARM64 it remained in the background for all 41 observations.
Two separate x64 Shell preflights stopped at a single access-denied
readback after Windows had accepted deletion of the staged image.
The observer now gives that read up to five seconds and still requires
file-not-found. On ARM64 both profiles completed cleanup and Explorer
refused the icon. The local launcher suite passed 100 checks and skipped
two native Windows controls. [Retained launcher results and control](rust/rw02-instance.md#retained-windows-second-launches-at-989bb33).

The normal WinRT popup observer uses the fixture's existing guarded
directory creation with a per-run name at `068cab4`. Its 73 portable
service checks passed. The subsequent native popup results are recorded
in the [Windows Shell trials](rust/rw02-windows-services.md#native-notification-observations-at-5efe1f1).
[Ordinary WinRT popup](../tools/rust-qa/windows-services/toast-history.md#visible-normal-winrt-popup).
The user confirmed that a Windows evaluation medium and an approved
test VM are currently unavailable for the mixed-DPI and RDP trials.
[Required desktop observations](rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop).

## Windows tray raster and icon producer (2026-11-25)

At `989bb33` Explorer on x64 accepted the native notification icon.
All 256 measured points in its reported rectangle belonged to the original
Explorer surface. None showed the fixture's marker. On ARM64 the Shell
declined registration and two retries. Both ordinary GUI launchers
reopened and retained their workers. The producer test at `bfe10f5`
draws both archived marker colors through native HICONs into private
bitmaps for comparison with these screen results. Seventy-two service
tests and frozen cross-Clippy on both Windows targets passed locally.
Its native result is pending. [Both Shell and launcher observations](rust/rw02-windows-services.md#sampling-the-explorer-tray-rectangle-at-989bb33).

All 20 PR checks reported at `38557b5` passed, including native feasibility
on all four targets and both CodeQL workflows. [Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45521494827) · [Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45521503142) · [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45521498776).

Both `989bb33` Ubuntu desktop jobs passed all eleven limits. All 321 x64
and 178 ARM64 requests made during observed file reads completed during
the inventory. Both hosts retained the original window and worker on both
second launches. [Native Ubuntu performance and desktop records](rust/rw02-native-gui.md#ubuntu-native-repeat-at-989bb33).

## Windows editor capture and visible WinRT notification (2026-11-25)

The corrected editor capture at `09b3087` reproduced the hash of the
original x64 image from the interrupted deadline-based redraw. The new
WinRT observer at `e174bac` checks the actual ordinary notification against
its sender's native `Show` interval, two visible Shell labels and their
popup ancestry. Independent review covered attribution, timing and cleanup.
Both earlier Windows notification archives passed replay. Locally, 70
service tests and the PowerShell point, popup and timing checks passed.
The retained-window suite passed 29 tests with one Windows-only skip.
Frozen Clippy checks for both MSVC targets passed. The full-view GDI
and frame observers passed 10 and 15 tests respectively,
plus four compiled bitmap-layout checks. The native tests for these fixes
and the contrast publisher at `a2bd24a` follow the `989bb33` matrix.
[Editor and original failure](rust/rw02-windows-window.md#native-results-at-4e3dbc4) ·
[WinRT delivery and popup observer](rust/rw02-windows-services.md#winrt-history-and-classic-shell-delivery-at-4e3dbc4) ·
[Contrast publisher](rust/rw02-appearance.md#contrast-publisher-on-the-private-desktop-at-4e3dbc4).

## Windows native results at 4e3dbc4 (2026-11-25)

The full desktop matrix finished with two successful Ubuntu jobs and two
failed Windows jobs. Both Windows hosts passed the WinRT history test,
including selective removal, NVDA, Japanese composition and all eleven
WPF limits for both retained Mailbox profiles. During an ordinary second
launch, the WPF and retained Rust windows obtained foreground on x64 and
stayed in the background on ARM64. The foreground keyboard trial gave
Rust focus on both. Actual Shell activation, visible notifications,
Windows contrast, a standard-user cross-session writer and the display
checks still lack their required evidence. Both displays supplied one
96-DPI console monitor. [Full run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45496492050) ·
[WinRT and Shell](rust/rw02-windows-services.md#winrt-history-and-classic-shell-delivery-at-4e3dbc4) ·
[WPF and Rust launches](rust/rw02-instance.md#wpf-and-retained-rust-second-launches-at-4e3dbc4) ·
[NVDA, IME and display](rust/rw02-windows-desktop.md#reader-japanese-input-and-display-at-4e3dbc4).

In the x64 deadline-based redraw trial, 264 resumed frame submissions
matched independent DXGI events during the first inventory. Its first
editor capture stopped when the isolated PowerShell host could not resolve
`Get-FileHash`. Evidence for a reopened editor remains outstanding. The
four desktop jobs for `989bb33` have started. The prior 24 PR checks at
that revision passed. [x64 measurements](rust/rw02-windows-window.md#native-results-at-4e3dbc4) ·
[989bb33 desktop matrix](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45512900105) ·
[989bb33 native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45512900291).

## Windows contrast observer on the private test desktop (2026-11-25)

At `4e3dbc4` Windows ARM64 denied the supervisor's query for the GUI
thread's desktop before the first palette read. The capture worker had
verified the original HWND. The publisher restored Default and closed its
handle. It now checks for the same HWND on its own held desktop handle.
Independent review and 40 portable tests covered window identity, partial
enumeration, capture and cleanup, including the PowerShell label checks.
Windows contrast presentation is still open.
[Native error, ownership check and restoration](rust/rw02-appearance.md#contrast-publisher-on-the-private-desktop-at-4e3dbc4).

## Full egui rendering through GDI on Windows x64 (2026-11-25)

At `c00a863` the isolated x64 comparison rebuilds the complete retained
view with offscreen WARP rendering and GDI bitmap output. Two offline
reconstructions matched. Ten Python tests and four compiled Rust layout
checks passed. Independent review verified the corrected client clipping
checks around each transfer and release of the window DC before recording
success. The full-view comparison needs native editor pixels, idle and
100,000-file measurements against the original WPF limits. RW-02 remains
open. [Implemented comparison and checks](rust/rw02-windows-window.md#presenting-the-full-retained-view-with-gdi).

## Ordinary second launch on Ubuntu x64 and ARM64 (2026-11-25)

Both Ubuntu desktop assessments at `4e3dbc4` completed successfully.
Ordinary and background second launches reached the original GUI and
inventory worker. All 407 x64 and 178 ARM64 window operations issued
during observed file reads completed within the measured work. Both
hosts passed all eleven resource limits. [Original archives and native readback](rust/rw02-native-gui.md#ordinary-second-launch-during-the-ubuntu-inventories-at-4e3dbc4).

All 28 PR checks reported for `e534887` passed, including the four native
feasibility jobs, the four compatibility reference jobs and original
installers on all four targets. [Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45510088803) ·
[Compatibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45510088805) ·
[Original installers](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45510088763).

## Installed signed worker restart and corrected Windows launcher (2026-11-25)

On Fedora x64 the Rust helper backed up a committed upload from the live
3.0.4 WAL. A new signed process consumed that database, preserved the first
mapping and uploaded a second file. The private peer recorded one empty
permission probe and one successful image POST from each process. Eleven
fixture tests passed. [Installed restart and native evidence](rust/rw01-storage-contract.md#installed-fedora-worker-resumes-from-a-live-rust-backup).

Both canonical Windows launchers at `4e3dbc4` started and drained their
workers and cleaned up the staged directories. The x64 primary obtained
foreground on reopen. The ARM64 primary was visible in the background.
The x64 Shell registered the tray icon, but its marker was absent at the
sampled point. The observer did not activate it. The resource, retained
window and late notification measurements have separate outcomes.
[Original launcher and tray results](rust/rw02-windows-services.md#corrected-canonical-windows-launcher-at-4e3dbc4).

The x64 timing observer at `86ee4bd` records synchronous messages during
the retained window's direct show. Independent replay reproduced both
earlier raw traces (450 and 1,157 presents). The tray observer at
`236c852` additionally samples the Shell's reported rectangle after a
center miss. Four raster tests and seven restoration tests passed. Native
measurements with both new observers are pending.

All 24 checks reported on draft PR 46 passed at `e911883`, including the
four reference and four original installer jobs. [Compatibility reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45506878586) ·
[Shipping installer matrix](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45506878266) ·
[Regular CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45506888371).

## Cross-language SQLite writes on four native targets (2026-11-25)

At `4e3dbc4`, Windows and Ubuntu on x64 and ARM64 all passed the new
SQLite insertion trial. Each C# donor gained exactly one Rust-created row.
Two C# upserts preserved its ROWID and every previous row. The independent
readback compared all 32 original database files. The hosted C# programs
used the shipping store sources and .NET 10.0.15. The separate local
comparison used .NET 10.0.12. Product migration remains open.
[Four sets of original databases](rust/rw02-legacy.md#native-sqlite-insert-and-two-c-upserts-at-4e3dbc4).

## Configured shipping upload and Windows desktop results (2026-11-24)

On isolated Fedora x64 the signed 3.0.4 worker uploaded a synthetic PNG.
The test peer held its response while the Rust Flatpak attempted to start
with its previously verified inventory inputs. Rust exited at the occupied
socket. The original process kept its established TCP connection, committed
one synchronized SQLite row and quit normally. Reopening the saved database
confirmed the filename, size and asset ID. Seven fixture tests passed at
`f5e84bc`. [Configured upload](rust/rw02-instance.md#rust-startup-during-a-signed-worker-upload).

At `13e4af8` both Ubuntu desktop jobs passed. Both Windows jobs failed.
ARM64 passed eleven of eleven WPF limits with either Mailbox profile.
Windows x64 passed eight, exceeding idle close and both scan response limits.
Both architectures passed NVDA and Japanese IME. The contrast observer on
each host stopped before the first palette change. The revised native
desktop assessment at `4e3dbc4` started on all four hosts.
[Windows measurements](rust/rw02-windows-window.md#native-results-at-13e4af8) ·
[Windows keyboard and reader](rust/rw02-windows-desktop.md#arm64-reader-and-input-method-at-13e4af8) ·
[Four-target desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45496492050).

## Windows notification result when the setting is unavailable (2026-11-24)

The six senders at `21e794f` received a notifier from Windows, then
stopped because the optional setting query returned `0x80070490`. After
the bounded lookup, the revised trial sends through its own verified
notifier once in this case. An explicit disabled setting still ends the
trial. The observer records the actual Show HRESULT and requires separate
history reads and selective removal before claiming delivery. The 65
service checks and the three Rust readiness tests passed locally, and
both Windows targets passed cross-Clippy. Native results are pending.
[WinRT procedure and evidence requirements](../tools/rust-qa/windows-services/toast-history.md).

## Candidate checks at 4e3dbc4 and bcbf326 (2026-11-24)

All 20 PR checks at `4e3dbc42cb22f4aa9cdae932fc897791e594fbca` passed,
including the four native feasibility jobs and both Rust CodeQL jobs.
All 28 checks reported on draft PR 46 passed at
`bcbf3262517af1bb9f73832c1d2426b8b67e0cca`, including four native Rust
feasibility jobs, four C# reference jobs, four reference installer jobs
and both Rust CodeQL jobs. The queued desktop assessments at `1b4d050`
and `bcbf326` were both superseded before any job ran. The consolidated
`4e3dbc4` assessment includes the Win32 staging correction, the new
four-target SQLite check and the WinRT notification trial.
[PR checks](https://github.com/VoltKraft/immich-folder-watch/pull/46/checks) ·
[Native feasibility at 4e3dbc4](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45496491986) ·
[Desktop assessment at 4e3dbc4](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45496492050) ·
[Native feasibility at bcbf326](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45493088022).

## Signed Flatpak second launch during a live Rust inventory (2026-11-24)

The installed Fedora x64 GUI kept its original inventory worker across
a signed 3.0.4 launch. The worker discovered one new file on each side
of the launch, with independent kernel notifications for the same album
directory. The signed process exited, a Rust second launch reopened the
original window, and both installed refs were removed after Quit.
The ordinary shipping profile had no watch entries. The Rust worker
received two temporary read-only inputs for this trial. Five fixture
tests passed and the original signature and source archives were verified.
[Native trial](rust/rw02-instance.md#installed-shipping-launch-during-a-rust-inventory).

## Windows launcher and contrast observers (2026-11-24)

On both architectures at `13e4af8`, the six canonical launcher and tray
primaries exited with Windows error 32 after election and before worker
startup. The test driver held DELETE access to the directory that the
Rust worker needed to open. It now requests deletion after process drain
and verifies the directory identity before removing it. The affected
observer sources at `1b4d050` still contain the original collision.
[Native logs and correction](rust/rw02-windows-services.md#canonical-gui-startup-on-the-staged-windows-desktop-at-13e4af8).

An independent change at `12833b5` allows the contrast observer to read
a visible, unobstructed label on its private desktop without activating
the window. All 24 appearance tests passed locally. Native Windows runs
are required for both corrections.
[Contrast observation](rust/rw02-appearance.md#passive-capture-of-the-filename-label).

## Native checks for the 1b4d050 candidate (2026-11-24)

All four native feasibility jobs passed at
`1b4d0509c6e3482b9fc203151a06f6536b83c9c1` on Windows and Ubuntu,
x64 and ARM64. The four C# reference jobs completed successfully.
This revision includes the installed Linux single-instance fix,
cross-language SQLite insertions and Windows controls for WPF activation
and DX12 timing. The separate desktop matrix covers these new observations.
The regular Windows CI job timed out after 30 seconds in the WPF watermark
test for a collapsed password input. Its WPF assembly reported 35 passes
and one timeout. The native Windows Core suite reported 562 passes and
nine skips. The targeted retry at the same revision passed all 36 WPF
assembly tests in eight seconds and repeated the 562 Core passes.
[First Windows CI job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490606578/job/138787595722) ·
[Successful retry](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490606578/job/138794638967).

The four jobs for the shipping 3.0.4 installer passed again. Independent
readback matched the published archive digests and 54 indexed files in
total. On every host, the installed and repaired payload inventories matched.
The retained YAML and SQLite database were byte-identical to their seeded
copies. Reopening each database reproduced every row and the complete schema.
[Installer jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490591405) ·
[Installed reference procedure](rust/rw01-installed-packages.md#installed-reference-on-all-four-hosts).

[Draft PR](https://github.com/VoltKraft/immich-folder-watch/pull/46) ·
[Native feasibility at 1b4d050](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490591654) ·
[Desktop assessment at 1b4d050](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490591328) ·
[Desktop assessment at 13e4af8](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45476186847).

## Windows x64 frame-readiness comparison (2026-11-24)

The separate diagnostic GUI can return control to the event loop while the
DX12 software adapter is waiting for a frame. The native test compares its
single scan with the original WPF limits and ordinary three-trial medians.
Its readback checks that a deferred frame was presented while the reopened
window was visible and that an edit changed actual pixels. The native Windows
result is pending. The qualifying GUI still uses its existing frame policy.
[Measured delay and comparison](rust/rw02-windows-window.md#native-results-at-21e794f).

## Windows cross-session writer check at 13e4af8 (2026-11-24)

Five elevated writers on each Windows host produced all eight expected
lock events across sessions 2 and 0. Both sessions listed the Basic User
level. All four separate launch utilities returned zero, with empty launch
screens. Neither host produced a standard user's identity or writer receipt.
The scheduler removed its task registrations and restored Secondary Logon.
Standard-user exclusion remains open on x64 and ARM64.
[Original archives and readback](rust/rw02-cross-session.md#native-basic-user-console-results-at-13e4af8).

## Signed 3.0.4 launch while the installed Rust GUI is running (2026-11-24)

On Fedora x64 the original version previously opened a second window
when launched after the Rust GUI. The revised Rust primary reserved the
legacy socket. A later shipping process saw that same socket and exited
zero while Rust stayed hidden. A Rust second launch reopened the original
window. After Rust quit the socket was absent and the shipping GUI started
normally again. Both refs were removed and the unconfigured profile retained
its original marker. This covers the two observed start orders in one
Flatpak runtime. Installed migration after sync and overlapping package
changes remain open.
All 27 native GUI and tray tests passed. A separate private D-Bus loss test
confirmed that the Rust primary held its socket until supervisor shutdown.
On the same binary, ordinary Rust second launches kept their original
owners on X11 and Wayland. The independent X11 inventory worker found
the subsequently added file in 4.6592 s and exited on Quit.
[Original and corrected installed trials](rust/rw02-instance.md#shipping-launch-while-the-rust-flatpak-owns-the-endpoint).

## Four native desktop assessments at 21e794f (2026-11-24)

Both Ubuntu desktop jobs passed. The retained Windows ARM64 GUI met all
eleven WPF limits, and the default Windows x64 GUI met nine. On x64 idle
close took 33.56 ms against 14.30 ms and scan reopen took 39.38 ms against
22.26 ms. The recorded frame-latency wait dominated 24 of 25 slow diagnostic
closes. Synchronous window display dominated 71 of 88 slow diagnostic
reopens. Both Windows hosts passed the foreground keyboard relaunch. NVDA
delivered all seven expected cues on x64. ARM64 stopped at the first field.
The Windows desktop jobs remain failed, including contrast and notification
presentation. Mixed DPI and RDP still need a suitable test desktop.
The revised contrast publisher restores its original thread desktop before
closing the test handle. All 23 portable appearance tests passed. The
native repeat is pending.
[Original jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45469433661)
· [Frame and window measurements](rust/rw02-windows-window.md#native-results-at-21e794f)
· [Acceptance matrix](rust/acceptance.md#native-evidence-matrix).

## Native C# upserts after a Rust insert (2026-11-24)

On Fedora x64 the shipping C# store read and updated the Rust-created
Unicode filename twice in both case modes. Independent reads of all eight
databases verified the original rows, schema and ROWIDs and the new file
sizes of 83, 101 and 101. The four hosted desktop jobs now include the
same check. Its first Windows and Ubuntu results are pending.
[Native study](rust/rw02-legacy.md#native-shipping-upserts-after-a-concordant-rust-insert).

## Windows ARM64 native desktop at 21e794f (2026-11-24)

The retained GUI met all eleven WPF resource limits. A second process
started by a real foreground keyboard handler brought the original window
back with keyboard focus. Japanese input composed and committed its filename.
NVDA timed out looking for the German filename label. The contrast observer
stopped at its first ownership check, before changing any setting. The
revised guard reports each failing operation and passed 22 portable tests.
The input observer now records how many editors Windows exposed when it
looked for the German filename. PowerShell fixture checks exercised empty,
partial and interrupted reads. The native repeat is pending.
[Timing](rust/rw02-windows-window.md#native-results-at-21e794f) · [Native input](rust/rw02-windows-desktop.md#arm64-keyboard-reader-and-input-method-at-21e794f) · [Contrast](rust/rw02-appearance.md#windows-arm64-before-the-first-capture-at-21e794f).

## Rust startup beside the installed 3.0.4 Flatpak (2026-11-24)

An ordinary Rust launch and a launch requesting its inventory worker each
stopped before taking the bus name or writing application data while the
original GUI held its socket. After a normal 3.0.4 Quit, the same Rust
executable started, rendered and quit on the private Fedora x64 desktop.
A later or simultaneous legacy start and other sessions remain open.
[Native trial with the installed applications](rust/rw02-instance.md#rust-startup-while-the-shipping-flatpak-is-running).

## Windows notification registration on a fresh user profile (2026-11-24)

At `21e794f` Windows ARM64 created both WinRT notifiers, then returned
`0x80070490` for every notification-setting query. The original profile
lacked the standard per-user registration namespace. No sender reached
`Show`. The revised comparison can create the namespace on a disposable
hosted runner. All 63 portable service checks passed. The next native trial
must establish delivery and separate history readback.
[Original results and procedure](rust/rw02-windows-services.md#fresh-windows-user-profile-at-21e794f).

## Preventing duplicate entries on rollback (2026-11-24)

On six copies produced by three Linux x64 C# writers, Rust inserted 24
new rows whose normalized keys agreed across all qualified rollback
profiles. The shipping store updated these rows 144 times without adding
a duplicate. Each of 26 refused batches left its database byte-for-byte
intact. Independent SQL readback matched the 71 original rows and all 36
post-write backups. These results cover the selected profiles on native
Fedora x64. Installed migration after Rust sync activity remains open.
[Inputs, implementation and native results](rust/rw02-legacy.md#inserting-a-new-row-across-three-qualified-rollback-profiles).

## Installed Flatpak socket and process identity (2026-11-24)

The signed 3.0.4 application and the isolated Rust probe saw the same Unix
socket when installed under the shipping app ID on two branches. A separate
test ID had its own runtime directory. Each application ran in its own PID
namespace, so the probe could not establish the positive peer PID required
by the existing interop check. Both processes exited and both refs were
removed on each desktop. Installed old/new activation remains open.
[Paired native observations](rust/rw02-instance.md#shipping-flatpak-and-rust-probe-in-two-installed-refs).

## Ordinary second launch of the shipping Linux Flatpak (2026-11-24)

On a private x64 X11 desktop the original 3.0.4 Flatpak reopened its
existing window after a normal second launch. Both app processes exited
zero. The original deployment matched the public release signature and
the independent installed-file inventory. The trial used no watch entries.
[Installed application and evidence](rust/rw01-installed-packages.md#two-ordinary-launches-of-the-installed-linux-x64-reference).

## Windows foreground comparison (2026-11-24)

After a normal second launch at `21e794f`, both retained windows reopened
with the original worker. On x64 the window received keyboard focus.
On ARM64 Windows refused foreground access after the secondary granted
it. The separate reference will observe what happens when a second
original WPF executable launches on the same host. The 31 portable
performance checks passed, with two Windows-only checks pending.
[Native results and control](rust/rw02-instance.md#retained-windows-on-the-original-desktop-at-21e794f).

## First shipping database write after rollback (2026-11-24)

The original C# store wrote to 16 fresh copies of Rust-generated Linux x64
databases. When its Unicode casing table differed, four case-insensitive
copies gained two rows each. The old and new rows had the same visible
spelling and asset ID, but the readers returned different file sizes for
that spelling. A repeated write added no further rows. Independent replay
confirmed all 204 original rows retained their ROWIDs. The product migration
must prevent this ambiguity before either implementation resumes writing.
[Inputs, original receipts and reproduction](rust/rw02-legacy.md#first-c-upsert-after-rollback).

## Native Ubuntu desktop results at 21e794f (2026-11-24)

Ubuntu x64 and ARM64 both passed all eleven same-host X11 limits.
Orca spoke the expected labels under X11 and Wayland and both stock
Noble portals drove visible high-contrast changes in the Rust window.
The original archives matched their published digests. The next desktop
run covers the Linux ordinary second launch with its inventory worker.
[Native results and archives](rust/rw02-native-gui.md#ubuntu-native-results-at-21e794f)
· [Desktop run for 13e4af8](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45476186847).

## Windows mixed-DPI and RDP test desktop (2026-11-24)

The user currently has neither Windows evaluation media nor an available
test VM for this observation. The hosted runners exposed one 96-DPI output
in a console session. Moving the same window between two DPI settings and
observing its rendering in an actual RDP session remain open in RW-02.
[Measured topology and required observations](rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop).

## Two launches of an installed Linux test Flatpak (2026-11-24)

On native x64 a normal launch and a background launch from the temporary
Flatpak both reopened the original X11 window through its filtered bus.
The observer identified the GUI separately from the bus proxy, verified
both exited on Quit and removed the private installation. A separate
installed portal run completed grant revocation and notification withdrawal
after its test observer began publishing complete JSON receipts atomically.
[Flatpak launch evidence](rust/rw02-instance.md#second-launch-through-the-installed-flatpak) ·
[Portal rerun](rust/rw02-portal-dialog.md#notifications-and-autostart).

## Shipping C# lookup of new Rust-written rows (2026-11-24)

The development writer inserted 24 new entries on eight synthetic
database copies. Both Linux x64 C# runtimes found the stable key. When
the casing tables disagreed, an insensitive lookup missed the new relative
name. A difference in the source path also made its listing miss the entry.
Independent readback matched 96 lookups, 64 lists, 32 history values and
all 78 existing rows. The offline run used an isolated network and immutable
donors. Production handling of these new keys remains open.
[Two casing profiles and original evidence](rust/rw02-legacy.md#c-readback-of-newly-inserted-rust-rows).

## Ordinary Windows GUI restart at 21e794f (2026-11-24)

The x64 primary reopened in the foreground with its original inventory
worker. Both jobs exited cleanly. Removal of the staged executable then
failed with Windows sharing violation 32, so the private restart trial
was skipped. ARM64 completed both restart trials and kept its worker.
Its reopened window on the original desktop did not gain foreground focus.
The revised fixture retains the original file identity while waiting for
that sharing violation to clear. The dedicated Windows control is pending.
[Native receipts and cleanup procedure](rust/rw02-instance.md#staged-executable-cleanup-at-21e794f).

## Ordinary Windows writer launch (2026-11-24)

At `21e794f` the elevated controls again completed the writer handover
between sessions 2 and 0. Neither native Windows host established the
standard-user case. The revised observer runs the fixed Basic User
command once per role in its own console and retains its output and exit.
Independent review added verification that the console helper exits before
cleanup. All 29 portable writer controls and 13 PowerShell controls passed.
[Guard and console evidence](rust/rw02-cross-session.md#basic-user-launch-on-a-private-console) ·
[Windows x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45469433661/artifacts/14957562590) ·
[Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45469433661/artifacts/14956013931).

## Early Windows Shell observations at 21e794f (2026-11-24)

All four native feasibility jobs passed. The separate desktop trial found
the private Explorer taskbar before its receiver could start on either
Windows host. On x64 the rectangle still had zero area. Both original
input desktops were restored. The observer now waits for a visible
taskbar with real bounds and retains each ownership failure condition.
All 62 portable service tests passed. Native pointer activation remains open.
[Windows archives and checks](rust/rw02-windows-services.md#private-explorer-startup-at-21e794f) ·
[Four native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45469433140).

## Linux second launch and inventory ownership (2026-11-24)

On Fedora x64 the GUI at `21e794f` lost its bus name to a second ordinary
launch under X11 and Wayland. The X11 run observed two simultaneous
inventory workers. The corrected build passed both native window lifecycles.
On X11, normal and background launches reopened the original window, and
the original worker discovered a new file before draining on Quit. The
Ubuntu x64 and ARM64 workflow now exercises the same worker check.
[Control and corrected results](rust/rw02-instance.md#ordinary-second-launch-of-the-linux-gui).

## Windows recovery and notification comparison (2026-11-24)

The GUI and the independent capture worker now respect the lifetime of the
system-owned contrast scheme. Independent review checked the memory ownership,
desktop restoration and capture cleanup. Twenty contrast and thirteen desktop
tests passed, and the ordinary and retained sources passed frozen Clippy checks
for both Windows architectures. Checkpoint `fb01b52` contains the fix.
The resource observer now records the actual native exit code if the GUI stops
before a timed trial drains. At `e796d30` one x64 scan finished and exceeded
both WPF-derived limits. The stage-level timing comparison needs three trials.

The notification comparison now tests a per-user display name after both original
shortcut-only senders fail during the WinRT settings lookup. It uses an existing
registry namespace and removes its own temporary app identity. Sixty local service
checks passed. The keyboard-launch trial still requires both a live primary and a
successful foreground handover.
[Native contrast failures and fix](rust/rw02-appearance.md#windows-contrast-theme-observation) ·
[Incomplete timing runs](rust/rw02-windows-window.md#native-process-exits-at-a1011bf-and-e796d30) ·
[Native notifier lookup](rust/rw02-windows-services.md#native-notification-setting-at-e796d30) ·
[Keyboard launch](rust/rw02-instance.md#named-input-desktop-at-e796d30).

## System contrast on native Linux x64 (2026-11-24)

On a stock Ubuntu 24.04.5 userspace, the old Linux GUI missed the
high-contrast setting exposed by the GTK portal. A build with only the
Rust appearance adapter changed rendered both high-contrast palettes,
reopened its original window and followed contrast-only changes after a
portal restart. Fedora 45 passed the same checks with its standard key.
All 21 native GUI tests passed. Hosted ARM64 and the corrected Windows
color capture remain open.
[Native results and exact inputs](rust/rw02-appearance.md#high-contrast-on-older-ubuntu-settings-portals).

## Native desktop and feasibility checks at e796d30 (2026-11-24)

All four native feasibility jobs, the compatibility reference, CI and
CodeQL passed. Both Ubuntu desktop jobs also passed. Each met all eleven
X11 resource limits, reopened the original window twice from Plasma and
completed 110 Documents operations. On Windows both desktop jobs failed.
The x64 process terminated with heap corruption during a graphics check.
On both architectures the history senders created the WinRT notifier but
its `Setting` lookup returned `0x80070490` before delivery. The dedicated
keyboard trial lost its primary process before the second launch.
RW-02 remains open. Verify Windows again after correcting the lifetime of
the system-provided contrast scheme pointer.
[Ubuntu timings](rust/rw02-native-gui.md#ubuntu-native-results-at-e796d30) ·
[Documents evidence](rust/rw02-portal-noble.md#native-ubuntu-grant-replay-at-e796d30) ·
[Four native feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45271221926) ·
[Desktop jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45271221266).

## Four desktop jobs at 6084b23 (2026-11-23)

Native Ubuntu x64/ARM64 and the retained Windows ARM64 Mailbox GUI met
all eleven same-host limits. Both Windows x64 Mailbox depths met eight.
With one frame, scan close/reopen took 22.70/42.59 ms against limits of
15.79/18.82 ms. Each Windows display inventory found one 96-DPI console
monitor. Neither could qualify mixed DPI or RDP. Both WinRT trials
verified their shortcut, read empty history and removed their resources.
The quiet and ordinary senders stopped before `Show` on both hosts.
The follow-up desktop run at `a1011bf` is running.
[Window measurements](rust/rw02-windows-window.md#native-results-at-6084b23)
· [Display evidence](rust/rw02-windows-display.md#both-retained-windows-display-inventories-at-6084b23)
· [Current contrast run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45257863212).

## Windows notification lookup at 6084b23 (2026-11-23)

Windows x64 verified the installed shortcut and independently read its
empty history. Both senders reported `ERROR_NOT_FOUND` before a notification
was sent. Cleanup removed the synthetic shortcut and profile. The updated
observer records separate native results for creating a notifier and
reading its setting. Two Rust wait controls, 55 service tests and both
frozen Windows Clippy checks passed. Native delivery remains open.
[Native archive and revised trial](rust/rw02-windows-services.md#native-winrt-senders-at-6084b23).

## Windows foreground keyboard launch (2026-11-23)

The new retained-window trial launches the ordinary secondary from a real
Win32 key message addressed to a fixture-owned foreground window. It
records the two process identities, window, worker and actual keyboard
focus, then restores the original input desktop. Independent review found
that the first control class could not take keyboard focus. The fixture
now uses a focusable button. Native focus on x64 and ARM64 is pending.
[Native procedure](rust/rw02-instance.md#second-launch-from-a-foreground-test-window).

## Native Ubuntu desktop and Documents observations at 6084b23 (2026-11-23)

Both desktops passed all eleven X11 resource limits and two Plasma panel
clicks reopened each original window. ARM64 completed all 110 portal
operations. On x64 the stock-package observer stopped before sending its
third Rust read when the grant descriptor's displayed name changed during
the check. The unmodified source and backport completed 32 and 46 operations
respectively. All three x64 grants were revoked and the original bytes
survived. The x64 guest's independent installed-package comparison passed.
[Desktop times and original archives](rust/rw02-native-gui.md#ubuntu-native-results-at-6084b23)
· [Descriptor observations](rust/rw02-portal-noble.md#native-descriptor-replay-at-6084b23).

At `f57e680` a native x64 run with Noble userspace on the Fedora kernel
completed all 110 operations and three revocations. The revised observer
opened the relative album through the Rust reader's original grant.
Independent readback verified seven permission replies and original-parent
lookups covering thirteen detached names. All 26 fixture tests passed,
including a detached name during initial binding and a replaced album.
[Handle checks](rust/rw02-portal-noble.md#walking-the-album-through-the-readers-original-grant).

## Windows x64 visible frame and visibility observer (2026-11-23)

The extra instrumented build passed a Linux-hosted compiler check for
Windows x64 and two offline source reconstructions. Eight analysis controls
passed locally. Independent review found that the DX12 backend can
present a frame after its wait times out. The reader now retains that
frame's wait result and DXGI timestamps. The ordinary GUI supplies the
eleven same-host comparisons. No new native timing has been collected.
[Command and evidence](rust/rw02-windows-window.md#separating-visible-frame-and-window-timing).

## Installed and restored the Ubuntu portal on native x64 (2026-11-23)

The same installed Flatpak and ordinary user exercised all three APT
states in one offline Noble guest. Only the installed private backport
supported cooperative read/write exclusion. After APT restored the Ubuntu
package both running service executables matched their original bytes,
and the grant again returned errno 38. All three backing files retained
their individual identities and contents. The trial establishes x64
feasibility. Ubuntu distribution approval and maintenance remain open.
[Phase results and native receipts](rust/rw02-portal-noble.md#installed-patch-and-rollback-on-the-same-native-guest).

## Installed Ubuntu original and private build verification (2026-11-23)

On a fresh Noble x64 VM the installed Flatpak received its directory grant.
The normal Rust reader and an independent call to the actual shared-lock
operation both returned errno 38. Revocation denied subsequent access.
The original file retained its identity and contents. Offline verification
bound the five rebuilt Debian packages to their source, binary and debug
records, including all 27 loaded sections of the Documents executable.
The genuine package installation and rollback trial is running in a separate
guest. [Native evidence and hashes](rust/rw02-portal-noble.md#installing-the-portal-package-on-an-offline-noble-guest).

## Offline Ubuntu package trial and four native backup replays (2026-11-23)

The user selected Ubuntu package feasibility and deferred distribution
approval. A signed Noble image booted on KVM. Independent checks matched
all 204 build packages, 23 runtime packages and four Ubuntu source objects.
The first native build passed 28 of 29 distro suites before a
GeoClue timeout. With the packaged agent and a synthetic location, all
29 suites passed and dpkg produced five archives. The build-ID comparison
then rejected the Debian postprocessing of the linked executable. The first installed Flatpak trial matched both live stock
services and found an incompatible export descriptor before the file lock.
With the pinned descriptor reopened, the stock service granted both rights
and revoked them again. The observer now resolves the application mount to its canonical sandbox
path, as seen in the existing installed chooser trial. The corrected stock
check and comparison of the final ELF with the build inputs are in progress.
[Guest observations](rust/rw02-portal-noble.md#installing-the-portal-package-on-an-offline-noble-guest).

At `a1011bf`, native feasibility on all four targets, CI and CodeQL passed.
Detached replay verified all four worker archive digests and the sixteen
shipping-worker restarts from Rust-created SQLite backups. The replay
result SHA-256 is `6daa4c654403949df520b17e6e34a733709737003e86f9480866f207affd7273`.
[Native run and archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45257863767)
· [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45257882511)
· [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45257882346).

## Windows text and scan response at 1904be7 (2026-11-23)

Both native Windows targets passed the ordinary and reopened filename
checks. Four original images matched byte for byte. During a 100,000-file
scan the default retained x64 GUI took 38.75 ms to close and 39.32 ms
to reopen against 29.88 and 21.08 ms limits. ARM64 again met all eleven
limits. The separate x64 trace places much of the delay before Present on
close and inside the visibility call on reopen. Further timing of frame
acquisition and thread scheduling is in progress. [Original measurements](rust/rw02-windows-window.md#native-results-at-1904be7) · [Native glyphs and editing](rust/rw02-windows-text.md#captured-ordinary-and-reopened-filenames-at-1904be7).

## Windows system colors in the Rust feasibility window (2026-11-23)

The canonical and retained Windows sources passed frozen compiler checks
for x64 and ARM64 using the existing dependency graphs. Five portable Rust
tests exercised the palette and glyph colors. Eighteen observer tests
covered the bitmap comparison, setting restoration and process ownership.
Independent review checked the native window callback and the supervisor's
rollback when the capture process exits. The native comparison of original,
high-contrast and restored pixels on both Windows hosts is pending.
[Implementation, evidence and native command](rust/rw02-appearance.md#windows-contrast-theme-observation).

## Native panel, portal and activation at 1904be7 (2026-11-23)

Both Ubuntu desktops passed all eleven X11 limits. Two real panel clicks
on each host reopened the original window. Both stock Documents services
and their unmodified source rebuilds refused the upload lock. The private
backport on each architecture handled a held writer and reacquired the
original file after release. On Windows the ordinary second launch kept
the same HWND and worker on both architectures. The x64 window received
keyboard focus on the first sample. The ARM64 window remained in the
background for all 41 samples. [Ubuntu desktop archives](rust/rw02-native-gui.md#ubuntu-native-results-at-1904be7) · [Documents comparisons](rust/rw02-portal-noble.md#native-ubuntu-repeats-with-the-earlier-observer-at-1904be7) · [Windows launch receipts](rust/rw02-instance.md#ordinary-second-launch-at-1904be7).

## Four native feasibility runs at 6084b23 (2026-11-23)

Both Ubuntu hosts passed 37 Rust workspace tests and 15 watch scenarios.
Both Windows hosts passed 34 Rust workspace tests, 14 watch scenarios and
208 C# recovery assertions. Across the four hosts, all sixteen C# worker
restarts from Rust-created SQLite backups passed after download, upload,
deletion or pending timestamp repair. Readback matched the four original
worker archives, their 1,454 indexed files and the external effects.
The core and worker readbacks have SHA-256 digests
`785183acefe5ed50eb5d50dce3d2a1a9e0e006b07dc824c3c07f1e950f6caaf1` and
`6c740f07d3cc8b7bbb4cc9a0f458510051fde94b64e28448c8187073cb4a4309`.
CI and CodeQL passed. The desktop run for the revised WinRT launcher,
retained Windows display observer and Noble portal fixture is pending.
[Feasibility and original archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242083169) · [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242097717) · [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242097731) · [Desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242083236).

## Windows launch, editing and notification evidence at 653f255 (2026-11-23)

Both native Windows targets met all eleven same-host WPF limits for the
retained GUI at both DX12 frame depths. The twelve trials completed two
100,000-file inventories each. The normal second launch on x64 gave the
original window keyboard focus. On ARM64 it reopened the same window
without foreground or keyboard focus. Both ordinary text tests completed
the three edits and stopped at the older caret-free capture check.
The follow-up desktop run with the corrected check and the additional
reopened filename case started on all four native targets at `1904be7`.
[Measurements](rust/rw02-windows-window.md#native-results-at-653f255) · [Follow-up run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45230321156).

The first WinRT history trial stopped before creating a Windows process
on either host. The corrected caller supplies its pinned private profile
token and isolation flag to the existing launcher. The regression test
reproduced the original refusal and verified the corrected launch path
through the native API boundary. Native delivery and history cleanup
remain open. The independent general tooling suite at `dc339e4` passed
all 181 tests with an isolated GPG keyring. [Native originals and regression](rust/rw02-windows-services.md#native-winrt-startup-at-653f255).

## Matching live portal names to the Rust reader's original handles (2026-11-23)

The private Noble x64 comparison completed all 110 operations and revoked
all three grants. At the start of six observations both original descriptor
links carried the kernel's detached label. Each time the private exporter
confirmed the same test origin and permissions. With both named directories
open, the Rust reader's original slots showed the exact canonical labels
and matched the original identities. Independent readback verified all
24 slot measurements. A subsequent working-tree run also checked the kernel
mount IDs. Its result SHA-256 is
`9821340dbd834d76125c323ee7c60980eff81afa6609ebb4f28594a289f8c190`.
Twenty focused controls passed. The offline run from the clean `dc339e4`
commit repeated all 110 operations. The independent readback matched
sixteen Git source files, the built executables, six permission lookups and
all three revocations. A corrected hosted ARM64 comparison and a
supported distribution portal with upload-lock support are still required.
Alpine, Gentoo and NixOS package sources also retained the upstream
`ENOSYS` handler. [Observer and results](rust/rw02-portal-noble.md#checking-the-reader-while-both-named-directories-are-open) · [Distribution sources](rust/rw02-portal-upstream.md#further-host-package-sources-checked-on-2026-11-23).

The local x64 host also started a diskless QEMU instance with KVM enabled
and stayed in prelaunch until it quit. The project contains a synthetic
storage-fault VHD. On November 23 the user reported having no dedicated
Windows installation ISO for these tests. The hosted native runs continue.
A suitable Windows desktop for the interactive display and RDP tests
remains outstanding. [Disposable VM test procedure](rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop).

## Noble portal directory names during a held writer (2026-11-23)

Both hosted Ubuntu desktops at `653f255` passed all eleven X11 resource
limits and reopened the original window on two Plasma panel clicks. The
private x64 portal comparison passed. ARM64 completed all 46 backport
operations and lacked the final proof for the two directory handles.
[Desktop archives](rust/rw02-native-gui.md#ubuntu-native-results-at-653f255) · [ARM64 evidence](rust/rw02-portal-noble.md#incomplete-arm64-retry-at-653f255).

Locally, the observer recorded the original descriptor numbers, type,
device, inode, flags and kernel link labels. All three private services
showed both names as detached before the second retry. Independent lookup
matched the same directories and the test application's current grant.
All three explicit revocations passed. The three original failures remain
in the results. Eighteen focused tests, including seven original descriptor
controls and independent failure/cleanup cases, and actionlint passed.
Next, compare the still-open Rust descriptors while the corresponding
named directories are observed. The supported host's upload lock and
the interactive Windows requirements remain open.
[Source and native observations](rust/rw02-portal-noble.md#name-and-permission-observations-during-a-refused-retry).

## Retained display selection for an interactive Windows VM (2026-11-23)

The existing mixed-DPI and RDP observer now accepts the paired retained
Windows executable. Its local VM mode records the native compiler, exact
PE and all 15 variant sources. It keeps the original hide and object-lifetime
events even if the display observation fails. Independent review closed two
findings concerning omitted build inputs and lost failure evidence.
Replay of the original Windows x64 and ARM64 logs at `1b95ba0` reproduced
generation 1, Mailbox with a requested maximum of one frame, and Wait.
Five focused suites ran 84 Python tests with one Windows-only bitmap skip.
Four nested Rust tests and actionlint passed. Both new commands refused
execution on the Fedora host. The new display path awaits a native run.
The active mixed-DPI and RDP desktops remain required for qualification.
[Commands and evidence](rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop).

## Sixteen native worker restores through Rust SQLite backups (2026-11-23)

At `1904be7` the original C# worker resumed after download, upload, deletion
and interrupted timestamp repair on Windows and Ubuntu, x64 and ARM64.
Two independent readbacks matched all 16 xUnit execution IDs, the returned
databases, 1,454 indexed files and the external file or peer state. The
separate C# reference passed 2,266 tests across the four hosts, with 18
Linux-specific skips on Windows. [Archive identifiers and readback digests](rust/rw01-storage-contract.md#four-worker-restarts-on-each-native-target).

The four-target feasibility run passed. Each Ubuntu architecture passed
37 Rust workspace tests and 15 watch scenarios. Each Windows architecture
passed 34 and 14, plus 208 C# recovery assertions. CI and Rust CodeQL
passed on this source revision. The desktop run for the corrected glyph
capture and reopened filename is queued behind the first WinRT history
trial. RW-02 remains open. [Feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45230321106) · [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45230336154) · [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45230335666) · [Desktop](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45230321156).

## Complete filename check on the reopened Windows executable (2026-11-23)

The new native step runs the ordinary eight-glyph and three-edit
observer against the same retained executable, HWND and renderer used
after the first hide and reopen. Detached replay verifies the original
Git sources, build inputs, native session and input desktop. A failed
observation retains the original window events and available field
results. Independent review closed three findings concerning desktop
identity, source binding and partial failure evidence. The four focused
local suites ran 68 tests, with one Windows-only bitmap test skipped.
Both changed workflow files passed actionlint. The general tooling suite
at `e278fbf` passed all 181 tests. Actual glyphs and full editing on
the reopened retained HWND still require the new native run.
[Native entry point and readback](rust/rw02-windows-text.md#ordinary-filename-on-the-reopened-retained-hwnd).

## One- and two-frame Windows measurements (2026-11-23)

At `1b95ba0` the retained egui window passed all eleven same-host WPF
limits at both DX12 frame depths on Windows x64 and ARM64. All twelve
timed trials completed two 100,000-file inventories. The original PNGs
showed 209 changed filename pixels on x64 and 177 on ARM64 after
reopening. Keep the existing one-frame configuration for the retained
GUI. Both Ubuntu hosts also passed all eleven X11 limits. The two
Windows desktop jobs finished with failures in independent steps.
[Timing and raw archives](rust/rw02-windows-window.md#native-results-at-1b95ba0) · [Ubuntu](rust/rw02-native-gui.md#ubuntu-native-results-at-1b95ba0).

Both native Windows text observers completed all three edits and failed
the caret-free screenshot at the shared focus guard. The fix at `e2ec5e9`
requires the exact owned password control to hold focus while capturing
the verified filename rectangle. Its native rerun remains pending. The
x64 Shell sent a show callback, and the visible title and body remained
unobserved. ARM64 refused icon registration. The separate WinRT history
run at `653f255` has started. RW-02 still requires interactive Windows
activation and display evidence.
[Text observer](rust/rw02-windows-text.md#focus-when-capturing-the-caret-free-field) · [Notification evidence](rust/rw02-windows-services.md#windows-notification-history) · [Active native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45216595514).

## Windows glyph capture and fixed-revision worker restore (2026-11-23)

The Fedora x64 run at `e728e86` exercised all four shipping worker
restarts through Rust's SQLite backup API. Detached replay verified 364
indexed files, 158 exact Git sources, the Rust executable, the C# test
assembly and all four consumed database hashes. The readback SHA-256 is
`0aa46b58ac93a6a911de7580ddec3c16cb5d85947fb1db10df25ae5e589c2cff`.
[Worker restore contract](rust/rw01-storage-contract.md#external-state-after-deletion-and-timestamp-repair).

The Windows glyph observer now verifies the intentionally focused control
and the exact geometry of the filename it captures. Independent review
identified a possible one-pixel shift and verified that the corrected
guard detects it. The seven portable text tests and PowerShell checks
passed locally. The working change still requires a native repeat on
both Windows desktops.
[Caret-free capture](rust/rw02-windows-text.md#focus-when-capturing-the-caret-free-field).

## Rust backups after propagated deletion and pending repair (2026-11-23)

On Fedora x64 four shipping workers restarted after download, upload,
deletion or interrupted repair from the bytes returned by Rust. Independent
review matched the eight changed sources, the four xUnit executions and
the before/after SQLite tables. The deletion peer retained the same nine
bytes. Restart completed the pending repair and preserved account history.
Two review findings were resolved. A failed case now retains its original
evidence while the independent cases continue. Executable regression
tests reject donors from different worker profiles and a journal that
contradicts its original entry. The four-target rerun from a clean source
revision and rollback after the installed Rust candidate's own activity
remain open. [Inputs, controls and replay](rust/rw01-storage-contract.md#external-state-after-deletion-and-timestamp-repair).

## Native repair and deletion references (2026-11-23)

At `e558b42` both new C# worker cases passed on all four native targets
and on Fedora x64. After restoring the pending backup, each worker
completed its timestamp repair with the original transfer and account
history. After restoring the latest deletion backup, the peer retained
the same nine bytes in trash and received zero additional writes.
Detached replay matched all eight reports from their SQLite backups,
media and xUnit results and verified the three compiled DLL hashes
on each target. The full Ubuntu suites passed
571 cases per host. Both Windows suites passed 562 with nine Linux-only
skips. The tooling suite ran 181 tests with five platform skips using a
temporary GPG test keyring. The installed Rust candidate's own activity
and rollback remain pending.
[Native originals and four-host readback](rust/rw01-storage-contract.md#external-state-after-deletion-and-timestamp-repair).

The same revision passed the four native feasibility jobs, CI and CodeQL.
Ubuntu passed 37 workspace tests and 15 watch scenarios per architecture.
Windows passed 34 and 14, and separately passed 208 C# recovery assertions
per architecture. Detached replay matched all eight Rust backup exchanges
for uploads and downloads. Its SHA-256 is
`90c72fdcac81b3bd74bfc85d1a6e2fc214f61138fa707839789783d60729e43f`.
[Native results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45220170042) · [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45220184362) · [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45220184524).

Both Noble desktops at `1b95ba0` completed the pinned package rebuild,
reopened the Rust GUI from two Plasma panel clicks and met all eleven
native X11 resource limits. The stock Documents portal still refused
the required lock on both hosts. On Windows the ordinary-user launch
exited with no diagnostic bytes on either architecture. The elevated
control again completed its eight ownership events. Interactive Windows
evidence and the two frame-depth measurements remain under review.
[Ubuntu desktops](rust/rw02-native-gui.md#ubuntu-native-results-at-1b95ba0) · [Windows writer](rust/rw02-cross-session.md#native-writer-and-scheduler-cleanup-at-1e58541).

## Eight native worker restores and two external side effects (2026-11-23)

All four targets at `653f255` passed the shipping worker upload and
download through Rust's SQLite backup API. Independent replay matched
all eight reports, all 1,270 indexed files and the 154 original source
files in each archive. The detached readback SHA-256 is
`6099697c7aa98840aeab7bef95ac2ffc48728e998b29c32cf62243e6b4a75709`.
All four reference suites also passed. Ubuntu ran 569 cases on each
architecture. Windows passed 560 and skipped nine Linux-only cases per
host. [Native results](rust/rw01-storage-contract.md#peer-content-after-a-synthetic-upload).

Two separate working-tree references ran on Fedora x64. After an
interrupted timestamp correction, the C# worker reopened a standalone
backup with the repair still pending. The corrected file time survived
both database restores and the worker completed the journal. Three
negative trials detected an incorrect donor, an incorrect file time
and altered file content. In the deletion trial the shipping HTTP client
trashed one exact asset. Its synthetic peer retained the original bytes
and observed zero additional trash requests after restart. The original
grouped timestamp suite passed nine of ten locally. A separate inotify
watch on an empty test directory returned `ENOSPC` immediately before
the repeat, and the existing cancellation test timed out on its file event.
Both new tests passed in their focused runs. The next check uses the
same revision and original first-party DLLs on the four native targets.
[Side effects and replay](rust/rw01-storage-contract.md#external-state-after-deletion-and-timestamp-repair).

## Worker backup replay and Windows notification history (2026-11-23)

At `c4b876c`, the offline Fedora x64 storage trial restored both a download
and an upload through Rust's SQLite backup API. Each restarted C# worker
reconciled the same file and album without another transfer. Replay matched
both original reports byte-for-byte, all 318 indexed files and 154 archived
sources from Git. The peer retained the eight uploaded bytes and the same
asset ID. The readback SHA-256 is
`a9f0a6c8f030a4a9daf3a4662d5593106c26343588b4a46573205eca24b09565`.
[Activity evidence](rust/rw01-storage-contract.md#peer-content-after-a-synthetic-upload).

The new Windows trial observes normal and suppressed notifications through a
test shortcut's own WinRT history. It verifies each entry's content and
removal in separate processes. Both MSVC targets passed cross-Clippy and
the service tests passed 51 portable checks. The independent review
verified that detached replay requires the original PE import table,
native build report and input desktop. Native delivery, banner visibility
and user activation still require Windows observations. RW-02 remains open.
[Windows trial](rust/rw02-windows-services.md#windows-notification-history).

## Released installer behavior on the four hosted targets (2026-11-23)

At `1b95ba0`, both original Windows MSI files installed and uninstalled
successfully during cleanup. The test stopped before repair because it
expected a migration action absent from the compiled MSI tables. Both Noble
jobs imported the original OSTree commit and failed to reach a system bus at
deployment. The revised Linux fixture completed the entire offline installation,
repair and removal in Noble and Fedora x64 userspace on the local Fedora kernel.
The Windows fixture now checks the actual compiled actions and sole desktop
shortcut. At `0f29659`, all four jobs then completed actual install, repair
and uninstall. Both native Linux payloads matched all 785 entries. Windows
x64 verified 439 files and ARM64 verified 438. Direct replay of the four
original archives recovered the complete SQL fixture and original YAML
after uninstall. The four-host readback SHA-256 is
`ccf92ed76a89e2ce5aeafaeec38b2fa0c0ce48c2e8ea94095b93d03ad17b31d9`.
[Original run and receipts](rust/rw01-installed-packages.md#first-native-package-run).

The Fedora x64 upload exchange returned a Rust-generated SQLite backup to
the shipping worker. The peer retained all eight uploaded bytes through the
second reconciliation. The reference formerly missed some album mutation
methods. Independent review verified the corrected peer covers all 17 asset
client signatures and rejects unexpected writes even if the caller catches
the error. Ten native negative trials failed at the intended check. The
working-tree receipt has SHA-256
`85dfb12e8cae044794260191290fd62857a27ebd681709622435f8179ba12af0`.
The subsequent clean Fedora result is recorded above.
[Reference and replay](rust/rw01-storage-contract.md#peer-content-after-a-synthetic-upload).

## Four native upload references and package migration baseline (2026-11-23)

At `9efe6f4` all four shipping upload references passed. Ubuntu passed
568 tests on each architecture. Windows passed 559 and skipped nine
Linux-only tests per host. All four independent feasibility jobs passed,
including 37 workspace tests and 15 watch cases on each Linux host and
34 and 14 on each Windows host. Both Windows targets completed 208 C#
recovery assertions. [Upload reference](rust/rw01-storage-contract.md#peer-content-after-a-synthetic-upload) · [Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45175252054).

The original 3.0.4 Flatpak completed a clean, private Fedora x64 install,
repair and uninstall. The 785-entry payload and both retained synthetic
profile files matched. The two original Windows cabinets supplied the
expected hashes for 877 files. Independent review verified the original
cabinet contents and the full Fedora result, including all 16 evidence
hashes. The four native hosted package jobs are the next check.
[Installed package reference](rust/rw01-installed-packages.md).

The Fedora rehearsal repeated at `285101b` from clean fixture sources.
Direct SQL replay again recovered the full synthetic corpus. The eight
portable Python tests, PowerShell controls and both workflow syntax checks
passed locally. The repository tooling suite completed 178 tests with
five platform skips using a temporary GPG keyring and the reviewed
PowerShell 7.7.0 executable.

At `549066f` and `ba02f8b` the x64 GDI control met all four WPF response
limits. Full egui exceeded the scan close and reopen limits on x64 and
met all eleven limits on ARM64. The ARM64 GDI control stopped at its first
screen observation. The dated Ubuntu snapshots reproduced all six
authenticated release indexes and the four original portal source files.
The local Noble guest rebuilt from all 696 x64 packages and the
Noble-linked GUI reopened after two Plasma panel clicks.
RW-02 remains active. Next, test the full egui software renderer with the
second frame-queue setting on the two Windows targets and repeat the
Ubuntu desktop trials with these pinned inputs.
[Windows controls](rust/rw02-windows-window.md#visible-gdi-and-retained-egui-under-the-same-inventory) · [Ubuntu sources](rust/rw02-plasma.md#reproduction).

The two-frame software-adapter trial at `a44848d` passed both Windows
cross-Clippy configurations, native Fedora release compilation and local
offline reconstruction. Thirty-seven portable window, text and display
tests passed. A native Windows bitmap test remains for the hosted run.
Independent review replayed twelve original scan trials and rejected
missing or corrupt raw traces. The portable editor controls rejected
cursor-only changes. [Frame queue comparison](rust/rw02-windows-window.md#one-or-two-queued-frames-on-the-windows-software-adapter).

On both recent Windows runs, independent replay confirmed the x64 Shell's
show callback without observing the notification title and body. On ARM64
the Shell refused registration before the send. All 16 launcher profiles
were removed. Two separate retained-tray profiles at `ba02f8b` completed
removal on the same handles after Windows error 145. Foreground keyboard
handover on ARM64 remains open. [Notification results](rust/rw02-windows-services.md#sampling-across-the-shell-request) · [Launcher results](rust/rw02-instance.md#launcher-cleanup-and-foreground-at-549066f-and-ba02f8b).

## Worker download reference and Ubuntu desktop checks (2026-11-23)

The shipping worker downloaded a six-byte synthetic photo on Fedora x64.
The before backup contained no mapping or account history. The after backup
contained the downloaded asset and its account Last Sync. Restart from that
backup reconciled the same album and watch root with zero additional
transfers. Independent review added a positive album-list observation on
both runs and bound the two loaded assemblies and the original evidence
to their xUnit result. At `cf38f1a`, all four native reference jobs passed.
Each Ubuntu target passed 567 tests. Each Windows target passed 558 with
nine Linux-specific skips. Independent readback verified all eight original
backups and all four media files. The local focused case passed from the
same commit. An earlier local repeat of the full persistence class passed
34 of 66 tests. Six cases explicitly reported the shared inotify limit,
and a single native descriptor also failed at that time. The other failures
were timing, transfer and ordering assertions. The earlier local full-class
run passed 66 of 66. Both full hosted Ubuntu runs passed with the new case.
[Download activity reference](rust/rw01-storage-contract.md#download-activity-and-the-latest-backup).

The Rust backup example at `2353424` ran eleven cases on Fedora x64 with
the pinned compiler and bundled SQLite. The two complete donors passed,
including one with a different fixture label. Nine controls refused their
inputs. The stale refusal carries the actual request token and database SHA.
The C# exchange at `738e1d6` refused an oversized response before restarting
the worker. At `ba02f8b` the combined offline run passed on Fedora x64.
The real second C# worker opened the Rust backup and retained the original
mapping, history, six-byte photo and native file times after reconciling
the same album. Independent replay reproduced all 1,278 readback bytes and
matched all 153 archived project sources. The same trial then passed on
Windows and Ubuntu x64 and ARM64. The four original worker reports
reproduced byte-for-byte. On each host Rust refused the pre-download
backup and the restarted C# worker made zero transfers from the newer
one. Each of the four separate C#-only reference jobs also passed.
[Native backup procedure](../tools/rust-qa/storage/README.md#restore-after-a-synthetic-download) · [Four-host worker run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45172804585) · [C# reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45172804686).

The shipping upload reference at `c0abae3` also passed on Fedora x64.
The peer received the opened stream once and retained its bytes after
the worker restarted from SQLite. Independent review identified unobserved
trash and album mutation requests. Two test-only mutations then confirmed
the corrected assertions fail on either request.
[Upload reference and limits](rust/rw01-storage-contract.md#peer-content-after-a-synthetic-upload).

At `8566f81`, the original Linux archives verified all eleven X11 budgets
and the SQLite and realtime results on both architectures. ARM64 observed
two real Plasma panel clicks. Both x64 fixture downloads lost their HTTP
connection before response headers. Commit `549066f` passed seven
downloader tests and a private HTTP replay. Its hosted desktop run also
exercises the Windows GDI, tray, notification and profile-cleanup changes.
RW-02 remains open.
[Ubuntu results](rust/rw02-native-gui.md#ubuntu-native-results-at-8566f81) · [Native run at 549066f](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45167710471).

Independent readback of the completed Windows archives at `8566f81` found
that the retained Mailbox window met eleven of eleven limits on ARM64 and
eight on x64. Windows x64 exceeded the limits for idle close, scan close
and scan reopen. The independent observer found no matching notification title and body
on either host. All four native archives passed the
detached YAML and SQLite checks, and their development notices and SPDX
documents reproduced byte-for-byte. [Windows timings](rust/rw02-windows-window.md#retained-window-at-8566f81) · [Shell observations](rust/rw02-windows-services.md#original-desktop-at-8566f81) · [YAML checks](rust/rw02-yaml.md#reading-the-original-yaml-file-bytes) · [Storage matrix](rust/acceptance.md#native-evidence-matrix).

## Four-target checks and the Windows renderer comparison (2026-11-23)

At `8566f81`, the raw YAML round trip passed its native step on Windows
and Ubuntu, on both x64 and ARM64. All four native feasibility jobs also
passed. Independent readback of their ten archives verified 37 workspace
tests and 15 file-watch cases per Linux target, 34 and 14 per Windows
target, and 208 C# recovery assertions per Windows target. The readback
SHA-256 is `3a5a827726dea94d3e3f7fabdb63cccd25e777b0ee374562facc0e8b3ba92b54`.
The draft PR CI passed. Both hosted Rust CodeQL configurations again ran
40 queries on the recorded foundation tree and reported zero alerts.
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45159516267) · [Desktop and YAML run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45159516037) · [Draft PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45159526233) · [Rust CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45159525936).

The GDI diagnostic at `763048a` passed six portable tests, Rustfmt and
strict Clippy for both Windows targets. Independent review verified that
the idle timings use the WPF warm-up sequence, and that qualifying scan
samples bind the visible pixels, frame and HWND to real file activity.
Commit `89883ea` also reads the shipping WPF tray icon after each idle
trial. Its lookup passed the independent receiver and error-path review.
Both comparisons await native Windows results. RW-02 remains open.
[Renderer procedure](../tools/rust-qa/windows-gdi-control/README.md) · [Shipping tray control](rust/rw02-windows-services.md#shipping-wpf-tray-lookup).

Commit `effae21` closes the earlier gap between the UIA observer's baseline
and the return of the Windows notification request. Independent review
replayed four timing edge cases. All 41 Python checks, the PowerShell
pixel and timing controls and the 178 repository tooling tests passed.
The native measurements still need to establish
whether the real desktop presents the unique title and body.
[Notification timing](rust/rw02-windows-services.md#sampling-across-the-shell-request).

The original Windows launcher at `8566f81` reopened on both architectures.
x64 obtained foreground immediately. ARM64 stayed in the background for
40 samples over 2,005 ms. Its separate private restart drained, then profile
cleanup received error 145. Commit `579fbcc` preserves the error and limits
retries to the same verified directory handle. Independent review passed.
[Native launcher results and cleanup test](rust/rw02-instance.md#private-launcher-cleanup-at-8566f81).

## Legacy YAML byte compatibility (2026-11-23)

At `a7a62fa`, a clean Fedora x64 build passed all 13 offline assessment
steps. Rust read 54 archived original files. The shipping C# loader reopened
70 Rust-written files and passed 140 comparisons. Ten damaged files were
readable with the same replacement characters in both languages and retained
their original bytes. Independent review verified the relocated archive and
22 rejection controls. [Raw file evidence](rust/rw02-yaml.md#reading-the-original-yaml-file-bytes).

## Rust foundation CodeQL (2026-11-23)

The extended CodeQL suite analyzed the five-crate foundation locally with
both target configurations. It ran 40 queries, including 20 security rules,
and reported zero alerts and zero extraction errors on each. The source
archive matched all 19 Rust files in Git. The Linux configuration activated
17 files and the Windows configuration activated 18. Their combined
coverage includes the platform-specific filesystem and logging modules.
The Rust tree was `51b7bff74a760b6f888b6c06b551303dc0a50be7`.
Commit `3b08278` adds the read-only draft-PR workflow. Native runtime and
the standalone GUI have separate assessments. [Reproduction and scope](development.md#rust-foundation-codeql).

The first hosted run on `267c217` passed both configurations. The downloaded
SARIF documents and coverage tables matched the Git sources and independent
local analyses. They report 2,914 Linux and 2,906 Windows lines of user code,
with zero alerts, extraction errors or warning-level diagnostics per target.
[Linux report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45152719796/artifacts/14807885505) · [Windows report](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45152719796/artifacts/14806698523).

## Native candidate assessment at 6af7100 (2026-11-23)

All four native feasibility jobs passed at `6af7100`. Readback of the ten
Actions archives confirmed 37 Rust workspace tests and 15 watch-event cases
on each Linux target, and 34 tests and 14 cases on each Windows target.
All four matched 5,844 requests in each casing profile. Both Windows hosts
observed encrypted SMB 3.1.1, and their eight storage recovery cases each
passed a total of 208 C# assertions. The independent four-host readback
SHA-256 is `af82995f54e10d8bb266808535aa56f2dcb9338ad33a73ad7f75b57528655784`.
The local repository suite passed all 178 tests. Draft PR CI passed.
GitHub's default CodeQL jobs analyzed Actions, C#, JavaScript/TypeScript
and Python. The four native desktop jobs run separately.
[Native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662890) · [PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144674806) · [Desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662858).

Both Ubuntu desktops passed all eleven same-host budgets and two pointer
activations through the running Plasma panel. Their offline compiler
receipts, notices and SPDX reports reproduced exactly. The retained Windows
x64 launcher obtained keyboard focus. The ARM64 HWND remained in the
background for 41 samples despite a successful handoff grant.
[Desktop measurements and archives](rust/rw02-native-gui.md#native-follow-up-at-6af7100) · [Windows visibility](rust/rw02-windows-window.md#testing-visibility-changes-without-resetting-the-window-frame).

Both Windows desktop jobs finished with failures. ARM64 met all eleven
retained-window resource limits. On x64 the p95 values for idle close,
scan close and scan reopen were 26.561, 35.398 and 35.614 ms against
14.571, 30.582 and 22.003 ms. The original x64 Shell accepted a late
notification and returned a show callback. Independent title/body
presentation is still unconfirmed on either host. All four compiler
receipts, notice archives and SPDX documents reproduced offline.
[Windows timings](rust/rw02-windows-window.md#native-retained-window-results-at-6af7100) · [Four-target notices](rust/rw02-combined-notices.md#native-notices-at-6af7100).

The canonical Windows launcher reopened on both original desktops. x64
obtained foreground immediately. On ARM64, Windows declined the granted
handoff and the window remained visible in the background for 2,044 ms.
Both private restart and cleanup cases passed. The original x64 Explorer
registered the integrated icon, but none of the four button queries found
an overflow provider. ARM64 Explorer rejected the initial add and both
retries. Both hosts again excluded an elevated writer across two sessions.
Standard-user exclusion still requires two eligible sessions.
[Ordinary launches](rust/rw02-instance.md#native-windows-launcher-at-6af7100)
· [Explorer observations](rust/rw02-windows-services.md#original-and-private-explorer-at-6af7100)
· [Cross-session writer evidence](rust/rw02-cross-session.md#native-writer-and-scheduler-cleanup-at-1e58541).

## Windows activation and resource results (2026-11-23)

The retained Windows candidate at `4975c45` changes only visibility on a
normal owned HWND when both native style words match its cached state.
Commit `9de3ded` checks the actual hide and reopen paths separately.
Independent review reproduced the 217-file winit tree, the paired source
archive and the native Fedora compiler outputs. Four Rust controls and 18
portable fixture tests passed, as did cross-Clippy for Windows x64 and
ARM64. Both native Windows performance runs are required to evaluate
the change. [Candidate and evidence requirements](rust/rw02-windows-window.md#testing-visibility-changes-without-resetting-the-window-frame).

The Linux ARM64 Plasma panel fixture at `725f1cd` has its own signed Ubuntu package
inventory. Its 691 archives include 598 ARM64 builds and 93
architecture-independent packages. Their payload and copyright hashes were
verified. The previously observed physical panel activations were on x64.
The ARM64 panel requires its own native run. [KDE panel fixture](rust/rw02-plasma.md).

At `1e58541` both Ubuntu desktop jobs, all four native feasibility jobs,
the draft PR's CI and CodeQL passed. Both Windows desktop jobs failed.
The original x64 Desktop confirmed ordinary second-launch foreground and
retained keyboard focus. On ARM64 the retained window reopened with its
worker. Windows refused its foreground request. The canonical ARM64 private
restart drained, then cleanup received Win32 error 32 before the independent
Default-desktop test. Commit `68f68c0` preserves the original-desktop result
first and identifies any busy entry during cleanup.
[Launcher evidence](rust/rw02-instance.md#native-windows-launcher-at-1e58541)
· [Native assessments](rust/rw02-native-gui.md#native-follow-up-at-1e58541)
· [PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45124503587).

ARM64 again met all eleven retained-window limits. The x64 candidate
exceeded three. Every over-budget x64 close in the regular dispatch trial
waited through visible redraw. On 78 of 81 slow reopens the native show
call overlapped at least half of the response time. The original x64 Shell
registered the integrated icon but no provider activation was observed.
The ARM64 Shell refused all nine adds. Both late notification trials
stopped before sending a notification. Commit `5321181` fixes the
fixture-directory mismatch and its portable regression passes.
[Window measurements](rust/rw02-windows-window.md#retained-measurements-with-explicit-foreground-requests-at-1e58541)
· [Notifications](rust/rw02-windows-services.md#late-notification-on-the-original-desktop).

The native writer guard again performed eight ordered ownership operations
in two elevated sessions of the same account per Windows host. Both
scheduled-task cleanups returned zero. Neither standard-user launcher reached
its writer. On November 23 the repository reported no registered self-hosted
runners. Existing standard-user sessions and an actual mixed-DPI/RDP desktop
remain necessary for those trials. RW-01 is accepted and RW-02 remains open.
[Writer results and scheduler cleanup](rust/rw02-cross-session.md#native-writer-and-scheduler-cleanup-at-1e58541)
· [Display requirements](rust/rw02-windows-display.md)
· [Full acceptance matrix](rust/acceptance.md#native-evidence-matrix).

## Four-host storage and the Windows desktop rerun (2026-11-23)

RW-01 is accepted and RW-02 is active under the original RW-01–07 goal.
At `93ecc35` all four targets passed the storage build and native tests.
Direct SQL readback covered 32 databases, eight live-WAL backups, 120
stored-key lookups and eight untouched version-99 controls. All eight
database files per operating system were byte-identical between x64 and
ARM64. The native compiler inputs, notice archives and SPDX documents
for the combined development executable also reproduced on all four hosts.
[Storage readback](rust/rw02-legacy.md#native-desktop-storage-at-93ecc35)
· [Four notice and SPDX receipts](rust/rw02-combined-notices.md#native-notices-at-93ecc35).

Both Ubuntu desktop jobs passed. Windows ARM64 met all eleven retained
window performance limits. Windows x64 met eight. Its idle close took
46.72 ms at p95, its scan close 37.55 ms and its scan reopen 39.10 ms.
The x64 limits were 14.26, 31.58 and 22.79 ms respectively. Root repaint
produced zero DXGI presentations in all 547 verified hidden x64 intervals.
Earlier x64 results at `0a2b5ca` met all eleven limits. Windows interactive
tray activation, ordinary-user writer exclusion and the mixed-DPI/RDP
observations remain open. [Native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45083264235)
· [Retained-window measurements](rust/rw02-windows-window.md).

The candidate at `1e58541` preserves an explicit Windows Open until the
new or retained window is visible. Its original-Explorer check preserves the
identity of the popup and handles an invocation that already took effect
when COM returned an error. Both changes received independent source and
regression review. The same native Linux build passed all four lifecycle
cases, keyboard input, clipboard and password masking on private Fedora
X11 and Wayland desktops. The corrected Windows paths and the comparison
with the original WPF budgets are in the new native run.
[Explicit activation](rust/rw02-instance.md#explicit-windows-foreground-requests)
· [Fedora results](rust/rw02-native-gui.md#fedora-input-and-lifecycle-after-the-focus-change)
· [Four native desktop jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45124494708)
· [Native filesystem and compatibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45124494628)
· [Draft PR 46](https://github.com/VoltKraft/immich-folder-watch/pull/46).

## Windows ordinary launch, Shell registration and writer authority (2026-11-23)

At `93ecc35` a second launch on each original Windows desktop reopened the
canonical GUI, retained its worker and exited as the only member of its job.
The x64 window was foreground immediately. The ARM64 window was visible
throughout 41 samples over 2,042 ms and stayed in the background. On both
private desktops native enumeration found the titled visible GUI and its
hidden witness. The additional name query failed with Win32 error 5 before
the private restart. On the original x64 desktop the first physical icon
pixel differed from the requested marker. ARM64 refused the initial add.
Readback verified six archives and 31 Git source files per architecture.
[Original console and private desktop](rust/rw02-instance.md#ordinary-second-launch-and-private-desktop-at-93ecc35)
· [Shell observations](rust/rw02-windows-services.md#original-explorer-and-the-primary-gui-at-93ecc35).

The cross-session writer guard excluded each competing writer in two
elevated sessions of the same account on both Windows architectures. Both
hosts identified the ordinary-user trust level on a private console. The
subsequent launch exited before a standard-user writer could be measured.
The x64 scheduler had already stopped an instance during cleanup. Commit
`c4ba904` checks that race against a fresh empty instance collection.
[Writer results and original archives](rust/rw02-cross-session.md#hosted-private-console-and-lock-results-at-93ecc35).

Local integration now schedules the retained-window launcher, real Explorer
activation and late notification assessment on both Windows targets. The
native compiler evidence binds the GUI binary to its Cargo executable
target. The retained observer requires a native ordering witness for
same-tick visibility events. The notification observer requires separate
physical hits for title and body and corroborates the original Explorer
throughout the attempt. Commit `974bf45` checks process liveness on the
open handle. Both MSVC cross-Clippy runs, 34 service controls and all
178 repository tests passed locally. Commit `7fd8706` verifies private
window membership directly on the held desktop. The corrected observers
and retained activation still require their native runs. RW-02 remains
open under the original seven-package goal.
[Windows measurement](rust/rw02-windows-window.md)
· [Late notification](rust/rw02-windows-services.md#late-notification-on-the-original-desktop)
· [Stack decision](rust/rw02-stack-decision.md).

Both Ubuntu jobs at `93ecc35` subsequently passed. All eleven X11 limits
held, including scan reopen p95 of 1.08 ms on x64 and 0.92 ms on ARM64.
Both original compiler and notice ZIPs reproduced on each architecture.
The direct SQL replay checked all nine rows of both WAL backups, all 30
stored-key lookups and the ten controls per host. The four-host storage
readback above includes the completed Windows jobs.
[Ubuntu desktop, transport and notices](rust/rw02-native-gui.md#native-follow-up-at-93ecc35)
· [Storage and SQL](rust/rw02-legacy.md#native-desktop-storage-at-93ecc35).

## Four native compatibility runs at 93ecc35 (2026-11-23)

RW-01 is accepted and RW-02 is active. All four targets passed the complete
native feasibility run at `93ecc35`. Both scalar modes passed 5,844 requests
per target. Each Windows target passed encrypted SMB and all eight recovery
cases, including 208 C# assertions. The native and C# reference archives
were independently replayed. The two readback SHA-256 values are
`0b479754d9b3f1e49ceef572dde4163994b6c5c66f63b4f71e1f575c7852753d`
and `db19d34284b8ba1c51ffc6db5f8f327f32250486a687ff761eaf854cb76f2d9f`.
The desktop and installer criteria have separate evidence gates.
[Native casing receipts](rust/rw02-legacy.md#managed-globalization-invariant-casing-in-net-10012)
· [Filesystem and recovery](rust/rw02-filesystem.md#four-native-hosts)
· [Acceptance matrix](rust/acceptance.md#native-evidence-matrix).

The completed desktop run at `0a2b5ca` qualified all eleven retained Mailbox
limits on both Windows hosts. During a 100,000-file scan, reopening took
11.343 ms at p95 on x64 and 4.261 ms on ARM64. The x64 regular root-wake
trace had zero hidden presentations in 303 intervals. Each target's
original notice ZIP and development SPDX document reproduced byte-for-byte.
Both native Windows logs confirm the SQLite example warning corrected at
`dff8cb0`. Native activation of the integrated window and Shell remains
open. [Windows performance evidence](rust/rw02-windows-window.md#native-retained-window-results-at-0a2b5ca)
· [Four-target notice and SPDX readback](rust/rw02-combined-notices.md#native-notices-at-0a2b5ca).

## Ubuntu desktop, storage and native notices (2026-11-23)

Both Ubuntu desktop jobs passed at `0a2b5ca`. Replaying the three
100,000-file trials per target reproduced all eleven X11 response and
resource checks. Direct SQL on the archived C# databases matched all
30 stored-key answers per target. The two published development notice
ZIPs and SPDX inventories reproduced byte-for-byte from their native
compiler receipts. [Native results](rust/rw02-native-gui.md#native-follow-up-at-0a2b5ca)
· [Original notices](rust/rw02-combined-notices.md#native-notices-at-0a2b5ca).

Commit `8e32c84` requires evidence that the original Windows Shell process
actually exited before accepting a missing tray icon during shutdown.
The retained and canonical GUI source checks at `ccf42f1` matched on all
four target graphs. Commit `dff8cb0` corrected the Windows build of the
private SQLite study directory. Its normal Fedora storage run passed all
16 steps. Commit `17b3199` added ordered Shell registration and removal
observations. Independent review confirmed the remaining two observer
fixes at `a4d951d` against 35 tests and 77 reachable operation sequences.
The corrected launcher, tray and storage trials still require native runs.
Both hosted writer fixtures also returned empty pipes on their trust-level
queries. The next native run can repeat that query on its own private console.
[GUI dependency verification](rust/rw02-gui-dependencies.md#windows-notification-area-bindings)
· [Storage example](rust/rw02-legacy.md#windows-storage-example-compilation).
[Windows Shell review](rust/rw02-windows-services.md#primary-gui-and-shell-callback)
· [Standard-user query](rust/rw02-cross-session.md#trust-level-query-on-the-hosted-machines).

## Runtime selection and Windows launcher evidence (2026-11-22)

RW-01 is accepted. RW-02 remains active. At `0a2b5ca` all four hosted
C# references matched 29 files and 215 assertions. The four native Rust
jobs passed the ordinary comparison and rejected the hosted CoreLib patch
before the managed comparison. The clean Fedora repeat of `c1fd776` built
the oracle once and passed all fourteen steps with both children using the
selected .NET 10.0.12 runtime. The original feasibility and reference
readbacks have SHA-256
`1ba52ce8f5ae6f63acfaaa7ef00141974a79c0603b1329c9352aacc6a045aec0`
and `b0cd60e4e9535305a4a6b197a6c9c464ab77ab9bbda4ee1fd1079ecf3927e6c6`.
[Casing results](rust/rw02-legacy.md#managed-globalization-invariant-casing-in-net-10012)
· [Acceptance matrix](rust/acceptance.md#native-evidence-matrix).

Both Windows hosts reopened the elected GUI through a normal second launch
on the original desktop, retaining the same primary and worker. Both private
launches created their visible window on the wrong desktop. Each secondary
job recorded a second, unidentified process. The launcher results are failed.
At `706cb94` the primary GUI gained its own native Shell receiver. At
`76650d4` the four revised GUI dependency graphs and the retained eframe
source were verified. The Fedora combined offline build and Wayland relink
passed, including the 74 source hashes checked against that commit.
The next Windows runs must observe the corrected private launch, actual Shell
callback, secondary process count and same-worker cleanup on both architectures.
Commit `3dbc123` selects the named desktop at process creation.
Commit `8beb432` requires a visible on-screen window, an exact Shell item
and a callback ordered after its provider invocation. Thirty launcher tests
passed. At `9282426` the receiver retries registration if a new Shell first
refuses the icon. Nine GUI tests passed on Fedora and both Windows MSVC
targets passed cross-Clippy. The local repository suite passed all 178 tests.
[Ordinary launcher](rust/rw02-instance.md#native-desktop-selection-and-ordinary-reopening-at-0a2b5ca)
· [Primary GUI tray](rust/rw02-windows-services.md#primary-gui-and-shell-callback)
· [Combined native qualification](rust/rw02-combined-profile.md#native-qualification).

## Native rewrite assessments and independent storage review (2026-11-22)

RW-01 is accepted. RW-02 remains the active package of
[M-RUST-IMPLEMENTATION-20261114](project.md#m-rust-implementation-20261114).
Both Ubuntu desktop jobs passed at `7517e3b`. Both Windows targets passed
all three ordinary filename edits, all four standalone font cases and seven
ordered NVDA speech cues. At both `8b64330` and `7517e3b` the Japanese IME
showed preedit, committed あ, restored the language settings and removed the
temporary profile on each architecture. The hosted Windows desktops each
reported one 96-DPI console monitor. The Linux GUI built from the later
`f4d5b3a` sources also passed private Fedora X11 lifecycle, clipboard, Orca
and Japanese input checks, plus Wayland Japanese input and four transitions
between two outputs. [Four native desktop archives](rust/rw02-native-gui.md#native-follow-up-at-7517e3b)
· [IME receipts](rust/rw02-windows-ime.md) · [Font observations](rust/rw02-font-coverage.md).

At `8091469` both Ubuntu desktop jobs again passed. Recomputing their three
100,000-file trials reproduced all eleven same-host performance checks per
architecture. Ubuntu x64 and ARM64 reopened in 0.89 and 0.90 ms at scan p95
and each passed all sixteen loopback transport cases. [Ubuntu native receipts](rust/rw02-native-gui.md#native-follow-up-at-8091469)
· [TLS identity observations](rust/rw02-realtime-transport.md#tls-endpoint-identity).
Both Windows private Shells refused two registration attempts on the same
taskbar. The x64 original Shell accepted the icon and reported its balloon.
Neither host delivered a tray activation. The guard excluded writers in two
elevated sessions on both hosts. The ordinary-user fixture again stopped
before either writer ran. Source inspection across Fedora, Ubuntu, Debian,
Arch and openSUSE found the released Documents-portal read lock unavailable
in the examined packages. [Portal package sources](rust/rw02-portal-upstream.md#additional-distribution-sources-checked-on-2026-11-22).

The two official Unicode data inputs reproduce the distinct .NET invariant
uppercase tables observed on Fedora and on all four hosted targets. The
Fedora Rust probe passed 5,844 requests with each independently generated
table, and the strict comparison rejected a third synthetic mapping. The
four native jobs at `8091469` each qualified the 15.1.0 table. The shipping
C# store on Fedora produced two distinct insensitive keys with ICU 74.2 and
one with ICU 78. Changing either reader's library hid the existing entries
and repairs while leaving both accounts' transfer history readable. The
Rust read-only probe passed 56 lookups on the original C# backups and
eighteen controls on copies across the two environments, including
native source normalization and the complete same-process writer table.
The same .NET version in globalization-invariant mode produced identical
fixture databases to ICU 78 but a different 1,475-row casing table. Both
reference readers refused the unfamiliar writer. Independent replay at
`b77fc12` matched all 56 lookup answers, 299 evidence hashes and 137
source files. It also identified a whitespace-only account that the C#
store rejects. The correction passed 60 lookups and twenty controls across
the two genuine writers. At `727d052` the full Fedora storage entry point
passed all 16 steps. Its 302 evidence files and 137 Git source hashes matched.
The production new-key
policy and installed migration remain open.
[Casing qualification](rust/rw02-legacy.md#independently-reproduced-casing-profiles)
· [Stored-key experiment](rust/rw02-legacy.md#stored-sqlite-identities-across-two-casing-profiles).

The tagged .NET source and Unicode 16.0 independently reproduce the third
profile. With the same twelve input filenames the legacy C# store retained
eleven, ten or eight distinct insensitive entries under the three profiles.
The native Fedora scalar probe passed 5,844 comparisons each using the ICU
and managed tables at clean revision `da448ed`. All twelve native steps
passed. The comparison matched both oracle assemblies and CoreLib files.
The additional hosted comparison is selected in the normal feasibility
entry point. [Managed casing evidence](rust/rw02-legacy.md#managed-globalization-invariant-casing-in-net-10012).
At `733194b` all 318 Rust lookups on the three original writer profiles
matched the independent SQL projection. Fourteen controls passed. The separate
two-profile qualifier still refused the managed writer.
Independent review reproduced all 36 archived C# outputs, matched 5,400
additional Rust queries to SQLite and confirmed 25 additional refusals.
[Stored-key observations](rust/rw02-legacy.md#read-only-lookup-across-three-historical-writers).

Commit `66d9fd6` produced four SPDX inventories from the verified native
builds at `a66e045`. Each passed the pinned SPDX 2.3.1 schema and reproduced
byte-for-byte. The independent review checked source licenses, font assets
and all 74 indexed build outputs. The documents cover 337 and 336 compiled
Cargo packages on Linux x64 and ARM64, and 250 and 249 on Windows x64 and
ARM64. The packaged product inventory remains open under RI-AC09.
At `7517e3b` the assessment workflow generated all four inventories on the
native hosts. Local replay from the authenticated archives reproduced each
uploaded document byte-for-byte and passed the official schema and native
inventory controls.
Independent review of the four locally reconstructed development notice
ZIPs at `577843b` found three omissions. The two Linux inventories omit
the core Wayland protocol XML and five Plasma protocol license texts.
All four initial bundles omitted applicable per-file ring copyright and
permission notices. Independent review of `9f68c58` closed all three findings
for the development builds. Across the four corrected ZIPs, 2,356 complete
original files and 9,714 byte-range references matched their sources. All
four corrected SPDX documents passed the schema. The native workflow now
selects notice generation using its uploaded compiler receipt as input.
The native Fedora build at `9f68c58` produced the corrected inventory,
402 build units, 1,799 notice ZIP members and an SPDX document with 446
packages. Its relinked executable reported the edited Wayland interface.
Offline replay reconstructed that receipt twice from each of the four
`7517e3b` archives. All 1,798 indexed files in the resulting Linux x64
notice ZIP matched the independently reviewed ZIP. The manifest identified
the new receipt archive by its own SHA-256.
[Four build inventories and digests](rust/rw02-combined-sbom.md)
· [Development notice reconstruction](rust/rw02-combined-notices.md).

At `8091469` retained Mailbox met all eleven WPF limits on ARM64 for a
fourth native run. Windows x64 met eight. Reopening during a scan took
119.95 ms at p95 against 21.987 ms. In two dispatch traces x64 drew twice
inside each of 439 confirmed hidden intervals. ARM64 drew zero times in
all 402 intervals. The application and eframe change at `88fb4ba` keeps
processing input while the root HWND is hidden and requests a frame on show.
The two platform archives reproduce every original dispatch result. The
new behavior and the same-host response budgets still need a native run.
[Measured response and source change](rust/rw02-windows-window.md#presentations-while-the-root-hwnd-was-hidden).

The launcher trial timed out before its first visible window on both
Windows targets. The x64 cleanup error obscured the original timeout in
the JSON report. The new fixture records the initial window and cleanup
separately and also exercises an ordinary first launch on the disposable
input desktop. Native ordinary activation remains open. Both Windows hosts
passed the Japanese IME with profile cleanup a third time and passed all
sixteen realtime transport cases. Each still had one 96-DPI console output.
[Complete native archives](rust/rw02-native-gui.md#native-follow-up-at-8091469)
· [Launcher procedure](rust/rw02-instance.md#ordinary-second-launch-of-the-windows-gui).

The Rust study at `b7190ea` updated one known physical row on each of six
finalized copies from three genuine legacy writers. Independent review
reproduced all twelve before/after files and confirmed all 36 shipping C#
readbacks. It found a stale-value reporting error, permissive direct scratch
file modes, and a C# readback that ignored a live WAL. The correction at
`5d4ce2d` passed all thirteen Fedora checks, including a committed WAL and
direct output with umask 000. Independent re-review closed all three fixture
findings. Twelve new directories and 24 files had the required permissions,
both readers refused a separate live WAL, and all 144 lookup/list observations
matched raw SQL.
[Known-row update and independent findings](rust/rw02-legacy.md#updating-a-known-row-on-finalized-copies).
At `3b4854d` both Windows architectures passed all thirteen notification
scenarios. Their nonrecursive watch reported the direct child directory's
metadata and the direct file's creation and change. Both Ubuntu targets
passed all fifteen scenarios. On each Windows host the candidate guard
again excluded the other writer across two sessions of the same elevated
account. The fixture started and restored Secondary Logon. Its standard-user
probe stopped during the trust-level query before either writer ran.
Installed old/new handover and ordinary-user exclusion remain open.
[Four-platform run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45039099706),
[Window comparison](rust/rw02-windows-window.md) and [watch delivery](rust/rw02-watch-events.md).

The Windows watch fixture now exercises the ordinary 32 KiB notification
buffer with a bounded batch of 512 synthetic files. An independent review
checked request lifetimes, full replacement inventories and cleanup. Its
timeout finding was addressed by running the compiled test as the Python
parent's direct child. A local run of the pinned Cargo compiler exposed its
test-program layout under `debug/build`. The runner now validates the program
from Cargo's compiler message on every host. Eight portable controls and
Clippy on both Windows targets passed. At clean revision `21e07c4` Fedora
ran the same entry point and passed all fifteen watch scenarios. At
`7517e3b` both Windows hosts observed real notification loss, registered
a new watch and recovered all 514 files. Each passed fourteen scenarios.
All four targets also passed the new offline Cargo dependency boundary
checks. [Four native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45047460118).
[Notification loss trial](rust/rw02-watch-events.md#windows-notification-loss-and-recovery-trial).

The .NET reference, PR CI, CodeQL and dependency submission completed
successfully at the same commit. Both Windows archives at `3b4854d` reached
six recovery cases and 144 C# checks each. Inside each test VHD, Windows
reported disk-full error 112, SQLite reported code 13 and the supervisor
measured zero available bytes. The Rust worker then declined a CRLF-terminated
release command. Both VHDs detached. Revision `d708301` sends the exact LF
acknowledgement. A private Linux tmpfs reproduced the original failure and
recovered with the corrected sender. The complete Fedora trial passed all
eight cases and 208 C# assertions. At `7517e3b` Windows x64 and ARM64 each
completed all eight cases and 208 C# assertions. Both path comparison modes
recovered after zero free bytes and detached their VHD. All 465 indexed
files and 150 retained sources per Windows archive matched their hashes.
The native feasibility workflow now runs this Windows trial independently of
the desktop performance measurements and retains its entire evidence directory.
[Compatibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45039099738)
· [Desktop and storage](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45039099730).

The standard native Linux x64 entry point at clean revision `c47d9b1`
passed all ten steps, including 36 Rust tests and 5,844 comparisons to the
C# oracle. The new offline Cargo graph check verified the roles of all five
workspace crates. Eight regression cases cover actual Cargo resolution,
development-only features and target-specific renamed or build dependencies.
[Architecture check](../tools/rust-qa/workspace-boundaries/check.py).

Revision `26ed5dd` compares two non-tearing DX12 presentation modes and
records their actual timing during scans. Revision `27ade4b` records
guarded keyboard submission and refreshes both Windows text interfaces
after Delete. Revision `e575bb3` accepts the observed token flag and
Japanese language representations in the respective native fixtures.
The [strict display checks](rust/rw02-windows-display.md) at `6a88744`
require a real mixed-DPI or RDP session when that qualification is selected.
The [filesystem adapter](rust/rw02-filesystem.md) at `f538828` declines
missing file identifiers. All eighteen Linux filesystem checks and Clippy
for Linux x64 and both Windows targets passed. Both Windows targets then
passed the native NTFS and encrypted SMB tests at `a66e045`. Revision
`88fd180` also checks the current identity of the held file. An independent
review and native tests on all four hosts passed. Linux ran 19 filesystem
checks per host. Windows ran 16 per host on local storage and again over
encrypted SMB. Both NTFS hosts observed a distinct short alias. The ARM64
SMB share also provided one. Both Windows storage VHDs returned FAT legacy
file identifiers across one rename. An independent review of `16781c2`
closed five findings in the opt-in adapter fixture. A Fedora repeat passed
eight recovery cases and all 208 C# assertions, with 476 evidence hashes
verified. At `8091469` both Windows hosts completed all eight cases and then
read and renamed a 45-byte file on the private FAT volume through the Rust
adapter. The held handle and the new name returned the same bytes. The
independent GUID readback confirmed the renamed file and the mount was removed.
[FAT16 adapter result](rust/rw02-filesystem.md#ordinary-fat16-adapter-on-native-windows-2026-11-22)
· [Independent recovery review](rust/rw02-storage-faults.md#native-windows-fat16-follow-up-at-8091469-2026-11-22)
· [Four native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45067343481).

The appearance-enabled desktop at `a66e045` passed all eleven fixed
Fedora X11 budgets over three 100,000-file runs. Median startup was
194.18 ms. Scan p95 was 5.60 ms to close and 1.95 ms to reopen.
[Paired .NET and Rust measurements](rust/rw02-performance.md#system-appearance-on-fedora-x64).

At `966b861` the Linux x64 storage fixture passed four real process kills,
two SQLite page limits and two 8 MiB tmpfs exhaustion cases. An independent
reviewer replayed all eight recoveries and 208 C# assertions, rejected 16
altered snapshots in both languages and verified all 453 evidence hashes.
The two previous review findings are closed for this experiment.
Ubuntu x64 and ARM64 each repeated all eight cases and 208 C# assertions
in the native run at `a66e045`. All 453 files in each evidence inventory
matched the archive. The later Windows recovery results are recorded above.
Production migration and installed rollback remain open.
[Storage sources and evidence](rust/rw02-storage-faults.md).

At `3b4854d` both Ubuntu jobs repeated all eight recoveries. Each archive
contained 465 of 466 indexed evidence files. The omitted 78-byte Git
attributes file matched the original commit when verified separately. At
`93d424a` the source snapshot preserves its logical path and bytes under a
visible artifact name. Fedora passed all eight recoveries again, and all
469 evidence files and 150 sources survived the local ZIP round trip.

The combined dependency assessment at `f22015a` built the native
Linux x64 executable offline and relinked a changed Wayland binding. A real
Plasma panel at `26b7aac` reopened the hidden application twice. At `6f55f36`
the visible panel followed system light, dark and high-contrast settings
and recovered after a portal service restart. Both Ubuntu hosts repeated the combined offline relink, the native
Noble portal comparison and light/dark changes at `a66e045`. Ubuntu x64
repeated two actual Plasma panel clicks. Both Windows combined smoke tests
passed. The earlier scan trials rejected a stale filesystem input digest.
The four subsequent archives at `3b4854d` contain the capacity, tray
and scan-time results above. Mixed-DPI and RDP require an appropriate
Windows session.
Released distro portals on the tested Linux hosts still refuse the required
cooperative file lock. [Combined build](rust/rw02-combined-profile.md),
[Plasma](rust/rw02-plasma.md), [appearance](rust/rw02-appearance.md) and
[acceptance matrix](rust/acceptance.md).

At `1efe254` the private Noble x64 trial distinguished a host without
file-lock support from an ordinary busy file on the same retained grant.
The packaged and pristine services reported `UnsupportedFileLock` on three
attempts each. With the existing backport, the reader acquired the file,
reported `FileBusy` while an independent writer held its lease, and acquired
the same file again after release. An independent reviewer verified the
reader and descriptor identities, the source hashes and all three native
service receipts. [Native portal evidence](rust/rw02-portal-noble.md).

The [current native desktop assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45039099730)
uses `c5606ec` for the scan workload,
`c19a88e` for tray input ownership, `048cc27` for the disposable writer
service and `0ed4dc4` for the locked Windows WAL-index capture. The tray
review closed all three findings. The separate VHD review closed its
parameter-layout finding at `2a49051`. At `daf7d85` Fedora repeated all
eight storage cases, including six portable cases before the volume
trials. The 14 workflow security checks passed. Cargo version-update
configuration is prepared on the rewrite branch at `54fac8b`.

At `8b64330` and `7517e3b` native Windows x64 rebuilt the published import
library byte-for-byte with MSVC. The independently reconstructed LLVM
library and the published library both ran the actual winit event loop with
the same 105 imports from eleven DLLs. All four linker responses and four
symbol maps matched their receipts. Both maps per run attributed the two
executed bindings to the selected library. [Native import evidence](rust/rw02-windows-imports.md#native-windows-x64-reconstruction).

## Windows directory identity at cd1d7d7 (2026-11-21)

Both Windows runners traced the failed subscription to `ReOpenFile`.
Opening the same volume and 128-bit file ID succeeded on both. The revised
watch adapter uses this identity and checks the second handle before
starting asynchronous reads. It passed Clippy for both MSVC targets.
The same diagnostic revision again passed all fifteen scenarios on each
Ubuntu target. Windows event delivery and cancellation await a native
run of the revised adapter. [Native receipts](rust/rw02-watch-events.md#distribution-inputs-and-integration).

## Native watch registration at 45dc03b (2026-11-21)

Ubuntu x64 and ARM64 each passed eight unit tests and fifteen real watch
scenarios, including a 16,384-event kernel overflow and renewed coverage
after a directory was replaced. Both Windows targets passed seven unit tests
and returned Windows error 5 before the first native subscription was ready.
The next run records the failing operation and checks independent handles
to the same synthetic directory. The native Windows watch remains open.
[Four verified watch archives](rust/rw02-watch-events.md#distribution-inputs-and-integration).

## Native watch hints, platform logging and Windows desktop follow-up (2026-11-21)

Three Fedora x64 runs of the reviewed watch adapter passed eight unit checks
and fifteen native scenarios each. A real inotify queue overflowed at the
unchanged 16,384-event limit. Cancelling an inventory kept the previous
baseline pending. A second identity check detected a directory replaced
during watch registration, and the renewed subscription observed its next
edit. The completed runs used the same ELF binary. Both MSVC targets passed Clippy.
The four-target native feasibility workflow now includes this adapter.
[Detailed observations and hashes](rust/rw02-watch-events.md).

The Windows x64 and ARM64 platform log steps at `72fff40` passed. Both
Ubuntu jobs failed their logging step. A native Ubuntu 24.04 userspace
reproduced systemd 255.4's missing cgroup root. It delivered all six records
after a read-only mapping of the current test process’s cgroup. The writer
had zero effective capabilities. [Windows jobs and local Ubuntu receipt](rust/rw02-platform-logs.md).

The next GUI assessment compares retained Windows handles and smaller
DX12 allocations with the existing reference budgets. Independently reported
writer trials exercise ordinary inherited authority and verified standard
users across two sessions. Native results for those changes are pending.
Both private-desktop input steps at `72fff40` passed. Replaying the earlier
desktop reports selected the original desktop on x64 and the fixture desktop
on ARM64. [Retained GUI](rust/rw02-windows-window.md),
[writer authority](rust/rw02-cross-session.md) and
[desktop selection](rust/rw02-windows-desktop.md).

Both Ubuntu jobs at `72fff40` met all eleven same-host resource limits.
The downloaded archives confirmed the same systemd failure on both native
architectures. Windows x64 passed ordinary mixed-direction editing and
replacement-window input. The independent compatibility, native feasibility
and PR CI workflows passed. [Hosted measurements](rust/rw02-native-gui.md#native-follow-up-at-72fff40).

All four archives at that revision matched the Actions SHA-256 sums and
passed their CRC checks. Both Windows hosts met six of nine measured WPF
limits. The ETW recorder's SDK compilation error prevented all scan timing
comparisons. Windows x64 NVDA read all seven cues and the password masks.
Both text interfaces still returned 18 characters after Delete. Both hosts
installed and removed Japanese Basic Typing without reaching a composition trial.
The Ubuntu Noble package and its unmodified rebuild refused read leases.
The private backport passed 42 lock operations. Three native x64 builds
reproduced the same executable hashes. [Windows receipts](rust/rw02-native-gui.md#native-follow-up-at-72fff40)
and [Noble comparison](rust/rw02-portal-noble.md).

Orca's four ordered field and role announcements, three password masks and
non-silent private audio passed on both X11 and Wayland in Ubuntu Noble and
Fedora x64. The hosted Ubuntu ARM64 speech result is pending. The Windows
display recorder now checks the actual WTS transport and window DPI on each
available monitor. Both older Windows desktops had a single 96-DPI screen.
[Linux speech evidence](rust/rw02-ubuntu-reader.md) and
[Windows display evidence](rust/rw02-windows-display.md).

## Four hosted desktop results and Windows follow-up (2026-11-21)

Both Ubuntu jobs passed every step at `8a8adaa`. Each met all 11 paired
.NET limits with three 100,000-file trials. Both also passed actual renderer
replacement, Mozc, GNOME monitor changes and installed Flatpak grant/revocation.
On Windows x64 NVDA produced the seven expected announcements. The subsequent
clipboard clear failed. Windows ARM64 produced the first label. A full-screen
WWAHost window covered the test field on its active console. The private
desktop was restored on both architectures after its initial window enumeration
failed. Each Windows host exceeded three of nine limits, for visible working
set, idle close and idle reopen. All four ZIP digests and CRCs were verified.
[Archive inventory](rust/rw02-native-gui.md#native-follow-up-at-8a8adaa) and
[stack decision and remaining work](rust/rw02-stack-decision.md).

Commit `e80c205` added a real native Windows 100,000-file worker and independent
NTFS completion checks to the paired WPF and Rust trials. The local fixture
suite passed 23 tests with one Windows-only case. The next native jobs also
exercise the revised selection/foreground observers, the ordinary mixed-text
field, the native Japanese IME and the platform log readbacks. RW-02 remains
open. [Windows performance](rust/rw02-windows-performance.md),
[Windows text](rust/rw02-windows-text.md), [input method](rust/rw02-windows-ime.md)
and [native logging](rust/rw02-platform-logs.md).

## Intel Wayland presentation and idle checks (2026-11-21)

Three independent Fedora x64 sessions recovered from loss of the Intel
render device and resumed on llvmpipe. Both real adapters offered Mailbox on
their Wayland surfaces. In each run the regular filename field retained
text and focus, accepted the next key, and drew the change. The original
worker processed a new synthetic file. Six 15-second visible or hidden
idle intervals recorded zero application buffer commits. The output was a
private Mutter virtual monitor driven by an Intel render node. [Native
observations and source hashes](rust/rw02-wayland-recovery.md).

## Native log adapter and hosted desktop results (2026-11-21)

The new Rust logging crate passed the native Fedora x64 file and journal
comparison against the shipping .NET provider. Twelve file records survived
reopening. An isolated systemd journal preserved six distinct messages and
their priorities. Its writer reported zero effective capabilities. The
Windows implementation passed Clippy checks against each pinned MSVC target.
Windows native Event Log readback and Ubuntu native journal readback remain
open. [Receipts and reproduction](rust/rw02-platform-logs.md).

At `8a8adaa`, both hosted Ubuntu architectures passed native Mozc composition,
GNOME output scaling and installed Flatpak access and revocation under X11 and
Wayland. Windows x64 passed the complete DX12 replacement-window edit,
including restored focus and changed pixels. The same-account cross-session
test failed on both Windows hosts. [Native assessment](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44941845642).

## Native desktop follow-up and Windows writer ownership (2026-11-21)

The integrated Linux x64 GUI recovered and accepted a real edit on both X11
and Wayland after an application-owned device was destroyed during painting.
The separate Vulkan fixture now waits for its submitted queue work to finish
before returning a controlled device-loss result. A repeat of the Linux .NET
reference with 20,000 synthetic files reached every measurement phase after
resolving the exact .NET 10 targeting pack from the SDK. The established
100,000-file budgets remain the acceptance reference.
[Graphics observations](rust/rw02-graphics.md) and [resource evidence](rust/rw02-performance.md).

An isolated Ubuntu 24.04 x64 userspace reproduced the installed Flatpak
launcher's missing system-bus socket. With an isolated empty bus and the five
empty device directories required by Flatpak 1.14, the installed app passed
parented folder selection, grant readback, revocation and notification on both
X11 and Wayland. The next hosted run repeats the checks on both architectures.
[Ubuntu component hashes and native results](rust/rw02-portal-dialog.md).

Five tests for the cross-session driver passed locally, including file-lock
exclusion and reacquisition in two real POSIX sessions. Two distinct native
Windows sessions still need to pass. Six portable-reader parser and cleanup
tests and the window-targeted pointer sequence passed locally. The native
desktop jobs exercise those changes on both Windows architectures.
[Cross-session checks](rust/rw02-cross-session.md) and [Windows screen reader](rust/rw02-windows-reader.md).

## Native GUI checks at the integrated revision (2026-11-21)

At `8b071ab` the four native GUI builds reproduced their reviewed package
and feature inventories. Ubuntu x64 and ARM64 passed all three filename
editing cases and eight glyph controls in the integrated UI, and both
passed X11 and Wayland lifecycle, accessibility and host folder chooser
checks. All four compatibility jobs, all four Rust feasibility jobs and
all eight PR checks passed. The separate desktop assessment still has
failures. The Ubuntu jobs stopped before the paired performance measurements
and installed Flatpak selection. Windows x64 received the device-loss
callback and created a replacement WARP device, then exposed two HWNDs
during teardown. ARM64 still refused foreground input. NVDA initialized
with OneCore on both hosts but did not reach the application's speech checks.
The new Windows fixtures measure desktop availability and same-host WPF
budgets. Their native results are pending.
[Assessment run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44835826452),
[Windows desktop fixture](rust/rw02-windows-desktop.md)
and [resource measurements](rust/rw02-windows-performance.md).

## Four-host IPC, native ARM64 relink and desktop checks (2026-11-21)

All four native hosts passed six old/new activation and profile-lock
observations at `5895c0b`. The ARM64 Microsoft toolchain reproduced the
published Windows import library byte-for-byte. Three independently linked
test images agreed with 64 processor feature results, and the rebuilt
transport passed all 15 loopback cases. The four compatibility jobs, four
Rust feasibility jobs and eight pull-request checks passed. Desktop assessment
still had failures. Windows ARM64 could not obtain foreground input, both
Windows font observers stopped at a Windows-1252 console write, and Ubuntu
did not supply the requested Anthy package.
[Old/new results](rust/rw02-instance.md#native-results-on-all-four-targets),
[ARM64 source reconstruction](rust/rw02-windows-imports.md),
[desktop run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44831851264)
and [pull-request checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44831858586).

## Integrated native GUI text and rendering (2026-11-21)

The same Linux x64 GUI executable, SHA-256
`80898c73bf97c9d6622ef837cd5361810b041e5d007a1fe742d32ad7921c1002`,
passed mixed-direction selection and editing in the ordinary filename field,
eight rendered glyph controls, and restoration of input after a controlled
graphics loss. On GNOME Wayland it also committed Japanese text without a
presentation override. The source review covers the exact features and inputs
of all 235 packages on each Linux target and 135 on each Windows
target. Native execution of this revision on the three other targets is
pending. [Text and source receipts](rust/rw02-gui-dependencies.md) and
[graphics observations](rust/rw02-graphics.md).

## Older portal hosts and signed Flatpak test runtimes (2026-11-21)

On Fedora x64, seven control runs covered both GTK chooser backends, the
registered and unregistered host paths, real installed Flatpak grants and
revocation, and GNOME notification and autostart. All 54 indexed files matched.
The signed public freedesktop 26.08 metadata supplied the pinned runtime
commits for both Linux architectures. The hosted jobs now test host selection
separately from attributed Flatpak actions. Ubuntu 24.04 lacks `ibus-anthy`.
Its failed package setup at `5895c0b` led to separate provisioning for GNOME
and its available Mozc engine. Its independent IPC tests passed on both native
Ubuntu hosts. [Portal evidence](rust/rw02-portal-dialog.md) and
[hosted runs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44831851264).

## Windows screen reader fixture (2026-11-20)

The new disposable Windows scenario pairs UI Automation with NVDA 2026.3.1
speech records. Three local regression tests passed for ordered labels,
protected utterances and partial log writes. The native x64 and ARM64 runs
must still demonstrate actual reader output.
[Inputs, isolated profile and evidence requirements](rust/rw02-windows-reader.md).

## GNOME Wayland composition and mixed monitor scaling (2026-11-20)

Fedora x64 completed real IBus Anthy composition in the Rust filename field
with Mesa Mailbox. A single window moved between monitors and produced the
expected 100%, 200%, 125% and 100% buffers. The default presentation case
lost the composition after preedit. All four GNOME indexes and both existing
Orca regression receipts matched the retained files. The Ubuntu jobs now
exercise the combined scenario on both native architectures.
[Wayland observations and open compositor limits](rust/rw02-wayland-input.md).

## Native Linux graphics loss and recovery (2026-11-20)

Fourteen X11/Wayland cases on Fedora x64 exercised initial adapter failure,
device destruction, a software-driver `VK_ERROR_DEVICE_LOST`, repeat failure
and an unrelated application panic. The isolated recovery variant retained the
worker, draft and focus across an Intel-to-llvmpipe switch. New input produced
observable frames. All 71 indexed artifacts matched their hashes. Integration
in the shared build and Windows DX12 recovery remain open.
[Adapters, controls and native evidence](rust/rw02-graphics.md).

## Bidirectional filename editing (2026-11-20)

The released egui 0.37 selected the wrong logical character in mixed Arabic
filenames. With the upstream caret correction, Linux x64 passed the same four
native text cases, including Japanese glyphs, mixed digits, pointer deletion
and left/right movement. The selected candidate adds one runtime dependency,
`unicode-bidi` 0.3.18. Its Unicode table was reconstructed from upstream data.
The four-host workflow now runs the corrected fixture. Integration in the
shared GUI and repeat measurements remain open. [Native comparison, original
fonts and exact source review](rust/rw02-font-coverage.md).

## Hosted Windows input and Ubuntu portal results (2026-11-20)

At `2e7ed89`, Windows x64 passed the entire keyboard, password and Unicode
clipboard scenario. On ARM64, UI Automation returned the expected names and
protection, while the observer could not acquire the foreground. It sent no
keys. Native ARM64 reconstructed the same LLVM import archive twice, then
stopped before MSVC setup. Both Ubuntu architectures passed the tray and
real FUSE tests and encountered a missing host Registry in the separate chooser
case. All four standard Rust jobs and eight general PR jobs passed. The desktop
workflow recorded one passing and three failing jobs. The follow-up initializes
the ARM64 build shell per step and retries foreground only on the owned window.
[Desktop results](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44828363871),
[standard Rust checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44828363958)
and [PR checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44828375760).

## Native old/new activation and file guard (2026-11-20)

Two Fedora x64 runs passed six process-level observations. The shipping .NET
coordinator and Rust fixture activated each other, a second Rust writer was
refused, and orderly and abrupt exit both released the native file lock. The
shipping program could still start while the Rust file guard was held. The
four-host assessment now includes the same fixture. Windows cross-session
handover remains open. [Source and run receipt](rust/rw02-instance.md).

## Installed Flatpak dialogs, notifications and autostart (2026-11-20)

Five Fedora x64 runs exercised the real GTK portal and a temporary installed
Flatpak. X11 and Wayland both verified the parent window, cancellation and
selection. A fresh process lost access to the selected grant after revocation.
GNOME Shell displayed and withdrew the notification. Its Background portal
created and removed the app's autostart file and respected explicit denial.
All 25 indexed evidence files matched their hashes. The next native Ubuntu
runs cover the registered host application's folder picker on both architectures.
[Reproduction, images and source evidence](rust/rw02-portal-dialog.md).

## Four native YAML runs and Windows input (2026-11-20)

At `11e4e6f` all four native YAML runs passed with identical filtered sources
and independently checked evidence. Both Windows hosts passed WScript
readback of the private and known Startup shortcuts. Both observed German
UI Automation names and password protection. The x64 input test encountered
a sharing violation while reading a live log. The ARM64 observer could not
foreground the owned window, so it sent no keys. The follow-up reads the active
log with read/write sharing and checks the input desktop as well as the HWND
and PID. [YAML evidence](rust/rw02-yaml.md) and [Windows input and Shell results](rust/rw02-native-gui.md#reproduction).

## Native Ubuntu tray results and clean reference build (2026-11-20)

At `11e4e6f` both Ubuntu architectures passed the eight-step tray-owner
test and the full 183/116-assertion YAML comparison. All 204 files in each
YAML evidence index matched their hashes. The Documents oracle failed before
launch because bubblewrap could not create a mount point under read-only
Core sources on a clean checkout. Binding only tracked source files fixed
the build locally and preserved both reference DLL digests. Semantic FUSE
results for Ubuntu still require the rerun.
[CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44825008977)
and [Linux service evidence](rust/rw02-linux-services.md).

## Windows ARM64 import reconstruction (2026-11-20)

All 20,551 symbols in Microsoft's original ARM64 import library matched the
three WinMD sources and 371 C baselines. Two LLVM rebuilds produced identical
libraries. The actual Rust binding used by ring produced the same ARM64 PE
bytes with the original and reconstructed library. The offline source replay
checked all 152 registry archive pins in the transport graph. Its next
Windows ARM64 assessment runs the native observer, MSVC generator and all
15 loopback cases with the reconstructed library.
[Reconstruction receipts and source archive](rust/rw02-windows-imports.md).

## X11 composition and native Orca output (2026-11-20)

At the GUI source in `6c953e3`, the private Fedora X11 test received
a nonempty preedit and committed `あ` from IBus Anthy. Independent AT-SPI
read the committed text. Both X11 and Wayland runs passed the keyboard and
language scenarios with Orca speaking the expected labels and protected
input. Both produced real eSpeak samples on a private ALSA file device.
Wayland composition, broader font coverage and accessibility on the other
native targets remain open. [Desktop input evidence](rust/rw02-native-gui.md#native-composition-and-screen-reader-output).

## Native X11 resource comparison (2026-11-20)

Under three 100,000-file scans, the Rust GUI and synthetic inventory worker
met all 11 precommitted reference bounds on Fedora x64/X11. Median startup
was 176.99 ms. Visible and hidden RSS were 125.617 MiB. The median of the
three close p95s was 10.51 ms, with one individual p95 at 15.76 ms against
a 15.61 ms bound. Reopen was 1.44 ms. Native presentation and XDamage
counters both stayed at zero during idle and rose after reopen. The hidden
worker found a newly created file after 4.82 seconds and drained at Quit.
The exact executable passed all four lifecycle cases and keyboard checks on
X11 and Wayland. The other native environments and graphics recovery remain
open. [Paired runs, rule and artifact hashes](rust/rw02-performance.md#paired-x11-measurements).

## Real portal grants, SMB and desktop input (2026-11-20)

Three Fedora grant runs added an in-grant symlink to a readable control. The
adapter's own policy refused both existing symlinks. Independent review closed
the earlier ambiguous refusal and verified the private daemon builds, source
bindings and YAML archive. The [service evidence index](../tools/rust-qa/linux-services/evidence.sha256)
binds the strengthened runs on the stock, pristine and patched daemons.

The native Ubuntu assessment now includes the same tray ownership and FUSE
grant tests, with a separate read-only offline .NET reference build. The
Fedora reference build completed with zero compiler warnings or errors.
Hosted observations for these two new steps remain pending.

On Windows x64, both independent shortcut readbacks passed. The shell accepted
the icon, reported the notification shown, and accepted re-registration.
The native Windows ARM64 shortcut readbacks and cleanup passed, while the
independent PowerShell readers timed out and Explorer refused the icon.
The next candidate run tests the scripting hosts for each capability before
launching the native probe. Both Windows targets passed the updated cross-target
Clippy check, and five host-selection and cleanup regressions passed locally.
[Windows Shell evidence](rust/rw02-windows-services.md#native-observations-on-both-windows-architectures).

On Fedora x64 both the shipping .NET reader and Rust encountered `ENOSYS`
when requesting their shared upload lock through a real Documents grant.
Both acquired it on a private build of 1.22.1 with the upstream flock fix.
Cross-view cooperating writers received `EAGAIN` while the reader held its
lock and could write after release. The independent tests also verified
write refusal, publication, cancellation and revocation through the portal.
The native tray service recovered from watcher replacement and ignored a
late acknowledgement from the prior owner. [Linux service and portal evidence](rust/rw02-linux-services.md).

Both native Windows targets passed 13 filesystem tests over encrypted SMB
3.1.1 at `4961746`. Both Ubuntu architectures passed four native GUI lifecycle
cases and the complete AT-SPI keyboard, language, protected-field and
clipboard scenario under X11 and Wayland. [Filesystem evidence](rust/rw02-filesystem.md#four-native-hosts)
and [native desktop evidence](rust/rw02-native-gui.md).

## Cross-platform source archive identity (2026-11-20)

At `4961746` the Ubuntu YAML jobs correctly refused the compressed bundle
digest from Fedora. Both archives contained the same 19,486,720-byte tar as
the local reference. The source inventory now binds this canonical tar to
`f4caf0051b7bfd73f366bf3918721ddc6f0ebd35dd526fed1ddbd1335a8cab05`.
All package checksums, filtered files, licenses and target features matched
the previous inventory. The new local run passed all 13 steps and verified
all 204 indexed evidence files. Four native reruns are required for YAML.
[Source evidence](rust/rw02-yaml.md#reviewed-inputs-and-corresponding-sources).

## Native Linux lifecycle and SMB fixture follow-up (2026-11-20)

Both Ubuntu targets passed all four native GUI lifecycle cases on X11 and
Wayland at `06298d9`. The input observer then timed out on an empty AT-SPI
desktop. The revised fixture uses an in-memory settings backend on its
private bus and checks the application's accessibility tree by process ID.
Local X11 and Wayland both passed the full input case with the change.
[Native assessment](rust/rw02-native-gui.md).

On both Windows targets the temporary SMB share passed the ACL, encryption
configuration and UNC marker checks. The connection query then supplied a
parameter that the runner's cmdlet does not support. Filtering the returned
connections by the fixture's exact share name preserves the negotiated
dialect and encryption checks. Native Rust operations over SMB still need
the follow-up run. [SMB job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44818255768)
and [cmdlet reference](https://learn.microsoft.com/en-us/powershell/module/smbshare/get-smbconnection).

## YAML round-trip and filtered build inputs (2026-11-20)

The [YAML feasibility fixture](rust/rw02-yaml.md) passed 183 Rust differential
checks across 38 synthetic cases and 116 assertions reading the Rust-written
files through the production .NET reader on Linux x64. Cases include repeated
keys, aliases, explicit nulls, absent fields, unknown keys and integer
spellings. The offline release build used a fresh Cargo home and a filtered
source bundle with SHA-256
`b453c3cb5bc96839ae7766d40beae9b7dc97bea3ec1860150babb5b981d15714`.
The bundle retained 1,571 source files and 68 original notices. The source
filter, Rust parser budgets, formatter and Clippy passed. All 203 indexed
evidence files matched their hashes. Only the fresh run output is included in
the hosted artifact. Results for the remaining native hosts and migration
verification are pending.

## Windows desktop lifecycle and native service probes (2026-11-20)

Windows x64 and ARM64 each passed all four native DX12 lifecycle cases at
`167a03d`. A separate Windows observer confirmed zero show events on a
never-activated background start. The four downloaded assessment archives
matched the Actions digests and the nested SQLite and network evidence
hashes. All four hosts backed up both live WALs, passed 40 C# readback
assertions, and completed 15 isolated TLS/polling/WebSocket cases.
[Per-host results and archive digests](rust/rw02-native-gui.md#four-native-assessment-archives).

The [Windows services fixture](rust/rw02-windows-services.md) adds real Shell
icon/notification requests, a private-desktop fallback and per-user COM
shortcuts with independent WScript and UI Automation observations. Both
target ABIs passed cross-Clippy and the three recovery cases passed locally.
Native service results come from its dedicated Windows job steps.

## First hosted desktop and storage assessment (2026-11-20)

At `167a03d` the SQLite and network steps passed on Windows and Linux x64 and
ARM64. The GUI on the two Ubuntu runners reached Clippy and then Bubblewrap
was denied the operation to set up the private loopback interface. The GUI
executable did not run there. The job now probes the distribution launcher
and, on restricted disposable Ubuntu hosts, provisions an owner-controlled
copy of the launcher with Ubuntu's per-executable user-namespace permission.
It verifies the caller UID, runs the existing isolated fixture, and removes
the temporary profile and executable at job end. The rerun is the evidence
for this provisioning change. [Assessment run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44816389612)
and [Ubuntu user-namespace policy](https://discourse.ubuntu.com/t/ubuntu-24-04-lts-noble-numbat-release-notes/39890/1).

The [general PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44815614962)
passed all eight jobs at `7ba7056`. Its hidden=false smoke check exercised the
retry against the exact uploaded ID. All eight passed again at `167a03d`,
alongside all four [compatibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44816389013)
and [filesystem/codec](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44816389480) jobs.

## Native GUI, storage and transport assessments (2026-11-20)

The development fixtures now exercise three RW-02 paths on a native Linux x64
host. The [GUI](rust/rw02-native-gui.md) with its lazy window lifecycle opened,
closed and reopened on X11 and Wayland. The Linux release build using the
reviewed 232 external packages for that target and two Noto fonts has SHA-256
`06abf418bfefa3a0b21011663e2ba9d234767c6ebc21d87c84f27f52c1bbd4d9`.
The [storage assessment](rust/rw02-storage-inputs.md) verified 31 original source
archives and exercised two live 24,752-byte WALs. The shipping C# readers made
40 successful assertions across the originals and backups. The same WAL
initializer refused future schema 99 before changing either synthetic database.
The [transport](rust/rw02-realtime-transport.md) completed 15 controlled sessions
including scoped TLS, redirects, authentication, limits and inventory recovery.

The next hosted assessment exercises those probes natively with separate
observations on Windows/Linux x64/ARM64. RW-02 also needs the remaining
native desktop services, portal/filesystem coverage, YAML handling and
performance evidence before stack selection.

## First four native Rust feasibility results (2026-11-20)

All four archives from [the clean `4dcccb7` run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44811901356)
matched their published ZIP digests. Each Windows host passed 27 Rust tests,
including distinct NTFS short-name denial. Each Linux host passed 30 tests.
All four passed five window-policy traces and 5,844 C#/Rust scalar comparisons.
Their .NET 10.0.15 reference casing maps are byte-identical. The Fedora map
differs at 55 scalars. [Per-host counts and hashes](rust/rw02-filesystem.md#four-native-hosts).

RW-02 continues with native window, storage, transport and desktop-service
probes. Linux x64 observed the eframe startup flash independently on X11.
Delaying window creation until activation passed hidden start, close, reopen,
missing-tray startup and orderly quit on both X11 and Wayland. Broader native
integration, accessibility, graphics fallback and the Rust resource comparison
remain open.

The general PR CI twice failed to download newly finalized synthetic Pages
artifacts at `4dcccb7`. The logs show the upload IDs and an index response
within one second that omitted them. The API subsequently returned those IDs
and their digests. Retrying an entire job generated new IDs and reproduced
the failure. The nonpublishing smoke check now retries the same ID once after
30 seconds and still requires the tar contents to verify. Its next hosted
run must confirm the result. [Affected PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44811912153).

## RW-02 filesystem review and hosted follow-up (2026-11-20)

The independent [filesystem re-review](rust/rw02-filesystem.md#independent-review-of-the-feasibility-boundary)
closed the staging-acknowledgement and short-name coverage findings in source.
The corrected implementation passed 16 Linux filesystem tests on tmpfs and
Btrfs, including a real rename followed by an injected lost acknowledgement.
The native Windows workflow now requires a distinct working alias and the
protected API's denial. The first follow-up Windows run installed the pinned
compiler and reached Clippy, which requested typed two-byte UTF-16 chunks.
The implementation now uses that form. [Windows follow-up](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44810590778).

Both Linux artifacts of the original hosted feasibility run matched their
published ZIP digests and recorded clean `2ff9880` sources. Their uppercase
maps are byte-identical. Direct comparison to Fedora found 55 differing scalar
mappings. U+019B stays U+019B on the hosted references and maps to U+A7DC on
the local reference. The existing stored key is authoritative during migration.

## First hosted Rust results (2026-11-20)

At `2ff988095045739b6eeb0735750f5ec9aa9baca6` both Linux hosts passed all 27
Rust tests, five window-policy traces and 5,844 scalar comparisons. The two
Ubuntu references each produced 1,449 non-identity Unicode scalar mappings.
The Fedora reference produced 1,504. Each probe used its native reference map.
Migration must preserve stored keys and qualify conversion across legacy
environments before choosing a production normalizer.
[Native jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44808944620).

The first Windows runs stopped during toolchain installation. Native Python's
CRLF output appended a carriage return to the checksum field read by Bash.
The installer now emits a binary ASCII record, exercised with simulated
Windows newlines. Subsequent Windows jobs must supply the native results.
Independent source review requested explicit reconciliation after an
unacknowledged rename and observable coverage of distinct NTFS short names.

## RW-02 first Rust native probes (2026-11-20)

The four native Rust distributions are pinned to 1.100.0, compiler
`0ef1bc386059596dada8fb65b50425aab2ea637a`. The verified Linux x64 distribution
ran the workspace locally. Rustfmt, Clippy with warnings denied, 27 tests,
release probe builds, five C# window trace comparisons and 5,844 native scalar
comparisons passed. The workspace lock contains four unpublished first-party
crates. The accepted .NET resource reference is checkpoint `4245831`.

The [filesystem tests](rust/rw02-filesystem.md) ran on tmpfs and Btrfs. The
[legacy scalar probe](rust/rw02-legacy.md) tested both SQLite casing modes and
1,335 reference timestamps. The [realtime assessment](rust/rw02-realtime.md)
identified transport settings that rule out unmodified rust_socketio 0.6.0.
The [GUI review](rust/rw02-gui-dependencies.md) identifies exact source and
notice inputs. Native desktop, network-session, database/YAML and manual
accessibility evidence remain open. The new four-host workflow records Rust
results and regenerated oracle comparisons at the source SHA. Verify its
first run, review the filesystem boundary independently and continue the GUI
and transport assessments.

## RW-02 Linux performance reference measured (2026-11-20)

The Linux x64 .NET reference completed three isolated 100,000-file scans with
35 close and 37 activation responses during traversal. Median startup was
906.63 ms and median hidden RSS was 233.262 MiB. The instrumented compositor
observed zero render passes in the 15-second idle windows and observed a render
after each reopening. The [measurement and budgets](rust/rw02-performance.md)
give the exact build, workload, driver, environment and raw evidence digest.
The Rust comparison on this host and the other native desktop environments
are pending.

At `27f5b02848a51bcdb63b4cf930bc5154c74bbd82`, all four native reference
jobs passed the checked-in golden comparison and all eight PR CI jobs passed.
[Golden rerun](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44803987836)
and [PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44803996983).

## RW-01 accepted and RW-02 started (2026-11-20)

The user resumed `M-RUST-IMPLEMENTATION-20261114` in its original Goal run.
The active chat, branch and open [draft PR #46](https://github.com/VoltKraft/immich-folder-watch/pull/46)
were verified at source `3ca5b0a89d266e61e219239f84d896dc71528ba0`.

The [native reference run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43634286661)
passed on all four targets. Both Windows architectures produced identical golden
files, as did both Linux architectures. The four downloaded archives matched
GitHub's digests. The [native evidence](rust/rw01-native-reference.md) records
the platform path/encoding differences and the nine Linux-specific tests skipped
on Windows. All nine passed on both Linux architectures. The existing
[PR CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43634333824)
also passed. Every PAR row and security rule has a reference or an explicit
stronger candidate requirement in the [parity mapping](rust/rw01-parity.md).

RW-02 is active. Its first work covers the GUI feature and font audit, the
native filesystem and legacy codecs, and an isolated .NET desktop resource
baseline for side-by-side measurement. The [acceptance record](rust/acceptance.md)
tracks the remaining native gates.

## RW-01 local compatibility baseline verified (2026-11-14)

- Goal remains active under `M-RUST-IMPLEMENTATION-20261114`; selection checkpoint
  `8d517342b0ebc9d0a6379be67ac32272269abded`. RW-01 remains in progress until native
  platform outputs are collected/reviewed. RW-02 dependency research is independent
  preparation; no later gate is declared passed.
- Added the [storage oracle](rust/rw01-storage-contract.md): 29 generated Linux
  files and 215 assertions, with hashes of 10 C#/oracle sources and 28 payloads.
  Added [63 behavior cases](rust/rw01-behavior-contract.md) and five real-view
  [window lifecycle traces](rust/rw01-parity.md). All inputs are synthetic; production
  application code, configuration, state and package dependencies are unchanged.
- Local native Linux x64 checks with SDK 10.0.401/runtime 10.0.12: existing portable
  suite 503/503; existing Linux headless/protocol suite 60/60; new behavior corpus
  63/63; new lifecycle corpus 5/5. Storage export and independent verification pass;
  an intentional ARM64 assertion on x64 fails before fixture generation. Reduced
  Avalonia provenance verification passes. Existing obsolete D-Bus/Bitmap API
  warnings remain; oracle restore reported NU1900 when advisory retrieval was
  unavailable. No skipped application tests in these four executed suites.
- Raw TRX/log evidence is in ignored `artifacts/rust/baseline-results/`,
  `artifacts/rust/behavior/results/` and `artifacts/rust/`. Commands and fixture
  limits are in [development](development.md#rust-rewrite-reference-corpus).
- Independent read-only review checked oracle/test isolation, native architecture
  assertion, source/payload hashes and candidate workflow. No open blocking finding.
  Renamed a success-only journal observation so it does not claim failure atomicity.
  [Security mapping](rust/rw01-security-contract.md) explicitly retains legacy
  future-schema WAL mutation, Windows cross-session writer and config durability,
  IPC deadline and parser-bound gaps as stronger Rust acceptance requirements.
- Prepared `Rust compatibility reference` workflow: four native OS/architecture
  lanes, read-only permissions, exact action/SDK pins, source-SHA artifact names,
  branch/job restriction to `rewrite/rust`, no signing/publication path. New and
  existing workflow security checks: seven passed; four PowerShell-only cases
  skipped locally and retained for Windows CI. Workflow preparation is not execution.
- Next action: commit/push this reference checkpoint, create the authorized single
  draft PR, collect native C# reference evidence including Windows golden output,
  review platform differences, and close RW-01 only after its evidence is sufficient.

## Rust implementation Goal selected (2026-11-14)

- Active milestone: `M-RUST-IMPLEMENTATION-20261114`; fixed RI-AC01 through RI-AC10
  in the [brief](project.md#m-rust-implementation-20261114), RW-01 through RW-07 as
  one assignment. The user's full implementation request supersedes the historical
  analysis-only scope. RW-08/publication remains excluded.
- Actual Goal control returned `active`; run/chat reference
  `01a1db8f-b8ef-7903-8dfc-932f9b39c743`, created 2026-11-14. No token budget was
  requested. This record does not activate or transfer a goal in another chat.
- Verified before changes: `rewrite/rust`, clean tree, HEAD
  `009246552cb4c0091196bab9a58cd64d44e5b629`. Local and live GitHub `main` remain
  `19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc`; no existing rewrite PR was found.
- Persisted goal boundaries and [acceptance matrix](rust/acceptance.md). RW-01
  synthetic storage/config oracle, behavior fixtures and independent security/
  workflow-trigger audit are assigned with disjoint ownership. No Rust capability
  or native acceptance is claimed at selection.
- Environment: .NET/Rust tools are absent from PATH; `/home/jan/.dotnet` supplies
  only SDK 10.0.203, which correctly refuses the pinned 10.0.401 project. Verified
  `artifacts/flatpak-local-2.11.2/sdk/dotnet --info`: SDK 10.0.401, runtime 10.0.12,
  Linux x64. Baseline tests use this existing SDK and isolated outputs; `global.json`
  is unchanged. The sandbox refused MSBuild's local IPC sockets; an authorized
  execution outside that restriction is running, without application/profile startup.
- Independent static workflow audit: existing `rewrite/rust` pushes trigger no
  shipping CI; PR CI is read-only. Release requires successful same-repository
  push CI on `main` (or explicit dispatch on `main`); downstream publication has
  separate release/manual triggers. No publication workflow is dispatched.
  Local workflow-security suite: six passed, four PowerShell-only cases skipped.
- Next action: finish and run RW-01 fixtures against the C# reference, map every
  parity/security rule, independently review the evidence and then begin RW-02.
  Audit publication triggers before the first authorized branch push/draft PR.
- Template cleanup was already completed on 2026-10-16; no reinitialization.

## Rust rewrite branch established (2026-11-14)

- User selected a dedicated branch for the existing rewrite changes and all
  subsequent rewrite work. Created and checked out `rewrite/rust`, preserving
  planning commit `c123ce9d253d72c928ac83892984a30f2748a576` unchanged.
- Moved local `main` back to its preceding commit
  `19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc` with an expected-old-value ref update,
  after securing the planning commit on the new branch. No working files were
  reset and no commit was lost. Local `main` equals the existing `origin/main`
  tracking ref; no fetch or remote update occurred.
- Recorded the branch in AGENTS.md and the brief. Branch/ref checks confirm that
  the seven-file planning change is on `rewrite/rust` and absent from `main`.
  This follow-up changes only branch guidance/status; runtime files, the detailed
  rewrite plan and desktop standard are unchanged. No application tests are
  required for branch organization and documentation.
- Next action: continue review and subsequently selected implementation work on
  `rewrite/rust`. RW-01 through RW-08 remain unstarted. No push, merge, release or
  implementation is performed by this branch migration.

## Rust rewrite analysis and standard proposal (2026-11-14)

- Selected milestone: `M-RUST-ANALYSIS-20261114` / RW-00; completed for analysis
  and planning only, `RUST-AC01` through `RUST-AC06` met. User explicitly defers
  implementation and confirms that all first-party application/GUI code must be
  Rust while native libraries and SQLite are allowed.
  No Goal was requested or started.
- Baseline inspected: clean local `main` at
  `19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc`, product 3.0.4 and SDK 10.0.401 with
  roll-forward disabled. No fetch; historical CI/catalog evidence is not renewed.
- Prepared [rewrite assessment and migration plan](rust-rewrite-plan.md) and
  [Rust Desktop Standard proposal](rust-desktop-standard.md), with current source
  evidence for egui/eframe, alternatives and native integration. Preferred egui
  selection remains conditional on actual lifecycle/accessibility/GPU/native
  tests, full dependency/license inventory and independently reviewed fonts.
- Recorded exact YAML/SQLite identity/codec contracts, startup authority revocation,
  retained-handle filesystem invariants, single-instance interoperability,
  backup/cutover/rollback rules, four-target packaging and phased acceptance.
  The Windows Event Log message-resource dependency and incomplete notification
  parity are explicitly included. No existing residual risk is marked repaired.
- Updated project/entry/README links and the Unreleased documentation entry;
  corrected the brief's stale SDK description against `global.json`. Product
  sources, build files, dependency pins, versions, release history and runtime
  user data remain unchanged. No Rust scaffold, build, test execution, installation,
  live Immich request, push or publication occurred.
- Validation: independent security/compatibility and GUI/license/reuse reviews
  completed. Incorporated cross-session Windows writer-exclusion and exact startup
  ordering gates; corrected native-toolkit language eligibility and kept locales
  product-configurable. The security reviewer verified the corrections. Local
  Markdown target/anchor checks, code-fence balance, documentation-only scope and
  `git diff --check` pass. Product tests are intentionally not run for this
  documentation-only assignment; no native spike or resolved-graph license
  certification is implied. Keep the final local checkpoint hash in the chat
  handoff; no push is selected.
- Next action: user review/selection of the proposed plan. After explicit
  implementation selection, start RW-01. RW-01 through RW-08 are proposed and
  unstarted; do not infer implementation authorization from these documents or a generic
  continuation prompt.

## Release 3.0.4 published and WinGet submitted (2026-11-13)

- Published [v3.0.4](https://github.com/VoltKraft/immich-folder-watch/releases/tag/v3.0.4)
  at 2026-11-13 21:16:48 UTC. The immutable tag points to release commit
  `4149763b7f322603a012aebad5f8a252450eb08b`, which includes the previously local
  completion record `2726821`. Four assets are present: x64/ARM64 Windows MSIs
  and x64/ARM64 Linux Flatpak bundles. No existing release or tag was replaced.
- Exact-revision [CI 43507280827](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43507280827),
  CodeQL `43507279726`, dependency submission `43507280481` and
  [Release 43508333926](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43508333926)
  pass. The installed x64 test was repeated with product version 3.0.4: safe
  refusal preserved all 439 baseline files, normal tray Quit allowed a successful
  retry, all 439 candidate payload hashes matched, and the app started with its
  bundled runtime. Synthetic user data survived and no app file operations were
  deferred. This is safe refusal plus retry, not automatic MSI shutdown.
- Independently inspected the release-build MSIs and matched their full SHA-256
  hashes to GitHub's published asset digests and WinGet entries. x64 has 439 file
  rows, ARM64 438; both contain unconditional BINDIR entries for the EXE,
  runtimeconfig, hostfxr.dll, hostpolicy.dll and coreclr.dll. Both compiled
  sequences are close 1398, guard 1399, InstallValidate 1400, InstallInitialize
  1500, RemoveExistingProducts 1501, RemoveFiles 3500. Native platform and MSI
  ProductVersion 3.0.4 match. The direct CDN transfer was slow; identical complete
  Actions artifacts were inspected after digest verification instead.
- Published MSI SHA-256 values:
  - x64: `419938C3FEC0C113BF0F33DBF1A9BD4A6748DF1E7930ACB20FEC5FC3F265A187`.
  - ARM64: `7669E1DFA319FA012E01DD7D728456716B1A1040478429B4137C7BA7FBFD11DA`.
- [WinGet workflow 43509275890](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43509275890)
  passes and created [microsoft/winget-pkgs#479776](https://github.com/microsoft/winget-pkgs/pull/479776).
  Reviewed all three manifest files: both asset URLs, hashes and distinct MSI
  ProductCodes match; no restricted Icons are authored. At this check the PR is
  open: CLA, PR, manifest, URL, domain, policy and catalog-content checks pass;
  installer scan, installation/metadata validation and completion remain pending.
  Submission is not yet WinGet catalog publication.
- Signed [Flatpak repository deployment 43509273256](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43509273256)
  passes. Flathub follow-up `43509274963` passes preparation and both native
  validation builds; updating an accepted Flathub app is skipped by the existing
  submission configuration. This is not a claim of Flathub catalog publication.
- Release publication and the requested submission/status verification are
  complete; Microsoft validation/merge remain external. Before updating Windows,
  choose Quit in the tray menu and retry any guarded update. ARM64 installation,
  automatic MSI shutdown and post-reboot behavior remain outside the executed
  validation. Final release evidence is recorded in a documentation-only
  checkpoint; released tag and package bytes remain immutable.

## Release 3.0.4 selected (2026-11-13)

- User authorizes publication of 3.0.4, pushing the final MSI validation record
  (2726821), and verification of release CI and WinGet submission.
- Refreshed origin/main: outstanding local commit is only that documentation
  checkpoint; no remote divergence or existing 3.0.4 release was found.
- Preparing a compatible packaging patch with existing dependency/runtime pins.
  Release publication and WinGet acceptance remain pending. Keep main fixed
  during the four-artifact build so its commit-pinned Flatpak guard remains valid.
- Prepared product 3.0.4 and assembly/file 3.0.4.0, dated changelog with tray Quit
  guidance, and generated AppStream metadata. Official SemVer 2.0.0 and Keep a
  Changelog 1.1.0 were checked. No dependency or runtime pin changed.
- Local checks: 12 WinGet generator tests, 18 MSI identity/sequence/refusal tests,
  version/XML consistency and diff whitespace pass. Independent release-path
  review found no blocker. No existing v3.0.4 tag, release or WinGet PR was found.

## Windows MSI correction pushed and exercised (2026-11-13)

- Scoped correction and test harness are pushed on main through
  `6c62d70cefd7b8f686f27534cde180037654ace5`.
  [CI 43491173118](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43491173118)
  passes all eight jobs on that exact revision, including Windows job
  `132112450161`, both compiled MSI architecture/identity/sequence gates and
  the installed-upgrade test. CodeQL `43491174454` and NuGet dependency
  submission `43491172697` also pass.
- Downloaded and reviewed
  [windows-upgrade-evidence](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43491173118/artifacts/14069093498)
  (seven-day retention). Public 3.0.3 ran as PID 5444 in session 2 with its
  app-local runtime loaded. Attempting the candidate upgrade returned 1603 at
  the explicit pre-removal guard; all 439 baseline files, registration and
  synthetic user data remained intact, with no pending application file operations.
- The test selected actual tray Quit command ID 3 using a checked native mouse
  click and required normal exit code 0. Retrying the same MSI returned 0,
  replaced the product registration, and matched SHA-256 for all 439 candidate
  payload files, including hostfxr.dll, hostpolicy.dll and coreclr.dll. Candidate
  PID 9880 started with a responsive WPF window and app-local runtime modules.
  User data preservation, empty deferred-file queue and final uninstall pass.
- Candidate MSI SHA-256:
  `CEC2431D2316CA9F0E82BD556CA2CC0F646B60761E9CE88D9515CA5C25783171`.
  Candidate MSI version 3.0.4 is test-only; Directory.Build.props and published
  release remain 3.0.3. No new release or WinGet submission was created.
- Evidence boundary: this proves safe refusal with a running app plus successful
  upgrade after normal tray closure. It does not prove automatic MSI shutdown,
  ARM64 installed execution, another user's desktop or post-reboot behavior.
  No reboot was requested or performed. Original incident causality remains
  unproven without its original update log. Close the tray application before
  retrying an update that reports the running-process guard.
- The requested push/Windows verification work is complete within these limits.
  Next action is a separately selected release; preserve the guard and this CI
  regression. Additional automatic-shutdown support would be separate work.
  This final evidence update is a local documentation checkpoint after the
  tested push, not another implementation revision or publication.

## Hosted tray input limitation (2026-11-13)

- `2f604e0` / CI `43489599940` again verifies the safe refusal and intact 439-file
  baseline, but posted keyboard messages do not select the verified Quit entry.
  The test fails before retrying; no successful upgrade is claimed.
- Use actual mouse input on the disposable runner, only after checking the exact
  Quit command's rectangle, popup ownership, cursor position and highlighted/
  enabled state. Require normal application exit code 0 and retain all evidence.
  This is test-driver work; the MSI protection remains unchanged. No release.

## Native tray test-driver correction (2026-11-13)

- `5efa9ee` / CI `43487846302` again passes both compiled MSI checks and the
  actual safe refusal with all 439 baseline files preserved. The native test
  helper finds the correct tray receiver and verifies popup command IDs 1/2/3.
- UI Automation does not expose the expected Quit item in this hosted popup;
  the test fails rather than claiming an upgrade. Replace that unsupported
  provider path with native menu keyboard messages, verifying that command ID 3
  is highlighted and enabled before Enter, then require actual process exit.
  No installer guard weakening, forced application termination or release.
- Five focused tests, native-helper compilation, PowerShell parsing and diff
  whitespace checks pass locally. Windows execution remains pending.

## Running baseline preservation verified (2026-11-13)

- Pushed `1af8d80`; CI `43485903150` confirms both freshly built MSI platforms
  and versions pass compiled validation. All other CI jobs pass.
- Real x64 test proves the running 3.0.3 process (session 2, app-local runtime
  modules loaded) causes the explicit guard refusal before removal. All 439
  baseline files, product registration and synthetic user data remain intact;
  no application file operations are deferred. The original incident mechanism
  remains unproven.
- The subsequent test-controlled session-message shutdown did not exit 3.0.3,
  so the overall Windows job correctly failed before retrying the upgrade.
  Replace that test helper with normal tray-menu Quit automation, then rerun.
  Do not present safe refusal as automatic upgrade completion. No release.
- Replacement test helper locates the exact PID-owned tray receiver and menu,
  verifies Quit command ID 3, then invokes that entry with Windows UI Automation
  in a bounded STA helper. Five regression cases and both PowerShell parsers
  pass; compiled native helper checks pass. Actual Windows execution is pending.

## Running-application acceptance findings (2026-11-13)

- Pushed `fe73b4c`; Windows run `43483904049` compiled both MSI candidates and
  passed the compiled sequence gate. Its actual installed upgrade started public
  3.0.3 with its app-local runtime loaded, then failed with MSI 1603 because
  `EnsureAppClosed` detected the remaining process. No product removal began.
  Evidence artifact: `windows-upgrade-evidence`, including verbose MSI logs.
- The CI failure is not a successful automatic upgrade. Preserve the guard:
  do not kill a worker or continue uninstalling loaded files. The service-hosted
  close action could not close this desktop's process; desktop isolation is a
  plausible explanation, not a proven diagnosis of the user's incident.
- Extend the installed test to distinguish automatic completion from explicit
  safe refusal. Refusal must preserve every baseline file, registration and user
  data with no deferred file operations. After owner-desktop graceful shutdown,
  retry the same candidate and require full payload/startup verification. Any
  other error remains a test failure. These execution results are pending.
- Review also identified shared WiX incremental state between architectures;
  isolate/reset intermediate outputs and validate the compiled MSI platform and
  version against requested values so a cached x64 package cannot pass as ARM64.
  No new product version or release is selected.
- Local validation: 31 focused installer/workflow tests pass, including five
  executed refusal-evidence/native-helper test cases; diff whitespace passes.
  Independent review found no blocking issue; HWND ownership is rechecked before
  each native message. Windows COM and actual installation execution remain
  pending on the next exact revision.

## Windows hosted compilation correction (2026-11-13)

- Initial Windows build `43483088598` passed application and focused installer
  tests but WiX compilation rejected the rescheduled virtual action (WIX7009).
  Added the required `override` access modifier to the authored sequence action;
  source regression now requires it. This is why source-only checks did not
  establish compiled-MSI acceptance. No failed build was released.
- Upgrade harness is pushed at `119aff3`; its subsequent run is superseded by
  this compilation correction. Recheck the next exact commit before acceptance.

## Windows upgrade execution selected (2026-11-13)

- User explicitly authorized pushing the MSI correction, checking Windows CI and
  executing a real upgrade with the application running before any new release.
- Pushed `a485e15ed889bb5f6eadbe063330dda657d2d78e` and its diagnosis history;
  initial CI `43483088598` is running. No product version or release changes.
- Preparing an isolated github-hosted Windows acceptance harness: install the
  immutable verified 3.0.3 x64 MSI, start its actual WPF process, upgrade to a
  test-only 3.0.4 MSI built from current sources, compare installed payload and
  configuration, then start the upgraded process. Collect logs and JSON evidence
  and uninstall the disposable test product. No credentials/media/server access.
- The temporary MSI version enables a real major upgrade without changing
  Directory.Build.props or publishing candidate assets to release channels.
  Actual execution and acceptance remain pending.

## Windows upgrade process-order correction prepared (2026-11-13)

- User confirms repair restored startup and selects investigation/prevention.
  Previous installed version is unknown; original upgrade log is unavailable.
  `M-WINDOWS-UPGRADE-RUNTIME-20261113` owns this local implementation scope.
- Parsed released 3.0.3 x64 MSI: InstallValidate 1400, RemoveExistingProducts
  1401, InstallInitialize 1500, RemoveFiles 3500, explicit application close
  3999, InstallFiles 4000. Closing after old-product removal exposes loaded
  runtime files to in-use/deferred-delete behavior. This ordering is verified;
  its role in this user's exact deletion sequence remains a hypothesis.
- Corrected authoring: synchronous close/end-session request with 15-second
  timeout before InstallValidate; Type19 abort if IFW_APP_RUNNING remains set.
  No early deferred termination/elevated action. Removal after InstallInitialize
  permits rollback of old-product removal. Actions live in linked Package scope.
- Verified semantics against WiX 6.0.2 CloseApps.cpp and UtilCompiler.cs: flags
  9 avoid deferred actions, detection property follows the wait, and timeout is
  stored in milliseconds. Sources:
  [CloseApps.cpp](https://github.com/wixtoolset/wix/blob/v6.0.2/src/ext/Util/ca/CloseApps.cpp),
  [compiler](https://github.com/wixtoolset/wix/blob/v6.0.2/src/ext/Util/wixext/UtilCompiler.cs),
  [rollback scheduling](https://docs.firegiant.com/wix/schema/wxs/majorupgrade/).
- Added compiled-MSI read-only COM validation of sequence, guard and close flags,
  called by build-msi before final delivery. Windows CI now builds both MSI
  architectures and runs checker tests. Existing installer payload and user-data
  handling are preserved; no version bump, new dependencies, push or release.
- Validation: 3 source-contract tests, 7 executed PowerShell checker tests
  and 10 workflow-security tests pass. CI YAML parses;
  diff whitespace check passes. PowerShell 7.7.0 was temporarily downloaded from
  the official MIT-licensed project and checked against its published SHA-256.
  Initial PowerShell setup failed on the read-only home cache; isolated XDG dirs
  resolved it. Negative tests now require an explicit validator rejection marker
  and exit code, so a host crash cannot count as a passing rejection test.
- Independent review caught a close-condition allowlist mismatch; it was fixed
  to accept the exact authored OS condition and the fixtures pass afterward.
- Windows limitation: attempted local WiX compilation reports Windows-only
  support and exits unsuccessfully. COM artifact validation and real upgrades
  with a running tray process (including post-reboot file/startup verification)
  remain unexecuted. Local tests do not establish installed-upgrade acceptance.
- Next action: publish the scoped correction with authorization, run Windows CI,
  then execute the running-app upgrade/reboot scenario before a new release.
  Retain the original upgrade log if available to prove the historical mechanism.

## Windows 3.0.3 launch failure investigation (2026-11-13)

- Follow-up user output confirms the installed EXE (200192 bytes) and runtimeconfig
  (529 bytes) exist, but hostfxr.dll, hostpolicy.dll and coreclr.dll are absent
  from `C:\Program Files\Immich Folder Watch\bin`. Direct EXE launch also fails.
  This establishes missing installed runtime files as the immediate startup
  failure, not why they went missing. The published MSI contains all three.
  Next step: repair from the verified 3.0.3 x64 MSI with forced file replacement
  and verbose logging, then recheck files and launch. Repair not yet executed.

- User reports a missing .NET Desktop Runtime dialog after updating to 3.0.3
  through UniGetUI; screenshot identifies x64 apphost 10.0.12. Installed state
  and the actual launched executable path remain unverified.
- Downloaded current public x64 MSI; SHA-256 matches release evidence
  `e2559768224568eaae67db9b19b82d8390720ffb9692cfe6248f69f08042cc6c`.
  Read MSI tables and extracted cabinet without executing Windows code.
  EXE, hostfxr.dll, hostpolicy.dll, coreclr.dll and runtimeconfig all map to BINDIR
  without component conditions. All four PE binaries are x64. Runtimeconfig
  includes NETCore and WindowsDesktop 10.0.12, confirming self-contained output.
- The published payload contains the boot files; this does not establish correct
  installation or upgrade behavior. Existing CI did not exercise an installed
  Windows upgrade/start. No specific installer defect is established yet.
- Requested installed-file presence and direct-path launch checks. The first
  user command was altered during copying and failed as PowerShell syntax;
  no installed-file evidence resulted. Next action: a literal-path file listing,
  then compare installed hashes/launch path and collect host trace if necessary.
- No application, installer, release or system configuration changes performed.

## WinGet policy correction published and verified (2026-11-11)

- Completed `M-WINGET-ICON-ROLLBACK-20261111`. Correction pushed to main at
  `80d0f0cbcb3280466ef787b81cf7baa78815c0fd`; manual `Icons` are no longer emitted
  or required. Legacy icon-bearing input cannot reintroduce them.
- [CI 43107681875](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43107681875)
  passes all eight jobs on that exact revision: Windows/Linux build and tests,
  packaging/tooling validation, both Pages artifact round trips, candidate
  preparation and both native Flatpak architectures. No rerun or workflow change
  was needed. [CodeQL 43107681491](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43107681491)
  passes all four analyses; NuGet submission `43107681388` also succeeds.
- Local evidence: 12 focused tests pass; all three corrected manifests pass the
  official 1.12.0 schemas and are byte-identical to pre-icon generator output.
- [WinGet PR #477862](https://github.com/microsoft/winget-pkgs/pull/477862) is
  confirmed CLOSED without merge. Existing published installers and version 3.0.3
  remain unchanged. No UniGetUI contribution or new release was performed.
- Final verification documentation is committed locally after the checked/pushed
  revision; no further main push is needed for the implementation. The requested
  correction is complete. UniGetUI artwork remains a separate optional follow-up.

## WinGet icon policy correction prepared; rejected PR closed (2026-11-11)

- Selected `M-WINGET-ICON-ROLLBACK-20261111` under explicit correction, PR closure,
  push and CI-verification authorization. Removed the generator's icon requirement
  and emission and the metadata object; updated the changelog/operator guidance.
  Embedded Windows branding, installer fields, versions and release assets remain
  unchanged. No UniGetUI database contribution is selected.
- All 12 focused regression tests pass, including no authored `Icons` and legacy
  icon input suppression. Generated all three manifests for 3.0.3: each passes
  its official 1.12.0 schema and is byte-identical to the pre-icon generator output
  at `169f788`. `git diff --check` passes.
- [WinGet PR #477862](https://github.com/microsoft/winget-pkgs/pull/477862) is
  confirmed CLOSED with `mergedAt: null`. The connector was denied; the existing
  authenticated CLI completed the explicitly authorized closure. Branch retained.
- Rechecked previous CI `43103171839`: attempt 2 has now completed successfully,
  resolving the queued Pages retry without source changes. Previous CodeQL/NuGet
  passed as recorded below. The current correction still needs its own pushed
  revision's CI; previous checks are not reused as that evidence.
- Remote main was refreshed at `6d05b17`; it is an ancestor of local HEAD.
  Push will preserve the prior local evidence commit `cfaccd7` and this correction.

## Generator pushed; WinGet publisher-policy blocker confirmed (2026-11-11)

- Pushed implementation `af7bb8e` and its documentation history to project main
  at `6d05b17907ad8a603fa01ffeeb7463ce7e10d70f` under explicit authorization.
- Exact-head CI [43103171839](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43103171839)
  attempt 1 completed with seven successful jobs: Windows/Linux build/tests,
  packaging lint, Flatpak preparation, both native Flatpak builds and the
  hidden=true Pages round trip. The hidden=false Pages job uploaded artifact
  `13892548202`, then failed because the immediate download did not find that ID.
  This suggests transient artifact visibility, not a proven root cause.
- Requested a targeted rerun of job `130799588814` after attempt 1 finished.
  Attempt 2 remains queued after repeated checks; no passing rerun is claimed.
  The original failure and outstanding runner scheduling prevent an all-green
  CI conclusion. No workflow changes or disabled checks were used.
- NuGet submission and all four CodeQL analyses in
  [43103172344](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43103172344)
  pass. Automatic Release follow-up `43104262729` is skipped; no release created.
- WinGet PR #477862 is OPEN but its hosted Manifest Validation fails with
  `FieldRequireVerifiedPublisher: Field usage requires verified publishers. (Icons)`.
  Verified in check `130798904294` on PR head `c50ef9e`; subsequent validation
  stages were skipped. The initial PR validation and CLA pass. The overall
  "Validation Completed" check does not mean that manifest validation passed.
- Correction to the initial diagnosis/remediation: the JSON schema accepts the
  fields, but a separate publisher-policy prerequisite prevents this package
  from using them. The generator is implemented and pushed, but its icon-bearing
  output is not currently acceptable to WinGet. Existing published 3.0.3 and its
  installers are unchanged; no upstream merge or actual client rendering.
- The [official WinGet policy](https://github.com/microsoft/winget-pkgs/blob/master/doc/manifest/schema/1.28.0/defaultLocale.md#icons---the-icons-for-the-package)
  says icons are populated during validation and must not be authored in PRs.
  Therefore absence in the source manifest alone did not prove absence in the
  served catalog; the initial diagnosis overstated this evidence. A maintainer
  [explains icon extraction](https://github.com/microsoft/winget-pkgs/issues/360963#issuecomment-4254042938)
  from Settings > Apps. No public publisher-verification onboarding was established.
- Final verification records are local only after the published `6d05b17`;
  remote main contains the requested implementation. Next CI action: inspect
  attempt 2 after runner scheduling.
- Recommended follow-up: revise/gate generator icon emission before another
  release submission and contribute to UniGetUI's separate icon database.
  No publisher claim, policy bypass, PR closure or additional external
  contribution was performed.

## WinGet generator publication selected (2026-11-11)

- Selected `M-WINGET-ICON-PUBLISH-20261111` under explicit push authorization.
- Clean working tree at implementation `af7bb8e`; refreshed remote main is
  `e0d1c40` and is an ancestor. Outgoing history includes the implementation,
  its diagnosis and the preceding v3.0.3 release-evidence record. Changes remain
  packaging/tooling/tests/documentation only; no version or workflow changes.
- WinGet PR #477862 remains open and mergeable at `c50ef9e`; upstream acceptance
  is not claimed. Push and exact-revision hosted checks are pending.

## WinGet icon correction implemented and submitted (2026-11-11)

- Completed `M-WINGET-ICON-20261111`: the generator requires and validates an
  immutable PNG URL, SHA-256, file type, resolution and theme, and emits `Icons`
  only in the default-locale manifest. Metadata and operator documentation updated;
  no dependency, application version, installer or release asset changes.
- Downloaded the public PNG pinned to `e0d1c403f261b9c906cc3853a1b7477518b64bf6`:
  512 x 512, byte-identical to the existing tracked asset, SHA-256
  `0A9877DB22201A4D3A133511DBE58AD667BE399F585D402E956474FFE28C3ED6`.
  Schema 1.12.0 requires `custom` for this resolution; theme is `default`.
- Validation: all 13 focused generator tests pass, including 17 invalid-icon
  variants and preservation of existing output on failure. All three generated
  manifests and all three submission manifests pass the official Microsoft
  1.12.0 JSON schemas with the installed YAML/JSON-schema validators. Parsed
  before/after comparison confirms only `Icons` changes; `git diff --check` passes.
- Submitted [WinGet PR #477862](https://github.com/microsoft/winget-pkgs/pull/477862)
  at `c50ef9e958f5c5654c8ef1890bb85468092a10d6`, based on upstream
  `258762d8d44056e7008a315f67b8415b6d079582`. Verified OPEN, non-draft and mergeable;
  remote diff contains exactly six additions in the existing 3.0.3 default-locale
  file. The installer and version manifests are untouched.
- The connector could write the fork but was denied upstream PR creation; the
  existing authenticated GitHub CLI successfully submitted the authorized PR.
  No upstream merge, project main push, product release or installed-app test.
- Local schema validation does not replace WinGet's hosted validation. External
  checks/acceptance and actual UniGetUI rendering remain pending. No Windows
  installer execution was necessary for this metadata-only change. Generator
  changes are locally committed; next actions are upstream acceptance/client
  refresh and separately authorized publication of the project changes.

## UniGetUI missing-icon investigation (2026-11-11)

- User reports no icon for Immich Folder Watch in UniGetUI. Read-only inspection
  confirms the published WinGet 3.0.3 default-locale manifest has no `Icons`;
  the repository manifest generator likewise emits no icon metadata.
- Windows installer source already declares its icon and `ARPPRODUCTICON`.
  UniGetUI's current native WinGet icon resolver reads catalog `Icons` URLs and
  hashes. Its current supplementary database contains no key matching `immich`
  or `voltkraft`. This explains missing catalog artwork, but the user's exact
  UniGetUI version, cache and installed Windows UI were not inspected.
- Sources: [published manifest](https://github.com/microsoft/winget-pkgs/blob/master/manifests/v/VoltKraft/ImmichFolderWatch/3.0.3/VoltKraft.ImmichFolderWatch.locale.en-US.yaml),
  [native icon resolver](https://github.com/Devolutions/UniGetUI/blob/main/src/UniGetUI.PackageEngine.Managers.WinGet/ClientHelpers/WinGetIconsHelper.cs),
  [supplementary database](https://github.com/Devolutions/UniGetUI/blob/main/WebBasedData/screenshot-database-v2.json).
- Next action: add immutable public PNG icon metadata to the WinGet generator,
  validate generated manifests, then submit a separately authorized metadata
  update upstream. Consider the UniGetUI database route for versions that do not
  use native catalog icons. No application release is inherently needed for a
  catalog metadata correction; no external write or application change occurred.
- This live check also confirms 3.0.3 now exists in the WinGet default branch,
  superseding the earlier pending-acceptance observation below.

## PR #32 merged and v3.0.3 published and verified (2026-11-11)

- Completed `M-RELEASE-303-20261111`: #32 merged as `3740ce0`; stable v3.0.3
  published from `e0d1c403f261b9c906cc3853a1b7477518b64bf6` with all main changes.
- Main and exact-release CI pass eight jobs each; final CodeQL passes all four
  analyses and NuGet succeeds. The release passes all nine jobs and publishes
  both Windows MSIs and both Linux Flatpaks. All four public hashes/sizes verify.
- Corrected a release-blocking test harness race without changing production
  code: 19 focused tests, 503 Core tests and 3,000 stress scenarios pass; all
  original assertions remain. Final hosted Windows/Linux tests also pass.
- Both released Linux bundles pass 240-assembly component audits plus exact
  reduced DLL/provenance/notices checks. Independent Windows inspection verifies
  version/architecture and no Avalonia in 415 managed assemblies per MSI.
- Signed Pages deployment and isolated signature-verified pulls confirm 3.0.3
  on both architectures with the existing key. WinGet #477698 is submitted and
  awaits external acceptance. Flathub preparation/native builds pass; submission
  remains disabled. Open CodeQL and Dependabot alert counts are zero.
- Auto-merge stays disabled. Prior v3.0.2 tag/assets are unchanged. No installed
  app or live Immich test was performed. Final evidence is saved locally after
  the immutable tag, without another main push; remote main/tag remain `e0d1c40`.
- Release scope is complete. External WinGet acceptance and optional Flathub
  onboarding are separate follow-ups. [Final evidence](release-3.0.3.md).

## PR #32 merge and v3.0.3 release selected (2026-11-11)

- Selected `M-RELEASE-303-20261111` under explicit merge/release authorization.
- Reverified #32 at `ce0b711`: OPEN/CLEAN, all 14 checks successful, no auto-merge.
  Latest release is v3.0.2; v3.0.3 is the next compatible patch release.
- Merged #32 with the expected-head guard as `3740ce0`. Local documentation
  history is preserved; only the newer brief/status summaries resolve conflicts.
  Main CI 43066118171 passes all eight jobs, CodeQL 43066119121 passes four
  analyses and NuGet succeeds. Existing-version release follow-up skips publication.
- Prepared v3.0.3 / 3.0.3.0 and regenerated AppStream. Version/history checks,
  AppStream and focused release tests pass; independent preparation review has
  no findings. First release candidate `6c60d55` passes CodeQL/NuGet, but Windows
  exposed an existing autostart test harness race outside the documented UI-thread
  contract. The test-only single-thread harness correction passes 19 focused
  tests, all 503 Core tests and 3,000 repeated ordering/cancellation scenarios.
  Independent review confirms all original assertions remain; no production
  changes. Fresh hosted checks/publication are pending.
  [Release evidence](release-3.0.3.md).

## PR #32 reduced Avalonia prepared and verified (2026-11-11)

- Completed `M-PR32-REDUCED-AVALONIA-20261111` for preparation/validation. Pushed
  only #32 through `ce0b711d33f6fa07c364445b96fb2bbc831b9354`; no merge or main push.
- Shipped-component audit confirms the existing issue in both v3.0.2 Linux
  bundles. Reduced 12.1.6.1 removes the identified implementations/resources and
  retains attribution; D-Bus 0.94.1 resolves the restore conflict.
- All eight CI jobs, four CodeQL analyses, aggregate CodeQL and NuGet submission
  succeed: 14 current PR checks green. Both downloaded native candidates pass
  exact DLL/provenance/license checks and a 240-assembly exclusion audit each.
- Linux passes 501 Core and 60 Linux tests; hosted packaging passes all 147 tooling
  tests. Windows passes with its documented platform skips. One unchanged Windows
  rerun passed after the existing short file-lock test timed out; a stalled Linux
  package-download attempt was replaced. Detailed outcomes are retained.
- Independent review verified package provenance and the extracted-cache tamper
  fix. Future Avalonia upgrades require coordinated source review/reconstruction.
- #32 is OPEN/CLEAN, auto-merge request null and repository auto-merge false.
  Remote main remains `df48398`; published v3.0.2 assets are unchanged. No new
  release, deployment, installed desktop test or live Immich connection occurred.
- PR description contains final hosted evidence. This closing record is local
  documentation only, preserving previous unpublished records. Next action:
  explicit merge authorization, followed separately by a release decision.
  [Final verification and artifact hashes](dependabot-pr32-20261111.md).

## Avalonia baseline license reassessment (2026-11-11)

- Read-only follow-up on #32 confirms the unchanged open head `51898a8`, failed
  build/restore checks and neutral aggregate CodeQL. No dependency edit, merge,
  workflow rerun or remote publication was performed.
- Correction to the earlier upgrade-only framing: the official source commit for
  installed Avalonia 12.0.3, `21e816874efa142bf9903b51fd323d1f35e56ab3`, already
  contains MS-PL headers in [Calendar.cs](https://github.com/AvaloniaUI/Avalonia/blob/21e816874efa142bf9903b51fd323d1f35e56ab3/src/Avalonia.Controls/Calendar/Calendar.cs)
  and [Fluent Calendar.xaml](https://github.com/AvaloniaUI/Avalonia/blob/21e816874efa142bf9903b51fd323d1f35e56ab3/src/Avalonia.Themes.Fluent/Controls/Calendar.xaml).
  The same headers were freshly verified at proposed 12.1.6 commit `cf8e564`.
  Source revisions come from the corresponding NuGet nuspec repository metadata.
- Staying on 12.0.3 does not resolve this source-license concern. v3.0.2 retains
  that dependency; its successful tests/publication do not establish component
  license compatibility. A complete released-binary inclusion audit was not
  performed in this follow-up, so no new definitive distribution finding is claimed.
- Options: reproducible source reduction/replacement with package and GUI audits;
  applicable permission from rights holders; or an explicitly reviewed licensing
  change with all necessary rights. Deferral alone is only temporary containment.
  Recommended next decision: a scoped baseline/component audit and reduced-build
  feasibility assessment. No remediation option is selected yet; #32 stays blocked
  and automatic merging remains disabled.

## Release v3.0.2 published and verified (2026-11-11)

- Completed `M-RELEASE-302-20261111`: v3.0.2 is published from main/release
  commit `df4839852bb84efef35a83cc429d51ce55b9ed1e`, including all new main changes.
- CI passes eight jobs; CodeQL passes all four languages; NuGet submission passes.
  Release passes all nine jobs, with both Windows MSIs and both Linux Flatpaks.
- Downloaded all four public assets and verified exact sizes/SHA-256 hashes;
  tag, versions and release notes match the selected commit/changelog.
- Signed Pages deployment passes. Isolated signature-verified OSTree pulls return
  3.0.2 for x86_64 and aarch64 using the unchanged persistent signing identity.
- WinGet #477568 is submitted and awaits external acceptance. Flathub preparation
  and both native builds pass; submission is correctly skipped while disabled.
- #32 remains open/license-blocked at 51898a8, auto-merge disabled, and open
  CodeQL/Dependabot alert counts zero. No application installation or live Immich
  connection was performed. Existing v3.0.1 is unchanged.
- Final evidence is saved locally after the immutable tag; no extra main push.
  Release scope is complete; external distributor acceptance is separate.
  [Release evidence, hashes and run links](release-3.0.2.md).

## Verification documentation published and checked (2026-11-11)

- Completed `M-DOC-PUBLISH-20261111`. Published the final report and related
  maintenance evidence as `ef6f394693353b9103ecf92c811051e69b04d35b`; the net
  change from application main `efeda2f` consists only of nine Markdown files.
- Explicit CI 43025624807 passes all eight jobs, including Windows/Linux and
  both native Flatpak architectures. CodeQL 43025461040 passes all four language
  analyses; NuGet 43025461060 succeeds. Manual dispatch was needed because the
  normal CI push path filter excludes Markdown/docs changes.
- The final record adds these verified results without changing any product or
  workflow file. This documentation-only closing update uses the same tested
  code; another full application build is not required for the record itself.
- Release follow-up 43026470636 is correctly skipped for the manually dispatched
  CI. Published v3.0.1 remains unchanged. A compatible v3.0.2 maintenance release
  is recommended for the YAML value-preservation fix and reviewed updates; no
  version change, new tag or publication is selected.
- #32 remains open/license-blocked at 51898a8, automatic merging disabled.
  [Published evidence and run links](dependabot-remaining-merges-20261111.md#documentation-publication-follow-up).

## Selected dependency PRs merged and main verified (2026-11-11)

- Completed `M-REMAINING-MERGE-20261111`: #38/#39/#40/#42/#43/#44/#45 merged
  through guarded requests after successful exact-head checks. Final main
  `efeda2ffb6ec975188d2b1454c39dd718c00e540` exactly matches the reviewed integration.
- Additive conflict resolutions preserve all reviewed changes and license data.
  Combined 501 portable tests pass; independent review confirms the exact source
  edit union, 24 license hashes and 109 version mappings. GitHub's stale conflicting
  state was resolved by a tree-identical normal merge and 14 fresh successful checks.
- Final main CI 43021602143 passes all eight jobs; CodeQL 43021602894 passes all
  four languages; NuGet 43021602079 succeeds. All 13 validation checks are green.
  Open Dependabot and code-scanning alert counts are zero after analysis.
- Release follow-up 43022515575 succeeds, detects existing v3.0.1 and skips all
  builds/publication/downstream updates. Published tag 1ab0748 and four assets
  remain unchanged; no new release or deployment occurred.
- Only #32 remains open at unchanged 51898a8, still license-blocked. Repository
  auto-merge is false. No live Immich test was performed.
- Local main incorporates remote main while preserving unpublished documentation;
  production files match exactly and only docs remain ahead. No extra main push.
- Scope complete; no further merge or release selected. [Full merge and validation
  evidence](dependabot-remaining-merges-20261111.md).

## Remaining dependency PRs prepared and verified (2026-11-11)

- Completed `M-REMAINING-PRS-20261111`: #38/#39/#40/#42/#43/#44/#45 are pushed,
  OPEN/CLEAN and pass all current checks. #38/#40 have 15 successful checks;
  the other five have 14. Every set includes Windows/Linux, both native Flatpak
  architectures, all four CodeQL analyses, aggregate CodeQL and NuGet submission.
- Exact-source license/compatibility reviews and fixes are complete. Key repairs:
  SocketIO 4 hardened adapters and independently reviewed shutdown/reconnect
  lifetime fix; complete 89-package offline notice coverage; Svg build-tool
  notices/runtime isolation; YAML notices and ambiguous-string round trips.
- #39's historical queued Dependabot app check belongs to its previous head.
  Its final changelog commit passes all current checks; no requirement was
  disabled or bypassed. The old service check is not claimed successful.
- Final live checks: zero open Dependabot/code-scanning alerts, repository
  auto-merge false and every PR auto-merge request null. #32 remains open and
  license-blocked at unchanged `51898a8`. Remote main remains `a82216d`.
- No PR merged, main pushed, release/deployment performed or live Immich server
  contacted. Root evidence/changelog is committed locally; branch-specific
  reports and updated PR bodies are remote. Prior unpublished records preserved.
- Next action: separate user merge decision for the seven prepared PRs, then
  integration/main verification. [Exact heads, runs and evidence](dependabot-remaining-prs-20261111.md).

## Remaining PR preparation selected (2026-11-11)

- Selected `M-REMAINING-PRS-20261111`: #38/#39/#40/#42/#43/#44/#45, excluding #32.
  Current remote main is `a82216d`; local unpublished evidence is preserved.
- Separate worktrees isolate Actions, SocketIO, branding, Hosting and YAML work.
  Root brief/status and final cross-cutting evidence remain primary-owned.
- Initial evidence: #42 application/Flatpak CI succeeds but CodeQL is neutral;
  #44/#45 fail native Flatpak packaging; #43 has major transport API changes.
  Exact-source license reviews and fixes are in progress. No merge is selected.

## Dependabot xUnit correction verified; separate warnings retained (2026-11-11)

- Completed scoped correction/verification `M-DEPENDABOT-IGNORE-20261111`. Replaced the interval with
  `>= 4.0.0` on isolated branch `fix/dependabot-xunit-ignore`; scope retains
  absolute version/security exclusion and changes no package versions.
- [PR #41](https://github.com/VoltKraft/immich-folder-watch/pull/41) head
  `ed1a5f624970fd1e046a0584fc363d47c5372925` contains the fix and focused docs.
  YAML semantic comparison and all 14 PR CI/CodeQL checks passed. The actual
  upstream C# parser reproduced the old failure and passed all five version
  boundary cases for the correction.
- Automatic approval review rejected the direct main push and required a PR or
  explicit publication approval. The user then explicitly authorized merging #41;
  expected-head merge succeeded as `a82216d4251e6517b71236602ab09abfdb13f3e1`.
  Main CI, CodeQL, dependency submission and config validation passed; automatic
  release follow-up correctly skipped publication. #32 stays blocked; auto-merge off.
- Independent source review confirms the C# updater parser supports the comparator
  and retains explicit ignore versions for security updates. A controlled fresh
  NuGet run `43009535605` succeeded with the new effective rule, zero requirement
  errors and xunit.v3 still 3.2.2. Created #42-#45 for review only.
- Dependabot UI retains separate duplicate-PR creation warnings and initial
  automatic version/rebase unknown errors. No successful #32 rebase is claimed.
  Next maintenance action: investigate those service/PR-handling warnings while
  retaining #32's license block. [Detailed evidence](dependabot-ignore-20261111.md).
- Final evidence is saved locally; no additional main documentation push.

## PR #34 merged; main verified, separate updater issue found (2026-11-11)

- User authorized the merge and main verification. Rechecked all 14 successful
  PR-head checks and merged exact head `1a4722c` as
  `eeba23df3a62a6cf307684b3a1a6f4d607d7118b`, without bypass or auto-merge.
- Main CI `43003920977` passed all eight jobs; CodeQL `43003920330` passed
  all four analyses; NuGet submission `43003920444` succeeded. Open code-scanning
  alerts: zero. Dependabot configuration check `130466569912` also succeeded.
- Release follow-up `43004699915` succeeded and correctly skipped publication
  because v3.0.1 exists. No new release, Pages deployment or downstream submission.
- Separate automatic NuGet updater runs failed with `illformed_requirement` for
  the existing xunit.v3 ignore range `[4.0.0,)`. Merge/verification completed;
  updater maintenance remains open. [Detailed evidence](dependabot-pr34-20261111.md).
- Local documentation conflicts preserve the newer validation/release records;
  implementation changes match remote main. No extra main push is selected.
- #32 remains open/blocked at unchanged `51898a8`; #34 is closed/merged and
  auto-merge disabled. Next maintenance action: validate/correct the xUnit ignore
  requirement and rerun NuGet updater jobs while preserving compatibility blocks.
  No configuration fix or additional remote push was performed in this assignment.

## PR #34 ready for a separate merge decision (2026-11-11)

- Completed `M-PR34-20261111`; refreshed #34 from `f22797e` onto remote main
  `2a9a96d` and pushed `1a4722c` without force-push or merging.
- Branding builds, pixel/ICO comparison and runtime-isolation verification pass;
  renewed license review found no blocker. All eight CI jobs, all four CodeQL
  analyses, aggregate CodeQL and NuGet submission succeeded: 14 successful checks.
- GitHub reports `MERGEABLE` / `CLEAN`; zero open code-scanning alerts. PR body
  contains exact-head evidence. Next action requires a separate user merge decision.
- No Dependabot configuration suite has appeared on the new head; the old queued
  checks remain historical, not successfully rerun. See [renewed evidence](dependabot-pr34-20261111.md).
- #32 remains blocked, auto-merge disabled, remote main and release v3.0.1 unchanged.
  Final evidence is saved locally; only the #34 branch and its description were
  updated remotely. No main documentation push.

## PR #37 merged and main verified (2026-11-11)

- User authorized merging #37 and verifying main. All 14 PR-head checks passed
  at `d79d3f3`; expected-head merge succeeded as
  `2a9a96d18ead49682804cdbe61e444b8c5f99703`, without bypassing checks.
- [Main CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43000078507)
  passed all eight jobs, including Windows/Linux tests, both native Flatpak
  candidates and both actual Pages upload/download modes.
  [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43000084573)
  passed all four analyses; NuGet submission succeeded. Open code-scanning
  alert count remains zero.
- [Release follow-up](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43000811523)
  succeeded in preparation and correctly skipped builds/publication because the
  v3.0.1 tag already exists. No release, Pages deployment or downstream submission
  was performed by this merge; published v3.0.1 remains unchanged.
- Final readback: #37 merged/closed; #32/#34 open/unmerged with no auto-merge
  requests, repository auto-merge disabled. Requested merge/validation completed.
- Local main includes the merge and preserves local v3.0.1/PR verification records.
  Documentation-only conflicts were reconciled without implementation changes.
  Final evidence is committed locally; no additional main documentation push.


## PR #37 ready for a separate merge decision (2026-11-11)

- `M-PR37-20261111` completed. Updated [PR #37](https://github.com/VoltKraft/immich-folder-watch/pull/37)
  from `c8989d6` to `d79d3f30376f2993a185bfc62dd55e87865f943d`, integrating main
  `1ab0748` without force-push and adding focused Pages upload/download validation.
- All eight CI jobs, all four CodeQL analyses, aggregate CodeQL and NuGet submission
  passed: 14 successful checks. Actual upload/download passed with both hidden-file
  modes; no deployment rights, environment or signing secrets were used.
- License/compatibility review and independent review found no blocker. GitHub
  reports the PR clean and mergeable. Its description contains exact-head run links.
- #37 remains open/unmerged; #32/#34 are unchanged/open, repository auto-merge off.
  Main/release v3.0.1 are unchanged. A merge requires a later user decision.
- [Detailed PR evidence](dependabot-pr37-20261111.md) records action source/license
  links, test coverage, uploaded fixture IDs and remaining deployment limitation.
  Final evidence is a local documentation checkpoint; only PR #37 was pushed.


## v3.0.1 published and verified (2026-11-11)

- `M-RELEASE-301-20261111` completed. [v3.0.1](https://github.com/VoltKraft/immich-folder-watch/releases/tag/v3.0.1)
  is the latest stable release, tagged at `1ab074841c76b2493dc3af5d972ce229e5746edb`.
  The release includes all previously merged main changes and the verified
  container-ownership fix discovered during release validation.
- R301-AC01/02: Unified versions/AppStream/changelog match; six CI jobs and all
  four CodeQL analyses passed; both Windows MSIs and both Linux Flatpaks built,
  published and independently downloaded with matching size/SHA-256.
- R301-AC03: Signed Pages repository deployed; live signature/version verification
  passed for both architectures. WinGet submission succeeded (external PR open).
  Flathub preparation/builds passed; disabled submission was correctly skipped.
- R301-AC04: #32/#34 remain open/unmerged, auto-merge disabled, no live Immich or
  personal installation changes. No further milestone is selected.
- [Detailed evidence](release-3.0.1.md) owns run links, checksums, signed refs and
  publication limits. This final documentation checkpoint follows the immutable
  release and is retained locally; published artifacts remain unchanged.


## PR #37 preparation (2026-11-11)

- User selected `M-PR37-20261111`, authorizing branch refresh, focused compatibility
  validation and successful CI/CodeQL without merging or deployment.
- Integrated remote main `1ab0748` into original PR head `c8989d6` in an isolated
  worktree. No force-push; the root checkout's local v3.0.1 evidence is preserved.
- Add an actual upload/download smoke check for the Pages action using synthetic
  files only, read-only repository permissions and no publishing job/secrets.
- #32/#34 and disabled automatic merging are outside the mutation scope.


## v3.0.1 container checkout correction (2026-11-11)

- Preparation commit `b475dda` passed all six [CI jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42922983220)
  and all four [CodeQL analyses](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42922982812).
- The first [release build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42923750608)
  failed before either Flatpak build: Git rejected the guard's `rev-parse` with
  `dubious ownership`. Checkout's temporary HOME does not carry its safe-directory
  configuration into subsequent shell steps in the privileged build container.
  This was an ownership-check failure, not a different target SHA.
- Scope the guard's Git trust exception to `GITHUB_WORKSPACE` for that single
  command. Keep strict target equality and default-branch checkout; do not add a
  global/wildcard exception. Extend the deployed-guard regression with Git's
  different-owner simulation, checking that plain Git rejects the fixture while
  the scoped guard accepts only its exact HEAD and rejects all other inputs.
- No v3.0.1 tag or assets were published by the failed run. Rerun full exact-head
  CI and release builds after this focused correction; prior versions stay intact.


## v3.0.1 release preparation (2026-11-11)

- User authorized publishing v3.0.1 from current main `bb13a33`, including all
  merged maintenance/security changes; selected `M-RELEASE-301-20261111`.
- Remote v3.0.1 release/tag are unused. Local main matches origin/main and the
  working tree was clean before preparation. Existing v3.0.0 assets are preserved.
- Unified versions are prepared as 3.0.1 / 3.0.1.0; release notes retain every
  Unreleased item and summarize the merged dependencies/actions and maintenance
  records. Release date uses the user's Europe/Berlin date, 2026-11-11.
- Publication follows successful main CI through the existing release workflow;
  verify all four assets and downstream signed Flatpak repository before handoff.
  No publication/build success is claimed at this preparation checkpoint.
- Local preflight passed: version/XML/changelog consistency, AppStream validation,
  five manifest regressions and five workflow-security tests (four PowerShell
  cases require Windows CI), plus whitespace checks. Independent release review
  found no blocker in the five-file preparation diff.
- #32 and #34 remain excluded from main; auto-merge stays disabled.


## Release checkout fix verified on main (2026-11-10)

- Published security fix `ae9558c` and Windows regression-runner correction
  `f1d20c3f1f802d67194d8ae620acc792c796ab7c`; remote main is the latter revision.
- [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42916629585)
  completed successfully on `f1d20c3`: all six jobs passed, including Windows/Linux
  builds/tests, all nine workflow security cases on Windows, and native x86_64/ARM64
  Flatpak candidates. Selecting Git Bash resolved the initial Windows test failure.
- [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42916628594)
  completed successfully on the same revision for all four languages. NuGet
  dependency submission also passed. The open code-scanning alert list is empty.
- Alerts [#11](https://github.com/VoltKraft/immich-folder-watch/security/code-scanning/11)
  and [#12](https://github.com/VoltKraft/immich-folder-watch/security/code-scanning/12)
  are both `fixed`, automatically recorded at 22:38:28 UTC; neither was dismissed.
- Final remote readback: #32 and #34 remain open/unmerged, both have no auto-merge
  request, and repository automatic merging remains disabled.
- Requested publication and validation are complete. This final evidence-only
  status entry is a local documentation checkpoint after the verified remote
  revision; no further implementation work or release dispatch is selected.


## Release checkout fix published; Windows test runner correction (2026-11-10)

- User explicitly authorized publishing the fix and verifying CI, CodeQL and
  alert closure. Pushed `ae9558ce07b93183c11c878d96aab0940488c37d` to main.
- CodeQL automatically marked alerts #11 and #12 `fixed` at 22:38:28 UTC;
  no dismissal was performed. The Actions analysis passed on the pushed fix.
- Initial [CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42916337435)
  exposed a Windows-only test harness problem: the new Bash regression's valid
  commit case failed before application build; all four PowerShell cases passed.
  Select Git for Windows' Bash explicitly instead of the ambiguous PATH launcher,
  and include stdout in assertion diagnostics. Release behavior and assertions
  remain unchanged. Fresh exact-head CI is required for this correction.
- #32/#34 remain open at their original heads, with `auto_merge: null`;
  repository `allow_auto_merge` is false. No PR merge or release dispatch.


## Release checkout alerts hardened locally (2026-11-10)

- Live CodeQL alerts [#11](https://github.com/VoltKraft/immich-folder-watch/security/code-scanning/11)
  and [#12](https://github.com/VoltKraft/immich-folder-watch/security/code-scanning/12)
  remain open on remote main `85ec9e4c45547fd353c647bf2c641550178e172f`.
  Both report `actions/cache-poisoning/poisonable-step` after the same dynamic
  Flatpak checkout, for `workflow_dispatch`.
- Existing gates already restrict dispatch to main and automatic runs to successful
  same-repository push CI on main. There is no dispatch SHA input, so no arbitrary
  external-commit exploit was demonstrated. The
  [CodeQL query guidance](https://codeql.github.com/codeql-query-help/actions/actions-cache-poisoning-poisonable-step/)
  explains why read-only repository permissions alone do not remove cache risk.
- Changed only the Flatpak release checkout to the explicit default branch, with
  an inline exact-commit guard before any repository script. The target remains
  manifest data. If main advances, the job stops instead of mixing SDK, manifest
  or offline-feed inputs from different commits. Retry behavior is documented in
  [publication workflow trust](development.md#publication-workflow-trust).
- Validation: five workflow security tests passed, including real Git-history
  matching/mismatched commits and malformed/injection inputs; four unrelated
  PowerShell cases were skipped because PowerShell is unavailable locally.
  Five manifest regression tests passed. YAML parsing/step-order checks and
  `git diff --check` passed. Independent security review found no blocking
  security or correctness issue; hosted CodeQL and Windows execution remain unverified.
- This is a local correction; no push, release dispatch, remote alert dismissal
  or hosted rescan was performed. Remote alert closure remains unverified until
  the fix is published and CodeQL scans it. #32/#34 and auto-merge are unchanged.
- The preceding documentation publication is complete: main `85ec9e4` passed
  [all six CI jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42911044302)
  after an explicit CI dispatch (documentation-only pushes are filtered), plus
  [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42910956556)
  and NuGet submission. A successful analysis job does not mean zero open alerts.


## Documentation publication checkpoint (2026-11-10)

- User authorized publishing the accumulated dependency-maintenance documentation
  to main and checking the resulting CI. Earlier statements below that records
  are local/unpushed describe their historical checkpoints, not a continuing
  publication restriction.
- Prepared from local checkpoint `2849aec` on remote baseline `9a84eec`; the
  accumulated diff changes only this status, the project brief, the Dependabot
  review and the configuration-check diagnosis. `git diff --check` passed.
- The preceding main revision passed CI and CodeQL as recorded below. Validation
  of the documentation push must be read from the checks attached to its exact
  GitHub commit; earlier runs do not establish the new revision's result.
- #32 remains open/blocked and #34 open/deferred. Automatic merging stays disabled.
  No additional dependency update, PR merge or version bump is selected.

## Remaining Actions PR merges completed (2026-11-10)

- User explicitly deferred #34 and authorized merging the other reviewed Actions
  updates (#28/#29/#30/#31). Each exact PR head had 13 successful checks before its
  manual merge. Expected-head checks protected against concurrent branch changes;
  no checks or branch rules were bypassed.

| PR | Validated head | Merge commit |
| --- | --- | --- |
| [#28](https://github.com/VoltKraft/immich-folder-watch/pull/28) | `c66de1e` | `b661638d9d7535a2a92c1cbfa510dc532d7dce05` |
| [#29](https://github.com/VoltKraft/immich-folder-watch/pull/29) | `2b2bdc6` | `b5f4dc122ed8203c9a17fae9f1330b1c057bc222` |
| [#30](https://github.com/VoltKraft/immich-folder-watch/pull/30) | `d0062e7` | `5c80ddd5a12c02b3badc549a1f72f4e33c8ec404` |
| [#31](https://github.com/VoltKraft/immich-folder-watch/pull/31) | `5ed2076` | `9a84eec0a5da6f9a5e58d92c0e776bc22f707309` |

- Final remote main: `9a84eec0a5da6f9a5e58d92c0e776bc22f707309`.
  [Combined main CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42909012903)
  and [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42909013941)
  completed successfully on that exact final merge commit. All six CI jobs passed,
  including Windows/Linux tests and native x86_64/ARM64 Flatpak builds; all four
  CodeQL language analyses passed. NuGet dependency submission also succeeded.
- #32 remains open/blocked at unchanged `51898a8`. #34 remains open/deferred at
  `f22797e`; no further configuration-check recovery was attempted after the user
  deferred it. Repository auto-merge remains disabled, with no PR auto-merge request.
- Local main incorporates the remote merges without losing local documentation
  history. No main documentation push, version bump, manual release or deployment.
- Completed: four authorized PR merges and successful combined main validation.
  No further milestone is selected; #32 remains blocked and #34 is explicitly
  deferred until a later user request. Final local evidence is not pushed.

## Dependabot configuration-check recovery blocked externally (2026-11-10)

- User authorized recovery of #34's queued Dependabot check without merges.
  Investigation and permitted recovery attempts are recorded in
  [the diagnosis and support handoff](dependabot-config-check-20261110.md).
- No config defect was identified: the original blob matches successful #28/#31
  validation, schema validation passes, and a comment-only retrigger preserves
  parsed YAML exactly. The evidence points to stalled GitHub Dependabot service
  processing; internal logs/root cause are unavailable and remediation is not claimed.
- REST retry returned 404; GraphQL explicitly restricts suite retries to GitHub
  Apps. After the user signed in, the actual Dependabot check UI still offered no
  rerun action. These are GitHub capability limits, not automatic approval rejection.
- Pushed only explanatory-comment commit `f22797ed4d452e1940493bf09d44b25b931b2ee8`
  to #34. New check `130148023423` remains queued, as does the superseded original
  `130138962423`; neither supplies diagnostic output. No further speculative
  commits, config changes, forged statuses or protection bypasses were performed.
- The new head has [all six CI jobs successful](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42907159639),
  including Windows/Linux and x86_64/ARM64 Flatpak, plus [all four CodeQL analyses](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42907153860),
  the aggregate CodeQL check and NuGet submission successful. Twelve checks pass;
  the separate configuration check is the sole unfinished check.
- PR #34 remains open/unmerged; #32 remains unchanged/open/blocked at `51898a8`,
  and repository auto-merge stays disabled. No main push, release or deployment.
- Remaining prerequisite: the owning GitHub service must process/requeue the
  validator. The linked handoff contains exact run/suite IDs, timestamps and
  reproduction evidence for GitHub support. No support request was sent. Local
  documentation is committed separately from the pushed PR comment.

## Remaining Dependabot refresh completed (2026-11-10)

- Milestone `M-DEPENDABOT-REFRESH-20261110` completed. User authorized updating
  #28/#29/#30/#31/#34 with current main and obtaining successful CI/CodeQL; no PR merges.
- GitHub update-branch requests used each exact expected head. All five new heads
  contain remote main `13e93dac570a49ec9e8595713c5fc9aeb2a78524`; ancestry and
  full diff checks confirm only each original reviewed proposal remains above main.
  No force-push, extra package change or test/check weakening was necessary.

| PR | Updated head | CI | CodeQL workflow |
| --- | --- | --- | --- |
| [#28](https://github.com/VoltKraft/immich-folder-watch/pull/28) | `c66de1e58f0bd4d31b5e004348909abcb8665f32` | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904525439) | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904516733) |
| [#29](https://github.com/VoltKraft/immich-folder-watch/pull/29) | `2b2bdc6c767e19beb0ebb58ae0ff32a7b8711110` | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904530008) | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904521815) |
| [#30](https://github.com/VoltKraft/immich-folder-watch/pull/30) | `d0062e7cccda5ec8ec19d55c58d7cf5b88074f5f` | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904535257) | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904528780) |
| [#31](https://github.com/VoltKraft/immich-folder-watch/pull/31) | `5ed20761e5ee96ba1fa9b16f90173273393da8c0` | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904541922) | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904531775) |
| [#34](https://github.com/VoltKraft/immich-folder-watch/pull/34) | `f4412966f9e3008fb286945abcaa65a417e83996` | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904546447) | [Success](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42904538706) |

- DCR-AC01/02: All six CI jobs passed on every updated head, covering Windows/Linux
  tests and native x86_64/ARM64 Flatpak builds. All four CodeQL analyses (Actions,
  C#, JavaScript/TypeScript, Python) and each aggregate `CodeQL` check passed.
  NuGet dependency submission passed too. The earlier neutral CodeQL assessment
  is resolved by the fresh analyses; no CodeQL configuration changes were needed.
- Separate service check: #34's `.github/dependabot.yml` check (ID 130138962423,
  [service details](https://dependabot-api.githubapp.com)) remains queued at this
  snapshot. It is not one of the completed CI/CodeQL jobs; no failure is reported.
  #28/#29/#30/#31 have all 13 reported checks successful; #34 has 12 successful
  and this one queued service check. Do not describe every #34 check as complete.
- DCR-AC03: All five PRs remain open/unmerged. #32 remains unchanged/open/blocked
  at `51898a8`; repository `allow_auto_merge: false`, all inspected PRs
  `auto_merge: null`. Remote main remains `13e93da`. No merge into main, main push,
  release, deployment or live Immich access occurred.
- Local records preserve authorization and validation; they are not pushed.
  No implementation milestone remains active. Next action: separately authorized
  review/merge after checking current heads and the outstanding service check.

The review below records the earlier heads; the refresh evidence above supersedes
its pending integration-CI and neutral-CodeQL limitations. Publication-only paths
remain outside the validation performed here.

## Remaining Dependabot review completed (2026-11-10)

- Reviewed #28/#29/#30/#31/#34 without remote changes. Exact heads, CI links,
  compatibility findings and upstream license sources are retained in
  [the review record](dependabot-review-20261110.md).
- All five exact-head CI runs completed successfully with six passing jobs each;
  NuGet dependency submission passed. CodeQL is neutral on every PR with
  `4 configurations not found`, so a successful security scan is not claimed.
- No concrete compatibility or license blocker was identified. Actions retain
  MIT licenses; #34 changes only the branding tool's SkiaSharp packages, preserving
  application runtime versions and native third-party notice coverage.
- All five heads integrate conflict-free with main `13e93da` in local tree-only
  checks. Their hosted CI predates the recent main merges. Before a later merge,
  refresh integration CI and obtain a complete CodeQL assessment. Pages/OIDC and
  release-only publication paths were not exercised or triggered by this review.
- All five PRs remain open/unmerged. #32 remains unchanged at `51898a8`, open and
  blocked; repository `allow_auto_merge: false`, with `auto_merge: null` on every
  inspected PR. No PR rebase, push, merge, workflow rerun or publication occurred.
- Review complete; no implementation milestone selected. Findings and scope are
  saved in a local documentation checkpoint only. A later merge needs separate
  authorization and current validation.

## Selective Dependabot merges completed (2026-11-10)

- User explicitly authorized merging #27, #33, #35 and #36 only. All four were
  merged manually with expected-head checks after every current-head check passed.
  Repository auto-merge remains disabled (`allow_auto_merge: false`); every
  inspected PR has `auto_merge: null`.
- Integration preserved every reviewed package version, deletion-race fix,
  regression test, xUnit compatibility constraint and license notice. Resolved
  overlapping status/changelog records and adjacent package declarations;
  removed duplicated historical status blocks without discarding history.
  Independent read-only review of final cumulative head `9f73d91` found no issues.

| PR | Validated head | Merge commit | Successful CI |
| --- | --- | --- | --- |
| [#27](https://github.com/VoltKraft/immich-folder-watch/pull/27) | `ca35782` | `20cf55a` | [All six jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42889338522) |
| [#33](https://github.com/VoltKraft/immich-folder-watch/pull/33) | `d5c5170` | `4f1ff08` | [All six jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42894339727) |
| [#35](https://github.com/VoltKraft/immich-folder-watch/pull/35) | `176796a` | `c705988` | [All six jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42894342541) |
| [#36](https://github.com/VoltKraft/immich-folder-watch/pull/36) | `9f73d91` | `13e93da` | [All six jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42894348336) |

- Additional CodeQL and dependency-submission checks passed on all four heads.
  The cumulative CI covers Windows/Linux tests and native x86_64/ARM64 Flatpak
  builds. No guard, assertion or branch rule was bypassed.
- #32 remains open at unchanged head `51898a8`, blocked by the previously recorded
  technical and license issues. No Avalonia upgrade or reduced build was included.
- Follow-up live check: remote main remains `13e93da`. Its [post-merge CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42895589381)
  completed successfully (GitHub updated at 2026-11-10 20:35:07 UTC). All six jobs
  passed: Windows/Linux build and tests, packaging lint, candidate preparation,
  and native x86_64/ARM64 Flatpak builds. No version bump or manual release was performed.
- Follow-up settings readback: repository `allow_auto_merge: false`; #32 remains
  open/unmerged at unchanged `51898a8`, with `auto_merge: null` and unsuccessful
  checks (`mergeable_state: unstable`). Its technical/license blockers remain
  deferred. This inspection made no remote changes or workflow reruns.
- Local main incorporates the remote merges while preserving the earlier local
  documentation commits. This aggregate handoff remains local and is not pushed.
- Milestone `M-DEPENDABOT-CI-20261110` is complete for the selected four PRs, with
  #32 explicitly deferred. No further milestone is selected. Next action: a
  separately selected licensing resolution for #32 or review of other open PRs.

The following entries are historical snapshots; the merge record above supersedes
prior statements that the selected PRs were still open or awaiting authorization.

## Dependabot CI remediation (2026-11-10)

- Selected milestone: `M-DEPENDABOT-CI-20261110`. User authorized fixes on
  existing PR branches without merges; later explicitly deferred #32's Avalonia
  upgrade because of incompatible embedded component licensing.
- Isolated worktrees preserve each bot proposal and the original local main.
  Scoped corrections are pushed without force; no update PR is merged.

| PR | Cause and correction | Pushed correction | Validation |
| --- | --- | --- | --- |
| #27 | Concurrent watcher/poll deletion handlers read the same asset before tombstone persistence; per-path ownership and retained retry baseline prevent duplicate remote trash | `ca35782` (fix `05297b7`) | Two deterministic regressions fail against old source; 483 Core tests pass before review delta, five focused deletion cases pass after it; independent review passed; [all six CI jobs passed](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42889338522) |
| #33 | Missing reviewed supplemental notices for Microsoft.Extensions/System 11.0.0; verified exact source license and all package notices, added exact-version supplements | `c6ad2e9` | Both architecture restores and 87-archive combined feed verified; real notice installer and 15 guard regression tests pass; independent review passed; [all six CI jobs passed](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42888743407) |
| #35 | xUnit 4 changes parallelism API, test-runner defaults and Avalonia extension ABI; retain framework 3.2.2 and compatible v2/runner upgrades, exclude incompatible future v4 proposals | `a5cbed6` | 481 Core and 53 Linux GUI/protocol cases pass with no failures/skips; schema and independent review passed; [all six CI jobs passed](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42888754999) |
| #36 | Missing reviewed supplemental notices for Microsoft.Data.Sqlite/Core 11.0.0; verified MIT source and added exact-version supplements | `2b2b186` | Both architecture restores and 81-archive combined feed verified; real notice installer and 15 guard regression tests pass; independent review passed; [all six CI jobs passed](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42888749135) |

- No license guard or test assertion was disabled. SDKs: local application/tests
  10.0.203; exact Flatpak feed restores 10.0.401. PR corrections add no release bump.
- Completion: all six CI jobs pass on each of the four exact corrected heads,
  including Windows/Linux and native x86_64/aarch64 Flatpak builds. No unfinished
  or failed current-head check remains on #27/#33/#35/#36. All remain open with
  `auto_merge: null`; repository `allow_auto_merge: false` was read back again.
- Final #27 CI: Linux 483 Core + 53 GUI/protocol passed; Windows 474 Core + 36 WPF
  + 34 portable Linux-project tests passed, with 9/19 expected platform skips.
  Other corrected PRs: Linux 481 + 53; Windows 472 + 36 + 34 with the same skips.
  All application builds have zero warnings/errors. Both native license logs
  confirm 87 archives for #33 and 81 for #36.
- PR descriptions now explain the final fixes and link exact-head validation;
  #27/#35 titles reflect their final scope. #32 stays unchanged at `51898a8`.
- Next action: manual review of the four validated PRs and separate authorization
  before merging. Keep #32 open/blocked pending a separately selected licensing
  resolution. No further implementation milestone is selected. This aggregate
  handoff is a local documentation checkpoint; main was not pushed by this task.

### Deferred Avalonia PR #32

- Baseline: Dependabot head `51898a8`, Avalonia 12.1.6. Initial CI fails NU1605:
  Avalonia.FreeDesktop requires Tmds.DBus.Protocol >=0.94.1 while the app pins 0.92.0.
- A local diagnostic with app/test pins at 0.94.1 passed the Linux Release build
  (three obsolescence warnings, zero errors), 53 Linux GUI/protocol tests and 33
  portable Linux-specific tests using SDK 10.0.203. The pin edits were reverted
  after the user selected leaving this PR open and blocked; the bot proposal is
  preserved. These results do not describe the unchanged PR head.
- Exact Avalonia source `cf8e564674700348947e93ab19105f27afe859a9` retains
  [MS-PL Calendar code](https://github.com/AvaloniaUI/Avalonia/blob/cf8e564674700348947e93ab19105f27afe859a9/src/Avalonia.Controls/Calendar/Calendar.cs)
  and [MS-PL Fluent theme resources](https://github.com/AvaloniaUI/Avalonia/blob/cf8e564674700348947e93ab19105f27afe859a9/src/Avalonia.Themes.Fluent/Controls/Calendar.xaml),
  with default compile/resource inclusion. The exact source contains 19 marked
  controls C# files and seven marked Fluent XAML files (plus eight Simple themes).
  Its [NOTICE](https://github.com/AvaloniaUI/Avalonia/blob/cf8e564674700348947e93ab19105f27afe859a9/NOTICE.md)
  and top-level MIT license are byte-identical to the repository's retained files;
  preserving those notices does not establish AGPL compatibility. The
  [GNU license list](https://www.gnu.org/licenses/license-list.html#ms-pl) identifies
  MS-PL as GPL-incompatible. No reduced build or linking exception was found here.
- Status: leave #32 open and blocked. No dependency/catalog approval, license-guard
  bypass, merge or publication. A separately scoped reduced build/component review
  or applicable licensing permission is required before proceeding. Windows and
  native Flatpak success are not claimed. No live Immich access occurred.


## Dependabot completion check (2026-11-10, 20:39 Europe/Berlin)

- The first [NuGet updater](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42874487345)
  completed successfully and created five additional PRs (#32 through #36).
  All ten Dependabot PRs remain open and unmerged. All reported checks on their
  current heads have finished; five PRs have successful CI and five have failures.

| PR | Update | Head | CI result |
| --- | --- | --- | --- |
| [#27](https://github.com/VoltKraft/immich-folder-watch/pull/27) | download-artifact 7.0.0 to 8.0.2 | `27ab531` | Windows build/test job failed; remaining CI jobs passed |
| [#28](https://github.com/VoltKraft/immich-folder-watch/pull/28) | upload-artifact 6.0.0 to 7.0.2 | `339ee48` | All six CI jobs passed |
| [#29](https://github.com/VoltKraft/immich-folder-watch/pull/29) | deploy-pages 4.0.5 to 5.0.1 | `0c8975d` | All six CI jobs passed |
| [#30](https://github.com/VoltKraft/immich-folder-watch/pull/30) | configure-pages 5.0.0 to 6.0.0 | `383e170` | All six CI jobs passed |
| [#31](https://github.com/VoltKraft/immich-folder-watch/pull/31) | setup-node 6.5.0 to 7.1.0 | `9c6d43d` | All six CI jobs passed |
| [#32](https://github.com/VoltKraft/immich-folder-watch/pull/32) | Avalonia group, five updates | `51898a8` | Windows/Linux build/test and Flatpak preparation failed; native builds skipped; NuGet submission also failed |
| [#33](https://github.com/VoltKraft/immich-folder-watch/pull/33) | Microsoft.Extensions group, six updates | `7fb5e63` | Both native Flatpak builds failed; remaining CI jobs passed |
| [#34](https://github.com/VoltKraft/immich-folder-watch/pull/34) | SkiaSharp group, two updates | `a92df09` | All six CI jobs passed |
| [#35](https://github.com/VoltKraft/immich-folder-watch/pull/35) | xUnit group, three updates | `820cc9f` | Windows/Linux build/test jobs failed; remaining CI jobs passed |
| [#36](https://github.com/VoltKraft/immich-folder-watch/pull/36) | Microsoft.Data.Sqlite 10.0.10 to 11.0.0 | `4a26baf` | Both native Flatpak builds failed; remaining CI jobs passed |

- CodeQL reports neutral on all ten PRs, not a successful security scan.
  Failure causes were not investigated in this status-only check.
- Verified repository auto-merge remains disabled and every PR has
  `auto_merge: null` and no merge timestamp. No remote mutation, rerun or merge.
- Next action: investigate failed jobs and review compatibility/licenses before
  any separately authorized merge. Evidence is saved in a local documentation commit.

## First Dependabot run check (2026-11-10, 19:24 Europe/Berlin)

- Read-only GitHub inspection requested; no update PR was modified or merged.
- [GitHub Actions updater](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42874487560)
  completed successfully. The first [NuGet updater](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42874487345)
  is still running; no NuGet update PR exists at this snapshot.
- Created five open PRs: [#27](https://github.com/VoltKraft/immich-folder-watch/pull/27)
  download-artifact 7.0.0 to 8.0.2;
  [#28](https://github.com/VoltKraft/immich-folder-watch/pull/28)
  upload-artifact 6.0.0 to 7.0.2;
  [#29](https://github.com/VoltKraft/immich-folder-watch/pull/29)
  deploy-pages 4.0.5 to 5.0.1;
  [#30](https://github.com/VoltKraft/immich-folder-watch/pull/30)
  configure-pages 5.0.0 to 6.0.0;
  [#31](https://github.com/VoltKraft/immich-folder-watch/pull/31)
  setup-node 6.5.0 to 7.1.0. All are major-version proposals requiring review.
- PR CI is queued/running for all five; no failed check is reported at this
  snapshot. Packaging lint passed for #27/#29/#30. The successful updater run
  does not establish upgrade compatibility or completed PR CI.
- Verified repository `allow_auto_merge: false`, with `auto_merge: null` and
  no merge timestamp on all five PRs. No remote mutation was performed.
- Next action: recheck NuGet completion and PR CI, then review compatibility and
  licensing before any separately authorized merge. This check is recorded locally.

## Dependabot PR #36 license correction (2026-11-10)

- Scope: fix the existing Microsoft.Data.Sqlite 11.0.0 update PR's Flatpak CI
  failure without merging, changing product versions or weakening license checks.
- Baseline: `4a26baf`; both native Flatpak jobs stopped at the exact-version
  supplemental notice guard for Microsoft.Data.Sqlite.
- Inspected Microsoft.Data.Sqlite and Microsoft.Data.Sqlite.Core 11.0.0 archives:
  both declare MIT at the same recorded `dotnet/dotnet` revision and omit license
  text. Added an immutable version-specific MIT source and exact catalog entries;
  updated the top-level third-party summary. Native SQLite dependencies remain
  unchanged. Provenance is recorded in
  [the license review](../packaging/flatpak/licenses/README.md#microsoftdatasqlite-1100-review-2026-11-10).
- Validation: exact Flatpak SDK 10.0.401 restored Linux x64 and ARM64 into isolated
  caches. The generator's official-source/SHA-512 checks passed for the combined
  81-archive feed; the real license installer passed, and both new supplemental
  outputs match the upstream SHA-256. All 15 notice-installer regression tests
  passed, including rejection of unknown versions and modified notices.
- No application code changed. The existing Windows/Linux application CI passed
  before this metadata correction; actual native Flatpak rerun is still required.
- Next action: commit/push this correction to PR #36 and verify both native jobs.
  No PR has been merged and no release or live Immich operation was performed.

## Dependabot PR #35 compatibility repair (2026-11-10)

- User requested investigation and correction of failed Dependabot CI without
  merging. This worktree repairs PR #35 from `820cc9f` and retains its compatible
  xUnit 2.9.3 and Visual Studio runner 4.0.1 updates.
- Root causes: xUnit v3 framework 4.0.3 rejects the old assembly parallelism
  property, enables MTP v2 incompatible with the current .NET 10 VSTest command,
  and changes the extension ABI used by Avalonia.Headless.XUnit 12.0.3.
  A diagnostic `mtp-off`/new-parallelism experiment compiled but failed discovery
  for all 15 Avalonia GUI cases (`MissingMethodException`); 38 other tests passed.
- Correction: retain GUI framework 3.2.2 and its serial assembly setup, defer
  Dependabot `xunit.v3` proposals >=4 until a compatible bridge and runner path
  are validated, and use the predicate overload of `Assert.Single` for the newer
  xUnit v2 analyzer. No test was disabled or removed; no application code changed.
- License evidence: official NuGet package metadata for xUnit 2.9.3 and Visual
  Studio runner 4.0.1 declares Apache-2.0 with immutable source commits documented
  in the Linux test README. These test-only packages are AGPL-3.0-only compatible
  and do not enter application distribution artifacts.
- Validation: Release Linux GUI/protocol suite passed all 53 tests and the portable
  Core suite passed all 481 tests, with no failures/skips, using SDK 10.0.203,
  isolated headless controls and local D-Bus. Builds reported no warnings/errors.
  Dependabot schema, local documentation links and diff whitespace checks passed.
- Next action: verify Windows/full CI on the corrected PR head. No merge or live
  Immich operation is authorized or performed.

## Dependabot PR #33 license correction (2026-11-10)

- Scope: fix the existing Microsoft.Extensions 11.0.0 update PR's Flatpak CI
  failure without merging, changing product versions or weakening license checks.
- Baseline: `7fb5e63`; both native Flatpak jobs stopped at the exact-version
  supplemental notice guard, beginning with Microsoft.Extensions.Configuration.
- Reviewed all 32 changed Microsoft.Extensions/System 11.0.0 archives in the
  resolved feed against their recorded `dotnet/dotnet` source revision. Added
  version-specific MIT provenance and exact catalog entries, including four new
  transitive System packages. All upstream third-party notices are retained.
  Detailed source/hash and license-delta evidence is in
  [the license review](../packaging/flatpak/licenses/README.md#microsoftextensions-1100-review-2026-11-10).
- Validation: exact Flatpak SDK 10.0.401 restored Linux x64 and ARM64 into isolated
  caches. The generator's official-source/SHA-512 checks passed for the combined
  87-archive feed; the real license installer passed and all 32 updated license
  and notice outputs matched reviewed SHA-256 values. All 15 notice-installer
  regression tests passed, including rejection of unknown versions/tampering.
- No application code changed. The existing Windows/Linux application CI passed
  before this metadata correction; actual native Flatpak rerun is still required.
- Next action: commit/push this correction to PR #33 and verify both native jobs.
  No PR has been merged and no release or live Immich operation was performed.

## Dependabot PR #27 CI correction (2026-11-10)

- User authorized investigating/fixing existing PR #27 without merging. Its
  Windows CI failed `Sync_IgnoresExcludedFileDeletionsButPropagatesMediaDeletion`
  because one asset appeared twice in the trash requests.
- Cause: watcher and polling handlers both read the mapping before asynchronous
  tombstone persistence removed it. A per-path in-progress claim now gives one
  handler ownership until completion, including exceptional exits. Polling keeps
  missing mappings while a deletion is active or failed, preserving retryability.
- Added deterministic concurrent watcher/poll tests with paused persistence and
  injected persistence failure. Both assertions failed against the original
  production code; the initial guard passed the full 483-test Core suite.
  After independent review identified the polling retry gap, the corrected delta
  passed all five focused deletion cases (including the original three cases).
- Independent source review found no remaining actionable issue; handle-bound
  absence checks and watcher shutdown draining remain unchanged. Initial restricted
  MSBuild attempts failed without compiler diagnostics; permitted local runs passed.
- The updated download-artifact SHA retains the upstream MIT license, verified
  at `9000827ccba6bdab643e8b6fd33ac0654aef8333`. No dependency is added by this fix.
- Next action: push this correction to the existing PR and verify Windows/Linux
  and native Flatpak CI on its exact head. No merge, release or live Immich access.

## Dependabot activation (2026-11-10)

- Selected milestone: `M-DEPENDABOT-20261110`, extended by explicit user request
  to activate security alerts/updates and push configuration while disabling auto-merge.
- Starting state: clean local `main` at `8c8bab8`; remote default branch `main`
  remains at `64a9892`. API readback: vulnerability alerts enabled (HTTP 204),
  automated security fixes disabled/unpaused, repository `allow_auto_merge: true`.
- DB-AC04: Complete. Pushed configuration commit `8c8bab8` to `main` without
  force; GitHub's branch SHA and decoded `.github/dependabot.yml` content match
  the local commit/file. Security alerts were already enabled and remain enabled
  (HTTP 204). Enabled automated security fixes and independently read back
  `enabled: true`, `paused: false`. Disabled repository auto-merge and independently
  verified `allow_auto_merge: false`.
- Hosted evidence: GitHub queued the first [NuGet update run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42874487345)
  and [GitHub Actions update run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42874487560)
  for `8c8bab8`. Automatic NuGet dependency submission started. No Dependabot PRs
  existed at the check; no package upgrade or merge was performed.
- Checks: Remote content comparison and settings readback passed. Configuration
  retains the prior schema/coverage/review evidence. Application sources, versions
  and workflows are unchanged; no additional local runtime tests were needed.
- Next action: Review generated dependency/security PRs with the existing license
  and platform CI requirements. The initial bot runs and push CI are queued/running;
  their completion is not claimed. Activation is complete; no further milestone selected.

## Dependabot implementation (2026-11-10)

The following records the local checkpoint before the authorized activation above.

- Selected milestone: `M-DEPENDABOT-20261110`; local implementation complete.
- Baseline: clean local `main` at `64a9892`, whose merge commit includes PR #26
  and version-preparation commit `f7fef40`. The older version checkpoint below
  predates that merge; this task does not recheck release publication.
- Scope: NuGet and GitHub Actions configuration and maintenance documentation;
  no package updates, push, repository-setting changes or publication.
- DB-AC01: `.github/dependabot.yml` covers all nine tracked C# project manifests
  and all six GitHub Actions workflows. Related NuGet packages have family groups;
  each ecosystem checks weekly with at most five open version-update PRs.
- DB-AC02: PyYAML parsing and validation against the downloaded SchemaStore
  Dependabot 2.0 JSON Schema passed. Manifest coverage, 59 local documentation link
  targets and `git diff --check` passed. Independent review found no actionable
  issue in configuration, existing read-only PR CI or publication boundaries.
- DB-AC03: Development guidance, project brief, AGENTS and Unreleased changelog
  updated. The local checkpoint hash is provided in the chat handoff.
- Validation limits: No hosted Dependabot run, package upgrade, application build
  or runtime test was performed; application sources and workflows are unchanged.
  Initial sandbox download failed DNS resolution; permitted schema download passed.
  An obsolete upstream NuGet fetcher URL returned 404; review used current upstream
  C# discovery source instead. No production operation was attempted.
- Next action: when publication is authorized, push the checkpoint to the default
  branch through the normal review process and inspect the first hosted Dependabot
  jobs/PRs. Security-update repository settings were not changed or verified.
  No further milestone or Goal was started.

## Version preparation checkpoint (2026-11-10)

- Active milestone: `M-VERSION-MERGE-20261110`; version metadata prepared and
  locally verified. CI and the authorized merge follow this checkpoint.
- User authorized updating the version and then merging existing PR #26, replacing
  the earlier no-merge instruction. The normal automatic release pipeline follows
  successful main CI; publication must be verified separately.
- Baseline: clean branch at `225ce88631f376dee34aebe6480607d0b8da48ea`, matching
  origin; main remains `26a0de519ee4f7eae2e556b8da7726539d578594`.
- Current-head CI `42760864837` is successful after rerunning only the lint job
  that exceeded six hours during Ubuntu package retrieval. All six jobs are green.
- Selected version: `3.0.0`, because HTTPS-by-default requires migration of existing
  HTTP configuration. GitHub's latest published release is `v2.11.3`; no `v3.*`
  tag exists in the refreshed repository.
- Validation: canonical product/assembly/file versions, changelog date and exact
  generated AppStream content agree; AppStream offline validation and diff checks
  pass. Linux application build/analyzers pass with 0 warnings/errors. Independent
  review found no version/packaging blocker; remote `v3.0.0` is absent.
- Next action: validate all six CI jobs on the version-preparation commit, mark
  PR #26 ready and merge the exact validated head. The authoritative external
  state is the [PR checks and merge record](https://github.com/VoltKraft/immich-folder-watch/pull/26)
  and [release workflow](https://github.com/VoltKraft/immich-folder-watch/actions/workflows/release.yaml);
  this source checkpoint does not claim later publication. No new Goal was started.

## Directory race follow-up (2026-11-10)

The following records the completed remediation handoff before merge authorization.

- Selected milestone: `M-WATCH-ROOT-ATOMICITY-20261110`; complete. All six CI jobs
  pass on `a188722`; this final handoff changes documentation only.
- Baseline: clean local and remote PR head `d922bfa86df14408185e811e230167705354dc7c`.
  PR #26 is open, draft, unmerged, targeting `main`; existing branch is reused.
- Implementation checkpoint: `b1d2eee` pushed to the existing PR; initial CI
  exposed Windows-specific native call and test-fixture issues, corrected below.
  `eaccd17` corrects native Windows calls; `a188722` completes junction fixtures.
- User scope: completely close the remaining watch-directory race, with subagents
  and regression tests in the same PR. No merge or release.
- Ownership: native filesystem abstraction and platform tests; worker/API integration;
  independent security review. Parent owns records, integration checks and commits.
- WR-AC01: Pinned native Linux/Windows filesystem primitives and worker/API
  integration cover enumeration, absence, reads, downloads, exact-file cleanup,
  timestamps and both ends of directory moves. Roots outlive callbacks/retries.
- WR-AC02: Linux local and CI validation and Windows x64 runtime CI pass.
  Capability checks fail closed. The [watch-root contract](watch-root-security.md)
  documents retained Linux containers, bounded cache and Windows sharing locks.
- WR-AC03: 33 added regression cases (20 native, 5 API, 8 worker), including
  deterministic root/parent/leaf changes, same-fingerprint replacement cleanup,
  legacy content IDs, journal recovery, remote cleanup and shutdown lifetime.
- WR-AC04: Independent review found no remaining actionable source issue after
  corrections for identity, bounded handle caching, stale cleanup/album authority,
  retries and lifecycle. Implementation and tests are pushed to the same PR.
  Documentation and PR evidence are updated. All six application/packaging jobs
  pass, including native x86_64 and aarch64 builds/validation.
- Next action: review PR #26 and arrange an exact-commit Security Cloud scan when
  supported. No further implementation milestone selected. PR remains draft and
  unmerged; no release or stable repository publication occurred.
- Goal controls: no new Goal requested or started; prior run remains historical.

### Directory race validation (2026-11-10)

| Check | Result | Limits |
| --- | --- | --- |
| Portable Core suite | 481 passed, 0 failed/skipped | Linux x86_64, SDK 10.0.203; final album-cache revocation delta then passed 10 targeted album/security cases |
| Native focused suite | 20 passed, including LRU eviction with active leases and exclusive writer locks | Windows cases also pass in current CI; Linux-only cases retain platform scope |
| Linux GUI/protocol suite | 53 passed, 0 failed/skipped | Headless/local sockets and D-Bus; no live Immich |
| Linux application build/analyzers | Passed, 0 warnings/errors | Debug; generated branding remains ignored |
| Independent source review | Passed with no remaining actionable finding | Windows/UNC and ARM64 runtime are separate evidence requirements |
| Diagnostic full run | 468 passed / 4 failed before corrections | Fixed Linux writer-lock handling, retained-container assertions and friendly write-permission errors; subsequent full run passed |
| [Initial follow-up CI 42758835923](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42758835923) | Linux application tests/build and packaging lint passed. Windows build passed, Core 434 passed / 38 failed / 9 skipped; WPF 36 passed and Linux-project tests 34 passed / 19 skipped | Corrected explicit SYNCHRONIZE access, native handle-relative rename, junction command quoting and portable test path. Independent delta review and 20 focused Linux cases pass; Windows rerun required |
| [Windows correction CI 42759557792](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42759557792) at `eaccd17` | Native production failures resolved; Core 470 passed / 2 failed / 9 skipped; WPF 36 passed and Linux-project tests 34 passed / 19 skipped | Two junction test bodies passed but their recursive fixture cleanup failed; explicit nonrecursive junction cleanup is required before the final rerun |
| [Final CI 42760114840](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42760114840) at `a188722` | All six jobs passed. Windows: Core 472 passed / 9 platform skips, WPF 36 passed, Linux-project 34 passed / 19 platform skips, PowerShell security 7 passed. Linux: Core 481 passed and GUI/protocol 53 passed. Both builds 0 warnings/errors; lint, candidate preparation and native x86_64/aarch64 builds/validation passed | Actual UNC/ARM64 app runtime remains untested; the final documentation-only checkpoint does not change the validated code/tests |
| Repository handoff | Diff whitespace checks and 102 local documentation links passed; reviewed staged files contain no generated outputs | All scoped changes remain in the existing PR; no merge |
| Security Cloud rescan | Not executed; exposed connector still has no branch/commit selector | No finding was marked closed in the service; exact-commit scan remains outstanding |

## Previous security remediation handoff (2026-11-09)

This section records the earlier partial handoff; the follow-up above supersedes
its filesystem disposition and next action.

- Milestone: `M-SECURITY-REMEDIATION-20261109`; remediation pass delivered in draft PR #26, with one explicitly open residual finding.
- Goal run: requested and executed in chat `01a1c1ee-b279-76d2-8529-eaf116140007`, created
  2026-11-09; criteria SEC-AC01 through SEC-AC05 fixed in the selected brief. The user later
  explicitly reaffirmed subagent use; focused implementation and independent reviews
  were used. Completion permits explicitly documented unresolved findings. The remediation
  assignment is delivered; the filesystem finding remains explicitly open and
  the PR is not ready to merge.
- Baseline: refreshed `origin/main`, `26a0de519ee4f7eae2e556b8da7726539d578594`;
  initially clean. Working branch: `security/remediate-all-findings`.
- Discovery: 14 new findings (11 medium, 3 low) from completed repository scan
  `wfr_1cb38532afa4dc13e4acdc43f5953f4ebd3b4308486bbadb640050a3194de7fb`,
  target `3d41ef56b524b7acfa11559859fc0c7dab0daa73`, completed 2026-10-03.
  Direct repository-filtered finding lists returned zero; querying the exact scan
  returned all 14 with no further cursor. Full details contain no proposed patches.
- Workstreams: CI/publication credentials, API/transfer bounds, local config/runtime
  security and HTTPS policy, watch-root and remote-album authorization.
- User approved HTTPS-by-default with explicit HTTP exception and `xhigh` rescan.
- Checkpoints: `a303e95` contains reviewed CI hardening; `6e1a781` contains
  application remediation; `cf290b6` corrects the Windows SQLite fixture cleanup. All are pushed to the single
  [draft PR #26](https://github.com/VoltKraft/immich-folder-watch/pull/26), targeting `main`.
  No merge or release was performed.
- Current disposition: 13 findings addressed in code; one partially addressed
  (`csf_77f3e84ec9b70e5aff765235`, concurrent watch-directory replacement).
  Full mapping, compatibility changes and residual risks are in
  [the remediation record](security-remediation-20261109.md).
- Independent reviewers checked CI trust, native Linux storage, REST/download
  bounds, realtime adapters and album authority. Review-driven corrections cover
  redirect/buffering in SocketIO and stale authority after failed/offline/rapid
  folder renames. No remaining actionable issue in those reviewed fixes; the
  acknowledged handle-bound filesystem gap remains open.
- Next action: review the single PR; retain draft status until the open filesystem
  race is resolved and exact-commit security validation can be arranged. All six CI jobs passed on `cf290b6`; this final handoff updates documentation only.
  No additional milestone was selected.

### Security validation (2026-11-09)

| Check | Result | Limits |
| --- | --- | --- |
| Portable Core tests | 448 passed on final combined rerun; 0 failed/skipped | .NET 10.0.203 selected by `global.json`; Linux x86_64 |
| Linux GUI/protocol tests | 53 passed | Isolated headless UI, local sockets and D-Bus; no live Immich |
| Linux app build/analyzers | Passed, 0 warnings/errors | Debug build; generated branding not committed |
| Tooling/packaging | 97 Python tests passed, including real PowerShell security scripts and isolated signed Flatpak repository tests | Synthetic keys/artifacts only; no publication |
| Workflow validation | actionlint 1.7.12 passed; YAML parsed; independent CI review passed | No release/WinGet/Flathub dispatch executed |
| Filesystem/album security | Linked entries, ownership scope/restart, exact-ID and stale-ID handling covered | Path checks are not race-proof; Windows reparse/runtime acceptance outstanding |
| Rescan | Not executed: exposed Cloud connector has no documented PR branch/commit selector; no UI available and PR security-review feature disabled | Unchanged-main scan would not validate this branch; arrange exact-commit scan when supported |
| GitHub CI `42693673854` at `6e1a781` | Linux build/tests and packaging lint passed. Windows build passed with 0 warnings/errors; test job exposed pooled SQLite handles in the new ownership test cleanup | Added the repository-standard pool clearing after awaited operations; rerun passed in `42694315680`; Windows-specific 36 tests also passed |
| [GitHub CI `42694315680`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42694315680) at `cf290b6` | All six jobs passed: Windows/Linux application checks, packaging lint, candidate preparation, and native x86_64/aarch64 packages. Windows: Core 439 passed / 9 platform skips; Windows-specific 36 passed; Linux-project tests 34 passed / 19 platform skips; full solution build 0 warnings/errors; 7 PowerShell security tests passed | Both native x86_64 and aarch64 candidate builds/validation and artifact uploads passed; actual ARM64/UNC app runtime not exercised |
| Superseded native run | Earlier x86_64 candidate could not fetch its replaced synthetic PR merge commit after a new push | No source/compiler failure; current run is authoritative |
| Native runtime limits | Actual ARM64/UNC runtime remains unavailable | Native ABI source inspection and package compilation do not establish runtime behavior |
| Worker follow-up | 54 passed, 1 existing test raced SQLite persistence; moved its database assertion after durable completion and worker stop; final combined rerun passed | No product behavior was changed to satisfy the timing assertion |
| Initial sandbox attempts | VSTest socket and GPG-agent startup were denied; approved isolated reruns passed | Environment failures were not counted as passing tests |
| Repository diff | `git diff --check` passed; 79 local documentation paths checked with no missing targets; final staged artifact review passed | Only task-owned sources/docs/tests are staged |

## Previous completed distribution handoff

- Template cleanup: Completed 2026-10-16. Initialized workflow records for the
  established project; preserved its README, implementation, product documents,
  and history. Do not repeat initialization cleanup.
- Last updated: 2026-11-07 (Europe/Berlin).
- State / scope: `M-FLATPAK-PAGES-20261107` complete. The signed repository is
  live at <https://voltkraft.github.io/immich-folder-watch/>.
- Implementation revision: `48e6be14ccf508385c4b1796842010c09e2d1fb4`, pushed to
  `main`; product version and published bundle inputs remain `2.11.3`.
- Latest verified result: [Pages workflow 42412670753](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42412670753)
  succeeded. Both live descriptors work, and isolated Flatpak clients downloaded
  both complete architecture refs with commit and summary verification enabled.
- Authorization / execution: The user explicitly approved the signing-key upload,
  push and Pages activation on 2026-11-07 after the initial automatic approval
  rejection. The secret and fingerprint variable are configured, Pages uses
  Actions with HTTPS, and its environment allows branch `main` and tags `v*`.
- Next concrete action: No remaining distribution setup. Future stable releases
  dispatch the repository workflow automatically. Preserve the signing-key backup;
  select any subsequent product milestone separately.
- Required input: None.

## Historical distribution Goal reference

- Goal requested for this assignment: No. No Goal was started.
- Actual Goal state in another chat: Not inspected; this document neither activates
  nor transfers a run. Query actual Goal controls if a continuation refers to one.
- Selected Goal milestone / criteria snapshot / budget: Not applicable.

## Progress and evidence

| Milestone / criteria | Status | Evidence / remaining work |
| --- | --- | --- |
| `M-TEMPLATE-MIGRATION-20261016`, `TM-AC01` through `TM-AC04` | Verified | Guarded apply and preservation/static checks passed; see historical validation record and local recovery bundle |
| `M-FLATPAK-PAGES-20261107`, `FP-AC01`/`02`/`03`/`05` | Verified | Implementation, real signed bundles, regression tests, review and docs complete |
| `M-FLATPAK-PAGES-20261107`, `FP-AC04` | Verified | Explicitly authorized setup and Pages deployment succeeded; live descriptors, both architecture downloads and signature verification passed |

## Flatpak distribution validation (2026-11-07)

| Check | Result / evidence | Limits |
| --- | --- | --- |
| Existing release inputs | GitHub API confirmed stable `v2.11.3`; x64 bundle 34,198,880 bytes, ARM64 bundle 30,983,120 bytes | Existing release assets were read/downloaded, not changed |
| Real repository generation | Both bundles imported and signed with fingerprint `4ED65AC1C14D559C721C7A8B44B33451708EAD7D`; complete site is about 87 MiB on disk at ignored `artifacts/flatpak-pages-preview/` | Local staging only; no Pages deployment |
| Real client discovery | Isolated `flatpak remote-add` with public key and `remote-info` resolved x86_64 commit `bdcfdb3e896ca6be8c9d0b93e5947884711e2c56da1da3a6cecbfcbe89200bcf` and aarch64 commit `86250534e754a0fa6c2d0ab1236bf87e862599416f0871d979e424ced402e30b` | No installation in the real user profile, runtime download or app execution |
| Python tooling tests | `python3 -m unittest discover -s tools/tests -p 'test_*.py' -v`: 90 passed, including seven new repository tests | Initial sandbox run failed because gpg-agent sockets were denied; rerun with approved isolated local execution passed |
| Repository integration regression checks | Signed multiarchitecture import, updates after complete repo replacement, unsigned-summary rejection, `.flatpakref` client consumption, malformed input/branch and size-limit rejection all passed | Synthetic fixture updates; real app update across published Pages versions not yet observed |
| Workflows and review | All workflow YAML parses; actionlint passed for all workflows; independent read-only review found no actionable defects; `git diff --check` passed | Pages workflow succeeded; environment permits `main` and release tags `v*` |
| New action licenses | Official upstream MIT licenses verified for configure-pages, upload-pages-artifact and deploy-pages | CI-only additions; no application dependencies changed |
| Remote activation | Completed after explicit consent: `FLATPAK_GPG_PRIVATE_KEY` Actions secret, matching `FLATPAK_GPG_KEY_ID` variable, Pages `build_type=workflow`, HTTPS enforced, environment branch `main` / tag `v*` | Private key never printed or committed; previous rejection is resolved |
| Pages publication | Build and deployment both succeeded in [run 42412670753](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42412670753) from `48e6be1` | Publishes existing `v2.11.3` assets; no product release or tag was created |
| Live HTTPS endpoints | HTTP 200 for index, `.flatpakrepo`, `.flatpakref`, public key, repo config, summary and summary signature | Evidence saved locally in ignored `artifacts/flatpak-pages-live-verification.json` |
| Live client verification | Fresh isolated `.flatpakrepo` client resolves both expected commits; a separate `.flatpakref` client downloads complete x86_64 and aarch64 apps from Pages, with `gpg-verify=true` and `gpg-verify-summary=true` | Used `--no-deps --no-related --no-deploy`; no real-user installation, runtime download or application execution; future-version update remains covered by the local integration regression test |
| GitHub packaging CI | `Lint Flatpak packaging` passed in [run 42412671037](https://github.com/VoltKraft/immich-folder-watch/actions/runs/42412671037), including repository tests | Broader application tests and native candidate builds were still running at handoff; no application code changed |
| Local application/desktop/Immich tests | Not run | Distribution-only change; live distribution was verified without application execution |

## Historical migration validation record

| Check | Result / evidence | Limits |
| --- | --- | --- |
| Initial Git state | Clean at migration baseline `3d41ef56b524b7acfa11559859fc0c7dab0daa73`; inspected with `git --no-optional-locks -C <repository> status --porcelain=v2 --branch --untracked-files=all` and both working/staged diffs | Local refs only; no fetch |
| Old agent provenance | All 37 old `.codex` tracked files match template commit `fe6db7f7e7e65f076b5dc0706fc6d46eba6de14b` | Confirms no target-specific profile customizations |
| Applied Markdown links, TOML, scoped diff, content preservation | Passed: 11 Markdown files, 90 local links/anchors, 35 TOML files / 34 roles; 298 unaffected original files retain identical SHA-256 hashes. Reports: local `inspection-after.json` and `integrity.json` in the recovery bundle. | Static checks; ignored artifacts, nested checkouts, and runtime data are outside the content manifest |
| Application builds/tests, packaging, desktop checks, live Immich | Not run for this documentation/configuration-only assignment | No runtime, UI, sync, installer, or service validation implied |
| Existing QA reports | Retained as historical evidence at their original revisions | Migration does not renew their sign-offs or fill blank acceptance rows |

## Open questions and blockers

| ID | Question / missing prerequisite | Impact and next action |
| --- | --- | --- |
| IFW-Q01 | Resolved: GitHub Pages Flatpak distribution selected on 2026-11-07. | See `M-FLATPAK-PAGES-20261107`. |
| IFW-Q04 | Resolved: explicit user consent received; secret upload, push, Pages activation and live validation completed. | No remaining activation blocker. |
| IFW-Q02 | Older README/architecture summaries call Flatpak tray support disabled, while detailed architecture, parity notes, and later changelog describe restricted tray integration. Some QA labels also predate current modes. | Pre-existing documentation discrepancy, outside this migration. Reconcile against code and actual desktop evidence in a separately selected task; do not infer runtime behavior from either summary. |
| IFW-Q03 | Native desktop acceptance and actual Flathub publication are not established by the inspected historical preparation record. | Keep the existing QA boundaries; verify only when the corresponding task and environment are authorized. |

## Completion and next handoff

- Historical workflow migration is complete at `4afa9f4`; recovery evidence remains
  in [the migration record](template-migration.md).
- `FP-AC01` through `FP-AC05` are complete; local and live evidence is recorded above.
- Deliverables: Repository generator/tests, Pages workflow and release dispatch,
  public signing key, installation/migration/operations documentation and CI wiring.
- Private recovery key: ignored `artifacts/flatpak-signing/private-key.asc`, mode
  0600 inside a mode-0700 directory. Public key only is included in Git.
- Checkpoint: Implementation `48e6be1` is published; this completion record and
  installation-document updates are saved in a separate documentation checkpoint,
  whose hash is recorded in the chat handoff. No version/tag change.
