# End a Windows console session with an upload in progress

This [RDS-02](../../../../docs/rust-desktop-standard.md#rds-02-lifecycle-and-concurrency)
observer uses the unchanged Windows x64 editor and watcher for a real
sign-out on an isolated guest console. Both logins must use the same
[pinned pair](candidate_pair.py). Keep the disqualified `56a25007` build
under its original `local-1218` for historical comparisons only.
The [pipe-loss comparison](../../prototype/editor-disconnect.md) closes
worker pipes without signing out.

## Prepare and launch

Follow the [local VM checks](../README.md) first. Use the verified Windows
installation medium and embedded Python archive. Choose an unused private
`output` directory under the candidate's `checks`. The two trials use
separate verified children of one encrypted pre-login snapshot. Neither
guest has a network adapter. Never run the guest script on a host desktop.
The optional `IFW_TEST_PWSH` points to a local PowerShell parser.

```sh
set -eu
umask 077
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
inputs=artifacts/rust/prototype/$revision/cloud-1219
vm=tools/rust-qa/windows-local/desktop-connection
product_zip="$inputs/windows-payload-x64/immich-folder-watch-windows-x64.zip"
package_receipt="$inputs/windows-payload-x64/windows-package.json"
python3 -B "$vm/test_session_end.py" -v
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" \
  "$product_zip" "$package_receipt" "$output" session-end pipe-loss --ram 3072
```

During the first trial wait for `session-end/relogin-requested.json`.
Take `scratch` from that child's `desktop-ready.json`. In another terminal
inspect the guest display with `python3 -B "$vm/console.py" "$scratch" snapshot`.
If Windows requests it, send
`python3 -B "$vm/console.py" "$scratch" key ctrl-alt-delete` and inspect a
new snapshot. **Only after seeing the Windows password field for
`ifw-ui`** create an empty `enter-standard-login` file in that same scratch
directory. Follow the [standard console procedure](README.md).
The supervisor supplies the temporary password from memory. Never include
it in arguments or evidence. If the screen is ambiguous, leave the file absent.

## Verify the saved observations

```sh
python3 -B "$vm/verify_snapshot_batch.py" "$product_zip" "$package_receipt" \
  "$output" session-end pipe-loss --ram 3072
```

Check the first and second Explorer logins against the native COM1 result
and the SHA-256 from the relogin request. The account SID must stay the same.
A new logon identity and later Explorer start distinguish a real second
login even when Windows reuses a session or process number.

1. The observer identifies the visible editor and its single watcher
   before adding the first file. On each login the peer records the
   [permission requests](../../prototype/shipping-handover/windows/product_ime.py)
   separately. Only the exact empty multipart body with its matching
   boundary counts as an upload permission probe. An additional real
   upload still fails the test. The guest loopback peer saves the
   complete synthetic PNG, records its ID and withholds the HTTP reply.
   No mapping or successful account time exists yet. The observer checks
   the open TCP connection and the same live watcher after the console
   starts the ordinary Windows sign-out command.
2. On return, check for no existing product processes before opening
   the same profile. The read-only original retains its NTFS file ID,
   link count, creation, write and change times, size and digest.
   The configuration and prior database rows must also match.
3. The second peer uses the same port and accepted bytes. One replay
   receives the original ID as a duplicate. The new watcher then uploads
   a different PNG once. Visible Quit and a final independent scan must
   retain both row IDs and originals, with no further upload. The private
   profile is removed before the result is returned.

The guest loses the original HTTP reply during sign-out. This trial checks
recovery from that loss. It cannot establish a graceful process exit or
delivery of a late acknowledgement during shutdown. The process samples,
read-only attribute and NTFS metadata check for a competing writer or
changed bytes. They do not trace every file open between the two logins.
