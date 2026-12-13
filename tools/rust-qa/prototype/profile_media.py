"""Protect Linux profile data from an independent watcher's media and cleanup settings."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import select
import subprocess
import sys
import tempfile
import threading

RACES = runpy.run_path(str(Path(__file__).with_name("settings_races.py")))
FLOW = RACES["worker_flow"]


def environment(home):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_DATA_HOME=str(home / "data"),
               XDG_RUNTIME_DIR=str(home), NO_PROXY="127.0.0.1")
    return env


def register(home, current, retired, stage):
    registry = home / ".local/share/immich-folder-watch-imports"
    registry.mkdir(parents=True, mode=0o700)
    draft = registry / "pending.json"
    draft.write_text(json.dumps({
        "version": 1, "destination": str(current), "retainedDestinations": retired,
        "stagingName": stage.name
    }))
    draft.rename(registry / "installed-profile-v1.json")
    return registry


def private_files(parent):
    files = []
    for kind in ("active", "backups"):
        copy = parent / ("copy-" + kind)
        nested = copy / kind / "nested"
        nested.mkdir(parents=True, mode=0o700)
        (copy / "prototype-v1").write_bytes(b"Immich Folder Watch private Rust prototype profile v1\n")
        file = nested / "config.yaml"
        file.write_bytes(b"logging: {target: journald}\n")
        files.append(file)
    return files


def recursive_draft(worker, home, peer):
    media = home / "pictures"
    media.mkdir()
    env = environment(home)
    command = [worker, "--profile", home / "independent"]
    initial = json.loads(subprocess.check_output([*command, "describe"], env=env, timeout=30))
    source = dict(path=str(media), mode="uploadAll", extensions=[".yaml"],
                  includeSubdirectories=True, deleteAfterUpload=True)
    draft = dict(initial, serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                 apiKey=FLOW["KEY"], batchIntervalSeconds=1, sources=[source])
    return command, env, draft, media


def delayed_apply(worker, home, peer):
    command, env, draft, media = recursive_draft(worker, home, peer)
    config = home / "independent/active/config.yaml"
    original = config.read_bytes()
    peer.entered, peer.resume, peer.hold = threading.Event(), threading.Event(), True
    with subprocess.Popen([*command, "apply"], env=env, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as apply:
        try:
            apply.stdin.write(json.dumps(draft))
            apply.stdin.close()
            assert peer.entered.wait(timeout=10), "missing connection check"
            register(home, media / "registered-import", [], media / "ifw-import-1234-5678")
            peer.resume.set()
            apply.wait(timeout=20)
            assert apply.returncode == 1 and not apply.stdout.read()
            error = apply.stderr.read()
            assert FLOW["KEY"] not in error and "separate directories" in json.loads(error)["error"]
        finally:
            peer.resume.set()
            if apply.poll() is None:
                apply.kill()
                apply.wait(timeout=5)
    assert config.read_bytes() == original and not peer.uploads
    return dict(refusedAfterCheck=True, savedSettingsPreserved=True)


def late_log_claim(worker, home, peer):
    command, env, draft, _ = recursive_draft(worker, home, peer)
    current = home / "registered-import"
    logs = current / "logs"
    draft["logging"].update(target="file", level="Information", logDirectory=str(logs))
    subprocess.run([*command, "save"], env=env, input=json.dumps(draft), text=True,
                   capture_output=True, check=True, timeout=30)
    with subprocess.Popen([*command, "watch"], env=env, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as watcher:
        try:
            assert select.select([watcher.stdout], [], [], 20)[0]
            assert json.loads(watcher.stdout.readline())["failed"] == 0
            external = {p.name: p.read_bytes() for p in logs.glob("*.log")}
            assert external
            register(home, current, [], home / "ifw-import-1234-5678")
            watcher.wait(timeout=12)
            stdout, stderr = watcher.communicate(timeout=5)
            assert watcher.returncode == 1 and "separate directories" in json.loads(stderr)["error"]
            assert FLOW["KEY"] not in stdout + stderr and not peer.uploads
            assert {p.name: p.read_bytes() for p in logs.glob("*.log")} == external, "late external log write"
            private = b"".join(p.read_bytes() for p in (home / "independent/active/activity").glob("*.log"))
            for event in (b"Folder monitoring stopped.", b"Worker operation failed."):
                assert event + b" Configured log directory unavailable." in private
        finally:
            if watcher.poll() is None:
                watcher.kill()
                watcher.wait(timeout=5)
    return dict(stoppedOnConflict=True, externalLogUnchanged=True, retainedPrivateDiagnostics=True)


def late_import(worker, home, peer, *, registered):
    command, env, draft, media = recursive_draft(worker, home, peer)
    subprocess.run([*command, "save"], env=env, input=json.dumps(draft), text=True,
                   capture_output=True, check=True, timeout=30)
    with subprocess.Popen([*command, "watch"], env=env, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as watcher:
        try:
            assert select.select([watcher.stdout], [], [], 20)[0], "no initial watcher report"
            first = json.loads(watcher.stdout.readline())
            assert first["failed"] == first["pending"] == first["uploaded"] == 0
            current = media / "registered-import"
            stage = media / "ifw-import-1234-5678"
            if registered:
                register(home, current, [], stage)
            (stage / "active").mkdir(parents=True, mode=0o700)
            (stage / "backups").mkdir(mode=0o700)
            original = b"logging: {target: journald}\n"
            path = stage / "active/config.yaml"
            path.write_bytes(original)
            identity = path.stat()
            if registered:
                stage.rename(current)
                path = current / "active/config.yaml"
                try:
                    watcher.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    raise AssertionError(f"watcher ignored new claim: uploads={len(peer.uploads)}, "
                                         f"settings present={path.exists()}") from None
                stdout, stderr = watcher.communicate(timeout=5)
                assert watcher.returncode == 1 and "separate directories" in json.loads(stderr)["error"]
                assert peer.connections == 0 and not peer.uploads
            else:
                # The importer can still be copying SQLite before it publishes
                # a receipt. Other private profiles can be unregistered.
                protected = private_files(media)
                # Neither the prefix nor a lone marker makes a profile.
                other = b"ordinary: true\n"
                sibling = media / "ifw-import-photos/ordinary.yaml"
                sibling.parent.mkdir()
                (sibling.parent / "prototype-v1").touch()
                sibling.write_bytes(other)
                for _ in range(10):
                    assert select.select([watcher.stdout], [], [], 5)[0], "no follow-up report"
                    report = json.loads(watcher.stdout.readline())
                    assert report["failed"] == 0 and original not in peer.uploads
                    if not report["pending"] and peer.uploads and not sibling.exists():
                        break
                stdout, stderr = watcher.communicate("stop\n", timeout=10)
                assert watcher.returncode == 0 and not sibling.exists() and peer.uploads == [other]
                assert all(file.read_bytes() == original for file in protected)
        finally:
            if watcher.poll() is None:
                watcher.kill()
                watcher.wait(timeout=5)
    assert FLOW["KEY"] not in stdout + stderr
    assert os.path.samestat(identity, path.stat()) and path.read_bytes() == original
    return dict(stoppedOnConflict=registered, originalPreserved=True, siblingUploads=len(peer.uploads))


def trial(worker, home, peer):
    env = environment(home)
    profile = home / "independent"
    donor = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
    native = home / "config/immich-folder-watch"
    current, retired = home / "current", home / "retained"
    default = home / "data/immich-folder-watch-prototype"
    stage = home / "ifw-import-1234-5678"
    for folder in (donor, native, stage / "active", retired, default):
        folder.mkdir(parents=True, mode=0o700)
    original = donor / "config.yaml"
    original.write_bytes(b"logging: {target: journald}\n")
    # Simulate the durable claim after staging but before publishing the new directory.
    (stage / "active/config.yaml").write_bytes(original.read_bytes())
    registry = register(home, current, [str(retired)], stage)
    unregistered = []
    for file in private_files(home):
        # A link to the child hides the marker from the source's logical ancestors.
        child = file.parent.parent
        link = home / (child.name + "-alias")
        link.symlink_to(child, target_is_directory=True)
        unregistered.extend([file.parent, link / file.parent.name])
    alias = home / "alias"
    alias.symlink_to(donor, target_is_directory=True)
    media = donor.with_name("immich-folder-watch-photos")
    media.mkdir()
    photo = media / "original.jpg"
    photo.write_bytes(FLOW["PHOTO"])
    url = f"http://127.0.0.1:{peer.server_port}/api"

    def run(action, draft=None, refused=False):
        result = subprocess.run([worker, "--profile", profile, action], text=True, capture_output=True,
                                input=json.dumps(draft) if draft else "", env=env, timeout=30)
        assert FLOW["KEY"] not in result.stderr + result.stdout
        if refused:
            assert result.returncode == 1 and not result.stdout, action
            assert "separate directories" in json.loads(result.stderr)["error"], (action, result.stderr)
            assert peer.connections == 0 and not peer.uploads
            return
        assert result.returncode == 0, (action, result.stderr)
        return json.loads(result.stdout)

    def snapshot():
        return {p.relative_to(home): (p.stat().st_ino, p.read_bytes() if p.is_file() else None)
                for p in home.rglob("*")}

    draft = dict(run("describe"), serverUrl=url, apiKey=FLOW["KEY"], allowInsecureHttp=True)
    before = snapshot()
    paths = [donor, donor.parent, donor / "missing", alias, native, registry, current, retired, default,
             stage / "active", profile / "backups", *unregistered]
    for folder in paths:
        source = dict(path=str(folder), mode="uploadAll", extensions=[".yaml"], deleteAfterUpload=True)
        for action in ("save", "check-draft", "apply"):
            run(action, dict(draft, sources=[source]), refused=True)
        assert snapshot() == before

    # A worker upgraded from an earlier build may already have saved the dangerous source.
    config = profile / "active/config.yaml"
    config.write_text(json.dumps({
        "immich": {"serverApiUrl": url, "apiKey": FLOW["KEY"], "allowInsecureHttp": True},
        "watch": {"sources": [{"path": str(donor), "syncMode": "uploadAll",
                              "extensions": [".yaml"], "deleteAfterUpload": True}]}
    }))
    saved = snapshot()
    for action in ("scan", "watch", "export-for-dotnet"):
        run(action, refused=True)
        assert snapshot() == saved

    # The user can fix the draft. A sibling with the same prefix remains usable.
    run("save", dict(run("describe"), sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    assert run("scan")["uploaded"] == 1
    assert run("scan")["unchanged"] == 1
    assert peer.uploads == [photo.read_bytes()] == [FLOW["PHOTO"]]
    assert snapshot()[original.relative_to(home)] == before[original.relative_to(home)]
    return dict(refusedFolders=len(paths), blockedSavedActions=3, requestsBeforeCorrection=0,
                originalPreserved=True, siblingUploads=len(peer.uploads))


def run_case(worker, home, case, **options):
    home.mkdir(mode=0o700)
    with RACES["ConnectionCounter"](("127.0.0.1", 0), RACES["DelayedPeer"]) as peer:
        peer.connections, peer.uploads, peer.hold = 0, [], False
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            return case(worker, home, peer, **options)
        finally:
            peer.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if sys.platform != "linux" or Path("/.flatpak-info").exists():
        parser.error("Use a portable Linux worker outside Flatpak.")
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="ifw-media-") as root:
        home = Path(root).resolve()
        result = run_case(worker, home / "ordinary", trial)
        result["lateLogClaim"] = run_case(worker, home / "late-log", late_log_claim)
        result["lateImport"] = run_case(worker, home / "watch", late_import, registered=True)
        result["staging"] = run_case(worker, home / "staging", late_import, registered=False)
        result["delayedApply"] = run_case(worker, home / "apply", delayed_apply)
        with worker.open("rb") as binary:
            result["workerSha256"] = hashlib.file_digest(binary, "sha256").hexdigest()
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
