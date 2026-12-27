"""Reopen the named mirrors after unmounting and remounting a disposable native Linux filesystem."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time
import uuid


trial = runpy.run_path(str(Path(__file__).with_name("cold_album_membership.py")))


def command(*args):
    result = subprocess.run(args, env=dict(os.environ, LC_ALL="C"), capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError(f"{args[0]} {args[1]} failed: {result.stderr.strip()}")
    return result.stdout


class Ext4Image:
    def __init__(self, path):
        self.path = path
        self.uuid = str(uuid.uuid4())
        self.device = None

    def check_device(self):
        if not self.device or not re.fullmatch(r"/dev/loop\d+", self.device):
            raise RuntimeError("The test did not obtain a loop device.")
        name = Path(self.device).name
        backing = Path("/sys/class/block") / name / "loop/backing_file"
        if backing.read_text().rstrip("\n") != str(self.path):
            raise RuntimeError("The loop device no longer belongs to the test image.")

    def current_mount(self):
        self.check_device()
        devno = os.stat(self.device).st_rdev
        key = f"{os.major(devno)}:{os.minor(devno)}"
        result = []
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            fields = line.split()
            if fields[2] == key:
                root, target = fields[3:5]
                if root != "/" or fields[fields.index("-") + 1] != "ext4":
                    raise RuntimeError("Unexpected mount for the private ext4 image.")
                target = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), target)
                result.append((Path(target), int(fields[0])))
        if len(result) > 1:
            raise RuntimeError("The test image has multiple mounts.")
        return result[0] if result else None

    def unmount(self):
        # A desktop volume monitor can still have a directory open after the
        # worker exits. Retry only our own verified loop device on DeviceBusy.
        end = time.monotonic() + 12
        while self.still_attached() and self.current_mount():
            if command("lsblk", "-dn", "-o", "UUID", self.device).strip() != self.uuid:
                raise RuntimeError("The test image changed while waiting for unmount.")
            try:
                command("udisksctl", "unmount", "--block-device", self.device, "--no-user-interaction")
            except RuntimeError as err:
                if "org.freedesktop.UDisks2.Error.DeviceBusy" not in str(err) or time.monotonic() >= end:
                    raise
                time.sleep(.25)
            else:
                return

    @contextmanager
    def mounted(self):
        self.check_device()
        if not self.current_mount():
            command("udisksctl", "mount", "--block-device", self.device, "--no-user-interaction")
        try:
            mount = self.current_mount()
            if not mount or mount[0].stat().st_uid != os.getuid():
                raise RuntimeError("The private ext4 root was not mounted for the test user.")
            if command("lsblk", "-dn", "-o", "UUID", self.device).strip() != self.uuid:
                raise RuntimeError("The mounted filesystem does not match the test image UUID.")
            yield mount
        finally:
            self.unmount()
            assert not self.still_attached() or self.current_mount() is None

    def format(self):
        with self.path.open("xb") as file:
            # The worker requires 1 GiB free even for a tiny photo. A sparse
            # image and a small inode table keep the actual RAM cost low.
            file.truncate(1280 * 1024 * 1024)
        command("mkfs.ext4", "-q", "-m", "0", "-T", "largefile", "-O", "^has_journal",
                "-L", "IFW" + self.uuid[:12].replace("-", ""), "-U", self.uuid,
                "-E", f"root_owner={os.getuid()}:{os.getgid()}", str(self.path))

    def still_attached(self):
        return bool(command("losetup", "-j", str(self.path)).strip())

    @contextmanager
    def attached(self):
        ready = command("udisksctl", "loop-setup", "--file", str(self.path), "--no-user-interaction")
        self.device, = re.findall(r"/dev/loop\d+(?=\.|\s|$)", ready)
        try:
            self.check_device()
            yield
        finally:
            # UDisks may remove its loop device itself after the last unmount.
            if self.still_attached():
                self.unmount()
                if self.still_attached():
                    self.check_device()
                    try:
                        command("udisksctl", "loop-delete", "--block-device", self.device, "--no-user-interaction")
                    except RuntimeError:
                        if self.still_attached():
                            raise


@contextmanager
def hold_private_namespace():
    # A normal mount ID can be reused as soon as the old mount disappears.
    # Hold another process' private copy of the mount list through remount.
    with subprocess.Popen(["unshare", "--user", "--map-root-user", "--mount", "--propagation", "private",
                           sys.executable, "-IB", "-c", "import sys; print('ready', flush=True); sys.stdin.read()"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            assert proc.stdout.readline().strip() == "ready"
            yield
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)


def verify(worker, image):
    image.format()
    with trial["receiver"]() as peer:
        with image.attached(), image.mounted() as (mounted, first_mount):
            root = Path(tempfile.mkdtemp(dir=mounted, prefix="membership-"))
            argv, env = trial["prepare"](worker, root, peer)
            initial = trial["start"](argv, env, lambda r: r["downloaded"] == 2 and not r["failed"])
            before = trial["snapshot"](root)
            assert before["mappings"]["first"]["id"] == before["mappings"]["second"]["id"] == trial["ASSET"]
        assert not root.exists()
        peer.assets[trial["ASSET"]]["albums"].remove(trial["FIRST"])
        with hold_private_namespace(), image.attached(), image.mounted() as (reopened, next_mount):
            assert mounted == reopened and first_mount != next_mount, (mounted, reopened, first_mount, next_mount)
            assert trial["snapshot"](root) == before
            decision = trial["start"](argv, env, lambda r: r["failed"] or
                                      (not r["pending"] and not (root / "first/photo.jpg").exists()))
            after = trial["snapshot"](root)
            assert not decision["failed"] and not decision["uploaded"] and not decision["downloaded"], decision
            assert after["local"] is None and after["recovery"] == before["local"], after
            assert after["survivor"] == before["survivor"] and after["clock"] == before["clock"]
            assert after["mappings"]["second"] == before["mappings"]["second"]
            assert after["mappings"]["first"]["status"] == 1 and after["mappings"]["first"]["id"] == trial["ASSET"]
            count = len(peer.originals)
            assert count > 2 and set(peer.originals) == {trial["ASSET"]}
            again = trial["start"](argv, env, lambda r: not r["pending"] or r["failed"])
            assert not any(again[k] for k in ("uploaded", "downloaded", "failed", "pending")), again
            assert len(peer.originals) == count and trial["snapshot"](root) == after
            assert not peer.mutations and peer.assets[trial["ASSET"]]["albums"] == {trial["SECOND"]}
            return dict(worker=trial["worker_identity"](worker), filesystem="ext4", fsUuid=image.uuid,
                        mountIds=[first_mount, next_mount], assetId=trial["ASSET"], survivorAlbum=trial["SECOND"],
                        initial=initial, coldScan=decision, restart=again, before=before, after=after,
                        remoteMutations=peer.mutations, originals=peer.originals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    area = Path(tempfile.mkdtemp(prefix="ifw-album-ext4-", dir="/tmp"))
    image = Ext4Image(area / "private.ext4")
    try:
        evidence = verify(worker, image)
        evidence["allocatedImageBytes"] = image.path.stat().st_blocks * 512
    finally:
        # Retain the image if cleanup failed and the kernel still references it.
        if image.path.exists() and not command("losetup", "-j", str(image.path)).strip():
            image.path.unlink()
            area.rmdir()
    assert not area.exists()
    evidence["loopDetachedAndImageRemoved"] = True
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
