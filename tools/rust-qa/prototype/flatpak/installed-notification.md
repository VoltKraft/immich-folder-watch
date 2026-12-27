# Open the installed Flatpak from a GNOME notification

Use the Linux x64 Flatpak and its adjacent `build.json` from the same
verified archive. Select a new result directory. The private desktop
uses its own user, home, session bus and headless Wayland Shell. Only
loopback exists in this network namespace. A synthetic album peer
listens there. The run leaves the bundle's bus policy unchanged.

```sh
umask 077
qa=tools/rust-qa/prototype/flatpak
python3 -IB -m unittest discover -s "$qa" -p test_installed_notification.py
systemd-run --user --scope -p MemoryMax=3G -p CPUQuota=200% \
  python3 -B "$qa/gnome_trial.py" --mode notification \
  --output "$results" "$bundle"
```

The [observer](installed_notification.py) waits for a successful scan,
closes the window and removes the configured album from the fixture.
It checks the installed editor and watcher against their deployment and
waits for the warning. Super+V opens the private Shell's notification
list. The test clicks the accessible warning and checks the action
returned by the desktop portal. The same editor must reopen on Overview
with the missing album reason. Restoring the album must deliver its
original exactly once without a change to the saved settings. The
unsaved HTTP edit must survive the click and be discarded only on Quit.

Repeat with `--mode notification-repeat` and another new directory.
The first warning remains unread for five minutes. Expect two portal
posts with the same notification ID, two different action names and
one visible Shell warning. The portal must return the newer action
to the editor. Compare `firstAction`, `defaultAction` and
`replacementSeconds` in the report.

Inspect `result.json`, `editor.log` and `notifications.log`.
Require `passed=true`, one portal call, no direct call, a hidden window
before the click and `openedByNotification=true`. The Flatpak proxy log
and the receiving session bus monitor cover different parts of delivery.
The original `bb98cf11` package attempted a direct Notify that was hidden
by the proxy. The observer reopens a failed editor separately to verify
the delivery warning and subsequent transfer. This remains a failed
action test even when the original arrives.
