"""Check which albums receive originals from newly configured Windows upload folders."""
import hashlib
import os
from pathlib import Path
import runpy
import sqlite3
from contextlib import closing

HERE = Path(__file__).resolve().parent


def desktop(gui, worker, area, expected):
    fixture = runpy.run_path(str(HERE / "overlapping_uploads.py"))
    runner = runpy.run_path(str(HERE / "windows_guest.py"))["run_ps"]
    script = (runpy.run_path(str(HERE / "windows_editor.py"))["EDITOR_HOST"]
              + (HERE / "launch_controls.ps1").read_text(encoding="ascii")
              + (HERE / "windows_source_album.ps1").read_text(encoding="ascii"))
    first_name, custom_name = "Travel Camera", "Family archive"
    # This isolated peer exposes two pre-existing albums with distinct HTTP route IDs.
    fixture["ALBUMS"].update(parent=first_name, child=custom_name)
    cases = {"suggested": first_name if expected == "fixed" else "", "custom": custom_name, "cleared": "", "sync": ""}
    observations = {}
    for case, album in cases.items():
        profile, camera, selected = (area / case / name for name in ("profile", first_name, "Second camera"))
        camera.mkdir(parents=True)
        selected.mkdir()
        with fixture["serving"](desktop_checks=True) as peer:
            call = fixture["call"]
            draft = call(worker, profile, "describe")
            assert not draft["sources"]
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
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile), IFW_ALBUM_CASE=case,
                       IFW_CAMERA_PATH=str(camera), IFW_ALBUM_FOLDER=str(selected), IFW_ALBUM_EXPECT=album,
                       IFW_ALBUM_SUGGESTION=first_name if expected == "fixed" else "", IFW_ALBUM_CUSTOM=custom_name)
            edited = runner(script, env=dict(env, IFW_ALBUM_PHASE="edit"), timeout=130)
            source, = call(worker, profile, "describe")["sources"]
            assert source["path"] == str(selected) and source["mode"] == "uploadNew" and source["albumName"] == album, source
            saved = config.read_bytes()
            assert not peer.posts and not peer.puts
            photo = selected / (case + ".jpg")
            body = ("original Windows album trial " + case).encode("ascii")
            peer.originals[photo.name] = body
            opened = runner(script, env=dict(env, IFW_ALBUM_PHASE="reopen", IFW_ALBUM_FILE=str(photo),
                                              IFW_ALBUM_BYTES=body.decode("ascii")), timeout=110)
            assert edited["editorPid"] != opened["editorPid"] and opened["watcherPid"] > 0
            saved_state = call(worker, profile, "describe")
            assert saved_state["sources"] == [source] and saved_state["lastSuccessfulSync"]
            database = profile / "active/sync-state.db"
            def read_history():
                with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                    db.row_factory = sqlite3.Row
                    return {name: [dict(row) for row in db.execute("SELECT rowid, * FROM " + name)]
                            for name in ("sync_entries", "sync_account_status")}
            original_id = photo.stat().st_ino
            history = read_history()
            clock = saved_state["lastSuccessfulSync"]
            final = runner(script, env=dict(env, IFW_ALBUM_PHASE="after-upload", IFW_ALBUM_CLOCK=clock), timeout=80)
            assert final["editorPid"] not in (opened["editorPid"], edited["editorPid"]) and final["watcherPid"] != opened["watcherPid"]
            assert photo.read_bytes() == body and photo.stat().st_ino == original_id and config.read_bytes() == saved
            stopped = call(worker, profile, "describe")
            assert stopped["sources"] == [source] and stopped["lastSuccessfulSync"] == clock and read_history() == history
            rows = fixture["rows"](database)
            wanted = [(album, photo.name)] if album else []
            assert peer.posts == [photo.name] and peer.puts == wanted and not peer.unexpected, (peer.posts, peer.puts, peer.unexpected)
            assert rows == [(selected.name.lower(), photo.name, album, "id-" + photo.name)], rows
            observations[case] = dict(edited=edited, reopened=opened, afterUpload=final, clock=clock, history=history,
                                      savedAlbum=source["albumName"],
                                      savedMode=source["mode"], savedYamlSha256=hashlib.sha256(saved).hexdigest(),
                                      uploads=peer.posts, albumPuts=peer.puts, rows=rows,
                                      originalSha256=hashlib.sha256(body).hexdigest(), ntfsId=photo.stat().st_ino)
    return observations
