# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Private Windows x64 and experimental ARM64 installers can be built on Linux with LLVM-MinGW, Rust MSI and Rust CAB. The build compares two copies and checks each embedded file against its input.
- The private Windows migration test can now use a Linux-built upgrade client and Rust installer to check rollback from the installed .NET desktop.
- Linux can cross-compile Job Notebook and the x64 workspace tests for the local Windows VM. Historical Windows compiler jobs require an explicit private workflow run.
- Linux can rebuild and compare the two Windows installer support DLLs for experimental ARM64 as well as x64.
- The source review now compares historical download windows, tests a filtered base64 archive and checks WiX source texts against both MSI build records.
- Both private MSI packages have separate SPDX assessments for the editor, worker, notice archive and intact installer. The checks verify each selection against the matching cabinet and embedded installer action.
- Windows packaging generates import libraries for the starter and installer process check from their Rust declarations. The event message DLL now uses the project resource and Rust linker directly.
- The private MSI review now links the installed programs to their source records, checks additional notice excerpts and compares starter and installer action code built without SDK import libraries.
- The private MSI review now identifies licensed portions of the editor, worker and notice archive by byte range and checks them against each installer cabinet.
- New portable and installer SPDX documents identify the generating tool revision. Historical comparisons preserve the original document bytes.
- The private MSI review now records verified font and notice credits for each installer and checks the physical layout of the notice archives and installer databases.
- The private Windows checks now trace additional rendering and decoder code, reconcile every notice archive path and verify the origin of installer actions on x64 and ARM64.
- Windows test installers now use a project summary comment and omit the WiX column descriptions. The build checks that all 106 validation rows retain their constraints on x64 and ARM64.
- The private Windows review now checks retained color data, worker code, third-party excerpts and the database text that WiX adds to each installer.
- The private Windows license review now checks the embedded shaders, graphics tables, linked worker libraries, native headers and installer contents. The Windows x64 portable ZIP and MSI include the BSD notices for division routines in the third-party notice archive. The upgrade trial between the two system UCRT packages runs without installing the Visual C++ redistributable.
- Windows test packages include the seven missing Rust runtime credits and their license texts. Windows and Linux test packages cite the IETF Trust terms for the RFC excerpt and retain the complete code license.
- The private Rust MSI review traces the installed notice archives and identifies the embedded font licenses. The Windows package builds the editor and worker with LLVM-MinGW and uses the Windows system runtime. The starter no longer asks for the Visual C++ redistributable.
- The private Rust MSI license review reproduces both starters and process guards without Windows SDK libraries and records the reviewed file licenses separately from the original packages.
- Before preparing a return copy for .NET, the Rust editor explains which files the final scan covers and which edits to back up separately.
- The private Rust MSI checks for a running editor or worker with a Rust installer action before repair, upgrade and removal.
- Build test MSIs and Flatpaks for x64 and experimental ARM64 from the same Rust revision, with compiler records and third-party notices.
- Prepare the Rust worker and desktop from a clean Linux x64 checkout for Codex Cloud and run offline checks with synthetic transfers.
- Run the Rust worker checks independently when a cloud proxy blocks desktop inputs. Report the four Unix socket tests that require a trusted Linux filesystem separately.
- A local GNOME x64 Flatpak packages the Rust editor and sync worker under the application's desktop ID.
- The Linux x64 source kit can rebuild the portable archive and the installed GNOME Flatpak offline and check both against their original package digests.
- The portable Windows x64 ZIP includes a starter that checks for both sibling applications before opening the editor.
- The Rust activity log records scheduled Immich connection checks, including the endpoint that succeeded and the HTTP status of failed checks. This history remains available after restarting the desktop.
- The Rust editor shows when the desktop could not accept a notification. The message stays visible while you use the editor and clears when the desktop accepts another notification.
- The Rust activity log identifies each completed upload and download by local path and Immich asset ID. Upload entries also include the album name.
- Switch back to Rust after further transfers in .NET. The desktop shows the previous Rust profile and the new destination before importing the updated settings and history, and retains the previous copy and its backups.
- Import the current user's .NET profile from the Rust desktop. The first-launch dialog shows the source and destination and asks before copying settings and synchronization history.
- Import the current user's retired .NET MSI or Flatpak profile into a private writable Rust prototype profile, retaining settings, synchronization history and committed SQLite WAL data.
- After a local Rust Flatpak update, show the retained .NET profile directory and explain how to open it with the portable application.
- Add a private x64 Windows Installer package for installing, repairing and upgrading the Rust prototype in a test account.

- Run the Rust desktop prototype from a local archive on Windows x64 and GNOME Linux x64. The native editor and worker support all three sync modes, album changes, connection checks, background operation, per-user startup and transfer history in a separate test profile.
- Show server connectivity, the last successful transfer time and the queue count in the Rust desktop tray while the editor is closed.
- Start the private Rust storage worker with the writer already held by the settings editor, preserving exclusion through worker restart.
- Apply approved settings on a private Windows NTFS profile, retain the original for rollback and restart the worker using the saved account.
- Preserve the original Windows configuration under a second NTFS name while a private settings change is pending. A fresh writer can inspect or withdraw the reservation.
- Apply checked settings on an exclusively controlled private Linux profile and recover an interrupted save using its original YAML and SQLite backup.
- Validate the API key with an empty upload request when the initial album query is inconclusive during Save and Apply.
- Track folder-to-album ownership on the active Rust storage worker. Its account-scoped session supports exact-ID lookup, creation, removal and rename and expires when another database writer commits.
- Save and complete timestamp repairs on the active Rust storage worker. A successful completion updates the expected file mapping and clears its repair together. Retrying a completed repair preserves the current state.
- Read all pending timestamp repairs for a watch source through the Rust storage worker, including repairs whose file mapping has already been removed.
- Remove a single saved file mapping through the Rust storage worker. Repeating the operation reports that it was already absent. A pending timestamp repair keeps its original record.
- Read a watch source's saved file mappings in their original SQLite order and look up individual files through the Rust storage worker. An incomplete or ambiguous result returns an error.
- Start the Rust storage worker on the same SQLite connection that backed up and initialized the private profile. Startup revokes the configured account's album ownership, restores its last sync time and removes expired tombstones.
- Save new and updated file mappings through the Rust storage worker. Updating a mapping preserves its SQLite row ID, pending timestamp repair and account transfer history.
- Apply edits to the server URL and API key to the Rust configuration draft. Connection checks and YAML serialization use the edited values and preserve the HTTP policy loaded from the file.
- Load the system log target supported by the current desktop when constructing a Rust settings draft. Existing file logging keeps its directory.
- Keep the selected profile directory and original configuration open across Rust application connection checks. Each check uses its own snapshot, and profiles with decoding errors remain available for inspection.
- Expire stored tombstones across accounts and watch sources in the Rust SQLite worker. A mapping expires at its exact UTC deadline and the operation reports its removal count after commit.
- Read transfer mappings, tombstones and account sync times from detached .NET 3.0.4 SQLite snapshots in the Rust persistence adapter.
- Persist the last successful transfer per account in the Rust SQLite adapter. Concurrent and retried completions retain the newest timestamp at the original 100-nanosecond precision.
- Read album ownership and pending timestamp-repair records from v1 snapshots. Rust can now save, rename, remove and revoke album bindings within a caller-owned transaction using the stored account, source and directory keys.
- Decode timestamps in shipping repair journals with explicit UTC offsets and preserve local wall times for host-specific conversion.
- Save and complete pending timestamp repairs in the Rust SQLite adapter. Completion checks the original file mapping and commits its update and the journal removal together.
- Capture a consistent SQLite v1 backup in Rust while the admitted source continues to receive writes in its WAL.
- Preserve known v0 and v1 SQLite layouts before initialization. The Rust backup retains the original version, optional tables and row IDs, including committed WAL state.
- Back up the original configuration and SQLite state together before a Rust schema change. Restore a verified pair into a fresh private directory, preserving the configuration encoding and rejecting mixed or incomplete backups.
- Require the digest of the configuration checked by the caller before initializing a Rust storage profile. A changed YAML file leaves the SQLite database and backup sequence available for a retry.
- Validate the five watch and retry scheduling integers in Rust and report every nonpositive field in the same order as .NET 3.0.4.
- Read the original shipping YAML bytes through the Rust persistence library. It preserves the source digest and encoding and protects files with decoding errors from edits.
- Prepare bounded UTF-8 YAML and the original file digest from a losslessly decoded Rust editing model.
- Initialize missing tables in known legacy SQLite profiles under one write transaction. Rust saves the original database first and backfills each account's sync history only when its history table was absent.
- Capture how the signed Linux worker handles an equal-size file edit between starts, including its upload retry, unchanged control file and persisted sync history.
- Use the Windows contrast palette for text, selections and buttons in the Rust feasibility window, including changes while the window is hidden.
- Document the proposed full Rust rewrite, GUI/library assessment, compatibility and security gates, staged migration, and reusable desktop architecture standard. No application implementation or runtime behavior changes.
- Select the complete Rust candidate implementation on `rewrite/rust`, with a fixed RW-01 through RW-07 goal contract and explicit native, compatibility, security, licensing and reuse acceptance gates. Stable publication remains separate.
- Add synthetic C# compatibility oracles for legacy YAML/SQLite, HTTP and synchronization behavior, and window lifecycle, with a four-platform native reference workflow isolated from publication. Shipping application behavior and dependencies are unchanged.
- Exercise the original 3.0.4 MSI and Flatpak packages against synthetic migration profiles, including native repair, uninstall and retained-data checks.
- Add a pinned Rust feasibility workspace for window lifecycle, legacy value codecs, handle-bound filesystem operations and realtime framing. Add native differential tests and an isolated 100,000-file desktop benchmark.
- Add isolated Rust desktop, SQLite and TLS/WebSocket assessments with audited inputs, native window observations and C# readback of Rust-written WAL backups.
- Add native Linux and Windows file-watch probes with overflow recovery. Exercise real screen readers, platform logs, document-portal file locking, and Windows display and resource behavior in the rewrite assessment.
- Add an offline combined Rust dependency build, native SQLite crash and full-disk recovery checks, and Linux desktop assessments for system colors and activation through the visible Plasma tray icon.
- Add Rust CodeQL checks for the Linux and Windows configurations of the foundation workspace on the rewrite draft PR.
- Compare original UTF-8, UTF-16 and UTF-32 configuration files against the shipping reader and preserve damaged inputs during the rewrite assessment.
- Compare Windows visibility timings across the shipping WPF application, retained eframe window and a Rust GDI control during a 100,000-file scan.
- Capture the shipping worker’s SQLite backups and downloaded bytes around a synthetic transfer, then check its restart and account history on the native reference runners.
- Restart the shipping worker from a Rust product backup after a synthetic download, upload, deletion or interrupted timestamp repair. Each case checks that the worker received the exact snapshot and retained its database history.
- Verify that the shipping worker's synthetic peer retains the bytes it received before a database restart and that the worker reconciles the same asset without another upload.

