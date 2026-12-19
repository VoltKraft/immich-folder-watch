# Replace an imported profile's login on GNOME

Run [retired_portal.py](retired_portal.py) from the repository root on Linux
x64. This complements the [ordinary portal trial](installed-portal.md) by
keeping the first import registered for login while a second import is open.
It exercises a real portal refusal and the installed Settings page. It does
not run a GDM login, transfer media or measure performance.

## Prepare the matching inputs

Use the reviewed Flatpak, portable worker and pinned host helper from one
candidate. First complete the [signed origin handover](../shipping-handover/README.md#switching-a-running-flatpak-deployment)
with `--signed-origin-update --installed-profile-copy`. The directory supplied
as `area` must contain the following paths.

- `rust-flatpak-x86_64/immich-folder-watch.flatpak`
- `linux/immich-folder-watch-linux-x64/immich-folder-watch-worker`
- `checks/host-helper-01/immich-folder-watch-flatpak-upgrade`
- `checks/signed-direct-01/inputs.json`

Use the recorded SHA-256 of that handover's reviewed inputs for
`handover_sha256`. The default applies only to the original `bb98cf11` run.
The launcher checks the candidate, helper, worker, archived 3.0.4 bundle,
detached signature metadata, public key and local runtime commits against
the handover. Use a fresh private output directory on every attempt.

```sh
umask 077
driver=tools/rust-qa/prototype/flatpak
python3 -IB "$driver/test_retired_portal.py" -v
XDG_RUNTIME_DIR="/run/user/$(id -u)" systemd-run --user --scope \
  -p MemoryMax=3G -p CPUQuota=200% python3 -IB "$driver/retired_portal.py" \
  --area "$area" --handover-sha256 "$handover_sha256" --output "$new_directory"
```

The scope limits the observer and its descendants. Bubblewrap starts a
private user namespace with only loopback, a temporary home, private Flatpak
installation, test signing key, local origin, headless GNOME Shell, session
bus and stock portals. The observer changes Background permission only in
that session. The worker creates a synthetic configuration and an empty
database for the donor. An extra YAML comment distinguishes the second
generation. The signed .NET predecessor is installed twice, never launched.

## Read the evidence

1. Prepare and park the donor with the pinned helper. Accept the installed
   worker's actual import offer and register A in Settings. Restore the donor
   through the helper, keep the Rust copy and return to the signed predecessor.
2. Repeat the guarded update with the second generation. Check both YAML
   digests, distinct paths and selections, the worker's `retired-login-profile`
   and the unchanged login selection for A. Open B and find A in Settings.
3. Deny Background and select login for B. Require response 1 from the portal
   and the cancellation or denial message in B immediately and after the
   two-second polling interval. Verify A is still shown, both settings files
   and the login registration are unchanged, and B has the same editor and
   watcher. Use **Check login startup again** and confirm B is unchecked.
4. Permit Background, enable B, verify the stored selection, then disable
   login and check that GNOME removed the entry. Before each checkbox action
   on B, require the expected checked state and an enabled control in that
   editor. A checked box can still be busy while the editor refreshes its
   record. Require three requests and responses 1, 0, 0 in order, normal
   Quit and a successful process exit.

Keep `inputs.json`, `result.json` and the session logs private. A passing run
requires `stage=complete` and `passed=true`. For a timeout on B, compare
`clicks`, `lastOption`, `requests` and `responses`. An accepted AT-SPI action
alone does not confirm that the editor submitted a portal request. Before
closing B the observer records the selected profile, presence of the login
entry and staging file, and whether the monitor is alive. Only the request
count and response kinds and codes leave the private D-Bus trace. The
structured report records profile tokens only as digests.

## Negative controls

- At `58d54666` AT-SPI accepted the last click while the monitor saw only
  two requests. B stayed selected. A separate attempt completed all three
  actions. For the successor, run at least two fresh installations without
  adding a delay or a retry to the final click. Compare both reports with
  the desktop test
  `login_checkbox_waits_for_confirmation_before_offering_another_click`.
  The test checks the accessibility tree in the click frame, during the
  pending write and after confirmation in each direction.
- On the original `bb98cf11` candidate, the portal returned 1 and A remained
  selected. B showed A but omitted the refusal label. The observer failed at
  `deny-B` with `errorVisible=false` and `unchangedAfterDenial=true`.
- To check admission separately, append `--update "$development_bundle"` with
  its adjacent `build.json`. This tries a normal signed test-origin update
  after import B. The local editor-only builds used the same worker but a
  different package commit. The installed worker refused `select-profile`
  at `ordinary-update` before B could open. Check `approvedSuccessorRefused`
  and `retainedAfterUpdate`. This diagnostic cannot satisfy acceptance.
  Repeat the complete cycle with a newly approved candidate and matching
  helper. Never edit the prepared records or substitute a worker.
