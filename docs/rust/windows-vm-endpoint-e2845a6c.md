# Optional Windows x64 endpoint trial for e2845a6c

**Windows execution pending.** This private check exercises the
[LLVM-MinGW session endpoint](windows-vm-tools-e2845a6c.md) in one
active desktop session. It needs no installed MSI or running Immich
server. Keep the alternative program separate from the archived
[MSVC tests](../../tools/rust-qa/windows-local/README.md).

## Prepare the disposable guest

Use a fresh licensed Windows Server 2025 x64 VM, build 26100, named
`IFW-QA25`. Disable external networking. Use native x64 Python 3.13,
the current observer checkout with LF line endings and the matching
e2845a6c product source tree. Put the [private six-program VM ZIP](windows-vm-kit-e2845a6c.md) and
both trees on the local disk. The only test account is the dedicated
local standard user `ifw-test` with profile `C:\Users\ifw-test`.
Keep the checkout, evidence and marker private. Start from a clean
snapshot with no existing endpoint, desktop application or other
session of this account.

As the **VM administrator**, create the
[endpoint's required marker](../../tools/rust-qa/instance/cross-session/msi_endpoint.rs)
once in the fresh guest. This intentionally fails if the directory
already exists. Never create it on a workstation.

```powershell
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'IFW-QA25') { throw 'Wrong VM' }
$account = [Security.Principal.NTAccount]::new($env:COMPUTERNAME, 'ifw-test')
$sid = $account.Translate([Security.Principal.SecurityIdentifier]).Value
$dir = New-Item -ItemType Directory -Path 'C:\Program Files\IFW-QA-CrossSession'
$text = "IFW disposable installed MSI session test`n$sid`n"
[IO.File]::WriteAllBytes((Join-Path $dir.FullName 'marker.txt'), [Text.Encoding]::ASCII.GetBytes($text))
```

Sign out the administrator. Log on to the unlocked VM console as
**IFW-QA25\ifw-test**. In an ordinary PowerShell window at the root of
the observer checkout, set `$archive` to the absolute path of the new
private VM ZIP and `$product` to the e2845a6c checkout root. Use no
host shares, redirected profiles or reparse points. The existing
[guest verifier](../../tools/rust-qa/prototype/offline/windows/vm_guest.py)
checks the exact six programs, VM receipt and source selection before
extracting the endpoint into a temporary directory.

```powershell
$ErrorActionPreference = 'Stop'
$windows = 'tools/rust-qa/prototype/offline/windows'
$guest = "$windows/vm_guest.py"
$output = Join-Path $env:LOCALAPPDATA 'IFW-Endpoint-e2845a6c-01'
py -3.13 -IB -m unittest discover -s $windows -p test_vm_endpoint.py
if ($LASTEXITCODE) { throw 'Endpoint regression controls failed' }
py -3.13 -IB $guest check $archive $product
if ($LASTEXITCODE) { throw 'Input check failed' }
py -3.13 -IB $guest run $archive $product $output --suite endpoint --disposable-windows-user
if ($LASTEXITCODE) { throw 'Endpoint trial failed' }
py -3.13 -IB $guest verify $archive $product $output --suite endpoint
if ($LASTEXITCODE) { throw 'Endpoint replay failed' }
```

## Expected evidence

The [observer](../../tools/rust-qa/prototype/offline/windows/vm_endpoint.py)
checks SHA-256 `ca193b0fe8ac79452979f956e42a3c248ec250ff8baa4226393d1c9aebe40f21`
for `msi-session-endpoint.exe`. It reuses the existing standard-user,
process identity, file ID and sharing observers. Keep their 15 source
files together at one observer revision. At `746f8e66` only the shared
archive writer changed among those 15 files to include the project
license. Recheck older observations with their own reader. Only the child processes receive the temporary
`LOCALAPPDATA` under `$output\endpoint\local`.

- The primary creates the mutex and reports `RUST_PRIMARY`. A second
  launch in that session reports `created=false` and exits with code 1
  for the existing primary. The first process reports `RUST_RELEASED`
  and exits zero.
- The next process holds the exact synthetic configuration. Its volume
  and file ID must match an independent Win32 query. Read and write
  opens both return sharing violation 32. After `CONFIG_RELEASED` and
  exit zero, a read/write open succeeds. Bytes and identity must match.
- Both commands print identical summaries with `sameSessionRefusal`
  and `exclusiveConfig` true. Keep the complete output including the
  synthetic fixture, `endpoint/result.json` and outer `result.json`.
  Preserve bytes exactly. The same `verify` command works offline with
  Python 3.13 on Linux, using the same inputs and observer revision.
  Revert the guest snapshot after collecting the private results.

Only the six [synthetic regression controls](../../tools/rust-qa/prototype/offline/windows/test_vm_endpoint.py)
and observer import checks ran in Linux with Python 3.12 and 3.13.
The actual VM trial and replay of native evidence remain **unexecuted**.
This trial leaves `crossSessionTested` and `installedMsiTested` false.
Keep the [original two-session checks](rw02-cross-session.md) with
two active logons of one disposable standard user, installed WPF
handover, writer admission, apply and atomic-save observations separate.
The [candidate acceptance procedure](candidate-e2845a6c.md#windows-x64)
still applies. Do not substitute the alternative executable into any
archived test bundle.
