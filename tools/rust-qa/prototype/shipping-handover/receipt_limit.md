# Import history at the 64 KiB receipt limit

Run [receipt_limit.py](receipt_limit.py) twice in separate private Linux
namespaces. Set `worker` to the verified extracted worker and `checks` to
an unused evidence directory. Start with `25221fec` as the control.

```sh
qa=tools/rust-qa/prototype/shipping-handover
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$worker" /worker \
  --ro-bind "$qa/receipt_limit.py" /fixture.py --ro-bind "$qa/first_claim.py" /first_claim.py \
  --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
  --ro-bind "$qa/../connection_status.py" /connection_status.py --chdir /tmp \
  python3 -IB /fixture.py /worker --control > "$checks/receipt-limit-control.json"
```

For the corrected worker omit `--control` and choose a new output file.
Keep Python assertions enabled. Retain the JSON only on exit zero.

The worker receives a settings-only synthetic donor with no watched
folders. The fixture changes its configuration for every generation and
confirms each ordinary offer. Two Linux directory names use U+0001, which
occupies one byte on disk and six in JSON. This keeps the database paths
below the bundled SQLite Unix VFS limit of 512 bytes. After 28 successful
imports the next destination, previous destination and retained paths
alone serialize to 65,571 bytes. The generation limit is 256.

The control requires one unpublished stage containing the oversized receipt.
The corrected worker must refuse before changing the destination parent,
leave the registry, donor and previous profiles intact, and offer the same
switch again. A new confirmation under a shorter `XDG_DATA_HOME` must import
that unchanged donor and select the new copy from both data homes. The test
checks the identities and contents of the old files after retirement. It
does not simulate a power cut or establish NTFS path limits.
