"""Run the unchanged ext4 detach test on the signed offline Noble x64 guest."""
import argparse
import json
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
VM = runpy.run_path(str(HERE.parent / "portal-noble/installed/vm.py"))
SLOT = runpy.run_path(str(HERE.parent / "windows-local/guest_slot.py"))
DRIVERS = ("offline_membership_remount", "cold_album_membership", "album_unassign",
           "overlap_delete", "sync_flow", "upload_new_stop", "worker_flow")


def prepare(seed, worker, trial):
    seed.mkdir()
    (seed / "meta-data").write_text(f"instance-id: iid-{trial}\nlocal-hostname: ifw-ext4\n")
    (seed / "network-config").write_text("version: 2\nethernets: {}\n")
    (seed / "user-data").write_text("""#cloud-config
users: []
ssh_pwauth: false
runcmd:
  - [ mkdir, -p, /mnt/ifw ]
  - [ mount, -o, ro, LABEL=cidata, /mnt/ifw ]
  - [ bash, /mnt/ifw/run.sh ]
power_state:
  mode: poweroff
  delay: now
  timeout: 60
""")
    for name in DRIVERS:
        shutil.copyfile(HERE / (name + ".py"), seed / (name + ".py"))
    shutil.copyfile(worker, seed / worker.name)
    shutil.copyfile(worker.parent / "REVISION.txt", seed / "REVISION.txt")
    (seed / "run.sh").write_text("""set -eu
umask 077
cd /mnt/ifw
mkdir /qa
mount LABEL=IFWRESULT /qa
trap 'cd / && umount /qa' EXIT
(
set -e
test "$(ls /sys/class/net)" = lo
mkdir /qa/package
cp REVISION.txt immich-folder-watch-worker /qa/package/
chmod 700 /qa/package/immich-folder-watch-worker
sha256sum --check inputs.sha256
python3 -IB offline_membership_remount.py /qa/package/immich-folder-watch-worker --output /qa/result.json
echo """ + trial + """ > /qa/complete
) > /qa/guest.log 2>&1
cd /
umount /qa
trap - EXIT
echo IFW-RESULT-UNMOUNTED-""" + trial + " > /dev/ttyS0\n")
    (seed / "inputs.sha256").write_text("".join(
        f"{VM['sha'](f)}  {f.name}\n" for f in sorted(seed.iterdir())))


def run(worker, output, memory_mib=2048):
    if memory_mib not in (1536, 2048):
        raise ValueError("Choose 1536 or 2048 MiB for the offline Linux guest")
    if platform.machine() != "x86_64" or not Path("/dev/kvm").is_char_device():
        raise RuntimeError("The native x64 KVM host is required")
    if worker.name != "immich-folder-watch-worker" or not worker.is_file():
        raise ValueError("Select the extracted Linux worker")
    output.mkdir(mode=0o700)
    image = VM["IMAGE"]
    signed = VM["authenticate_image"]()
    subprocess.run(["qemu-img", "check", "-f", "qcow2", image], check=True)
    trial = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="ifw-ext4-") as directory:
        root = Path(directory)
        seed, iso, disk, evidence = (root / n for n in ("seed", "inputs.iso", "root.qcow2", "result.ext4"))
        prepare(seed, worker, trial)
        shutil.copyfile(seed / "inputs.sha256", output / "inputs.sha256")
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "cidata", "-J", "-r",
                        "-o", iso, seed], check=True)
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", image,
                        disk, "8G"], check=True)
        with evidence.open("xb") as stream:
            stream.truncate(256 * 1024**2)
        subprocess.run(["mkfs.ext4", "-q", "-L", "IFWRESULT", evidence], check=True)
        qemu = ["qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host",
                "-m", str(memory_mib), "-smp", "2", "-display", "none", "-monitor", "none",
                "-serial", "stdio", "-nic", "none", "-no-reboot", "-cdrom", iso,
                "-drive", f"file={disk},format=qcow2,if=virtio",
                "-drive", f"file={evidence},format=raw,if=virtio"]
        with SLOT["_locked_args"](qemu, SLOT["SLOT"]) as (args, fd), (output / "console.log").open("xb") as log:
            subprocess.run(args, pass_fds=(fd,), check=True, stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT, timeout=420)
        for name in ("guest.log", "result.json", "complete"):
            subprocess.run(["debugfs", "-R", f"dump /{name} {name}", evidence], cwd=output, check=True)
        if ((output / "complete").read_text().strip() != trial or
                f"IFW-RESULT-UNMOUNTED-{trial}".encode() not in (output / "console.log").read_bytes()):
            raise RuntimeError("Missing completion or result unmount record")
        result = json.loads((output / "result.json").read_bytes())
        identity = dict(sourceRevision=(worker.parent / "REVISION.txt").read_text().strip(),
                        workerSha256=VM["sha"](worker))
        if (result["worker"] != identity or not result["loopDetachedAndImageRemoved"]
                or result["filesystem"] != "ext4" or len(set(result["mountIds"])) != 2
                or result["remoteMutations"]):
            raise RuntimeError("Check worker identity, mounts and server requests")
        record = dict(trial=trial, image=VM["IMAGE_SHA"], signature=signed, seed=VM["sha"](iso),
                      result=VM["sha"](output / "result.json"), worker=identity, guestUid=0,
                      memoryMiB=memory_mib)
    (output / "receipt.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--memory-mib", type=int, choices=(1536, 2048), default=2048,
                        help="Fixed Linux guest memory in MiB (default 2048)")
    args = parser.parse_args()
    run(args.worker.resolve(strict=True), args.output, args.memory_mib)
