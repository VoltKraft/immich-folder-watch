# Running the Rust desktop prototype

This guide covers Windows x64 and Linux x64 with GNOME. The Rust builds
for **Windows ARM64 and Linux ARM64 are experimental**. Their
[release requirement](../project.md#rust-release-targets) is a successful
package build. Desktop operation, synchronization and upgrades may be untested.

Use a disposable account, synthetic photos and an isolated Immich server.
Read the full build commit from your local build receipt or private
Actions run. Look it up in the
[private package list](https://github.com/VoltKraft/immich-folder-watch/blob/rewrite/rust/docs/rust/candidate-artifacts.md).
The list and the [native checklist](https://github.com/VoltKraft/immich-folder-watch/blob/rewrite/rust/docs/rust/candidate-checks.md)
change as testing progresses and may still describe an earlier build.
Match the full commit, platform and architecture to your build.
Compare the SHA-256 of each downloaded Actions ZIP
with that run's artifact digest before extracting it into its own directory.
For the portable app, extract the inner program archive, check that
`REVISION.txt` matches the build commit and verify the files against
`SHA256SUMS`. Keep all the files together.

Start the app as your normal user.
On Linux x64, run `./immich-folder-watch`. On Windows x64, double-click
`Start-Immich-Folder-Watch.exe`. Keep the starter, editor and worker together.
The Windows local trial uses Server 2025 Desktop Experience. The Linux
desktop uses Vulkan and has been exercised in a native x64 GNOME Wayland
session. Each platform archive includes the third-party notices. Current packages
include an inventory of their executable hashes, compiled dependencies and
embedded fonts in `third-party-notices.zip/portable.spdx.json`. For an existing installation,
see [updating the portable app in a new directory](#update-a-portable-installation).

Open `NOTICE.txt` inside `third-party-notices.zip` for additional source
credits. The Linux editor uses Wayland bindings generated from KDE Plasma
protocol definitions, including KWin blur (© 2015 Martin Gräßlin and Marco
Martin). The protocol and its use here are covered by the GNU Lesser
General Public License, version 2.1 or later. See
`crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt`
inside the notice archive. New Flatpak builds also provide plain copies
of `NOTICE.txt`, `LGPL-2.1-or-later.txt` and `GPL-3.0.txt` in
`/app/share/licenses/io.github.voltkraft.immich-folder-watch/` inside
the sandbox.

## Find the matching build inputs

For local Windows builds on x86-64 Linux, use the
[offline build procedure](../../tools/rust-qa/prototype/msi/linux/README.md#build-from-cached-inputs).
Keep the full Git history, matching source archives, Rust toolchain,
LLVM-MinGW inputs and locked Rust MSI and CAB writer dependencies
together. Use a fresh checkout and output directory for each target.

For private Actions builds, use the same run and replace `<sha>`
with its full build commit. Check the ZIP digest before extracting.
Keep these QA inputs private. If the matching files or instructions
are unavailable, record the gap with the operator before proceeding.

- Linux uses `rust-linux-inputs-x86_64-<sha>` or
  `rust-linux-inputs-aarch64-experimental-<sha>`. These contain
  `candidate/project.pack` and `candidate/originals.tar`. Follow the
  [native build procedure](../../tools/rust-qa/prototype/flatpak/README.md)
  with the matching compiler and native packages. For x64 see the
  [native relink example](../../tools/rust-qa/prototype/offline/native-relink.md).
  Check the example's revision before using its archive or hashes.
  Only a separate Ubuntu kit with `kit.json` and a verified build
  directory supports the [standalone relink commands](../../tools/rust-qa/prototype/offline/README.md#relink-the-desktop-with-changed-library-sources).
- For new Windows builds on both architectures first verify
  `windows-project-sources-<sha>` using the [project recovery procedure](../../tools/rust-qa/prototype/offline/candidate-project.md).
  Check availability of the matching third-party sources separately.
  Windows x64 also uses `windows-x64-sources-<sha>`. Follow the
  [MSI input list](../../tools/rust-qa/prototype/msi/README.md)
  for the matching support, compiler and payload files.
  Preserve the build and installation scripts with the sources.

## Test the installed packages

The local GNOME x64 Flatpak uses the same application ID as the shipping
.NET Flatpak and runs the Rust editor and worker inside the sandbox. Use
a fresh GNOME test account or VM with Freedesktop Platform 26.08 for this
package. Choose test folders through the Documents portal. See the
[local Flatpak procedure](../../tools/rust-qa/prototype/flatpak/README.md)
for installation, updates and removal.

If the activity log reports missing shared file locks, quit the app and
grant the Flatpak access to [only the test folder](../../tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder).
Reopen **Folders**, enable **Edit folder path manually** and enter the
absolute path to that folder. Choose **Save and apply**. If the folder
already has a transfer history, keep the portal grant available and
change only this path. See [how to keep existing transfers](#keep-existing-transfers-after-a-folder-grant).

On a private Windows x64 test system you can also install the local Rust
MSI and open **Immich Folder Watch Rust Prototype** from the Start menu.
Quit the application before an MSI update. Turn off login startup before
removing the installed app, or open its portable replacement once with the
same profile. The package uses its own product family. In the verified
`private-rust-msi` download, check `prototype.msi`, `companion.zip` and
`build.json` against the enclosed `SHA256SUMS` before following the
[MSI test instructions](../../tools/rust-qa/prototype/msi/README.md).

The Windows editor and worker use the Universal CRT supplied by Windows.
The starter checks that both files are present and opens the editor under
your account. You do not need to install the Visual C++ Redistributable
for this build. If either file is missing, verify the archive and extract
the entire package again. Keep the LLVM and MinGW-w64 notices in
`third-party-notices.zip` with the programs.

Older Windows builds, including `0caf8165`, still need the matching
[Microsoft Visual C++ v14 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/).
Follow the guide packaged with the older build when testing an upgrade.
Never mix files from the two builds.

On first launch the desktop offers to import settings and sync history if it finds
the installed .NET application’s profile. A fresh account opens a separate
per-user prototype profile. After an import, the desktop opens the registered copy.
To select another location, pass `--profile DIRECTORY` to the desktop. Choose
a new directory beneath a private user directory, or an empty directory with
owner-only access on Linux. The application keeps its settings and SQLite
database in `active` and its backups in the sibling `backups` directory.
The installed application's data directory and its subdirectories are reserved,
even before the first .NET launch. If the editor asks for a separate prototype
profile, choose a sibling directory or start with the default profile.

Keep watched folders separate from application data, even for upload-only
folders. The worker refuses a folder containing a known profile or inside
one, including the installed application's directories, the active profile,
the default Rust location and registered imports it can identify. If an
older configuration fails this check, change the folder in the editor and
save again. Keep any unregistered copies and offline backups outside your
media tree too.

During an import the worker reserves directory names of the form
`ifw-import-<number>-<number>`. Use a different name for media folders
and albums. The worker also protects directories containing
`prototype-v1` together with `active` or `backups`. If monitoring stops
after a new profile appears, keep its files together. Choose a separate
media location, review pending uploads, apply the change and restart
monitoring. Never delete a profile marker to resume a transfer.

Overview shows the saved server and folder count while you edit. To discard
a draft while monitoring, choose **Stop watching and reload saved profile**.
**Keep editing** leaves the watcher and draft intact. Confirming the reload
pauses monitoring until you start it again.

If the first launch stops while creating a fresh profile, reopen the same
directory. The worker resumes when it can identify the original files and
directories. Some filesystems cannot distinguish a recreated file after
restart. Older builds could also leave files without recording which setup
created them. If the app asks for an empty directory, keep the existing one and use
`--profile` to choose another private location. An installed .NET profile
with transfer history has its own [import procedure](#switch-from-the-installed-net-application).

1. Open Connection and enter the server API URL, including its final `/api`,
   and the test account's API key. For HTTPS, use the hostname on the server
   certificate, for example `https://photos.example.test/api`. The app uses
   the operating system's certificate trust. Leave **Allow an unencrypted
   HTTP connection** off when using HTTPS. If your test server uses a private
   certificate authority, verify its issuer and hostname. Once the issuer is
   trusted on the machine, retry **Save and apply** in the same open editor.
   For a direct IPv6 link-local connection on Linux, select the interface that
   reaches the server. You can use its name, as in `https://[fe80::a%enp1s0]/api`,
   or its numeric index, as in `https://[fe80::a%3]/api`. Enter a single
   literal percent sign before the index. The index is local to this system.
   For HTTPS the certificate must cover the IP address. On Windows a DNS
   name or routable address has native test coverage. The numeric link-local
   form still awaits a Windows network test.
   After reopening an existing profile, leave
   the replacement field empty and choose **Show API key** to see the saved
   key for the displayed connection. **Copy saved API key** copies it to
   your clipboard. Uncheck **Show API key** or leave Connection to hide it.
   When changing the API URL, enter the key for that address before
   checking or saving it. The app ignores surrounding spaces and trailing
   slashes when comparing addresses. A change to the API path on the same
   host also requires a key.
   To change the key, type a replacement in the editable field. You can
   show that draft separately before saving. Viewing a key leaves the
   saved settings and transfer history intact. If the saved settings have
   changed since the editor loaded them, reload the profile. While monitoring,
   **Stop watching and reload saved profile** finishes the current scan and
   leaves monitoring paused. Review the connection before starting it again.
   If the saved folders have been reordered, **Folders** keeps the path you
   were editing selected. If that path was removed, the editor selects a
   neighboring row and discards any pending folder choice for the removed path.
   To stop watching one folder, select it on **Folders**, choose
   **Remove from watched folders** and confirm with **Remove folder**.
   **Keep folder** cancels the edit. The current watcher keeps its saved
   settings until you choose **Save and apply**. Existing local and Immich
   originals and the account's transfer history are retained. The next
   folder has its own text undo history. To pause monitoring of every
   folder, use **Stop watching** on Overview. Applying a configuration
   requires at least one watched folder.
2. Open Folders, add the private media directory, select its extensions and
   choose a mode. For a new upload folder, choosing or entering the local
   path suggests its final folder name as the Immich album. For example,
   choosing a folder named `Camera` fills in **Camera**. Edit the album to
   choose another name, or clear it to upload without an album. Switching the
   new folder to bidirectional sync clears an untouched suggestion. Your
   explicitly entered and previously saved album names are preserved.
   A newly added upload folder watches its top level. Select
   **Include subfolders** to upload files in nested folders as well. In
   bidirectional mode, a named album syncs with the top level of the
   selected folder. With the album field empty, each album maps to a
   subfolder and unassigned media syncs at the top level. If the named
   album is missing, Overview identifies it. Choose an existing album,
   clear the name to mirror the library, or add a new local photo to create
   the named album on upload. Previously synchronized photos stay on disk.
   The watcher clears the notice when it finds the album again. The editor shows
   the applicable layout and retains the recursion preference for upload
   mode. On Linux, **Excluded folders** also applies to names containing a
   literal backslash in the selected folder. For example, an imported
   exclusion for `Private` matches a Linux file named `Private\inside.jpg`.
   You can inspect and edit these rules under **File filters**.
   Save keeps an offline draft on disk. Apply first checks the
   edited connection and required permissions and keeps the previous settings
   if a required permission fails. To inspect permissions before saving, select
   **Check edited connection** and expand **Last permission check**. Each row
   identifies the operation, explains the result and says whether the current
   folders require that permission. For example, an account that cannot
   update albums can still upload to a folder without an album. The same
   denial blocks applying a bidirectional album configuration.
   If any upload folder deletes local files after upload, **Save and apply**
   also requires `asset.read` and `asset.download` so the worker can verify
   the original on Immich. This option needs no permission to trash assets.
   You can continue editing during this check. Changing the server URL, replacement key,
   HTTP setting or the permissions required by your folders clears the
   result. Run the check again for the new settings. The current watcher
   continues with its saved settings. **Save and apply** shows the result
   of its own check. **Check saved connection** tests the server, key and
   permissions even when a watched drive is disconnected. Reconnect the
   drive before applying folder settings or scanning it.
3. For `uploadNew`, wait for monitoring to start on the overview, then add a
   test photo. **Start watching** resumes a paused session. For `uploadAll`,
   place the photo in the folder before monitoring begins. For `sync`, add a
   second test photo to the selected album in Immich while monitoring and
   check that its original appears locally.
   **Upload all** also accepts large existing photo folders. The worker
   checks the whole folder before choosing the first batch, including when
   the extension filter excludes most files. On a large folder the first
   upload can therefore take longer. On reopening a large existing profile
   the worker checks saved mappings in pages.
4. Confirm the upload in the test account, stop the worker and reopen the
   application with the same profile. The watch list and last successful
   transfer time come from the saved settings and account history.

You can use all three modes in the same profile. **Stop watching** pauses
every folder. When you select **Start watching** or reopen the desktop,
the next scan handles photos that arrived during the pause according to
each folder's saved mode.

| Folder mode | What happens after the pause |
| --- | --- |
| Upload all files | Uploads a new local photo that arrived during the pause. |
| Upload new files | Leaves that photo on disk. A photo added after monitoring starts is uploaded. |
| Bidirectional sync with a named album | Downloads a new original added to that album during the pause. |

**Last scan** in Overview shows the counts reported by the worker.
Changing the display language also updates the last scan, the current
scan status and earlier scan counts in the desktop activity log. You can
check them while monitoring is paused, before saving the new settings.
Saving a new settings revision clears the previous scan from Overview.
The stored worker history remains unchanged.

A manual scan reports completion only after the worker finishes successfully.
If files are still pending at the deadline, check **Sync error** in Overview.
You can change languages to read the same error and the earlier permission
results without starting another scan.

While monitoring, the application shows waiting uploads in Overview. In
Settings, **Files per batch** sets how many ready photos trigger an early
upload. A smaller group waits for the **Upload batch interval (seconds)**.
For example, with three files per batch and a 16-second interval, three
ready photos can upload immediately. A single photo can wait until the
interval expires. For a folder with periodic scanning only, the watcher
first discovers arrivals on its next local scan. **Scan once** processes
ready photos on demand.

The worker saves a completed transfer's file mapping and account time in
one SQLite transaction. If a mapping cannot be saved, the previous transfer
time stays visible. On a later upload attempt Immich can recognize the
original and return its existing asset ID. The worker can then finish the
local record without adding a second photo to the album.

When reopening a bidirectional folder, the worker can find the photo
both on disk and in the remote album before a local record exists. It
reads the server original and compares the bytes. A match links the existing
file to that asset ID and preserves the previous successful transfer time.

Under **Folders → File filters**, separate extensions, excluded folders or
excluded filenames with a new line, comma or semicolon. For example, entering
`private.jpg;passport.jpg` under **Excluded filenames** excludes both files.
The editor preserves existing list entries until you change that field.
If you entered several patterns on one line in an older Rust prototype,
edit that field and save again. You can put each pattern on its own line
to check the corrected list when you reopen the folder.

The filename and directory exclusions use the same wildcard
rules as the .NET application. For example, `??.jpg` excludes both `ab.jpg`
and `🦊.jpg`. The fox uses two UTF-16 code units, and each question mark
matches one unit. A directory rule such as `Trips/??` also excludes photos
in `Trips/🦊`.

If a recursive `uploadAll` folder and another `uploadAll` folder both select
the same photo, the first eligible folder in the list uploads it once.
Each folder still applies its own extension and exclusion rules. On the next
scan the worker can add the same asset to the other folder’s album. If either
eligible folder keeps local originals, the photo stays on disk.
When both folders request deletion, a fresh upload that is removed on its
first pass goes to the first folder's album. If a file matches a recorded
upload's size and modification time, the cleanup attempt uploads the current
file again. It uses the returned ID to reconcile the overlapping albums. A
refused assignment keeps the file on disk. A replacement can therefore have
its own album membership while the earlier photo keeps its existing memberships.

With **Delete after upload**, close editors that still have the photo open
for writing. The worker records the upload, keeps the file and retries
after it can exclude writers. It verifies the current bytes again before
deleting anything. On Linux a FUSE mount, including a Documents portal
path, can hide writers on the underlying file. The worker keeps that file
and reports the reason. Turn off deletion or select a
[directly accessible test folder](../../tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder).
Changing a saved folder path can cause another transfer.

For new uploads awaiting cleanup, the private profile keeps a digest
of the confirmed contents and a reference to the exact upload mapping.
If you turn off deletion, the worker can recognize an edit even when
the size and modification time stayed the same. An existing file at
the start of **Upload new** still belongs to the initial baseline.
Earlier versions did not save this digest. Keep a separate copy of
any edits made while cleanup was pending in an older version.

Older Rust prototypes could record the photo under both folders. After an edit,
the worker keeps both original SQLite rows and updates them together when their
asset IDs, sizes and modification times agree. It keeps the local original
when two historical mappings exist, even if both folders request deletion.
Conflicting histories require inspection and leave the photo in place.

The worker keeps a private queue for `uploadNew` files it has already observed.
Large folders may take time to open. The worker first records which matching
files were already present. Folders with more than 100,000 entries also receive
new arrivals, including when most entries are excluded by the folder's filters.
When you stop watching or quit normally, it checks those folders once more
and saves files that arrived since the last scan. Leave the folders accessible
until the watcher stops. If a folder is unavailable, the worker reports its
path and saves the verified work from the other folders. A process killed
before the final check can miss a recent arrival.

On Linux desktops that announce logout through the session portal, the
editor requests this final check as soon as the desktop asks to end the
session. Cancelling logout resumes a running watcher and leaves a paused
watcher paused. The desktop allows only a brief response period. For a
large folder or a slow transfer, use **Quit** and wait for the worker to
finish before signing out.

If you quit with transfers pending, open the same prototype profile with the same
account and folder settings to resume. This also applies after a temporary upload
failure. Saving the same extensions, excluded filenames or excluded directories
in a different order preserves queued photos. Saving a different album, account
or file selection retires the affected queue, even if you change the settings
back before starting the watcher. This includes queued photos left by an older
Rust prototype when switching away from an account or a folder. A photo
added while the worker is stopped counts as an existing file
when it next starts. A file replaced during downtime does not inherit the previous file's
queued upload. The local queue stays with the profile when you export a
YAML and SQLite recovery copy.

If an older Rust prototype stopped in the middle of saving new folder filters,
the new worker can recover uploads still recorded under the previous filters.
Some older saves had already rewritten a queue entry before stopping and
left no record tying it to that save. Such a photo stays on disk. To send it
deliberately, start watching an empty **Upload new files** folder with the
intended album, then copy the selected photo into that folder.

Opening a configured profile starts monitoring. A fresh profile stays idle.
To change folders or the connection while monitoring, edit the draft and select
Save and apply. The existing watcher continues during the initial access check.
After a successful check the watcher finishes its current scan. The editor checks
access again under the profile lock, saves the draft and starts monitoring with
the saved revision. If this second check fails, it resumes with the previous
saved revision and keeps the draft for correction. A failed restart appears
in the editor. Use Stop watching on the overview to pause for the rest of
the session. Overview shows the local time of the latest background connection
check. If it failed, the diagnosis includes the failing API route and an HTTP
status or network error. A successful check clears that diagnosis, even when
logging is disabled. Offline Save is available while paused. The overview shows
the completed scan totals. A failed download stays pending for the next scan.

When you pause while a saved connection check is running, you can
restart monitoring immediately. **Scan once** becomes available when
that check finishes. It uses the saved settings shown in the editor. If another
process has saved different settings, the scan stops before it contacts
Immich or starts synchronization. Choose **Reload saved profile**, review
the connection and folders, then choose **Scan once** again.

Choose a media folder outside the prototype profile. The worker refuses a
source containing the profile or located inside it. Saving retains the
original settings in the private backup directory. An interrupted Save records the
identities and checksums of the original, replacement and private backup.
On restart the worker can keep the original or confirm the completed write.
A foreign file or an older interruption without a matching receipt requires
inspection before further edits. If another editor replaces
the settings while the connection is being checked, reload the draft.

For two-way sync, choose `sync` and enter an album name to synchronize a flat
folder with that album. Leave the album name empty to map immediate
subdirectories to albums and root media to unassigned assets. Start watching
to pick up subsequent edits. During a media transfer the overview shows the
direction, filename and the number of files processed in the current operation.
The count spans batches. The final scan totals count completed transfers.
**Oldest first** and **Newest first** sort pending uploads across folders by
the file modification time when each upload entered the queue. Photos with
the same time keep their queue order. Editing a photo that is still queued
keeps its place once the new contents settle. If the file keeps changing,
the watcher can send other ready photos while it waits.
New first attempts take priority over eligible retries. A running transfer
finishes before the watcher starts another.

The worker keeps a local SQLite record of the
asset ID and transfer history. If the remote inventory fails partway through,
it preserves files and mappings. A scan with an incomplete sync inventory
also pauses folders with deletion after upload enabled. Their inboxes resume
when synchronization can establish ownership again. With deletion after upload
enabled for an upload folder, the worker requests the original by its returned
asset ID after the upload and any album assignment. It verifies that the
asset is active and compares the server bytes with the local file before
removing it. This reads the original back over the network and requires
permission to read and download the asset. If verification fails, the
inbox file stays in place and the activity report explains the failure.
If the upload was recorded and local removal fails, the overview shows
the successful transfer time and the file error. Restore write access
to the folder or close the program holding the file open. The running
watcher retries automatically. It uploads the file currently at that path
and checks the original again before removal. Immich can return the same
asset ID when it receives the same photo. **Scan once** reports the error
and finishes. Choose **Start watching** for automatic retries.
Use completed synthetic files in that folder. On Linux the worker needs a
read lease to exclude writers during removal. Close the file in the program
that creates it. On FUSE, including Documents portal mounts, the worker
keeps the original because it cannot exclude writers on the backing file.
Use a directly accessible folder or turn off **Delete after upload**.

Across sync folders the
selected transfer order and download batch size apply to the combined list.
If Immich lists a photo but cannot deliver its original, the activity log
shows the failure. The watcher downloads other originals before retrying
the failed one, including when the batch size is one. When several
originals are unavailable, each gets a turn on later scans. Restoring
access on the server lets the running watcher finish the download.

The worker keeps 1 GiB free on the watched folder's drive. If a download
would use that space, Overview names the file and shows the reserve. You
can leave the watcher running while you free space. It discards the partial
copy and checks the destination about every ten seconds. Other folders
can still upload and download photos, even with a batch size of one.
If an original ran out of room partway through, the watcher remembers how
many bytes it needed. Once the drive has at least 1 GiB free, it can also
retry after a minute in case the server now has a smaller original.
The file appears in transfer history when the download finishes.

If two photos in an album have the same filename, an empty mirror downloads
one of them under that name. **Oldest first** or **Newest first** selects the
photo by its creation time, falling back to its modification time. Dated
photos come first. A tie uses the order returned by Immich. Both originals
stay in the album. Once the worker has recorded the local copy, changing the
sort order or restarting the application keeps it linked to the same photo.
If the selected download fails, the worker retries it on a later scan.
When Immich returns a date without a UTC offset, the worker interprets it
in the computer's local time zone for that date. Dates ending in `Z` or
an explicit offset keep their stated instant. On Linux the file's modification
time represents the original creation date. On Windows the worker can store
the original creation and modification dates separately.
If an unrelated local file already occupies the name, the worker keeps it
and reports the conflict in the activity log.
If the linked photo later leaves the album while another original has the
same name, the local copy and its existing mapping stay in place. The activity
log reports the ambiguous destination.

When two Immich albums map to the same subfolder, the activity log names the
conflicting directory. Photos in other albums and unassigned photos in the
root keep synchronizing in both directions. Local files in the conflicting
directory stay in place. The worker defers deletions and album renames while
the inventory is ambiguous. Give the albums distinct directory names in
Immich to resume synchronization on the next scan. A source configured with
one explicit album name must have a unique match.

On Linux, the albums `Family\2026` and `Family_2026` use two separate
directories. Each can hold its own `photo.jpg`. A forward slash in an
album title still becomes an underscore. On Windows, both separators
become underscores. If two titles conflict on Windows, rename one album
in Immich so its local directory is unique.

When opening a Linux mirror created by an earlier Rust prototype, the
worker looks for photos it previously saved under the underscore name.
Before renaming that directory, it verifies the saved mappings, local
files, Immich originals and their album memberships. The migration keeps
the original directory, files and transfer history. A mirror imported
from .NET can already have both correctly named directories.

In a whole-library mirror, a remote album with a reserved directory name
can also be skipped. For example, an album called `.ifw-internal-test`
cannot become a local media folder. Other albums and unassigned photos can
still download. The worker keeps existing copies and defers deletions
while the inventory is incomplete. If a previously synchronized album was
renamed, restoring its original title in Immich lets the watcher reopen
the corresponding folder and catch up on pending photos.

In a large two-way folder, keep the watcher running while renaming a photo.
For files beyond the first 256 open observations, the worker can update the
existing mapping when a photo stays in its original folder and album. On
Linux this uses the file and parent generations reported by ext, Btrfs or
tmpfs. On local Windows NTFS the photo must be directly in the watched root
and the watcher must see an unambiguous old and new name. The worker reads
back the active Immich original before committing the new local name.
An uncertain match, conflicting sources or multiple albums can leave the
old mapping in place. Check the activity log for the affected filename.

If you remove a photo from a named Immich album while the application
is closed, the next start can move its local copy into recovery. The
worker must previously have seen the photo in that exact album and saved
its file identity in the private Rust profile. It verifies the current
album, the file identity and the original bytes before moving the copy.
The same recovery operation applies while the watcher is running, including
photos beyond its first 256 open files on Linux and local Windows NTFS.

An existing .NET profile or older Rust profile can acquire this evidence
by synchronizing while the photo is still in the album. If the photo had
already left the album, the local copy stays in place. On Windows the
cross-restart check uses local NTFS. On Linux it uses the native file
generation on tmpfs, ext and Btrfs, or an available creation time on those
filesystems and XFS, together with the file identity and change time.
On other filesystems the running watcher can still observe membership
changes. A replacement file or a new album with the same name needs a
fresh observation.
After a confirmed removal, the worker retains the file under its original name in
`.ifw-internal-album-removals/<generation>/` next to its previous location.
The prototype keeps these recovery files until you remove them yourself.
In GNOME Files press Ctrl+H to show the folder. In Windows Explorer you
can enter its path in the address bar. To recover a photo, copy it to a
folder outside the watch sources. Restoring it directly inside a watched
folder can schedule another upload. The asset and its other album memberships
remain in Immich.

If the worker closes unexpectedly while moving a removed album member,
restart with the same profile. It uses a private removal record to locate
the original, completes the move if the album still excludes the photo
and preserves edits already made to the recovery copy. If another client
adds the photo back after the local move, the mirror can download a fresh
copy after the two-minute removal interval.

If the photo rejoins the album before the move, the worker compares
the public file with the original recorded at the start of recovery.
An edit with the old size and modification time can still differ.
If you see `local original changed during album recovery`, stop watching
and save a copy of the edit outside every watch folder before comparing
it with the Immich original. The worker keeps both versions. Replacing
the file with another copy also changes its identity and cannot resolve
the pending move.

Before starting, reconnect the original disk at the configured path.
If a drive or mount changes during the initial backup, the worker keeps
the original directory handle and refuses the replacement. On restart
an existing membership for the same folder settings can also identify
a conflicting directory. If you see `configured watch root changed identity`,
stop monitoring, verify the disk and folder, then restart with the original
directory. Without an earlier membership record the worker cannot tell
that a different folder already occupied the path before startup.

When upgrading from `5ec834d`, keep the entire private Rust profile,
including its backups. The worker can recover an interrupted move when an
earlier checkpoint and the recorded membership identify the same original.
If it reports a conflict at the old filename, keep that file and inspect
the recovery folder before moving either copy.

If the worker stopped during a database write, reopen the desktop with the
complete private profile. When SQLite needs to roll back changed pages, the
editor can show the saved settings while its worker recovers the transfer
history. The worker first recovers a separate copy and saves that committed
state with the original YAML. It also keeps the interrupted database and
journal in `backups/ifw-rollback-<sequence>/original.db` and
`original.journal`. Before synchronization resumes it compares the live
recovery with the saved copy, including the row IDs. The last successful
sync then shows the recovered account time. If startup reports
`the database journal requires inspection`, keep the database and journal
together. An active SQLite writer must close before a retry.

If recovery runs out of disk space, free space on the profile volume and
reopen the application with the same profile. A complete recovery
generation may already be available in `backups`. The worker keeps it
when the subsequent copy of the interrupted database or journal fails.

A file edited since download or an album first seen after
restart needs a fresh observation. A separate upload inbox or a source
mapping subfolders to albums can participate in the same profile. The worker
checks whether those folders can reach the same local file. If another
source can reach it, or a source crosses an unverified volume, the local
copy stays in place. The same applies when a folder is inaccessible or the
combined check of other sources exceeds 100,000 entries.

The Settings page controls the application language, log settings and login
startup. The editor recognizes English and German preferences imported from
.NET regardless of their capitalization. Opening Settings preserves the
stored preference. **System default** follows the operating system's display
language. Enabling **Start in background at login** registers the selected
profile in your GNOME autostart directory or Windows Startup folder.

The private GNOME Flatpak from `1311dc8c` remembers one login profile per
user. To change it, open the desired profile and enable **Start in
background at login** in Settings. After updating from a Flatpak that
saved this setting separately for each profile, you may see **Use this
profile at login**. Choose it in the profile you want GNOME to open.
The next login uses that profile even when its directory contains spaces.

The header shows the running Rust editor's version. Packaged editors also
show the first twelve characters of their source commit. You can read the
label offline, including after moving a portable update to a new directory.
The desktop checks the project's stable GitHub release once per primary
start. Settings lets you repeat the check.
The version comparison uses the shipping 3.0.4 baseline. A newer stable
release appears as a link in the header. This feed belongs to the .NET
application. Continue to use the local archives for Rust prototype updates.

If synchronization keeps failing while the window is hidden, click the
system warning to open **Overview** in the running editor. It shows the
current error, including the affected file or folder when available.
The notification itself uses generic text. Opening it preserves unsaved
settings and leaves the watcher running. A connection or permission warning
can take you to **Connection**. On Windows, clicking a notification while
a synchronization error is active opens **Overview**. Opening the editor
from the tray keeps the tab you last used.

Connection and synchronization warnings each have their own five-minute
interval. If a folder fails and a connection check then finds a missing
permission, both warnings can appear. A watcher reports a sync warning
after two consecutive failed scans. A failed manual scan can report it
immediately. When both problems are active, select **View connection
check** on **Overview** to see the permission details. On GNOME a repeat
updates the active warning of the same kind. Dismissing it allows the next
eligible warning to appear as a new notification.

If Windows or GNOME cannot accept a notification, the editor shows
**Desktop notification could not be sent** on every page. You can reopen
the editor and continue working with your settings. Monitoring continues.
Check **Overview** for synchronization errors and **Connection** for
permission details. The delivery message clears when the system accepts
another notification. To request a completion notification yourself, stop
watching on **Overview** and choose **Scan once**.

Choose **Restart** in the tray menu to restart the watcher with its saved folders
and connection. You can do this while a connection check is running. Edits in
the open window stay available until you apply or discard them.

On Windows and X11, closing without an available tray minimizes the
editor. Restore it from the taskbar or window switcher. Activity and
Settings remain available if the tray reconnects.

Hover over the Windows tray icon to see
the saved server's connection status, the time of the last successful
transfer in UTC and the queue count. The same status is available to GNOME
extensions that display StatusNotifierItem tooltips. During a transfer the
count includes the current file. Closing
the editor keeps background monitoring active. Open the program again to show
the current session. Quit stops its worker. Open logs follows the saved settings.
If you open a profile on a different operating system, Settings shows its
native system log. On Linux, a saved Windows Event Log setting sends new
activity to the journal. On Windows, a saved Linux journal setting sends
activity to the profile's configured log directory until you save the
displayed Windows Event Log selection. Opening the profile alone
preserves its YAML. A file log selected on either platform stays selected.
On Windows, events appear in the **Immich Folder Watch** log. The worker
uses the registered **Immich Folder Watch Rust** source when available.
A portable copy can also use the existing WPF source on a machine that has
only that registration. With neither source registered, read the messages
in the profile's session log.
For file logging it opens the configured directory when available. The
Flatpak editor waits up to 20 seconds for the desktop portal to confirm
the request. If the request fails or times out, the editor warns you
and opens the session log. Relative paths use the configuration base of the running worker, including after import.
New Rust entries go to `immich-folder-watch-rust-YYYYMMDD.log` beside existing
.NET and earlier Rust logs. The date is UTC.
At the Information level, each completed upload names the local file, its
album and the Immich asset ID. A download names the asset ID and the
destination file. An upload with no album shows an empty album name. If an
upload can complete without an ID and Immich omits it, the entry shows
`n/a`. These entries appear after the worker saves the transfer.
Reopening the same profile keeps them available. An unchanged file or
a rejected mapping adds no success entry. Choose Warning or a higher
minimum level to omit these entries. The database commit precedes the
log write. A process stopped between them can retain the mapping without
the corresponding log line. Long fields are shortened in the middle.
On Windows it opens Event Viewer when the project's event source is available.
GNOME journal logging and an unavailable destination show
the internal **Session log**. Leave it open to see completed transfers from
the running worker. The latest 120 saved lines refresh about once a second
below the desktop messages. Closing the log or hiding the desktop stops
the live reader. The watcher continues with the saved settings while you
edit a draft. For a terminal view use `logs --follow` with the same profile.
Press Enter or close standard input to stop the reader.
The overview updates server reachability every 30 seconds while monitoring.
Open logs to see which Immich endpoint responded, even after restarting the
desktop. At Information level, each successful check appears along with any
warnings or errors. Failed requests identify the endpoint and HTTP status
or transport error. A missing compatibility ping route appears at Debug level.
Response bodies, API keys and configured server URLs are excluded from these entries.

For a bidirectional folder, the worker logs a warning if it cannot establish
a realtime connection or if Immich ends the subscription while monitoring
continues. The watcher still checks the album periodically. At Information
level you can see when the connection opens and when the watcher closes it
on Quit. Debug also records when an Immich change event prompts another check.

The worker supports `describe`, `logs`, `save`, `apply`, `check`, `check-draft`,
`inspect-connection`, `scan`, `watch` and `updates`. Use
`inspect-connection` for an edited URL and key before a folder is configured.
It reads a settings edit as JSON on standard input. Use the revision from
`describe` when saving. A blank or omitted `apiKey` keeps the
existing key only for the same API URL. For a different address, send an
explicit key with the draft. The worker refuses a missing key locally.
`describe` reports whether a key exists (`hasApiKey`) and whether it can be
shown (`canRevealSavedKey`). The editor uses `profileId` and `revision` to
check the selection when you ask to view the saved value.
Use `scan --expect-revision HASH` or `watch --expect-revision HASH` to run
against the selected saved revision. A plain terminal `scan` uses the settings
currently on disk.
For a saved connection check, `check --expect-revision HASH` checks the same
revision before opening a network connection. The desktop supplies this hash.
Connection reports include `urlMessage`, `apiKeyMessage`, `permissionsState`
and `permissionsMessage`. Each permission has a `message` and a `required`
flag. A warning can accompany `ok: true`. An accepted `apply` includes
its final report in `accessCheck` on the saved description. An access denial
returns the report in `accessCheck` on standard output and exits with an error.
A line containing `stop`, or closing standard input, ends a watch session.
Pass `--progress` after `scan` or `watch` for newline-delimited JSON events.
A `transfer` object identifies the in-flight request. A null value clears it
when the request ends. The scan result carries the committed totals and errors.
Add `--connection-status` to a watch after any `--progress` option to receive
a separate `serverReachable` boolean at the desktop's interval.

## Update a portable installation

1. Choose **Quit** in the running app. Leave your profile in its current directory.
2. Extract the entire new archive into the program directory you intend to keep.
3. Before signing out, open the new copy once **from that directory**. This
   updates the existing login entry for the profile you open. On Windows, double-click
   `Start-Immich-Folder-Watch.exe`. On GNOME, run `./immich-folder-watch`.
   Your default or registered imported profile opens as usual. If you normally
   pass `--profile DIRECTORY`, run the new starter or editor with the same
   argument. For example, from PowerShell in the new Windows directory, run
   `.\Start-Immich-Folder-Watch.exe --profile 'D:\IFW Profiles\Photos'`.
   In a terminal in the new GNOME directory, run
   `./immich-folder-watch --profile '/home/alex/IFW Profiles/Photos'`.
   Substitute your existing profile path, including its original capitalization.
4. Update any pinned or personal shortcut to the new program directory. When
   you keep two portable copies, opening the older one in the foreground with
   this profile can point the login entry back to that copy.

At the next sign-in, an enabled login entry starts the new copy in the
background with your existing settings and transfer history. If startup
was off, it stays off. If the old copy was still running when you opened
the update, its window may come forward. The next sign-in already points
to the new copy. To use the update immediately, choose **Quit** in the old
window and open the new copy again.

Existing shortcuts can spell the desktop options `--autostart` and
`--background` in upper or mixed case. Both start the selected profile
with the editor hidden. Opening that profile again shows the running editor.

The GNOME login entry supports spaces, quotes, percent and dollar signs,
backticks and literal backslashes in the program and profile paths.
For paths containing a dollar sign, backtick or backslash, the login entry
uses the system's `/bin/sh` and `/usr/bin/basenc` from GNU Coreutils.

## Recover a saved state after transfers

Allow space for a backup of the existing database at each worker start,
including manual scans, and for each requested checkpoint. The worker
keeps earlier generations. Keep them private and together with the profile.
An interrupted move or import may still need an older generation.

Stop watching in the desktop before starting a worker command on the same
profile. For an existing private prototype profile, use the worker from the
extracted package. On Windows its name ends in `.exe`.

```sh
./immich-folder-watch-worker --profile /path/to/test-profile scan --checkpoint
```

After a successful scan the final JSON line contains a `checkpoint` object.
Keep its decimal `sequence` string, profile ID and the SHA-256 digests for
the exact settings and database. With `watch --checkpoint`, type `stop`
and press Enter to obtain a receipt for transfers committed by that session.
The worker drains accepted writes and seals both files. Before reporting
the checkpoint, it also closes the active database. In WAL mode SQLite
must transfer the committed pages to the main database and remove both
sidecars. Close other readers before requesting the checkpoint. If a reader
blocks the close, a sealed generation can exist without a success receipt.
Keep that generation intact and retry after closing the reader.
On Linux, ordinary scans and watcher stops check the original files
through close and leave a live WAL available for the next reader.
On local NTFS, the worker finishes the WAL checkpoint on ordinary
shutdown as well. A transfer can succeed before the
worker reports an error on shutdown. Check the process exit status
as well as the transfer summary. The .NET export uses a separate copy.

Keep the profile directory under exclusive control throughout a session,
including SQLite's own close operation and any settings restart. The worker
checks the identities of the database, WAL and shared index before the
final checkpoint and again before SQLite can remove its files. The settings
handoff holds the original files by metadata handles while SQLite is
closed and checks them before reopening. If a normal stop fails, the
desktop cancels the queued restart or settings change.
If a file disappears or changes identity, preserve the complete profile
and its sealed backups for recovery. A main file separated from its WAL
can appear to be a clean database while missing recent transfers.

On Linux the private writer records a detected separation of the
WAL or shared index in `active/interrupted-wal.v1`. Stop all writers.
Preserve that record and all original files. If the originals were
moved, return them to their original names on the same filesystem.
The worker checks the identities and generations of all three files
and validates the committed WAL before resuming. Viewing the clock
does not remove the record. A byte copy cannot replace a missing
original. If the set is incomplete, the record is damaged or file
generations cannot be verified, use `restore-copy` with a known
sealed sequence and inspect the separate result before recovery.

The Linux worker checks for separation before sealing the return
backup and when leaving a session after a failed transfer or a
broken report pipe. Use a return directory only after a successful
exit and the matching export receipt. An interrupted export may
leave a copy even if the final close fails.

Keep checking the exit status. Removing files after a successful
close or a failure to create the record, for example on a full disk,
can leave no such warning on the next launch. Other readers,
including the shipping .NET application, do not enforce this record.

A private worker starting with a WAL database flushes the initial
SQLite index before accepting work. An interruption can otherwise
leave an incomplete shared index even with an empty WAL. The worker
verifies all three file identities on the profile volume before and
after the flush. It still refuses an existing incomplete or inconsistent
index. On Linux the flush covers the profile filesystem to preserve
SQLite's process locks. Other writes on that filesystem can delay
startup or cause the flush to fail. On Windows keep the private WAL
profile on local NTFS. This requirement concerns the profile location,
independently of any network media folders. The worker flushes the
WAL, the first 32 KiB of the shared index and the directory.
It follows the [Windows mapped file flush sequence](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-flushviewoffile)
with a separate view of the same file and leaves SQLite's handles open.

A file still waiting for an `uploadNew` retry is recorded in the Rust
profile's private queue.
Resuming that queue requires the original Rust profile.

```sh
./immich-folder-watch-worker --profile /path/to/test-profile restore-copy SEQUENCE
```

Replace `SEQUENCE` with the decimal value from the receipt. The command
requires the active writer to be stopped. It verifies the selected backup and
creates a new private `ifw-restored-…` directory directly under the profile.
The `restoredCopy` result includes its absolute path and both digests. Compare
them with the original receipt. The directory contains the shipping filenames
`config.yaml` and `sync-state.db`. The YAML contains the account's API key.
The export can also recover these files when the active database is missing
or damaged. The active YAML may be missing or contain malformed data. If
present, it must be a readable, single-link regular file within the worker's
size limit. The `liveSettings` field reports its condition. An unresolved
settings transaction requires inspection first.
An occupied destination is preserved. If an export stopped after reserving
the directory, inspect that directory before trying again.

Use this copy to inspect an earlier state. Your current profile, media and
Immich account retain their later changes. Switching an installed application
to an older, writable synchronization state requires a separate handover.

## Inspect a .NET test profile

To see which files are present before a handover, explicitly select the
directory containing the shipping settings. On Windows use the worker with
the `.exe` extension.

```sh
./immich-folder-watch-worker inspect-legacy "/path/to/synthetic .NET profile"
```

`settings.status` reports whether the YAML decoded successfully, contained
invalid text, was malformed or was missing. A decoded document includes its
folder count. `occupiedNames` lists the observed settings, database and
SQLite companion names. An active writer can change this list. The command
reads the settings in place, leaves SQLite closed and omits the server URL,
API key and folder paths. It can also inspect a directory returned by
`restore-copy`. Starting a writer on an installed profile still requires an
exclusive handover and a consistent backup.

## Switch from the installed Windows 1.6.3 service

The Windows x64 prototype has a private MSI upgrade for the original
service, which kept `config.yaml` in `%ProgramData%\Immich Folder Watch`.
Use an isolated test account and synthetic media. Stop the service and
close its desktop tools. While 1.6.3 is still installed, create the
standard user's recovery copy at
`%LOCALAPPDATA%\IFW Service 1.6.3 Recovery\config.yaml`. The
[private installer procedure](../../tools/rust-qa/prototype/msi/README.md#upgrade-the-installed-windows-x64-service-from-163)
provides the backup command and the machine-side replacement steps.

After the MSI finishes, sign in as the same standard user. Run the
installed editor once from PowerShell and wait for the migration to finish.

```powershell
$editor = "$env:ProgramFiles\Immich Folder Watch Rust Successor\immich-folder-watch.exe"
$migration = Start-Process -FilePath $editor -ArgumentList '--migrate-legacy-user' -Wait -PassThru
if ($migration.ExitCode -ne 0) {
    throw "Profile migration failed (exit $($migration.ExitCode)). Check the retained profile and its recovery copy."
}
```

If you opened a new Rust profile by mistake before running this command,
turn off **Start in background at login** for that profile if necessary,
then choose **Quit**. The migration can keep an untouched first-launch
profile in its original directory and select the service import alongside
it. Existing settings edits, database changes, backups or pending work in
the default profile stop this switch. The Windows desktop check for this
recovery path is pending.

Then open the editor normally. It selects the imported profile and its
Startup shortcut points to that profile. Check the saved server, watched
folder, album and exclusions before adding a new photo. If a separate
configured WPF user profile already exists without its database, the
command stops and preserves that profile.

The original 1.6.3 service stored only its settings. If its directory or the
per-user copy also contains a quarantined synchronization database or an
unrecognized SQLite companion, recover the full database family before
switching. Keep those files with the original profile.

Running the explicit migration command again can restore a missing login
shortcut for the same registered service import. The command checks its
profile path and selection token and preserves an unrelated shortcut.
After turning login startup off intentionally, open the editor normally
to keep that choice.

In the verified `8823dadd` trial the service had stopped before it could
reach Immich. After updating the connection in the imported profile, the
Rust worker uploaded the first photo and reopened its saved mapping on the
next start. See the [native Windows result](../status.md#from-the-offline-windows-163-service-to-the-installed-rust-successor).

## Switch from the installed .NET application

Use a disposable local account and test media. Start with the profile created by
the shipping MSI on Windows x64 or the shipping Flatpak on Linux x64 GNOME.
Keep the destination on a local disk in a private directory separate from the
watched folders.

1. Choose **Quit** in the .NET application, including any other login sessions.
   Closing its window leaves the watcher running.
2. For the portable Windows package, remove the .NET **Immich Folder Watch**
   from Installed apps. For a private Windows installer trial, use the
   [guarded upgrade from the shipping MSI](../../tools/rust-qa/prototype/msi/README.md)
   to replace WPF. Leave the Rust successor installed. To use the portable
   GNOME package, uninstall the .NET Flatpak and keep its application data.
   The [installed GNOME handover](../../tools/rust-qa/prototype/flatpak/README.md#switch-from-the-shipping-flatpak-in-the-test-account)
   has its own update and profile preparation steps. For a per-user uninstall,
   run `flatpak uninstall --user io.github.voltkraft.immich-folder-watch`.
   Keep the Flatpak command-line tools installed for the Rust startup check.
3. In the account that used .NET, start the extracted Rust desktop, or open
   the installed Windows successor from the Start menu. **Import your .NET profile?**
   shows the detected source and proposed destination. The suggested name is
   `immich-folder-watch-imported` beside the ordinary Rust profile. When the
   name already exists, the desktop displays an available numbered sibling
   such as `immich-folder-watch-imported-2`.
4. Choose **Import profile** to copy the settings and sync history. The same
   desktop opens the new profile and monitors its configured folders after the
   copy succeeds. **Quit** closes the offer. **Continue without importing**
   opens the independent Rust profile. Quit that desktop and launch it again
   to return to the offer. Background launches and explicit `--profile`
   starts use their selected profiles directly.
5. If the displayed source changes or the destination becomes occupied before
   confirmation, choose **Review paths again** and check the new offer.
   If the offer stays on screen after a refusal on GNOME, press **Alt+F4**
   and start the desktop again to see the current source and destination.
   After an interruption, keep the original, the destination location and
   any `ifw-import-*` directory in place. If the copy was fully staged and
   registered, an ordinary foreground start offers **Finish import** at the
   original destination if the .NET profile still matches.
   If the .NET profile has changed and the staged copy can be verified,
   choose **Keep copy and review** to retain it at the reserved path.
   Its folders stay inactive. Check the current .NET profile and the
   separate new destination before choosing **Import updated profile**.
   This also works when the interruption happened during the first
   import. Restore missing or damaged files before retrying.

New first imports save a second record, `first-import-v1.json`, beside
`installed-profile-v1.json` before publishing the profile. Keep the whole
registration directory with the profile and its backups. If the original
registration goes missing or the records disagree, quit both applications
and their workers. Preserve all copies and restore the matching original
registration from the same backup. A second import from .NET may omit
transfers made in Rust. The second record alone cannot start a watcher.
Older imports with only the original registration still work.

Some older prototype versions recorded an interrupted import before they
started recording checksums of the staged database. Rust can finish such an
import when the staged settings still match the receipt and the staged database
is byte-for-byte identical to the retained standalone .NET database. If the
original used a WAL or another SQLite journal, or the database is missing or
differs, quit both applications and all their workers. Confirm the named
destination was never published. Keep the original .NET profile in place.
Move the specific `ifw-import-*` staging directory named in the receipt and
the corresponding registration file into a separate private recovery folder.
The registration is `%LOCALAPPDATA%\immich-folder-watch-imports\installed-profile-v1.json`
on Windows and `~/.local/share/immich-folder-watch-imports/installed-profile-v1.json`
on Linux. Keep both moved items. With the .NET package still uninstalled, use
the current worker to import the retained original into a new, unoccupied
destination as shown below. A previously completed import opens normally
with its existing settings and later synchronization history.

To choose a different destination, use the worker and then launch the
desktop. Choose a new directory below an existing private directory.
With monitoring stopped and both applications closed, repeating the command
for the same destination returns its existing receipt. On Linux the imported
watcher holds the original settings open exclusively. Stop it before trying
the import again. Leave the original settings and registration in place.

Windows PowerShell:

```powershell
$old = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Immich Folder Watch'
$new = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Immich Folder Watch Rust'
.\immich-folder-watch-worker.exe --profile "$new" import-legacy "$old"
if ($LASTEXITCODE -eq 0) { .\immich-folder-watch.exe }
```

On Linux GNOME the manual command and the desktop import offer both
register the selected copy under `~/.local/share`, even when the portable
app uses a different `XDG_DATA_HOME`. On a fresh account the importer
creates missing directories there. A link in the registration path stops
the import. Use a separate, existing private parent for your chosen copy.

Keep the entire `immich-folder-watch-imports` directory and its empty
`import-transfers.lock` file in place. The worker holds this lock while
syncing an imported profile. Quit older workers before switching versions.
If registration files are missing, restore the original registration and
the matching profile before importing again. A readable imported profile
in the proposed parent can block a conflicting first import. Once the
worker has stopped, a copy in another directory can go undetected if
all registration records are missing.

```sh
old="$HOME/.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
new="$HOME/Immich Folder Watch Rust"
./immich-folder-watch-worker --profile "$new" import-legacy "$old" &&
    ./immich-folder-watch
```

The importer copies the original YAML bytes and validates the database schema,
rows and committed WAL state in a private directory. Relative folder names
keep their original configuration directory as their base. A configured
profile with a missing database or an uncertain transaction requires recovery
before import. Keep both the original .NET profile and the new Rust directory
in their original locations. The worker checks the generation of the original
settings and database whenever it opens the imported profile. If .NET has
used the originals again, follow the repeat handover below. The importer
selects one writable destination per user. After a successful import, launch
the desktop normally. It opens that registered copy, including at sign-in or
with `--background`. A second launch activates the same desktop. Worker
commands without `--profile` select the same copy. Run
`immich-folder-watch-worker select-profile` to see the selection before opening it.
For a direct switch from the signed .NET 3.0.4 Flatpak to the private
`a9cc62d9` package, use the Linux x64 host helper from `5b3bf74e`.
For `6db0f777`, use the helper from `edf5c22e`.
For the earlier `d5d06cb0` package, use the helper from `27b98e9c`.
Confirm the displayed profile in the newly installed editor. The helper
can resume an interrupted installation using the originally selected signed
package. [Direct Flatpak switch](../../tools/rust-qa/prototype/flatpak/README.md#switch-from-the-shipping-flatpak-in-the-test-account).
On the installed GNOME Flatpak, use the [host update command](../../tools/rust-qa/prototype/flatpak/README.md#update-the-installed-rust-app-with-its-imported-profile)
to keep that copy when moving to the next private Rust package.
If the recorded profile cannot be opened, restore the original directory or
receipt and choose **Try again**. An interrupted import can be resumed with
the original import command. Use `--profile DIRECTORY` to open a separate
test profile explicitly.

If you already applied the test Rust Flatpak over the .NET Flatpak with
an ordinary update and the editor directs you to the portable import, quit
Immich Folder Watch in every session. Uninstall the Flatpak and keep its
application data. Open the portable Rust application and confirm the import
from the displayed .NET directory. The portable worker checks that the
Flatpak has finished exiting before it copies the saved profile. If the
check still finds the application just after uninstall, retry once it exits.

Older login entries recorded the profile path. To bind an existing entry to
the identity of this import, turn **Start in background at login** off and on
once in the imported profile.

For the portable import, keep the .NET application uninstalled while
monitoring with Rust. The original settings and database represent the
moment of handover. On Linux the portable worker locks the original
`config.yaml` while importing and transferring. If 3.0.4 is accidentally
reinstalled, it can open with a load error and default settings. Quit it
without saving. A new configuration can replace the locked file, and both
applications could then work on the same folders. Remove the old package
again before continuing with Rust.

To return with new transfers, use the following steps
in the disposable account.

1. Back up edits to excluded files and inactive folders separately. The
   final scan covers only the active account and selected files. The return
   copy contains YAML and SQLite. Checksums for deferred cleanup stay in
   the Rust profile. If you later select a previously excluded file, .NET
   or a fresh import may miss an edit with the same size and timestamp.
   The export receipt records `scanScope` as `activeAccountAndSelectedFiles`
   and `cleanupHistoryIncluded` as `false`.
   Finish any settings edits and turn off **Start in background at login**.
   In **Settings**, choose **Prepare return to .NET**. Read the confirmation
   and select **Run final scan and prepare copy**. This stops a running
   watcher and scans the saved folders. Depending on your settings the scan
   can upload, download or delete media. If it reports a failure or pending
   transfers, keep the Rust profile, correct the problem and try again.
   After **Verified copy for .NET** appears, keep the displayed directory
   and quit Rust. It contains the settings and database from that final scan.
2. Keep the exported pair and both profile directories. For a prepared
   installed GNOME handover, first use the host helper to
   [restore the parked YAML](../../tools/rust-qa/prototype/flatpak/README.md#switch-from-the-shipping-flatpak-in-the-test-account).
   Before starting .NET again, move its retired profile aside and put the
   verified `config.yaml` and `sync-state.db` together in a fresh private
   directory at the original .NET path. An old WAL or SHM belongs only to its
   own database generation. Keep it with the retired directory.
3. If you used the private Windows installer, uninstall the Rust successor
   after quitting it. Reinstall and open .NET. Check its watch folders, last transfer time
   and media inventory before resuming normal work. Keep Rust closed throughout
   the return and subsequent .NET use.

Reusing the
pre-import database can repeat transfers or apply obsolete album mappings.
[Export the current settings and database](#recover-a-saved-state-after-transfers).

For a terminal handover, quit the desktop and run
`immich-folder-watch-worker --profile DIRECTORY export-for-dotnet`. On
Windows use `immich-folder-watch-worker.exe`. The final `dotnetExport`
result identifies the output directory, sequence and SHA-256 digests of
both files. Use this command for a return after monitoring in **Upload new
files** mode. A stopped watcher's ordinary recovery checkpoint can still
have pending uploads in the private Rust profile. Keep the original media
and profile available throughout the switch.

### Switch back to Rust after further .NET transfers

1. Quit .NET in every session and uninstall the MSI or Flatpak again, keeping
   its application data. Leave the previous Rust profile and its backups in
   place. The settings and history in the current .NET directory will supply
   the new Rust copy. If the two applications worked on separate histories,
   reconcile them before continuing.
2. Launch the Rust desktop normally. **Import the updated .NET profile?**
   shows the .NET directory, the previous Rust directory and a fresh destination.
   Check all three paths. **Quit** leaves the existing selection in place.
3. Choose **Import updated profile**. After copying and checking the .NET data,
   Rust retires the previous copy and opens the new one. Its settings, transfer
   history and watched folders come from .NET. The previous Rust settings,
   database and backups remain available on disk. Keep the retirement record
   in its `active/settings-transactions` entry so older workers also recognize
   that the directory is retired.
4. Open the desktop normally on subsequent starts. If the previous import still
   has a login entry, open **Settings**. Check the directory shown under
   **Previous profile set to start at login**. Choose **Remove previous login
   entry**, then **Remove login entry** to confirm. **Keep login entry** cancels.
   The former profile, transfer history and backups stay available. Enable
   **Start in background at login** for the current profile if desired.

The portable desktop can remove a login entry created by the same executable
for the preceding monitored import with its recorded selection token.
When an interrupted copy was kept without monitoring, the worker verifies
its permanent reservation and the retirement links back to the preceding
profile. A missing link blocks removal.
Windows can have a separate shortcut for the current profile. Removing the
previous shortcut preserves the current one. GNOME uses a shared startup
filename. If an entry no longer matches, the desktop leaves it in place.
For an older entry that contains only a path, or one created with another
executable, inspect its target in the current user's Startup folder or
GNOME Startup Applications before removing it manually.

The desktop asks its sibling worker to run `--profile CURRENT --expect-profile
CURRENT_TOKEN retired-login-profile` before offering removal. When you
confirm, the desktop repeats the check with `--hold`. The worker keeps
the import registry locked until the desktop finishes the removal and
closes its input pipe. Returning to Settings reads the startup files again.
The JSON result names the current and previous imports with
their selection tokens. A verified first import returns `previous: null`.
The same applies when every earlier copy was preserved before its
first start. The worker verifies each retirement and registry link
before skipping the corresponding inactive copy.
An invalid receipt, missing predecessor or changed selection makes the query
fail. It leaves the profile data and the operating system's login entry intact.

If publication was interrupted, start the desktop in the foreground and check
the paths in **Finish your .NET profile import?**. Keep the named staging and
profile directories in place while finishing the import.

If .NET changed during an interrupted second import, the desktop can show
**The .NET profile has changed**. A file timestamp change alone can trigger
this prompt. Quit both applications and keep the original .NET directory,
the previous Rust directory and the entire staged copy. On reopening Rust,
check all three locations. **Keep copy and review** puts the verified
staged copy at the reserved location without starting a watcher. It then
shows a separate offer for the current .NET profile and a fresh destination.
Only accept **Import updated profile** after checking that the current .NET
profile contains the history you intend to use. The two retained profiles
stay on disk. Keep the preserved copy's `active/settings-transactions`
record in place. It prevents activation even if the original .NET files
later return to the state they had before the interruption. A background
launch cannot make either decision.

The recovery action requires an intact staging directory with its recorded
database, the original source directory and a vacant destination. If any
of these checks fail, keep all copies and resolve the reported discrepancy
before retrying. Do not remove the registration or retirement records.

## Native checks

Run the ordinary worker process, its settings editor protocol and a temporary
loopback HTTP peer from the repository root. The peer checks the actual upload
bytes and number of POSTs. A new process reopens SQLite and rescans the file.
The plain HTTP opt-in is confined to the temporary loopback profile.

```sh
python3 -B tools/rust-qa/prototype/worker_flow.py /absolute/path/to/immich-folder-watch-worker
```

The two-way fixture also exercises incomplete inventory, album moves,
timestamp repair and recoverable deletions in disposable storage. It also
checks that `Straße.jpg` and `Strasse.jpg` retain separate originals and
mappings after restart. The Windows worker compares native path components
with the selected .NET ordinal case rules.

```sh
python3 -B tools/rust-qa/prototype/sync_flow.py /absolute/path/to/immich-folder-watch-worker
python3 -B tools/rust-qa/prototype/file_moves.py /absolute/path/to/immich-folder-watch-worker
python3 -B tools/rust-qa/prototype/large_folder_moves.py /absolute/path/to/immich-folder-watch-worker --guards
python3 -B tools/rust-qa/prototype/settings_races.py /absolute/path/to/immich-folder-watch-worker
python3 -B tools/rust-qa/prototype/album_unassign.py /absolute/path/to/immich-folder-watch-worker
python3 -B tools/rust-qa/prototype/operation_progress.py /absolute/path/to/immich-folder-watch-worker
```

On an isolated Immich 3.4.2 server the ordinary Linux worker verified its ten
permissions, uploaded a generated PNG, assigned it to one album and downloaded
the identical original to a second private profile. Subsequent scans of both
profiles preserved the single asset. In a separate trial Immich accepted an
upload and refused its album assignment. The worker retained the local original.
After the test account gained album access and the worker restarted, the album
contained the same asset ID and original bytes. Only then did the worker remove
the local copy selected for deletion after upload. With the ten scoped permissions Immich
3.4.2 refuses a WebSocket session. An idle watcher with a bidirectional
source checks its albums again after ten seconds. An album check by itself
keeps the existing local upload deadline. Native filesystem events can also
wake the worker for a full scan. Profiles with only upload sources do not
start album polling. A separate disposable account key with the server's `all` permission
received a remote upload through `/api/socket.io/` within seconds with a
120-second scan interval. The prototype supports both the current server
endpoint and a same-origin legacy polling endpoint.

The [server fixture](../../tools/rust-qa/prototype/immich_server.py) runs this
trial with disposable volumes on an internal Docker network on Linux.
It also verifies that moving an asset to the Immich trash removes only the
matching local copy and that its original bytes remain recoverable.

## Prototype limitations

On Windows, the [guided import](#switch-from-the-installed-net-application)
recognizes the shipping WPF desktop's per-user profile. The published
3.0.4 x64 MSI omits the action that would invoke the WPF user's
`--migrate-legacy-user` command during installation. The separate
[private Rust MSI upgrade](#switch-from-the-installed-windows-163-service)
has been verified with both an offline service and a 1.6.3 service that
had already uploaded to Immich over HTTPS. On local Windows x64 the
standard user reopened the imported settings and uploaded one further
photo to the same album. Both originals were present after restart.
The portable ZIP also imported the retired service's settings after the
original MSI was removed. The standard account opened the same imported
profile twice and its new photo was uploaded once. Keep the original
ProgramData permissions. The importer refuses a file writable by another
ordinary account.

On Linux, a photo named `Roll One\Slide Two.jpg` in Immich downloads as
one file with that exact name. On Windows, the same name cannot represent
a single file. The watcher reports the skipped original and continues
downloading other photos in the album and library. Reserved internal names
are skipped on both systems. While a mirror has an incomplete inventory,
its uploads and changes that depend on proving a file or membership is
absent wait for a complete scan. The original stays in Immich.

An earlier Rust album directory with local edits, extra files or an occupied
destination requires attention. Check the activity log for the affected
directory. Preserve independent files outside the mirror before retrying.
Automatic verification admits at most 512 originals in one former album
and compares at most 1 GiB of originals per scan. If another program holds
the database busy, the next scan can retry with the old directory in place.
If a move was interrupted, the worker checks a receipt in the private
profile against the original directory, files and saved mappings. If it
asks for the original directory, stop the watcher. Preserve any replacement
elsewhere and return the original directory to the exact path in the
message. Start the watcher again to verify the files and resume.

Automatic propagation of a local deletion to the Immich trash requires an
observed file removal and an unambiguous mapping. The worker retains the
server original if multiple sources or album memberships make attribution
uncertain. Multiple nonoverlapping folders on one volume can propagate local
deletions when each targets a distinct album and the other sources have no
pending changes or conflicting mappings. A named bidirectional mirror can also
propagate a deletion when separate upload inboxes on the same volume are empty
or hold independent files. If an inbox has a copy of the original, an
unresolved upload or a mapping to the same asset, the worker keeps the Immich
original. This includes copies already present when an upload-new inbox
started. Comparing same-size files shares a 1 GiB read allowance per scan
across the server originals and inbox copies. When the allowance runs out,
the original stays in Immich. For larger sources, Linux watches
the additional files and their parent directories through inotify. On local
NTFS, Windows keeps the selected files open with sharing enabled and checks
how many names still refer to each file. Moving a photo out of its folder
preserves the server original while the same file still exists. Removing the
last name of that continuously observed file can move the mapped asset to
the Immich trash. A replacement at the mapped name can cancel this action.
On local NTFS the worker starts observing a newly downloaded photo before
reporting the completed download when it can confirm the original file
identity, size and timestamp after releasing the download handle.
On NTFS a program can mark a file for deletion and later cancel it. Rust
releases its handle and keeps the Immich original when the file still has
its ordinary name in this state. Windows must have detached the final link
into its protected NTFS deletion directory before Rust propagates the change.
The additional rename and deletion observations share a 32 MiB index across
all sources. If the index or a native watch limit is reached, evidence is
lost, or the file was already missing at startup, the server original is
retained. A file learned from a previous session requires a content check
against the exact Immich original before trashing. On Linux this can require
reading existing local photos when the watcher starts.

For deletion in the opposite direction, leave the photo in the Immich
trash until the watcher has seen it there. Once the worker verifies the
original bytes, it moves the local file into
`.ifw-internal-album-removals/<generation>/` beside its old location.
This also covers unassigned files and album subfolders in a library mirror.
Edits made through a still-open file follow it into recovery. These files
continue to occupy disk space. Check them before removing them manually.
If a move was interrupted, restart with the same profile. The worker
checks the recorded file and directory identities before completing the
database update. If it cannot verify them, preserve both locations for
inspection. If the photo has already been
permanently deleted and Immich returns HTTP 404 for its ID, the prototype
keeps the local copy and its database mapping.

In a bidirectional folder, excluded files do not consume the local limit
of 100,000 matching files. For example, a folder with 100,000 excluded
text files can still send a photo to its selected album and receive another
photo from that album. Checks that authorize deletions have separate limits.

When reopening a large saved mirror, the worker reads its history in
pages. Previously synchronized files excluded by the current filter
can remain in the database without using a full mapping slot each.
The worker still checks their names, asset IDs and removal marks before
transferring files. A damaged row or a change to the database during
the read stops that inventory. The worker keeps at most 100,000 full
mapping records within 64 MiB of charged data per source, with a
separate 64 MiB allowance for excluded path keys. A record needed
to resolve conflicting ownership or a pending removal can still count
toward the full record limit.

On Windows, if Explorer refuses to rename a monitored album folder
because a photo is open, rename the album in Immich. Wait for the
watcher to apply the new name locally. Keep the originals in place.
The worker can release its own file handles during a verified remote
rename. Unrelated documents or changed photos can still prevent the
move. Check Overview before retrying.

A bidirectional source with an empty album name can synchronize more than
512 direct subfolders. The worker keeps an open handle for each observed
album directory so it can recognize the original after a rename. If the
operating system cannot supply enough handles, the worker defers album
changes and retries on a later scan. Unassigned photos in the root can
still transfer. The combined remote inventory allows 100,000 entries and
64 MiB of estimated record data per pass. The first 16 sources can request
native filesystem wakeups. Every configured folder participates in periodic
scans. On Linux, a recursive **Upload new files** source can watch up to
4,096 directories including its root. If the source exceeds that limit
or the system runs short of filesystem watches, the worker keeps watching
the directories it has registered and retries the others. In a directory
covered only by scans, an in-place edit that preserves the file size and
modification time can go undetected.

After **Upload new files** reports a successful upload, a later edit
can also go undetected with native monitoring. This happens when the
edited file has the same size and its earlier modification time is
restored. A restart or manual scan may still show the file as unchanged.
When editing a photo that has already uploaded, let the editor update
its modification time. Keep the local copy until you have checked the
new original in Immich. See the [Linux comparison](../rust/local-44fb4fa4.md#edits-after-a-successful-upload).

Some scan totals and
technical log messages appear in English with the German interface selected.

Use a separate test profile throughout. The [Windows package at d20952e9](../rust/local-d20952e9.md#windows-power-loss)
could refuse to reopen an imported profile after a power cut following
a confirmed checkpoint. Keep the complete profile, including any WAL
and SHM files, together with the backups. Do not remove journal files.
A power cut while an upload is still
in progress can leave a completed upload on the server while the local
mapping is still missing. A retry sends the photo again. Immich 3.4.2
returns the existing asset ID for identical bytes. If an album was requested
and its upload response lacks an ID, the worker retries within the configured
attempt limit. It needs that ID to finish assigning the photo to its album.
When GNOME supplies a Documents portal grant, the folder editor and sync
errors on the overview show the original folder path once the portal identifies
it. Until then the overview shows the access path. Saved settings and worker
logs keep the grant path. Some Documents portal versions lack shared
file locks. If the worker reports this error in the unpacked desktop,
select the original folder directly. In the installed Flatpak,
[grant the app access to that folder](../../tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder)
and reopen the editor. Select the existing source, check **Edit folder path
manually** and replace the stored grant with the original absolute path.
**Save and apply** keeps the other settings on the same row.

### Keep existing transfers after a folder grant

In the Rust Flatpak, edit one existing **Upload all** or **Sync** folder
at a time. Leave the account, mode, filters and album unchanged. Enter
the exact absolute path to the same folder, without an extra slash. The
worker compares the portal's original path with your choice. It can
then keep the existing row IDs, album assignments, upload and download
history, deletion marks and account time. Selecting a different folder
starts a separate history. A display label alone cannot identify a folder.

Keep the working grant for imported profiles, **Upload new**, automatic
deletion after upload, and folders with owned albums, unfinished date
repairs or a separate history at the destination. Stored album recovery
and cleanup records elsewhere in the account can also prevent the change.
Do not delete those records. The direct folder needs stable local file
identities. If the app stops during this save, restore access to the
same directory and reopen the same profile. A replacement folder with
the same name cannot complete the pending operation.

### Windows contrast and profile import

On Windows the portable editor and profile
import dialogs follow the active Windows contrast theme. Changing themes
updates the open window. Start at login is available under
Settings and is initially off.

The repository [status record](../status.md) tracks the observed desktop results,
remaining features and platform checks. To import the installed profile, start
the desktop and follow the [guided switch](#switch-from-the-installed-net-application).