### Changed

- The private Rust kits now ship the same reduced libc, libm and XML-only quick-xml sources used for compilation. Their notices identify the changes and include additional credits for data, rendering and test sources.
- A folder selection or folder label that finishes after the Rust editor reopens now wakes the current window.
- The Rust watcher compares ASCII paths faster when checking large transfer histories on case-insensitive filesystems. It still uses the original .NET casing rules.

### Fixed

- The Rust editor waits for its workers before exiting after a terminal window error. If the tray disappears while commands are queued, closing a retained window keeps it accessible from the taskbar.
- On Linux the Rust editor preserves notification clicks when its command queue fills. A slow desktop bus or a hidden editor no longer accumulates tray signal tasks or folder label replies.
- Private Rust Windows installers now register the product only during installation. Advertising an installation no longer includes the unsupported registration step.

- On Windows with software graphics, the Rust editor combines redraws immediately after reopening from the tray. Typing and clicks can still trigger an earlier update.
- The Rust editor now shows “Initial scan” while checking watched folders for the first time, reducing redraws when no transfer or other operation is active.
- The Windows Rust editor now checks for an Open request before processing background window updates and leaves time for input after slow software rendering.
- When you edit a file just as a Rust download appears, the next sync now picks up changes to its size or modification time. Edits that preserve both can still go undetected.
- On Linux, moving the SQLite journal and shared index during startup backup now blocks reuse of outdated transfer history until recovery.
- On Linux, an interrupted Rust startup or settings restart now preserves the warning about missing SQLite files even if the worker never starts.
- On Linux, returning to .NET now checks the active SQLite files before reporting success. An interrupted scan or failed upload also checks for missing files before another Rust session can use outdated history.
- On Linux, if the Rust worker detects a missing or replaced SQLite journal or shared index, reopening the profile now requires the original files. This prevents a second upload based on outdated history. Recovery to a separate directory remains available.
- The Rust worker now checks the original SQLite database, WAL and shared index on ordinary shutdown, checkpoint and settings restart. If a file is replaced, the desktop stops the queued restart or settings change.
- On Linux and local NTFS the Rust worker flushes the initial SQLite WAL index before starting transfers to protect retries after power loss while waiting for an upload response.
- The Rust worker now closes the active SQLite database before confirming a final checkpoint. On Windows a successful scan or watcher stop also finishes the WAL checkpoint so a restart can read the main file without a shared index.
- Open and save imported profiles from older databases before the first sync. The editor shows the last successful transfer for the selected account even when the database has no account history table yet.
- If a subfolder changes during an upload, the watcher now checks it again before uploading and removing the next photo. A replacement with the same size and timestamp no longer needs a restart.
- Keep the original when two configured folders expose it under different mount paths. If another folder's inventory fails, retry pending cleanup after the inventory recovers.
- Check the profile database before saving a settings draft. An unsupported database change leaves the existing settings and backups intact.
- The Rust watcher saves successful transfers from other folders when a watched folder disappears during an upload.
- The Rust watcher keeps an edited `uploadNew` file pending when it changes during an upload, while SQLite saves the transfer or after the last failed attempt, even if its length and modification time stay the same.
- Candidate and Windows VM workflows now require private repository visibility for artifact transfers. Routine feasibility and desktop checks can run without sharing their files. The Linux archive replay uploads no artifacts.
- The private Linux package checks now accept the reviewed revision-qualified MSI generator and still enforce the application evidence for both older LLVM generators.
- The private package checks recognize the reviewed WiX database change and still reject unknown installer inventories. They now trace every remaining MSI string to its table fields and verify the full standalone Apache notices.
- Private Rust packages include the additional source credits for libc, ring, graphics libraries and adapted code, including the applicable ShareAlike terms.
- Private Rust packages retain additional third-party credits and both FreeType grant editions. The desktop build keeps AT-SPI accessibility and leaves its XML validators out of production builds and offline source kits.
- The Rust Flatpak installs the notice guide and full GPL and LGPL texts next to the third-party archive.
- Private Rust packages include additional source credits and identify the LGPL terms for the Linux editor's KWin blur bindings.
- The Flatpak editor shows a warning and the session log when the desktop portal cannot confirm a request to open the log directory.
- When Stop arrives during an upload, the Rust worker saves the completed mapping and late arrivals before reporting the end of the transfer to a stalled editor.
- The Rust importer refuses .NET mappings and pending timestamp repairs whose stored keys disagree with their paths or account. It leaves the original profile intact.
- On Linux desktops that announce logout through the session portal, the Rust editor asks the watcher to finish pending work before sign-out. Cancelling logout resumes a previously running watcher.
- Keep pending album recovery records when a replacement folder appears during startup or conflicts with saved membership. Honor confirmed local deletions when the original name is vacant.
- On Windows, disconnecting a drive during monitoring no longer stops the Rust watcher. Other inboxes can continue uploading. The watcher remembers the original folder before the first backup and checks it again before resuming transfers.
- The Rust editor marks the login checkbox as busy as soon as it accepts a change. On GNOME, the Flatpak now keeps the checkbox available after confirming its own update.
- The Rust Flatpak sends warnings through the desktop portal. Clicking a warning reopens the editor that sent it, even when a different profile is open.
- The Rust Flatpak keeps a refused login startup change visible in Settings after a quick toggle or a cancelled request to turn startup off.
- Closing the Rust editor immediately after reopening it from the tray on X11 no longer waits for a redundant hidden-window repaint.
- The Rust watcher clears expired deletion records for vacant names in configured mirrors even when a filter excludes the name.
- After a temporary account, folder, mode or filter change, the Rust watcher keeps an edited album photo out of automatic cleanup when the folder returns as a different mirror.
- The Rust watcher keeps local photos out of overlapping upload cleanup after the last album membership is removed or a named folder switches to the whole library. When Immich recognizes a replacement as a duplicate, the next edit can sync immediately.
- After an album change, automatic cleanup in an overlapping upload folder keeps a disputed photo in place. An empty destination can receive the new album's photo after the deletion mark expires without restarting the watcher.
- The Rust watcher accepts a new photo at the old name after a confirmed local deletion. Uploading the replacement keeps the old photo from returning through another folder before the original deletion deadline.
- After importing or reopening a profile, the Rust watcher respects recent deletions across all configured folders of the same account. Another folder waits for the deletion mark to expire before downloading the same Immich photo or recreating the same local path.
- The Rust watcher keeps an album linked to its original folder when a rename from Immich is blocked before the folder moves. It retries the rename after the obstruction clears.
- On Windows, the Rust watcher releases its file handles in large albums before applying a rename from Immich. It also keeps track of a downloaded photo through consecutive renames within a folder.
- On Windows, the Rust watcher can recognize a newly downloaded photo renamed in the same folder even when its rename notification is unavailable. It checks the original open file and folder before updating the mapping.
- The Rust watcher checks every target mapping before renaming an album. A conflict on a later photo leaves the earlier photos and the original album ownership intact.
- In a Rust library mirror, a large excluded history in one album no longer blocks independent downloads when another album has a reserved title or an older Linux folder name needs review.
- The Rust watcher can follow a renamed album with more than 100,000 excluded mappings and a renamed photo beside 100,000 excluded files.
- A Rust mirror can resume transfers after a filter change leaves over 100,000 excluded files in its saved history.
- Restoring the Rust editor after closing without a tray on Windows or X11 keeps the live log and Settings available.
- The Rust editor waits for a pending connection check before enabling **Scan once** while paused.
- Keep a local edit visible as a conflict if a photo rejoins its album during recovery, even when the file size and modification time stayed the same.
- Include the missing half attribution and eight additional source credits in the private Rust packages.
- Keep the previous Rust profile and its unfinished settings save intact when importing newer .NET transfers.
- Reopen an imported Rust profile after an interrupted settings save and resume a pending handover if a temporary .NET database journal disappears.
- Recover an interrupted first or subsequent Rust import when the original .NET profile changes. Keep the verified copy inactive and confirm the current profile separately before starting monitoring.
- Report no previous login profile when the only earlier Rust imports were kept inactive after an interruption.

- Restore omitted author comments and upstream credits in the private Rust packages, including both FreeType license options.
- Assistive tools can open and close the Rust editor's settings lists and read whether each list is expanded.
- Private Rust packages include additional author credits and license texts for code adapted by cfg_aliases, zmij, tower, winit and simd-adler32.
- Include the original XKB documentation notices and Wayland parser credits on Linux. Associate the earlier tinystr and once_cell license texts with the crates that reference them on both platforms.

- Switching the Rust desktop between English and German now updates the last scan error, monitoring startup messages and permission results in the activity log. Folder names and API permission names stay unchanged.

- A requested scan in the Rust desktop now waits for the worker to finish before announcing success. A scan that times out with files still pending reports only the problem.

- The Rust desktop now shows scan counts in German when you select German. The last scan, status and desktop activity entries change language even while monitoring is paused.

- The Rust Flatpak keeps existing uploads and downloads when you switch a supported Documents portal folder to its exact, directly accessible path. Saving this change no longer creates a second history for each photo.

- Quitting the Rust desktop while a tray restart is waiting for an upload to finish no longer starts another watcher before exit.
- After importing a large .NET profile, the Rust worker can upload a replacement photo at a previously deleted name when the original 120-second deletion record has expired.

