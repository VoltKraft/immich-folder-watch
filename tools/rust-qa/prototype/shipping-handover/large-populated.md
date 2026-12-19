# Import an album mapping after 320,000 historical transfers

[large_populated.py](large_populated.py) tests a different property from
the [large freelist trial](imported_tombstone.md#large-first-backup).
The historical text values alone must exceed 128 MiB. SQLite indexes,
page headers, integers and unused space do not count toward that threshold.
The test uses the [C# schema fixture](../../../../rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql)
and replaces its examples with synthetic records. The history spans a
former account. Only one file belongs to the currently selected account.
Use the large folder trials separately for the number of files scanned.

Use the verified portable Linux x64 worker and a new private directory
on a healthy local disk with several GiB free. Set `worker` to the absolute
executable path and `out` to the new directory. Start without competing
large jobs. The following example uses a user systemd scope, one CPU and
a private network namespace with only loopback. Keep the synthetic
profiles inside the empty directory mounted at `/tmp`.

```sh
set -eu
umask 077
mkdir "$out"
qa="$PWD/tools/rust-qa/prototype"
schema="$PWD/rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql"
cpu=$(awk '/^Cpus_allowed_list:/{split($2,a,/[-,]/);print a[1]}' /proc/self/status)
printf '127.0.0.1 localhost\n' > "$out/hosts"
printf 'tester:x:%s:%s:Test:/tmp:/bin/false\n' "$(id -u)" "$(id -g)" > "$out/passwd"
private=$(mktemp -d "$out/private.XXXXXXXX")
while [ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -lt 7864320 ]; do sleep 15; done
systemd-run --user --quiet --scope -p MemoryMax=1280M -p MemorySwapMax=0 \
  -p AllowedCPUs="$cpu" -p CPUQuota=100% nice -n 15 \
  bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --ro-bind /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt \
    --ro-bind "$out/hosts" /etc/hosts --ro-bind "$out/passwd" /etc/passwd \
    --proc /proc --dev /dev --bind "$private" /tmp --ro-bind "$worker" /worker \
    --ro-bind "$schema" /sensitive.sql --ro-bind "$qa/shipping-handover/first_claim.py" /first_claim.py \
    --ro-bind "$qa/connection_stop.py" /connection_stop.py --ro-bind "$qa/connection_status.py" /connection_status.py \
    --ro-bind "$qa/sync_flow.py" /sync_flow.py --ro-bind "$qa/shipping-handover/imported_tombstone.py" /imported_tombstone.py \
    --ro-bind "$qa/shipping-handover/large_populated.py" /fixture.py --chdir /tmp \
    python3 -IB /fixture.py /worker /sensitive.sql > "$out/report.partial"
rmdir "$private"
mv "$out/report.partial" "$out/report.json"
sha256sum "$out/report.json"
```

The worker first downloads a synthetic photo. The donor keeps that live
mapping at row 320,001 in the main database. Only the committed WAL holds
the exact 120-second removal mark and changed account clock. The observer
checks the three registration records, saves a language change and
verifies that the staged database still matches its receipt.

Compare every historical column including row IDs and the former account's
clock using a streaming SHA-256 over ordered Python tuples. Expect
143,680,000 bytes of historical text. An independent Python reconstruction
of the 320,000 records and the account row gives
`1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110`.
Start the capture times seven minutes after midnight UTC on January 1,
2015 and advance by seven minutes per row. Each transfer completes one
minute after capture. Hash the UTF-8 representation from `repr` of each
row tuple including its row ID, followed by a newline. Append the former
account tuple with its row ID and last completion time, without a newline.

Check the original imported row and account time in the first sealed backup, the
entire manifest against both file hashes and the backup identities across
restart. Require one replacement upload in the first scan, one unchanged
file in the next process and the same mapping ID and account time on both
starts. The original, replacement and frozen donor family must survive.
The [separate .NET return trial](large-import-return.md) exercises the
shipping readers with the freelist fixture.

## Independent history check

From the repository root, recompute the expected former account in memory
with Python 3.11 or newer. No profile, SQLite file or application is needed.

```sh
python3 -IB tools/rust-qa/prototype/shipping-handover/large_history_reference.py
```

The [script](large_history_reference.py) checks the ordered digest, text
size, row count and final clock of 636900672600000000 UTC ticks. With no
arguments, `reportsCompared` is zero. Append one or more retired-account
report JSON paths to compare those values, the preserved account flag and
both live row IDs. A report with `shippingReturn` must include the same
retired clock and count in the .NET readback. A mismatch fails the command.
Keep the original import, backup, restart and shipping reader trials separate.

## Keep the entire history on the active source

Run the same private command twice with fresh directories. For the
`a83ecf87` control append `--active --previous` after `/sensitive.sql`
on the Python command line. For the replacement use `--active` alone.
Both trials use the shipping schema. All 320,000 PNGs now have the
same account, folder and named album as the one selected JPEG. The
PNG names are excluded by the current extension list. Their recorded
text must still exceed 128 MiB. Compare ordered hashes within each
trial because the account and source include private, temporary inputs.

Inspect the immutable main database and committed WAL separately.
Require the original live JPEG in the former and its 120-second removal
mark in the latter. The first backup must include the mark even when
the old worker expires it and then refuses the scan. Verify the old
worker reports the mapping read limit, makes no transfer and preserves
the 320,000 PNG rows and account clock. The replacement must upload the
new JPEG once, reuse row 320,001 and reopen with one unchanged original
and the same completed transfer time. Check the original donor family,
the first backup and all historical fields again.
