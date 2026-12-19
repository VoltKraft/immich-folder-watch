# Interrupting a private Linux settings publication

This trial runs the normal, optimized `storage_startup` example with an
external debugger on native Linux x64. The application uses production
storage and settings code. SQLite, the active configuration, the rollback
generations and the watched directories belong to fresh synthetic profiles.
The kernel performs the application's actual rename and directory flush
calls. The observer is scoped to the launched child.

Run from the repository root with a source-bound release executable and
its independently recorded SHA-256. The fixture uses the two donor
snapshots and their original YAML under
`artifacts/rust/rw03-startup-oracle-local/continued-worker-lease-01/product-startup/{delete,wal}/backups/ifw-backup-0000000000000066/`.
Choose a new alphanumeric trial name. The owning account needs permission
to trace its own child processes using GDB with Python support.

```sh
python3 tools/rust-qa/storage/publication-faults/run.py "$release_example" "$elf_sha256" "$trial_name"
```

For each journal mode an uninterrupted control publishes the edit. Five
separate processes then receive SIGKILL at the following boundaries.

| Kernel observation | Active YAML after the process exits | Reservation |
| --- | --- | --- |
| After installing the pending directory | Original | Pending |
| Before exchanging the two YAML names | Original | Pending |
| After exchanging the two YAML names | Checked proposal | Pending |
| Before renaming pending to history | Checked proposal | Pending |
| After renaming pending to history | Checked proposal | Archived |

The supervisor verifies the traced executable, both rename directory
descriptors, both basenames, the operation flags, syscall entry or return
and the actual terminating signal. A stopped writer still holds the
profile lock. After its process exits, another process can acquire it.

Two fresh recovery processes per journal also exercise pre-exchange
flush failures. While the kernel is entering the specific directory
`fsync`, GDB substitutes an invalid descriptor for that one call. The
kernel returns `EBADF`. The test checks the nonzero application exit,
the absence of an exchange attempt and preservation of the original
settings, pending proposal, intent and sealed backups. This measures
application error handling. Media failure and power-loss durability
need separate tests.

An uninstrumented recovery process finishes the published decision,
another confirms it, and a fresh editor loads the checked YAML. The
host retains an open original file throughout. It verifies both file
identities, bytes and link counts and compares all four SQLite tables,
including row IDs, with the live database and both corresponding
backups. In WAL mode a committed activity change resides only in the
WAL when the first Rust process starts. The report records the tested
ELF and harness hashes, the filesystem and the kernel and debugger
versions under `artifacts/rust/rw03-linux-publication-faults/`.

## Fedora x64 result

The November 29, 2026 run on Btrfs completed both controls, ten SIGKILL
interruptions and four kernel-rejected recovery flushes. All twelve fresh
editors read the checked settings. The production Rust sources matched
`342d3ff` and the native binary included the updated storage example.
Its SHA-256 was `cb876228bcd89a20c01f419856408315a8da920c0793a5de1b8d9b96320f7ea3`.
The frozen inputs in `artifacts/rust/rw03-publication-oracle/restart/sources.tar`
have SHA-256 `8d0cff78c24cfe0099f8694ec3880fed671e6372a736300ce26c7d9db08ada7c`.
Under `artifacts/rust/rw03-linux-publication-faults/final01/`, the complete
`result.json` has SHA-256 `172b9b018d5224c14c2d2e0cbfd6cec1e9e5a4a252d091e60fabc0fc64a69c3a`.
Separate per-case directories contain the debugger stops, kernel returns,
paired SQLite generations, fresh process results and both YAML identities.
