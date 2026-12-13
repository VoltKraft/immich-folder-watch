# Native storage readback in the Windows x64 guest

The [storage compiler](../../../.github/workflows/rust-windows-x64-storage-build.yaml)
exports the SQLite assessment, the product album and repair examples, the
snapshot reader, profile initializer, account history example, both product
backup examples, the worker donor validator and the .NET 10 readback and
worker test assemblies with their dependencies.
The [guest adapter](storage.py) uses the original
ZIP from Actions and the Windows legacy corpus from the exact compiler
revision. It checks the file and source hashes, target graph, fixture
manifest, lockfile and AMD64 PE images. The private Windows runtime comes
from the original 10.0.12 win-x64 distribution. Its `dotnet.exe` has
SHA-256 `21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6`.

## Fresh Windows installation at fea47882

The [local supervisor](storage_guest.py) uses the [offline build guest](../prototype/offline/windows/guest_vm.py)
to install Desktop Experience on a new encrypted system disk. It shares the
[guest slot](guest_slot.py) and runs one 3072 MiB VM without a NIC or a
backing image. Both [retired disk chains](README.md) stay excluded.
Use Linux with KVM and the same firmware, installation ISO, Python ZIP and
host tools as the [desktop trials](desktop-connection/README.md).

Put the original [compiler ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086170/artifacts/16684765717)
named `rust-storage-windows-x64-fea47882d9e42d8743e26b331e1b099eb1ec18bf.zip`
and its Actions artifact record `storage.json` in `$actions`. Set `$mingit`
to the MinGit 2.56.1.2 x64 ZIP, `$runtime` to the .NET 10.0.12 win-x64
ZIP and `$sdk` to the .NET SDK 10.0.401 win-x64 ZIP. From the project root
select new directories under the candidate's private `artifacts/rust` area.

```sh
qa=tools/rust-qa/windows-local
python3 -B -m unittest discover -s "$qa" -p test_storage_guest.py
python3 -IB "$qa/storage_guest.py" prepare --actions "$actions" \
  --mingit "$mingit" --runtime "$runtime" --sdk "$sdk" --output "$media"
python3 -IB "$qa/storage_guest.py" run --actions "$actions" --media "$media" \
  --windows-iso "$windows_iso" --python "$python_zip" --output "$results"
```

`prepare` packs only the two Git trees and commits, checks the restored
Windows source bytes against the original compiler record and verifies
the extracted DVD. The two preparations under `local-1213/checks/` in
`storage-prep-01/media` and `storage-prep-02/media` produced byte-identical
477,857,792-byte DVDs and manifests. All six host tests passed.
`storage-prep-01/comparison.json` records which 20 of the 161 PE files
changed since `659dcc94`. Run the new binaries in a fresh guest to verify
their storage behavior.

| Input | SHA-256 |
| --- | --- |
| Original compiler ZIP | `c9b46305f0398b61851ce271e228570197f02a11ed676b8601aa3ccf5ff8e850` |
| `storage.iso` | `1a27cc47159b80082ab4dace82c44380040e01ead0700dfd81beadfa79ce9020` |
| `inputs.json` | `7219e9595261cbe3bd0444c39663cea00a3e6e98c5259584cd9d0b2827ad48e8` |

Only `run` starts the VM. After sign-in cleanup the [standard-user task](storage_guest.ps1)
runs the [DVD launcher](storage_guest_run.py) as `IFW-QA25\ifw-ui`.
The launcher supplies the pinned Python runtime's `vcruntime140.dll` in
the private .NET directory for the MSVC programs. It invokes the original
adapter below. Keep `returned/storage.zip` with the logs, COM1 report,
QEMU shutdown event and `encrypted-disk.json`. The host checks both
receipts, every recorded file, the original WAL and journal families,
the four product snapshots and the .NET readback. A completed run writes
`verified.json` after shutdown and disk and key disposal. If the task
fails, inspect `returned/stderr.log` and `serial.log` and start a fresh run.

## Fresh Windows installation at 659dcc94

