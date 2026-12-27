# Job Notebook isolation review

This independent source review covers `25221fec504d627563d0a3a29d1b8dc0cbdf080f`
under [RI-AC07](../project.md#rust-acceptance-criteria), [RDS-10](../rust-desktop-standard.md#rds-10-proving-reuse)
and [RW-06](../rust-rewrite-plan.md). The two applications use the same
renderer-independent lifecycle and native tray implementations. The notebook
has no dependency on the Immich application, sync engine, HTTP client or
profile formats. **The paired native runs for this revision remain open.**

## Code and dependencies

The [product entry point](../../rust/desktop/src/main.rs) elects the desktop
for the selected profile and starts the editor. Its [application](../../rust/desktop/src/app.rs)
and the [notebook executable](../../tools/rust-qa/desktop-consumer/src/main.rs)
both drive `DesktopLifecycle`. Both Linux adapters use the shared
StatusNotifierWatcher and DBusMenu implementation. Both Windows adapters
use `NotificationIcon`. Each executable supplies its own receiver, menu
actions, identity and window behavior.

The four shared first-party crates are `desktop-lifecycle`, `desktop-tray`,
`safe-fs` and `desktop-platform-log`. The product uses the log crate in its
[worker](../../rust/apps/immich-folder-watch/src/worker/activity.rs).
None of the four or the worker resolves egui, eframe or winit. The private
[editor adapter](../../rust/desktop/src/platform.rs) does use egui for
repaints and winit for the window. Those types stay inside the executable.

| x64 target | Notebook packages in filtered metadata | Notebook normal and build packages | Editor normal and build packages | Worker normal and build packages |
| --- | ---: | ---: | ---: | ---: |
| Linux GNU | 256 | 238 | 240 | 149 |
| Windows MSVC | 162 | 138 | 142 | 148 |

The [graph check](../../tools/rust-qa/desktop-consumer/graph.py) also admits
the three reviewed local text sources `egui`, `epaint` and `unicode-bidi`.
Cargo metadata can combine features across targets. I checked the normal and
build trees separately, grouping features by package and version. Neither
notebook tree adds an external package or feature to the editor's set. Both
use AccessKit and clipboard support. Linux selects Wayland, X11 and Vulkan.
Windows selects DX12. The notebook also embeds the shared Noto Sans font.

Run from the reviewed checkout with the pinned compiler and prepared directory
sources. These commands resolve dependencies without building either desktop.

```sh
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
vendor="$PWD/artifacts/rust/combined-profile/77ecfed4-clean-vendor-01/registry/src/reviewed"
consumer=tools/rust-qa/desktop-consumer
for target in x86_64-unknown-linux-gnu x86_64-pc-windows-msvc; do
  python3 -IB "$consumer/graph.py" "$target" --registry "$vendor"
  for app in "$consumer" rust/desktop; do
    cargo tree --frozen --target "$target" --manifest-path "$app/Cargo.toml" \
      --edges normal,build --prefix none --format '{p}|{f}' \
      --config 'source.crates-io.replace-with="reviewed"' \
      --config "source.reviewed.directory=\"$vendor\""
  done
  (cd rust && cargo tree --frozen --target "$target" -p immich-folder-watch \
    --edges normal,build --prefix none --format '{p}')
done
```

## Profile and reuse limits

The notebook requires an explicit test parent. Its [private child](../../tools/rust-qa/desktop-consumer/src/profile.rs)
`job-notebook` owns `profile.lock`, `settings.txt` or `settings.off` and
`activity.log`. The child directory identity selects the Linux bus name
`org.example.JobNotebook.p…` or the Windows `JobNotebook.Tray` window
titled `JobNotebook.p…`. Neither uses the product activation endpoint.
Choose a separate parent. The fixture does not police arbitrary user-supplied
parents against product locations.

The fixture saves its checkbox and appends log records synchronously.
Production UI code must keep that I/O outside the frame under RDS-01.
The [filesystem crate](../../rust/crates/safe-fs/src/lib.rs) still knows
the retired `config.yaml` name and exposes album operations with a
[fixed recovery directory](../../rust/crates/safe-fs/src/staging.rs).
The notebook does not invoke those operations. Keep these product conventions
out of any future generic library interface.

## Earlier native evidence

Each result's notebook digest matched the executable and compiler receipt
in the corresponding x64 consumer archive. Both receipts match the reviewed
feature sets. Paths below are relative to each full revision's
`artifacts/rust/prototype/<revision>/local-1213/checks/` directory.

| Revision and result | SHA-256 |
| --- | --- |
| `db0ade09` · `notebook/result.json` | `01de0a9b4a0b6bd619cd6053ffd6a4db5f0d41bc834dd6ab515126e65e0b3bbc` |
| `6fb3f711` · `win-tray-notebook-01/result.json` | `0046320403840e8663378ab650d96160167f15844d7b75596ada80cc55470867` |

Both recorded a hidden 40-batch job totaling 22,140, tray Open and Quit,
hidden restart, the saved checkbox and secondary activation. GNOME Shell
51.2 on Wayland used a private watcher peer and replaced it. The product
survived notebook Quit during the restart check. All recorded notebook
and shared crate source hashes match this review. Windows ran both programs
beside Explorer in one standard-user session. Product YAML and database
hashes stayed unchanged. Broader NTFS permissions on the log or directory
blocked startup. The Windows receipt predates changes to `safe-fs/src/lib.rs`
and `safe-fs/src/linux.rs` and the product's tray foreground correction.

Repeat the [paired x64 trials](../../tools/rust-qa/desktop-consumer/README.md#native-checks)
with matching editor, worker and notebook receipts. The GNOME peer exercises
the tray protocol without a panel extension.
