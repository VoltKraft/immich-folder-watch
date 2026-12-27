# Cold native Windows x64 build in the local test VM

The local guest builds the three Windows x64 portable programs for
`170eb55a`, `589014bd` and `6dc70469` from their [original source archives](README.md).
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

The default revision is `6dc70469`. For a supervised run, use the assembler's
`--iso` option as shown below. It normalizes the DVD metadata, extracts the
finished image and verifies every file against the staging directory.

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

## Rebuild the portable update at `170eb55a`

Use the [source kit for the update](README.md#create-the-kit-in-the-project-checkout)
and a fresh output directory for each command. The two original compiler jobs
used the same physical checkout on D. The supervisor prepares that layout
automatically for this revision.

```sh
revision=170eb55a178f121aa570d42730b572cfc4bf9093
base=artifacts/rust/prototype/170eb55
qa=tools/rust-qa/prototype/offline/windows
python3 -B "$qa/guest_media.py" --revision "$revision" \
  --output "$new_directory" --iso "$new_iso" \
  --python "$python_zip" --mingit "$mingit_zip"
python3 -B "$qa/guest_vm.py" --revision "$revision" \
  --windows-iso "$windows_iso" --compiler-iso "$new_iso" \
  --python "$python_zip" --output "$new_run" --ram 3072
python3 -B "$qa/compare_native.py" "$new_run" \
  "$base/windows-x64/immich-folder-watch-windows-x64.zip" \
  "$base/checks/windows-package.json"
```

Check the full DVD SHA-256
`f1832cb31ce51dac34b3d7ea850ef8888069cf486b7adc43b630626d6ad6b026`
and `inputs.json` SHA-256
`8ce4af4a8700f168766d2fa8aa7cfb21bce8d9db971a7ad0078d5119c649714a`.
The original Windows ZIP SHA-256 is
`b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8`.
The [checkout comparison](#compare-the-checkout-directory-used-by-the-original-compiler)
checks the actual NTFS partition and local Cargo package IDs. The two
versions have distinct source kits, installation media and package receipts.

## Result for revision `589014bd`

On December 11 the interactive standard account in a fresh Windows Server
2025 x64 guest compiled the starter, worker and editor from the archived
revision. QEMU provided 3 GiB of RAM and no network adapter. Cargo used
one job. The starter and its compiler receipt matched the portable package
byte for byte. The worker and editor differed, so the build returned code
1 before packaging. The independent host comparison confirmed the three
PE digests. The only differing field in each affected compiler receipt
was the executable hash.

| Program | Original portable SHA-256 | Cold guest SHA-256 |
|---|---|---|
| Starter | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` |
| Worker | `9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa` | `0477744837ce2015ce57ffda002c4fc8194fbb71e0cf5b759b178fbbb54c08b0` |
| Editor | `9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9` | `3f6ff2772c6bb85ff999d2a32fbef811df6ce482b2d51cd3db1ee2e8978a5649` |

For each affected program the hosted reference rebuild reproduced the original
PE, and the same LLD reproduced the guest PE from the guest's own COFF inputs.
In both comparisons the first explicit input, `symbols.o`, matched. The next
input, the Rust executable's `cgu.00.rcgu.o`, differed in its bytes and crate
identifier. The editor identifier changed from `7d9a4428fa7808f6` to
`599b82fe85201792`, and the worker identifier from `465a721bf1248d31` to
`8a0a2e1b3f58e59b`. At matching positions in the linker argument list, 118 of
175 editor input hashes and 124 of 176 worker input hashes agreed. These
measurements place the first observed difference before the final link.
The [checkout comparison](#compare-the-checkout-directory-used-by-the-original-compiler)
below recovered both original crate identifiers.

The guest acknowledged shutdown and QEMU exited with code 0. The private
disk and its key were removed. The closed output volume matched the serial
report. Results are under
`artifacts/rust/prototype/589014b/offline/windows-current/guest-build/native-01`.
The SHA-256 of `native-comparison.json` is
`ac0c7a0312cb007a02cb8d9f35715ad49f5b47c73ef964a0a00e2e578bcb01aa`.
The [COFF comparison](coff-inputs.md) against the original reference indexes
is in `hosted-coff-comparison.json`, SHA-256
`8967ac1a29f7daf98de10dfdb673146af9b03b198893498d72816f431b405523`.

### Compare the checkout directory used by the original compiler

The original and repeated hosted builds of both programs read path dependencies
under `D:\a\immich-folder-watch\immich-folder-watch`. The first offline guest
compiled under `C:\q\n\build\project`. A small offline Linux Cargo experiment
changed only the checkout directory. The compiler identifiers changed for an
external path dependency and its consumer, then returned to their original
values when the first directory was used again.

For the separate Windows comparison, pass `--checkout-from` with the original
`589014bd` compiler media staging directory to `guest_media.py`, then pass
`--hosted-checkout` to `guest_vm.py` and `compare_native.py`. Use new output
paths for each. This guest uses a real D: NTFS partition on the disposable
encrypted disk. It records Cargo's package paths for the worker and editor
before their builds. The exact commands, media hashes and four hosted log
excerpts are in `checkout-path-diagnostic` under the same `guest-build`
directory. Both diagnostic DVD builds matched.

The first diagnostic guest stopped at the partition check before compilation.
The revised seed reserves 8 GiB for partition 4 and a separate partition for
recovery. Check the `IFW-COLD LAYOUT` line and the native volume GUID in
the partition's access paths before accepting drive D. The host checks both
the resulting volume receipt and Cargo's actual paths. The simulated layout
checks and first guest error are in `seed-layout-controls.json` and
`first-layout-failure.json` under `checkout-path-diagnostic`.

The next guest confirmed the 8 GiB NTFS partition on W. Windows had assigned
D to the removable result disk. The provisioning script checks its volume GUID,
FAT layout, label and installation marker before moving it to R. It checks
the same disk again after the move. The standard account verifies the marker
and drive letter after the provisioning reboot. The three known test DVDs
can also move from D to R. The script refuses an unknown device at D and
an occupied R. Run `test_guest_vm.py` on a Linux host with
PowerShell to exercise the mount changes and the failed assignment rollback
with simulated volumes.

On December 11 the third diagnostic guest moved the bound result disk to R
and compiled on the dedicated NTFS partition at D. Cargo resolved all ten
local worker packages and all seven local editor packages under the original
checkout path. The starter and editor matched their original PE files byte
for byte. The worker had the original size of 11,944,960 bytes and SHA-256
`a0253dcb0c4f5729742b2142ce195b1fc3a39ff80f20197cb4f02ccd9a4d5455`.
The hash mismatch stopped packaging with exit code 1. Windows acknowledged
shutdown, QMP recorded `guest-shutdown`, QEMU exited with code 0 and the
supervisor removed the encrypted disk and its key.

All 176 worker linker inputs had the same basename at the same position.
Their hashes matched in 167 positions. The nine differing objects were the
worker executable's own code generation units 00, 01, 02, 04, 08, 09, 10,
12 and 15. Every dependency archive matched. The editor matched 138 of
175 input hashes and reproduced its complete executable.

The worker embeds `rust/apps/immich-folder-watch/src/worker/default-extensions.txt`
through `include_str!` in `editor.rs`. At file offset 9,119,970 the original
worker contains the complete 402-byte list with 65 CRLF endings. The rebuilt
worker contains the 337-byte Git blob with LF endings at the same offset.
Each sequence occurs exactly once in its respective image and is absent
from the other. The source kit checks out with `core.autocrlf=false` and
revision `589014bd` leaves the line endings of that file unspecified. To
isolate the effect, repeat the D drive build with just that file checked out
as CRLF and compare the nine objects, the full PE and the resulting ZIP.

In `checkout-path-diagnostic/native-03`, the SHA-256 of
`native-comparison.json` is
`a950daf103078d5f9cf4e535444822eaf934aecd2107ac0820f6a25c5d96225d`.
The SHA-256 of `hosted-coff-comparison.json` is
`d6c63089c2178849f67964545d87dad9ab6ee9abb30ff4d0135c3f4660b226d7`.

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
