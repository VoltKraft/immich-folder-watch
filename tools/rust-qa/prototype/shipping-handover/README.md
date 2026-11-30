# Resuming a Rust checkpoint in the installed desktop

The ordinary Rust worker uploads one synthetic file, downloads another, trashes the uploaded asset recoverably after local deletion and corrects the surviving download's timestamps. The fixture exports the generation after the date correction. It copies the verified YAML and database into an empty private profile at the installed application's usual location.

Two normal starts and exits of the original 3.0.4 desktop exercise the writable profile. The loopback HTTP fixture introduces one new remote original after stopping Rust. The first desktop must download it exactly once, record its mapping and advance the account clock. Both desktops must inventory the album. The second exit must preserve the first exit's rows and clock. After each exit the shipping readers open copies to check the values. The observer checks the corrected original's native file identity and times, the database file identity, the trash, the local byte witness and the original Rust profile and sealed generations. Only empty or invalid API permission probes may attempt other writes during the two .NET sessions.

## Linux x64

Use the packaged native Rust worker, the storage readback assembly and .NET runtime described in the [storage guide](../../storage/README.md). The [installed apphost trial](../../instance/flatpak-apphost/README.md) describes the release bundle, detached signature and native runtime deployments. Supply a new evidence directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --dotnet "$dotnet" --reader "$readback" --output "$out"
```

The launcher installs the original Flatpak inside a new user installation with private mount, network and process namespaces, X11 and D-Bus. It verifies the signed OSTree commit, compares the visible window process to the installed apphost and uses the editor's Quit button for each exit. `inputs.json` identifies the release, public key, original prototype executable and fixture source archive. `result.json` contains both process observations, the checked receipts, network requests and SQLite rows. The signing and desktop logs and the final synthetic writable profile are retained alongside the report.

This is a loopback Immich API fixture. The separate [Immich server trial](../immich_server.py) exercises an actual server deployment. The Linux handover uses X11 to identify and quit the original Avalonia editor. The [GNOME test](../gnome_desktop.py) exercises the Rust desktop under Wayland.

## Windows x64

The [Windows VM procedure](windows/README.md) exercises the same checkpoint with the original installed WPF application on the disposable console.
