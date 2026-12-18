# Product parity at `6db1b8ec`

The [ten requirements](../rust-rewrite-plan.md#product-parity-matrix)
apply to the private packages from `6db1b8ece884a478711654c55f791936b1730699`.
A dash indicates no verified current package result. The
[previous comparison](candidate-bcb582c1-parity.md) supplies controls
for repetition. The [watcher startup failure](../status.md#transient-documents-name-at-bcb582c1)
disqualified that earlier package.

| Requirement | Linux x64 observations | Windows x64 observations | Open native comparisons |
| --- | --- | --- | --- |
| PAR-01 · Sources and modes | [Camera restart](../status.md#private-packages-and-camera-restart-at-6db1b8ec), [Two camera paths](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [Root scope](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec), [Modes and camera](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec), [Folder edits](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Album names](../status.md#windows-desktop-replay-at-6db1b8ec) | Check the three modes together on Windows, folder edits and legacy imports. |
| PAR-02 · Albums and deletion | [Four interrupted requests](../status.md#private-packages-and-camera-restart-at-6db1b8ec), [257 originals](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec), [Offline recovery](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec), [Shared albums](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Album limits and trash](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [Offline membership](../status.md#windows-desktop-replay-at-6db1b8ec) | Verify mirror scope, independent albums, recovery and local and remote removal. |
| PAR-03 · Filters, order and retries | [Batch and watch trials](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [118 worker cases](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec), [Filters and order](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Large upload batches](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [In-place replacement](../status.md#windows-desktop-replay-at-6db1b8ec) | Compare exclusions, upload ordering, batching, retries and native watches. |
| PAR-04 · History and replay | [Saved histories](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [320,000-row imports](../status.md#large-imports-and-selected-history-at-6db1b8ec), [Journal replay](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) | [Retained queues](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [Interrupted commits](../status.md#windows-desktop-replay-at-6db1b8ec) | Exercise large imports, active histories, journal replay, power loss and return to the shipping product. |
| PAR-05 · Transport and permissions | [Deadlines](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec), [HTTPS video](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec), [Permission drafts](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Connection and compression](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec), [HTTPS and video](../status.md#windows-desktop-replay-at-6db1b8ec) | Test remaining permission changes and the [paired exchange](candidate-checks.md#both-x64-desktops). |
| PAR-06 · Editor and feedback | [Graphics recovery](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec), [Live logs](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Graphics recovery](../status.md#windows-desktop-replay-at-6db1b8ec) | Check validation, progress, keyboard navigation and resource limits. |
| PAR-07 · Language and accessibility | [Orca, IBus and scaling](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) | [Reader and language](../status.md#windows-desktop-replay-at-6db1b8ec) | Check the remaining Windows scaling and contrast comparisons. |
| PAR-08 · Startup and ownership | [GNOME sessions](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec), [Tray and Job Notebook](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) | [Tray and Job Notebook](../status.md#windows-desktop-replay-at-6db1b8ec) | Check competing writers, tray lifecycle, login updates and WPF ownership. |
| PAR-09 · Packages and upgrades | — | [MSI contents](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | Check both offline Windows builds, portable startup, installation, upgrades, repairs, uninstall and rollback. |
| PAR-10 · Notifications | [Scan and notification delivery](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec), [Album recovery](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) | [Both warning orders](../status.md#windows-desktop-replay-at-6db1b8ec) | Check warning replacement, completion and activation of the intended profile. |

The [camera folder](../../tools/rust-qa/prototype/flatpak/mount-check/README.md)
passed with both Documents providers and a direct path. The stock provider
refused a required lock with errno 38. Only the qualified provider and
the direct path support the tested transfers across remount and restart.
Both ARM64 targets require package builds only. See the [native checks](candidate-checks.md)
and [acceptance record](acceptance.md#overall-acceptance).
