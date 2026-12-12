# First editor and Windows Shell menu language

Run this trial on the unlocked Explorer console of the disposable 3072 MiB
Windows Server 2025 x64 VM as its standard user `IFW-QA25\ifw-test`. Start
with a fresh overlay and an absent `Immich Folder Watch` directory in the
account's LocalAppData. The observer creates that directory exclusively. It
checks file contents and identity before removing its own YAML. An existing
profile or shipping WPF process stops the run.

## Inputs

Keep the original `rust-gui-windows-x64-<revision>` and
`rust-tray-windows-x64-<revision>` ZIPs for the same full compiler revision
and record both SHA-256 digests from Actions. The observer takes the ordinary
editor from the desktop ZIP and the inventory worker from the tray ZIP. It
checks the editor against its original source archive, compiler stream,
painter graph and text resources. The worker must match its own compiler
inventory and PE digest. Keep the exact observer checkout used on the guest
for replay. [Desktop compiler](../../../../.github/workflows/rust-windows-x64-gui-build.yaml)
· [Worker compiler](../../../../.github/workflows/rust-windows-x64-tray-build.yaml).

Build the read-only .NET reference from the repository root using the SDK
in `global.json`. The project links the shipping installation path and
localization classes and uses the SDK's local reference packs.

```sh
dotnet build tools/rust-qa/gui/windows-language/reference/LanguageReference.csproj \
  -c Release --artifacts-path "$PWD/artifacts/rust/windows-language/reference" \
  -p:ContinuousIntegrationBuild=true
```

Copy `LanguageReference.dll`, `LanguageReference.deps.json` and
`LanguageReference.runtimeconfig.json` from
`artifacts/rust/windows-language/reference/bin/LanguageReference/release/` to
a read-only input directory. Provide the
[private .NET 10.0.12 x64 runtime](../../windows-local/yaml.md) on the guest.
The native console and UI Automation observers use the system's Windows
PowerShell. Use a tracked observer checkout containing the compiler revision
and its matching compiler inputs, both original ZIPs and the three read-only
.NET files. The result records the observer revision separately.

```powershell
python -B tools/rust-qa/gui/windows-language/guest.py --archive D:\tray.zip `
  --archive-sha256 $trayDigest --desktop D:\desktop.zip --desktop-sha256 $desktopDigest `
  --head $revision --dotnet C:\QA\dotnet\dotnet.exe `
  --reference D:\language-reference --output C:\QA\language-run
```

## Native readback

A fresh .NET process records its `CurrentUICulture`, the shipping
`LocalizationService.ResolveCulture` result, the actual LocalAppData known
folder and `InstallationPaths.GetConfigPath()`. For three ordinary starts, the
.NET process and GUI inherit the test account's original `USERPROFILE` and
`LOCALAPPDATA`. They have an absent config, an explicit German config and an
explicit English config in turn. The separate worker inventories its synthetic
test directory throughout.

For the fourth start, both processes receive the same two redirected directories
from the inventory fixture. The original .NET process must resolve the staged
LocalAppData. The config there selects the opposite of the account's UI
language. Each trial puts the opposite saved language in the unused location
and verifies both locations after Quit. The guest archives each existing YAML
file and the .NET path and culture readback. Its Windows language settings stay
in effect throughout.

The ordinary primary starts hidden with its inventory worker. The
[Explorer menu observer](../../windows-launcher/tray-menu.md) identifies the
registered icon on the account's taskbar, opens the first popup with a physical
context click and reads the command labels from the owned native menu. Its
Open command reveals the first editor. Windows UI Automation reads the two
visible field names, password masking and language-switch button on that PID
and HWND. The observer then selects Restart and Quit from the same Shell menu,
keeps the original provider transcripts, and checks worker exits and cleanup.

Copy the entire guest output directory to the host. On the recorded observer
checkout, supply both original compiler ZIPs, their Actions digests and the independently built
reference directory to replay the recorded results.

```sh
python3 -B tools/rust-qa/gui/windows-language/replay.py "$guest_output" \
  --archive "$tray_zip" --archive-sha256 "$tray_digest" --head "$revision" \
  --desktop "$desktop_zip" --desktop-sha256 "$desktop_digest" \
  --reference artifacts/rust/windows-language/reference/bin/LanguageReference/release
