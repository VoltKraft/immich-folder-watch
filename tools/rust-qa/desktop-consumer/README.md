# Independent desktop consumer

Job Notebook exercises the shared Rust desktop code with its own window, tray
menu, settings, log and background job. It accepts an explicit, existing test
directory. Its files live in the `job-notebook` child directory. Its activation
endpoint derives from the physical identity of that child. A second foreground
launch for the same directory opens the existing notebook.

On reopen, the notebook checks the directory, settings, log and lock file
before taking the writer lock. Linux checks ownership, private permissions
and mount identity. Windows checks the owner and protected access rules on
the directory and the inherited rules on its files. Use an empty test parent
when trying the notebook for the first time.

Launch `job-notebook --profile ABSOLUTE_TEST_PARENT` on Linux or
`job-notebook.exe --profile ABSOLUTE_TEST_PARENT` on Windows. Select **Use long
batches**, save and start a job. **Hide window** leaves the job running.
Open the notebook from its tray menu to see the result. A long job computes
the sum of squares from 1 to 40 and records 22140 in `activity.log`.
Quit, restart with the same profile and check the saved selection.
`--background` requests a hidden start when the tray is available.

The [notebook worker](src/worker.rs) processes saves, activity records
and the batch timer outside the GUI. **Save settings** captures the
current checkbox value. The saved label changes after the worker flushes
that value. You can edit the next draft in the meantime. If saving fails,
check the error and retry. A full 16-command queue shows a warning and
refuses new work. **Quit** closes the queue, waits for accepted work and
the last log entry, then releases the profile lock.

The [lifecycle](../../../rust/crates/desktop-lifecycle), [tray](../../../rust/desktop-tray),
[platform log](../../../rust/crates/desktop-platform-log) and
[filesystem](../../../rust/crates/safe-fs) crates are the first-party
dependencies. [graph.py](graph.py) follows Cargo's resolved dependency graph
for the selected target, checks the paths of all local packages and compares
third-party features with the product desktop. The notebook has its own lock
file. Its eframe build uses the same reviewed text sources as the product.

## Native checks

Use the repository's [verified compiler and GUI directory source](../gui/startup/vendor.py).
To build the Linux product and notebook from the same commit, run
`python3 -B tools/rust-qa/prototype/build_linux.py COMMIT --ubuntu --consumer --output DIRECTORY`.
The output includes the portable product archive, the separate `job-notebook`
executable and its `consumer-compiler.json` receipt.
The [Linux](../../../.github/workflows/rust-candidate-linux.yaml) and
[Windows](../../../.github/workflows/rust-candidate-windows.yaml) candidate
jobs also compile the separate x64 programs at the exact package revision.
Use `desktop-consumer-linux-x64-<commit>` or
`desktop-consumer-windows-x64-<commit>` from the same run as the product.
Check the executable hash in the compiler record before restoring executable
permission on a downloaded Linux copy. A native Linux checkout can add
`--consumer` to the [package build](../prototype/flatpak/README.md#native-package-builds).
With that offline Cargo configuration active, run the checks from the repository root.

```sh
cargo build --frozen --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml
cargo test --frozen --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml
python3 -B tools/rust-qa/desktop-consumer/graph.py x86_64-unknown-linux-gnu
python3 -B tools/rust-qa/desktop-consumer/gnome_trial.py \
  --exe "$notebook" --product "$product_editor" --output "$new_directory"
```

The worker tests delay a save across Quit, change the next draft,
retry a failed write and fill the queue while logging is blocked.
They also check that a hidden job finishes without repainting.

The GNOME trial uses a private session bus, GNOME Shell, a test
StatusNotifierWatcher, accessibility controls and the compositor's window events.
The first job runs before the product starts. Check its unmapped window
through completion. Supply the product editor with its sibling worker
to check coexistence after restarting the notebook. A second foreground
launch activates the intended notebook. A new job then runs beside the
product. Check `coexistence.hiddenJob` for start, hide and completion
with sum 22140 and no intervening open. This second check uses the
notebook log and process-specific controls. Wayland object IDs alone
cannot identify a window across two clients. Both tray owners must
survive the job. Reopen through the tray, check the result and saved
setting, then quit the notebook and check the product separately.

The [Windows compiler](../../../.github/workflows/rust-windows-x64-gui-build.yaml)
builds the notebook and product GUI. Retrieve the corresponding
`desktop-consumer-windows-x64-<commit>` artifact and verify its Actions digest.
Use its extracted directory with the [local Windows supervisor](../windows-local/desktop-connection/README.md).
The product ZIP and receipt must describe the same revision as the notebook.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_directory" \
  --trial desktop-consumer --consumer-build "$notebook_compiler_output" --storage encrypted-local
```

The guest runs both programs in one standard-user console session. Its observer
operates the window controls and native tray menu, checks the written log and
reopens the saved setting. It compares the product's YAML and SQLite files
before and after the notebook actions. It also checks the notebook's reaction
to broader NTFS access on the log file and on the profile directory.
The host verifies the three executable hashes and the guest shutdown.
The guest has 2 GiB RAM. Its disposable system disk uses local storage
under `/var/tmp` with a fresh encryption key. The supervisor closes the
anonymous disk file and key when the guest exits. See the
[Windows test storage modes](../windows-local/desktop-connection/README.md).
