"""Verify shallow and recursive coverage of a library-only upload folder in the ordinary Windows editor."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import threading
from http.server import ThreadingHTTPServer
from contextlib import closing

HERE = Path(__file__).resolve().parent


def desktop(gui, worker, area, expected):
    profile, folder, receipts = (area / n for n in ("profile", "new watch folder", "receipts"))
    nested = folder / "Nested"
    nested.mkdir(parents=True)
    receipts.mkdir()
    fixture = runpy.run_path(str(HERE / "worker_flow.py"))
    samples = {"initial-root", "initial-nested", "initial-fence", "recursive-nested", "reopened-nested"}

    class Uploads(list):
        def append(self, body):
            name = body.decode("ascii")
            assert name in samples
            super().append(name)
            (receipts / name).write_bytes(body)

    class Peer(fixture["Peer"]):
        def respond(self, code, data):
            if self.path == "/api/assets" and code == 201:
                data = {"id": self.server.uploads[-1]}
            return super().respond(code, data)

    def describe():
        return json.loads(subprocess.check_output([worker, "--profile", profile, "describe"], timeout=25))

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.uploads, peer.rejected_key_requests = Uploads(), 0
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            describe()
            config = profile / "active/config.yaml"
            config.write_text(f"""immich:
  serverApiUrl: http://127.0.0.1:{peer.server_port}/api
  apiKey: {fixture['KEY']}
  allowInsecureHttp: true
watch:
  sources: []
  batchIntervalSeconds: 1
localization:
  language: en
""", encoding="utf-8")
            original = describe()
            assert original["hasApiKey"] and not original["sources"]
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile),
                       IFW_TEST_FOLDER=str(folder), IFW_TEST_RECEIPTS=str(receipts), IFW_TEST_DEFAULT=expected)
            script = (runpy.run_path(str(HERE / "windows_editor.py"))["EDITOR_HOST"]
                      + (HERE / "launch_controls.ps1").read_text(encoding="ascii")
                      + (HERE / "windows_folder_default.ps1").read_text(encoding="ascii"))
            run = runpy.run_path(str(HERE / "windows_guest.py"))["run_ps"]
            ui = run(script, env=env, timeout=160)
            if expected == "fixed":
                ui["secondStart"] = run(script, env=dict(env, IFW_REOPEN_SCOPE="yes"), timeout=90)
                assert ui["secondStart"]["editorPid"] != ui["editorPid"]
                assert ui["secondStart"]["watcherPid"] not in ui["watcherPids"]
            source, = describe()["sources"]
            assert source["path"] == str(folder) and source["mode"] == "uploadNew" and source["includeSubdirectories"]
            assert source["albumName"] == ""
        finally:
            peer.shutdown()
            server.join()
        before = ui["initialPosts"]
        wanted = {"initial-root", "initial-fence"}
        if expected == "old":
            wanted.add("initial-nested")
        assert set(before) == wanted and len(before) == len(wanted)
        total = wanted | ({"recursive-nested", "reopened-nested"} if expected == "fixed" else set())
        assert set(peer.uploads) == total and len(peer.uploads) == len(total)
        files = [folder / "initial-root.jpg", folder / "initial-fence.jpg", nested / "initial-nested.jpg"]
        if expected == "fixed":
            files.extend([nested / "recursive-nested.jpg", nested / "reopened-nested.jpg"])
        assert all(f.read_bytes() == f.stem.encode("ascii") for f in files)
        database = profile / "active/sync-state.db"
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            mapped = sorted(Path(row[0]).as_posix() for row in db.execute("SELECT relative_path FROM sync_entries"))
        assert mapped == sorted(f.relative_to(folder).as_posix() for f in files if f.stem in total), mapped
        return dict(ui, reopenedMode=source["mode"], reopenedRecursive=source["includeSubdirectories"], savedAlbum=source["albumName"],
                    postedSamples=peer.uploads, mappedFiles=mapped, savedYamlSha256=hashlib.sha256(config.read_bytes()).hexdigest())
