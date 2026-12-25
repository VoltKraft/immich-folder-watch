"""Stop and resume a watched uploadNew folder after reordering extensions in the GNOME editor."""
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import subprocess
import threading

from gnome_logs import invoke
from worker_flow import KEY


def verify(app, exe, profile, media, server, url, expected, output, ui):
    fixed = expected == "recover"
    server.receipts, server.reject = [], threading.Event()

    def mappings():
        db_uri = (profile / "active/sync-state.db").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(db_uri, uri=True)) as db:
            return dict(db.execute("SELECT relative_path,asset_id FROM sync_entries"))
    def edited_order(wanted):
        source, = invoke(exe, profile, "describe")["sources"]
        assert source["extensions"] == wanted and source["mode"] == "uploadNew", source
        return source["extensions"]
    def settle(count):
        ui.control(f'0 uploaded  ·  0 downloaded  ·  {count} unchanged  ·  0 pending', ('label',), prefix=True)
    def stop():
        ui.click("Stop watching")
        ui.control("Watching stopped", ("label",))
        assert ui.worker_pid() is None
    def start():
        ui.click("Start watching")
        return ui.wait(ui.worker_pid, "native Rust watcher after Start")
    def photo(name):
        body = f"synthetic {name} original".encode()
        path = media / name
        path.write_bytes(body)
        return body, path.stat().st_ino

    baseline, _ = photo("baseline.jpg")
    ui.type_field("Local folder", str(media))
    ui.open_filters()
    ui.edit_list("File extensions", ".png; .jpg")
    ui.click("Connection")
    ui.type_field("Immich API URL", url)
    ui.type_field("API key", KEY)
    ui.click("Allow an unencrypted HTTP connection")
    ui.click("Save changes")
    ui.control("Configuration saved", ("label",))
    before = edited_order([".png", ".jpg"])
    ui.click("Overview")
    first = start()
    settle(1)
    server.reject.set()
    waiting, waiting_id = photo("queue.png")
    ui.wait(lambda: (503, waiting) in server.receipts, "previously refused upload of observed original", 40)
    stop()
    ui.snapshot("stoppedWithQueuedPhoto")
    assert not mappings() and not server.uploads
    offline, _ = photo("offline.jpg")
    ui.click("Folders")
    ui.open_filters()
    ui.edit_list("File extensions", ".jpg; .png")
    ui.click("Connection")
    ui.click("Save and apply")
    ui.control("Connection verified and configuration applied", ("label",))
    after = edited_order([".jpg", ".png"])
    ui.snapshot("savedFilterOrder")
    server.reject.clear()
    ui.click("Overview")
    second = start()
    assert first != second
    if fixed:
        ui.wait(lambda: mappings() == {"queue.png": hashlib.sha256(waiting).hexdigest()},
                "first queued upload mapping after reordering the filter", 40)
    else:
        settle(3)
    later, _ = photo("later.jpg")
    expected = {"queue.png": waiting, "later.jpg": later} if fixed else {"later.jpg": later}
    expected_bodies = list(expected.values())
    wanted = {name: hashlib.sha256(body).hexdigest() for name, body in expected.items()}
    ui.wait(lambda: mappings() == wanted, "successful committed mappings after recovery", 40)
    assert server.uploads == expected_bodies and baseline not in server.uploads and offline not in server.uploads
    assert (media / "queue.png").stat().st_ino == waiting_id
    ui.snapshot("resumedOverview")
    ui.click("Quit")
    assert app.wait(timeout=12) == 0
    again = ui.relaunch()
    third = ui.wait(ui.worker_pid, "watcher after a separate GNOME editor launch")
    assert third not in (first, second)
    settle(4)
    assert edited_order(after) == after and mappings() == wanted and server.uploads == expected_bodies
    ui.click("Quit")
    assert again.wait(timeout=12) == 0
    result = {"gnome": subprocess.check_output(["gnome-shell", "--version"], text=True).strip(),
              "protocol": os.environ["XDG_SESSION_TYPE"], "sourceRevision": exe.with_name("REVISION.txt").read_text().strip(),
              "firstOrder": before, "savedOrder": after, "watcherPids": [first, second, third], "queuedFileId": waiting_id,
              "refused": [body.decode() for _, body in server.receipts], "serverOriginals": [body.decode() for body in server.uploads],
              "mappingsAfterRelaunch": mappings(), "recoveredQueuedFile": waiting in server.uploads,
              "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, exe.with_name("immich-folder-watch-worker"))}}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
