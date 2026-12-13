# Keep an interrupted import before removing the previous Windows login entry

Use the [guided repeat trial](README.md#import-again-after-returning-to-wpf)
in a fresh, disposable local Windows x64 guest. The
[observer](repeat_import.py) runs the additional comparison only for package
revisions listed in `CHANGED_DONOR_REVISIONS`. Check the package revision
against the test DVD manifest. The ordinary comparison must finish first,
including removal of the earlier login shortcut. Older controls retain
their original result format. The existing `guided-repeat` driver copies
both `repeat_import` files, `retired_login.ps1` and `launch_controls.ps1`.
No extra DVD entries or command-line arguments are needed.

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
