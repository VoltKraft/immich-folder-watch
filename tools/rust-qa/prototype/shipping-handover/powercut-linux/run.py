"""Cut power to the native packaged worker after import and transfer acknowledgements."""
import argparse
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
QA = HERE.parents[2]
ROOT = QA.parents[1]
DONOR = ROOT / "artifacts/rust/prototype/b559a55/installed-profile-gnome-guard-tests"
DONOR_RESULT = "097d242b1d7a5c940cfa90f9fca5915d49536b4d6169d695378d6d82191abf67"
PLAN = QA / "portal-noble/installed"
DEBS = ROOT / "artifacts/rust/portal-noble/installed/lease-debs"
PLAN_SHA = "035ab079625b707f9aa3e2d0ce207b5e8e1acfc6c909abee1d0cb07c8c445610"
spec = importlib.util.spec_from_file_location("powercut", QA / "storage/publication-powercut/run.py")
cut = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cut)


def seed(root, package, revision, lost_response=False):
    tree = root / "seed"
    tree.mkdir()
    with tarfile.open(package, "r:gz") as archive:
        def read(name):
            item = archive.getmember("immich-folder-watch-linux-x64/" + name)
            cut.require(item.isfile(), name)
            return archive.extractfile(item).read()
        cut.require(read("REVISION.txt").decode().strip() == revision, "Package revision")
        compiler = json.loads(read("compiler.json"))
        cut.require(compiler["revision"] == revision and compiler["target"] == "x86_64-unknown-linux-gnu",
                    "Expected the native Linux x64 package")
        (tree / "worker").write_bytes(read("immich-folder-watch-worker"))
        worker = cut.sha(tree / "worker")
        cut.require(compiler["executables"]["immich-folder-watch-worker"]["sha256"] == worker, "Compiler output")
    cut.require(cut.sha(DONOR / "result.json") == DONOR_RESULT, "Retained real Flatpak desktop fixture")
    prior = json.loads((DONOR / "result.json").read_bytes())["importProfile"]
    original = DONOR / "run/media/shipping.jpg"
    donor = {n: value[1] for n, value in prior["sourceAfterRustExit"].items()}
    for name in ("config.yaml", "sync-state.db"):
        shutil.copyfile(DONOR / "run/retired-source" / name, tree / name)
        cut.require(cut.sha(tree / name) == donor[name], "Original .NET donor " + name)
    shutil.copyfile(original, tree / original.name)
    cut.require(cut.sha(original) == prior["originalMedia"]["shipping.jpg"][1], "Original .NET upload body")
    # Use the exact localhost URL, mapping key, and original file's 100 ns time recorded by the signed desktop.
    port, = re.findall(r"^  serverApiUrl: 'http://127\.0\.0\.1:(\d+)/api'$", (tree / "config.yaml").read_text(), re.M)
    trial = uuid.uuid4().hex
    cfg = dict(trial=trial, worker=worker, port=int(port), source=donor, oldSha256=cut.sha(original),
               oldMtimeNs=original.stat().st_mtime_ns, before=prior["before"],
               filesystems={p: str(uuid.uuid4()) for p in ("/tmp/home", "/qa")})
    if lost_response:
        cfg["lostUploadResponse"] = True
        shutil.copyfile(HERE / "upload_relay.py", tree / "upload_relay.py")
    cut.save(tree / "contract.json", cfg)
    cut.require(cut.sha(DEBS / "plan.json") == PLAN_SHA, "Original authenticated Noble Flatpak runtime plan")
    package_plan = json.loads((DEBS / "plan.json").read_bytes())
    (tree / "debs").mkdir()
    for entry in package_plan["packages"]:
        source = DEBS / "debs" / Path(entry["Filename"]).name
        cut.require(cut.sha(source) == entry["SHA256"], source.name)
        shutil.copyfile(source, tree / "debs" / source.name)
    for name in ("boot.sh", "guest.py"):
        shutil.copyfile(HERE / name, tree / name)
    shutil.copyfile(QA / "prototype/worker_flow.py", tree / "worker_flow.py")
    (tree / "trial").write_text(trial + "\n")
    (tree / "meta-data").write_text(f"instance-id: iid-{trial}\nlocal-hostname: ifw-import-powercut\n")
    (tree / "network-config").write_text("version: 2\nethernets: {}\n")
    (tree / "user-data").write_text("""#cloud-config
users: []
ssh_pwauth: false
bootcmd:
  - [ mkdir, -p, /mnt/ifw ]
  - [ mount, -o, ro, LABEL=cidata, /mnt/ifw ]
  - [ bash, /mnt/ifw/boot.sh ]
""")
    return cfg


