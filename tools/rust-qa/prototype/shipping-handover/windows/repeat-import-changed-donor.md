# Keep an interrupted import before removing the previous Windows login entry

Use the [guided repeat trial](README.md#import-again-after-returning-to-wpf)
in a fresh, disposable local Windows x64 guest. The
[observer](repeat_import.py) runs the additional comparisons only for the
package revisions listed below. Check the package revision against the
test DVD manifest. Older controls retain
their original result format. The existing `guided-repeat` driver copies
both `repeat_import` files, `retired_login.ps1` and `launch_controls.ps1`.
No extra DVD entries or command-line arguments are needed.

## First registration with changed YAML

For `49418a6f`, `a83ecf87`, `edbe2024`, `f20c4f99`, `98a2b39f`,
`00ef48f4`, `bb98cf11`, `37a79e77`, `2d37d918`, `58d54666`, `f6ca516c`, `83b43f00`, `ebfbe9f5`, `9bd98eb0`, `3c272064`, `eb9e9adb`, `89770be3`, `586c6c36` and `bc7b7918` in
`FIRST_CHANGED_REVISIONS`, [the guest](fresh_guided.py) runs this comparison
after uninstalling WPF and before the ordinary switch. Use the same
[local guided repeat command](../../../windows-local/desktop-connection/README.md#repeat-the-import-after-wpf-transfers).

1. Retain the stopped WPF directory and use a private copy of its YAML
   and one-photo database. Import it from the first offer. With both
   registration records present, return the unopened directory to its
   recorded staging name. This reconstructs the state before publication
   without injecting an NTFS write failure.
2. Verify a normal resumable offer. Append a comment to the copied YAML.
   Require a new token, `resume`, `preserveOnly` and `preserveFirst` all
   true and no `previousDestination`. Refuse ordinary import with either
   token and `preserve-interrupted-import` with a stale or missing token.
   Check the staged files and changed donor after each refusal.
3. Use **Keep copy and review** to confirm preservation. The first
   prompt must omit the previous profile. Verify the source, reserved
   destination and separate updated-profile offer, then quit. Neither
   prompt may start a watcher or contact the loopback peer.
4. On a new launch import the updated profile into the second directory.
   Reopen it and check one unchanged photo, no uploads, the selected
   watcher, all four tables and the WPF account clock. Compare both YAML
   digests, the original directory identity and the permanent marker.
   The older copy must refuse monitoring before and after the new import.
5. At every revision above except `49418a6f`, check membership in
   `FIRST_LOGIN_REVISIONS` and query `retired-login-profile`
   after confirming the import and again after reopening. Pass the new
   path and its selection token. Each answer must name that exact current
   profile and return `previous: null`. The preserved first copy never
   ran a watcher. The older `49418a6f` reports omit this query.
6. Keep the two copies and their registry under the private test area.
   Restore the original WPF directory with its NTFS identities and
   hashes before the ordinary switch. If this rehearsal fails, retain
   the evidence and use a fresh disposable guest.

After guest shutdown run [the host verifier](verify_fresh_handover.py)
with `--require-login-cleanup`. Check `repeat.changedFirst` alongside
`repeat.changedDonor`. For `FIRST_LOGIN_REVISIONS` check both `accepted.loginHistory`
and `reopened.loginHistory` under `repeat.changedFirst` in the guest report.
The full host summary groups both answers under `repeat.changedFirst.loginHistory`.
The rehearsal covers a YAML edit with the first
registration witness present. See the [Linux comparison](../changed-donor.md)
for a donor WAL change and interrupted registration writes.

## Changed donor after the second import

For `CHANGED_DONOR_REVISIONS`, including all first-change revisions,
complete the ordinary second import and removal of the earlier login
shortcut before continuing.

1. Treat the second, working Rust profile as **A**. It has all four
   transfers. Capture its own Startup shortcut via Settings and disable
   it. Keep the two existing import claims, first registration witness,
   photos and stopped WPF files with their NTFS identities. The donor
   directory itself must retain its identity throughout the comparison.
2. Under that directory put copies of the three WPF mappings and a
   distinct synthetic YAML. Import **B** with the worker. Before a
   watcher opens it, verify the registry link, receipt, empty backup
   directory, file identities and hashes. Rename B back to the exact
   unoccupied staging name from its receipt. Confirm that the ordinary
   offer now resumes B. This reconstructs the state after registration
   and before publication. It does not simulate a failed NTFS flush.
3. Give the donor a second YAML and a copy of A's four-row history.
   The offer must switch to preservation with a different token. Check
   the source, A and B in the foreground editor. Invoke **Keep copy and
   review**, check the updated-profile prompt and quit without importing.
   Require zero watcher observations at both prompts and zero connections
   to the private test peer. Verify B's original identity, three rows,
   permanent preservation marker and refusal to monitor it.
4. Reopen the ordinary editor. Verify B and a fresh destination **C**,
   then invoke **Import updated profile**. After Quit and restart compare
   the exact YAML, all four SQLite tables including row IDs and account
   clock, both retirement records, the original claims and the four photos.
   Check four unchanged transfers and zero repeat uploads.
5. Require `retired-login-profile` for C to return A across B. Use the
   [native login comparison](retired_login.ps1) to keep A's shortcut on
   cancellation, reject two replacements and remove the reconfirmed
   entry. Verify C's own shortcut and watcher, then disable startup.

Inspect `repeat.changedDonor` in the guest report. The fourth row in
the donor comes from A's synthetic history. WPF
uploaded the first and third photos in the ordinary comparison. The
Linux worker can rehearse the staging transition independently. Only
the Windows guest exercises NTFS, UI Automation and actual shortcuts.
If preparation fails while moving the test files, retain the failed
guest evidence and repeat in a fresh disposable account.

Run the host checks from the repository root.

```sh
set -eu
qa=tools/rust-qa/prototype/shipping-handover/windows
for test in test_repeat_import.py test_guided_donor.py test_first_registration.py
do
  python3 -IB "$qa/$test"
done
```
