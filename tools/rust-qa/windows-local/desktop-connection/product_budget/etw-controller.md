# Separate ETW controller for the disposable Windows x64 comparison

Run the [ordinary product budget trial](README.md) on the fresh isolated
guest. The [earlier account check](../../performance.md#first-run-with-partial-etw-access)
recorded Windows error 5 when the standard account tried to start ETW.
The current comparison records those probes separately. It leaves the
console account's groups, privileges and provider permissions unchanged.
Both applications and the optional offline decoder run as that user.

## Provisioning and capture

Only `--trial product-budget` places [the controller](etw_controller.py)
on the setup DVD. The installer records its SHA-256 in the job manifest
and host inputs. Before the standard account logs in,
[provision.ps1](../provision.ps1) checks the mode, controller digest and
install-only marker. It creates a separate SYSTEM task in session zero.
The test SID receives read and execute access in the protected
`C:\ifw-runtime\budget-etw` directory. Only SYSTEM and administrators have
write access. The embedded Python interpreter starts in isolated mode.
The controller verifies both historical native recorder digests before
announcing its endpoint.

The [standard-account client](etw_client.py) reads a one-use rendezvous
from the protected directory. The controller accepts one authenticated
connection on IPv4 loopback in the NIC-free guest. It checks the subject
PID, active console session, standard SID, non-elevated token and fixed
image path. It holds the process handle throughout capture. Only the
installed WPF application and packaged Rust GUI can provide presentation
events. Only WPF and the packaged Rust worker can provide file events.
The controller reconstructs the synthetic corpus prefix from 32 hexadecimal
digits. The native recorder compares that prefix against recorded names.
No privileged code opens the supplied media directory or launches either
product.

Each trace writes to a new controller-owned directory. The observer waits
for the original recorder's READY line, requests completion and reads the
output only after successful native exit, verified session removal and
COMPLETE. The client closes its ETL readers before requesting removal.
The controller removes its own named files and confirms cleanup before
the next sample. On disconnect it drains the recorder and checks its own
session by GUID and ETL path. A refused StartTrace owns no session.
If an observation times out, the client requests FINISH and RELEASE while
the observed job is still held. Only then does it close the connection.
This keeps a failed inventory from turning into a missing trace stop.
Native trace failures include the recorder exit status, ETL byte count
and numeric error codes when available.

The controller allows 1,080 seconds between requests. The interval from
READY to FINISH includes the suspended WPF startup and two independently
bounded 480-second inventories. As in the original file capture, allow
240 seconds to drain and decode the native trace. The client waits up to
300 seconds for a reply, including the owned-session stop check. The
separate Rust streaming decoder also has a 240-second limit. The one-shot
task expires after 210 minutes, ten minutes beyond the desktop observer's
limit. The recorder still limits a file trace to 3,072 MiB.

Three WPF trials precede three Rust trials. An unavailable decoder or
insufficient space can leave all six file measurements open. Switching to
Rust with a partial WPF scan series is refused. Only this trial allows a
decoded report up to 2 MiB to preserve all six inventory ledgers and
response timelines. Its serial log is bounded to 3 MiB including base64.
The host still enforces the 1 MiB limit outside that single result and
on all other trials. ETL files stay on the disposable guest disk.

## Portable checks

From the repository root, set `IFW_TEST_PWSH` to a local PowerShell
executable to include syntax checks for the two guest scripts.

~~~sh
python3 -B -m unittest discover -s tools/rust-qa/windows-local/desktop-connection -p 'test_etw_controller.py'
python3 -B -m unittest discover -s tools/rust-qa/windows-local/desktop-connection -p 'test_product_budget_integration.py'
~~~

The portable tests exercise admission, controlled paths, cleanup after
interruption and rejection of an incomplete capture with synthetic recorder
output. A native guest run must still verify the SYSTEM task, the product
tokens, both ETW providers, calibration reopens and complete inventories.
