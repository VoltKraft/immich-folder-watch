"""Change a disposable configuration during the ordinary worker's checked Apply."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading

worker_flow = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
KEY, Peer = worker_flow["KEY"], worker_flow["Peer"]


class DelayedPeer(Peer):
    def do_GET(self):
        if self.path == "/api/server/ping" and self.server.hold:
            self.server.entered.set()
            if not self.server.resume.wait(timeout=15):
                return self.respond(503, {})
        return super().do_GET()


class ConnectionCounter(ThreadingHTTPServer):
    def get_request(self):
        connection = super().get_request()
        self.connections += 1
        return connection


def trial(worker, root, peer):
    profile, media = root / "profile", root / "media"
    media.mkdir()
    command = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def action(verb, data=None, ok=True):
        result = subprocess.run([*command, verb], text=True, capture_output=True, timeout=30, env=env,
                                input=json.dumps(data) if data is not None else "")
        assert KEY not in result.stderr + result.stdout
        assert (result.returncode == 0) == ok, (verb, result.stderr)
        return json.loads(result.stdout if ok else result.stderr)

    draft = dict(action("describe"), apiKey=KEY, allowInsecureHttp=True, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 sources=[{"mode": "uploadAll", "path": str(media), "extensions": [".png"]}])
    saved = action("save", draft)
    assert saved["revision"] != draft["revision"]
    connections = peer.connections
    # Neither a connection check nor a one-off scan with a checkpoint should
    # open the peer or initialize storage when the editor holds an old revision.
    def profile_snapshot():
        return {p.relative_to(profile): p.read_bytes() if p.is_file() else None for p in profile.rglob("*")}

    before = profile_snapshot()
    for args, reason in [
        (["check"], "Saved settings changed before the connection check. Reload the profile."),
        (["scan", "--checkpoint", "--progress"], "Saved settings changed before the scan could start. Reload the profile."),
    ]:
        stale = subprocess.run([*command, *args, "--expect-revision", draft["revision"]],
                               text=True, capture_output=True, timeout=30, env=env)
        assert stale.returncode == 1 and not stale.stdout
        assert json.loads(stale.stderr)["error"] == reason
    assert peer.connections == connections
    assert profile_snapshot() == before
    # A blank or omitted key is only permission to use it on its saved API.
    # Count TCP accepts so even an unauthenticated ping to the new route fails the trial.
    moved = dict(saved, serverUrl=saved["serverUrl"].replace("/api", "/other/api"))
    for verb in ("inspect-connection", "check-draft", "apply", "save"):
        for edit in (moved, dict(moved, apiKey="")):
            error = action(verb, edit, ok=False)
            assert error["error"] == "Enter the API key for the new server URL on the Connection tab."
            assert peer.connections == connections and profile_snapshot() == before
    fresh = subprocess.run([*command, "check", "--expect-revision", saved["revision"]],
                           text=True, capture_output=True, timeout=30, env=env, check=True)
    report = json.loads(fresh.stdout)
    assert report["ok"] and len(report["permissions"]) == 10 and peer.connections > connections
    checks = {"changedApiWithoutKeyConnections": 0, "staleSavedCheckConnections": 0,
              "currentSavedCheckPermissions": len(report["permissions"]),
              "staleScanConnections": 0, "staleScanPreservedProfile": True}
    active = profile / "active"
    config = active / "config.yaml"
    original = config.read_bytes()
    for overlap in (profile, active, root):
        edit = dict(saved, sources=[{"mode": "uploadAll", "path": str(overlap), "extensions": [".yaml"]}])
        assert "separate" in action("save", edit, ok=False)["error"]
        assert config.read_bytes() == original
    # The worker has already read and retained its original when the HTTP check arrives.
    for kind in ("file", "directory"):
        peer.hold = True
        peer.entered.clear()
        peer.resume.clear()
        process = subprocess.Popen([*command, "apply"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, env=env)
        try:
            process.stdin.write(json.dumps(dict(saved, maxBatchSize=12)))
            process.stdin.close()
            assert peer.entered.wait(timeout=15)
            if kind == "file":
                protected = active / "original-test-copy"
                config.rename(protected)
                config.write_bytes(original + b"\n# Independently edited while checking.\n")
                foreign = config.read_bytes()
            else:
                protected = profile / "original-directory"
                try:
                    active.rename(protected)
                except PermissionError:
                    if os.name != "nt":
                        raise
                    peer.resume.set()
                    assert process.wait(timeout=20) == 0
                    return dict(checks, foreignFilePreserved=True, profileRenameExcluded=True, overlapRefused=True)
                active.mkdir(mode=0o700)
                foreign = b"# External replacement directory.\n"
                config.write_bytes(foreign)
            peer.resume.set()
            assert process.wait(timeout=20) != 0
            assert config.read_bytes() == foreign
            if kind == "file":
                assert protected.read_bytes() == original
                config.unlink()
                protected.rename(config)
            else:
                assert (protected / "config.yaml").read_bytes() == original
        finally:
            peer.resume.set()
            if process.poll() is None:
                process.kill()
                process.wait()
    return dict(checks, foreignFilePreserved=True, foreignDirectoryPreserved=True, overlapRefused=True)


def transaction_trial(worker, root, linux_interrupt):
    profile = root / "restart-profile"
    command = [worker, "--profile", profile]

    def action(verb, data=None, ok=True):
        result = subprocess.run([*command, verb], text=True, capture_output=True, timeout=30,
                                input=json.dumps(data) if data is not None else "")
        assert (result.returncode == 0) == ok, (verb, result.stdout, result.stderr)
        return json.loads(result.stdout if ok else result.stderr)

    draft = action("describe")
    draft.update(serverUrl="https://settings.invalid/api", maxBatchSize=23)
    active = profile / "active"
    config = active / "config.yaml"
    marker = active / "settings-save.receipt"
    staged = active / "settings-save-next.yaml"
    prior = active / "settings-save-prior.yaml"
    original = config.read_bytes()
    for name in ("settings-next-123-456.yaml", "SeTTings-Save-unknown.yaml"):
        foreign = active / name
        foreign.write_bytes(b"foreign")
        action("describe", ok=False)
        action("save", draft, ok=False)
        assert config.read_bytes() == original and foreign.read_bytes() == b"foreign"
        foreign.unlink()
    evidence = {"unownedSettingsPreserved": True}

    def observed(applied):
        target = draft["maxBatchSize"] if applied else initial_batch
        assert action("describe")["maxBatchSize"] == target
        assert action("describe")["maxBatchSize"] == target
        assert all(not path.exists() for path in (marker, prior, staged))

    def check_substitution():
        # Keep the genuine object live while replacing its name with an exact copy.
        # Equal receipt bytes, equal YAML bytes and an empty writer lock are not identity.
        for item in (marker, staged, active / "writer.lock"):
            held = active / "held-test-object"
            item.rename(held)
            contents = held.read_bytes()
            item.write_bytes(contents)
            before = config.read_bytes()
            action("describe", ok=False)
            assert item.read_bytes() == contents and config.read_bytes() == before
            assert marker.exists() and staged.exists()
            item.unlink()
            held.rename(item)

    initial_batch = action("describe")["maxBatchSize"]
    if linux_interrupt:
        assert sys.platform.startswith("linux") and os.uname().machine == "x86_64"
        gdb = shutil.which("gdb")
        if gdb is None:
            raise RuntimeError("The Linux x64 process interruption check requires gdb")
        edit = root / "edit.json"
        edit.write_text(json.dumps(draft))
        for applied in (False, True):
            # Stop the unmodified worker at the entry or successful return of the
            # real RENAME_EXCHANGE syscall, then terminate it without cleanup.
            args = [gdb, "--nx", "--batch", "-iex", "set debuginfod enabled off", "-ex", "set confirm off",
                    "-ex", "catch syscall renameat2", "-ex", "condition 1 $r8 == 2",
                    "-ex", f"run --profile {shlex.quote(str(profile))} save < {shlex.quote(str(edit))}"]
            if applied:
                args.extend(["-ex", "continue"])
            args.extend(["-ex", "kill", "--args", *map(str, command), "save"])
            result = subprocess.run(args, capture_output=True, text=True, timeout=30)
            assert result.returncode == 0 and marker.is_file() and staged.is_file(), (result.stdout, result.stderr)
            assert (config.read_bytes() != original) == applied
            check_substitution()
            observed(applied)
        evidence["linuxProcessKilledBeforeAndAfterExchange"] = True
    elif os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        for applied in (False, True):
            # Deny only delete sharing. NTFS retains the actual receipt, candidate
            # and original witness when the worker's POSIX replacement is refused.
            handle = kernel.CreateFileW(str(config), 0x80000000, 3, None, 3, 0, None)
            assert handle != wintypes.HANDLE(-1).value, ctypes.get_last_error()
            try:
                action("save", draft, ok=False)
            finally:
                assert kernel.CloseHandle(handle)
            assert marker.is_file() and staged.is_file() and os.path.samefile(config, prior)
            if applied:
                os.replace(staged, config)
            else:
                check_substitution()
            observed(applied)
        evidence["ntfsWitnessedAndReplacedRecovered"] = True
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--interrupt-linux-save", action="store_true",
                        help="Kill an ordinary Linux x64 worker at both sides of the atomic settings exchange")
    args = parser.parse_args()
    with ConnectionCounter(("127.0.0.1", 0), DelayedPeer) as server, tempfile.TemporaryDirectory() as tmp:
        server.connections = 0
        server.entered, server.resume, server.hold = threading.Event(), threading.Event(), False
        server.uploads, server.rejected_key_requests = [], 0
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            worker = args.worker.resolve()
            result = transaction_trial(worker, Path(tmp), args.interrupt_linux_save)
            result.update(trial(worker, Path(tmp), server))
            print(json.dumps(result))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
