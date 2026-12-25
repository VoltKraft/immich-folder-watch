# Native synthetic storage assessment

This is a development-only Cargo workspace for RW-02. It is separate from
`rust/Cargo.toml`; its dependencies are not application dependencies. It reads
the reviewed synthetic RW-01 corpus and creates fresh databases below
`artifacts/rust`. The C# tool calls existing Core readers after Rust writes and
backs up those databases. It never opens an installed application profile.

Keep assessment outputs private. The source index covers the project
license in `first-party-sources/LICENSE`. The x64 compiler kit checks it
again before copying it to `compiler/LICENSE`. The Linux and Windows
installed backup archives keep `source/LICENSE` and
`first-party-sources/LICENSE` respectively. The separate Windows observer
ZIP keeps `LICENSE` at its root. Compare [older copies](../../../docs/rust/delayed-assessments.md#run-735-after-completion)
against their original observer and source revisions.

For an isolated Linux check from the repository root use the system
Python 3.13 with Gio and GLib bindings and a session D-Bus daemon.
Use a private temporary directory and synthetic test profiles only.

```bash
set -euo pipefail
umask 077
export TMPDIR=$(mktemp -d)
export HOME="$TMPDIR"
/usr/bin/python3 -IB -m unittest discover -s tools/rust-qa/storage -p 'test_*.py'
/usr/bin/python3 -IB -m unittest discover -s tools/rust-qa/windows-msi-interop/upload -p 'test_*.py'
/usr/bin/python3 -IB -m unittest discover -s tools/RustCompatibilityOracle/installed/interop -p test_assess.py
```

At `746f8e66` expect 26, 28 and 31 tests respectively. These checks
include deliberate failures of synthetic worker operations. Verify the
final suite results. They do not exercise the actual installed app.

Use Python 3.11 or newer, the repository's pinned native Rust compiler and .NET
SDK, and a native C compiler (MSVC on Windows). From the repository root:

```text
python3 tools/rust-qa/storage/run.py x86_64-unknown-linux-gnu --output artifacts/rust/storage-native/linux-x64
```

Replace the target with one of `aarch64-unknown-linux-gnu`,
`x86_64-pc-windows-msvc` or `aarch64-pc-windows-msvc` on its actual native host.
`--output` must not exist; omit it to use a fresh timestamped directory. Optional
`--cargo-home` and `--dotnet` select repository-local installations.
`--offline` requires cached dependencies and disables NuGet advisory retrieval
for that run. It is not evidence of a current advisory scan.

The runner verifies the exact lockfile, 31 original crate archives, all unpacked
source bytes, 62 supplied notice files, four native SQLite inputs, native feature
graph and native corpus hashes before compilation. It pins bundled SQLite and
disables native extension loading, then checks actual runtime compile options and
the SQLite source ID. Both the native storage and fault probes require
DBPAGE and default defensive mode for the imported checkpoint reader. MSVC must honor the same `-U`/`-D` options; a missing option
fails the runtime gate. Native compiler commands are retained in build logs.
All build-flag overrides removed from the subprocess environment are recorded by
name, without dumping the parent environment.

Select `--stored-keys` to write two more synthetic C# backups and exercise
read-only identity lookup with the two independently qualified casing tables.
The driver checks all four logical tables against C# output and keeps
derived controls in their own directory. The completed report is
`stored-keys/result.json`. The two-generation Fedora experiment also covers
cross-library reads with the same C# runtime.
[Stored SQLite identity results](../../../docs/rust/rw02-legacy.md#stored-sqlite-identities-across-two-casing-profiles).

On fresh copies of those two backups, Rust attempts a key on which the
qualified tables agree. The native C# store reads and updates the new row
twice. In insensitive mode the test also refuses a key on which the tables
disagree and checks the original database hash. The top-level `result.json`
records the row and counts under `storedKeys.newEntries`. Each standalone
database is available under `native-insert-*`.

### Initialization of existing databases

Run `--product-initialization` from the storage driver to compare the Rust
initializer with the shipping C# store on the current native platform.

```sh
python3 -B tools/rust-qa/storage/run.py x86_64-unknown-linux-gnu --product-initialization \
  --output artifacts/rust/storage-native/initialize-linux-x64
```

Each of 32 private profiles starts with a known v0/v1 layout from the C#
corpus. Rust holds a write reservation while a second SQLite connection
saves the original layout. The test then compares every table, column,
row ID and schema definition with a separately initialized C# copy. A
second run changes one mapping's timestamp before reopening both copies.
The shipping account history must keep its original value. The C# store
also opens separate copies of the two Rust results.

For each case, `product-initialization/` retains the input database, both
original Rust backups, the first and final initialized states and the
shipping readbacks. Each stage records the executable and assembly hashes.
The [local Windows x64 guest](../windows-local/storage.md) uses the
original compiler archive. The [Rust integration tests](../../../rust/crates/ifw-persistence/tests/initialize_existing.rs)
also exercise a competing writer, a blocked commit and retry behavior.

### Restoring the configuration and database together

`--product-initialization` also runs the paired recovery comparison. Two
synthetic profiles each pass through two generations. The original configuration
contains a BOM, comments and an unknown setting. The second save changes the
encoding to UTF-16LE. In two of the four generations the newest committed
mapping exists only in the WAL when Rust takes the snapshot.

The test calls the shipping configuration loader, runtime normalizer and
validator on the original synthetic bytes. It passes the SHA-256 from a
successful verdict to `initialize_profile`. Before each successful start it
also tries the same approval after a same-length save. One save changes a
comment and another changes the selected language. The shipping validator
accepts both versions. Rust must refuse the stale approval before opening
SQLite or reserving a backup. The observer compares hashes of the database,
its sidecars and all prior backups across that refusal. Two additional
inputs per profile exercise a nonpositive retry count and a nonnumeric one.
Their failed verdicts stay in the test output.

The same native Rust executable also reads these twelve configuration inputs
through the product YAML decoder. For each readable document the observer
checks the original byte digest, BOM-derived encoding and ordered scheduling
errors. The nonnumeric retry count must fail typed decoding. The test
explicitly selects the Unicode 15.1 profile for these casing-independent
values. The full shipping validator still supplies the approval digest.

For each of the four sealed originals the Rust editing model also prepares
a changed retry count. The observer writes the returned UTF-8 bytes into a
new private file. Both the shipping editing loader and runtime normalizer
must read the new value. The observer rechecks the original file's digest.

The four trials also change the retry count in a separate draft and resolve
its two source paths and log directory against an explicit private profile.
The Rust reader holds that profile's original single-link configuration
through serialization and rechecks its identity and hash before returning.
The C# loader records the relative editing spellings and the absolute native
runtime paths. Rust prepares UTF-8 YAML from its runtime view and the observer
writes it into a second private directory. The C# loader reopens it there,
compares every setting with the first normalized C# model, and checks that
both original copies kept their SHA-256 digests. A separate file checks an
empty path, an absolute path, dot segments and a trailing separator. On
Windows it also compares drive-relative, root-relative and verbatim paths.
The test creates one long directory name in the synthetic profile and asks
Windows for its short spelling. When the volume supplies a distinct alias,
the C# and Rust readers compare that alias and a missing descendant against
the long name. The result records whether the volume supplied an alias.

The same run compares the Rust runtime model's watch-source diagnostics with
the full shipping validator on six private profiles. It creates a real directory
and a regular file beside each configuration. The cases include a missing
folder, a blank path, a null list entry, inherited extensions and an explicit
override. Both readers record the original digest and the ordered messages.
The test fixture supplies native directory existence to the Rust validator.
Opening source files during synchronization requires a separate directory grant.

The same recovery run checks the full local Save and Apply validator with
`--check-local-settings` on both readers. Each case compares the original
configuration digest, ordered error messages and the state of the synthetic
source directory and file. Cases cover HTTP opt-in, credentials, the example
key, query and fragment delimiters, an escaped API path and errors across
multiple sections in one draft. This comparison requires no Immich service.

The Rust initializer seals the exact configuration bytes and the standalone
SQLite snapshot. The product verifier reopens the generation with its expected
profile identity and sequence. The Rust restore operation writes both files
into a fresh private directory. The shipping C# configuration loader and state
store open this returned directory and read the language, watch sources,
transfer mapping and account history. The observer compares the initialized
database with its independently retained counterpart.

`product-recovery/` retains the programs, original and restored files, raw WAL
inputs, native receipts and shipping reads. For each profile, both verification
and restore must reject seven damaged, incomplete or mismatched copies. Each
rejected restore leaves its output root empty. See the [native integration
tests](../../../rust/crates/ifw-persistence/tests/recovery_set.rs) for write
contention, occupied destinations and source aliases.

### Starting and restarting application storage

`--product-initialization` also builds the application's
[`storage_startup` example](../../../rust/apps/immich-folder-watch/examples/storage_startup.rs).
The shipping validator approves the synthetic YAML before the first start.
The example starts the public storage session on an existing profile, observes
the cleared and restored synchronization status, records a transfer through
its worker, and drains the queue with the last write still outstanding. During the clock callback and again in a
separate process after startup, a competing session must encounter the
writer lock before reserving a backup. A second process reopens the profile and
observes that completion. The x64 storage compiler stages the same example
for the [local Windows VM](../windows-local/storage.md).

After the post-activity backup, the editor stages its checked proposal beside
that backup. A separate process compares the live YAML, database and sidecars
before and after staging. The test then starts fresh Rust verifiers with the
externally supplied profile ID and sequence. It checks both original file
names, an extra link, a wrong profile and byte-identical replacements. The
shipping configuration reader opens a copy of the actual proposal. The
`settingsStages` entries in `product-startup/result.json` bind these
observations to the original manifests, file identities and C# readbacks.

Each start also creates an independent post-drain backup and settings
stage for the discard check. On the first start the drained writer discards
its proposal while a reader holds the original file. On the second start a
fresh editor first observes the prepared proposal and a later process
explicitly discards it. Both readers must reach EOF on the original handle.
Another editor verifies each completed discard under the existing profile
lock. The `settingsDiscards` rows retain the recovery files, proposed
content hash, file identity, manifest and fresh-process receipts.

The `continuedAfterDiscard` cases use independent generations 301 and 302.
From the same drained ownership the application rejects continuation while
the proposal is prepared. After explicit discard a new queue preserves the
original account state and album token. Check that the old handle remains
closed and that the original startup clock ran once. The C# control and
the SQLite comparison read back the post-activity data for both journals.

On Linux and Windows, each journal gets a separate marked profile for publication.
The harness runs `storage_startup --publish-and-restart AREA JOURNAL 2 PROFILE_ID ORIGINAL_SHA256 ACCOUNT`.
Generation 402 seals the original YAML and database. The restarted worker
seals generation 502 with the published YAML and restores the edited account's
distinct clock. A second process attempts to take the writer during the first
restart callback. The old queue and its album token are checked after restart.

The fresh Rust editor uses `--reopen-published AREA PUBLISHED_SHA256`.
It compares the derived account with the fixed synthetic reference in memory
and reports the approved YAML digest and a boolean match. The C#
oracle runs `--read-config-paths AREA/profile` on the active file and
`--read-recovery-profile AREA/shipping-rollback MODE` on the sealed pair's
copy. Use `sensitive` on Linux and `insensitive` on Windows.
In `product-startup/result.json`, each journal's `publication` records
the old and active file IDs and digests, both recovery generations, the restart
callbacks and the three reader receipts. The comparison includes the schema
and every physical row ID and value in all four SQLite tables.

The checked publication trial acquires the writer before it opens the editor.
`StorageSession::start_with_writer` consumes that lease. The host retains
the four `contender-*.json` reports from real competing processes at
acquisition, after drain, after publication and during worker restart.
A fresh process then acquires the writer to confirm the same generation.
The `competingProcesses` record in each publication case identifies the
processes observed at each boundary.

On Windows the held original reader allows delete sharing. In a separate
`interruptedPublication` profile, a reader denies it on the active YAML
until the first process exits. A second process replaces the YAML while a
reader holds the guard, preventing its final rename. A fresh process then
checks the same two files, their IDs and approved digest and confirms the
completed replacement twice. Compare the sealed database with the independent
SQLite backup, including the row committed only in the WAL.
[NTFS approval record and recovery states](../../../docs/rust/acceptance.md#applying-checked-settings-on-a-private-windows-profile).

Each native run exercises a rollback journal and a live WAL with committed
data absent from the main database. A separate copy follows the shipping
worker's startup sequence through the C# store. The observer compares
the catalog and all four tables including physical row IDs after each
start. It checks account-specific album revocation, preservation of the other
account's history and album, global tombstone expiry at a 100 ns boundary,
and both pre-start and post-activity recovery generations. `product-startup/` retains
the native programs, original inputs, readbacks and per-start receipts.
On the first start the worker binds a configured directory, tries to remove
it with a different ID and moves the original binding. The C# store opens
the moved binding on a copy of the drained worker's snapshot. The second backup retains it, while the second
startup revokes it. The separate C# control runs the same operations and
both stores preserve the other account's album and its row ID.

On each drain an attempt to reuse the startup sequence collides, and a
separate process still observes the writer lock. Substituting a different
YAML file with identical bytes vetoes capture. Restoring its original entry
allows a new generation on the same drained connection. On the second start
the last queued operation uses a blank account and the worker reports one
failed write. The readback includes the committed state of all four tables.

The final capture goes through a prepared settings edit. After draining,
the fixture tries the editor from a second profile containing the same YAML
and an editor opened on a same-directory replacement with the same bytes.
Both attempts are refused before reserving the generation. The editor of
the original profile checks its own draft and takes the backup on the same
sequence. The native receipt records the refused foreign editor and the number of failed writes.

The fixture also occupies `settings-transactions` in the actual profile while
the approved YAML is still present. An attempted start must stop before its
first callback. A second attempt creates the marker in the first status
callback and must stop before opening SQLite or sampling the expiry clock.
Compare the original files, journal sidecars, writer lock and backup
directory across both refusals. After a successful start and drain,
the fixture creates another reservation. Both the editor and the direct
worker backup must refuse it. The fixture owner moves its marker aside and
the original editor can then use the same backup sequence.

### Recording successful transfers

Use `--product-clock` on a native Linux or Windows ARM64 host, or run the
[local x64 guest harness](../windows-local/storage.md). The compiler builds
`ifw-persistence`'s `account_history` example and the shipping C# store.
On each of the two native legacy fixtures, Rust writes completions that C#
reads and advances. A second profile reverses the languages. Both processes
then reopen each completed profile and read the same account timestamps.
The observer checks every row and its SQLite row ID after each phase.
The Rust executable uses the product database worker and checks its count of
failed writes after draining the queue and joining the thread.

Two further trials hold a SQLite write reservation until both native stores
have returned a busy error for the same account. The harness releases the
reservation and retries both writes. Both operations must succeed and the
account must retain the later time. The Rust process submits the later time
on one fixture and the C# process submits it on the other. `product-clock/` retains the marked test
profiles, requests, responses, physical snapshots and original executables.

The race keeps the native writers' original database and any sidecars in
`race-original/`. When their committed clock remains in the WAL after both
processes exit, the fixture verifies the WAL checksums and its index against
an independent reconstruction. Fresh shipping and Rust processes each read
the clock from their own copy. A third copy must checkpoint and reopen with
the complete expected schema, ROWIDs and contents of all four tables.
`race-recovery/` retains those copies and observations. The original
generation stays available and `state.db` still contains the final standalone
database consumed by the archive reader.

### Exchanging ordinary mapped entries

Pass `--product-mappings` to the native storage runner. On Windows x64 the
compiler stages `mapping_operations.exe` for the local guest. The Rust
storage worker and the shipping .NET 10.0.12 store take turns writing two
copies of each signed sensitive and insensitive fixture. A fresh shipping
process reads back all submitted fields after each phase.

The trial replaces the mapping of a file with a pending timestamp repair,
adds separate mappings with a shared asset ID and exercises both account
scopes. The second write clears a tombstone and updates a previously
inserted mapping using the path spelling for that case mode. The SQL
comparison reopens each closed database and checks every rowid, normalized
path and key, nullable or empty asset ID, 64-bit file size and UTC tick.
It also compares the complete schema, journal, album and account history
with the original fixture. The two phase databases, requests, readbacks and
native program hashes are in `product-mappings/`.

Each writer order continues on a fresh copy of its second database. The
Rust worker and shipping store take turns deleting the repaired active mapping
and a tombstone, then repeating each deletion. One row disappears on the
first call. The second call reports that the row is absent. A fresh shipping
process reads each resulting database. The fixture checks the entire schema
and all four tables, including the orphaned repair and same-name rows in a
different account and source. Under each writer order, `deletions/` holds
the seed, four closed generations, requests and separate reopen results.

### Reading a source and individual files

The same two native programs run twelve pending timestamp repair queries per
profile. They compare the full ordered records with the shipping
`GetTimestampRepairsAsync` result, including records without a file mapping.
The fixture retains the queries and responses in `product-source-reads/`.
The per-profile `repairQueries` count is included in `queries`.

The fixture includes a source label and filename whose uppercase spellings
depend on the historical writer. Check the pair under the same table. An
unexplained source key prevents an absence result for that account, and an
unexplained file key prevents one for that source.

Run `--product-mappings` to compare the Rust worker's source lists and
point reads with `GetSourceEntriesAsync` and `GetAsync` from the shipping
.NET store. Each native job creates a UTF-8, UTF-16LE and UTF-16BE database
in each of the native, explicit sensitive and explicit insensitive path
modes. The original .NET process supplies its invariant-uppercase table
digest. The Rust worker selects the matching qualified table. Both readers
check the eleven shipping fields and SQLite byte order against the marked
fixture. The Rust checks also compare the signed ROWID and both stored keys. The cases cover distinct accounts at the same path, null and empty
assets, 64-bit sizes, past and future tombstones, malformed selected clocks
and a valid neighbor on the same connection.

The shipping queries also establish the reference outcome when a Rust
read budget is too small or the original casing cannot be established.
The Rust receipt must contain the corresponding error and a later ordinary
read must succeed. The runner checks the Rust database byte for byte and
reopens the shipping copy to compare its complete catalog, rows and ROWIDs.
`product-source-reads/` retains the inputs, programs and separate
ordinal outcomes. The Windows x64 compiler stages `source_reads.exe`;
the local guest returns `productSourceReads` in its receipt.

With `--product-initialization`, each application startup separately queries
the first source from the approved YAML using both operations. Its configured
path has surrounding whitespace and a relative parent component. The fixture
puts the same relative file under a second account with a different size.
Both shipping readers and the running Rust session check the selected row
after startup expiration in the rollback and WAL profiles.

### Restore after a synthetic download

`--worker-activity` adds the shipping worker to the same native SQLite
assessment. Run from a clean committed checkout with both SDKs on PATH.

```sh
python3 -B tools/rust-qa/storage/run.py x86_64-unknown-linux-gnu --worker-activity \
  --output artifacts/rust/worker-backup-native/linux-x64
```

The first worker downloads `photo.jpg`, records its mapping and account Last
Sync, and stops. Its private watch directory remains alive. Rust inspects
both finalized backups. It must reject the earlier backup before creating
an output. The native `worker_snapshot` executable calls
`ifw_persistence::backup::PinnedBackup::open_rollback` on the later donor.
The validator checks the product snapshot and creates an exclusive hard link
to it at `exchange/returned.db`. The second worker receives these exact bytes
and reconciles the original watch directory. Its xUnit result identifies both
the observed activity and the backup it consumed.

All four scenarios retain the sealed product snapshot, the stale-donor refusal,
the returned database and `product-handoff.json`. The replay compares the schema
and all rows, including SQLite row IDs. The native run retains both Rust
executables under `worker-executables/`. The local Windows x64 guest takes
its executables and worker test assembly from the original compiler archive.
See the [Windows storage procedure](../windows-local/storage.md).

### Restore after a synthetic upload

The same command runs a second exchange in a fresh profile. The shipping
worker uploads eight bytes to a synthetic peer, which stores its own copy
and derives the asset ID from the received bytes. Rust refuses the earlier
database and uses SQLite's online backup API on the post-upload mapping and
account history. The second worker opens that returned backup and reconciles
the same files. The peer records every unexpected download, membership change,
album mutation and trash request through worker shutdown.

### Backup helper for the installed Flatpak

On native Linux x64 or ARM64, add `--installed-upload-backup --offline` to
the storage assessment command to retain the release executable
`installed_upload_backup` and its SHA-256 in `result.json`. The
[installed handover fixture](../../RustCompatibilityOracle/installed/interop/installed_backup.py)
uses it inside the isolated Flatpak desktop with the synthetic upload
configuration, original loopback peer and the signed worker's live SQLite
store. The helper opens that store read-only, checks the committed upload
and account history, and creates the bounded backup at
`/qa/installed-returned.db`. The installed handover records the subsequent
worker restart separately from the build.

On Windows the same build option produces `installed_upload_backup.exe`.
Its Windows entry point requires the disposable runner, exact config digest,
owned profile marker and fresh installer scratch directory. The installed
WPF worker and signed Linux worker share the same SQLite backup operation.
[Native Windows runner and readback](../../../docs/development.md#installed-windows-worker-backup).

### Restore after a deletion or interrupted repair

The other two exchanges use the same shipping worker. For deletion, the
first worker removes the exact remote asset from its album. Rust accepts
the backup containing the tombstone. The restarted worker reconciles the
empty album and the peer retains the same nine bytes in trash. For repair,
Rust accepts the backup with the pending journal entry, after the file's
timestamp has already changed. The restarted worker completes the repair
with the original transfer and account history. Each case has its own
directory, peer or watch root and xUnit result.

To replay one exchange on another host, retain its directory from the
native archive. Pass the original target triple and full commit ID. The
reader checks the SQLite state, media and xUnit execution. The deletion
and repair directories also contain the compiled C# assemblies used by
their respective workers.

```sh
python3 -B tools/rust-qa/storage/worker_activity.py path/to/worker-activity TARGET FULL_COMMIT
python3 -B tools/rust-qa/storage/worker_activity.py path/to/worker-upload-activity TARGET FULL_COMMIT --upload
python3 -B tools/rust-qa/storage/worker_activity.py path/to/worker-deletion-activity TARGET FULL_COMMIT --kind deletion
python3 -B tools/rust-qa/storage/worker_activity.py path/to/worker-repair-activity TARGET FULL_COMMIT --kind repair
```

The parent `result.json` identifies the compiled Rust executable, C# test
assembly and original build inputs. The peer supplies synthetic Immich metadata
and bytes in process. Candidate installations and sync-engine rollback have
separate acceptance rows.
[Legacy case](../../../docs/rust/rw01-storage-contract.md#download-activity-and-the-latest-backup) · [Feasibility workflow](../../../.github/workflows/rust-feasibility.yaml).

Each output contains `result.json`, `evidence-hashes.json`, step logs, first-party
source copies, untouched `.crate` archives, supplied notices, feature graphs and
the original/backup synthetic databases with Rust and C# reports. Large build
products remain in a separate `artifacts/rust/storage-build/<run-id>` directory.
The runner archives failing output too; a directory's existence is not a pass.

`inputs.json` is generated review evidence, not an automatic approval mechanism.
`record-inputs.py --reviewed-source-inventory <reviewed-inventory.json>` regenerates
it only from a separately audited inventory and matching offline Cargo sources.
Changing dependencies, features, native flags, assets or notices requires a new
source review before regenerating it. Do not hand-edit Cargo.lock or inputs.json.

See [the storage audit](../../../docs/rust/rw02-storage-inputs.md) for license
disposition, measured behavior, original source evidence and outstanding cases.
YAML, production migration, full-disk/process-crash
recovery and cross-environment identity policy are outside this bounded proof.

### Version stored in the committed WAL

The normal assessment stops the fixture writer and creates a fresh private
directory for each preflight. Rust streams the main database and its optional
WAL there, then lets SQLite reconstruct its index and read the committed
version. The caller must own the directory and exclude writers until handoff.
Allow scratch space for the full database, its WAL and SQLite's recovery files.
A pending rollback journal requires separate recovery.

The two version-99 cases compare every original file digest and filename, with
and without the original shared index. A supported version-1 case reads the
committed row through the first writable connection. A C# process independently
opens private copies with the shipping SQLite library. A separate Rust case
retains the finalized PERSIST journal of an unsupported database.
See the [storage preflight evidence](../../../docs/rust/rw02-storage-inputs.md#schema-version-in-a-quiescent-wal).

### Read the frozen three-profile Fedora study

The separate developer diagnostic accepts the original three C# writer
receipts from `86ae038`. Their same-process casing exports cover ICU
Unicode 15.1, .NET 10.0.12 managed invariant casing and ICU Unicode 17.
The independent C# readers at `3c58fc1` exercised each writer in both path
modes. The diagnostic binds the writer's build, tables and snapshot to
those receipts. It uses the same immutable SQLite and historical lookup
implementation as the ordinary two-profile inspector.

Build the example with the [pinned native toolchain](../../../docs/development.md#rust-feasibility-workspace)
and the reviewed storage build flags, then pass the two retained evidence
directories and a fresh output directory below `artifacts/rust`.

```bash
export CARGO_HOME="$PWD/artifacts/rust/storage-assessment/cargo-home"
export CARGO_TARGET_DIR="$PWD/artifacts/rust/three-profile-inspector-build"
export LIBSQLITE3_SYS_USE_PKG_CONFIG=0
export LIBSQLITE3_FLAGS="-USQLITE_ENABLE_LOAD_EXTENSION -DSQLITE_OMIT_LOAD_EXTENSION -DSQLITE_ENABLE_DBPAGE_VTAB -DSQLITE_DEFAULT_DEFENSIVE"
cargo build --manifest-path tools/rust-qa/storage/Cargo.toml --frozen --release \
  --target x86_64-unknown-linux-gnu --example inspect_stored_keys
python3 -B tools/rust-qa/storage/study_stored_keys.py \
  --probe "$CARGO_TARGET_DIR/x86_64-unknown-linux-gnu/release/examples/inspect_stored_keys" \
  --writers artifacts/rust/managed-invariant-verified-86ae038 \
  --readers artifacts/rust/managed-readback-verified-3c58fc1 \
  --output artifacts/rust/stored-keys-three-profile
```

The observer explicitly selects `--three-profile-study`, rechecks the
original writer files and compares each returned key with the physical
SQLite rows using independent Unicode projections. A returned key preserves
the stored spelling. Absence, ambiguity and possible aliases are read-only
observations. Creating or rewriting identities requires a separate
application policy. [Study sources and Unicode License v3 notice](../legacy-invariant/README.md).

### Update the size of a historical entry on a new copy

The separate `update_study_copy` example copies an authenticated donor into a
fresh directory below `artifacts/rust/stored-key-mutations`. It resolves the
displayed paths with the shared historical lookup inside an immediate SQLite
transaction. An agreed, existing entry with the expected size of 19 bytes can
be changed to 37 bytes. The update binds the original physical account,
source and relative keys. The observer compares the complete before/after
schema and all four tables. It retains both databases and the request.

Use the same Cargo setup as above and build both examples with `--examples`.
Build the extended C# observation command in its private offline environment
using the [StoreIdentities build procedure](../legacy-invariant/README.md#reproduction-on-linux-x64).
Pass that assembly, the pinned .NET host and the qualified ICU 74.2
directory. The observer stages the original shipping Core DLL from the
frozen reader build and runs the two shipping store APIs on separate copies.

```bash
python3 -B tools/rust-qa/storage/study_file_sizes.py \
  --probe "$CARGO_TARGET_DIR/x86_64-unknown-linux-gnu/release/examples/update_study_copy" \
  --writers artifacts/rust/managed-invariant-verified-86ae038 \
  --readers artifacts/rust/managed-readback-verified-3c58fc1 \
  --dotnet "$(command -v dotnet)" --reader-dll "$run/build/bin/StoreIdentities/release/StoreIdentities.dll" \
  --older-icu "$IFW_TEST_ICU74" --output artifacts/rust/stored-key-mutations/file-sizes
```

The six updates cover both path modes for each writer. Nine refusal cases
cover ambiguous and possible aliases, unexplained stored keys, both absence
outcomes, stale expectations of both 20 and 37 bytes, a different account
and an unknown same-process table. Each successful update repeats the
operation against the actual target size of 37 and verifies its digest.
With umask zero the direct Rust process creates a 0700 case directory and
0600 database files. SQLite opens only the freshly created copy for writing.

The C# and Python readers require a finalized pair of single-link regular
files with rollback-journal headers. Both check the two names and contents
around copying or reading. On a separate copy, a committed WAL makes
38 bytes visible while the main file alone still shows 37. Both readers
must reject it as input. Other controls cover an isolated WAL-mode main
file, an extra directory entry, a symbolic link, a hard link and a FIFO.
The frozen donors contain entries and transfer history. Their repair
and ownership tables are empty. New identities, populated repair or album
changes and external synchronization need separate evidence.

### RW-03 product snapshot reader

Build the `snapshot_rows` example from the product workspace's
`ifw-persistence` crate with the reviewed bundled SQLite configuration.
Run Cargo from `rust/` so it loads `.cargo/config.toml`.
[Toolchain and build commands](../../../docs/development.md#rust-feasibility-workspace).
Set `reader` to the resulting native executable. From the repository root,
the comparison can replay the sealed signed 3.0.4 equal-size restart trials.

```sh
captures=artifacts/rust/shipping-flatpak-launch
ubuntu="$captures/hosted-equal-size-46191106520"
python3 -B tools/rust-qa/storage/product_snapshot.py --reader "$reader" \
  --signed-run "$captures/x11-ieyyiy7m" \
  --signed-run "$ubuntu/linux-x64/x11-t4s385wt" \
  --signed-run "$ubuntu/linux-arm64/x11-fggyz4zh" \
  --output artifacts/rust/rw03-storage-snapshot/result.json
```

Without a `--signed-run`, the driver still checks both C# path modes on both
platforms using the checked-in SQL and JSON corpus. The default executable
invocation reads `sync_entries` and `sync_account_status`. The
`--all-tables <path>` invocation also reads `owned_albums` and
`sync_timestamp_repairs`. The comparison checks every field, signed rowid
and original repair string. The C# exports contain populated repair journals
and album bindings. All six signed-worker restart backups have empty journal
and ownership tables.

The driver exercises the eight combinations of optional v1 tables, retained
keys, differing JSON formatting and unsupported layouts. It checks refusals
for version 99 in a standalone file and in committed WAL frames over a v1 main
file. SQLite and the Rust reader only open private copies. The receipt records
the machine that executed Rust and the databases used in each comparison.

### Product album operations

From the repository root, use the pinned native Rust compiler and .NET
10.0.401 SDK on `PATH`. The following command builds the product release
examples and the shipping-format C# readback on the current host.

```sh
python3 -B tools/rust-qa/storage/run.py "$NATIVE_TARGET" --product-albums \
  --output "artifacts/rust/storage-native/albums-$NATIVE_TARGET"
```

Choose a fresh output directory. The driver verifies the locked workspace
sources before compiling the release examples. The Rust writer changes
album bindings in a synthetic v1 database for each path case mode.
The shipping store reads those changes, writes its own changes on a copy
and returns a detached backup. The product reader checks all four tables.
`product-albums/result.json` identifies both executables and the original
and returned databases. The two returned TSV files record the Rust readback.

The native Linux x64/ARM64 and Windows ARM64 jobs run this check alongside
the worker backup trials. The output is in the same `rust-worker-backup`
artifact. On Windows x64, run the storage compiler archive in the local
guest with its private .NET 10.0.12 runtime.
[Native workflow](../../../.github/workflows/rust-feasibility.yaml) ·
[Windows x64 guest command](../windows-local/storage.md).

### Product timestamp repair transactions

From the repository root with the pinned toolchains on `PATH`, run

```sh
python3 -B tools/rust-qa/storage/run.py "$NATIVE_TARGET" --product-repairs \
  --output "artifacts/rust/storage-native/repairs-$NATIVE_TARGET"
```

The C# driver creates private copies of the shipping v1 corpus in both case modes.
It calls the product Rust writer to save, retry and complete intents, and performs
the same operations with the shipping store on a second copy. Its control cases cover
a different fingerprint, changed or missing mappings, an update for another file,
and clearing an intent without updating the mapping. The independent readback checks
the four tables, rowids, journal contents and unchanged rows belonging to another
account. The ten closed databases, original inputs and action results are under
`product-repairs/`. The QA runner verifies the pinned Unicode table before using
it for case-insensitive keys.

The same run repeats all 29 operations through the storage worker in
`product-worker-repairs/`. Each Rust child submits one operation, waits for its
receipt and drains its worker before the shipping reader reopens the database.
The shutdown count is zero for success and one for a refused write. Each mode
retains those counts and three database hashes per action in `worker-receipts.json`.
Reopen the archived databases before the submit, after the Rust receipt and after
the matching shipping call to compare every row and rowid. The `programs/`
directory retains the native Rust example, the C# driver and the shipping store
assembly. Their hashes must match the original compiler outputs. The native .NET
process records its complete invariant-uppercase table. Its bytes must match
the selected product table for the account and source bound to the repair.

The product writer requires a connection to an initialized, admitted profile.
On disk it checks for WAL or a disk-backed rollback journal and requires
SQLite synchronous mode FULL or EXTRA before modifying the journal.
Within the requested account it compares stored keys to the original display paths.
It refuses ambiguous identities and retains the existing physical keys when updating
a mapping. Offset-free journal dates require the caller's original-zone resolver.
The comparison uses explicit UTC dates from the shipping store. The native Rust
tests hold a second reader open through both writes to force a busy commit,
check the original rowids and values, then release the reader and retry.
The [Windows x64 guest](../windows-local/storage.md)
uses the same exchange with the original compiler archive.

### Product WAL backups

Run the native storage driver with `--product-backup` and a fresh output below
`artifacts/rust`. The C# driver creates two private v1 profiles and keeps their
WAL writers open. Rust pins the first database snapshot before C# completes a
pending repair, changes an album binding and advances the account clock. Rust
then makes two backups, one from the pinned view and one from a fresh reader.
The shipping store opens digest-checked copies of both. A separate process
copies the source main file and committed WAL while the writer is idle so
its file closes cannot release the writer's POSIX locks.

The product API opens an admitted live WAL source with its WAL and SHM present.
A separate entry point handles an owner-confirmed rollback-journal database.
It writes each generation to a new reservation in a stable, private directory
on a volume supporting hard links. Existing generations retain their contents.
On Linux the writer flushes the finished database and the destination directories.
Windows admission must establish the private ACL and the absence of additional
hard links to the source and sidecars. Windows directory-entry durability after
power loss, recovery of interrupted reservations and rollback of an installed
profile require separate evidence. For a stopped WAL set with missing SHM, use
the [private-copy recovery procedure](../../../docs/rust/rw02-storage-inputs.md#schema-version-in-a-quiescent-wal).
