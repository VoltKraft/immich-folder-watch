"""Diagnose the menu transfer in a private loopback namespace, without starting a guest."""
import argparse
import hashlib
from http.server import HTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import relay


def inside():
    from gnome_named_mirror import observe_transfers
    from immich_server import Peer, PERMISSIONS, create_api_keys, png
    assert Path(__file__) == Path("/driver/relay_trial.py") and [n for _, n in socket.if_nameindex()] == ["lo"]
    with os.fdopen(0, "rb", buffering=0) as port, HTTPServer(("127.0.0.1", 2283), relay.Local) as server:
        os.set_blocking(port.fileno(), False)
        server.channel = port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        peer = Peer("127.0.0.1")
        _, (key,) = create_api_keys(peer, PERMISSIONS)
        media = Path("/tmp/camera")
        media.mkdir()
        original = png()
        (media/"menu.png").write_bytes(original)
        worker = ["/worker", "--profile", "/tmp/profile"]
        with observe_transfers(peer) as (url, transfers, _):
            draft = json.loads(subprocess.check_output([*worker, "describe"], timeout=10))
            draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                         sources=[dict(path=str(media), mode="uploadAll", extensions=[".png"])])
            subprocess.run([*worker, "save"], input=json.dumps(draft).encode(), timeout=10, check=True)
            with subprocess.Popen([*worker, "watch", "--progress", "--connection-status", "--connection-details"],
                                  stdin=subprocess.PIPE, stdout=subprocess.DEVNULL) as process:
                try:
                    checked = subprocess.check_output([*worker, "check"], timeout=25)
                    assert json.loads(checked)["ok"]
                    deadline = time.monotonic()+25
                    while not transfers and process.poll() is None and time.monotonic()<deadline:
                        time.sleep(0.1)
                    process.communicate(b"stop\n", timeout=8)
                    assert process.returncode == 0
                finally:
                    if process.poll() is None:
                        process.kill()
            transfer, = transfers
            assert transfer["status"] == 201 and transfer["result"] == "created"
            assert transfer["sha256"] == hashlib.sha256(original).hexdigest()
            for _ in range(2):
                assert peer.call("GET", "/assets/"+transfer["id"]+"/original",
                                 headers={"x-api-key":key}, raw=True) == original


def main():
    import run
    from media import MEDIA, PLATFORM, RUNTIMES, sha
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", type=int, required=True)
    args = parser.parse_args()
    assert 1 <= args.attempt <= 99
    folder = MEDIA.parent/f"relay-peer-{args.attempt:02}"
    folder.mkdir(mode=0o700)
    worker = run.CHECKS.parent/"linux/immich-folder-watch-linux-x64/immich-folder-watch-worker"
    assert sha(run.INPUTS) == run.INPUT_SHA
    pin, = json.loads(run.INPUTS.read_bytes())["bundles"]
    assert sha(worker) == pin["images"][worker.name]
    trust = "files/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem"
    cert = Path("/var/lib/flatpak/runtime")/PLATFORM/"x86_64/26.08"/RUNTIMES[PLATFORM][0]/trust
    assert sha(MEDIA/"contents.json") == "925db6340ce8e40071bdf678817756664c12ba393188a6d5f84e66a983c46829"
    assert sha(cert) == json.loads((MEDIA/"contents.json").read_bytes())[f"runtime/{PLATFORM}/{trust}"][1]
    trace, counts = [], relay.observations()
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        driver = Path(temp)/"seed/drivers/prototype"
        driver.mkdir(parents=True)
        for name in ("immich_server.py", "gnome_named_mirror.py"):
            (driver/name).write_bytes(run.source("prototype/"+name))
        for name in ("relay.py", "relay_trial.py"):
            (driver/name).write_bytes((run.HERE/name).read_bytes())
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
               "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
               "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc", "--dir", "/etc", "--ro-bind", worker, "/worker",
               "--ro-bind", driver, "/driver", "--dir", "/tmp/home", "--setenv", "HOME", "/tmp/home",
               "--setenv", "PATH", "/usr/bin:/bin", "--ro-bind", cert, "/trust.pem", "--setenv", "SSL_CERT_FILE",
               "/trust.pem", "--chdir", "/tmp", "--", "/usr/bin/python3", "-IB", "/driver/relay_trial.py", "--inside"]
        with run.fixture(driver/"immich_server.py") as (_, api):
            host, port = socket.socketpair()
            with host, port, subprocess.Popen(cmd, stdin=port, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
                port.close()
                host.settimeout(45)
                try:
                    relay.forward(host, api, counts, trace)
                    assert child.wait(timeout=10) == 0 and counts["uploads"] == 1 and counts["originals"] == 2
                    assert trace.count(dict(stage="permission", status=400)) == 1
                finally:
                    if child.poll() is None:
                        child.kill()
                    (folder/"relay.json").write_text(json.dumps(trace, indent=2)+"\n")
    print("Private worker transfer passed")


if __name__ == "__main__":
    os.umask(0o077)
    assert __debug__
    if sys.argv[1:] == ["--inside"]:
        inside()
    else:
        main()
