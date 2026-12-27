# Editor pipe loss during an upload

[editor_disconnect.py](editor_disconnect.py) checks whether an ordinary
worker can save a late `uploadNew` arrival after the editor disappears.
It uses the [Stop observer's](connection_stop.py) loopback ping and four
independent temporary profiles. Each runs the desktop's watch arguments
against three generated PNGs. No editor or real account is required.

## Linux x64

Use Python 3.11 or newer and Bubblewrap with private user and network
namespaces. Include the system CA bundle in the guest. The worker
initializes the platform trust store even for the local HTTP peer.
An empty store can stop HTTP setup before the first inventory.
Set `package` to the extracted directory containing the worker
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

## Linux x64 Stop after a committed upload

[editor_stop_boundary.py](editor_stop_boundary.py) exercises the interval
between committing the first mapping and delivering the final scan report.
Run it with Python 3.11 or newer, assertions enabled, local loopback, Linux
pidfds and access to the child process's `/proc` entries. The observer uses
four fresh private profiles and the same three generated PNGs as the
disconnect trial. It reads the journal slots with the
[logout observer](flatpak/login-guest/end_guest.py).

For an extracted package, run the [Linux x64](#linux-x64) Bubblewrap command
with `/qa/editor_stop_boundary.py` in place of `/qa/editor_disconnect.py`
and a separate output directory. Keep the whole QA tree mounted read-only.
The worker's sibling `REVISION.txt` supplies the full package commit.

For a development build, start in a clean, isolated Linux x64 checkout.
Use the worker just built by the [Cloud test command](../../../docs/rust/codex-cloud.md#run-checks).
Choose a new directory for the evidence and use a temporary filesystem
that supports the worker's file identity checks. On OverlayFS a private
tmpfs such as `/dev/shm` may be needed for `TMPDIR`.

```sh
set -eu
qa=tools/rust-qa/prototype
worker=artifacts/rust/codex-cloud/worker/debug/immich-folder-watch-worker
out=artifacts/rust/codex-cloud/stop-01
python3 -B "$qa/test_editor_stop_boundary.py"
mkdir -m 700 "$out"
python3 -IB "$qa/editor_stop_boundary.py" "$worker" --revision "$(git rev-parse HEAD)" \
  > "$out/result.json" 2> "$out/attempt.log"
```

Record the exit code and JSON, including the worker and script digests.
`revisionSource=argument` identifies an operator-supplied commit for a
development build. A conflicting package revision is rejected.

1. In all four cases, close stdin and verify that the ping closes while
   `held.png` is still awaiting a reply. The worker must be alive with no
   saved mapping or account clock at that point.
2. In `normal`, allow the summary to pass. In `drain` and `term`, leave
   exactly 18 bytes free in a one-page stdout pipe before accepting the
   request. Require the exact transfer-end line, a blocked write and the
   committed first mapping and clock. Drain the pipe for `drain`. For
   `term`, send SIGTERM through the worker child's pidfd and wait for its
   signal exit before reading the pipe. Repeat in `full` with no space for
   the transfer-end event. The entire pipe must contain observer padding.
   Verify the committed mapping and clock while the worker is still
   blocked, then terminate it by pidfd as in `term`.
3. Check that the newest valid journal slot contains `late.png` with its
   original directory and file stamp. On two fresh starts expect uploads
   `[1, 0]`, a stable first row and exactly one clock advance. Confirm that
   the final slot is empty and all originals are unchanged.

Exit 0 (`recovered`) requires all four cases. Exit 1 (`late-unmapped`)
requires successful controls and an empty journal with the late arrival
still absent after both restarts in `term`. Exit 2 with `target-missed`
means that the observer could not establish the interruption point.
Exit 3 (`invalid-trial`) or missing JSON prevents a conclusion. Record
unsupported sandbox features and repeat on native Linux. A desktop
[logout during upload](flatpak/login-guest/README.md#end-the-session-during-an-upload)
still needs its own observation.
