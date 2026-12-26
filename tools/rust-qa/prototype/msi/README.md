# Private Rust installers for Windows

## Compile a current x64 and experimental ARM64 pair

Use the [local Linux build](linux/README.md) for private work in a public
repository. [Build private Rust MSI candidates](../../../../.github/workflows/rust-candidate-windows.yaml)
accepts a push touching that workflow on `rewrite/rust` or a manual dispatch
where available. Every package job requires a private repository.
Use the same full commit as the [Linux candidates](../flatpak/README.md).
On Linux, build the starter and both support DLLs twice, then
[cross-compile and replay](../../../../docs/rust/windows-gnullvm.md)
the editor and worker. Assemble two portable ZIPs
per architecture from the compiler outputs. Compare them and use the
[Rust generator](../../../rust-msi/README.md) to write two MSIs. Verify
the [actual embedded files](rust_readback.py). No job installs, signs
or publishes a package.

Use [toolchain-inputs.json](../../../../rust/toolchain-inputs.json).
The helper records retain the reference Windows compiler metadata.
Use `linuxSupport` in the matching receipt for the actual host tools.
Each compiler records the target, linker and images. The MSI builder
checks all three PE machines and the resource-only Event Log DLL. The
x64 package can update the earlier private 0.1.4 standalone install.
ARM64 has a separate private upgrade family, shortcut, directory and
product code. Each new MSI checks for the other architecture before a
fresh install. Use a disposable machine with only the intended family.
The MSI version `0.2.N` uses the full checkout's first-parent commit
count for N. This is a private installer sequence. It does not change
the shipping version or upgrade the published WPF product.