- The Rust worker keeps existing backups and can start again after the clock moves backwards.
- After an interrupted first backup of an imported profile, the Rust worker retains the unfinished copy and retries from the original verified database, including when a temporary name remains beside the final file.
- Release saved cleanup checksums when a manually moved upload leaves its inbox and the removal of its mapping has committed.
- The Rust watcher keeps an uploaded photo while another application has it open for writing. It checks again before repeating the transfer and verifies the latest contents before local deletion.
- On Linux the Rust watcher retains uploaded files on FUSE mounts, including Documents portal folders, because the mount can hide writers on the original file.
- When you turn off local deletion after a blocked cleanup, the Rust watcher detects edits to newly tracked uploads even when the file size and modification time are unchanged.
- Retain the identity of the first imported database backup if the watcher stops before processing expired .NET deletions.
- Retry graphics initialization once with a compatible software adapter if the first device fails before the editor opens.
- Keep expired .NET deletion records from blocking a new photo at the same path after saving settings before the first Rust scan.
- Clear uncommitted Windows input when an IME ends composition without sending a final empty edit.
- Refuse an oversized Rust import receipt before it can register a profile that cannot reopen.
- Explain how to retry a Linux profile import when monitoring still holds the original settings.
- Return keyboard focus to the Windows editor when reopening it from the tray after closing a minimized window.
- Keep the signed Linux 3.0.4 application from automatically restarting with its original settings during a portable Rust import or while the imported watcher runs.
- Keep the unsaved draft and watcher when reopening the editor immediately after a Wayland close. Handle closing a minimized window the same way as closing a visible window.
- Finish an approved login startup change before exiting and prevent a new watcher from starting during Quit.
- Prevent a manual import name from being mistaken for an unfinished copy. Existing imports under such names can receive another .NET update after their original registration and directory have been verified.
- Keep the editor and background worker in the same visibility state if the tray service changes during startup.
- Import an updated .NET profile even when thousands of other files share the first import’s parent directory.
- Prevent a second import while an imported watcher is transferring files, even if both registration records disappear. Keep ordinary profiles accessible beside thousands of files after a refused first import.
- On X11, use Mailbox presentation with room for an extra frame when the graphics surface supports it. Keep the existing window and watcher on tray Open.
- Keep a second record of the first Rust import so a missing registration cannot silently start a second copy from older .NET data. Protect an interrupted manual import at the default or a custom destination.
- Protect an interrupted profile import when one of the two older reservation files is damaged or the registration chain is incomplete. An independent profile can no longer occupy the destination while a surviving record or the private copy still identifies it.
- Keep older pending imports reserved when the first registration is missing. If a profile switch stops before registration, show where to preserve the interrupted copy before trying again.
- Process queued Open and Quit requests in order when closing the editor on X11.
- Refuse a new import when an earlier registration is missing or conflicts with a pending switch. Keep unrelated explicit profiles available.
- Hide the Rust editor on an X11 close request as soon as the tray can reopen it, without waiting for another rendered frame.
- Keep the previous profile name and both pending import paths reserved when the previous profile and staged copy are disconnected together.
- An interrupted import keeps its destination reserved even if the data directory changes or an earlier copy replaces the previous profile's active folder. Reopening the import dialog or accepting an earlier offer no longer starts a competing copy.
- The Rust desktop skips repeated identical idle reports and requests a prompt redraw when opened from the tray.
- Successful connection checks keep the latest check time while the editor is hidden. Failures and recovery still update the tray immediately. On X11 the editor hides before drawing the next frame when the tray is available.
- On Windows x64, the imported profile keeps the original .NET configuration locked against WPF access while the Rust watcher runs, including after MSI removal.
- Reopening an unrelated profile no longer fails because its parent contains a link. On Windows the worker recognizes reserved import folders with mixed-case names.
- An interrupted second import now keeps its profile directories reserved if the previous copy loses access to its active files or backups. The worker also keeps media cleanup and external logs out of those directories.
- The Rust editor can reopen after losing its graphics device while keeping the unsaved draft, keyboard focus and running folder watcher.
- A second graphics failure after the editor has recovered now opens a fresh window automatically.
- A confirmed .NET profile import now waits for the worker even if the graphics device fails. Reopening the dialog preserves the pending operation.
- After an interrupted first start, the Rust worker confirms the profile marker is saved before changing settings or transfer history.
- On Linux, retry saving an interrupted album recovery move before marking the original as removed. Keep the mapping if any directory write fails.
- On Linux, the Rust worker now saves newly created parent directories before confirming a first profile or import. Retrying after a disk error checks the same directories again. Manual import also works on a fresh account without an existing `~/.local/share`.
- The worker keeps the destination and staging folder of an interrupted import available for recovery, including when switching to a newer copy. An existing profile containing the chosen copy still opens.
- After the first scan the Rust editor shows when monitoring is active and stops animating the progress indicator while idle.
- A watched folder can no longer include a known installed or imported profile during setup, synchronization or restoration. The worker protects private folders during transfers and saves pending arrivals in other folders when a profile conflict stops monitoring.
- Overview keeps showing the saved destination and folder count while you edit. You can now stop monitoring and reload a rejected draft's saved settings.
- The Rust editor and worker require an explicit API key when changing the saved Immich API URL. A blank key can no longer send the previous key to a different address.
- When a synchronized photo goes into the Immich trash, the Rust worker keeps its local file in a recovery folder. This preserves edits made through an open file during the move.
- The Rust editor now checks whether it can read and download the Immich original before applying automatic local deletion. If either permission is denied, the saved folders keep running with their previous settings.
- Open a portable Rust update once from its new folder to keep login startup pointed at the same profile on Windows and GNOME. GNOME now handles folders such as `Fotos 50%=Größe` and shows a message if the new path cannot be used at login.
- The Rust worker on Windows can upload from a folder with a literal tilde in its name and reopen the same transfer history after restart.
- Reopen the same private Rust profile after an interrupted first launch. Setup resumes after space is freed and preserves existing profiles whose origin it cannot verify.
- Bidirectional Rust mirrors with more than 512 direct subfolders can synchronize photos in the root and their albums.
- The Rust worker can monitor **Upload new files** folders with more than 100,000 entries. Its final scan can save a late arrival for the next start even when most files in the folder are excluded.
- The Rust worker can scan large **Upload all** folders even when more than 100,000 directory entries are present. It reconciles large existing sync histories in small pages and allows newly discovered photos to settle after a long first scan.
- Undo in the Rust folder editor keeps each folder's own text history after another folder is removed. An undone album edit can no longer send a surviving folder's photos to the removed folder's album.
- Save and apply reports invalid folder settings in the Rust editor without consuming the desktop warning for a subsequent Immich access failure.
- Keep the selected folder when the Rust editor reloads a reordered profile. An album edit then applies to the folder the user originally selected.
- The Rust desktop warns about a connection or permission failure even if a folder just failed to synchronize. Each kind of warning has its own five-minute interval. Overview links to the failed connection check when both problems are active.
- Open the current synchronization error in Overview when a user clicks a desktop warning on GNOME or Windows. Keep the existing editor, unsaved settings and watcher.
- Space out retries for a Rust download that would leave less than 1 GiB free. Other folders can keep syncing while the watcher waits for space.
- Show the affected file and the 1 GiB free-space requirement when a Rust download runs out of room. The worker also checks the reserve before recording an empty original.
- Upload equally dated photos in the order they entered the queue, across watched folders and batches. Editing a queued photo keeps its place and the upload uses its current contents.
- Show the missing Immich album on Overview when a bidirectional folder refers to a name that the server does not list. The watcher retains existing photos and resumes when the album appears.
- Apply the local time zone for the date of an Immich original when its timestamp omits the UTC offset. Download ordering and saved file dates now use that instant.
- Keep queued Rust uploads when the order of extensions or exclusion patterns changes. Returning to a previously configured folder or account also clears withdrawn uploads left by an older prototype.
- Leave a photo on disk when an interrupted save from an older Rust prototype cannot establish which folder selected it for upload.
- Apply Windows contrast colors to the Rust editor and profile import dialogs, including changes made while a window is open.
- Refresh the open Rust session log as the worker records transfers. Live file errors and progress paths mask the configured API key.
- Use the current upload's Immich ID when assigning a replacement photo to another overlapping folder's album before local cleanup. Keep the replacement if that assignment fails.
- Retry local removal after a verified upload when a folder becomes writable or a file is unlocked. The Rust watcher shows the recorded transfer time and checks the current file against Immich again before removing it.
- Keep the previous successful sync time when saving a photo's transfer mapping fails. The Rust worker now saves the completed upload or download and its account time in one SQLite transaction.
- Keep backslashes in Linux album directory names when switching from .NET. Older Rust mirrors can move a verified album to its native directory while preserving the original files and transfer history.
- Keep downloading photos from other albums and the library root when an Immich album has a reserved local directory name. Existing photos and their mappings remain available while the album title is corrected.
- Explain missing Immich permissions in the Rust Connection tab and show which folder settings can still be applied.
- Show the saved API key on request after reopening or importing a profile in the Rust desktop. The Connection tab keeps a newly entered replacement separate until you save it.
- Bind **Scan once** in the Rust desktop to the settings shown in the editor. After another process saves a different folder or server, the editor asks you to reload before scanning.
- Keep downloading other photos when an Immich original has a filename the Rust mirror cannot use. Linux preserves a literal backslash in the original filename. Windows reports that photo and retains its server original.

- An unavailable Immich original no longer holds up the other downloads in a small batch. The watcher retries it after first attempts for other photos.
- The Rust folder editor shows which files a bidirectional source synchronizes. A named album uses the top level. An empty album name maps albums to subfolders. Returning to upload mode restores the saved subfolder preference. Linux folder exclusions remain editable for filenames containing a backslash at the top level.

- Suggest the local folder's name as the Immich album when adding an upload folder in the Rust desktop. Switching a new folder to bidirectional sync clears an untouched suggestion. Explicit and saved album choices are preserved.
- Upload a photo selected by two overlapping `uploadAll` folders only once and keep it locally if either folder retains originals. Existing equivalent mappings from an older prototype keep their row IDs after an edit.
- Accept commas, semicolons and line breaks in the Rust folder editor's extension and exclusion lists. Two filenames entered as `private.jpg;passport.jpg` now exclude both from transfers.
- Start newly added upload folders with **Include subfolders** off, matching the .NET desktop. The editor keeps each existing folder's saved selection.
- Honor .NET filename and folder exclusions for photos with supplementary Unicode characters. An imported rule such as `??.jpg` now keeps `🦊.jpg` out of the upload queue.
- Show the original folder path in GNOME sync errors when the Documents portal can resolve it. During uploads and downloads, the Windows and Linux overviews show the current filename.
- Continue syncing unassigned photos and uniquely named albums when multiple Immich albums select the same local subfolder. Report the affected folder and preserve its files until the ambiguity is resolved.
- Download one photo in the configured transfer order when several Immich originals share a free filename in a sync folder. Keep the selected photo and its mapping across restarts.
- Move a locally deleted photo from a named sync mirror to the Immich trash when separate upload inboxes contain only independent files. Keep the remote original when an inbox still holds a copy or has an unresolved transfer.
- Recover the observed local photo when it leaves a large named Immich album, including photos beyond the first 256 on Linux and local Windows NTFS. The original remains available in Immich and its other albums.
- Propagate a verified local deletion in larger two-way folders to the Immich trash on Linux and local Windows NTFS. Retain the remote original when another name still reaches the local file or a replacement invalidates the observation.
- Verify the staged SQLite history before finishing an interrupted .NET profile import. Older unpublished copies require a match with the retained standalone .NET database.
- Open the imported .NET profile on ordinary Rust desktop and background launches. If the saved import cannot be opened, show a recovery window with a retry action.
- Open the saved file-log directory from the Rust desktop, including relative paths in an imported profile. GNOME journal logging and a missing Windows event source now show worker activity from earlier sessions.
- Retry a prototype upload for a requested album when its successful HTTP response omits the asset ID needed to finish the assignment.
- Keep the selected writable profile recoverable when the Rust prototype is interrupted during a .NET profile import on Windows x64 or Linux x64.
- Resume pending `uploadNew` files after stopping and reopening the Rust prototype. Files first seen while the watcher is stopped retain the normal startup behavior.

