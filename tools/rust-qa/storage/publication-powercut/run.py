"""Exercise confirmed Linux settings publication after abrupt loss of a disposable KVM guest."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import signal
import subprocess
import tempfile
import time
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
AREA = REPO / "artifacts/rust"
COMMIT = "3c89efc3fc5d4d84b5fe41b3e761b88472ef6b07"
RUN = 46319793296
ARTIFACT_ID = 15333388036
ARCHIVE_SHA = "015dbfe129cb634f094bed9cc0593b12a4400e848659c4bd7623aac9162d7cb1"
DEFAULT_ARCHIVE = AREA / "rw03-linux-settings-publication-hosted-3c89efc/15333388036.zip"
PROGRAMS = {
    "initialize_profile": "0e5a7de6cf137f73fb808f0a2313cbf3cce4d0f3136a8f57b7a698c274424d98",
    "storage_startup": "b45865d60d14106e832664f6bb1e647512739e201a1e0c04d9fc1d6df4ea5d32",
}
HOSTED = "product-startup/"
MEMORY = "1536"
SIG_KILL = signal.SIGKILL


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")


def require(test, detail):
    if not test:
        raise ValueError(detail)


def seed_inputs(root, archive_file):
    seed = root / "seed"
    seed.mkdir()
    trial = uuid.uuid4().hex
    with zipfile.ZipFile(archive_file) as archive:
        receipt = json.loads(archive.read(HOSTED + "result.json"))
        os_name, arch = receipt["os"], receipt["arch"]
        require(os_name == "linux" and arch in ("X64", "x64", "x86_64"), (os_name, arch))
        programs = {}
        for name in ("storage_startup", "initialize_profile"):
            target = seed / name
            target.write_bytes(archive.read(HOSTED + "programs/" + name))
            programs[name] = sha(target)
            require(programs[name] == receipt["programs"][name], "Retained Ubuntu program receipt")
        require(programs == PROGRAMS,
                "Expected native compiler outputs")
        example = "rust/apps/immich-folder-watch/examples/storage_startup.rs"
        source = archive.read("first-party-sources/" + example)
        require(source == subprocess.check_output(["git", "show", COMMIT + ":" + example], cwd=REPO)
                and b"accountMatched" in source, "Expected the corrected native editor")
        account = json.loads(archive.read("first-party-sources/rust/tests/fixtures/legacy/linux/sqlite/sensitive.expected.json"))["Account"]
        cases = {}
        for j in ("delete", "wal"):
            prefix = HOSTED + j + "/publication/"
            case = receipt["cases"][j]["publication"]
            (seed / (j + ".db")).write_bytes(archive.read(prefix + "checkpoint-control.db"))
            (seed / (j + ".yaml")).write_bytes(archive.read(prefix + "checked.yaml"))
            old = archive.read(prefix + "before-publication/config.yaml")
            if j == "delete":
                (seed / "original.yaml").write_bytes(old)
            require(old == (seed / "original.yaml").read_bytes() and sha(seed / "original.yaml") == case["oldSha256"]
                    and sha(seed / (j + ".yaml")) == case["publishedSha256"], "Hosted independent approval")
            cases[j] = dict(id=case["profileId"], new=case["publishedSha256"], donor=sha(seed / (j + ".db")))
    cfg = dict(trial=trial, cases=cases, programs=programs, original=sha(seed / "original.yaml"),
               account=account, filesystems={j: str(uuid.uuid4()) for j in cases}, guard=secrets.token_hex(128))
    save(seed / "contract.json", cfg)
    (seed / "trial").write_text(trial + "\n")
    (seed / "meta-data").write_text(f"instance-id: iid-{trial}\nlocal-hostname: ifw-storage-powercut\n")
    (seed / "network-config").write_text("version: 2\nethernets: {}\n")
    (seed / "user-data").write_text("""#cloud-config
users: []
ssh_pwauth: false
bootcmd:
  - [ mkdir, -p, /mnt/ifw ]
  - [ mount, -o, ro, LABEL=cidata, /mnt/ifw ]
  - [ bash, /mnt/ifw/boot.sh ]
