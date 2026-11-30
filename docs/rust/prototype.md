# Running the Rust desktop prototype

The native desktop and worker run together as two sibling executables.
On Linux x64 start `immich-folder-watch`. On Windows x64 the desktop
executable is `immich-folder-watch.exe`. Keep the worker in the same directory.
Unpack the entire local test archive and launch the desktop as your normal user.
The Windows local trial uses Server 2025 Desktop Experience. The Linux
desktop uses Vulkan and has been exercised in a native x64 GNOME Wayland
session. Use a private test account on an isolated Immich server and synthetic
media. Each platform archive includes the third-party notices.

On first launch the application creates a separate per-user prototype profile.
To select another location, pass `--profile DIRECTORY` to the desktop. Choose
a new directory beneath a private user directory, or an empty directory with
owner-only access on Linux. The application keeps its settings and SQLite
database in `active` and its backups in the sibling `backups` directory.

1. Open Connection and enter the server API URL, including its final `/api`,
   and the test account's API key.
2. Open Folders, add the private media directory, select its extensions and
   choose a mode. Save keeps an offline draft on disk. Apply first checks the
   edited connection and required permissions and keeps the previous settings
   if the check fails. Connection also offers a separate check.
3. For `uploadNew`, start watching before adding the test photo. For
   `uploadAll`, place the photo in the folder before starting a scan.
4. Confirm the upload in the test account, stop the worker and reopen the
   application with the same profile. The watch list and last successful
   transfer time come from the saved settings and account history.

For two-way sync, choose `sync` and enter an album name to synchronize a flat
folder with that album. Leave the album name empty to map immediate
subdirectories to albums and root media to unassigned assets. Start watching
to pick up subsequent edits. The worker keeps a local SQLite record of the
asset ID and transfer history. If the remote inventory fails partway through,
it preserves files and mappings. Review failures in the activity log.

The Settings page controls the application language, log settings, startup and
manual update check. The update check links to the project's stable GitHub
release, which currently belongs to the shipping .NET application. Closing
the editor keeps background monitoring active. Open the program again to show
the current session. Quit stops its worker.

The worker supports `describe`, `save`, `apply`, `check`, `scan`, `watch` and
`updates`.
It reads a settings edit as JSON on standard input. Use the revision from
`describe` when saving. A blank replacement key keeps the existing key.
A line containing `stop`, or closing standard input, ends a watch session.

## Native checks

Run the ordinary worker process, its settings editor protocol and a temporary
loopback HTTP peer from the repository root. The peer checks the actual upload
bytes and number of POSTs. A new process reopens SQLite and rescans the file.
The plain HTTP opt-in is confined to the temporary loopback profile.

```sh
python3 -B tools/rust-qa/prototype/worker_flow.py /absolute/path/to/immich-folder-watch-worker
```

The two-way fixture also exercises incomplete inventory, album moves,
timestamp repair and recoverable deletions in disposable storage.

```sh
python3 -B tools/rust-qa/prototype/sync_flow.py /absolute/path/to/immich-folder-watch-worker
```

On an isolated Immich 3.4.2 server the ordinary Linux worker verified its ten
permissions, uploaded a generated PNG, assigned it to one album and downloaded
the identical original to a second private profile. Subsequent scans of both
profiles preserved the single asset. With the ten scoped permissions Immich
3.4.2 refuses a WebSocket session. Periodic synchronization continues with
that key. A separate disposable account key with the server's `all` permission
received a remote upload through `/api/socket.io/` in under one second with a
120-second scan interval. The prototype supports both the current server
endpoint and a same-origin legacy polling endpoint.

The repository [status record](../status.md) tracks the observed desktop results,
remaining features and platform checks. The prototype does not select a stable
release or import the installed application's profile.
