# Lose the first worker before removal of an expired import tombstone

Use the [expired album fixture](imported_tombstone.md) in a private Linux
namespace. The donor already contains an expired 120-second tombstone and
a different synthetic file occupies its old name. The experiment interrupts
worker startup before SQLite removes the expired row.

The [observer](imported_interruption.c) calls the real Linux `fsync` syscall.
It raises `SIGSTOP` after a successful directory flush only when the running
executable matches the chosen worker, the directory identity matches the
requested location and the publication witness is a regular single-link file.
The [supervisor](imported_interruption.py) checks its own child's status,
executable and held writer lock, then sends `SIGKILL`. Only the interrupted
process uses the observer. The two ordinary restarts have no preload.

| Stop | Required state before process loss |
| --- | --- |
| `reserved` | Profile directory flushed with a matching first-checkpoint reservation and an empty backup directory |
| `sealed` | Generation directory flushed after publication of `recovery.manifest` and removal of its temporary name |
| `replaced` | Same stop as `reserved`. After process loss, preserve the original database and put identical bytes at its name in a new inode before trying to start again. |

Use a private evidence directory and a verified worker. For the older
`c4612411` package run only the seal case because it first publishes the
checkpoint selection after expiry. For the correction omit `--control`,
which runs all three cases, and select a separate report path. Require exit
zero in each invocation.

```sh
qa=tools/rust-qa/prototype/shipping-handover
/usr/bin/gcc -fPIC -shared -O2 -Wall -Wextra -Werror \
  "$qa/imported_interruption.c" -o "$checks/imported-interruption.so"
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$worker" /worker \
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
and reopen the same mapping without another upload. With a replacement
inode it must leave the reserved generation absent and retain the original
mapping and clock on both starts, with two refusals and zero uploads.
This covers process loss on tmpfs with a standalone
SQLite donor. Power loss, a partial backup and other journal layouts need
separate trials.
