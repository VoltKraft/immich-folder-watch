# Checking the private LLVM-MinGW workspace on Windows x64

**Only preparation has run.** The [new checker](../../tools/rust-qa/prototype/offline/windows/workspace_guest.py)
accepts the [separate internal ZIP](windows-workspace-kit-e2845a6c.md)
with SHA-256 `a57ec9164e73cc9aca7add0d176782a7bd005ce70be8e229f44b18bf65407698`.
The [original MSVC tests](../../tools/rust-qa/windows-local/README.md#workspace-and-network)
still require the original archive, its compiler messages and its own checkout.
Neither run clears the [rights to the test files](microsoft-operator-e2845a6c.md#windows-test-files).

## Prepare the guest inputs

Use a private build environment and the same observer revision for all
steps. Retain the output from [both builds and the producer](windows-workspace-kit-e2845a6c.md#produce-on-linux-x64).
On Linux x64, use Bash, Git, GNU tar and Python 3.13. Work from the
observer root. Keep the product and observer trees separate with the
original LF bytes. Use the filtered reconstruction's `rebuild/project`
as `product`, or extract the original sources as follows.

```bash
set -euo pipefail
umask 077
archive=/out/workspace.zip
d=$(mktemp -d)
product=$d/product
mkdir "$product"
git archive e2845a6cfe4b4f342c2170cfa41317ab2933a243 \
  rust/apps/immich-folder-watch rust/crates rust/.cargo rust/Cargo.toml \
  rust/Cargo.lock rust/toolchain-inputs.json rust/tests/fixtures/legacy \
  tools/rust-qa/yaml tools/rust-qa/storage/{evidence,product_snapshot}.py \
  tools/rust-qa/config-validation/apply-connection tools/rust-qa/realtime/verify.py |
  tar -xf - -C "$product"
w=tools/rust-qa/prototype/offline/windows
git rev-parse HEAD
python3.13 -IB -m unittest discover -s "$w" -p test_workspace_guest.py
python3.13 -IB "$w/workspace_guest.py" check "$archive" "$product"
```

Expect 15 passing controls and verification of 43 test programs,
the release reader and the inputs for both child observers. The checker
verifies the entire archive, both JSON receipts and every executable
before use. It stages 190 TLS sources and 60 snapshot files including
58 fixtures. With `check` it reads the program bytes without extracting
or executing them. Keep these private inputs on the operator's isolated
systems. Review access, notices and source obligations before any transfer.

## Run on a disposable account

**Not run.** Use a licensed offline Windows Server 2025 x64 Desktop
Experience VM, a clean snapshot, an interactive standard user at the
unlocked console, short local NTFS paths with 8.3 creation enabled,
Windows PowerShell, x64 CPython 3.13 with SQLite and SSL, and OpenSSL
on PATH. Allow loopback only. Use synthetic profiles and media.
Stage the above ZIP and product directory in `C:\QA` and the observer
tree in `C:\QA\observer`. Use a new result directory for each run.

The [TLS trial](../../tools/rust-qa/config-validation/apply-connection/README.md)
temporarily adds the **public** QA root certificate to `CurrentUser/Root`.
Inspect the certificate when prompted by Windows. Addition and removal
each allow 120 seconds. Check absence before and after the test. A
shutdown can interrupt cleanup. Preserve the private evidence and revert
the disposable snapshot even on failure. Never use a personal account.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location C:\QA\observer
$runner = 'tools\rust-qa\prototype\offline\windows\workspace_guest.py'
$archive = 'C:\QA\workspace.zip'
$product = 'C:\QA\product'
$output = 'C:\QA\results\workspace-llvm'
py -3.13 -IB $runner check $archive $product
if ($LASTEXITCODE) { throw 'Input check failed' }
py -3.13 -IB $runner run $archive $product $output --disposable-windows-user
if ($LASTEXITCODE) { throw 'Guest trial failed' }
py -3.13 -IB $runner verify $archive $product $output
if ($LASTEXITCODE) { throw 'Guest evidence failed' }
```

Preserve the complete result tree with its original bytes, observer
commit, archive digest and VM identity. For an independent check, set
`output` to the absolute path of this tree on Linux and repeat the
following after the preparation above.

```bash
python3.13 -IB "$w/workspace_guest.py" verify "$archive" "$product" "$output"
```

Expect a zero exit and a pass count over all 43 logs. Review these
observations with the operator who ran the guest. Checksums alone
cannot establish that a specific machine ran the trial.

- No failures or filtering. Seven ignored cases in the ordinary run
  comprise four application HTTP cases run separately here, two encrypted
  SMB cases and one second-volume NTFS case. The latter three still
  require the [original storage procedures](candidate-e2845a6c.md#windows-x64).
  Require all three distinct short-name observations.
- The release reader checks the four C# snapshots, eight historical
  layouts, two stored-key cases, two malformed optional tables and
  two refusal cases without changes. This run uses zero signed worker
  captures.
- Require three unknown-CA alerts and zero HTTP requests before the
  trusted trial. Expect 2, 4 and 0 requests for the three trusted
  scenarios, both permission trials, intact profiles and evidence of
  certificate removal in `apply-http/windows-trust.json`. Check loaded
  DLL paths and system UCRT separately in the guest.

## Cloud evidence

Python 3.12 and 3.13 accepted the original sources. Python 3.13 also
accepted the filtered reconstruction and staged all 44 executables and
250 support files. Supplying the current observer as product failed on
a changed application source. The separate Linux rehearsal used only
Linux executables and the staged snapshot and TLS observers. The
snapshot cases above and both TLS trials passed with process-local
trust for the positive case. Windows certificate changes, NTFS, native
execution and verification of a real guest result remain **untested**.
