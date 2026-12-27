# Windows settings publication after abrupt guest loss

This developer test cuts power to a disposable Windows Server 2025 x64 guest after its native storage application acknowledges settings generation 402. On the next boot it checks the active YAML, the original rollback file, the NTFS receipt, both sealed backup generations and the live SQLite rows. DELETE and WAL each use their own OS and UEFI overlays. The Linux host and its storage stay powered throughout.

## Prepare the four test DVDs

Start with a completed, independently checked local [Windows x64 storage campaign](../storage.md).
Its directory must contain the original Actions compiler ZIP and metadata
(`original-storage.zip`, `storage-actions-metadata.json`), the guest ZIP and
verified publication result (`original-guest.zip`, `publication-verified.json`),
the authenticated .NET runtime (`disc/dotnet.zip`, `runtime-source.json`) and
the host's backing-image inventory (`base-before.json`). Keep those originals
together. Each selection retains its shipping C# readers, runtime, SQLite
donors and approved YAML. For a new Rust revision replace both Rust examples
using the local cross-build below.

From the repository root on the native x64 KVM host, set `campaign` to that directory and `media` to a fresh private output path. The preparer requires Python 3.11 or newer, Git and xorriso. It checks the native compiler and guest digests, extracts the actual Windows paths from both approved configurations and builds one publication and one recovery DVD for each journal. The four DVDs and their hashes stay in the output directory.

```sh
umask 077
fixture=tools/rust-qa/windows-local/publication-powercut
python3 -B -m unittest discover -s "$fixture" -p 'test_*.py'
```

### Build a private publication pair with LLVM-MinGW

Use the full product commit as `candidate_commit`. Keep that commit available
in the observer repository for verification. Set `project` to a clean,
separate Linux x64 checkout of the product with the pinned Rust host,
reviewed workspace vendor and realtime sources in `artifacts/rust`.
Use the same offline `llvm.tar.xz` and `x86_64.tar.xz` inputs as the
[Windows package](../../../../docs/rust/windows-gnullvm.md). Use fresh
private paths for the work directory, pair ZIP and media. Avoid spaces and
commas in the project and work paths. The two examples build sequentially
with two Cargo jobs. Nothing runs on Windows at this stage.

```sh
python3 -IB "$fixture/llvm_pair.py" build "$candidate_commit" "$project" \
    "$llvm_inputs" "$work" "$pair_zip"
```

Retain the printed SHA-256 independently as `pair_sha256`. Keep the original
ZIP with its two Cargo streams, source review and compiler receipt. The
reader checks the exact product sources and fixture, host compiler, target
libraries, linker, example paths and both AMD64 UCRT images.

```sh
python3 -IB "$fixture/llvm_pair.py" verify "$candidate_commit" "$pair_zip" "$pair_sha256"
python3 -IB "$fixture/prepare.py" "$campaign" "$media" \
    --revision "$candidate_commit" --llvm-archive "$pair_zip" --sha256 "$pair_sha256"
```

The manifest on the DVD identifies `storage_startup.exe` and
`initialize_profile.exe` as `x86_64-pc-windows-gnullvm`. Both boots check its
digest and program hashes. The supervisor compares the reported target,
manifest and archive to the media contract. A successful build or media
check leaves both native journal trials open.

### Replay historical MSVC inputs

To replay the original campaign with its own Rust examples, omit all
candidate arguments.

```sh
python3 -B "$fixture/prepare.py" "$campaign" "$media"
```

To replay a separate historical MSVC implementation against the same independently measured
shipping control, keep the original campaign as the first argument. Put the new
`original-storage.zip` and its GitHub `storage-actions-metadata.json` in a separate
directory. Select the full candidate commit explicitly. The preparer verifies
the repository, branch, run, archive digest, AMD64 target, both Rust executable
hashes and the Windows fixture at that commit. The read-only media retain the
original C# oracle, runtime, approved YAML and SQLite databases. The media
contract records both revisions and Actions artifact IDs.

```sh
python3 -B "$fixture/prepare.py" "$campaign" "$media" \
    --candidate "$compiler_directory" --revision "$candidate_commit"
```

## Run each journal on the local guest

