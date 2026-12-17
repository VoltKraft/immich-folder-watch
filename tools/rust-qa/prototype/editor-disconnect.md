# Editor pipe loss during an upload

[editor_disconnect.py](editor_disconnect.py) checks whether an ordinary
worker can save a late `uploadNew` arrival after the editor disappears.
It uses the [Stop observer's](connection_stop.py) loopback ping and four
independent temporary profiles. Each runs the desktop's watch arguments
against three generated PNGs. No editor or real account is required.

## Linux x64

Use Python 3.11 or newer and Bubblewrap with private user and network
namespaces. Set `package` to the extracted directory containing the worker
and its original `REVISION.txt`. Select a new `out` directory for each run.

```sh
set -eu
qa="$PWD/tools/rust-qa/prototype"
worker="$package/immich-folder-watch-worker"
python3 -B "$qa/test_editor_disconnect.py"
mkdir -m 700 "$out"
sha256sum "$worker" "$package/REVISION.txt" "$qa/editor_disconnect.py" \
  "$qa/connection_stop.py" "$qa/connection_status.py" > "$out/inputs.sha256"
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --setenv HOME /tmp --setenv LANG C.UTF-8 --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --dir /run --dir /var \
  --ro-bind "$qa" /qa --ro-bind "$package" /package --chdir /tmp \
  -- python3 -B /qa/editor_disconnect.py /package/immich-folder-watch-worker \
  > "$out/result.json" 2> "$out/attempt.log"
```

In an already isolated guest, use `python3 -B editor_disconnect.py WORKER`
with the same sibling Python files. The optional `--output FILE` creates a
new JSON file. Keep assertions enabled.

## Read the four observations

1. The worker must ignore `existing.png` on its first inventory. The
   observer waits until the inventory has no pending files and releases
   its read thread before the next request.
2. The peer holds the reply after receiving the complete `held.png`.
   Only then does the observer create `late.png`. Both files remain in
   place. The peer compares the original multipart bytes with each PNG.
3. In `stdinOnly` the observer closes the command pipe and keeps the
   return pipe open. In `bothPipes` it closes the return pipe first.
   The ping socket must close while the worker is still alive and the
   database has neither a transfer row nor an account clock. The peer
   then acknowledges the held upload.
4. Repeat with a regular file temporarily occupying the private activity
   directory name. In `logControl` require the diagnostic on stderr with
   only stdin closed. In `allPipes` close stdin, stdout and stderr. Check
   the marker bytes and restore the original directory before restarting.
5. Compare `afterExit`, `firstRestart` and `secondRestart`. The two
   restarts are fresh `scan` processes using the same profile. Expect
   one mapping at exit, exactly one late upload on the first scan and
   zero uploads on the next. The first mapping must keep its row and
   asset IDs. The clock must advance once and remain unchanged.

Exit zero requires all four observations to pass. If a completed comparison
returns one, retain the JSON and check the control first. A failed
control, a timeout or missing JSON prevents a conclusion about the effect
of a closed return pipe. A successful control followed by a missing late
upload isolates a difference in the two shutdown paths. A worker exit
error alone does not establish a missed upload.

This exercise covers an editor disconnect while the worker can still run.
The final case also loses the diagnostic pipe. Actual operating
system sign-out during a transfer requires a separate disposable desktop
session with an observer that survives the session change.
