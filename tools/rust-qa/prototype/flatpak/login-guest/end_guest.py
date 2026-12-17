"""Opt-in Fedora Live observer. Only the supervisor owns the synthetic loopback peer."""
import hashlib
import io
import json
from pathlib import Path
import time


def originals(folder, fixture):
    assert set(p.name for p in folder.iterdir()) == set(fixture.FILES)
    result = {}
    for name, body in fixture.FILES.items():
        path = folder/name
        assert path.is_file() and not path.is_symlink() and path.read_bytes() == body
        result[name] = dict(inode=path.stat().st_ino, sha256=hashlib.sha256(body).hexdigest())
    return result


def snapshot(profile, folder, fixture):
    rows, clocks = fixture.database(profile)
    # Only export fixed synthetic rows. All profile and process access runs as liveuser.
    assert len(rows) <= 2 and len(clocks) <= 1
    for row in rows:
        number, name, asset, size, status, direction = row
        assert number > 0 and asset == fixture.IDS[name] and size == len(fixture.FILES[name])
        assert status == direction == 0
    assert all(isinstance(clock, str) and len(clock) <= 40 and
               set(clock) <= set("0123456789-:.TZ+") for clock in clocks)
    return dict(rows=sorted(rows), clocks=clocks, originals=originals(folder, fixture),
                database=(profile/"active/sync-state.db").stat().st_ino)


def accessibility(trial):
    trial.command(["gdbus", "call", "--session", "--dest", "org.a11y.Bus", "--object-path", "/org/a11y/bus",
                   "--method", "org.freedesktop.DBus.Properties.Set", "org.a11y.Status", "IsEnabled", "<true>"])


def initial_scan(app, login, owner):
    """Observe the automatic launch without sending an activation or scan command."""
    accessibility(app.trial)
    application = app.activation.visible(login, app.BUILD["revision"])
    summary = "0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed"
    for text in ("Last scan", summary):
        node = login.control(text, ("label",), application=application)
        assert node.app.bus_name == application and node.get_name() == text
    assert login.images(app.PROFILE, app.BUILD, set(), None) == owner
    return summary


def observe(name, value, app):
    import editor_disconnect as fixture
    profile, folder, trial = app.PROFILE, app.PHOTO.parent, app.trial
    if name == "snapshot":
        return snapshot(profile, folder, fixture)
    import login_profiles as login
    from session import wait_for
    shell = app.running_shell()
    if name == "enable":
        assert not profile.exists() and not login.ENTRY.exists() and not trial.bus_names()
        trial.command(["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"])
        accessibility(trial)
        folder.mkdir(parents=True)
        (folder/fixture.EXISTING).write_bytes(fixture.FILES[fixture.EXISTING])
        port = int(value)
        assert 1024 <= port <= 65535
        draft = trial.installed_worker("describe")
        draft.update(serverUrl=f"http://127.0.0.1:{port}/api", allowInsecureHttp=True, apiKey=fixture.KEY,
                     batchIntervalSeconds=1, maxBatchSize=1, fileReadyTimeoutSeconds=5,
                     sources=[dict(path=str(folder), mode="uploadNew", albumName="", extensions=[".png"])])
        assert trial.installed_worker("save", draft)["sources"][0]["mode"] == "uploadNew"
        with login.editor("initial", profile, app.BUILD, root=app.HOME) as (application, owner):
            login.set_current(application, True)
        assert not trial.bus_names() and not login.rows(profile)
        return dict(shell=shell, editor=owner["editor"], worker=owner["worker"], entry=trial.sha(login.ENTRY),
                    database=owner["databaseInode"], empty=True)

    assert name in ("held-file", "late-file", "verify")
    assert login.entry()["arguments"][4:] == ["--portal-login"]
    owner = login.images(profile, app.BUILD, set(), None)
    assert b"--portal-login" in (Path("/proc")/str(owner["editor"])/"cmdline").read_bytes().split(b"\0")
    result = dict(shell=shell, editor=owner["editor"], worker=owner["worker"], entry=trial.sha(login.ENTRY),
                  database=owner["databaseInode"], portalLogin=True)
    if name == "held-file":
        result["baseline"] = initial_scan(app, login, owner)
    if name != "verify":
        assert not login.rows(profile)
        filename = fixture.FIRST if name == "held-file" else fixture.LATE
        with (folder/filename).open("xb") as file:
            file.write(fixture.FILES[filename])
        if name == "late-file":
            result["originals"] = originals(folder, fixture)
        return result

    wait_for(lambda: len(login.rows(profile)) == 2, 55, "Second mapping did not complete")
    login.send(owner["name"], "quit")
    login.wait_quit(owner)
    result["firstRestart"] = snapshot(profile, folder, fixture)
    report = trial.installed_worker("scan")
    result["scan"] = {k: report[k] for k in ("uploaded", "downloaded", "failed", "pending")}
    result["secondRestart"] = snapshot(profile, folder, fixture)
    return result


