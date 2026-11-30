# Holding the installed WPF image during a private MSI transaction

The [transaction fixture](Cutover.wxs) observes WPF before `InstallValidate` and removes the original product after `InstallInitialize`. The [image sharing probe](image_sharing.py) tests whether the original 3.0.4 x64 apphost can still start at those boundaries and what happens if the installer client holds its NTFS file open throughout the transaction.

## Repeat on the disposable Server 2025 x64 VM

Use the [original installed fixture](../installed-writer.md) with WPF closed, the administrator on its console, no network adapter, and the shared 3072 MiB guest slot. Each mode requires a fresh output directory and starts with the original MSI registered. Copy the Python source and the `trial.msi` member with SHA-256 `3e45db4d06362e12640a81e984515ea585e87b62c028700074da2d4d90fc45c2` from the `cutover-toolhelp-1199b53` guest archive to the input DVD. Use the guest's existing x64 Python 3.11 or later. All attempts to launch WPF use `CREATE_SUSPENDED` and terminate before its first instruction.

Run the following in PowerShell. Set `$python` to the guest's Python executable. The same process must keep the handle and call `MsiInstallProductW`. Starting it with no console reproduces the successful client. `boundary` requests a rollback, followed by a rollback and a committed upgrade in `client`.

```powershell
foreach ($mode in @('boundary', 'client')) {
    $start = [Diagnostics.ProcessStartInfo]::new($python, "-IB D:\image_sharing.py $mode D:\trial.msi")
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $process = [Diagnostics.Process]::Start($start)
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw "$mode returned $($process.ExitCode)" }
}
```

For the separate console-holder control, start with the original MSI again. Run `& $python -IB D:\image_sharing.py external D:\trial.msi` in the console. This holder invokes a separate `msiexec.exe` and writes its first observation before the engine starts. Restart Manager can close the holder. Read its journal and the original MSI log from another process after the transaction. All modes put their evidence in per-mode directories under `C:\Program Files\IFW-Handover-QA`.

## Native observations

| Test on the original executable | Observation |
| --- | --- |
| Original MSI action callbacks without an image handle | After `Wix4CloseApplications_X64`, creating a suspended WPF process succeeded at `InstallValidate`, `InstallInitialize` and `RemoveExistingProducts`. The deliberate rollback returned 1603. |
| `CreateFileW(GENERIC_READ, FILE_SHARE_DELETE, OPEN_EXISTING)` on exact copies | `CreateProcessW` returned Win32 32 through the initial name, a hard link and the renamed name. `MoveFileExW` succeeded. Closing the handle allowed creation again. |
| Other sharing controls | Requesting `DELETE` with delete sharing also denied execution with 32. Requesting only `FILE_READ_ATTRIBUTES` with delete sharing, or `GENERIC_READ` with read and delete sharing, allowed execution. |
| Installed image held by a separate console process | Restart Manager reported application shutdown during nested removal. The holder disappeared, and the original product returned after the requested rollback (1603). |
| Installed image held by the MSI client, forced rollback | `MsiInstallProductW` returned 1603. The held handle followed the original into `C:\Config.Msi\*.rbf` and back under the original NTFS identity. Launch returned 32 before handle release and succeeded after release. |
| Installed image held by the MSI client, commit | `MsiInstallProductW` returned 0. The handle followed the image into the rollback directory and on to NTFS deletion. The old path was absent, the old MSI registration returned 1605 and the successor's state was 5. |

The held handle excludes subsequent starts of that file identity on the tested system. A production installer still needs to resolve every installed writer entry point to its registered component and validate each acquired image. It must exclude existing instances after acquisition and retain every required handle until the transaction result is known. Rollback revokes Rust admission. Authorizing the real installed Rust host requires a separate check of its committed registration, executable identity and exclusive profile writer before opening the existing profile. These trials cover the specified 3.0.4 apphost on its original NTFS volume.

The November 30 repeat ran the checked-in probe (SHA-256 `51d9447c5e7d3944459126f7fda119a88b63bed4eaf455416dd723dc50331ff8`) against WPF SHA-256 `b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675`. The original callback receipts give PIDs 1104, 4620 and 5976 in action order. The committed image retained file ID information `44fefd6c41fe6cb489f00200000002000000000000000000` until it reached the NTFS deletion directory. The guest journals and MSI logs are in `artifacts/rust/local-windows-server-2025-x64/20261130/installed-image-admission-01/native-archive.zip` (SHA-256 `274e6ffe2ba94b25e58c0ea2d427a9bcc4c243cd9bff3973c4026afc363004ae`). The external-console log in that archive comes from the first probe, whose controller disappeared during the requested rollback.