```

The German accessibility, display, IME, contrast and keyboard regression
observers use separate temporary profiles with an explicitly saved German
preference. The NVDA case starts its GUI through the same keyboard observer.
Historical retained-renderer recordings keep their original sources and
compiler receipts.

## Windows Server 2025 x64 result

At `2e938b1` the disposable standard user's UI culture was `de-DE`.
The first Explorer menu and the first editor used German with an absent
configuration and with an explicit German setting. Both displayed
English with a saved English setting and with English in the redirected
LocalAppData. The German editor exposed `Dateiname`, `Kennwort` and
`English`. The English editor exposed `Filename`, `Password` and
`Deutsch`. The password control remained masked in all four cases.
Each primary received Open, Restart and Quit from its original Explorer
menu and exited with code zero. The synthetic account directory was removed.

The ordinary PE SHA-256 is
`bc7f8191b00a3a83bf3d7aece7754d16764a9b19c9dbc56d6915555f7cd43211`.
The host replay verified the 50-member guest archive with SHA-256
`e67d32477cf960fa4bc8dd284369315c7d69a9ab7d8256f6ed35037a06a5f923`.
[Original native compiler and worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867609/artifacts/15267267153).

To replay this historical run, use the observer checkout at `2e938b1` with
its original single tray ZIP, digest, reference directory and guest output.
Its ordinary editor was then the `canonical/` image in that ZIP. The original
command takes `--archive` and `--archive-sha256` without a desktop ZIP.

## First editor on hosted Windows ARM64

The [native display job](../../../../.github/workflows/rust-windows-arm64-display.yaml)
runs `python -B tools/rust-qa/gui/windows-language/arm64.py` after it archives
the canonical ARM64 executable and matching worker. The supervisor creates a
private input desktop on the original unlocked console. It launches three
fresh primaries with an absent preference, a saved English preference and a
saved German preference. Each has its own marked LocalAppData folder.

Before each start, a fresh native PowerShell process reads the ordered Win32
user UI languages and its own managed UI culture. Its receipt identifies the
process and OS machine types, PowerShell executable, edition, version, CLR
and core library. Windows PowerShell uses .NET Framework. This observer
compares the first editor with the OS language and saved settings. The
separate x64 run above uses the shipping .NET language resolver.

With the actual tray registration refused on this desktop, UI Automation
reads the filename, protected password, language switch and fallback Quit
button on the original visible HWND. A command-pipe Quit drains the GUI and
its worker after the capture. The report records the cleanup of all three
profiles and the return to the original input desktop. The native Explorer
menu requires a separate interactive Shell observation.

Replay the original workflow ZIP from a checkout containing the compiler
revision and use the digest reported by Actions.

```sh
python3 -B tools/rust-qa/gui/windows-language/arm64_replay.py "$display_zip" \
  --archive-sha256 "$actions_digest" --head "$revision"
```

The focused tests also accept the original German control from
[artifact 15261487514](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46138706469/artifacts/15261487514)
for the four localized roles and password masking.

```sh
python3 -B tools/rust-qa/gui/windows-language/arm64_replay.py "$original_control_zip" --historical-control
```

## Windows 11 ARM64 result

At `5570c18`, Win32 returned `en-US` as the first preferred UI language
and native Windows PowerShell 5.1 reported the same current UI culture.
With no preference and with saved English, the first editor exposed
`Filename`, `Password`, `Deutsch` and `Quit`. With saved German it
exposed `Dateiname`, `Kennwort`, `English` and `Beenden`. The password
field was protected in every case. The observer bound each set of
controls to its own visible HWND and primary PID. All three GUI processes
exited with code zero, their workers stopped and the observer restored
the original input desktop in session 2.

Detached replay verified the native ARM64 images, 41 compiler source
files and the observations against the original 44,516,179-byte archive
with SHA-256 `2781a41a93332306a12554c0b35e2d96a5ac30aa4df5921ee0c3db93c1309146`.
Five separate selection and display checks in this run failed. The ARM64
Explorer menu, mixed-DPI desktop and connected RDP session are still open.
[Original display archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46155025644/artifacts/15268045863) ·
[Native workflow run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46155025644).
