"""Interrupt a Linux x64 album-recovery move and verify the restarted worker."""
import argparse
from contextlib import closing
from datetime import datetime
from email import policy
from email.parser import BytesParser
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import runpy
import sqlite3
import subprocess
import tempfile
import time


trial = runpy.run_path(str(Path(__file__).with_name("cold_album_membership.py")))
ASSET, FIRST, SECOND = (trial[key] for key in ("ASSET", "FIRST", "SECOND"))
KEY = trial["album"]["KEY"]
RECOVERY = trial["album"]["RECOVERY"]
NEW_PHOTO = trial["PHOTO"][:2] + b"\xff\xfe\x00\x09NewFile" + trial["PHOTO"][2:]
NEW_ASSET = trial["CONTROL"]


class DuplicatePeer(trial["album"]["Peer"]):
    """Return the existing ID if the restarted worker resends the same photo."""

    def do_POST(self):
        if self.path != "/api/assets" or self.headers.get("x-api-key") != KEY:
            return super().do_POST()
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body())
        part, = [p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData"]
        body = part.get_payload(decode=True)
        digest = hashlib.sha256(body).hexdigest()
        self.server.mutations.append(["POST", self.path, digest])
        if getattr(self.server, "accept_new", False) and body == NEW_PHOTO and part.get_filename() == "photo.jpg":
            assert NEW_ASSET not in self.server.assets
            self.server.assets[NEW_ASSET] = dict(name="photo.jpg", bytes=body, albums=set(), trashed=False)
            return self.reply(201, {"id": NEW_ASSET, "status": "created"})
        if body != self.server.assets[ASSET]["bytes"] or part.get_filename() != "photo.jpg":
            return self.reply(400, {})
        return self.reply(200, {"id": ASSET, "status": "duplicate"})

    def do_PUT(self):
        if self.path != f"/api/albums/{FIRST}/assets" or self.headers.get("x-api-key") != KEY:
            return super().do_PUT()
        ids = json.loads(self.body()).get("ids")
        self.server.mutations.append(["PUT", self.path, ids])
        if ids not in ([ASSET], [NEW_ASSET]) or ids[0] not in self.server.assets:
            return self.reply(400, {})
        self.server.assets[ids[0]]["albums"].add(FIRST)
        return self.reply(200, [{"id": ids[0], "success": True}])


def interrupt(root, argv, env, *, after_move=False, journal_after_rename=None, at_database_sync=False):
    # Both breakpoints apply only to this fixture's own child and filenames.
    # Finish the matching libc rename to leave the moved original on disk.
    if journal_after_rename:
        filename, database = journal_after_rename
        assert filename in ('photo.jpg', 'remote-original.png') and database.is_absolute()
        sync_path = str(database) if at_database_sync else str(database) + '-journal'
        marker = ('Reached database sync after the local move' if at_database_sync
                  else 'Reached rollback journal sync after the local move')
        stop = [f'break renameat2 if $_streq((char *) $rsi, "{filename}") && $_streq((char *) $rcx, "{filename}")',
                'run', 'finish', 'if (int)$rax != 0', 'quit 1', 'end',
                'catch syscall fsync fdatasync', 'commands', 'silent', 'python',
                'import os',
                'fd = int(gdb.parse_and_eval("$rdi"))',
                'name = os.readlink(f"/proc/{gdb.selected_inferior().pid}/fd/{fd}")',
                f'gdb.set_convenience_variable("matched_sync", int(name == {sync_path!r}))',
                'end', 'if !$matched_sync', 'continue', 'end', 'end', 'continue',
                f'printf "{marker}\\n"']
        expected = marker
    elif after_move:
        marker = 'Returned from rename of photo.jpg'
        stop = ['break renameat2 if $_streq((char *) $rsi, "photo.jpg") && $_streq((char *) $rcx, "photo.jpg")',
                'run', 'finish', 'printf "Returned from rename of photo.jpg: %d\\n", (int) $rax']
        expected = marker + ': 0'
    else:
        marker = 'Stopped before mkdirat'
        stop = [f'break mkdirat if $_streq((char *) $rsi, "{RECOVERY}")', 'run',
                'printf "Stopped before mkdirat: %s\\n", (char *) $rsi']
        expected = f'{marker}: {RECOVERY}'
    debugger = root / "interrupt.gdb"
    debugger.write_text("\n".join([
        "set confirm off", "set pagination off", "set debuginfod enabled off", "set auto-load off",
        "set startup-with-shell off", "set breakpoint pending on", "set language c",
        *stop, "kill", "quit", "",
    ]), encoding="ascii")
    proc = subprocess.run(["gdb", "-q", "-nx", "-nh", "-batch", "-x", debugger, "--args", *argv, "scan"],
                          env=dict(env, LC_ALL="C", DEBUGINFOD_URLS=""), cwd=root, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=60)
    lines = proc.stdout.splitlines()
    assert proc.returncode == 0 and expected in lines, (proc.stdout, proc.stderr)
    assert any("Inferior" in line and "killed" in line for line in lines), lines
    return [line for line in lines if "Breakpoint" in line or marker in line or "killed" in line]


def scan(argv, env, root, peer, *, retain=False, allow_download=False):
    proc = subprocess.run([*argv, "scan"], env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=90)
    assert proc.returncode == int(retain), (proc.returncode, proc.stdout, proc.stderr)
    report = json.loads(proc.stdout)
    if retain:
        assert report["failed"] and any("photo.jpg" in err for err in report["errors"]), report
    else:
        assert not report["pending"] and not report["failed"], report
        assert report["downloaded"] <= int(allow_download), report
    return dict(report=report, state=trial["snapshot"](root), mutations=list(peer.mutations),
                memberships=sorted(peer.assets[ASSET]["albums"]), originalRequests=list(peer.originals))


def wait_for_expiry(root):
    path = root / 'profile/active/sync-state.db'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        value, = db.execute('SELECT tombstone_expires_at_utc FROM sync_entries WHERE source_path = ?',
                            (str(root / 'first'),)).fetchone()
    now = time.time()
    until = datetime.fromisoformat(value).timestamp() if value else now + 120
    assert 0 < until - now <= 121
    time.sleep(until - now + 0.1)
    return dict(storedExpiry=value, seconds=time.time()-now)


def restored_after_rename(argv, env, root, peer, before, edited):
    """Keep edits in recovery when Immich restores the membership during downtime."""
    first = scan(argv, env, root, peer, allow_download=True)
    if first["state"]["local"] is None:
        expiry = wait_for_expiry(root)
        settled = scan(argv, env, root, peer, allow_download=True)
    else:
        expiry = None
        settled = first
    again = scan(argv, env, root, peer)
    for step in (first, settled, again):
        state = step["state"]
        assert state["recovery"] == edited and state["survivor"] == before["survivor"]
        assert state["mappings"]["second"] == before["mappings"]["second"]
        assert not step["report"]["uploaded"] and not step["mutations"] and set(step["memberships"]) == {FIRST, SECOND}
    downloaded = settled["state"]["local"]
    assert downloaded["sha256"] == before["local"]["sha256"] and downloaded["fileId"] != edited["fileId"]
    assert settled["state"]["mappings"]["first"]["id"] == ASSET and settled["state"]["mappings"]["first"]["status"] == 0
    assert settled["report"]["downloaded"] == 1 and again["state"] == settled["state"]
    assert settled["originalRequests"] == again["originalRequests"]
    return dict(nextStart=first, expiry=expiry, afterRestoredMembership=settled, secondStart=again)


def new_file_at_vacated_name(argv, env, root, peer, before):
    # Complete the interrupted move before adding a genuinely new local photo.
    recovered = scan(argv, env, root, peer)
    assert recovered["state"]["local"] is None and recovered["state"]["recovery"] == before["local"]
    assert recovered["memberships"] == [SECOND] and not recovered["mutations"]
    expiry = wait_for_expiry(root)
    local = root / "first/photo.jpg"
    local.write_bytes(NEW_PHOTO)
    added = trial["fingerprint"](local)
    assert added["fileId"] != before["local"]["fileId"]
    peer.accept_new = True
    resumed = scan(argv, env, root, peer)
    again = scan(argv, env, root, peer)
    expected = [["POST", "/api/assets", added["sha256"]], ["PUT", f"/api/albums/{FIRST}/assets", [NEW_ASSET]]]
    for step in (resumed, again):
        state = step["state"]
        assert state["local"] == added and state["recovery"] == before["local"]
        assert state["survivor"] == before["survivor"] and state["mappings"]["second"] == before["mappings"]["second"]
        assert state["mappings"]["first"]["id"] == NEW_ASSET and state["mappings"]["first"]["status"] == 0
        assert step["mutations"] == expected and step["memberships"] == [SECOND]
    assert peer.assets[NEW_ASSET]["albums"] == {FIRST} and peer.assets[NEW_ASSET]["bytes"] == NEW_PHOTO
    assert resumed["report"]["uploaded"] == 1 and again["report"]["uploaded"] == 0 and again["state"] == resumed["state"]
    return dict(nextStart=recovered, expiry=expiry, afterNewLocalFile=resumed, secondStart=again)


def check_flush_failures(argv, env, root, peer):
    """Reject the same interrupted move on each directory barrier in turn."""
    source = Path(__file__).resolve().parent / "shipping-handover/import_flush.c"
    probe = root / "flush.so"
    subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", probe, source], check=True)
    photo, = (root / "first" / RECOVERY).glob("*/photo.jpg")
    expected = trial["snapshot"](root)
    assert expected["mappings"]["first"]["status"] == 0
    failures = {}
    for label, directory in zip(("generation", "area", "parent"), photo.parents[:3], strict=True):
        injected = dict(env, LD_PRELOAD=str(probe), LC_ALL="C", IFW_TEST_FLUSH_DIRECTORY=str(directory),
                        IFW_TEST_FLUSH_WITNESS=str(photo))
        proc = subprocess.run([*argv, "scan"], env=injected, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=90)
        assert proc.returncode == 1, (label, proc.returncode, proc.stdout, proc.stderr)
        report = json.loads(proc.stdout)
        assert report["failed"] == 1 and not report["uploaded"] and not report["downloaded"], report
        assert len(report["errors"]) == 1 and report["errors"][0].endswith(
            "photo.jpg: inspect the original name and its album recovery folder after the move (input/output error)"
        ), report
        assert trial["snapshot"](root) == expected, label
        assert peer.assets[ASSET]["albums"] == {SECOND} and not peer.mutations
        failures[label] = report["errors"]
    return dict(observerSha256=hashlib.sha256(probe.read_bytes()).hexdigest(), failures=failures, retained=expected)


def compare(worker, root, previous, *, producer=None, after_move=False, expire=False, retain=False, change=None,
            without_membership_record=False, check_flush=False):
    with trial["receiver"](DuplicatePeer) as peer:
        argv, env = trial["prepare"](producer or worker, root, peer)
        initial = trial["start"](argv, env, lambda r: r["downloaded"] == 2 and not r["failed"])
        before = trial["snapshot"](root)
        assert before["local"]["sha256"] == before["survivor"]["sha256"] == hashlib.sha256(trial["PHOTO"]).hexdigest()
        assert before["local"]["fileId"] != before["survivor"]["fileId"] and before["recovery"] is None
        assert all(row["id"] == ASSET and row["status"] == 0 for row in before["mappings"].values())
        peer.assets[ASSET]["albums"].remove(FIRST)
        trace = interrupt(root, argv, env, after_move=after_move)
        cut = trial["snapshot"](root)
        assert cut["clock"] == before["clock"]
        present, absent = ("recovery", "local") if after_move else ("local", "recovery")
        assert cut[present] == before["local"] and cut[absent] is None
        assert cut["survivor"] == before["survivor"] and cut["mappings"]["second"] == before["mappings"]["second"]
        assert peer.assets[ASSET]["albums"] == {SECOND} and not peer.mutations
        expected_local = before["local"]
        if change == "replacement":
            local = root / "first/photo.jpg"
            original = root / "original-outside.jpg"
            old_stat = local.stat()
            local.rename(original)
            local.write_bytes(original.read_bytes())
            os.utime(local, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
            expected_local = trial["fingerprint"](local)
            assert expected_local["fileId"] != before["local"]["fileId"]
            assert expected_local["mtimeNs"] == before["local"]["mtimeNs"]
            retain = True
        elif change == "restored-membership":
            peer.assets[ASSET]["albums"].add(FIRST)
        elif change in ("recovery-edit", "return-after-move"):
            recovered, = (root / "first" / RECOVERY).glob("*/photo.jpg")
            with recovered.open("ab") as original:
                original.write(b"preserve this edit in recovery")
            edited = trial["fingerprint"](recovered)
            assert edited["fileId"] == before["local"]["fileId"] and edited["sha256"] != before["local"]["sha256"]
        if change == "return-after-move":
            peer.assets[ASSET]["albums"].add(FIRST)
            results = restored_after_rename([str(worker), *argv[1:]], env, root, peer, before, edited)
            return dict(change=change, trace=trace, before=before, afterKill=cut, editedRecovery=edited, **results)
        if change == "new-at-vacated-name":
            results = new_file_at_vacated_name([str(worker), *argv[1:]], env, root, peer, before)
            return dict(change=change, trace=trace, before=before, afterKill=cut, **results)
        removed_record = None
        if without_membership_record:
            record, = (root / "profile").glob("album-members-*.pending")
            contents = record.read_bytes()
            assert contents.startswith(b"IFWMEM01") and not record.is_symlink()
            removed_record = dict(name=record.name, sha256=hashlib.sha256(contents).hexdigest())
            record.unlink()
        downtime = wait_for_expiry(root) if expire else None
        argv = [str(worker), *argv[1:]]
        flushes = check_flush_failures(argv, env, root, peer) if check_flush else None
        first = scan(argv, env, root, peer, retain=retain)
        state = first["state"]
        assert state["survivor"] == before["survivor"] and state["mappings"]["second"] == before["mappings"]["second"]
        if previous:
            assert cut["mappings"]["first"]["status"] == 1
            assert state["local"] == before["local"] and state["recovery"] is None and state["clock"] != before["clock"]
            assert state["mappings"]["first"]["id"] == ASSET and state["mappings"]["first"]["status"] == 0
            assert first["report"]["uploaded"] == 1 and set(first["memberships"]) == {FIRST, SECOND}
            assert first["mutations"] == [["POST", "/api/assets", before["local"]["sha256"]],
                                          ["PUT", f"/api/albums/{FIRST}/assets", [ASSET]]]
        elif retain or change == "restored-membership":
            assert state["local"] == expected_local and state["recovery"] is None and state["clock"] == before["clock"]
            assert first["report"]["uploaded"] == first["report"]["downloaded"] == 0
            expected_albums = {FIRST, SECOND} if change == "restored-membership" else {SECOND}
            assert set(first["memberships"]) == expected_albums and not first["mutations"]
            if change == "replacement":
                assert trial["fingerprint"](root / "original-outside.jpg") == before["local"]
            if change == "restored-membership":
                assert state["mappings"]["first"] == before["mappings"]["first"]
        else:
            assert state["local"] is None and state["recovery"] == (edited if change == "recovery-edit" else before["local"]), (
                "The first restart did not move the original file into recovery", first)
            assert state["clock"] == before["clock"]
            record = state["mappings"].get("first")
            assert record is None or (record["id"] == ASSET and record["status"] == 1)
            if check_flush:
                assert record and record["rowId"] == before["mappings"]["first"]["rowId"]
            assert first["report"]["uploaded"] == 0 and first["memberships"] == [SECOND] and not first["mutations"]
        again = scan(argv, env, root, peer, retain=retain)
        assert again["state"] == state and again["report"]["uploaded"] == 0
        assert again["memberships"] == first["memberships"] and again["mutations"] == first["mutations"]
        if not retain:
            assert again["originalRequests"] == first["originalRequests"]
        assert not peer.assets[ASSET]["trashed"] and peer.assets[ASSET]["bytes"] == trial["PHOTO"]
        return dict(previous=previous, afterMove=after_move, downtime=downtime, retained=retain, change=change,
                    removedMembershipRecord=removed_record, recoveryFlushes=flushes,
                    producer=trial["worker_identity"](producer or worker), assetId=ASSET, firstAlbumId=FIRST, survivorAlbumId=SECOND,
                    trace=trace, before=before, initial=initial, afterKill=cut, nextStart=first, secondStart=again)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--previous", action="store_true", help="require the old duplicate upload and reassignment")
    parser.add_argument("--after-move", action="store_true", help="stop as the recovery rename returns successfully")
    parser.add_argument("--check-flush", action="store_true",
                        help="fail each recovery directory fsync in turn before two successful restarts (requires cc)")
    parser.add_argument("--wait-expiry", action="store_true", help="let the 120-second tombstone interval elapse before restart")
    parser.add_argument("--upgrade-from", type=Path, help="perform the scan that is interrupted with this older packaged worker")
    parser.add_argument("--expect-retained", action="store_true", help="require a visible refusal for an ambiguous older mapping")
    parser.add_argument("--without-membership-record", action="store_true",
                        help="remove the old worker's observed membership from this disposable upgrade profile")
    parser.add_argument("--change", choices=("replacement", "restored-membership", "recovery-edit", "return-after-move", "new-at-vacated-name"),
                        help="replace the local file, restore its album membership, or edit the relocated file while stopped")
    parser.add_argument("--temp-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("this debugger observation requires native Linux x64")
    if args.previous and (args.upgrade_from or args.after_move or args.change) or args.expect_retained and (not args.upgrade_from or args.after_move):
        parser.error("Use --previous for a pre-move failure and --expect-retained only for a pre-move upgrade.")
    if args.without_membership_record and (not args.expect_retained or args.change):
        parser.error("--without-membership-record requires --upgrade-from and --expect-retained without another change.")
    if args.change and args.after_move != (args.change in ("recovery-edit", "return-after-move", "new-at-vacated-name")):
        parser.error("Use --after-move for editing the recovered file and a pre-move interruption for the other changes.")
    if args.check_flush and (not args.after_move or args.change not in (None, "recovery-edit") or args.wait_expiry):
        parser.error("--check-flush requires --after-move, optionally with --change recovery-edit, without --wait-expiry.")
    worker = args.worker.resolve(strict=True)
    producer = args.upgrade_from.resolve(strict=True) if args.upgrade_from else worker
    for binary in {worker, producer}:
        identity = trial["worker_identity"](binary)
        assert re.fullmatch(r"[a-f0-9]{40}", identity["sourceRevision"])
        manifest = (binary.parent / "SHA256SUMS").read_text(encoding="ascii").splitlines()
        assert f"{identity['workerSha256']}  {binary.name}" in manifest
        revision_digest = hashlib.sha256((binary.parent / "REVISION.txt").read_bytes()).hexdigest()
        assert f"{revision_digest}  REVISION.txt" in manifest
    with tempfile.TemporaryDirectory(prefix="ifw-album-interruption-", dir=args.temp_root) as tmp:
        result = compare(worker, Path(tmp).resolve(), args.previous, producer=producer, after_move=args.after_move,
                         expire=args.wait_expiry, retain=args.expect_retained, change=args.change,
                         without_membership_record=args.without_membership_record, check_flush=args.check_flush)
    args.output.write_text(json.dumps(dict(worker=trial["worker_identity"](worker), **result), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
