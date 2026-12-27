"""Use one guest slot across both boots and signal only the disposable QEMU child created here."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import subprocess
import time

ROOT = Path(__file__).resolve().parents[4]
SHARED = runpy.run_path(str(ROOT / "tools/rust-qa/storage/publication-powercut/run.py"))
SLOT = SHARED["module"]("guest_slot", ROOT / "tools/rust-qa/windows-local/guest_slot.py")
QA = SLOT.SLOT.parent
FIRMWARE = Path("/usr/share/edk2/ovmf/OVMF_CODE_4M.qcow2")


def require(ok, name):
    if not ok:
        raise ValueError(name)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, ensure_ascii=True, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def metadata(path):
    st = path.stat()
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]


def qmp(work, command):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(10)
        s.connect(str(work / "monitor.sock"))
        with s.makefile("rwb", buffering=0) as f:
            require("QMP" in json.loads(f.readline()), "Expected QMP greeting")
            for name in ("qmp_capabilities", command):
                f.write(json.dumps({"execute":name}).encode() + b"\n")
                while True:
                    reply = json.loads(f.readline())
                    if "event" in reply:
                        continue
                    if "error" in reply:
                        raise ValueError(reply["error"])
                    result = reply["return"]
                    break
            return result


def image_options(files):
    opts = []
    for depth, file in enumerate(files):
        prefix = "backing." * depth
        # qemu option strings quote a comma in a value by doubling it.
        opts.extend([prefix + "driver=qcow2", prefix + "file.driver=file",
                     prefix + "file.filename=" + str(file).replace(",", ",,")])
    return ",".join(opts)


def backing_files(base, variables, original_inputs, relocated, firmware_sha):
    chain = json.loads(subprocess.check_output(["qemu-img", "info", "--backing-chain", "--output=json", base]))
    files = [Path(x["filename"]).resolve(strict=True) for x in chain]
    require(all(f.is_relative_to(QA.resolve()) for f in files) and files[0] == base.resolve()
            and all(x["format"] == "qcow2" for x in chain), "Unexpected existing VM backing chain")
    if relocated is None:
        require(firmware_sha is None, "A firmware override needs a measured relocated baseline")
        known = {Path(name).resolve(strict=True): stamp for name, stamp in original_inputs.items()}
        require(set(known) == set(files + [variables.resolve()]) and all(metadata(f)[1:] == stamp for f, stamp in known.items()),
                "Use the exact original backing and UEFI files from the completed ordinary trial")
        return files
    originals = [f.resolve(strict=True) for f in relocated]
    firmware = variables.resolve(strict=True)
    stamps = [stamp for name, stamp in original_inputs.items() if Path(name).name != "uefi.qcow2"]
    require(len(originals) == len(files) == len(stamps) and len(set(originals)) == len(stamps)
            and all(f.is_relative_to(QA.resolve()) for f in [*originals, firmware])
            and sorted(metadata(f)[1:] for f in originals) == sorted(stamps)
            and originals[-1] == files[-1] and firmware.name == "uefi.qcow2"
            and digest(firmware) == firmware_sha, "Unexpected relocated OS chain or selected test firmware")
    subprocess.run(["qemu-img", "compare", "--image-opts", image_options(originals), image_options(files)], check=True)
    return list(dict.fromkeys([*files, *originals]))


def provision(work, base, variables, original_inputs, relocated, firmware_sha):
    files = backing_files(base, variables, original_inputs, relocated, firmware_sha)
    require(subprocess.check_output(["findmnt", "-T", work, "-n", "-o", "FSTYPE"], text=True).strip() != "tmpfs",
            "Store disposable writable disks on the SSD")
    before = {str(f): [metadata(f), digest(f)] for f in [*files, variables.resolve(), FIRMWARE]}
    save(work / "originals.json", before)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", str(base.resolve()), work/"overlay.qcow2"], check=True)
    subprocess.run(["cp", "--reflink=auto", str(variables.resolve()), work/"uefi.qcow2"], check=True)
    return before


@contextmanager
def supervised_guest(args, work, phase, fd):
    with SHARED["owned_process"](args, cwd=work, pass_fds=(fd,)) as (child, pidfd):
        try:
            yield child, pidfd
        except BaseException as exc:
            shutdown = "exited"
            if child.poll() is None:
                try:
                    qmp(work, "system_powerdown")
                    child.wait(timeout=30)
                    shutdown = "ACPI"
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    shutdown = "owned child cleanup"
            save(work / (phase + "-abandoned.json"), {"reason":str(exc),"shutdown":shutdown})
            raise


def check_ack(events, cfg, case, phase):
    require(phase == "publish" and list(events) == ["boot", "baseline", "ack"], "Unexpected event order")
    row, baseline = events["ack"], events["baseline"]
    result = row["result"]
    generations = row["generations"]
    record = bytes.fromhex(row["receipt"])
    require(set(generations) == {"2", "402"} and all(set(v) == {"config.yaml", "snapshot.db", "recovery.manifest"}
            and v["config.yaml"] == cfg["original"] and all(len(bytes.fromhex(value)) == 32 for value in v.values())
            for v in generations.values()), "Backup digests")
    require(set(result) == {"sequence", "original", "published", "snapshot"} and result["sequence"] == 402
            and bytes(result["original"]).hex() == cfg["original"] and bytes(result["published"]).hex() == case["approved"]
            and bytes(result["snapshot"]).hex() == generations["402"]["snapshot.db"], "Incorrect application receipt")
    require(len(record) == 372 and record[:16] == b"IFWAPW01IFWREC01" and int.from_bytes(record[16:24], "big") == 402
            and record[24:56].hex() == case["profileId"] and record[68:100].hex() == cfg["original"]
            and int.from_bytes(record[60:68], "big") == cfg["originalBytes"]
            and record[108:140] == bytes(result["snapshot"]) and record[148:180].hex() == case["approved"]
            and int.from_bytes(record[140:148], "big") == case["approvedBytes"]
            and hashlib.sha256(record[8:140]).hexdigest() == generations["402"]["recovery.manifest"], "Wrong original intent")
    require(row["trial"] == cfg["trial"] and baseline["logical"] == case["logical"]
            and row["oldId"] == baseline["oldId"] == record[-48:-24].hex() and row["sampleNs"] >= 0,
            "Wrong trial or original file")
    require(len({record[offset:offset + 24] for offset in range(180, 372, 24)}) == 8
            and row["yamls"] == {
                "rollback": [row["oldId"], 1, cfg["originalBytes"], cfg["original"]],
                "active": [record[-24:].hex(), 1, case["approvedBytes"], case["approved"]],
            }, "Pre-cut YAML contents, link counts or file IDs differ")
    if events["boot"]["mode"] == "wal":
        require(baseline["mainBefore"] == baseline["mainAfter"] and baseline["walBytes"] > 32, "Missing committed WAL edit")


def check_survivors(observations, reference):
    files = observations["files"]
    for seq, members in reference["generations"].items():
        for name, digest in members.items():
            path = f"backups/ifw-backup-{int(seq):016x}/{name}"
            row = files[path]
            require(row is not None and row[3] == digest, "Pre-cut backup differs at " + path)
    for role, path in (("rollback", "profile/ifw-apply-0000000000000192.rollback.yaml"), ("active", "profile/config.yaml")):
        require(files[path] == reference["yamls"][role], "Pre-cut YAML differs at " + path)


def boot(work, media, journal, phase, cfg, fd, *, reference=None, variables="uefi.qcow2", display="gtk"):
    label = phase
    iso = media / (journal+"-"+phase+".iso")
    require(digest(iso) == cfg["media"][iso.name], "Altered read-only DVD")
    console = work / (label+".serial")
    args = ["qemu-system-x86_64", "-name", "ifw-ntfs-powercut", "-nodefaults", "-no-user-config",
            "-machine", "q35,accel=kvm", "-cpu", "host,hv-relaxed=on,hv-vapic=on,hv-spinlocks=0x1fff,hv-time=on",
            "-smp", "4", "-m", "3072M", "-drive", f"if=pflash,unit=0,format=qcow2,readonly=on,file={FIRMWARE}",
            "-drive", f"if=pflash,unit=1,format=qcow2,cache=none,file={variables}",
            "-drive", "if=none,id=windows,format=qcow2,cache=none,file=overlay.qcow2",
            "-device", "ide-hd,drive=windows,bus=ide.0,bootindex=1",
            "-drive", f"if=none,id=qa,format=raw,media=cdrom,readonly=on,file={iso}", "-device", "ide-cd,drive=qa,bus=ide.1",
            "-device", "qemu-xhci,id=pointusb", "-device", "usb-tablet,bus=pointusb.0",
            "-device", "VGA,vgamem_mb=32,xres=1440,yres=900", "-device", "pcie-root-port,id=rdpbridge,bus=pcie.0,chassis=7",
            "-display", display, "-nic", "none", "-rtc", "base=localtime", "-qmp", "unix:monitor.sock,server=on,wait=off",
            "-serial", "file:"+str(console), "-D", str(work/(label+".qemu.log"))]
    SLOT.validate(args)
    args += ["-add-fd", f"fd={fd},set=0,opaque=ifw-guest-slot"]
    save(work / (label+"-command.json"), args)
    case = cfg["contract"]["cases"][journal]
    events = {}
    with supervised_guest(args, work, label, fd) as (child, pidfd):
        deadline = time.monotonic()+950
        while not (work/"monitor.sock").is_socket():
            require(child.poll() is None and time.monotonic() < deadline, "QEMU failed to begin")
            time.sleep(.1)
        disks = qmp(work, "query-block")
        memory = qmp(work, "query-memory-size-summary")
        require(memory == {"base-memory":3221225472,"plugged-memory":0}, "QEMU RAM allocation")
        writable = [d["inserted"] for d in disks if d.get("inserted") and not d["inserted"]["ro"]]
        require(len(writable) == 2 and {Path(d["image"]["filename"]).name for d in writable} == {"overlay.qcow2",variables}
                and all(d["cache"]["direct"] and not d["cache"]["no-flush"] for d in writable), "Unexpected writable devices/cache")
        save(work / (label+"-devices.json"), {"disks":disks,"memory":memory})
        print(journal, phase, "ready for the standard console", work, flush=True)
        offset = 0
        while time.monotonic() < deadline:
            require(child.poll() is None, "QEMU exited before the observation")
            if not console.exists():
                time.sleep(.05)
                continue
            with console.open("rb") as f:
                f.seek(offset)
                buf = f.read()
            complete = buf.rfind(b"\n")+1
            offset += complete
            for line in buf[:complete].splitlines():
                if not line.strip():
                    continue
                # OVMF writes terminal modes to the COM port before Windows starts.
                # Keep the raw stream, and accept only the guest observer's framed records.
                if not line.startswith(b"IFW-NTFS "):
                    require(not events, "Unexpected serial output inside the guest protocol")
                    continue
                row = json.loads(line.removeprefix(b"IFW-NTFS "))
                kind = row["event"]
                require(kind != "error", row)
                require(kind not in events, "Duplicate guest event")
                events[kind] = row
                if kind == "boot":
                    require(row["trial"] == cfg["contract"]["trial"] and row["mode"] == journal and row["phase"] == phase
                            and row["programs"] == cfg["contract"]["programs"], "Wrong test boot")
                    if "compilerTarget" in cfg["contract"]:
                        require(row["compilerTarget"] == "x86_64-pc-windows-gnullvm"
                                and all(row[k] == cfg["contract"][k]
                                        for k in ("compilerTarget", "compilerManifest", "buildArchive")),
                                "Boot used a different publication compiler")
                if kind == "ack":
                    arrival = time.monotonic_ns()
                    check_ack(events, cfg["contract"], case, phase)
                    stats = qmp(work, "query-blockstats")
                    disk, = (d["stats"] for d in stats if d.get("device") == "windows")
                    require(disk["flush_operations"] > 0 and disk["wr_bytes"] > 0, "No guest OS disk writes or flushes")
                    save(work / "ack-before-cut.json", row)
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                    signaled = time.monotonic_ns()
                    require(child.wait(timeout=15) == -signal.SIGKILL, "Unexpected child termination")
                    save(work / "cut.json", {"child":child.pid,"signal":int(signal.SIGKILL),"ackObservedNs":arrival,"signalSentNs":signaled,"guestBlockStats":stats})
                    return events
                if kind == "survivors":
                    require(phase == "recover" and list(events) == ["boot", "survivors"]
                            and row["trial"] == cfg["contract"]["trial"], "Unexpected recovery inventory")
                    save(work / "recovery-inventory.json", row)
                    check_survivors(row["observations"], reference)
                if kind == "recovered":
                    require(phase == "recover" and list(events) == ["boot","survivors","recovered"] and row["trial"] == cfg["contract"]["trial"], "Wrong recovery boot")
                    qmp(work, "system_powerdown")
                    require(child.wait(timeout=120) == 0, "Recovery guest shutdown")
                    return events
            time.sleep(.02)
        raise TimeoutError("The dedicated Windows console did not return its native observation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("mode", choices=("delete","wal"))
    parser.add_argument("--initial-firmware-on-recovery", action="store_true",
                        help="Isolate NTFS recovery by starting the next boot from a copy of the initial test firmware variables")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--uefi", type=Path, required=True)
    parser.add_argument("--relocated-original-chain", type=Path, nargs="+", metavar="DISK",
                        help="original campaign OS disks, in top-to-base order, for a byte-equivalent relocated chain")
    parser.add_argument("--uefi-sha256", help="independently selected QA firmware digest for the relocated chain")
    parser.add_argument("--display", choices=("gtk", "none"), default="gtk",
                        help="use a local graphical console, or the lab's existing headless console control")
    a = parser.parse_args()
    media, work = a.media.resolve(strict=True), a.work.resolve()
    require(work.parent == QA.resolve() and work.name.startswith("ntfs-cut-"), "Fresh private SSD workspace required")
    cfg = json.loads((media/"inputs.json").read_bytes())
    require(cfg["contract"].get("originalBytes", 0) > 0
            and all(cfg["contract"]["cases"][j].get("approvedBytes", 0) > 0 for j in ("delete", "wal")),
            "Prepare fresh media with the independently measured YAML sizes for both journals")
    os.umask(0o077)
    with SHARED["shared_slot"](SLOT) as fd:
        # Keep headroom for the host and stage only the private overlays on its SSD.
        available = next(int(x.split()[1]) for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
        require(available >= 7*1024*1024, "Insufficient host headroom for the 3072 MiB test VM")
        work.mkdir(mode=0o700)
        before = provision(work, a.base, a.uefi, cfg["contract"]["knownBackingImages"],
                           a.relocated_original_chain, a.uefi_sha256)
        try:
            first = boot(work, media, a.mode, "publish", cfg, fd, display=a.display)
            save(work/"first.json", first)
            reference = json.loads((work / "ack-before-cut.json").read_bytes())
            require(reference == first["ack"], "The host's pre-cut record differs")
            between = {n:metadata(work/n) for n in ("uefi.qcow2","overlay.qcow2")}
            # SIGKILL leaves its private QMP Unix socket pathname. Keep its inode as evidence.
            sock = work/"monitor.sock"
            if sock.exists():
                require(sock.is_socket(), "Unexpected QMP pathname")
                sock.rename(work/"publish-monitor.sock")
            frozen = work / "after-cut.qcow2"
            subprocess.run(["cp", "--reflink=always", work/"overlay.qcow2", frozen], check=True)
            fingerprint = digest(frozen)
            require(fingerprint == digest(work/"overlay.qcow2"), "Cannot preserve the untouched crash image")
            variables = "uefi.qcow2"
            if a.initial_firmware_on_recovery:
                variables = "control-uefi.qcow2"
                subprocess.run(["cp", "--reflink=auto", a.uefi, work/variables], check=True)
                require(digest(work/variables) == digest(a.uefi), "Firmware baseline copy")
            save(work/"postcut-inputs.json", {"osOverlay":fingerprint,"originalTestUEFI":digest(a.uefi),
                "firstBootUEFI":digest(work/"uefi.qcow2"),"recoveryUEFI":digest(work/variables),"selected":variables})
            second = boot(work, media, a.mode, "recover", cfg, fd, variables=variables, reference=reference, display=a.display)
            save(work/"second.json", second)
            recovered = second["recovered"]
            require(first["boot"]["boot"] != second["boot"]["boot"] and recovered["confirmed"] == first["ack"]["result"]
                    and recovered["inventory"]["ids"][6] == first["baseline"]["oldId"]
                    and recovered["inventory"]["receipt"] == first["ack"]["receipt"]
                    and recovered["generations"] == reference["generations"] and recovered["yamls"] == reference["yamls"],
                    "Boot, receipt, original identity, YAML or backup bytes disagree")
            require(all(metadata(work/n)[:2] == info[:2] for n,info in between.items()), "Writable disk replaced")
        finally:
            after = {k: [metadata(Path(k)), digest(Path(k))] for k in before}
            save(work / "backing-readback.json", {"before":before, "after":after})
            require(after == before, "Backing inputs changed")

        save(work/"result.json", {"journal":a.mode, "trial":cfg["contract"]["trial"],"revision":cfg["contract"]["revision"],
                                  "media":cfg["media"],"preRebootDisks":between, "sources":before,
                                  "logs":{p.name:digest(p) for p in sorted(work.iterdir()) if p.is_file() and p.suffix in (".serial",".json",".log")}})
        print(a.mode, "verified on two boots", digest(work/"result.json"), flush=True)


if __name__ == "__main__":
    main()
