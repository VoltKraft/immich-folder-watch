# Product parity at `56a25007`

The [ten requirements](../rust-rewrite-plan.md#product-parity-matrix)
apply to the private packages from `56a250079d0ebbe4f2751c9714648ad801ea706e`.
The [previous comparisons](candidate-6db1b8ec-parity.md) provide
controls. A dash means that the new package has no verified result
for this row yet. Both ARM64 targets require package builds only.

| Requirement | Linux x64 observations | Windows x64 observations | Open native comparisons |
| --- | --- | --- | --- |
| PAR-01 · Sources and modes | [Folder edits and startup settings](../status.md#verified-package-inputs-at-56a25007), [Three modes and both Documents providers](../status.md#gnome-and-independent-builds-at-56a25007), [Documents history](../status.md#flatpak-and-profile-handover-at-56a25007) | — | Check all three folder modes, edits, imports and both Documents providers. |
| PAR-02 · Albums and deletion | [Album recovery and deletion](../status.md#gnome-and-independent-builds-at-56a25007), [Interrupted trash and rename conflicts](../status.md#linux-short-comparisons-and-interrupted-trash-at-56a25007) | — | Verify mirror scope, independent albums, recovery and local and remote removal. |
| PAR-03 · Filters, order and retries | [Filters and order](../status.md#verified-package-inputs-at-56a25007), [Batch and watch trials](../status.md#gnome-and-independent-builds-at-56a25007) | — | Compare exclusions, upload ordering, batching, retries and native watches. |
| PAR-04 · History and replay | [Journals and large imports](../status.md#gnome-and-independent-builds-at-56a25007), [Signed imports and returns](../status.md#flatpak-and-profile-handover-at-56a25007), [Cold histories and changed donors](../status.md#linux-short-comparisons-and-interrupted-trash-at-56a25007) | — | Check large and active histories, journal replay, power loss, the original recovery path and return to the shipping product. |
| PAR-05 · Transport and permissions | [Permission changes](../status.md#verified-package-inputs-at-56a25007), [HTTPS and video](../status.md#gnome-and-independent-builds-at-56a25007) | — | Check HTTPS, video, permission changes and the [paired exchange](candidate-checks.md#both-x64-desktops). |
| PAR-06 · Editor and feedback | [Appearance and logs](../status.md#verified-package-inputs-at-56a25007), [Graphics recovery](../status.md#gnome-and-independent-builds-at-56a25007), [Intermittent Open logs failure](../status.md#flatpak-and-profile-handover-at-56a25007) | — | Check validation, progress, keyboard navigation, graphics recovery and resource limits. |
| PAR-07 · Language and accessibility | [Orca, IBus and scaling](../status.md#gnome-and-independent-builds-at-56a25007) | — | Check both languages, screen readers, input methods, scaling and contrast. |
| PAR-08 · Startup and ownership | [Autostart and tray](../status.md#verified-package-inputs-at-56a25007), [Job Notebook and tray](../status.md#gnome-and-independent-builds-at-56a25007), [Tray and writer controls](../status.md#flatpak-and-profile-handover-at-56a25007) | — | Check competing writers, tray lifecycle, login updates and WPF ownership. |
| PAR-09 · Packages and upgrades | [Hosted reconstruction](../status.md#gnome-and-independent-builds-at-56a25007), [Flatpak upgrades and repair](../status.md#flatpak-and-profile-handover-at-56a25007) | [Two pairs of offline input discs](../status.md#verified-package-inputs-at-56a25007), [Hosted reference link](../status.md#gnome-and-independent-builds-at-56a25007) | Check both offline Windows builds, portable startup, installation, upgrades, repairs, uninstall and rollback. |
| PAR-10 · Notifications | [Warning, delivery and activation](../status.md#gnome-and-independent-builds-at-56a25007), [Five-minute replacement](../status.md#flatpak-and-profile-handover-at-56a25007) | — | Check warning replacement, completion and activation of the intended profile. |