def power_off(root, stage, child, pidfd, external, reason):
    arrival = time.monotonic_ns()
    with external.open("rb") as stream:
        os.fsync(stream.fileno())
    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
    stop = time.monotonic_ns()
    cut.save(root / (stage + "-cut.json"), dict(pid=child.pid, signal=int(signal.SIGKILL),
             ackNs=arrival, killNs=stop, externalSha256=cut.sha(external), reason=reason))
    print(stage, reason, "power cut", flush=True)


def boot(root, stage, cfg, slot, fd, observed, origin=None):
    iso = root / (stage + ".iso")
    (root / "seed/observed.json").write_text(json.dumps(observed))
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "cidata", "-J", "-r", "-o", iso, root / "seed"],
                   check=True)
    log = root / (stage + ".jsonl")
    args = ["qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host", "-m", "1536", "-smp", "2",
            "-name", "ifw-import-" + cfg["trial"], "-display", "none", "-monitor", "none", "-nic", "none",
            "-serial", "file:" + str(root / (stage + ".console")), "-no-reboot", "-smbios",
            f"type=1,product=IFW-Import-Powercut,serial={cfg['trial']},version={stage}"]
    for name, fmt in (("root.qcow2", "qcow2"), ("user.ext4", "raw"), ("dest.ext4", "raw")):
        args += ["-drive", f"file={root/name},format={fmt},if=virtio,cache=none"]
    args += ["-cdrom", str(iso), "-chardev", "file,id=evidence,path=" + str(log), "-device", "virtio-serial-pci",
             "-device", "virtserialport,chardev=evidence,name=org.ifw.import"]
    if origin is not None:
        args += ["-chardev", "socket,id=origin,path=" + str(origin.path),
                 "-device", "virtserialport,chardev=origin,name=org.ifw.origin"]
    slot.validate(args)
    args += ["-add-fd", f"fd={fd},set=0,opaque=ifw-guest-slot"]
    cut.save(root / (stage + "-command.json"), args)
    events = {}
    consumed = 0
    with cut.owned_process(args, cwd=root, pass_fds=(fd,)) as (child, pidfd):
        deadline = time.monotonic() + 200
        while time.monotonic() < deadline:
            exit_code = child.poll()
            if log.exists():
                data = log.read_bytes()
                end = data.rfind(b"\n") + 1
                for line in data[consumed:end].splitlines():
                    msg = json.loads(line)
                    key, value = msg["kind"], msg["value"]
                    cut.require(key not in events and key != "error", msg)
                    events[key] = value
                    if key == "boot":
                        cut.require(value["trial"] == cfg["trial"] and value["mounts"] == cfg["filesystems"]
                                    and value["worker"] == cfg["worker"] and value["stage"] == stage, value)
                    if key == "ack":
                        cut.require(list(events) == ["boot", "baseline", "ack"] and stage in ("import", "transfer"), events)
                        if stage == "import":
                            record = value["importedProfile"]
                            cut.require(value["alreadyImported"] is False and record["configSha256"] == cfg["source"]["config.yaml"]
                                        and record["destination"] == "/qa/run/portable profile" and record["watchFolders"] == 1, record)
                        else:
                            cut.require(value["scan"]["uploaded"] == 1 and value["checkpoint"]["configSha256"] == cfg["source"]["config.yaml"]
                                        and re.fullmatch(r"[a-f0-9]{64}", value["checkpoint"]["databaseSha256"]), value)
                        cut.require(origin is None, "A hung origin response cannot acknowledge a worker checkpoint")
                        power_off(root, stage, child, pidfd, log, "worker acknowledged")
                consumed = end
            if origin is not None:
                origin.poll(stage)
                if stage == "transfer" and origin.accepted and list(events) == ["boot", "baseline"]:
                    cut.require(origin.accepted["originalSha256"] == events["baseline"]["new"][1], "Complete original")
                    events["originAccepted"] = origin.accepted
                    power_off(root, stage, child, pidfd, origin.root / "upload-1.json", "origin accepted, response withheld")
            if exit_code is not None:
                expected = ["boot", "recovered"] if stage == "recover" else ["boot", "baseline", "ack"]
                if origin is not None:
                    expected = (["boot", "beforeRetry", "retry", "recovered"] if stage == "recover"
                                else ["boot", "baseline", "originAccepted"])
                cut.require(list(events) == expected and exit_code == (0 if stage == "recover" else -signal.SIGKILL),
                            (stage, exit_code, list(events)))
                return events
            time.sleep(0.01)
        raise TimeoutError(str(root / (stage + ".console")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("revision", help="full Git revision of the package")
    parser.add_argument("--lost-upload-response", action="store_true",
                        help="cut after the external origin accepts the complete original and before it responds")
    args = parser.parse_args()
    cut.require(bool(re.fullmatch(r"[a-f0-9]{40}", args.revision)), "Expected a full Git revision")
    os.umask(0o077)
    root = Path(tempfile.mkdtemp(prefix="import-powercut-", dir=args.package.resolve().parent))
    print("Evidence:", root, flush=True)
    noble = cut.module("noble", PLAN / "vm.py")
    slot = cut.module("guest_slot", QA / "windows-local/guest_slot.py")
    cut.require(os.uname().machine == "x86_64" and Path("/dev/kvm").is_char_device(), "Native x64 KVM required")
    image = noble.authenticate_image()
    cfg = seed(root, args.package, args.revision, args.lost_upload_response)
    binding = dict(revision=args.revision, packageSha256=cut.sha(args.package), workerSha256=cfg["worker"],
                   donorResult=DONOR_RESULT, flatpakPackagePlan=PLAN_SHA, imageSha256=noble.IMAGE_SHA,
                   signature=image, trial=cfg["trial"], code={n: cut.sha(HERE / n) for n in ("run.py", "boot.sh", "guest.py")},
                   peerSha256=cut.sha(root / "seed/worker_flow.py"), memoryMiB=1536)
    if args.lost_upload_response:
        for name in ("upload_origin.py", "upload_relay.py"):
            binding["code"][name] = cut.sha(HERE / name)
    cut.save(root / "binding.json", binding)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", noble.IMAGE, root / "root.qcow2", "8G"],
                   check=True)
    for key, name, label in (("/tmp/home", "user.ext4", "IFWUSER"), ("/qa", "dest.ext4", "IFWDEST")):
        with (root / name).open("xb") as disk:
            disk.truncate(128 * 1024**2)
        subprocess.run(["mkfs.ext4", "-q", "-L", label, "-U", cfg["filesystems"][key], root / name], check=True)
    observed = {}
    with ExitStack() as stack:
        fd = stack.enter_context(cut.shared_slot(slot))
        origin = None
        if args.lost_upload_response:
            from upload_origin import Origin
            origin = Origin(root)
            stack.callback(origin.close)
        for stage in ("import", "transfer", "recover"):
            peer = origin if stage != "import" else None
            observed[stage] = boot(root, stage, cfg, slot, fd, observed, peer)
            if peer:
                peer.disconnect()
    cut.require(len({result["boot"]["id"] for result in observed.values()}) == 3, "Three separate Linux boots")
    if origin:
        cut.require([p["status"] for p in origin.posts] == ["created", "duplicate"] and
                    len(list(origin.root.glob("*.original"))) == 1 and
                    cut.sha(origin.root / "after-import-id.original") == observed["recover"]["recovered"]["new"][1],
                    "One remote asset after two identical upload bodies")
        observed["origin"] = dict(uploads=origin.posts, requests=origin.requests, assets=1)
        transfer_clock = observed["recover"]["retry"]["scan"]["lastSuccessfulSync"]
    else:
        transfer_clock = observed["transfer"]["ack"]["scan"]["lastSuccessfulSync"]
    recovered_clock, = observed["recover"]["recovered"]["rows"]["sync_account_status"]
    cut.require(recovered_clock["last_successful_sync_utc"] == transfer_clock, "Exact acknowledged transfer clock")
    cut.require(noble.authenticate_image() == image, "Immutable signed base")
    cut.save(root / "result.json", dict(binding=binding, stages=observed))
    print("Result:", cut.sha(root / "result.json"), flush=True)


if __name__ == "__main__":
    main()
