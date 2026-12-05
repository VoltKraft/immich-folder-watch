"""Verify Windows filter entry through the packaged editor, a loopback peer and SQLite."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import threading
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
ALLOWED = {"public.jpg", "Visible/keep.jpg"}
BLOCKED = {"private.jpg", "passport.jpg", "Hidden/nested.jpg", "Archive/nested.jpg"}
EXTRA = {"Visible/last.png", "still-allowed.jpeg"}
OTHER = {"Hidden/also-blocked.png", "other.gif"}


def desktop(gui, worker, area, expected):
    profile, folder = area / "profile", area / "synthetic photo folder"
    folder.mkdir(parents=True)
    originals = {}
    fixture = runpy.run_path(str(HERE / "worker_flow.py"))
    host = runpy.run_path(str(HERE / "windows_guest.py"))
    script = (runpy.run_path(str(HERE / "windows_editor.py"))["EDITOR_HOST"]
              + (HERE / "launch_controls.ps1").read_text(encoding="ascii")
              + (HERE / "windows_filter_entry.ps1").read_text(encoding="ascii"))

    def invoke(verb, draft=None):
        response = subprocess.run([worker, "--profile", profile, verb], input=json.dumps(draft) if draft else "",
                                  capture_output=True, encoding="utf-8", check=True, timeout=30)
        return json.loads(response.stdout)

    def launch(phase, count):
        env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile),
                   IFW_TEST_FOLDER=str(folder), IFW_FILTER_PHASE=phase, IFW_FILTER_COUNT=str(count))
        return host["run_ps"](script, env=env, timeout=120)

    def populate(names):
        for name in sorted(names):
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            body = hashlib.sha256(name.encode("ascii")).digest()
            path.write_bytes(body)
            originals[name] = (path.stat().st_ino, body)

    class Peer(fixture["Peer"]):
        def respond(self, code, data):
            if self.path == "/api/assets" and code == 201:
                data = {"id": hashlib.sha256(self.server.uploads[-1]).hexdigest()}
            return super().respond(code, data)

    def verify(names, posted):
        lookup = {body: name for name, (_, body) in originals.items()}
        sent = sorted(lookup[body] for body in posted)
        assert sent == sorted(names), sent
        database = profile / "active/sync-state.db"
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            mapped = {Path(p).as_posix(): asset for p, asset in db.execute("SELECT relative_path,asset_id FROM sync_entries")}
        assert mapped == {name: hashlib.sha256(originals[name][1]).hexdigest() for name in names}, mapped
        for name, (file_id, body) in originals.items():
            path = folder / name
            assert path.stat().st_ino == file_id and path.read_bytes() == body
        return {"posted": sent, "mapped": mapped}

    def settings():
        source, = invoke("describe")["sources"]
        return {key: source[key] for key in ("extensions", "excludeDirectories", "excludeFileNames")}

    fixed = expected == "fixed"
    wanted = {"extensions": [".jpg"], "excludeDirectories": ["Hidden", "Archive"] if fixed else ["Hidden,Archive"],
              "excludeFileNames": ["private.jpg", "passport.jpg"] if fixed else ["private.jpg;passport.jpg"]}
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            draft = invoke("describe")
            draft.update(serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                         apiKey=fixture["KEY"], batchIntervalSeconds=1,
                         sources=[{"path": str(folder), "mode": "uploadAll", "includeSubdirectories": True,
                                   "extensions": [".jpg"], "excludeDirectories": [], "excludeFileNames": []}])
            draft["localization"]["language"] = "en"
            invoke("save", draft)
            first = launch("exclusions", 0)
            initial = settings()
            assert initial == wanted, initial
            populate(ALLOWED | BLOCKED)
            admitted = ALLOWED if fixed else ALLOWED | BLOCKED
            second = launch("extensions" if fixed else "reopen", len(admitted))
            report = {"initialSource": initial, "initial": verify(admitted, peer.uploads),
                      "editors": [first, second]}
            if fixed:
                wanted["extensions"] = [".jpg", ".png", ".jpeg"]
                changed = settings()
                assert changed == wanted, changed
                populate(EXTRA | OTHER)
                config = profile / "active/config.yaml"
                before = config.read_bytes()
                report["editors"].append(launch("reopen", len(ALLOWED | EXTRA)))
                assert settings() == changed and config.read_bytes() == before
                report.update(savedSource=changed, reopened=verify(ALLOWED | EXTRA, peer.uploads),
                              savedYamlSha256=hashlib.sha256(before).hexdigest())
            assert len({ui["editorPid"] for ui in report["editors"]}) == len(report["editors"])
            report["originalFiles"] = {name: {"fileId": fid, "sha256": hashlib.sha256(body).hexdigest()}
                                       for name, (fid, body) in originals.items()}
            return report
        finally:
            peer.shutdown()
            server.join()