- Preserve the local upload inbox file when Immich acknowledges an upload but the Rust worker cannot verify the returned asset ID, active status and complete original bytes.
- Reopen a normally closed SQLite WAL profile in the Rust worker, preserve the original database and configuration before writing, and show the saved transfer time when the editor reopens.

## [3.0.4] - 2026-11-13

### Fixed

- Reopen Linux watch subfolders inside an existing Documents grant in the Rust feasibility client. The client walks from the granted directory and reads the display label from the opened subfolder.
Maintenance release focused on Windows distribution; Linux application behavior is unchanged. Configuration and stored data remain compatible; no migration is required.

Before updating, choose Quit in the Windows tray menu. If an application process remains running, the installer safely aborts before removing the existing version; close the application and retry. Automatic installer-driven shutdown is not guaranteed. (Windows)

- Request application shutdown and abort on remaining processes before Windows MSI upgrades remove the old payload; perform removal inside the rollback transaction and validate the compiled sequence during packaging. (Windows)
- Isolate Windows MSI build intermediates by architecture and verify the compiled platform/version to prevent reuse of stale installer output. (Windows)
- Keep generated WinGet manifests free of manually authored icon metadata, which the community repository rejects under its publisher policy. (Windows)

## [3.0.3] - 2026-11-11

Maintenance release delivering the reviewed Avalonia component-license correction and D-Bus compatibility update. Configuration, stored data and supported integrations remain compatible; no migration is required.

### Fixed
- Align the application and protocol-test D-Bus dependencies at 0.94.1 with Avalonia 12.1.6 to resolve restore downgrades while retaining portal-based Linux integration.
- Preserve the offline NuGet cache across Flatpak build commands so final package provenance verification succeeds.
- Recover CI system-package installation when the default Ubuntu mirror cannot resolve, while retaining signed package verification.

### Changed
- Build the Linux UI with reproducible reduced Avalonia/Fluent 12.1.6.1 packages from reviewed 12.1.6 sources, excluding incompatible unused component implementations and resources while preserving application controls and popup behavior.
- Pin the reconstruction SDK, restrict private package sources and verify restored/published assembly bytes against rebuilt archives; retain upstream and supplementary license notices.

## [3.0.2] - 2026-11-11

Maintenance release containing all reviewed main changes since 3.0.1. Configuration, stored data and supported integrations remain compatible; the HTTPS-by-default requirement introduced in 3.0.0 remains unchanged.

### Fixed
- Prevent SocketIO reconnects after realtime shutdown with bounded graceful disconnect and explicit connection-lifetime guards.
- Preserve YAML-sensitive configuration strings such as the literal `null` when saving and reloading settings.
- Retain both upstream MIT license texts for YamlDotNet 18.1.0 so native Flatpak packaging succeeds.
- Correct the Dependabot xUnit ignore requirement so NuGet update jobs can run while retaining the exclusion of xUnit 4 and later.

### Changed
- Adapt realtime transports to SocketIOClient 4.0.5 while preserving origin, redirect and message-size guards and retaining exact upstream MIT notices.
- Update the build-only branding generator to Svg.Skia 5.2.3 with reviewed upstream notices; application rendering dependencies remain unchanged.
- Update pinned checkout and .NET setup actions to v7.0.1 and v6.1.0, retaining existing workflow permissions and .NET 10 support.
- Update YAML configuration serialization to YamlDotNet 18.1.0, with regression coverage for YAML-sensitive configuration strings.
- Align the Windows hosting package with the reviewed Microsoft.Extensions 11.0.0 dependencies while retaining .NET 10 support. (Windows)
- Update GitHub Script to v9 and verify CommonJS helper loading and read-only GitHub API access in CI.
- Update the build-only branding generator to SkiaSharp 4.155.0; application rendering dependencies remain unchanged.
- Update the pinned Pages artifact uploader to v5 and validate upload/download archive compatibility in CI without deploying the website.

## [3.0.1] - 2026-11-11

Maintenance release containing the reviewed updates and fixes merged since 3.0.0. The HTTPS-by-default migration requirement introduced in 3.0.0 remains unchanged.

### Security
- Restrict Flatpak release tooling to the trusted default-branch checkout and reject a different release target before executing repository scripts, preventing mixed release inputs and removing the dynamic-checkout cache-poisoning path. Scope Git ownership trust to the exact checkout workspace for container builds.

### Fixed
- Restore Flatpak packaging for Microsoft.Data.Sqlite 11.0.0 by preserving the exact upstream MIT license for both Sqlite packages and refreshing attribution.
- Retain the xUnit v3 framework version compatible with Avalonia headless tests while updating xUnit v2 and the Visual Studio test runner; preserve serial GUI execution and the existing VSTest workflow.
- Restore Flatpak packaging for Microsoft.Extensions 11.0.0 updates by recording reviewed MIT supplements for the complete resolved Microsoft/System package set.
- Prevent concurrent watcher/polling callbacks from trashing the same remote asset twice, and retain failed deletion mappings for polling retries.

### Added
- Weekly Dependabot checks for NuGet packages and SHA-pinned GitHub Actions, with related NuGet packages grouped for review and bounded open update PRs.

### Changed
- Update Microsoft.Extensions and Microsoft.Data.Sqlite to 11.0.0, with reviewed upstream license notices retained in Flatpak packages.
- Update pinned artifact upload/download, Pages configuration/deployment and Node setup actions; retain manual dependency review and disabled automatic merging.
- Record dependency compatibility reviews, validation results and deferred upgrades in the maintenance documentation.

## [3.0.0] - 2026-11-10

This major release requires migration for existing HTTP connections: use HTTPS or explicitly enable immich.allowInsecureHttp. Review the configuration and watch-root security documentation before upgrading installations that depend on linked folders or limited filesystem capabilities.

### Security
- Require HTTPS for Immich by default, with an explicit documented `allowInsecureHttp` migration option for trusted legacy HTTP installations.
- Write Linux configuration containing API keys atomically with owner-only permissions; use a verified private directory for single-instance state.
- Bound API response sizes and download resources, reject incomplete remote inventories before cleanup, and finalize downloads without replacing local files.
- Refuse linked watch entries and scope folder-driven album mutations to newly created, explicitly recorded IDs; revoke folder authority after worker restarts and failed renames.
- Pin watched directory identities and use retained file/directory handles for transfers, enumeration, cleanup, timestamp recovery and folder renames, preventing concurrent directory replacements from redirecting access.
- Pin CI actions, the Flatpak build image and WinGet submission binary; restrict release job tokens and validate dispatcher tags outside executable source.

### Added
- Signed GitHub Pages Flatpak repository for x86_64 and aarch64, with `.flatpakrepo`/`.flatpakref` installation, normal Flatpak updates, and release-triggered deployment alongside existing GitHub Release bundles.

### Changed
- Require supported secure filesystem primitives and reserve .ifw-internal- paths for protected transactions. Windows can block moves of active watch directories; Linux retains outer transaction containers after shutdown or cache eviction.
- Retry a successful upload before later local cleanup after a restart or deletion failure; stored size and modification time alone no longer authorize deletion.
- Updated the contributor workflow with maintained project/status records, automatic checkpoint guidance, and focused Codex agent profiles.

## [2.11.3] - 2026-09-21

### Fixed
- Check destination directory write access before downloading originals, so an unwritable sync folder reports one source error instead of retrying every pending asset. Retry the check on the next pull and keep independent sources active.
- Show resolved host folder paths in overview sync errors while retaining Linux portal access paths for file operations and diagnostic logs.
- Ignore native deletion events for temporary and excluded files before accessing sync state, and wait for durable completion in download-order tests to prevent Windows database cleanup races.

## [2.11.2] - 2026-09-14

### Fixed
- Kept the Linux window hidden after closing it when the desktop tray host disappears or reconnects. Missing-tray window fallback now applies only to the initial background startup.

## [2.11.1] - 2026-09-10

### Added
- Prepared release-triggered Flathub updates with immutable source validation, a combined offline NuGet feed for x86_64 and aarch64, native architecture build checks, and opt-in update pull requests and approved automerge.
- Added native x86_64 and aarch64 Flatpak candidate builds and repository lint to CI before release publication.

### Fixed
- Routed Linux notifications through the desktop Notification portal and removed direct notification-daemon access from the Flatpak sandbox.
- Clarified the Immich server/API-key setup requirements and community-client identity in the Linux app metadata.
- Updated Flatpak to Freedesktop 26.08 with a pinned, build-only Microsoft .NET SDK for both architectures.
- Included NuGet license texts, native/.NET third-party notices, and source-backed supplemental attribution in Flatpak packages.

### Documentation
- Replaced the deferred Flathub plan with current submission requirements, activation instructions, validation boundaries, and GitHub-bundle migration guidance.

## [2.11.0] - 2026-09-09

### Fixed
- Skipped native Linux D-Bus tests explicitly on other operating systems so the Windows solution test job remains compatible.
- Stabilized upload-order regression checks by waiting for completed transfers before shutdown, preserving coverage of deliberate cancellation retries.
- Made D-Bus disposal checks deterministic by accepting documented queued-call shutdown outcomes and waiting for confirmed tray-name withdrawal.
- Applied download order globally across sync sources, albums and unassigned assets, using original creation time first so newer photos in later albums no longer wait behind older unassigned files.
- Restored original creation dates for downloads: Linux uses the modification date; Windows sets the creation date and preserves the remote modification date. Existing unchanged download mappings are corrected with durable recovery that prevents timestamp-only reuploads.
- Enabled Flatpak tray integration through the app's own D-Bus namespace, with menu actions and recovery when the desktop tray host returns.
- Resolved original folder display paths using sandbox-accessible document metadata and opaque portal IDs while retaining granted access paths for synchronization.
- Removed untouched automatic album suggestions when selecting bidirectional sync and reported missing named albums as actionable sync errors with automatic recovery.
- Packaged the current generated square PNG icon instead of stale or non-square launcher assets.
- Brought Linux configuration apply and initial access checks in line with Windows, including local validation, required Immich permissions, shared YAML writing, and explicit failure states.
- Applied configured startup language on Linux and preserved language preferences when saving on both platforms.
- Waited for desktop portal approval before confirming Linux autostart, requested it once on fresh setup, and preserved the choice when hiding the window. Permission dialogs no longer block the UI.
- Restored Linux tray restart, live localized status tooltips, semantic status colors, and graceful explicit shutdown while retaining Flatpak-specific tray and startup behavior.