For each successful run retain the original Actions digests and artifacts
with the run ID and full commit. The [private upload checks](../../../../docs/rust/candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
request 14 days for the first project upload and 13 for all twelve
later downloads including the mixed x64 kit. Use a fresh run ID.
Check actual access even after a failure.

- `windows-project-sources-<sha>` carries the [project tree and plan](../offline/candidate-project.md)
  before either compiler job starts. Recheck all dependencies independently.

- `windows-support-<arch>-<sha>` contains the native starter, event
  resource and guard with their receipts. New downloads also carry
  `LICENSE` and `SOURCE.txt`.
- `windows-compiler-<arch>-<sha>` adds both application images, the
  Linux host vendor receipt and the two final link records. Keep
  `third-party-notices.zip` with the compiler download.
- `windows-payload-<arch>-<sha>` contains the portable archive and message
  compiler outputs plus `process-guard/` with the native DLL and its
  receipt. Use `x64` or `arm64` for `<arch>`.
- `windows-x64-sources-<sha>` carries the [offline reconstruction kit](../offline/windows/README.md)
  and its two original compiler ZIP inputs. Check the Actions digest and
  run `sha256sum --check SHA256SUMS` before extracting the source tar.
  The sums cover the three inputs. New kits also carry the three
  [compiler notices](../../../../docs/rust/windows-support-recovery.md)
  at the root. Verify them against the compiler download before use.
  Use the x64 payload's
  `windows-package.json` for the local VM and compare it with
  `reference/portable-package.json` inside the kit.
- `private-rust-msi-x64-<sha>` and
  `private-rust-msi-arm64-experimental-<sha>` each contain
  `prototype.msi`, `build.json`, `companion.zip` and `SHA256SUMS`.
  Linked and final downloads include
  `LICENSE` and `SOURCE.txt` for that MSI. After
  verifying the Actions digest, run `sha256sum --check SHA256SUMS` inside
  the extracted directory before staging the files on the VM. Only these last
  artifacts have passed the final independent verification job.
  The earlier `windows-linked` downloads are intermediate compiler output.
  The local equivalent runs `linux.py --verify` with the positional
  arguments shown in the [driver instructions](linux/README.md).

## Historical WiX packages

From `63e61fd1` the native product job builds the [process check](process-guard.md)
twice alongside the programs. The x64 link hosts independently build
the [private 179-file SDK](../../../../docs/rust/wix-sdk-build.md#full-and-reduced-sdk-checks),
verify the fixture results, extract only the pinned 34 compiler files,
check the guard for the requested target and bind the actual product
twice. The full 193-file SDK is never used for linking. No SDK goes
into a workflow artifact. For a disconnected x64 rebuild follow the
[private comparison](offline-msi.md#offline-check-with-the-source-built-sdk)
with the separately provisioned reduced SDK. Check
[host rights](../../../../docs/rust/wix-host-rights.md) first.

To check the three portable
programs separately use the x64 source kit's `replay.py --compile` procedure.
For `77569b9f`, the [disconnected x64 installer comparison](offline-msi.md)
prepares a private input disc with the complete Git history, original
portable payload, WiX SDK and tools from the separate cold build.

The [WiX custom action](https://docs.firegiant.com/wix/schema/wxs/customaction/)
uses a [Windows Installer type 1 DLL](https://learn.microsoft.com/en-us/windows/win32/msi/custom-action-type-1)
from the Binary table. Test both a running editor and a worker without an
editor. Repair, upgrade and removal must refuse while either is running.
Repeat after Quit. The snapshot cannot exclude a newly started process
after the check. Keep the separate native file-sharing and rollback tests.

For older receipts through 0.2.1932 use the original checkout and its
additional WiX Util input. Retain the original redistribution assessment.

On the [local Windows x64 VM](../../windows-local/README.md) repeat
[install, repair, live refusal, update and removal](#exercise-an-installed-update)
with synthetic data, including the [installed Event Log checks](../../windows-local/desktop-connection/README.md#update-an-installation-with-native-event-messages).
Record native package hashes, the profile, mapping and clock comparisons,
and any failures against the original revision. The separate WPF
handover and rollback tests remain necessary. ARM64 requires a successful
MSI build only.

## Historical private x64 packages

The MSI installs the contents of an approved portable Rust ZIP in
`%ProgramW6432%\Immich Folder Watch Rust Prototype`. Its Start menu entry
opens the portable starter. The editor uses the standard user's existing
Rust profile selection and transfer history. The installer owns its
program files and Start menu shortcut. The default profile, any explicitly
selected profile, the .NET donor and the watched folders are outside the
installer's file list.

The private MSI family uses upgrade code
`{5CC2816A-E16B-505C-9063-12526ABF607F}`. The isolated upgrade test begins
with version 0.1.1 from `37e3c37` and updates it with version 0.1.2 from
`d97ff1e`. The prototype appears as **Immich Folder Watch Rust Prototype
(x64)** in Installed apps. For a transfer test install the Microsoft x64
runtime in the disposable guest and use a standard account with synthetic
media. Use **Quit** before repair, upgrade and removal.

## Build from the portable archive

The builder uses native x64 Python 3.11 or later, Windows Installer and the
same WiX 6.0.2 SDK and Util NuGet packages as the private MSI transaction
trial. It checks the NuGet archive hashes before extracting their tools.
It checks each portable ZIP against its original digest and verifies its
member set, checksum manifest, three x64 PE executables and their matching
compiler receipts. ZIP and receipt checks also run on Linux.

```powershell
python.exe -IB build.py new.zip --check-input
python.exe -IB build.py old.zip wix.nupkg util.nupkg C:\IFW-MsiBuild\old
python.exe -IB build.py new.zip wix.nupkg util.nupkg C:\IFW-MsiBuild\new
```

Use fresh output directories. Each build creates two MSIs from independent
trees, normalizes Windows Installer's build UUID, summary timestamps and
compound-file root modification time, then compares the complete files.
A successful build writes `prototype.msi`
and `build.json` with the installer and portable payload hashes. A WiX
failure or unequal builds retain their diagnostics in the output directory.

The local Windows x64 guest produced these SHA-256 digests in two builds
per version. Extracting each embedded cabinet independently recovered all
eleven original files from its portable ZIP.

| Private MSI version | Portable revision | MSI SHA-256 |
|---|---|---|
| 0.1.1 | `37e3c37` | `2c13d4ee7d4ae65523da971e2b34371574f7538c693124fe5ee83f81b60c8c6c` |
| 0.1.2 | `d97ff1e` | `ae65980160834a11b2262589028468befdf570cda1c804250e8296b364e195f9` |

## Prepare the 0.1.3 to 0.1.4 standalone update

The private 0.1.4 installer takes the Windows x64 archive from `170eb55a`
and its native Event Log message resource. The resource compiler was run on
the same Git revision. Its DLL matches the previously installed 0.1.3 DLL
byte for byte. The two compiler receipts identify their respective builds.
The [local upgrade and repair results](../../../../docs/status.md#private-windows-x64-installer)
include both the 0.1.4 MSI digest and the notice archive digest.

Keep `build_event_update.py`, `build.py`, `Prototype.wxs` and
`NativeEventLog.wxs` together with their original file bytes. Run the
input check on the host. It checks the three compiler receipts, eleven
portable files, message DLL, resource compiler receipt and installer sources.

```sh
python3 -B build_event_update.py new.zip --check-input --event-resource ImmichFolderWatchMessages.dll compiler.json
```

In the disposable Windows x64 guest, build with the same WiX 6.0.2 SDK and
Util packages used for 0.1.3. The output directory must be new.

```powershell
python.exe -IB build_event_update.py new.zip wix.nupkg util.nupkg C:\IFW-MsiBuild\next --event-resource ImmichFolderWatchMessages.dll compiler.json
```

After both builds agree, `build.json` identifies the package, its twelve
installed files, both builder scripts and the resource compiler receipt.
For the upgrade trial use the original 0.1.3 installer from `cb1668f9`,
SHA-256 `09ec368137a3e4b04446d457c506ac0cab8acd03b89a49db05e2a3d088d2a88c`.
Its accompanying native `build.json` has SHA-256
`3a784f4dd57b39a54bb8d8e512ce0670a93602706b2a5e358fcbba13043fdbec`.
The 0.1.4 ProductCode is `{AE770D0F-3583-512C-9B5A-12A7ED6CE2AE}`.
Both installers belong to the same private standalone family. Use the
[local Windows update trial](../../windows-local/desktop-connection/README.md#update-an-installation-with-native-event-messages)
to exercise the archived installer and the new package. Run the
[cabinet and SPDX inventory](inventory.md) with the returned native MSI,
its build receipt, the `170eb55a` archive and its message compiler receipt.

## Exercise an installed update

Install the old package on the private Windows desktop. In the standard
account, open **Immich Folder Watch Rust Prototype** from the Start menu,
save the synthetic profile and record its SQLite file identity, mappings and
account time after a transfer. Quit the editor. Remove one installed test
file, then run Windows Installer repair with the old MSI. Compare the
repaired file and the rest of the payload with the hashes in its build
receipt. Reopen through the shortcut and check the same profile.

Quit and install the new MSI. Check the version and product code in
Installed apps, launch the same shortcut, compare the editor and worker
images with the new receipt and verify the saved profile and a subsequent
transfer. After a normal Quit, remove the new product. Check removal of
its registration, installed files and shortcut, along with retention of
the user's profile, media and mappings.

The local Server 2025 x64 trial opened the Start menu shortcut as a
standard user after install, repair and upgrade. Repair restored the
removed worker. An attempted upgrade while monitoring was active returned
1603 and the watcher kept running. After Quit the upgrade succeeded. The
same NTFS database contained three transfer mappings after restart and
uninstall, with the three original photos and the saved settings intact.
The host receipt is
`artifacts/rust/prototype/d97ff1e/checks/windows-prototype-msi-3/verified.json`.

If **Start at login** is enabled, turn it off in the editor's Settings
before uninstalling. To keep starting at login from a portable replacement,
open that replacement once with the same profile after uninstalling. The
user's Startup shortcut can still point to the removed executable in
Program Files until the editor updates it. The MSI removes its own Start
menu entry.

The production-family cutover has separate requirements for retiring
active .NET writers and admitting the new installed writer after commit.
[Existing Windows transaction evidence](../../instance/cross-session/transaction/image-sharing.md).

## Private upgrade from the installed x64 WPF package

Use the disposable `IFW-DESKTOP-QA` guest with the original 3.0.4 x64
MSI installed per machine. The separate `--shipping-successor` build
puts the eleven files from an approved x64 ZIP in
`%ProgramW6432%\Immich Folder Watch Rust Successor` and creates its
Start menu shortcut. The test MSI uses the shipping upgrade code and
product code `{49CDD0D7-6CB8-57BF-9755-A302B1363355}` for version
3.0.5. Its upgrade row selects the installed 3.0.4 package. Windows
Installer removes that product inside the rollback transaction.

The original transaction trial takes the `8c1996c2` ZIP. The installed
profile trial takes the `e3342ff6` ZIP and its matching upgrade client.
Start each trial from the original 3.0.4 MSI in a fresh guest. Both private
successors use the same test product code and version. The package code
depends on the ZIP, installer recipe and pinned build inputs.

The host verifies the compiler artifact for the unsealed Rust upgrade
client before staging both the executable and its build receipt on the
test DVD. Run the following in a fresh administrator-protected working
directory on the guest. Keep `build.py`, `Prototype.wxs`,
`ShippingSuccessor.wxs` and `seal_client.py` together.

```powershell
python.exe -IB build.py new.zip wix.nupkg util.nupkg C:\IFW-MsiBuild\successor --shipping-successor --client immich-folder-watch-upgrade.exe --compiler-receipt client-build.json
```

The builder authenticates the ZIP, repeats the entire MSI build, checks
the unsealed client against its compiler receipt and binds the MSI SHA-256
to a fresh copy. The binding is a 32-byte neutral-language `RT_RCDATA`
resource with ID 24001. The builder reopens the executable as data
and verifies the resource. It compares two independently sealed copies
before recording their common hash in `build.json`.
The original compiler output is retained for comparison. [Windows resource updates](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-updateresourcew).

The disposable guest's provisioning task runs the sealed client as
LocalSystem. Use a protected local drive-letter path for the MSI. The
client verifies the volume against the open MSI, reopens its normalized
drive-letter path, and checks that both handles identify the same file.
It holds the file and its parent directories while Windows Installer uses
the drive-letter path. [Windows drive namespaces](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/local-and-global-ms-dos-device-names).

Use
`--rollback-trial` for the intentional failure after `InstallExecute`,
verify the restored WPF installation, then run the ordinary transaction.
The installed Rust desktop can open a separate synthetic Rust profile.
In the `--installed-profile` trial it imports a writable copy of the WPF
profile from the original user's Start menu launch. While monitoring the
copy, its worker holds the original settings against WPF reads and writes.
After export and return, the reinstalled WPF desktop opens the updated pair.
The package installs files and a shortcut. It has no action that copies
user data or starts a watcher during installation.

The fresh-install launch condition requires the disposable host name,
the original x64 product code and the client's explicit trial property.
This keeps a normal MSI double click from replacing WPF. Predecessor
exclusion is provided by the native client's held image handle. A direct
`msiexec` invocation supplying the trial property is outside the guarded
path. Direct writable adoption of the shipping profile still requires
post-commit writer admission.

## Upgrade the installed Windows x64 service from 1.6.3

This private trial uses the published service MSI `immich-folder-watch-1.6.3-win-x64.msi`
(SHA-256 `70ff2813002b223a9f6a5e9f11ccc90cd8451ec9752b4b5f39c4940822b11319`).
Its MSI component retains `%ProgramData%\Immich Folder Watch\config.yaml` on uninstall.
The service uploaded filesystem events and held its queue in memory. Its stock profile
has no synchronization database. The separate WPF 3.0.4 MSI performs the major
upgrade, but its executable sequence contains no action to run its application's
`--migrate-legacy-user` command. [Service release](https://github.com/VoltKraft/immich-folder-watch/releases/tag/v1.6.3)

Use the disposable `IFW-DESKTOP-QA` guest with its standard local `ifw-ui` account.
Install the original service and configure only synthetic data. Stop it normally and
close its configuration and administrative tools in all sessions. The host supplies
the approved portable archive, the SHA-256 of its `windows-package.json` receipt,
the pinned WiX packages, and the recipe and helpers on protected media. Use the
native x64 builder in the machine-controlled directory. The receipt pins the exact
archive, revision, compiler outputs and second package build.

```powershell
$build = "$env:ProgramFiles\IFW Service Trial\build"
python.exe -IB build.py new.zip wix.nupkg util.nupkg $build --service-successor windows-package.json $portableReceiptSha256
```

Record the SHA-256 of the resulting protected `build.json` as `$buildReceiptSha256`.
Keep `ServiceUpgradeNative.cs` beside `service_upgrade.ps1`. Run the following in
order using the indicated existing guest tasks.

1. As LocalSystem, run `service_upgrade.ps1 -Mode Commit -BuildReceiptSha256 $buildReceiptSha256`
   before creating the user backup. Require refusal with the original 1.6.3
   registration, service and ProgramData bytes intact.
2. As the standard desktop user, run `service_upgrade.ps1 -Mode Backup`. It
   verifies a distinct, same-content recovery file under
   `%LOCALAPPDATA%\IFW Service 1.6.3 Recovery\config.yaml`. A pre-existing
   different copy stops the trial. The actual WPF user-profile destination stays
   available for the later explicit product migration.
3. As LocalSystem, run `service_upgrade.ps1 -Mode Rollback -BuildReceiptSha256 $buildReceiptSha256`.
   Confirm the intentional failure after `InstallExecute`, the restored
   original registration and stopped service, and both unchanged YAMLs.
4. As LocalSystem, run `service_upgrade.ps1 -Mode Commit -BuildReceiptSha256 $buildReceiptSha256`.
   The client verifies the original component paths and hashes for all three service
   executables, holds them against new starts and pins both YAMLs and the authorized
   native MSI for the transaction. The MSI uses the native major-upgrade transaction.
   Its launch condition reads a temporary machine-protected nonce and the exact
   predecessor ProductCode. It installs the Rust successor and keeps ProgramData.
5. In the actual standard desktop session run the newly installed Rust editor with
   `--migrate-legacy-user`. Verify its user-owned copy, login shortcut, native
   transfer and restart. This step requires a portable build containing the service
   migration feature. The protected MSI receipt records the machine transaction;
   successful adoption is established independently by the standard-user product run.

If the guest restarts after MSI commit and before the machine receipt is complete,
repeat step 4 with the same package and recovery file. The client matches the
installed PackageCode, both existing file identities and the previously recorded
hashes. The receipt under
`HKLM64\SOFTWARE\VoltKraft\Immich Folder Watch\ServiceUpgrade163` names the
target SID, predecessor and successor, source volume, file ID, SHA-256 and
PackageCode. It sets the DWORD `Complete` only after successful verification.
The independent test setup keeps its isolated backups and admin-protected MSI
build through the product checks.

## Update the installed Rust successor with its imported WPF profile

The private x64 minor update installs the `585aef44` program files as
version 3.0.6. Windows Installer retains the 3.0.5 ProductCode, component
GUIDs, Start menu shortcut and installation directory. The package checks
the installed machine product and its registered version. For this trial
the source is the archived 3.0.5 MSI built from `e3342ff6`. The test
driver checks its SHA-256 and installed PackageCode. The MSI itself
accepts registered 3.0.5 builds with the same ProductCode.

Put the two WiX templates `RustMinorUpdate.wxs` and `Prototype.wxs`
beside the builder. With the verified x64 ZIP and the same offline WiX
inputs, run the following in the dedicated test account's elevated build
environment.

```powershell
python.exe -IB build.py next.zip wix.nupkg util.nupkg C:\IFW-MsiBuild\next --minor-update
msiexec.exe /i C:\IFW-MsiBuild\next\prototype.msi REINSTALL=ALL REINSTALLMODE=vamus /qn /norestart /l*v C:\IFW-MsiBuild\minor-update.log
```

Quit the desktop from its tray before updating. This invocation recaches
the new MSI and replaces all eleven package-owned files, including its
unversioned payloads. Windows Installer registers the new PackageCode and
product version. The package contains no actions targeting the per-user
profile, watched folders or original WPF data. [Windows Installer reinstall modes](https://learn.microsoft.com/en-us/windows/win32/msi/reinstallmode).

For the native trial, add `--minor-update NEXT_ZIP ARCHIVED_MSI_DIRECTORY`
to the local `--installed-profile` invocation. Supply the original
`windows-installed-profile/installer/candidate` directory for the second
argument. The standard account first transfers a photo under 3.0.5 using
its imported WPF profile. The observer keeps a background watcher open
during one installer call, then checks a requested rollback, a completed
update and the next transfer under 3.0.6. It opens the exported history
in WPF and checks another transfer and restart. [Local Windows test](../../windows-local/desktop-connection/README.md#installing-and-updating-the-private-x64-prototype-msi).

The active-watcher check covers an editor and worker already running when
the update starts. Launching another process in a different session between
the installer check and file replacement remains an open test.

For the package-bound variant, take `immich-folder-watch-upgrade.exe` and
`prototype.msi` from the same verified `installer/minor` output directory.
The disposable machine's LocalSystem installer task calls the following
command with the package in its protected staging directory.

```powershell
& .\immich-folder-watch-upgrade.exe (Resolve-Path .\prototype.msi).Path
```

The client from `81b3af89` checks the machine's 3.0.5 registration and
the hashes of the registered editor, worker and starter. It retains a
handle on their directory through the installer call and verification of
the restored or updated binaries. The archived sealed client has SHA-256
`d07244fd9ecf86f3b2f45c652e25ef4d1a5c19c4d37627fdf618727344396cea`
and accepts MSI SHA-256
`770409aa34c6364c119dc86fbf08357cd4416ad88b7f75669cfb5d9a342cd62e`.
The local trial covers active-watcher refusal, rollback, update and
return to WPF. A new user launch during file replacement remains open.
[Local Windows results](../../windows-local/desktop-connection/README.md#run-the-package-bound-rust-minor-update-client).

## Native messages in the Windows Event Viewer

For the x64 candidate with native event messages, pass `--event-resource
ImmichFolderWatchMessages.dll compiler.json` to the MSI builder. The builder
checks the portable ZIP, resource DLL and resource compiler receipt against
the same approved revision before creating two copies of the installer. This
option applies to the private standalone installer, the WPF successor and its
minor update. The original two standalone MSI recipes keep their historical
package digests.

The Windows Installer component `{6F1882D0-CAD8-5D56-A7DD-FD0641674E2F}`
installs the DLL under `%CommonProgramFiles%\Immich Folder Watch`. Its two
registry values belong to the **Immich Folder Watch Rust** event source in
the **Immich Folder Watch** channel. The file serves as the component key
path across the three recipes. The WPF provider, its existing Windows
Installer component, channel retention and access settings retain their own
ownership. Both desktops open Event Viewer on the channel. The Rust worker emits
a formatted insertion for event 1. Windows reads the message template from the
native resource DLL. [Windows event sources](https://learn.microsoft.com/en-us/windows/win32/eventlog/event-sources).

Use the local desktop supervisor with `--trial prototype-msi` and
`--prototype-event-log-inputs WIX UTIL VC_REDIST MESSAGES_DLL COMPILER_JSON WPF_MSI`.
It runs the new packaged worker in a standard local account, reads each event's
provider, record ID, insertion and formatted description, and repeats after
MSI repair. A separate Win32 `FormatMessageW` call loads only the installed
resource DLL and checks a Unicode insertion. The receipt also records whether
the stock Windows installation contains the old Framework message file. Installing WPF 3.0.4 adds its own source. The observer writes one
control entry through that registered provider and checks older records when
each package is removed in turn. The elevated test task records Windows
Installer component clients, ACLs and the identity of the event log file.
To check the resulting installer cabinet and both guest evidence streams on
the host, run the [MSI verifier](../../windows-local/desktop-connection/prototype_msi_disc.py)
with the completed evidence directory. The private source and SPDX companion
archive documents the installed payload and its build provenance.
[MSI source and SPDX inventory](inventory.md).

On December 7, 2026 the local Windows Server 2025 x64 guest built the
standalone MSI for `cb1668f9` twice with SHA-256
`09ec368137a3e4b04446d457c506ac0cab8acd03b89a49db05e2a3d088d2a88c`.
The standard account recorded the installed worker's start and stop messages
before and after repair, with WPF installed, after reinstalling Rust and after
removing WPF. Repair restored the deleted 1,024-byte native DLL. The stock OS
also carried the Framework message DLL. A separate `FormatMessageW` call
loaded only the installed Rust module and rendered `Native event resource: Grüße 二`.

The original Rust record 2 and WPF control record 6 retained their IDs and
insertion strings. Removing either provider kept the other provider's message
readable. Reinstalling Rust restored the formatted text of record 2. Component
client enumeration and registry snapshots showed the separate product owners,
and the `.evtx` file kept NTFS identity `1688849860419175`. After the final
uninstall both component client lists were empty. The trial used the standalone
Rust MSI and the signed WPF 3.0.4 MSI. Its WPF control message came from
`System.Diagnostics.EventLog` in the standard account. A shared client count
above one across Rust MSI variants and native successor/minor-update transactions
with this message resource remain to be tested.

The Windows Event Viewer opened in the standard Explorer session. A separate
console capture of the first installation showed the Rust source and the first
two lines of the description in the German **Allgemein** pane. `Get-WinEvent`
returned the complete text including `Folder monitoring stopped.` The first
installation stopped at its registry observer before repair. The corrected
fresh run verified all seven installer stages, closed Event Viewer and shut
down normally. The combined receipt is
`artifacts/rust/prototype/cb1668f/checks/windows-installed-event-log-2/verified.json`
(SHA-256 `0996470e3cc32cb6550c28a762404e4b3f25e04547ef181e23ee2322c68ff565`).
The earlier visual evidence is in `windows-installed-event-log/visible-event-viewer-verified.json`
and `windows-installed-event-log/viewer-console-3.png` beside that run.
