# Large donor interrupted during a rollback transaction

The [Linux x64 trial](large_hot_donor.py) starts with one ordinary
worker download from a private loopback peer. The [large import fixture](imported_tombstone.md#large-first-backup)
supplies the padding and seal checks. The donor uses the .NET SQLite
layout and an expired named-album deletion lasting exactly 120 seconds.
Another 384 synthetic account clocks provide enough pages for a real
SQLite cache spill while the original mapping changes.

## Run in a private namespace

From the repository root set `worker` to the verified extracted worker,
`checks` to its private evidence directory and `cpu` to one available CPU.
Use a local filesystem with at least 2 GiB free and a fresh output name.
The observer waits up to three minutes for 7.5 GiB available memory before
creating the large donor, recovering it and running each scan. It uses
the system CA bundle for worker initialization and only loopback for HTTP.

```bash
set -eu
umask 077
qa=tools/rust-qa/prototype/shipping-handover
out="$checks/large-hot-donor-01"
mkdir "$out" "$out/helpers" "$out/scratch"
for file in first_claim imported_tombstone; do
  git show "47f0cd28:$qa/$file.py" > "$out/helpers/$file.py"
done
for file in sync_flow connection_stop connection_status; do
  git show "47f0cd28:tools/rust-qa/prototype/$file.py" > "$out/helpers/$file.py"
done
cp "$qa/large_hot_donor.py" "$out/helpers/"
(
  ulimit -d 716800
  taskset -c "$cpu" bwrap --unshare-all --new-session --die-with-parent --cap-drop ALL \
    --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
    --ro-bind /usr/bin /usr/bin --ro-bind /usr/lib /usr/lib --ro-bind /usr/lib64 /usr/lib64 \
    --ro-bind /usr/share /usr/share --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --dir /etc --ro-bind /etc/ld.so.cache /etc/ld.so.cache \
    --ro-bind /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt \
    --bind "$out/scratch" /tmp --ro-bind "$worker" /worker --ro-bind "$out/helpers" /helpers \
    --chdir /tmp python3 -IB /helpers/large_hot_donor.py
) > "$out/result.json" 2> "$out/result.err"
sha256sum "$out/result.json"
```

## What to verify

1. The fixture obtains an offer before interrupting its own SQLite writer.
   The journal must have a valid header magic and the main digest must
   change. A separate copy of the main file alone must show status 0.
   Hold another copy of the interrupted family without opening it in SQLite.
2. Discovery must return the default selection with a warning and no offer.
   Confirming the earlier offer must refuse the rollback journal before
   registration. Require the exact contents, identities and timestamps of
   the configuration, main file and journal to survive both checks.
3. Ordinary SQLite recovery must remove the journal and restore the
   committed main bytes, status 1 and all 385 clocks. Confirm a fresh
   offer, compare the separate staged copy, then check the first seal,
   original row IDs and both local photos through two scans. Require
   one upload, no repeat and no change to the 384 other clocks.

The [47f0cd28 package](../../../../docs/rust/candidate-47f0cd28.sha256)
passed with SQLite 3.54.1. The donor and first snapshot each measured
134,397,952 bytes. The hot journal measured 60,936 bytes. The two scans
reported one upload then one unchanged file, with zero pending, failed
or downloaded files. The first seal retained its identities and SHA-256
`c7b491b433761a1d816afde4d5d9abd9ab04939629eef7169ea823ca83635562`.
The successful report `large-hot-donor-01/trial-05.json` has SHA-256
`7bbe24630893d8149bd4ed1ada3ca306a65dc053c468ebf5fc3c0aa07abff61c`.
Earlier attempts stopped at fixture setup or the discovery expectation.
This tests SQLite process loss and recovery on the synthetic donor.
Running the shipping application, WAL, power loss and Windows require
separate trials.