### Added
- Added a portal folder replacement action that preserves source settings and a Flatpak-safe session log viewer for Journald logging.
- Added Linux headless GUI regressions, isolated portal protocol tests, and configuration-apply/autostart/language coverage.

### Changed
- Replaced the app logo with an open golden folder and a compact five-color flower inspired by Immich. The transparent SVG has no white outlines or outer padding, allowing generated icons to use the full available width.

## [2.10.1] - 2026-09-08

### Fixed
- Restored Last Sync from the per-user synchronization database when starting a new session, before contacting Immich. Successful uploads and downloads persist the same timestamp shown in the UI.
- Kept transfer history after local deletion and state cleanup, isolated it by Immich account context, and prevented late completions from a previous worker from replacing the current account's displayed history.
- Initialized existing installations' history once from available synchronized records. Empty scans, failures, skips, and later metadata-only changes do not advance Last Sync.

## [2.10.0] - 2026-09-08

### Added
- Added sidebar navigation for Overview, Folders, Connection, and Settings on Windows and Linux, with a compact folder list and an editor for the selected source.

### Changed
- Grouped folder settings into General, File filters, and Advanced tabs, and application settings into General, Transfer, and Logging tabs.
- Kept live status, save/apply actions, logs, and operation messages outside the scrolling page content. Existing configuration fields, sync behavior, Linux portal access, and platform actions remain available.
- Retained source drafts while switching folders and pages, selected newly added sources, and restored the selected source after applying configuration where possible. No configuration or sync-state migration is required.

### Documentation
- Added a desktop-interface guide mapping every previous control to its new location, with upgrade guidance and feature-parity validation.

## [2.9.1] - 2026-09-08

### Fixed
- Kept input placeholders inside their controls so collapsing Advanced options, hiding fields, or scrolling cannot leave floating placeholder text over other settings. (Windows)
- Preserved fair upload retries when using timestamp ordering: first attempts precede retries, and upload progress remains separate from downloads between batches.

## [2.9.0] - 2026-09-08

### Added
- Added a global transfer-order setting for uploads and downloads, with newest files first by default and an oldest-first alternative.

### Changed
- Moved local deletion after upload into each source's renamed Advanced options section on Windows and Linux.
- Collapsed permission details by default while retaining the overall result in the expander heading. The heading shows OK only when every listed permission passes.
- Replaced Current sync and the separate pending-file count with Sync status. Inactivity is shown without file counts; active files and sync errors show processed and total file counts. Progress continues across successive upload batches while the ready queue remains nonempty.

### Fixed
- Kept transfer errors separate from server connectivity details so a successful server check cannot hide a sync failure.
- Retained download errors across albums in the same scan and cleared recovered pull errors after a successful later scan, including scans with no pending downloads.
- Restored missing sync-mode and log-target labels and corrected the read-only Windows update-notice binding discovered during UI validation.

## [2.8.2] - 2026-09-08

### Fixed
- Upload retries are now scheduled fairly so one failing file no longer exhausts every retry before other queued or newly detected files can upload.
- Permanent upload rejections such as unsupported media formats are no longer queued indefinitely, and batch progress now advances after failed files.

## [2.8.1] - 2026-09-08

### Fixed
- Fixed a Windows startup crash caused by the update notification text binding attempting to write to a read-only view-model property.

## [2.8.0] - 2026-09-04

### Added
- Added a best-effort startup update check that links to a newer stable GitHub release from the version display without interrupting application startup when the check fails.

### Changed
- GitHub releases now publish x64 and ARM64 Windows MSIs and Linux Flatpak bundles atomically from the same commit, and WinGet submissions include both Windows architectures. Linux distribution uses the GitHub sideload bundles while Flathub publication remains postponed.

## [2.7.0] - 2026-09-01

### Added
- Added a per-source `deleteAfterUpload` option for `uploadNew` and `uploadAll` folders. When enabled, verified local uploads are permanently deleted, allowing a watched folder to act as an Immich inbox.

### Changed
- Previously verified uploads are also cleaned up after the option is enabled, but only while their size and UTC modification time still match the persisted upload state.
- Local deletion failures retain their synchronization state and are retried without uploading the file again. The option is always ignored for bidirectional `sync` sources.

## [2.6.1] - 2026-09-01

### Fixed
- Fixed Windows MSI ICE60 validation warnings by assigning an explicit language to the native SQLite library packaged by WiX.
- Updated the GitHub release action to `softprops/action-gh-release@v3`, which runs on the supported Node 24 runtime.

## [2.6.0] - 2026-09-01

### Added
- Added one shared, per-user SQLite synchronization database for all watched folders. The database is stored beside `config.yaml` and keeps account-, source-, and relative-path-specific transfer state without storing API keys.
- Added background startup reconciliation using file size and UTC modification time so unchanged files are skipped without hashing or transfer.
- Added persistent tombstones and move state so local and remote deletions or renames remain consistent across application restarts.

### Changed
- Uploads are recorded only after the transfer, album assignment, and a final unchanged-file check succeed. Downloads are recorded only after the temporary file has been atomically renamed into place.
- Corrupt synchronization databases are quarantined with a timestamp and replaced by a fresh database for a safe bootstrap.
- Updated the SQLite dependency set to use the current SQLitePCLRaw native bundle explicitly.

## [2.5.3] - 2026-05-24

### Changed
- Disabled the Avalonia StatusNotifierItem tray inside the Flathub build after Flathub rejected the broad KDE D-Bus own-name grant required by the current implementation; the app now shows a window banner explaining that tray support will return once a Flatpak-safe tray backend is available.

## [2.5.2] - 2026-05-23

### Changed
- Renamed the Flatpak app ID to `io.github.voltkraft.immich-folder-watch`
  so Flathub's GitHub app-ID URL check resolves to the upstream repository.
- Updated the Flathub manifest to freedesktop runtime 25.08 and the .NET 10
  SDK extension for 25.08.
- Moved the Linux Flatpak packaging to X11/XWayland display access after
  validating that the current Avalonia Linux backend still initializes X11,
  and removed linter-blocked portal bus-name grants.
- Restored the StatusNotifierItem tray permissions. The broad KDE D-Bus
  own-name grant is required by Avalonia's current SNI implementation and
  must be reviewed as a Flathub linter exception before publication.
- Updated the Linux UI package set to Avalonia 12.0.3.

## [2.5.1] - 2026-05-14

Release-infrastructure cut. 2.5.0 shipped Windows-only: the release
runner never managed to build the Linux `.flatpak` bundle reliably.
Rather than keep fighting an in-CI Flatpak build, the Linux distribution
channel moves to **Flathub**, which builds the app on its own
infrastructure from the manifest under `packaging/flatpak/flathub/`.
2.5.1 restores the Windows MSI release lane and removes the broken
in-CI bundle build.

### Changed
- **Release pipeline simplified to a single Windows-MSI lane.** The
  `build-flatpak` job and its local-source build machinery — the
  `source.tar.gz` archive, the resolved/normalized manifest, the
  internal `type: dir` manifest, and the `resolve`/`normalize`/`stage`
  helper scripts — are removed. `publish-release` no longer depends on
  a Flatpak build. Linux is distributed via Flathub.
- **`ci.yaml` `lint-flatpak`** now dry-parses the Flathub manifest
  under `packaging/flatpak/flathub/` instead of the removed internal
  manifest.
- **`README.md`** updated for cross-platform availability — Windows and
  Linux badges, cross-platform description, and a Linux install section
  pointing at Flathub / a from-source build.
- **`metainfo.xml`** `<releases>` block hand-curated for the 2.5.0
  Linux release.

### Fixed
- **`tools/BrandAssetGen/BrandAssetGen.csproj` GenerateBrandAssets target.**
  Replaced `dotnet run --no-build` with a direct `dotnet "$(TargetPath)"`
  invocation so the brand-asset generator runs cleanly when App.csproj
  / App.Linux.csproj propagate `--runtime <RID>` into the
  `ProjectReference` (the previous form looked at `bin/Release/net10.0/`
  but outputs landed at `bin/Release/net10.0/<rid>/`).

No app-level changes; the Windows MSI behaves identically to 2.5.0 —
only the release pipeline and packaging docs changed.

## [2.5.0] - 2026-05-10

The first **Linux release** of Immich Folder Watch. Ships as a Flathub Flatpak
(also available as a `.flatpak` sideload bundle on GitHub Releases) with full
feature parity to the Windows tray app: watch sources, batch upload, per-folder
sync modes, album rename propagation, Socket.IO realtime, English/German UI
with auto-detect. Windows behavior is unchanged — same MSI, same Event Log
integration, same upgrade path from 2.4.x.

### Added
- **Linux Flatpak head** (`io.github.voltkraft.immich-folder-watch`) — Avalonia
  GUI on Wayland and X11, freedesktop runtime 24.08, .NET 10 SDK extension.
  Self-contained `linux-x64` publish.
- **D-Bus FileChooser portal** for picking watch sources. Returns doc-portal
  handles (`/run/user/<uid>/doc/<id>/...`) the watcher resolves into the host
  path via `org.freedesktop.portal.Documents.Info`. The settings window shows
  the host path while the watcher reads the FUSE mount.
- **Doc-portal handle persistence** — sources survive app restart and host
  reboot via tokens stored in `config.yaml` and re-resolved through
  `Documents.Lookup` on startup. Invalid tokens surface a "Re-pick folder"
  banner per source rather than crashing.
- **Polling sweep alongside `FileSystemWatcher`** — inotify events do not
  propagate through the Flatpak xdg-document-portal FUSE mount, so a 5-second
  polling sweep detects new files and deletions on watched sources. Required
  for both upload-on-create and bidirectional-sync delete propagation.
- **Background portal opt-in** (GNOME 46+). Closing the window keeps the
  worker running; the app appears in Quick Settings → Background Apps.