""")
    for n in ("guest.py", "boot.sh"):
        shutil.copyfile(HERE / n, seed / n)
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "cidata", "-J", "-r",
                    "-o", root / "inputs.iso", seed], check=True)
    shutil.copyfile(HERE / "run.py", root / "run.py")
    return cfg


@contextmanager
def shared_slot(slot):
    # QEMU inherits this same locked open file description via -add-fd.
    # The parent retains it across both boots and the two journal modes.
    fd = os.open(slot.SLOT, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1, "Unexpected VM slot")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def owned_process(args, *, cwd, pass_fds):
    child = subprocess.Popen(args, cwd=cwd, pass_fds=pass_fds, stdin=subprocess.DEVNULL)
    pidfd = None
    try:
        # Popen created this unreaped child. No PID from a guest or a file can select the signal target.
        pidfd = os.pidfd_open(child.pid)
        yield child, pidfd
    finally:
        try:
            if child.poll() is None:
                if pidfd is None:
                    child.kill()
                else:
                    try:
                        signal.pidfd_send_signal(pidfd, SIG_KILL)
                    except ProcessLookupError:
                        pass
            child.wait(timeout=10)
        finally:
            if pidfd is not None:
                os.close(pidfd)


def watch(area, journal, stage, cfg, slot, fd):
    base = area / journal
    log, events = base / (stage + ".console"), base / (stage + ".jsonl")
    args = ["qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host", "-m", MEMORY, "-smp", "2",
            "-name", "ifw-storage-powercut-" + cfg["trial"], "-display", "none", "-monitor", "none", "-nic", "none",
            "-serial", "file:" + str(log), "-no-reboot",
            "-smbios", f"type=1,product=IFW-Storage-Powercut,serial={cfg['trial']},version={journal}-{stage}",
            "-drive", f"file={base/'root.qcow2'},format=qcow2,if=virtio,cache=none",
            "-drive", f"file={base/'data.ext4'},format=raw,if=virtio,cache=none",
            "-cdrom", str(area / "inputs.iso"), "-chardev", f"file,id=evidence,path={events}",
            "-device", "virtio-serial-pci", "-device", "virtserialport,chardev=evidence,name=org.ifw.rw03"]
    slot.validate(args)
    args.extend(["-add-fd", f"fd={fd},set=0,opaque=ifw-guest-slot"])
    save(base / (stage + "-command.json"), args)
    all_events = {}
    consumed = 0
    with owned_process(args, cwd=base, pass_fds=(fd,)) as (child, pidfd):
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            if events.exists():
                data = events.read_bytes()
                end = data.rfind(b"\n") + 1
                for line in data[consumed:end].splitlines():
                    msg = json.loads(line)
                    key, value = msg["kind"], msg["value"]
                    require(key not in all_events and key != "error", str(msg))
                    all_events[key] = value
                    if key == "ack":
                        expected = cfg["cases"][journal]
                        receipt = value["applied"]["result"]
                        require(stage == "publish" and all_events["boot"]["trial"] == cfg["trial"] and
                                bytes(receipt["published"]).hex() == expected["new"] and
                                bytes(receipt["original"]).hex() == cfg["original"] and receipt["sequence"] == 402,
                                "External observer rejected the acknowledgement")
                        arrival = time.monotonic_ns()
                        with events.open("rb") as ext:
                            os.fsync(ext.fileno())
                        require(child.poll() is None, "Expected running owned guest")
                        signal.pidfd_send_signal(pidfd, SIG_KILL)
                        stop_ns = time.monotonic_ns()
                        save(base / "power-cut.json", dict(guestPid=child.pid, signal=int(SIG_KILL), ackNs=arrival,
                                                          killNs=stop_ns, externalAckSha256=sha(events)))
                        print(journal, "host received acknowledgement and terminated original guest", flush=True)
                consumed = end
            if child.poll() is not None:
                exit_code = child.returncode
                require(pidfd is not None and (exit_code == -int(SIG_KILL) if stage == "publish" else exit_code == 0),
                        ("QEMU outcome", journal, stage, exit_code))
                require(set(all_events) == ({"boot", "baseline", "ack"} if stage == "publish" else {"boot", "recovered"}),
                        ("Guest protocol incomplete", journal, stage, list(all_events)))
                return all_events
            time.sleep(0.025)
        raise TimeoutError((journal, stage, str(log)))


def compare(before, after, cfg, journal):
    a = before["ack"]
    b = after["recovered"]
    pre = before["baseline"]
    original = cfg["original"]
    updated = cfg["cases"][journal]["new"]
    first, second = before["boot"], after["boot"]
    require(first["id"] != second["id"] and first["fs"] == second["fs"], "Expected fresh boot on identical ext4 disk")
    require(b["wrongDigest"]["exit"] == 1 and b["wrongDigest"]["stdout"] == "" and
            "ConfigApprovalMismatch" in b["wrongDigest"]["stderr"], "Fresh process accepted the wrong digest")
    require(a["inventory"] == b["before"] == b["after"], "Changed guarded file across reboot")
    require(a["applied"]["result"] == b["confirmed"]["result"] and b["editor"]["result"] == dict(sha256=updated, accountMatched=True),
            "Fresh application confirmation or editor differs")
    inv = a["inventory"]
    historical = "profile/ifw-applied-0000000000000192/exchange.yaml"
    require(pre["oldId"] == inv["ids"][historical] and inv["ids"][historical] != inv["ids"]["profile/config.yaml"] and
            inv["ids"][historical][3] == inv["ids"]["profile/config.yaml"][3] == 1, "Original inode or link count")
    require(inv["files"][historical][1] == original and inv["files"]["profile/config.yaml"][1] == updated,
            "Incorrect active or retained bytes")
    require(inv["files"]["guard"][1] == pre["guard"] == hashlib.sha256(bytes.fromhex(cfg["guard"])).hexdigest(),
            "External guard changed")
    for seq in (2, 402):
        backup = b["checked"][str(seq)]
        stem = f"backups/ifw-backup-{seq:016x}/"
        r = backup["verified"]["result"]
        require(r["sequence"] == seq and bytes(r["profileId"]).hex() == cfg["cases"][journal]["id"] and
                all(r[k] for k in ("accounts", "albums", "repairs")) and r["version"] == 1 and
                bytes(r["dbSha256"]).hex() == inv["files"][stem + "snapshot.db"][1] and
                bytes(r["configSha256"]).hex() == inv["files"][stem + "config.yaml"][1] == original,
                "Backup readback against native receipt")
        if seq == 402:
            require(bytes(a["applied"]["result"]["snapshot"]).hex() == bytes(b["confirmed"]["result"]["snapshot"]).hex()
                    == bytes(r["dbSha256"]).hex() == inv["files"][stem + "snapshot.db"][1], "Publication snapshot binding")
        require(backup["logical"] == pre["committed"] == b["live"], "Schema, rows or rowids after recovery")
    require(pre["oldRows"] != pre["committed"], "Expected unique changed activity")
    if journal == "wal":
        require(pre["mainBefore"] == pre["mainAfter"] and pre["walBytes"] > 32, "Committed WAL-only input")
    return dict(firstBoot=first["id"], secondBoot=second["id"], fs=first["fs"], old=original, new=updated,
                confirmed=a["applied"]["result"], postPublishSampleNs=a["sampleNs"], nativeIds=inv["ids"],
                backupFileDigests={k: v[1] for k, v in inv["files"].items()},
                rows={t: len(rows) for t, rows in b["live"]["rows"].items()}, originalWalBytes=pre["walBytes"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE, help="original GitHub Actions ZIP")
    archive = parser.parse_args().archive.resolve(strict=True)
    os.umask(0o077)
    noble = module("signed_noble", REPO / "tools/rust-qa/portal-noble/installed/vm.py")
    slot = module("guest_slot", REPO / "tools/rust-qa/windows-local/guest_slot.py")
    require(os.uname().machine == "x86_64" and Path("/dev/kvm").is_char_device(), "Native x64 KVM host required")
    require(sha(archive) == ARCHIVE_SHA, "Original GitHub Actions ZIP digest")
    root = Path(tempfile.mkdtemp(prefix="rw03-linux-publication-powercut-", dir=AREA))
    print("Evidence:", root, flush=True)
    image = noble.authenticate_image()
    cfg = seed_inputs(root, archive)
    binding = dict(revision=COMMIT, run=RUN, artifactId=ARTIFACT_ID, actionsSha256=ARCHIVE_SHA,
                   imageSha256=noble.IMAGE_SHA, canonicalSignature=image, trial=cfg["trial"], seedSha256=sha(root/"inputs.iso"),
                   code={n: sha(HERE / n) for n in ("boot.sh", "guest.py", "run.py")}, memoryMiB=int(MEMORY))
    save(root / "binding.json", binding)
    validated = {}
    with shared_slot(slot) as fd:
        for journal in ("delete", "wal"):
            base = root / journal
            base.mkdir()
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", noble.IMAGE, base / "root.qcow2", "8G"], check=True)
            with (base / "data.ext4").open("xb") as disk:
                disk.truncate(128 * 1024**2)
            subprocess.run(["mkfs.ext4", "-q", "-L", "IFWCUT", "-U", cfg["filesystems"][journal], base / "data.ext4"], check=True)
            first = watch(root, journal, "publish", cfg, slot, fd)
            second = watch(root, journal, "recover", cfg, slot, fd)
            result = compare(first, second, cfg, journal)
            result["outputs"] = {p.name: sha(p) for p in base.iterdir() if p.name not in ("root.qcow2", "data.ext4")}
            result["dataDiskSha256"] = sha(base / "data.ext4")
            result["rootOverlaySha256"] = sha(base / "root.qcow2")
            validated[journal] = result
            print(journal, "both generations, fresh recovery, guard and SQLite rowids confirmed", flush=True)
    require(noble.authenticate_image() == image, "Signed base changed")
    save(root / "result.json", dict(binding=binding, cases=validated))
    print("Result:", sha(root / "result.json"), flush=True)


if __name__ == "__main__":
    main()
