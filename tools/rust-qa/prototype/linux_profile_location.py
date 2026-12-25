"""Verify ordinary profile startup beside a synthetic native and Flatpak installation."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


@contextmanager
def mounted(target, *arguments):
    subprocess.run(["mount", *arguments, target], check=True)
    try:
        yield
    finally:
        subprocess.run(["umount", target], check=True)


def trial(worker, area, casefold=False):
    home = area / "private-home"
    xdg = home / "redirected config"
    home.mkdir()
    if casefold:
        # A fresh tmpfs mounted with casefold still needs +F on an empty
        # directory. Child directories inherit the kernel's lookup behavior.
        subprocess.run(["chattr", "+F", home], check=True)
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
        if casefold:
            path.parent.mkdir(parents=True, exist_ok=True)
            parent_alias = path.parent.with_name(path.parent.name.upper())
            alternate = parent_alias / path.name.upper()
            assert path.parent.samefile(parent_alias) and not alternate.exists()
            describe(alternate / "before-first-start", refused=True)
            assert not path.exists()
        path.mkdir(mode=0o700, parents=True)
        describe(path, refused=True)
        if casefold:
            assert path.samefile(alternate)
            describe(alternate / "through-case-alias", refused=True)
        assert not list(path.iterdir())
        config = path / "config.yaml"
        config.write_bytes(b"watch: {}\n")
        original = (config.stat().st_ino, config.read_bytes())
        alias = path.parent / "alias"
        alias.symlink_to(path, target_is_directory=True)
        describe(alias / "through-link", refused=True)
        mount = path.parent / "mounted elsewhere"
        mount.mkdir()
        with mounted(mount, "--bind", path):
            assert path.samefile(mount)
            describe(mount / "through-mount", refused=True)
        attached = path / "attached"
        volume = path.parent / "mount source"
        volume.mkdir()
        attached.mkdir()
        with mounted(volume, "-t", "tmpfs", "-o", "size=16m", "tmpfs"):
            origin = volume / "subtree"
            origin.mkdir()
            with mounted(attached, "--bind", origin):
                assert origin.samefile(attached) and origin.stat().st_dev != path.stat().st_dev
                describe(origin / "through-origin" / "missing", refused=True)
                assert not list(origin.iterdir())
                describe(volume / "separate", refused=False)
        attached.rmdir()
        assert list(path.iterdir()) == [config] and original == (config.stat().st_ino, config.read_bytes())
        sibling = path.with_name("immich-folder-watch-prototype")
        describe(sibling, refused=False)
        assert (sibling / "active/sync-state.db").is_file() and (sibling / "prototype-v1").is_file()
        checks.append({"missing": True, "empty": True, "symlink": True, "bindMount": True,
                       "nestedMountOrigin": True, "casefoldChecked": casefold, "siblingStarted": True})
    return {"workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            "xdgProfile": checks[0], "flatpakProfile": checks[1]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--casefold", action="store_true",
                        help="Also test different spellings on a kernel with casefold-capable tmpfs")
    parser.add_argument("--parent-namespace", help=argparse.SUPPRESS)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    mount_namespace = os.readlink("/proc/self/ns/mnt")
    if args.parent_namespace is None:
        subprocess.run(["unshare", "--user", "--map-root-user", "--mount", "--propagation", "private",
                        sys.executable, "-IB", Path(__file__).resolve(), worker,
                        "--parent-namespace", mount_namespace] + (["--casefold"] if args.casefold else []), check=True)
    else:
        if mount_namespace == args.parent_namespace:
            raise RuntimeError("The bind-mount trial requires a private mount namespace")
        with tempfile.TemporaryDirectory(prefix="ifw-shipping-profiles-") as directory:
            root = Path(directory)
            with mounted(root, "-t", "tmpfs", "-o", "casefold,size=64m", "tmpfs") if args.casefold else nullcontext():
                print(json.dumps(trial(worker, root, args.casefold), indent=2))
