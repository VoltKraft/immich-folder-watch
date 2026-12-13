# Process check in the private Rust MSI

[The candidate builder](candidate.py) embeds [one Rust action](process_guard.rs)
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

Follow the [native candidate instructions](README.md#compile-a-current-x64-and-experimental-arm64-pair)
with the pinned Rust toolchain for the target. [The compiler](process_guard.py)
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
