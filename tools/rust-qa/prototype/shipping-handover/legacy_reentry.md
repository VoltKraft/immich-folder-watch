# Signed Linux 3.0.4 startup during a portable import

Use [linux.py](linux.py) with the verified offline x64 bundle and the
[private desktop inputs](README.md). Run each case in a new directory.
The driver checks the signed commit, apphost, runtime, GL extension and
X11 client on a disposable account without external network access.
Run as an ordinary user. Do not pass an existing application profile.

```sh
qa=tools/rust-qa/prototype/shipping-handover
python3 -B "$qa/linux.py" "$worker" --legacy-reentry model --local-runtime-update --output "$checks/reentry-model"
python3 -B "$qa/linux.py" "$worker" --legacy-reentry worker --local-runtime-update --output "$checks/reentry-worker"
python3 -B "$qa/legacy_reentry_test.py"
```

[The observer](legacy_reentry.py) configures the signed editor with an
empty folder and a private loopback HTTP peer. It waits for the signed
worker to reconcile that folder, quits the editor and removes the package
while retaining its data. It then imports the stopped profile with the
portable worker under a separate XDG runtime directory. The original and
imported YAML and SQLite files must have distinct identities.

- In `model`, the importing process exits. The observer holds a nonblocking
  exclusive Linux flock on the original YAML. This isolates the signed
  loader's behavior from the implementation of the Rust watcher.
- In `worker`, the driver changes only the imported copy to use another
  empty folder and a second private HTTP peer. It reopens and checks these
  settings before starting the portable watcher. Its first report must
  show zero failed, uploaded and downloaded items. The observer checks
  the worker executable and the exclusive flock in its own file descriptor
  information for the exact original inode. With that lock held, explicit
  and default profile selection must return the same saved settings.
  Repeat the original import while stopped and require the identical
  receipt. During monitoring the same command must explain how to
  release the settings, without changing the donor or receipt. Both
  checks happen before reinstalling the signed application. No fallback
  lock is supplied.

With the lock held, the driver reinstalls the same signed commit. It checks
a separate shared lock request for denial before launching 3.0.4. The
signed process sees the original file under its own XDG runtime.

- With `observer=inotify`, a directory watch runs from before launch until
  after normal Quit. The locked launch must attempt an open, with no
  content access or write to the configuration. Both unlocked launches
  must read it. A queue overflow or loss of the watch fails the run.
- If adding the watch returns `ENOSPC` (28), `observer=desktop` records
  the error without changing the host's limits. The signed editor must
  display its configuration load failure and fallback to default values.
  The observer reads the footer with the existing Tesseract fixture and
  saves `blocked-footer.png`. Successful scans establish that the unlocked
  launches loaded the configured source. This case records the application
  outcome only. It cannot count open or read events.

Both observations require zero requests to the original peer and no
reconciliation during the locked launch. Before and after every launch the
driver checks device, inode, link count, mode, size, nanosecond mtime and
ctime against the original YAML. It compares its SHA-256 digest after every
Quit and checks the database family by identity and SHA-256 across the
locked launch. It releases the model lock or stops the Rust watcher through
stdin. A third signed start must read the same YAML and reconcile the
empty source again. All three launches must exit normally without uploads.

Check `legacyReentry` and the three `desktopSessions` in `result.json`.
Keep `inputs.json`, `source.zip` and the launch logs with that result.
The separate unit tests use simulated events. A model result alone cannot
establish writer exclusion by a product binary. The trial observes cold
startup and Quit. It does not exercise a previously loaded draft, an
explicit Save over the donor or arbitrary readers which ignore flock.
