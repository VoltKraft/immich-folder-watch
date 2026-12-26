# Process check in the private Rust MSI

The [Linux package builder](linux/README.md) embeds [one Rust action](process_guard.rs)
in the MSI Binary table. For maintenance and detected updates the execute
sequence runs it before the refusal condition and InstallValidate. The
64-bit Windows Installer ABI is `UINT WINAPI IfwObserveProcesses(MSIHANDLE)`.
An immediate action can update the private session property `IfwPrototypeOpen`.

The action takes a Toolhelp process snapshot and compares each executable
basename with `immich-folder-watch.exe` and `immich-folder-watch-worker.exe`
using ASCII case folding. A match sets the property to `1`. Reaching the end
of a complete enumeration clears it. Snapshot, enumeration, handle closure
or property failures return installation error 1603. The action never opens
a process, sends a message or attempts to stop anything. It writes no process
names to logs. A portable copy with either name can also prevent maintenance.
The snapshot cannot prevent a launch after enumeration.

## Build and verification

For the [Rust MSI and CAB build](linux/README.md#prepare-each-payload),
use the generated [named imports](named_imports.py) for both x64 and
experimental ARM64. The guard imports five functions from `kernel32.dll`
and `MsiSetPropertyW` by name from `msi.dll`. The current build needs
neither Windows SDK import library. The [payload check](linux_payload.py)
calls [verify_guard](process_guard.py) with the architecture and
compiler record. Compare the embedded Binary stream, the guard digest
and generated import hashes with that same build. Repeat the blocking
and retry cases on the disconnected Windows x64 VM.

### Historical Windows SDK build

For historical receipts with SDK import hashes, use the
[earlier candidate builder](candidate.py) at the recorded revision
with its pinned Rust toolchain for the target. [The compiler](process_guard.py)
builds one optimized Rust object in each of two temporary directories. It links
each DLL with the corresponding Rust distribution's COFF linker, no entry
point, no default libraries and just the Windows SDK 10.0.26100.0 import
libraries `kernel32.lib` and `msi.lib`. The latter supplies the short COFF
import for `MsiSetPropertyW` by ordinal 145. The compiler checks the machine,
symbol, library and ordinal before linking. It compares both DLLs byte for byte
before writing the candidate input.

The `processGuard` record in `build.json` carries both DLL digests, the source
and builder digests, compiler information and SDK import library hashes.
The builder pins both libraries on each architecture. Independently check the
four hashes against `c/um/<arch>/` in the signed NuGet packages
`Microsoft.Windows.SDK.CPP.x64` and `Microsoft.Windows.SDK.CPP.arm64`,
version `10.0.26100.9457`. The host can check the
extracted Binary stream with `verify_guard(path, arch, receipt)` and the
candidate checkout. Supply the embedded record and separately compare its
revision with the MSI revision. The check reads the PE machine, entry point,
export table, property string and exact imports. PE inspection alone cannot
prove the calling convention or behavior of the code.

From the repository root, run the focused host checks with the pinned Rust
toolchain on PATH. The Rust tests exercise basename handling, property updates
and failure returns without accessing the local process list.

```sh
python3 -B tools/rust-qa/prototype/msi/test_process_guard.py
work="$(mktemp -d)"
rustc --edition=2024 --test tools/rust-qa/prototype/msi/process_guard.rs -o "$work/test-guard"
"$work/test-guard"
```

On the disposable Windows x64 VM verify the [installed update](README.md#exercise-an-installed-update)
with both a live editor and a worker running alone. Check refusal before the
old product is removed, then retry after normal termination. Include repair
and uninstall. ARM64 is experimental and requires only a successful build.

## Independent x64 link on Linux

Use the checkout at the package revision and the extracted, digest-verified
`private-rust-msi-x64` directory as `package`. Set `sysroot` to the extracted
Rust 1.100.0 target sysroot containing `lib/rustlib/x86_64-pc-windows-msvc`
and `sdk` to the x64 SDK directory containing the two import libraries.
Use the pinned Linux x64 toolchain and 7-Zip with Compound file support.
The [Windows input notes](../offline/windows/README.md#archived-windows-x64-build-inputs)
describe the separate toolchain and SDK inputs.

```sh
set -eu
(cd "$package" && sha256sum --strict --check SHA256SUMS)
work="$(mktemp -d)"
tools=tools/rust-qa/prototype/msi
toolchain=artifacts/rust/toolchain
7z x -so -tCompound -- "$package/prototype.msi" Binary.IfwProcessGuard > "$work/embedded.dll"
PYTHONPATH="$tools" python3 -B - "$package" "$sdk" "$work" <<'PY'
import json, sys, zipfile
from pathlib import Path
import inventory, process_guard
package, sdk, work = map(Path, sys.argv[1:])
facts = json.loads((package / 'build.json').read_bytes())
libraries = {name: process_guard.sha(sdk / name) for name in ('kernel32.lib', 'msi.lib')}
process_guard.verify_libraries('x64', libraries)
process_guard.verify_msi_library(sdk / 'msi.lib', 0x8664)
material = inventory.guard_inputs(work / 'embedded.dll', facts)
with zipfile.ZipFile(package / 'companion.zip') as archive:
    if facts['architecture'] != 'x64' or any(archive.read(k) != v for k, v in material.items()):
        raise ValueError('Different guard sources or receipt')
PY
"$toolchain/bin/rustc" --sysroot "$sysroot" --edition=2024 \
  --crate-name=ifw_process_guard --crate-type=lib --target x86_64-pc-windows-msvc \
  --emit=obj -Cpanic=abort -Copt-level=2 -Cdebuginfo=0 \
  "--remap-path-prefix=$PWD=/ifw/source" -o "$work/guard.obj" "$PWD/$tools/process_guard.rs"
"$toolchain/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld" -flavor link \
  /nologo /dll /noentry /nodefaultlib /export:IfwObserveProcesses /machine:x64 \
  /dynamicbase /highentropyva /nxcompat /opt:ref /incremental:no /timestamp:0 /debug:none \
  "/out:$work/process-guard.dll" "$work/guard.obj" "$sdk/kernel32.lib" "$sdk/msi.lib"
cmp "$work/embedded.dll" "$work/process-guard.dll"
sha256sum "$work/guard.obj" "$work/process-guard.dll"
```

Only the DLL is compared. The COFF object is an intermediate output of this
local build. The native compiler receipt records the linked DLL digests.
