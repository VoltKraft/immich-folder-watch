"""Verify ordinary profile startup beside a synthetic native and Flatpak installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def trial(worker, area):
    home = area / "private-home"
    xdg = home / "redirected config"
    home.mkdir()
    xdg.mkdir()
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(xdg), XDG_DATA_HOME=str(home / "data"))
    protected = [xdg / "immich-folder-watch",
                 home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"]
    checks = []

    def describe(path, *, refused):
        run = subprocess.run([worker, "--profile", path, "describe"], stdin=subprocess.DEVNULL,
                             env=env, text=True, capture_output=True, timeout=15)
        if refused:
            assert run.returncode != 0 and not run.stdout, (path, run.stdout, run.stderr)
            assert "separate prototype profile" in json.loads(run.stderr)["error"]
        else:
            assert not run.returncode and json.loads(run.stdout)["sources"] == [], run.stderr

    for path in protected:
        describe(path / "missing" / "child", refused=True)
        assert not path.exists()
        path.mkdir(mode=0o700, parents=True)
        describe(path, refused=True)
        assert not list(path.iterdir())
        config = path / "config.yaml"
        config.write_bytes(b"watch: {}\n")
        original = (config.stat().st_ino, config.read_bytes())
        alias = path.parent / "alias"
        alias.symlink_to(path, target_is_directory=True)
        describe(alias / "through-link", refused=True)
        mount = path.parent / "mounted elsewhere"
        mount.mkdir()
        subprocess.run(["mount", "--bind", path, mount], check=True)
        try:
            assert path.samefile(mount)
            describe(mount / "through-mount", refused=True)
        finally:
            subprocess.run(["umount", mount], check=True)
        assert list(path.iterdir()) == [config] and original == (config.stat().st_ino, config.read_bytes())
        sibling = path.with_name("immich-folder-watch-prototype")
        describe(sibling, refused=False)
        assert (sibling / "active/sync-state.db").is_file() and (sibling / "prototype-v1").is_file()
        checks.append({"missing": True, "empty": True, "symlink": True, "bindMount": True, "siblingStarted": True})
    return {"workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            "xdgProfile": checks[0], "flatpakProfile": checks[1]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--parent-namespace", help=argparse.SUPPRESS)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    mount_namespace = os.readlink("/proc/self/ns/mnt")
    if args.parent_namespace is None:
        subprocess.run(["unshare", "--user", "--map-root-user", "--mount", "--propagation", "private",
                        sys.executable, "-IB", Path(__file__).resolve(), worker,
                        "--parent-namespace", mount_namespace], check=True)
    else:
        if mount_namespace == args.parent_namespace:
            raise RuntimeError("The bind-mount trial requires a private mount namespace")
        with tempfile.TemporaryDirectory(prefix="ifw-shipping-profiles-") as directory:
            print(json.dumps(trial(worker, Path(directory)), indent=2))