- **StatusNotifierItem (SNI) tray icon** on KDE Plasma and on GNOME with the
  AppIndicator extension. Open / Quit menu. Falls back to a window-only
  banner with Background-Apps guidance if the SNI watcher is missing.
- **journald log target** as the Linux default, mirroring EventLog on Windows.
  Uses the .NET systemd console formatter (priority-prefixed lines visible
  via `journalctl --user -t io.github.voltkraft.immich-folder-watch.desktop`).
  File target available too with rolling logs under
  `~/.var/app/<id>/data/Immich Folder Watch/logs/`.
- **inotify pre-flight + Windows-config guard.** Clear startup errors when
  `fs.inotify.max_user_watches` is exhausted, or when a config carrying a
  Windows-style absolute path (e.g. `C:\Users\...`) is loaded on Linux.
- **Live theme + language switching.** GNOME color-scheme propagates into
  the Avalonia FluentTheme; the language dropdown switches the UI without
  a restart. New `auto` value picks the OS locale via SystemCultureSnapshot.
- **Hidden-window autostart.** The Background-portal autostart toggle launches
  the app with `--background`; the GUI stays hidden but the worker bootstraps
  immediately (`AppHost.EnsureBootstrappedAsync` runs even when the window
  is suppressed).

### Changed
- **Cross-platform refactor.** New `App.Shared` project hosts the portable
  MVVM (MainWindowViewModel, Localization, ConfigVerificationRunner) used by
  both the WPF and Avalonia heads. Core gains `IPlatformPaths`,
  `IPlatformLoggingCapabilities`, and a journald-aware logging pipeline.
  Windows code paths are mechanical-only renames; the WPF app and MSI build
  the same as 2.4.0.
- **Sync-mode dropdown binds via `SelectedItem`** to a per-row
  `SelectedSyncModeOption` instance (Avalonia 11.3.x's
  `SelectedValueBinding` doesn't reliably reflect saved values inside an
  `ItemsControl` data template). The saved sync mode now sticks across
  restarts on Linux.

### Fixed
- **Bidirectional sync, both directions.** Local deletes propagate to Immich
  even on FUSE doc-portal mounts (the polling sweep replaces the missing
  inotify delete event). Immich-side deletes propagate locally via a new
  `PropagateRemoteDeletes` pass that diffs the remote asset-id set against
  the local `_pathToAssetId` map.
- **Re-download race.** Deleting a file locally no longer caused Immich's
  next pull to download it back. Two fixes: a 120 s asset-id tombstone set
  before the trash call (with rollback on failure), and a path-level
  tombstone for unmapped deletes. A polling sweep is forced before each
  pull so local deletes always reach Immich first.
- **Tray-init crash.** `Avalonia.FreeDesktop.DBusTrayIconImpl.CreateTrayIcon`
  raised `org.freedesktop.DBus.Error.ServiceUnknown` from a fire-and-forget
  Task that bypassed the synchronous try/catch and unobserved-task net.
  A scoped `Dispatcher.UnhandledException` filter now catches it and falls
  back to the Background-Apps banner.

### Notes
- **App ID**: `io.github.voltkraft.immich-folder-watch`. Flathub listing
  follows separately via the maintainer-review process — until then,
  install the `.flatpak` bundle from this release with
  `flatpak install --user immich-folder-watch-2.5.0.flatpak`.
- **Tested on**: Fedora 44 + GNOME 46 + AppIndicator extension. KDE Plasma 6
  pass deferred; flagged on the Flathub submission for community feedback.
- **Windows MSI** ships from the same release. No Windows-side changes vs.
  2.4.0.

## [2.4.0] - 2026-04-27

Adds the **Windows Event Log** as the default log target. The dedicated Event
Log named "Immich Folder Watch" is registered by the MSI installer; the GUI
gains a Log Target dropdown and the **Open Logs** button now opens the
relevant location (Event Viewer for the event log, Explorer for files).

### Added
- **`logging.target` config field** with values `eventLog` (default) and
  `file`. Missing or unknown values normalize to `eventLog`, so pre-2.3
  configs load unchanged and switch to Event Log on next save.
- **Settings UI: Log Target dropdown.** When `eventLog` is selected, the
  **Log Directory** field, **Use Default** button and the absolute-path hint
  are hidden (they are only meaningful for the file target).
- **MSI: dedicated custom Event Log registered at install time.** The
  installer creates `HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Immich
  Folder Watch` and a same-named source under it, so the dedicated log
  appears in Event Viewer immediately after install. The component is
  removed on uninstall (entries are kept by Windows convention).
- **Robust fallback** when the Event Log source is missing (e.g. xcopy or
  developer install): the app keeps writing to the configured log directory
  via the existing file appender and surfaces a warning string in the UI.

### Changed
- **"Open Logs" button** now branches on `logging.target`: Event Log →
  `eventvwr.exe /c:"Immich Folder Watch"` (opens straight to the dedicated
  log); File → opens the log directory in Explorer (existing behavior).
- **`AppConfigValidator`** no longer requires `logging.logDirectory` to be
  set or absolute when `logging.target` is `eventLog`.

### Fixed
- **MSI now removes any stale `Immich Folder Watch` source from the standard
  `Application` log on install.** A pre-existing source there (left over from
  a previous run, third-party tool, or test) would otherwise hijack our
  writes: `EventLog.WriteEntry` enforces source/log alignment and throws
  when they mismatch, and `Microsoft.Extensions.Logging.EventLog` silently
  swallows that exception — making the dedicated log appear empty even
  though the provider was active. The MSI's
  `EventLogRegistrationComponent` now performs a `RemoveOnInstall` of
  `HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application\Immich
  Folder Watch` before writing the canonical registration under the
  dedicated log.
- **`EventLogSourceProbe` now verifies log/source alignment**, not just
  source existence. If the source is registered under a different log,
  the app falls back to file logging with a localized
  `Op_EventLogSourceMisalignedFormat` warning that names the wrong log,
  instead of writes silently disappearing.

### Notes
- Existing on-disk file logs from previous versions are preserved but no
  longer appended to once the target switches to `eventLog`. Switch back
  to **File** in the settings to resume writing to disk.
- The Event Log target is only available on Windows. The app is
  Windows-only by TFM, so this is not a behavior change in practice.

## [2.3.2] - 2026-04-20

A follow-up to 2.3.1 that closes the last missing symmetry gap in `sync` mode:
renames now propagate in both directions between local subfolders and Immich
albums. It also fixes a startup hang where a misbehaving Immich Socket.IO
endpoint could block the worker loop indefinitely.

### Added
- **Bidirectional subfolder ↔ album rename in `sync` mode
  (subfolders-as-albums variant).**
  - Renaming a first-level local subfolder now renames the matching Immich
    album via `PATCH /albums/{id}`. The `_pathToAssetId` map is re-keyed from
    the old to the new prefix so subsequent deletes/moves still target the
    right assets.
  - Renaming an album on Immich now renames the corresponding local subfolder.
    The worker tracks an `album.Id → local-dir-name` map seeded from the
    initial album list and refreshed on every pull; when an album id reappears
    under a different (sanitized) name, the local directory is moved to match.
  - Conflicts (a folder/album with the target name already exists) are logged
    as warnings and leave the existing state untouched — no clobber.
  - New `IImmichAssetClient.RenameAlbumAsync` + `RenameAlbumResult` model
    (404 is idempotently surfaced as `AlbumMissing`, 409 as a conflict
    warning).
  - New `album.update` probe in `ImmichAccessChecker` (gated on
    `requireSyncPermissions`); the GUI's **Verify Immich Access** check now
    covers it alongside the existing `album.delete` / `album.read` /
    `album.create` / `albumAsset.*` / `asset.*` probes.

### Fixed
- **Worker could hang on an unresponsive Socket.IO endpoint.** When the Immich
  instance did not accept the Socket.IO handshake (wrong reverse-proxy path,
  WebSocket disabled, etc.), `SocketIOClient.ConnectAsync` — configured with
  `Reconnection = true` and `ReconnectionAttempts = int.MaxValue` — never
  returned, which blocked `FolderWatchWorker.ExecuteAsync` before the debounce
  / flush / poll loop could start. Symptom: files queued by the initial scan
  and by in-flight `FileSystemWatcher` events never got uploaded, and no
  `Uploading batch` log line ever appeared. The connect is now fired on a
  background `Task.Run`, so the polling loop starts immediately and the
  realtime channel joins in once the socket succeeds (if ever).

## [2.3.1] - 2026-04-20

A follow-up to 2.3.0 focused on making the new `sync` mode feel like a
Nextcloud-grade sync client and on closing the remaining symmetry gaps between
local subfolders and Immich albums.

### Added
- **Realtime downstream sync via Immich Socket.IO.**
  - New `IImmichRealtimeClient` interface (Core) and `ImmichRealtimeClient`
    implementation (Immich project, built on `SocketIOClient` 3.1.2).
  - Subscribes to `on_upload_success`, `on_asset_trash`, `on_asset_delete`,
    `on_asset_update`, `on_asset_restore`, `on_album_create`, `on_album_update`,
    `on_album_delete`, and `on_album_invite`. Any matching event triggers an
    immediate pull on the next 1-second tick of the worker loop.
  - Connects to the Immich root (derived from `ImmichServerApiUrl` by stripping
    the trailing `/api`), authenticates via the `x-api-key` extra header, and
    auto-reconnects on disconnect. Connection failures degrade gracefully to
    the existing polling path.
- **Subfolder ↔ Album symmetry in `sync` mode (subfolders-as-albums variant).**
  - Creating a first-level subfolder now creates the matching Immich album.
  - Deleting a first-level subfolder trashes any assets the app still has
    tracked under that folder, then deletes the Immich album.
  - Renaming a first-level subfolder ensures the new album name exists (rename
    of album membership for existing files is logged as a caveat).
  - New `IImmichAssetClient.EnsureAlbumAsync` / `DeleteAlbumAsync` and result
    models `EnsureAlbumResult` / `DeleteAlbumResult` (404 on delete is
    idempotently treated as success).
  - New `album.delete` probe in `ImmichAccessChecker` (gated on
    `requireSyncPermissions`).
- **Symmetric upload/download status prefix.** Uploads now render as
  `Upload: <filename>` to match the `Download: <filename>` line
  (`Strings.Status_UploadingPrefix`).

### Changed
- **Album pull interval shortened from 60 s to 10 s.** The realtime socket
  makes this interval a safety net rather than the primary trigger, but 10 s
  already gives Nextcloud-level perceived latency when the socket is offline.
