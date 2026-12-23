# Remove and reconnect a private Linux camera folder

Use the [Linux x64 pair at d20952e9](../../../../../docs/rust/local-d20952e9.md).
Keep [44fb4fa4](../../../../../docs/rust/local-44fb4fa4.md),
[98cc6afe](../../../../../docs/rust/local-98cc6afe.md),
[0e273981](../../../../../docs/rust/local-0e273981.md),
[38ed921d](../../../../../docs/rust/local-38ed921d.md),
[107e3955](../../../../../docs/rust/local-20c5c34d.md#checks-at-107e3955)
and `20c5c34d` as excluded local controls.
For the earlier hosted comparison, extract the Linux x64 package at
[`e2845a6c`](../../../../../docs/rust/candidate-checks.md#gnome-at-e2845a6c).
The observer also accepts the historical `6860e960`, `35097ab0`, `c77a5a00`,
`af03720d` and `07e3a7ef` pairs. It selects the two expected hashes using the package's
`REVISION.txt`. The trial drives the
[ordinary editor on a private GNOME desktop](../../gnome_desktop.py).
The Documents cases use a real [directory grant](../gnome_trial.py) and
the same editor and worker as the native case. Record installed Flatpak,
physical device removal and full login results separately.

Use an unprivileged test account. The host needs Python 3.11 or newer,
the [GNOME test dependencies](../../README.md), unprivileged user and
mount namespaces, util-linux, iproute2 and D-Bus. For both Documents cases
provide access to `/dev/fuse` and the matching Documents service. The
positive Documents test uses the [private provider with file
locking](../README.md#use-an-external-test-folder). The stock control
expects error 38 with the Fedora 45 1.22.2-1 binary for all three local builds
and the previously measured 1.22.1 binary for older pairs. The launcher
checks the executable hashes and package revision before starting GNOME
and the actual provider hash before the first transfer.

Run the following commands at the repository root. Choose a new output
directory for each invocation. For a local infrastructure check, the first
two commands after the assignments need neither a desktop nor a network.

```sh
tests=tools/rust-qa/prototype/flatpak/mount-check
base=artifacts/rust/prototype/e2845a6cfe4b4f342c2170cfa41317ab2933a243/cloud-50667456778
# Use the freshly extracted directory from the GNOME procedure above.
exe="$bin/immich-folder-watch"
provider=artifacts/rust/portal-reference-build/sdk-flock-03/build/document-portal/xdg-document-portal
results="$base/checks"

python3 -B "$tests/test_mount.py" -v
python3 -B "$tests/run.py" --mode probe --output "$results/mount-probe-01"

python3 -B "$tests/run.py" --mode native --exe "$exe" --output "$results/mount-native-01"
python3 -B "$tests/run.py" --mode documents --patched-documents "$provider" \
    --exe "$exe" --output "$results/mount-documents-01"
python3 -B "$tests/run.py" --mode stock-38 --exe "$exe" --output "$results/mount-stock-01"
```

The bind command selects `LIBMOUNT_FORCE_MOUNT2=always` inside the
private namespace. This keeps util-linux on the compatible `mount(2)`
interface for this child only. A failed mount stops the trial.
Expect `probeOnly=true`, two different mount IDs, a detached path
and the original file identity after reattachment.

Each desktop run uses a temporary home, private session bus, private
mount namespace and a network namespace with only loopback. The API peer
accepts two named synthetic originals. The Documents service grants read
and write access to one synthetic parent containing only a mount point.
Both the parent and the grant remain available throughout. The camera
folder exists only on the mounted medium. A lazy detach allows the watcher
to keep its open handles while the configured path disappears. The test
keeps the original medium for an independent identity and byte comparison.

Verify `result.json` and the individual phase files. Inspect `session.log`
if the trial stops before completion.

- In `native` and `documents` the first watcher must upload one photo,
  report a missing source while detached and recover with the original
  row, clock and source path. Check two distinct mount IDs, the same
  underlying directory and file identities, and unchanged original bytes.
  One new arrival must cause exactly one further upload and album assignment.
  A second watcher must see both unchanged files. Any deletion attempt,
  repeated upload, original download or silent path change fails the trial.
- In `stock-38` require the shared-lock refusal before and after the
  interruption and on restart, with a separate missing-folder diagnostic
  while disconnected. No transfer or mapping is expected. This negative
  control supplies no evidence of a working upload through that provider.
