# Close and immediately reopen on GNOME Wayland

Use the [rapid activation probe](gnome_rapid_activation.py) on Linux x64.
Pass each ordinary editor next to its matching worker. Check both file
digests in `inputs.json` against the intended build. A local development
pair only supplies a local result. Each output directory must be new.

```sh
probe=tools/rust-qa/prototype/gnome_rapid_activation.py
python3 -B "$probe" --exe "$previous/immich-folder-watch" --output "$checks/rapid-control" --control
python3 -B "$probe" --exe "$candidate/immich-folder-watch" --output "$checks/rapid-candidate"
python3 -B tools/rust-qa/prototype/gnome_rapid_activation_test.py
```

The driver uses the [private Bubblewrap environment](../performance/linux.py)
with software Vulkan, headless GNOME Shell, a disposable home and session
bus, loopback HTTP and one synthetic photo. It needs Linux pidfds, Python
with PyGObject and AT-SPI, and unprivileged user namespaces. Run the outer
command as an ordinary user. The profile lives only inside the namespace.

The editor starts a watcher for a saved folder with an empty album name.
The driver types `draft` through Mutter and checks the unsaved value through
AT-SPI. It matches the profile's unique D-Bus owner to its direct editor
child and executable before pausing this child through a pidfd. It waits
for the stop, sends both `ActivateAction` calls to that unique owner and
round-trips to the bus on the same connection before resuming the child
in a cleanup block. Both method replies must succeed. This queues Close
and Open before the next editor frame. The order in which the editor
threads run after resume is still up to the scheduler.

A control run requires the previous defect, a clean process exit with
one mapped then unmapped editor and no Quit request. A timeout, rejected
method or crash fails the control. The candidate must replace the old
Wayland surface, retain the election, draft and original watcher, and
upload the exact photo once. The driver invokes Quit and chooses
**Discard and quit**. It checks editor and watcher exit, the saved
configuration digest, the final unmap and the committed SQLite mapping.

Use `result.json` only from a successful run. On failure check `session.log`,
`editor.log` and, if both actions returned, `activation.json`. The latter
is a diagnostic and may describe an incomplete run. The separate Python
tests use simulated process, bus and compositor events.
