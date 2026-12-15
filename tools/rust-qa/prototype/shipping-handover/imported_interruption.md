# Lose the first worker before removal of an expired import tombstone

Use the [expired album fixture](imported_tombstone.md) in a private Linux
namespace. The donor already contains an expired 120-second tombstone and
a different synthetic file occupies its old name. The experiment interrupts
worker startup before SQLite removes the expired row.

The [observer](imported_interruption.c) calls the real Linux `fsync` or
`linkat` syscall. It raises `SIGSTOP` only after success, with the selected
worker executable and backup parent identified by device and inode.
Directory flushes require a regular single-link witness. For a hard link,
the worker stops before it can remove the temporary name. Both names
must identify the same regular file with exactly two links.
The [supervisor](imported_interruption.py) checks its own child's status,
executable and held writer lock, then sends `SIGKILL`. Only the interrupted
process uses the observer. The two ordinary restarts have no preload.

| Stop | Required state before process loss |
| --- | --- |
| `reserved` | Profile directory flushed with a matching first-checkpoint reservation and an empty backup directory |
| `snapshot-links` | Both `snapshot.partial` and `snapshot.db` refer to the same inode before the temporary name is removed |
| `snapshot-links-replaced` | Same stop as `snapshot-links`, followed by the identical database substitution below |
| `snapshot` | Generation directory flushed after publication of `snapshot.db`, before writing `config.yaml` or `recovery.manifest` |
| `snapshot-replaced` | Same stop as `snapshot`, followed by the identical database substitution below |
| `manifest-links` | Both `recovery.partial` and `recovery.manifest` refer to the same 132-byte file beside the snapshot and configuration |
| `manifest-links-replaced` | Same stop as `manifest-links`, followed by the identical database substitution below |
| `sealed` | Generation directory flushed after publication of `recovery.manifest` and removal of its temporary name |
| `replaced` | Same stop as `reserved`. After process loss, preserve the original database and put identical bytes at its name in a new inode before trying to start again. |

Use a private evidence directory and a verified worker. For the older
`c4612411` package run only the seal case because it first publishes the
checkpoint selection after expiry. For the `a98ebe9e` control use
`--snapshot-control` to check two refusals after loss before the seal.
For the `9334ec76` control use `--links-control` to check two refusals
at each hard-link boundary. Omit all control flags on the corrected
worker to run all nine cases. Use separate report paths and require
exit zero in each invocation. The private tmpfs needs room for the
worker's 1 GiB download reserve during fixture setup.

```sh
qa=tools/rust-qa/prototype/shipping-handover
/usr/bin/gcc -fPIC -shared -O2 -Wall -Wextra -Werror \
  "$qa/imported_interruption.c" -o "$checks/imported-interruption.so"
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --size 1610612736 --tmpfs /tmp --ro-bind "$worker" /worker \
  --ro-bind "$qa/imported_interruption.py" /fixture.py --ro-bind "$checks/imported-interruption.so" /observer.so \
  --ro-bind "$qa/imported_tombstone.py" /imported_tombstone.py --ro-bind "$qa/first_claim.py" /first_claim.py \
  --ro-bind "$qa/../sync_flow.py" /sync_flow.py --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
  --ro-bind "$qa/../connection_status.py" /connection_status.py --chdir /tmp \
  python3 -IB /fixture.py /worker /observer.so --control > "$checks/interruption-control.json"
```

After process loss the staged database must retain its identity, digest,
mapping and clock. The observer checks the sealed backup's sequence, profile,
schema flags, both lengths and hashes, SQLite integrity and original mapping.
An existing first generation must survive both restarts intact. The control
requires two occupied-file refusals and zero uploads. With an unchanged
database the corrected worker must use the reserved sequence, upload once
and reopen the same mapping without another upload.

After each restart the supervisor compares the retained directory
identity, every member's name, device, inode, link count and SHA-256,
and the original snapshot mapping. Check `retainedCopy` and
`verifiedRestarts` in the report. An interrupted manifest with both
names still present cannot serve as a seal. The corrected worker
must retain the incomplete directory separately and produce a new
independently verified generation. With a replacement database inode,
the worker must leave the reservation as found, either absent or
containing the unfinished copy. Both starts must preserve the original
mapping and clock with two refusals and zero uploads.
These nine cases use a standalone SQLite donor.

## Import committed WAL pages before the two hard-link stops

Run the same private command separately with `--wal` in place of
`--control` and save the output to `"$checks/interruption-wal.json"`.
This runs the four hard-link cases with the original and replaced
database inodes. The fixture commits the tombstone and account clock in
one SQLite transaction with automatic checkpoints disabled. It copies
the database, WAL and SHM while the sole connection is idle, before
closing it. The import receives a stopped synthetic donor. All SQLite
inspections use disposable copies so they cannot create or change
sidecars in the donor, active profile or recovery generations.