- **Default extensions cover Immich's full supported media list.** The
  bootstrapped list for a new source in the Windows GUI — and the example
  config at `packaging/windows/config.windows.example.yaml` — now includes
  all 66 extensions Immich accepts: common images (avif, bmp, gif, heic,
  heif, hif, insp, jp2, jpe, jpeg, jpg, jxl, png, psd, svg, tif, tiff, webp),
  RAW formats (3fr, ari, arw, cap, cin, cr2, cr3, crw, dcr, dng, erf, fff,
  iiq, k25, kdc, mrw, nef, nrw, orf, ori, pef, raf, raw, rw2, rwl, sr2,
  srf, srw, x3f), and videos (3gp, 3gpp, avi, flv, insv, m2t, m2ts, m4v,
  mkv, mov, mp4, mpe, mpeg, mpg, mts, vob, webm, wmv).

### Fixed
- **Permission check state no longer resets on Save.** `MainWindowViewModel.Load`
  now accepts a `resetImmichCheckStatus` flag, and the save path reloads the
  config without clearing the last "Verify Access" result — the badge stays
  where it was before the save.
- **Installer lifecycle.** Uninstall/upgrade paths close the running app
  cleanly (WPF `Application.SessionEnding` handler + WiX `util:CloseApplication`
  with `EndSessionMessage`/`CloseMessage`/`TerminateProcess` fallback), and
  an `MMajorUpgrade` now relaunches the tray app after `InstallFinalize`
  via a `WixShellExec` custom action.

### Infrastructure
- Project, packaging, and release defaults updated to `2.3.1`.
- New `SocketIOClient` 3.1.2 dependency in `ImmichFolderWatch.Immich`.

## [2.3.0] - 2026-04-20

This release introduces per-folder **sync modes**. Each watched source can now
choose how it interacts with Immich: upload only files that appear during
runtime (default, matching the previous behavior), upload the full folder
contents, or keep the folder bidirectionally synchronized with Immich.

### Added
- New `watch.sources[].syncMode` YAML setting with three values:
  - `uploadNew` (default): only new files that appear while the app is running
    are uploaded; pre-existing files are ignored. Preserves the legacy
    behavior end-to-end, so pre-2.3 configs load and run unchanged.
  - `uploadAll`: on start, enqueues every file already in the folder, then
    continues to upload newly added files. No downloads.
  - `sync`: full bidirectional reconciliation with Immich. Two shapes are
    supported based on `albumName`:
    - `albumName` **set** — flat single-album sync. All files in the source
      root mirror the named album. Subfolders are ignored
      (`includeSubdirectories` is forced off).
    - `albumName` **empty** — subfolders-as-albums sync. The root folder
      mirrors all Immich assets without an album, each first-level subfolder
      mirrors the Immich album with the same name, new subfolders become new
      albums, and new Immich albums become subfolders
      (`includeSubdirectories` is forced on).
    Local deletions move the corresponding Immich asset to the trash, and
    moving a file between the parent folder and a subfolder (or between two
    subfolders) updates the asset's album membership on Immich to match.
- `IImmichAssetClient.GetAlbumAssetsAsync` and
  `IImmichAssetClient.DownloadAssetAsync` on top of the Immich routes
  `GET /albums/{id}` and `GET /assets/{id}/original`. Downloads stream to a
  `.downloading` temp file and are moved atomically on completion.
- `IImmichAssetClient.ListAlbumsAsync`, `GetUnassignedAssetsAsync`
  (paginated `POST /search/metadata` with `isNotInAlbum:true`),
  `AddAssetsToAlbumAsync`, `RemoveAssetsFromAlbumAsync`
  (`DELETE /albums/{id}/assets`), and `TrashAssetsAsync`
  (`DELETE /assets` with `force:false`) for the new sync semantics.
- Four new rows in the Immich **Verify Access** permission list:
  `asset.download`, `asset.read`, `asset.delete`, `albumAsset.delete`.
  `ImmichAccessChecker` probes each endpoint with a deliberately invalid id
  and treats `400`, `404`, and `422` as "endpoint reachable, permission ok"
  and `403` as a denial. These probes only **block** config verification when
  at least one source uses `syncMode: sync`; for pure upload configs they
  stay informational (mirrors the existing album-permission gating).
- New **Sync Mode** dropdown on every watched-folder card in the Windows GUI,
  with localized labels and an inline description of the selected mode. The
  `Include subdirectories` checkbox is hidden for `sync` sources.
- New localization strings for the sync-mode UI and the three new permission
  rows in English and German (`UI_SyncMode`, `SyncMode_UploadNew`,
  `SyncMode_UploadAll`, `SyncMode_Sync` and their `_Description` counterparts;
  `Permission_AssetRead`, `Permission_AssetDelete`,
  `Permission_RemoveAssetFromAlbum`).

