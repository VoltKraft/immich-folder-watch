# Private VM trials for six Windows x64 tools

**Native execution pending.** The [guest runner](../../tools/rust-qa/prototype/offline/windows/vm_guest.py)
checks the [six-program ZIP](windows-vm-kit-e2845a6c.md), with SHA-256
`da7217e59def69275235f4d139ea72ce03aae3b2ae777fca8b4be1eebd8e510e`.
Use this only for the alternative build. Keep the original [candidate
acceptance](candidate-e2845a6c.md#windows-x64) and [44-program guest
trial](windows-workspace-guest-e2845a6c.md) separate.

## Check the inputs on Linux

Use the disposable Linux x64 environment of the [private notice review](windows-vm-notices-e2845a6c.md).
Keep the supplement with the private test material. For the product
source use `/scratch/rebuild/project` or a clean LF export of
`e2845a6cfe4b4f342c2170cfa41317ab2933a243`. Record the observer commit
separately. Do not mix the original and filtered files.

```bash
set -euo pipefail
umask 077
w=/observer/tools/rust-qa/prototype/offline/windows
archive=/out/vm.zip
product=/scratch/rebuild/project
python3.13 -IB -m unittest discover -s "$w" -p 'test_vm*.py'
python3.13 -IB "$w/vm_guest.py" check "$archive" "$product"
```

Expect 48 portable tests to pass with the full observer tree available.
The static check verifies the entire ZIP, both receipts, all six program
hashes, five endpoint inputs and 108 transport inputs. Both original and
filtered preparations passed under Python 3.12 and 3.13. All eight
combinations of source form and suite staged the expected files on Linux.
Only `run` starts Windows programs.

## Local console

Use a fresh licensed offline Windows Server 2025 x64 Desktop Experience
VM, build 26100, named `IFW-QA25`. Run on the unlocked console as the
local standard user `ifw-test` with profile `C:\Users\ifw-test`. Use
local NTFS, native x64 Python 3.13 with SQLite and SSL, Windows PowerShell,
OpenSSL on PATH and a short private temporary root. Permit loopback and
local resolution of `localhost`. Keep external networking disabled.
Use synthetic profiles and media only. Supply the ZIP, matching product
tree, observer checkout with LF bytes and notice supplement locally.
Use a fresh snapshot and result directory for each suite.

- Run the [worker and upgrade controls](windows-vm-worker-e2845a6c.md).
  Require four stop cases, four pipe cases and six upgrade refusals.
  No installer is bound to this client.
- Follow the [endpoint setup](windows-vm-endpoint-e2845a6c.md) for the
  required account marker before the same-session and exclusive-open
  checks. The real two-session and atomic save tests remain separate.
- Run the two transport groups below separately. Only the second group
  changes the disposable user's Windows proxy settings.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location C:\QA\observer
$runner = 'tools\rust-qa\prototype\offline\windows\vm_guest.py'
$archive = 'C:\QA\vm.zip'
$product = 'C:\QA\product'
$suite = 'transport'
$output = Join-Path $env:LOCALAPPDATA "IFW-$suite-e2845a6c-01"
py -3.13 -IB $runner check $archive $product
if ($LASTEXITCODE) { throw 'Wrong VM inputs' }
py -3.13 -IB $runner run $archive $product $output --suite $suite --disposable-windows-user
if ($LASTEXITCODE) { throw 'Guest trial failed' }
py -3.13 -IB $runner verify $archive $product $output --suite $suite
if ($LASTEXITCODE) { throw 'Guest replay failed' }
```

For `transport` expect both Rust suites to finish without skipped,
filtered or failed tests, 17 synthetic access cases and 53 Windows
wire cases. Require zero redirect requests and credentials, no HTTP
request on untrusted TLS and no connection with a non-ASCII key or
without the required HTTP opt-in.

**Optional proxy changes.** Start from a separate disposable snapshot,
record the original settings privately and repeat the block with
`$suite = 'system-proxy'`. The [fixture](../../tools/rust-qa/realtime/windows_system_fixture.py)
temporarily changes the current user's Internet connection settings,
including manual, bypass, automatic and PAC choices. The
[supervisor](../../tools/rust-qa/prototype/offline/windows/vm_transport.py)
keeps a second copy in memory and attempts restoration even on timeout.
Expect 17 cases, no origin or relay connection during the PAC refusal,
and restoration verified by both processes. Independently recheck the
settings. Revert the VM after collecting evidence, including after any
failure or interrupted cleanup.

## Replay the evidence

Keep each complete result tree private with `result.json`, the child
logs and reports, host and observer identities, and hashes of the
inputs. Preserve the bytes when copying. On Linux keep the same
`w`, `archive` and `product`. Set `output` to the returned directory
and `suite` to the corresponding `transport`, `system-proxy`, `worker`
or `endpoint`.

```bash
python3.13 -IB "$w/vm_guest.py" verify "$archive" "$product" "$output" --suite "$suite"
```

Expect a zero exit and the same summary. The reader recomputes the
evidence hashes and checks the observer and source selection. A replay
cannot independently establish execution, host identity or actual DLL
resolution. Record the loaded paths and review system UCRT and any VC
dependencies in the guest.

## Separate Linux rehearsal

An isolated Debian 13 x64 build used the e2845a6c source export,
reviewed directory sources and Rust 1.100.0. Without a local hosts file
the localhost proxy test could not resolve its name. Adding only
`127.0.0.1 localhost` to the private namespace fixed the fixture.
With a fresh Cargo home and target, external networking disabled, debug
symbols and incremental compilation off, these commands passed from
`rust`. Set `CARGO_TARGET_DIR` and `results` to fresh absolute paths.

```bash
set -euo pipefail
umask 077
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
rt=../tools/rust-qa/realtime
cargo test --frozen -p ifw-http --features realtime --lib
cargo test --frozen --manifest-path "$rt/Cargo.toml"
cargo build --frozen --manifest-path "$rt/Cargo.toml"
probe=$CARGO_TARGET_DIR/debug/ifw-realtime-probe
python3.13 -B "$rt/access_check.py" --probe "$probe" --output "$results/access-check.json"
python3.13 -B "$rt/verify.py" --probe "$probe" --output "$results/sessions.json"
```

Linux passed 52 HTTP unit tests, one realtime unit test, 17 access cases
and 76 wire cases. The synthetic Windows enumeration matched all 53
expected names. No Windows network settings changed and no Windows
program ran in the Cloud.