Check `walImport` in each result. The donor main file alone must still
show status 0 and the initial transfer time. With the WAL, the same
mapping must show status 1 and the fixed 2021 clock. The
[importer](../../../../rust/crates/ifw-persistence/src/legacy_import.rs)
copies the database and WAL, rebuilds a private index, compares its
committed end with the donor SHM and checkpoints the copy before
recording the staged database. Both `staged` and `afterLoss` must contain
only `sync-state.db`, with the same digest and the committed mapping
and clock. The donor family must survive both restarts unchanged.

This tests process loss on Linux tmpfs during the first backup after a
completed import. It does not interrupt the WAL checkpoint, exercise a
live donor or leave a pending WAL at the destination. Power loss and
other journal layouts need separate trials.

## Retry a sealed import in the same watcher

[retry_import_seal.py](retry_import_seal.py) starts with the same committed
WAL donor. It stops the first worker at `sealed` and verifies the reservation,
manifest, settings, original rows and file identities. A separate SQLite
connection then holds `BEGIN EXCLUSIVE` on the synthetic backup without
writing a page. An ordinary `watch` must hold the occupied filename. After
the first report the observer rolls back the empty transaction and immediately
reads the mark with a fresh read-only connection.

Use the observer built above. Give each run a fresh private directory on
a healthy local filesystem with several GiB free. Set `worker` to an absolute
Linux x64 worker path and `expected` to the executable SHA-256 from the
selected build or verified package. Keep local build receipts separate from
package receipts. Run from the repository root with Bash.

```bash
set -euo pipefail
umask 077
qa="$PWD/tools/rust-qa/prototype/shipping-handover"
observer="$checks/imported-interruption.so"
out="$checks/retry-seal"
mkdir "$out"
printf '127.0.0.1 localhost\n' > "$out/hosts"
printf 'tester:x:%s:%s:Test:/tmp:/bin/false\n' "$(id -u)" "$(id -g)" > "$out/passwd"
printf '%s  %s\n' "$expected" "$worker" > "$out/worker.sha256"
sha256sum "$observer" "$qa"/{retry_import_seal,imported_interruption,imported_tombstone,first_claim}.py \
  "$qa"/../{sync_flow,connection_stop,connection_status}.py > "$out/inputs.sha256"
cpu=$(awk '/^Cpus_allowed_list:/{split($2,a,/[-,]/);print a[1]}' /proc/self/status)
retry_seal() {
  local name=$1
  shift
  local scratch="$out/$name"
  mkdir "$scratch"
  sha256sum --strict -c --quiet "$out/worker.sha256" "$out/inputs.sha256"
  systemd-run --user --scope --quiet -p MemoryMax=560M -p MemorySwapMax=0 -p CPUQuota=90% -- \
    taskset -c "$cpu" bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --ro-bind /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt \
    --ro-bind "$out/hosts" /etc/hosts --ro-bind "$out/passwd" /etc/passwd --proc /proc --dev /dev \
    --bind "$scratch" /tmp --ro-bind "$worker" /worker --ro-bind "$observer" /observer.so \
    --ro-bind "$qa/imported_interruption.py" /imported_interruption.py \
    --ro-bind "$qa/imported_tombstone.py" /imported_tombstone.py --ro-bind "$qa/first_claim.py" /first_claim.py \
    --ro-bind "$qa/../sync_flow.py" /sync_flow.py --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
    --ro-bind "$qa/../connection_status.py" /connection_status.py --ro-bind "$qa/retry_import_seal.py" /fixture.py \
    --chdir /tmp python3 -IB /fixture.py /worker /observer.so "$@" > "$scratch.partial"
  rmdir "$scratch"
  sha256sum --strict -c --quiet "$out/worker.sha256" "$out/inputs.sha256"
  mv "$scratch.partial" "$scratch.json"
}
retry_seal small-open --unlocked
retry_seal large-open --large --unlocked
retry_seal small-retry
retry_seal large-retry --large
```

In the two `--unlocked` controls the watcher opens the same sealed generation
after process loss without contention. The other two cases require a first
refusal under the lock and recovery in that same process after release.
Allow pending readiness reports. Expect one upload, one unchanged file and
zero additional uploads across two new starts. Check the original donor,
the sealed generation, the named album, replacement bytes and account time.

For the affected `2d37d918` worker append `--control` to the last two calls.
Both the 45,056-byte and 134,397,952-byte snapshots gave four more occupied-file
refusals after release. Each scan queried the album again. The active rows,
clock and sealed generation remained intact. The first cold start uploaded
once and the second skipped the unchanged file. Without contention both
watchers uploaded once before stopping. The lock is a synthetic transient
read failure on a private backup. This trial does not run a live .NET writer.