To reproduce the earlier comparison, use the [original host recipe at
`79b81cc3`](https://github.com/VoltKraft/immich-folder-watch/blob/79b81cc357eaf7b8f952a1cf05a1045775029d1c/tools/rust-qa/windows-local/storage.md#fresh-windows-installation-at-659dcc94)
with its matching supervisor and the [original compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49117965736/artifacts/16677538825).
The compiler revision was `659dcc94dbef2d72ad33e375680aad1db17186ba`.

| Input | SHA-256 |
| --- | --- |
| Original compiler ZIP | `c26ffe6c9fbe1c33faace90b3f0b6cde335699c014fd32ddfd343ec7a55be498` |
| `storage.iso` | `55d7c12222c03161e554a7f3286f7651ef3333a73dcd43cb010c0050fa0fdd07` |
| `inputs.json` | `d6f32234b2f5a85bdada321f658213e1e54353896c387ff0f6084fa34ec755f6` |

## Run the adapter inside the guest

Run the command in an ordinary user session of the local 3072 MiB guest
with a fresh checkout. The worker oracle compares its shipping sources
with Git commit `19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc`. Include that
commit and its trees in the offline checkout. Select a new output directory
beneath the checkout's `artifacts/rust` directory. Supply the original
Microsoft .NET SDK 10.0.401 win-x64 ZIP for VSTest. The adapter checks its
SHA-512 before extracting it into the guest's temporary directory.
[Microsoft's SDK archive](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-win-x64.zip)
and [release checksums](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json).

To replay an earlier archive, check out its own compiler revision and use the
guest command documented there. Archives through `b87dcf5` used the
`--dotnet` argument alone and contained the readback suite for that revision.

```powershell
python -B tools/rust-qa/windows-local/storage.py D:\compiler.zip $digest `
    .\artifacts\rust\local-storage --dotnet C:\QA\dotnet\dotnet.exe `
    --worker-sdk D:\sdk.zip
```

The guest runs the Rust binary on two synthetic native databases and uses
the existing C# store to read both Rust outputs and their backups. It
retains the programs' independent logs, their JSON output, the physical
databases and the SHA-256 of every output. The [storage assessment](../../../docs/rust/rw02-storage-inputs.md)
describes the quiescent WAL and finalized rollback-journal cases.

For paired recovery, the guest asks the shipping configuration loader and
validator to approve the original raw bytes. It exercises a same-length
save before initialization in both journal modes. A stale approval must
preserve the database, any sidecars and every prior recovery generation.
The preserved original verdicts and file hashes are in `product-recovery/`.
[Native comparison](../storage/README.md#restoring-the-configuration-and-database-together).

For existing profiles, the guest runs `initialize_profile.exe` and the shipping
C# store against separate copies of the same historical database. The 32 cases
cover both path case modes and reopening the initialized profile. Keep the
original databases and their readbacks from `product-initialization/` together
with the `productInitialization` entry in `guest.json`.

For recovery sets, the guest uses the same archived `initialize_profile.exe`
to capture the original configuration bytes and SQLite state and to verify
the resulting set. The shipping C# assembly reopens the recovered database.
Keep the raw configuration, databases, corruption trials and readback under
`product-recovery/` together with `productRecovery` in `guest.json`.

For application startup, the original `storage_startup.exe` takes the
initialized connection into its worker. Compare both private journal profiles
and their second starts with the shipping store. Keep the ordinary and
competing process results, configuration digests, generation manifests and
raw SQLite rows in `product-startup/` with `productStartup` in `guest.json`.
[Startup and restart fixture](../storage/README.md#starting-and-restarting-application-storage).

For account synchronization times, the guest runs `account_history.exe`
first on one copy of each Windows fixture and the shipping C# store first on
another. Both read the final timestamps. Two contention trials check the result
when Rust and C# write different completion times for the same account. Retain
both engines' busy results under the held write lock and the values after retry.
Keep the binaries, databases and native observations under `product-clock/`
with the `productClock` summary in `guest.json`.

For ordinary mapping writes the guest checks `mapping_operations.exe`
against its Cargo compiler record, then exchanges writes with the shipping
store on sensitive and insensitive profiles. Keep the `productMappings`
summary in `guest.json` and the closed phase databases and C# readbacks
under `product-mappings/`. [Mapping exchange](../storage/README.md#exchanging-ordinary-mapped-entries)

The same guest restarts the shipping C# worker after a download, upload,
deletion and interrupted timestamp repair. Each restart consumes the backup
returned by the product `worker_snapshot.exe`. The guest replays all four
exchanges with both original Rust executables. The `worker-restarts/`
directory retains each request, original donor databases, completed product
snapshot, returned database, test log, TRX and readback. The `workerActivity`
record in `guest.json` identifies the SDK, VSTest, test assembly, validator
and product executable used for those observations.

The same guest run checks product album writes against the shipping store
in both path case modes. Compare the archived executable hashes with
`writerSha256` and `readerSha256` in `guest.json` under `productAlbums`.
The original Rust database, C# working copy, returned backup and Rust
row stream for each mode are under `product-albums/`.
[Product album operations](../storage/README.md#product-album-operations).

The same compiler archive supplies the repair writer for both path case modes.
The guest keeps the transaction inputs, ten detached databases and the shipping
store's observations under `product-repairs/`. Match the writer hash to
`productRepairs.writerSha256` in `guest.json`. The guest also runs the 29
operations through the Rust storage worker. Its closed SQLite generations,
native casing table and failed-write receipts are under
`product-worker-repairs/`. The summary is `productWorkerRepairs` in `guest.json`.
[Repair transaction readback](../storage/README.md#product-timestamp-repair-transactions).

The guest runs `wal_snapshot.exe` with the original shipping C# assembly on both
native path case modes. The `product-backup/` directory retains the main file
and WAL from both generations, the Rust backups and the C# readback receipt.
[Product WAL backup comparison](../storage/README.md#product-wal-backups).

On Server 2025 x64 build 26100, the local guest ran compiler revision
`d13da92d47483ecc168a35b19ddd5297acd888eb`. The native C# store passed
40 assertions using .NET 10.0.12 and SQLite 3.53.4. The WAL cases read
committed versions and row values 99, 99 and 1. Rust refused version 99
with a finalized PERSIST journal. The host compared both original files
with the guest's two sets of hashes. The main file had SHA-256
`951fe0926fa9a859e404170d6732b03f76518caf42c78ccee30801c2c639e511`,
and its journal had SHA-256
`22e25855b1bc1c212fda148aec1c13583ba4cf0b0350941163d1be70caaae3bc`.
The original 25,292-byte guest ZIP has SHA-256
`991369c1bc8130742f582d8cc693c14d1f8a744d3a26139958a9818d37adbf50`.
[Compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46131445215/artifacts/15258206307).

The local originals are under
`artifacts/rust/local-windows-server-2025-x64/20261128/storage-d13da92`.
`disc/compiler.zip` has the original Actions SHA-256
`f4ab5e9a89940c517973523ce03f146181bf2a3933132867bf7513a8db1e88b1`.
`share/original-guest.zip` is the original RDP transfer and `readback.json`
records the host's readback. After ACPI shutdown `shutdown.json` confirmed
the base and firmware metadata, closed QEMU and loopback port and disposal
of both private overlays.

## Read-only database and writable WAL control

A second fresh 3072 MiB Server 2025 x64 guest ran revision
`9d4d550ebd6d557e2360c258bdc5846786661a6e`. The ordinary Windows user
could not open the supported, read-only original for writing. SQLite
returned a read-only connection, which Rust refused before admitting a
writer. Its `ReadOnlyExisting.Observed` was true. The database's SHA-256
was `c9025554da20937e46278887e6f3d719d5f8f879c6df2b482a0ed35b33d565bf`
before the trial, after refusal and in the independently opened guest
archive.

The writable version-1 control recovered the committed WAL value 1,
updated the row in a transaction and rolled that update back.
`WriteRolledBack` was true. The C# store and the detached host reader both
read value 1. Both future-version WALs returned 99 in the C# readback.
The main files and sidecars of both refused cases matched their recorded
hashes. Rust also refused the version-99 PERSIST case. The original database
and rollback journal retained SHA-256
`951fe0926fa9a859e404170d6732b03f76518caf42c78ccee30801c2c639e511` and
`a91967b9e11dfaf5280fb144d937c23c01fb030a7164615dec7f05d489c1c08e`
respectively. Windows C# again passed all 40 assertions using SQLite
3.53.4 in .NET 10.0.12.

The [compiler ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46131824334/artifacts/15257647480)
has Actions SHA-256
`f086a355fcb6a7b7fa462f20a88ed3fd8d828c9819c2378eb6f7971346891a94`.
The 25,791-byte original result has SHA-256
`da5546036eac590a6dc307aa6310683886154e3a29ca9f85b542f452a051bfb4`.
The project SSD retains both under
`artifacts/rust/local-windows-server-2025-x64/20261128/storage-9d4d550`.
`readback.json` records the detached SQLite results and original file
digests. `shutdown.json` records the guest's ACPI shutdown and disposal.