def track_permissions(peer, fixture):
    """Use the archived ping socket and upload parser only for real transfers."""
    from product_ime import READS, is_probe

    class Receiver(fixture.HeldUpload):
        def dispatch(self):
            if (self.headers.get_all("x-api-key") != [fixture.KEY] or "Transfer-Encoding" in self.headers
                    or len(self.headers.get_all("Content-Length", ["0"])) != 1):
                return self.refuse()
            length = self.headers.get("Content-Length", "0")
            if not length.isascii() or not length.isdecimal() or len(length) > 5 or int(length) >= 65536:
                return self.refuse()
            body = self.rfile.read(int(length))
            if len(body) != int(length):
                return self.refuse()
            route = f"{self.command} {self.path}"
            if route == "GET /api/server/ping" and not body:
                if peer.answer_ping.is_set():
                    self.reply(200, {"res": "pong"})
                    peer.answered.append(route)
                    return
                return super().do_GET()
            if route in READS and not body:
                return self.reply(200, json.loads(READS[route]))
            types = self.headers.get_all("Content-Type", [])
            if is_probe(route, body, types):
                peer.probes.append(route)
                if route == "POST /api/search/metadata":
                    return self.reply(200, {"assets": {"items": []}})
                return self.reply(400, {})
            if route == "POST /api/assets" and len(types) == 1 and body:
                # Replay the exact bytes for the candidate's existing observer.
                with io.BytesIO(body) as stream:
                    original, self.rfile = self.rfile, stream
                    try:
                        return super().do_POST()
                    finally:
                        self.rfile = original
            return self.refuse()

        def refuse(self):
            peer.refusals.append(self.command)
            return self.reply(403, {})

        do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = dispatch

    peer.probes, peer.refusals, peer.answered = [], [], []
    peer.RequestHandlerClass = Receiver


def access_report(peer):
    from product_ime import verify_peer
    report = dict(permissionProbes=peer.probes.copy(), unexpectedRequests=len(peer.refusals))
    verify_peer(report)
    return report


def hold_periodic_ping(boot, peer, prior):
    """Let the saved check and first monitor ping finish before observing Stop."""
    from product_ime import PROBES
    assert peer.answer_ping.is_set()
    boot.wait(lambda: len(peer.answered) >= 2 and len(peer.probes) >= prior + len(PROBES), 60)
    access_report(peer)
    assert not peer.ping_started.is_set() and not peer.ping_closed.is_set()
    peer.answer_ping.clear()
    assert peer.ping_started.wait(45) and not peer.ping_closed.is_set()
    return len(peer.answered)


def departed(boot, session, owner):
    boot.wait(lambda: session["Id"] not in boot.active()
              and all(not Path(f"/proc/{owner[k]}").exists() for k in ("shell", "editor", "worker")))
    assert not any(s.get("Class") == "user" and s.get("Seat") == "seat0" for s in boot.active().values())
    boot.marker("signed-out", session=session["Id"])


def release_after_logout(peer, boot, session, owner, fixture):
    assert peer.received.is_set() and peer.posts == [fixture.FIRST] and not peer.release.is_set()
    assert peer.ping_started.is_set() and not peer.ping_closed.is_set()
    assert all(Path(f"/proc/{owner[k]}").exists() for k in ("shell", "editor", "worker"))
    boot.marker("held", session=session["Id"])
    started = time.monotonic()
    boot.user("logout", session=session)
    assert peer.ping_closed.wait(8) and peer.closure in ("EOF", "TCP reset")
    assert peer.posts == [fixture.FIRST] and not peer.release.is_set()
    live = Path(f"/proc/{owner['worker']}").exists()
    elapsed = round((time.monotonic()-started)*1000)
    peer.release.set()
    peer.answer_ping.set()
    boot.marker("release", workerPresent=live, stopBeforeReply=peer.closure, logoutMs=elapsed)


def run(boot, first, shell, install):
    import editor_disconnect as fixture
    with fixture.serving() as peer:
        track_permissions(peer, fixture)
        boot.marker("peer")
        peer.answer_ping.set()
        enabled = boot.user("enable", str(peer.server_port), session=first)
        boot.user("logout", session=first)
        departed(boot, first, enabled)
        assert not peer.posts
        access_report(peer)
        prior = len(peer.probes)
        peer.answered.clear()
        second = boot.next_graphical(first["Id"])
        boot.marker("second-session", session=second["Id"])
        answered = hold_periodic_ping(boot, peer, prior)
        owner = boot.user("held-file", session=second)
        baseline = owner.pop("baseline")
        assert peer.received.wait(30)
        late = boot.user("late-file", session=second)
        files = late.pop("originals")
        assert owner == late
        release_after_logout(peer, boot, second, owner, fixture)
        departed(boot, second, owner)
        state = boot.user("snapshot")
        boot.marker("saved", posts=peer.posts.copy(), mappings=len(state["rows"]))
        assert peer.posts == [fixture.FIRST] and len(state["rows"]) == 1
        third = boot.next_graphical(second["Id"])
        boot.marker("third-session", session=third["Id"])
        restarted = boot.user("verify", session=third)
        assert peer.posts == [fixture.FIRST, fixture.LATE]
        outcome = dict(first=first, second=second, third=third, gnome=shell, installed=install, enabled=enabled,
                       initialPings=answered, baseline=baseline,
                       owner=owner, originals=files, afterExit=state, reopened=restarted, posts=peer.posts.copy(), access=access_report(peer))
    assert (Path("/sys/fs/selinux/enforce").read_text().strip() == "1"
            and [p.name for p in Path("/sys/class/net").iterdir()] == ["lo"])
    boot.marker("complete", **outcome, enforcing=True, loopback=True)
