"""Run the ordinary Linux worker against a disposable official Immich 3.4.2 server."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import queue
import secrets
import sqlite3
import struct
import subprocess
import tempfile
import threading
import time
from urllib import request
import uuid
import zlib
from contextlib import closing, contextmanager


SERVER = "ghcr.io/immich-app/immich-server@sha256:fc880c1bf665b4aab1e74c15e56ab871225989cd546536e6b77e771869af06bd"
DATABASE = "ghcr.io/immich-app/postgres:14-vectorchord0.4.3-pgvectors0.2.0@sha256:bcf63357191b76a916ae5eb93464d65c07511da41e3bf7a8416db519b40b1c23"
REDIS = "docker.io/valkey/valkey:9@sha256:418652cfb58ef879d4978c33553735d7147016032d5aefaa14c828e611eb9dfd"
PERMISSIONS = ["asset.upload", "asset.read", "asset.download", "asset.delete", "album.read",
               "album.create", "album.update", "album.delete", "albumAsset.create", "albumAsset.delete"]
WINDOWS_FIXTURE_LIMITS_MIB = {"server": 832, "database": 384, "redis": 48}


def compose_config(name, *, low_memory=False):
    # Compose obtains null-valued environment entries from the process starting the services.
    config = {"name": name, "networks": {"default": {"internal": True}},
            "volumes": {"library": {}, "pgdata": {}}, "services": {
        "redis": {"image": REDIS, "mem_limit": "128m", "cpus": 1},
        "database": {"image": DATABASE, "mem_limit": "640m", "cpus": 1,
                     "shm_size": "128m", "volumes": ["pgdata:/var/lib/postgresql/data"],
                     "environment": {"POSTGRES_DB": "immich", "POSTGRES_USER": "postgres",
                                     "POSTGRES_PASSWORD": None, "POSTGRES_INITDB_ARGS": "--data-checksums"}},
        "server": {"image": SERVER, "mem_limit": "1800m", "cpus": 1, "volumes": ["library:/data"],
                   "depends_on": {"database": {"condition": "service_healthy"}, "redis": {"condition": "service_started"}},
                   "environment": {"DB_PASSWORD": None, "DB_USERNAME": "postgres", "DB_DATABASE_NAME": "immich",
                                   "IMMICH_MACHINE_LEARNING_ENABLED": "false"}},
    }}
    if low_memory:
        # Leave room for the simultaneously running Windows desktop and its RAM disk.
        config["services"]["server"]["environment"].update(
            NODE_OPTIONS="--max-old-space-size=384", IMMICH_WORKERS_INCLUDE="api")
        for service, mib in WINDOWS_FIXTURE_LIMITS_MIB.items():
            config["services"][service].update(mem_limit=f"{mib}m", memswap_limit=f"{mib}m")
    return config


def png(pixels=None):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    if pixels is None:
        pixels = secrets.token_bytes(300)
    if len(pixels) != 300:
        raise ValueError("A 10 by 10 RGB image requires 300 pixel bytes.")
    scanlines = b"".join(b"\0" + pixels[i:i + 30] for i in range(0, 300, 30))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 10, 10, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


def https_first_png():
    """Return the same first-launch original on both native desktops."""
    return png(hashlib.shake_256(b'ifw-https-first-upload').digest(300))


class Peer:
    def __init__(self, ip):
        assert ipaddress.ip_address(ip).is_private
        self.url = f"http://{ip}:2283/api"
        self.http = request.build_opener(request.ProxyHandler({}))

    def call(self, method, path, data=None, headers=None, raw=False):
        req = request.Request(self.url + path, method=method, data=None if data is None else json.dumps(data).encode(),
                              headers={"Content-Type": "application/json", **(headers or {})})
        with self.http.open(req, timeout=10) as reply:
            body = reply.read()
            return body if raw or not body else json.loads(body)


def album_unassignment(worker, root, peer, run, env, headers, asset, content):
    profile = root / "album-removal-profile"
    mirrors = [root / "mirror-one", root / "mirror-two"]
    albums = []
    sources = []
    for folder in mirrors:
        folder.mkdir()
        album = peer.call("POST", "/albums", {"albumName": folder.name}, headers)
        albums.append(album["id"])
        joined, = peer.call("PUT", "/albums/" + album["id"] + "/assets", {"ids": [asset["id"]]}, headers)
        assert joined["id"] == asset["id"] and joined["success"], joined
        sources.append({"mode": "sync", "path": str(folder), "albumName": folder.name, "extensions": [".png"]})
    inbox = root / "independent-album-inbox"
    inbox.mkdir()
    original = inbox / "independent-upload.png"
    inbox_bytes = png()
    original.write_bytes(inbox_bytes)
    sources.append({"mode": "uploadAll", "path": str(inbox), "albumName": inbox.name, "extensions": [".png"]})
    draft = dict(run(profile, "describe"), serverUrl=peer.url, allowInsecureHttp=True, apiKey=headers["x-api-key"],
                 batchIntervalSeconds=1, fileReadyTimeoutSeconds=2, sources=sources)
    run(profile, "apply", draft)
    copies = [folder / asset["originalFileName"] for folder in mirrors]
    with subprocess.Popen([worker, "--profile", profile, "watch"], text=True, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as watch:
        reports = queue.Queue()

        def read():
            for line in watch.stdout:
                reports.put(json.loads(line))
            reports.put(None)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            downloaded = uploaded = 0
            deadline = time.monotonic() + 30
            while (downloaded, uploaded) != (2, 1):
                report = reports.get(timeout=max(.01, deadline - time.monotonic()))
                assert report and not report["failed"] and time.monotonic() < deadline, report
                downloaded += report["downloaded"]
                uploaded += report["uploaded"]
                assert downloaded <= 2 and uploaded <= 1, report
            assert all(file.read_bytes() == content for file in copies)
            removed, = peer.call("DELETE", "/albums/" + albums[0] + "/assets", {"ids": [asset["id"]]}, headers)
            assert removed["id"] == asset["id"] and removed["success"], removed
            deadline = time.monotonic() + 30
            while copies[0].exists():
                report = reports.get(timeout=max(.01, deadline - time.monotonic()))
                assert report and report["failed"] == 0 and time.monotonic() < deadline, report
            assert copies[1].read_bytes() == content
        finally:
            if watch.poll() is None:
                watch.stdin.write("stop\n")
                watch.stdin.flush()
            try:
                assert watch.wait(timeout=10) == 0, watch.stderr.read()
            finally:
                if watch.poll() is None:
                    watch.kill()
                    watch.wait()
                reader.join(timeout=5)
    for i, album in enumerate(albums):
        result = peer.call("POST", "/search/metadata", {"albumIds": [album], "page": 1}, headers)
        assert [item["id"] for item in result["assets"]["items"]] == ([asset["id"]] if i else [])
    info = peer.call("GET", "/assets/" + asset["id"], headers=headers)
    assert info["id"] == asset["id"] and not info["isTrashed"]
    assert peer.call("GET", "/assets/" + asset["id"] + "/original", headers=headers, raw=True) == content
    restored, = mirrors[0].glob(".ifw-internal-album-removals/*/" + asset["originalFileName"])
    assert restored.read_bytes() == content and original.read_bytes() == inbox_bytes
    inbox_album, = (album for album in peer.call("GET", "/albums", headers=headers) if album["albumName"] == inbox.name)
    contents = peer.call("POST", "/search/metadata", {"albumIds": [inbox_album["id"]], "page": 1}, headers)
    uploaded, = contents["assets"]["items"]
    assert uploaded["id"] != asset["id"] and uploaded["originalFileName"] == original.name
    assert peer.call("GET", "/assets/" + uploaded["id"] + "/original", headers=headers, raw=True) == inbox_bytes


def create_api_keys(peer, *permission_sets):
    creds = {"email": "prototype@tests.invalid", "password": secrets.token_urlsafe(32)}
    peer.call("POST", "/auth/admin-sign-up", dict(creds, name="Disposable prototype test"))
    token = peer.call("POST", "/auth/login", creds)["accessToken"]

    def new_key(permissions):
        issued = peer.call("POST", "/api-keys", {"name": "Synthetic test", "permissions": permissions},
                           {"Authorization": "Bearer " + token})
        return issued["secret"]

    return token, [new_key(permissions) for permissions in permission_sets]


@contextmanager
def watch_reports(worker, profile, env):
    with subprocess.Popen([worker, "--profile", profile, "watch"], text=True, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as watcher:
        reports = queue.Queue()

        def observe():
            for line in watcher.stdout:
                reports.put((time.monotonic(), json.loads(line)))
            reports.put((time.monotonic(), None))

        reader = threading.Thread(target=observe, daemon=True)
        reader.start()
        try:
            yield reports
        finally:
            try:
                if watcher.poll() is None:
                    watcher.stdin.write("stop\n")
                    watcher.stdin.flush()
                assert watcher.wait(timeout=15) == 0
            finally:
                if watcher.poll() is None:
                    watcher.kill()
                    watcher.wait()
                reader.join(timeout=5)


def await_download(reports, deadline):
    while True:
        stamp, report = reports.get(timeout=max(.01, deadline - time.monotonic()))
        assert report and not report["failed"] and stamp <= deadline, report
        if report["downloaded"] == 1:
            return stamp


def trial(worker, root, peer):
    token, (limited, socket_key, upload_only) = create_api_keys(peer, PERMISSIONS, ["all"], ["asset.upload", "album.read"])
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    album = "Private test album"
    profile, other, src, dst = (root / p for p in ("uploader", "receiver", "media", "download"))
    src.mkdir()
    dst.mkdir()

    def run(selected, verb, draft=None, *, success=True):
        proc = subprocess.run([worker, "--profile", selected, verb], text=True, capture_output=True,
                              input="" if draft is None else json.dumps(draft), timeout=40, env=env)
        assert not any(key in proc.stdout + proc.stderr for key in (limited, socket_key, upload_only, token))
        if (proc.returncode == 0) != success:
            raise AssertionError((verb, proc.stdout, proc.stderr))
        return json.loads(proc.stdout)

    def settings(selected, folder, mode, key):
        draft = run(selected, "describe")
        draft["logging"]["level"] = "debug"
        draft.update(serverUrl=peer.url, allowInsecureHttp=True, apiKey=key, batchIntervalSeconds=120,
                     sources=[{"mode": mode, "path": str(folder), "albumName": album, "extensions": [".png"]}])
        run(selected, "apply", draft)

    settings(profile, src, "uploadAll", limited)
    checks = run(profile, "check")
    assert checks["ok"] and len(checks["permissions"]) == 10
    picture = png()
    (src / "first.png").write_bytes(picture)
    assert run(profile, "scan")["uploaded"] == 1 and run(profile, "scan")["uploaded"] == 0
    headers = {"x-api-key": limited}
    chosen, = (a["id"] for a in peer.call("GET", "/albums", headers=headers) if a["albumName"] == album)
    search = peer.call("POST", "/search/metadata", {"albumIds": [chosen], "page": 1}, headers)
    first, = search["assets"]["items"]
    assert first["originalFileName"] == "first.png"
    assert peer.call("GET", "/assets/" + first["id"] + "/original", headers=headers, raw=True) == picture
    settings(other, dst, "sync", limited)
    assert run(other, "scan")["downloaded"] == 1 and (dst / "first.png").read_bytes() == picture
    assert run(other, "scan")["downloaded"] == 0
    settings(other, dst, "sync", socket_key)
    polled, polled_dst = root / "polled-profile", root / "polled-mirror"
    polled_dst.mkdir()
    settings(polled, polled_dst, "sync", limited)
    assert run(polled, "scan")["downloaded"] == 1 and (polled_dst / "first.png").read_bytes() == picture
    with watch_reports(worker, other, env) as live, watch_reports(worker, polled, env) as periodic:
        live_start, initial = live.get(timeout=15)
        assert initial and not initial["failed"] and not initial["downloaded"]
        poll_start, initial = periodic.get(timeout=15)
        assert initial and not initial["failed"] and not initial["downloaded"]
        for selected, message in [(other, "Realtime connection established."),
                                  (polled, "Realtime connection unavailable.")]:
            while not any(message in line for line in run(selected, "describe")["activity"]):
                assert time.monotonic() < live_start + 5, message
                time.sleep(.1)
        second = png()
        (src / "second.png").write_bytes(second)
        started = time.monotonic()
        assert run(profile, "scan")["uploaded"] == 1
        live_received = await_download(live, live_start + 8)
        periodic_received = await_download(periodic, poll_start + 14)
        elapsed = live_received - started
        poll_elapsed = periodic_received - poll_start
        assert 0 < elapsed and 8 <= poll_elapsed <= 14
        assert (dst / "second.png").read_bytes() == (polled_dst / "second.png").read_bytes() == second
    peer.call("DELETE", "/assets", {"ids": [first["id"]], "force": False}, headers)
    assert peer.call("GET", "/assets/" + first["id"], headers=headers)["isTrashed"]
    run(other, "scan")
    assert not (dst / "first.png").exists() and (dst / "second.png").read_bytes() == second
    assert (src / "first.png").read_bytes() == picture
    assert peer.call("GET", "/assets/" + first["id"] + "/original", headers=headers, raw=True) == picture

    current = peer.call("POST", "/search/metadata", {"albumIds": [chosen], "page": 1}, headers)
    second_asset, = (row for row in current["assets"]["items"] if row["originalFileName"] == "second.png")
    album_unassignment(worker, root, peer, run, env, headers, second_asset, second)

    # An upload can succeed while the requested album membership is refused.
    # Keep the local inbox original until the server accepts the complete operation.
    inbox_profile, inbox = root / "inbox-profile", root / "inbox"
    inbox.mkdir()
    inbox_bytes = png()
    original = inbox / "inbox.png"
    original.write_bytes(inbox_bytes)
    draft = run(inbox_profile, "describe")
    draft.update(serverUrl=peer.url, allowInsecureHttp=True, apiKey=upload_only,
                 maxAttempts=1, sources=[{"mode": "uploadAll", "path": str(inbox),
                     "albumName": album, "extensions": [".png"], "deleteAfterUpload": True}])
    run(inbox_profile, "save", draft)
    denied = run(inbox_profile, "scan", success=False)
    assert denied["failed"] and denied["uploaded"] == 0
    assert original.read_bytes() == inbox_bytes
    with closing(sqlite3.connect(inbox_profile / "active" / "sync-state.db")) as db:
        assert db.execute("SELECT count(*) FROM sync_entries").fetchone() == (0,)
    def inbox_assets(selection):
        records = peer.call("POST", "/search/metadata", dict(selection, page=1), headers)
        return [row["id"] for row in records["assets"]["items"] if row["originalFileName"] == original.name]
    uploaded_id, = inbox_assets({})
    assert not inbox_assets({"albumIds": [chosen]})
    assert peer.call("GET", "/assets/" + uploaded_id + "/original", headers=headers, raw=True) == inbox_bytes
    # This offline edit retains the upload-only key. Immich can acknowledge an
    # existing original without granting this worker permission to verify it.
    without_album = run(inbox_profile, "describe")
    without_album["sources"][0]["albumName"] = ""
    run(inbox_profile, "save", without_album)
    unverified = run(inbox_profile, "scan", success=False)
    assert unverified["failed"] == 1 and unverified["uploaded"] == 0
    assert original.read_bytes() == inbox_bytes and inbox_assets({}) == [uploaded_id]
    resumed = run(inbox_profile, "describe")
    resumed["sources"][0]["albumName"] = album
    run(inbox_profile, "apply", dict(resumed, apiKey=limited))
    assert run(inbox_profile, "scan")["uploaded"] == 1 and not original.exists()
    assert run(inbox_profile, "scan")["uploaded"] == 0
    assert inbox_assets({}) == inbox_assets({"albumIds": [chosen]}) == [uploaded_id]
    assert peer.call("GET", "/assets/" + uploaded_id + "/original", headers=headers, raw=True) == inbox_bytes
    with closing(sqlite3.connect(inbox_profile / "active" / "sync-state.db")) as db:
        assert db.execute("SELECT count(*) FROM sync_entries").fetchone() == (0,)
    with worker.open("rb") as executable:
        digest = hashlib.file_digest(executable, "sha256").hexdigest()
    return {"server": peer.call("GET", "/server/version", headers=headers), "serverImage": SERVER,
            "workerSha256": digest,
            "permissionChecks": 10, "sameBytesAtServerAndReceiver": True, "duplicateAfterRestart": False,
            "watchScanIntervalSeconds": 120, "realtimeDeliverySeconds": round(elapsed, 3),
            "restrictedKeyPollSecondsFromInitialInventory": round(poll_elapsed, 3),
            "albumUnassignmentKeptActiveAssetAndOtherMirror": True,
            "independentUploadInboxAndItsServerAssetPreserved": True,
            "remoteTrashRemovedOnlyItsLocalCopy": True, "originalRecoverableFromTrash": True,
            "inboxKeptUntilAlbumConfirmed": True, "inboxKeptWhenOriginalReadDenied": True,
            "inboxServerOriginalUnchangedAfterRestart": True}


@contextmanager
def disposable_server(*, low_memory=False):
    name = "ifw-proto-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix=name) as tmp:
        root = Path(tmp)
        config = root / "compose.json"
        config.write_text(json.dumps(compose_config(name, low_memory=low_memory)), encoding="utf-8")
        cmd = ["docker", "compose", "-p", name, "-f", str(config)]
        try:
            password = secrets.token_hex(24)
            subprocess.run([*cmd, "up", "-d", "--wait", "--wait-timeout", "240"], check=True,
                           env={**os.environ, "POSTGRES_PASSWORD": password, "DB_PASSWORD": password})
            container = subprocess.check_output([*cmd, "ps", "-q", "server"], text=True).strip()
            fields = '{{index .Config.Labels "com.docker.compose.project"}}\n{{json .NetworkSettings.Networks}}'
            project, networks = subprocess.check_output(["docker", "inspect", "--format", fields, container],
                                                        text=True).splitlines()
            assert project == name
            net, = json.loads(networks).values()
            assert json.loads(subprocess.check_output(["docker", "network", "inspect", net["NetworkID"]]))[0]["Internal"]
            yield root, Peer(net["IPAddress"])
        finally:
            subprocess.run([*cmd, "down", "--volumes"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with disposable_server() as (root, peer):
        result = trial(args.worker.resolve(), root, peer)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
