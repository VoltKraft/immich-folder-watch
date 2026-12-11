# Cold native Windows x64 build in the local test VM

For revision `6dc70469977e364a35faf196b97430897ff9f048`, the guest can
compile the three portable programs from the [original source archive](README.md).
The separate private DVD carries the compiler and libraries from the project's
local caches. The Windows SDK and Visual C++ files are for the isolated local
test. Keep this medium in the private test cache.

## Prepare the DVD on Linux

Run these commands from the project root. Supply the original Python
embeddable ZIP and MinGit ZIP already used by the local guest. Each has a
fixed SHA-256 in the assembler. Choose a new output directory and ISO name.

```sh
python3 -B tools/rust-qa/prototype/offline/windows/guest_media.py \
  --output "$new_directory" --python "$python_zip" --mingit "$mingit_zip"
xorriso -as mkisofs -quiet -iso-level 3 -J -R -V IFWCOLD \
  -o "$new_iso" "$new_directory"
sha256sum "$new_directory/inputs.json" "$new_iso"
```

The assembler checks all 38 original Microsoft payload hashes against the
previously verified input receipt and reads each selected member back from
the completed tools ZIP. It maps SDK cabinet member IDs to SDK paths using the
reviewed MSI file tables. The Store Apps Tools cabinet supplies the companion
`ServicingCommon.dll` imported by its `rcdll.dll`. The two original SDK
packages include different versions at that filename. Rust, Cargo and
rust-std come from their original Rust 1.100.0 component archives. MinGit
restores the exact Git tree. The DVD contains no built product images.
The [original input record](README.md#archived-windows-x64-build-inputs)
describes the limits of the archived Microsoft catalog and file-level evidence.

## Build in the guest

Mount the DVD read-only in a fresh Windows Server 2025 x64 guest with no
network adapter. Use the existing exclusive VM slot, an encrypted local test
disk and the usual 3 GiB of RAM. Use a short, new local directory writable
by the test account. On a freshly provisioned guest the operator can grant
the standard account Modify permission on a short parent such as `C:\q`.
The longest restored vendor filename already has 237 characters relative to
the build directory. Use the native 64-bit Windows PowerShell. Substitute the
SHA-256 of `inputs.json` measured on the host.

```powershell
$dvd = ([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.DriveType -eq 'CDRom' -and $_.VolumeLabel -eq 'IFWCOLD' }).RootDirectory
powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dvd 'cold_build.ps1') -InputsSha256 $hostInputsSha256 -Work C:\q\n
```

The script verifies the read-only inputs, expands the private toolchain, and
sets its developer environment for this process. It first compiles and runs a
small C/CRT control and compiles an SDK resource. Cargo uses one job, empty
target directories and frozen dependency resolution. The unchanged replay in
the verified source archive checks each native compiler receipt and the full
PE hash of each new program. When all three agree, the original package tool
in the restored Git tree regenerates the embedded SPDX, notices and portable ZIP.

Copy `C:\q\n\result.json`, `C:\q\n\build\pe-comparison.json`,
`C:\q\n\compiler-smoke.json` and the ZIP under `C:\q\n\portable` to the
test evidence before discarding the encrypted guest. The expected ZIP SHA-256
is `3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0`.
A packaging difference records both archive hashes and each differing member.
A compiler failure returns a nonzero exit and leaves its work files for
inspection within that guest.

## Run the complete local guest

After the operator of the installation tests releases the exclusive VM slot,
the Linux supervisor can run the cold build unattended. Supply the verified
original Windows Server 2025 x64 ISO, compiler ISO, embedded Python and a
new output directory. The default guest has 3 GiB of RAM.

```sh
python3 -B tools/rust-qa/prototype/offline/windows/guest_vm.py \
  --windows-iso "$windows_iso" --compiler-iso "$compiler_iso" \
  --python "$python_zip" --output "$new_run"
```

The supervisor installs a fresh private system on an anonymous encrypted
disk, ejects the provisioning medium and starts the build at the synthetic
standard user's interactive sign-in. A per-run marker binds the removable
result disk to its serial result. After the guest powers off, the supervisor
reads the files with mtools. It hashes all three returned PE files and original
compiler receipts, verifies the ZIP contents and reports the full ZIP digest.
`--prepare-only` exercises the installation input hashes, seed creation and
output disk preparation before the VM slot is available.

For `589014bd`, prepare the matching compiler DVD with the full product
revision. Pass the same revision to the VM supervisor:

```sh
python3 -B tools/rust-qa/prototype/offline/windows/guest_vm.py \
  --revision 589014bd62d2fed1c67958b826e7429aeced0bf1 \
  --windows-iso "$windows_iso" --compiler-iso "$compiler_iso" \
  --python "$python_zip" --output "$new_run" --ram 3072
```

The supervisor checks the selected DVD, its input manifest and the reference
portable package receipt for that revision. The standard account builds in
`C:\q\n`. The current DVD also captures the inputs of the final worker and
editor links. After shutdown the host reads their indexes from `returned/coff.zip`,
checks their image and linker digests against the corresponding native files,
and records the result in `coff-indexes.json`. If a PE differs, the independent
PE comparison can still read the returned images and compiler records.

During installation the supervisor periodically captures the private setup
screen under its temporary directory. If the Windows Boot Manager displays
the recognized default Windows Setup entry, it sends Enter once. The second
local QMP monitor permits inspection of the same guest while setup runs.

If Windows compresses the identical ZIP members differently, the supervisor
also runs the package script in the verified Linux-side source restoration
under `artifacts/rust/prototype/6dc7046/offline/isolated`. That comparison
uses the actual programs and compiler receipts returned by this Windows guest.
The result keeps each ZIP digest and identifies the packaging host.

## Result for revision `6dc70469`

The December 7 cold build used Windows Server 2025 x64 build 26100, 3 GiB
of RAM, one Cargo job and the interactive standard account `ifw-ui`. The
guest had no virtual network adapter. It verified the original inputs, ran
the compiled C/CRT control, compiled its SDK resource and built all three
Windows programs. The source receipt covers 472 original archives. The first
attempt was stopped by the operator before installation was confirmed. Its
record is `native-01/outcome.json`. The following results are from the
independent second guest under
`artifacts/rust/prototype/6dc7046/offline/guest-build/native-02`.

| Program | Original portable SHA-256 | Cold guest SHA-256 |
|---|---|---|
| Starter | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` |
| Worker | `511497254359e51e2cd21e1cfc737be861e3d3a7ac7c444166c1950e9a2f2ddc` | `89cf9017c1fa6cb92600b007814dd8104743580c0af1ca5365644d4f420a38fe` |
| Editor | `2e18ecf2e73edd79be0c980145f556fb6eaf7cb595f1965ba52e16f1d9f4d1bc` | `dbefeeb09e35aebbde92485ad0b1a41c362587336c5aa8e5f68e511f77df0fbb` |

The native replay stopped before ZIP creation when the worker and editor
hashes differed. Both compiler receipts match the original in every field
apart from the executable hash. The receipts cover Rust 1.100.0, LLD,
the linker flags, Cargo units and native build directives. The starter
and its compiler receipt are byte-identical.

The editor and worker have zero COFF timestamps, empty debug directories
and matching `.tls` sections. Their `.text`, `.rdata`, `.data`, `.pdata`
and `.reloc` sections differ. A comparison of the AMD64 exception tables
finds 3,445 uniquely matching editor code ranges and 2,672 worker ranges
with identical bytes placed at different addresses. The ASCII Rust source
paths found under the reviewed `/ifw` and `/rustc` prefixes match as sets,
with 557 in the editor and 359 in the worker. The original build used a
worker target directory under the Actions checkout and a temporary directory
for the GUI build. The guest
used `C:\q\n\build\worker-target` and `C:\q\n\build\desktop-target`.
The original compiler receipts do not record the ordered COFF objects or
library members presented to the linker. The first differing input that
produced the changed code layout remains unknown. Exact offline reproduction
of the full portable ZIP remains open.

The guest acknowledged shutdown. QMP recorded `guest-shutdown` and QEMU
exited with status 0. The host removed the encrypted disk, its key and the
temporary guest directory. The host read the three programs and their receipts
from the closed result volume and matched them to the independent serial report.
The [comparison tool](compare_native.py) repeats that comparison and the PE
section and exception-table measurements.

```sh
base=artifacts/rust/prototype/6dc7046
python3 -B tools/rust-qa/prototype/offline/windows/compare_native.py \
  "$base/offline/guest-build/native-02" \
  "$base/windows-x64/immich-folder-watch-windows-x64.zip" \
  "$base/checks/windows-package.json"
```

The saved `native-02/native-comparison.json` has SHA-256
`bf492aeeb3a4cb821c56f4596a644d8ae82dced3593f61a4c98aa7c9d846ba97`.
For a subsequent comparison, [record the COFF inputs](coff-inputs.md) on
each native build and verify that each recorded link reproduces its own PE.