### Changed
- `FolderWatchWorker` now seeds existing files on start for `uploadAll` and
  `sync` sources (uploads benefit from Immich server-side dedup via the
  `deviceAssetId` hash, so restarts don't re-upload already-known files),
  builds a local-path → Immich-asset-id map on start for `sync` sources, and
  periodically pulls album and unassigned assets for `sync` sources.
- Rename/move events on `sync` sources no longer just log; they now update
  the Immich album membership of the renamed asset, and local deletions
  trash the corresponding Immich asset instead of being ignored.
- Windows GUI, YAML loader/writer, and config model now round-trip the new
  `syncMode` field; unknown or missing values normalize to `uploadNew`.
- Project, packaging, and release defaults updated to `2.3.0`.

## [2.2.0] - 2026-04-20

This release makes the Windows GUI follow the active Windows 11 design system
end-to-end: light/dark chrome, the user's accent color, and live updates when
either setting changes — no restart required.

### Added
- Live detection of the Windows accent color from
  `HKCU\Software\Microsoft\Windows\DWM\AccentColor` in `ThemeWatcher`, with
  programmatic Fluent shades (`AppAccentLight1..3`, `AppAccentDark1..3`)
  published as dynamic brushes on `Application.Resources`.
- `WM_DWMCOLORIZATIONCOLORCHANGED` and `WM_THEMECHANGED` are now hooked on the
  main window alongside `WM_SETTINGCHANGE`, so changing the accent color (or
  switching light/dark) in Windows Settings updates the UI immediately.
- New theme-aware header-icon brushes (`AppHeaderIconBackground`,
  `AppHeaderIconBorder`) so the logo tile stays visible in both light and dark
  mode instead of relying on a hardcoded white overlay.

### Changed
- Primary button, focused text-box border, and info status pill now pull from
  the Windows accent color. In dark mode they use a lighter accent shade with
  black foreground (Windows 11 convention); in light mode the base accent with
  white foreground.
- Light and dark palettes retuned to Windows 11 Fluent chrome values
  (`#F3F3F3` / `#202020` base, matching card, border, surface, footer, and
  status tones) so the window chrome aligns with native Windows 11 apps.
- The header bar is now theme-aware instead of always rendering in a dark navy
  shade, so it follows the active system theme together with the rest of the
  window.
- Project, packaging, and release defaults updated to `2.2.0`.

## [2.1.0] - 2026-04-20

This release adds full UI localization. The app ships with English as the neutral
fallback and a complete German translation; the active language is detected from
the operating system by default, can be pinned in the config file, and can be
changed at runtime through a new dropdown in the GUI without restarting.

### Added
- .resx-backed localization (`Strings.resx` neutral/English, `Strings.de.resx`
  German) covering every tray menu entry, window label, watermark, status badge,
  tooltip, permission display name, and operation message.
- `LocalizationService` (singleton) that resolves `auto`/`en`/`de` to a
  `CultureInfo`, applies it to the thread and default thread cultures as well as
  `Strings.Culture`, and raises `LanguageChanged` on switch.
- `LocalizationProxy` (`INotifyPropertyChanged`) registered in `App.xaml` as
  `{StaticResource Loc}`; broadcasts `PropertyChanged(string.Empty)` on language
  change so every XAML binding refreshes immediately without reopening the
  window.
- New **Appearance → Language** dropdown in the GUI with three entries
  (`Auto (system default)`, `English`, `Deutsch`); the selection is persisted
  on the next Save.
- New YAML setting `localization.language` (`auto` | `en` | `de`). Missing,
  blank, or unknown values normalize to `auto`.

### Changed
- Tooltip composition moved from `SyncStatusProvider` (Core) to
  `TrayIconHost` (App) so it can read localized strings; Core no longer depends
  on App resources and `SyncStatusProvider.TooltipText` was removed.
- `MainWindowViewModel` now takes a `LocalizationService`, subscribes to
  `LanguageChanged`, and rebuilds all `Strings.*`-backed fields — including the
  permission status list — on language change.
- All previously hardcoded German or English UI literals in `MainWindow.xaml`,
  `MainWindow.xaml.cs`, `TrayIconHost.cs`, and `MainWindowViewModel.cs` now pull
  from `Strings.*` (English stays as the neutral fallback).

## [2.0.0] - 2026-04-20

This release replaces the Windows service model with a tray-based desktop application
and rewrites the GUI from Avalonia to WPF. The Windows executable is renamed and the
installer no longer registers a background service; existing installations are
migrated automatically.

### Added
- Native Windows tray icon with a right-click menu to open the GUI, restart sync, or
  quit, implemented on a message-only window via `Shell_NotifyIconW` and
  `TrackPopupMenuEx` so no extra top-level windows appear in Task Manager.
- System-synced dark mode for the WPF window chrome via
  `DWMWA_USE_IMMERSIVE_DARK_MODE`, and dark-aware tray context menus via
  `SetPreferredAppMode(AllowDark)`.
- `PasswordBoxHelper` attached property for two-way binding of the Immich API key
  from a `PasswordBox`, and `WatermarkBehavior` attached property for placeholder
  text on `TextBox` and `PasswordBox`.
- Autostart integration that places a shortcut in the per-user Startup folder on
  first run and launches the app hidden to the tray with `--autostart`.
- Single-instance coordinator that forwards a second launch to the running instance
  and shows its window instead of starting a duplicate.
- Migration of legacy per-machine `ProgramData\Immich Folder Watch\config.yaml` into
  the new per-user location on upgrade (`--migrate-legacy-user`).

### Changed
- **Breaking:** the Windows binary is now `ImmichFolderWatch.exe` (previously
  `ImmichFolderWatch.App.exe`). Shortcuts, scripts, and installer references have
  been updated; upgrades via MSI handle this automatically, manual launchers must be
  repointed.
- **Breaking:** the app now runs as a user-space WPF application with a tray icon
  instead of a Windows service. The previous `ImmichFolderWatch` service is stopped,
  removed, and its `ProgramData` directory cleaned up during upgrade.
- Configuration and logs moved from `C:\ProgramData\Immich Folder Watch\` to
  `%LOCALAPPDATA%\Immich Folder Watch\`.
- GUI rewritten from Avalonia 11 to WPF on `net10.0-windows`; Avalonia,
  `H.NotifyIcon.Avalonia`, Skia, and HarfBuzz dependencies removed, reducing
  install size and resident memory.
- Replaced `IHttpClientFactory` with a single `HttpClient` backed by a
  `SocketsHttpHandler` with `PooledConnectionLifetime = 10 min`, eliminating the
  2-minute handler rotation that previously caused WMI counter churn visible as
  stray Task Manager children.
- Theme changes are now detected by hooking `WM_SETTINGCHANGE` on the main window
  instead of subscribing to `Microsoft.Win32.SystemEvents`, which had been creating
  a hidden broadcast window that appeared as a nameless child in Task Manager.
- Log writer now opens files with `FileShare.ReadWrite` to prevent save-and-apply
  from racing against the active log handle during restart.
- Installer (WiX) updated to install only the GUI binary, create a desktop shortcut,
  clean up the legacy service and its data directory, and wire the user-config
  migration through `WixQuietExecCmdLine`.
- Branding asset generation now runs before `MarkupCompilePass1`, and the generated
  `app-icon.ico` / `header-logo.png` are declared as top-level `<Resource>` items so
  they are embedded correctly in the WPF resource stream.
- Project, packaging, and release defaults updated to `2.0.0`.

### Removed
- Windows service hosting (`ImmichFolderWatch` service) and the related
  service-control UI in the previous GUI.
- `Microsoft.Extensions.Http` package reference.
- Avalonia UI stack (`Avalonia`, `Avalonia.Desktop`, `Avalonia.Themes.Fluent`,
  `Avalonia.Svg.Skia`, `Avalonia.Diagnostics`) and `H.NotifyIcon.Avalonia`.
- `UseWindowsForms` dependency and the WinForms parking window it implied.

### Fixed
- Save-and-apply no longer fails with a file-in-use error on the active log file
  during the subsequent restart.
- Windows Task Manager no longer shows a nameless child process underneath the
  application entry.
- MSI upgrade now reliably chains the `QuietExec` custom actions for stopping and
  removing the legacy service and migrating user config.

## [1.6.3] - 2026-03-21

### Changed
- MSI- and WinGet-driven Windows upgrades now start the `ImmichFolderWatch` service again automatically when it was running before the upgrade and the installed ProgramData config still validates successfully.
- Project, packaging, and release defaults updated to `1.6.3`.

## [1.6.2] - 2026-03-21

### Changed
- Added a central branding asset pipeline with assets/branding/logo.svg as the single maintained source for GUI, installer, README, and future Flatpak icon derivatives.
- Windows GUI builds now generate and embed the application icon plus a header logo automatically, and the MSI package now reuses the same generated icon for ARP and the desktop shortcut.
- README and Flatpak placeholder documentation now describe the shared branding asset flow.
- The branding asset generator now disposes the SKPicture loaded from SKSvg.Load correctly.
- Project, packaging, and release defaults updated to 1.6.2.

## [1.6.1] - 2026-03-21

### Changed
- `StatusTone` and the reusable `StatusPill` control are now documented and use simpler built-in class toggling for tone updates.
- Windows GUI theme resources now use the consistent `AppButtonPrimary*` naming pattern for primary buttons.
- Version fallback handling in the GUI and daemon tests now avoids duplicated hardcoded literals, and Immich permission tone tests now assert that the permission list is populated before validating item tones.
- Project, packaging, and release defaults updated to `1.6.1`.

## [1.6.0] - 2026-03-21

### Changed
- The Windows GUI now follows the active system light/dark theme and uses theme-aware colors for cards, header, footer, buttons, and status badges.
- Status badges in the Windows GUI now use reusable tone-based styling so `Verify Immich Access`, service controls, and permission states stay readable in both light and dark mode.
- Project, packaging, and release defaults updated to `1.6.0`.

## [1.5.0] - 2026-03-13

### Added
- Per-source `watch.sources[].extensions` include lists in the daemon, GUI, and YAML config.
- Per-source `watch.sources[].excludeDirectories` and `watch.sources[].excludeFileNames` glob filters for skipping subfolders and file names.

### Changed
- Existing `1.4.x` configs that still use top-level `watch.extensions` now migrate automatically to the per-source schema when loaded and are rewritten in the new format on save.
- The Windows GUI now configures extensions and exclude lists directly on each watched source card instead of using one global extensions field.
- The Windows GUI now keeps per-source subdirectory, extension, and exclude settings inside a collapsed **Advanced Watch Options** section by default.
- New GUI watch sources and the Windows example config now prefill the full official Immich image-extension list, and `Excluded Directories` is shown only when subdirectory watching is enabled.
- Project, packaging, and release defaults updated to `1.5.0`.

## [1.4.0] - 2026-03-08

### Changed
- Uploads can now place new files into the configured `watch.sources[].albumName`, create missing albums automatically, and fail clearly when duplicate exact-name albums already exist.
- `watch.sources[].albumName` is now optional. Leaving it empty uploads files without assigning them to an album.
- The Windows GUI now suggests the watched folder name once for a new source's `Immich Album Name` field and keeps a deliberately cleared value empty afterwards.
- Immich album permissions now become blocking only when the current configuration actually uses album placement.
- Project, packaging, and release defaults updated to `1.4.0`.

## [1.3.1] - 2026-03-08

### Fixed
- The Immich API key reveal button in the Windows GUI now correctly toggles between masked and visible display for real API keys.

### Changed
- Project, packaging, and release defaults updated to `1.3.1`.

## [1.3.0] - 2026-03-08

### Changed
- Windows installations now store the active config under `C:\ProgramData\Immich Folder Watch\config.yaml` and logs under `C:\ProgramData\Immich Folder Watch\logs\`, while binaries remain under `%ProgramFiles%\Immich Folder Watch\bin\`.
- Windows upgrades and script-based installs now migrate the old default Program Files config and log layout into the new ProgramData location automatically.
- Successful GUI saves now migrate existing log files when `logging.logDirectory` changes, keeping already existing target files and skipping only conflicting source files.
- The GUI header status/details area now uses the available width instead of clipping or wrapping early at a fixed narrow width.
- The GUI now masks real Immich API keys by default, adds a reveal toggle, and keeps the example placeholder visible in plain text so it is obvious when it still needs to be replaced.
- Project, packaging, and release defaults updated to `1.3.0`.

## [1.2.3] - 2026-03-08

### Changed
- The Windows GUI no longer stores a separate `activation-state.json` file for persistent verified state.
- The service status panel no longer shows `Verified: Yes/No`.
- GUI saves now treat local validation plus the Immich check as the authoritative verification step each time the config is applied.
- README and Windows installation docs now describe the save-time verification flow without a persistent verified-state file.
- Project, packaging, and release defaults updated to `1.2.3`.

## [1.2.2] - 2026-03-08

### Added
- The Windows GUI now shows the current app version in the header.

### Changed
- The main GUI action now switches between **Save and Start** and **Save and Restart** based on the current service state.
- Saving a verified config now starts an already verified but currently stopped service again.
- GUI-triggered service start and restart actions now normalize the service startup type to `Automatic (Delayed Start)`, unless the service is already configured as `Automatic` without delay.
- Project, packaging, and release defaults updated to `1.2.2`.

## [1.2.1] - 2026-03-08

### Fixed
- Windows installs and upgrades now default the service startup mode to `Manual` instead of leaving it `Disabled`.
- MSI upgrades now normalize previously disabled installs to `Manual` so the GUI and admin helper can start the service again without a manual Services.msc change.

### Changed
- Script-based Windows service installation now defaults to `Manual` startup as well.
- Project, packaging, and release defaults updated to `1.2.1`.

## [1.2.0] - 2026-03-08

### Added
- GUI check for Immich URL, API key, and the permissions required for upload plus the planned album workflow.
- Automatic one-time Immich access check when the Windows GUI opens.
- Visual service-state badge and context-aware **Start Service**, **Stop Service**, and **Restart Service** actions in the GUI.

### Changed
- The GUI now surfaces URL, API key, and permission results separately instead of only reporting a single verification outcome.
- The **Watch Sources** editor now labels the album field as **Immich Album Name**.
- Project, packaging, and release defaults updated to `1.2.0`.
- README now documents the expanded GUI verification and service-control workflow.

## [1.1.0] - 2026-03-08

### Added
- Windows desktop GUI for guided configuration, log-folder adjustment, quick log access, and service activation after successful verification.
- Automatic service-status refresh in the GUI so state changes are reflected without reloading the form.

### Changed
- Windows installations now keep the service disabled until the first successful **Save And Verify** from the GUI.
- `logging.logDirectory` is now expected to be configured as an absolute path, and the GUI upgrades existing relative values to an absolute path when opened.
- Project, packaging, and release defaults updated to `1.1.0`.
- README and Windows-facing documentation now describe the GUI-first setup flow.

## [1.0.1] - 2026-03-07

### Added
- In-repo WinGet metadata and bootstrap documentation for `VoltKraft.ImmichFolderWatch`.
- Dedicated GitHub Actions workflow for post-bootstrap WinGet package updates.

### Changed
- Windows installations now default to `Automatic (Delayed Start)` service registration instead of manual startup.
- The top-level README now focuses on what the program is, what it does, and how to use it.
- Project and packaging version defaults updated to `1.0.1`.
- MSI publisher metadata now aligns with the planned WinGet publisher identity `VoltKraft`.

## [1.0.0] - 2026-03-07

### Added
- First supported Windows release of `immich-folder-watch`.
- Windows service installation via PowerShell bundle and MSI packaging.
- Structured Windows install layout with `bin\`, `config\config.yaml`, and `logs\`.
- Automatic migration of legacy Windows root-level `config.yaml` into `config\config.yaml`.
- GitHub Actions release workflow that publishes and updates the current versioned release from `main` using this changelog entry.

### Changed
- Project version updated to `1.0.0`.
- README and Windows documentation updated to reflect the current Windows-first release status.
- Project documentation now explicitly states that this is not a sync client and only uploads files that appear while the daemon is running.
- Linux installation documentation now reflects that a supported Linux release is not available yet.

### Previous Work Included In 1.0.0
- Initial repository scaffold for `immich-folder-watch`.
- Cross-platform daemon with folder watching, batching, and Immich API uploads.
- YAML configuration loading and validation via `YamlDotNet`.
- Unit tests for core logic.
- CI, release, and Flatpak placeholder workflows.
