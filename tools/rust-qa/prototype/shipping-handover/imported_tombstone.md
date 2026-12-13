# First scan with an expired imported album tombstone

The [shipping worker](../../../../src/ImmichFolderWatch.Core/Services/FolderWatchWorker.cs)
samples UTC twice when recording a local deletion. The expiry can be exactly
120 seconds after the first sample, or slightly later. The older Rust
membership recovery also recognizes the exact interval. The test checks
whether saving a language change before the first scan affects the decision.

Run [imported_tombstone.py](imported_tombstone.py) with the verified Linux
worker from the affected package. Use a fresh output path under `checks`.

```sh
qa=tools/rust-qa/prototype/shipping-handover
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$worker" /worker \
  --ro-bind "$qa/imported_tombstone.py" /fixture.py --ro-bind "$qa/first_claim.py" /first_claim.py \
  --ro-bind "$qa/../sync_flow.py" /sync_flow.py --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
  --ro-bind "$qa/../connection_status.py" /connection_status.py --chdir /tmp \
  python3 -IB /fixture.py /worker --control > "$checks/imported-tombstone-control.json"
```

For the corrected worker omit `--control` and use a different file.
Retain results only on exit zero. The test uses six independent homes,
media directories and loopback peers. Each donor comes from a SQLite backup
after a real worker download. The fixture models the deleted asset and
timestamp fields in the offline copy, preserves the old local original outside
the watched folder and puts different synthetic bytes at the same name.
The installed-profile import runs through a fresh offer and confirmation.
This tests the shape of the .NET record using the Rust worker. It does
not run a shipping binary or depend on any installed profile.

| Lifetime | Language saved before first scan | Observed at `25221fec` | Required after correction |
| --- | --- | --- | --- |
| 120 seconds | No | One upload | One upload |
| 120 seconds plus one .NET tick | Yes | One upload | One upload |
| 120 seconds | Yes | Occupied-file refusal on both starts | One upload |

The other three homes each repeat the exact 120-second case after Save.
Replace the active database with identical bytes in a different inode,
add a directory named like a settings archive or add an unknown file to
the backup directory. Both workers must withhold the checkpoint and refuse
both transfers in each of these homes.

The Linux x64 control recorded the initial mapping checkpoint only in
the first case. The corrected development worker recorded it in all
three rows of the table. Both workers retained all three refusals above.
The SHA-256 values under `25221fec…/local-1213/checks/` are

| Report | SHA-256 |
| --- | --- |
| `imported-tombstone-control-02.json` | `e38dd99117ed8da649bb7db618762d78e0c65446a7d8858d1403455a64401dc1` |
| `imported-tombstone-corrected-02.json` | `4abc560c51f8ab233e4570f85e29a09d65b0ffa8f8e8e5e7033b1ce08777164b` |

Both scans must preserve the donor and replacement. A successful transfer
must map the new asset to the named album, advance the clock and reopen
without another upload. A refusal must retain the old mapping and clock.
Keep the [interrupted membership removal](../offline_membership_interruption.py)
tests as a separate check that genuine old Rust removals still require proof.
