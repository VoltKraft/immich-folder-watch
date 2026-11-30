# Running the Rust desktop prototype

The native desktop and worker run together as two sibling executables.
On Linux x64 start `immich-folder-watch`. On Windows x64 the desktop
executable is `immich-folder-watch.exe`. Keep the worker in the same directory.
Use a private test account on an isolated Immich server and synthetic media.

On first launch the application creates a separate per-user prototype profile.
To select another location, pass `--profile DIRECTORY` to the desktop. Choose
a new directory beneath a private user directory, or an empty directory with
owner-only access on Linux. The application keeps its settings and SQLite
database in `active` and its backups in the sibling `backups` directory.

1. Open Connection and enter the server API URL, including its final `/api`,
   and the test account's API key.
2. Open Folders, add the private media directory, select its extensions and
   choose a mode. Save the settings and run the connection check.
3. For `uploadNew`, start watching before adding the test photo. For
   `uploadAll`, place the photo in the folder before starting a scan.
4. Confirm the upload in the test account, stop the worker and reopen the
   application with the same profile. The watch list and last successful
   transfer time come from the saved settings and account history.

The worker also supports `describe`, `save`, `check`, `scan` and `watch`.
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

The [status record](../status.md) tracks the observed desktop results,
remaining features and platform checks. The prototype does not select a stable
release or import the installed application's profile.
