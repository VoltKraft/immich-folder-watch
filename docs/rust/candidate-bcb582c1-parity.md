# Product parity at `bcb582c1`

This table tracks the [ten product requirements](../rust-rewrite-plan.md#product-parity-matrix)
against the [shipping product](rw01-parity.md#full-feature-mapping).
The [four private packages](candidate-artifacts.md#gnome-session-monitor-at-bcb582c1)
share revision `bcb582c189ec9a4f81e98ce75241614e716cdd5d`.
The [previous comparison](candidate-d0e8d92e-parity.md) identifies useful
controls. Each entry below needs evidence from the current binaries.
A dash indicates that no current result is cited.

| Requirement | Linux x64 observations | Windows x64 observations | Open native comparisons |
| --- | --- | --- | --- |
| PAR-01 · Sources and modes | [Upload new across login](../status.md#gnome-logout-with-a-pending-upload-at-bcb582c1) | [NTFS edits and late arrival](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1) | Check all three modes together, folder edits and legacy imports on both desktops. |
| PAR-02 · Albums and deletion | [Four interrupted soft-trash requests](../status.md#watcher-loss-during-soft-trash-at-bcb582c1) | [Offline recovery and photo 257](../status.md#inventory-worker-measurements-and-windows-recovery-at-bcb582c1), [Interrupted album moves](../status.md#windows-album-interruptions-and-permission-checks-at-bcb582c1), [Shared original in two albums](../status.md#windows-first-uploads-and-shared-album-originals-at-bcb582c1), [Album and filename controls](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) | Verify mirror scope, independent albums, recovery and local and remote removal. |
| PAR-03 · Filters, order and retries | — | — | Compare exclusions, upload ordering, batching, retries and native watches. |
| PAR-04 · History and replay | [Account time and recovery](../status.md#linux-account-time-after-interruption-at-bcb582c1), [two persisted rows across logout](../status.md#gnome-logout-with-a-pending-upload-at-bcb582c1), [320,000 rows and signed readback](../status.md#large-linux-imports-and-signed-readback-at-bcb582c1) | [Sign-out and duplicate recovery](../status.md#windows-logout-during-an-upload-at-bcb582c1), [Locked NTFS original](../status.md#inventory-worker-measurements-and-windows-recovery-at-bcb582c1), [Five account-time comparisons](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) | Exercise large imports, active histories, journal replay, power loss and return to the shipping product. |
| PAR-05 · Transport and permissions | [One upload and two original readbacks](../status.md#package-and-installation-inputs-at-bcb582c1) | [Connection recovery and permissions](../status.md#windows-album-interruptions-and-permission-checks-at-bcb582c1), [HTTP, HTTPS and video](../status.md#windows-first-uploads-and-shared-album-originals-at-bcb582c1) | Test HTTPS, video, permission changes and the [paired exchange](candidate-checks.md#both-x64-desktops). |
| PAR-06 · Editor and feedback | — | [Logging and disconnected folder](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1), [Graphics recovery](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) | Check validation, progress, keyboard navigation, graphics recovery and resource limits. |
| PAR-07 · Language and accessibility | — | [NVDA and language changes](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1) | Check both languages, screen readers, input methods, scaling and contrast. |
| PAR-08 · Startup and ownership | [GDM logout, autostart and a late arrival](../status.md#gnome-logout-with-a-pending-upload-at-bcb582c1) | [Sign-out and duplicate recovery](../status.md#windows-logout-during-an-upload-at-bcb582c1), [Four pipe and logging cases](../status.md#inventory-worker-measurements-and-windows-recovery-at-bcb582c1), [Tray restart and recovery without a tray](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1), [Job Notebook](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) | Check competing writers, tray lifecycle, login updates and WPF ownership. |
| PAR-09 · Packages and upgrades | [Fresh installation and GDM login](../status.md#package-and-installation-inputs-at-bcb582c1) and [Linux package reconstruction](../status.md#hosted-x64-reconstruction-and-source-records-at-bcb582c1) | [Hosted compiler readback](../status.md#hosted-x64-reconstruction-and-source-records-at-bcb582c1) | Check both offline Windows builds, portable startup, installation, upgrades, repairs, uninstall and rollback. |
| PAR-10 · Notifications | — | [Action, order and delivery](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) | Check warning replacement, completion and activation of the intended profile. |

Both experimental ARM64 targets met their build requirement. The
[native procedures](candidate-checks.md) and [acceptance record](acceptance.md#overall-acceptance)
govern the remaining work. No package has release approval.