Use the prepared offline `IFW-QA25` test image with the synthetic `ifw-test` standard account and its existing QA Python runtime. Set `os_base` and `uefi` to the exact OS backing chain head and firmware variables from `base-before.json`. Set `run_id` to a fresh short directory suffix. The host needs KVM, QEMU, the installed OVMF 4 MiB qcow2 firmware, space for two writable overlays and a filesystem that supports reflinks. The supervisor holds the shared guest slot across both boots, checks the 3072 MiB RAM ceiling and runs with the guest network disconnected. [Shared guest slot](../guest_slot.py)

```sh
guest_root="$HOME/.local/share/ifw-qa/server2025-x64"
python3 -B "$fixture/supervisor.py" "$media" "$guest_root/ntfs-cut-$run_id-delete" delete \
    --base "$os_base" --uefi "$uefi"
python3 -B "$fixture/supervisor.py" "$media" "$guest_root/ntfs-cut-$run_id-wal" wal \
    --base "$os_base" --uefi "$uefi"
```

At each boot, sign in on the local graphical console as the standard user. Open the `IFWNTFSCUT` DVD and run `run.cmd`. Each DVD fixes its journal and phase. The recovery DVD opens the existing profile. For a lab with its own headless console controls, pass `--display none`. With `--initial-firmware-on-recovery`, the supervisor selects a fresh copy of the original test variables for boot two and records both firmware digests. Both choices keep the same OS overlay.

When temporary pathnames in the old disk headers have expired, use
`--relocated-original-chain` with the original OS disk files in top-to-base
order. Supply `--base` with the relocated chain head, `--uefi` with the
selected QA firmware variables and `--uefi-sha256` with their independently
selected digest. The supervisor checks the original disk identities against
the donor campaign and compares the full virtual OS disks using
`qemu-img compare`. It records file metadata and SHA-256 for both OS chains,
the firmware and its variables before guest startup and after shutdown.

## Read the evidence

The first guest flushes the original YAML and the donor SQLite file through separate writable handles before it opens the database. It commits a change to `download.bin` and checks the complete logical state. In WAL mode the connection remains open and the edit changes only the WAL. The application publishes using the independently measured approval. The observer reads both live names through held Windows handles and compares their exact bytes to the DVD, their link counts to one, and their NTFS IDs to the 372-byte intent. It also re-reads the original file through the handle retained since startup.

Before issuing SIGKILL, the host verifies the complete application acknowledgement and writes and synchronizes `ack-before-cut.json`. This record binds both observed files and the six member hashes for sealed generations 2 and 402. The supervisor signals the QEMU child it created and retains an untouched reflink of the stopped OS overlay as `after-cut.qcow2` before recovery. `cut.json` records the interval from the host observing the acknowledgement to the signal, along with OS disk I/O and flush counts.

The second guest reports the surviving names before invoking the application. The host saves `recovery-inventory.json` and compares it to the independent pre-cut record. The guest checks rejection of an incorrect approval, confirms the genuine receipt in a fresh process, reopens the Rust editor, verifies both backups and checks the shipping readers on active and restored configuration. The host writes `result.json` only after all comparisons, a clean second shutdown and verification of the original backing and firmware files. The auxiliary diagnostic directory `before-publication` from the application example plays no part in this comparison.

For independent readback of the frozen, unmounted OS overlay, supply the matching media and a fresh evidence directory. [Offline NTFS reader](offline_ntfs.py)

```sh
python3 -B "$fixture/offline_ntfs.py" "$guest_root/ntfs-cut-$run_id-wal/after-cut.qcow2" "$media" "$new_evidence"
```

## Earlier negative evidence

At `a2a725f` both real cut trials acknowledged generation 402 and lost the rollback name on recovery. The DELETE boot initially stalled in firmware before reading the disk. A boot with the original test variables on the same OS overlay and a subsequent independent NTFS read found the original configuration under the active name. The WAL trial preserved its pre-boot crash image and used a fresh copy of the original firmware variables. After restart, the surviving active file had its original ID and 604 zero bytes. The sealed backups retained all six original hashes in both journal modes. The WAL guest also showed zero-filled files in the application's auxiliary diagnostic copy.

Those earlier DVDs, serial streams and receipts describe the original trials. Use their matching media with the offline reader and the retained image for that specific observation. The additional pre-cut live-file measurements require newly prepared DVDs and a new native run. [Original Windows findings and evidence hashes](../../../../docs/rust/acceptance.md#abrupt-guest-loss-after-an-acknowledged-windows-save)
