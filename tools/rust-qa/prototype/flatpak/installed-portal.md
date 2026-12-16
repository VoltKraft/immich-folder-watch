# Refuse installed Flatpak login and cancel a folder choice

Use the [private GNOME runner](gnome_trial.py) on Linux x64 and the
unmodified candidate Flatpak. Select an unused output directory.
The runner installs the bundle in an empty home on tmpfs, uses a
private session bus and starts its own headless Wayland Shell. The
desktop uses UID 1000 in the new user namespace because Nautilus refuses
to start as root. The network namespace contains only loopback.
An empty synthetic upload folder points to an unserved local endpoint.
This exercise does not require an Immich server.

```sh
umask 077
qa=tools/rust-qa/prototype/flatpak
python3 -IB -m unittest discover -s "$qa" -p test_installed_portal.py
systemd-run --user --scope -p MemoryMax=3G -p CPUQuota=200% \
  python3 -B "$qa/gnome_trial.py" --mode installed-portal \
  --output "$results" "$bundle"
```

In the private session the [observer](installed_portal.py) sets
`background` to `no` for the installed app in the desktop's actual
PermissionStore. It opens Settings and attempts to enable login. Require
the Background portal's refusal, the error message in the product and
an unchecked setting after **Check login startup again**. Grant the
permission and use the same editor to enable login. Revoke permission
and try to disable login. Check the original autostart file, including
its inode, the saved profile selection and the checked setting after
the explicit retry. Grant permission again and disable login normally.
Immediately revoke it and attempt to enable login once more. Wait for
an enabled, unchecked control. The time from confirmed disable to
that next click must be under two seconds (`rapidDelayMs`). None of
the refusals may change the prior selection or leave a pending write.

For each refusal require the error to remain visible after 2.5 seconds,
across the editor's two-second [receipt check](../../../../rust/desktop/src/autostart/portal.rs).
Use **Check login startup again** to return to the expected state.
If the error disappears early, record the displayed state without issuing
another command. The run still fails even if the later steps succeed.

Open the configured folder's chooser in the private GNOME Shell.
Match the product's OpenFile request and the Nautilus service process.
Wait for its **Choose watched folder** frame to appear, wake the
keyboard with Shift and wait for that frame to be active before
sending Escape. Require both `chooserTitle` and `chooserActive`.
Check the draft path, the configuration digest, database identity, empty
mapping history and hidden access to the neighboring directory. Verify
the same editor and worker before Quit, then a different pair after
restart with login still off. In `result.json` require `passed=true`,
five Background responses in order (1, 0, 1, 0, 1) and one FileChooser
response (1). The observer checks the response sender and recipient
against the request path. It leaves the raw temporary trace on tmpfs.

The test checks the PermissionStore's empty `documents` table directly.
The isolated user lacks permission to mount the Documents FUSE filesystem.
Keep this cancellation result separate from the [positive folder grant
and locking trials](README.md#use-an-external-test-folder).
