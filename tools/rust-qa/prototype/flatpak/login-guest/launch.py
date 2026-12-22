"""Offline preflight or a single locked Fedora Workstation Live login trial."""
import argparse
from functools import partial
import json
import os
from pathlib import Path
import pwd
import re
import selectors
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources as src
from sources import AREA, HERE, ISO, RUNTIME_DIR, media, menu, require, sha
import relay

# Both deployments, the application and ext4 overhead must fit alongside
# Flatpak's free-space reserve, including while importing the GL bundle.
STORE_MIB = 2048
STORE_BYTES = STORE_MIB * 1024**2
REPORT_ALLOWANCE = 4 * 1024**2
BUDGET = 6 * 1024**3
STAGES = ("supervisor", "live", "live-account", "graphical", "first-session", "install", "peer", "enable", "logout", "signed-out",
          "photo", "second-session", "reopen", "complete")


def work_area(revision):
    return src.private_root()/"checks"/AREA.name if revision in src.PRIVATE_REVISIONS else AREA


def capacity(extra, area=AREA):
    seen = set()
    total = 0
    for path in media.entries(area):
        stat = path.lstat()
        if path.is_file() and (stat.st_dev, stat.st_ino) not in seen:
            total += stat.st_size
            seen.add((stat.st_dev, stat.st_ino))
    require(total+extra < BUDGET and shutil.disk_usage(area).free > extra, "Check the 6 GiB preparation budget")
    return total+extra


def prepare(build, trial, bundles, revision=media.REVISION, *, upload=False):
    area = work_area(revision)
    runtime = area/RUNTIME_DIR.name
    src.verify_iso(area)
    bundle, pin = src.package(revision)
    pins = src.original_inputs()
    require(set(bundles) == {s+".flatpak" for s in pins["runtime"]}, "Both reviewed runtime bundles required")
    capacity(sum((runtime/name).stat().st_size for name in bundles)+355*1024**2, area)
    src.boot_files(build, area)
    seed = build/"seed"
    seed.mkdir()
    (seed/"trial-id").write_text(trial+"\n")
    for f in ("observe.py", "boot.py", "bundle_install.py", "editor_diagnostics.py", "activation.py"):
        shutil.copyfile(HERE/f, seed/f)
    shutil.copyfile(src.MENU/"relay.py", seed/"relay.py")
    for name in (*menu.DRIVERS, "prototype/flatpak/login_profiles.py"):
        target = seed/"drivers"/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(menu.source(name))
    if revision == media.REVISION:
        require(pins["bundles"] == [pin], "The original menu receipt differs")
        shutil.copyfile(menu.INPUTS, seed/"inputs.json")
        src.checked(seed/"inputs.json", menu.INPUT_SHA)
    else:
        (seed/"inputs.json").write_text(json.dumps(dict(bundles=[pin],runtime=pins["runtime"]),indent=2)+"\n")
    shutil.copyfile(bundle, seed/bundle.name)
    shutil.copyfile(src.TRUST, seed/"flathub.gpg")
    src.checked(seed/"flathub.gpg", src.TRUST_SHA)
    src.checked(seed/bundle.name, pin["sha256"])
    for name, digest in bundles.items():
        src.checked(runtime/name, digest)
        os.link(runtime/name, seed/name)
    if upload:
        import end_host
        end_host.seed_files(seed, revision)
    inputs = seed/"inputs.sha256"
    inputs.write_text("".join(f"{sha(p)}  {p.relative_to(seed)}\n" for p in media.entries(seed) if p.is_file()))
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "IFWLOGIN", "-J", "-r",
                    "-o", build/"seed.iso", seed], check=True)
    return dict(trial=trial, revision=revision, driverRevision=media.REVISION, iso=src.ISO_SHA, checksum=src.SUMS_SHA,
                key=src.fedora.FINGERPRINT, boot={k:v[2] for k,v in src.BOOT.items()},
                package=pin, runtimes=pins["runtime"], bundles=bundles,
                inputs=sha(inputs), seed=sha(build/"seed.iso"), verified=False,
                storeMiB=STORE_MIB, projectedBytes=capacity(STORE_BYTES+REPORT_ALLOWANCE, area))


def command(trial, peer, monitor, *, area=AREA):
    require(re.fullmatch("[a-f0-9]{32}", trial), "Invalid trial identifier")
    # Keep the ISO's Live root and media self-test. The stock systemd generator
    # runs the guest-only helper as a regular service and powers down on exit.
    args = ('root=live:CDLABEL=Fedora-WS-Live-45 rd.live.image rd.live.check console=tty0 '
            'systemd.run="/usr/bin/udevadm settle" '
            'systemd.run="/usr/bin/mount -o ro,nosuid,nodev /dev/vda /mnt" '
            'systemd.run="/usr/bin/python3 -IB /mnt/boot.py" '
            'systemd.run_success_action=poweroff systemd.run_failure_action=poweroff')
    return ["qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host", "-smp", "3", "-m", "4096",
            "-smbios", "type=1,product=IFW-Login-QA,serial="+trial,
            "-kernel", "linux", "-initrd", "initrd", "-append", args, "-cdrom", str(area/ISO),
            "-nic", "none", "-display", "none", "-vga", "virtio", "-serial", "stdio", "-no-reboot",
            "-drive", "file=seed.iso,if=virtio,format=raw,readonly=on",
            "-drive", "file=store.raw,if=virtio,format=raw",
            *([] if peer is None else ["-chardev", f"socket,id=menu,fd={peer}", "-device", "virtio-serial-pci",
                                       "-device", "virtserialport,chardev=menu,name=org.ifw.menu"]),
            "-chardev", f"socket,id=keys,fd={monitor}", "-mon", "chardev=keys,mode=readline"]


def validate_transfer(events, report, counts):
    sequence = [e["stage"] for e in events]
    expected = list(STAGES)
    expected[expected.index("second-session"):expected.index("second-session")] = ["greeter"] * min(sequence.count("greeter"), 3)
    require(sequence == expected
            and all(e["trial"] == report["trial"] for e in events), "Incomplete GDM login cycle")
    data = events[-1]
    require(data["enforcing"] is True and data["loopback"] is True and data["gnome"].startswith("GNOME Shell 51."),
            "Unexpected guest environment")
    first, second = data["first"], data["second"]
    event_map = {event["stage"]: event for event in events}
    for session, event in zip((first, second), (event_map["first-session"], event_map["second-session"])):
        require(session["Name"] == "liveuser" and int(session["User"]) >= 1000 and session["Class"] == "user"
                and session["Seat"] == "seat0" and session["Remote"] == "no" and session["Type"] == "wayland"
                and session["State"] == "active" and session["Service"] in ("gdm-autologin", "gdm-password")
                and session.get("Active") == "yes" and session.get("LockedHint") == "no"
                and session["Id"] == event["session"] and session["Id"], "Expected an active local GDM user")
    require(first["Id"] != second["Id"] and first["User"] == second["User"], "Wrong user or previous session")
    for name, session in (("enable",first), ("logout",first), ("reopen",second)):
        stage = event_map[name]
        require(stage.get("session") == session["Id"] and stage.get("foreground") is True
                and stage.get("sessionCheck") == "active" and (stage.get("activation") is False
                or (stage.get("activation") is True and name == "enable" and first["Service"] == "gdm-autologin")),
                "The expected unlocked Live session must own the foreground")
    pin = report["package"]
    require(data["installed"] == dict(commit=pin["commit"], images=pin["images"]), "Unexpected installed Flatpak")
    a,b = data["enabled"], data["reopened"]
    pids = [owner[role] for owner in (a,b) for role in ("editor","worker","shell")]
    require(all(menu.positive(p) for p in pids) and len(set(pids)) == 6 and a["empty"] is True
            and b["portalLogin"] is True and b["activatedSameOwner"] is True and menu.digest(a["entry"])
            and a["entry"] == b["entry"] and menu.positive(a["database"]) and a["database"] == b["database"],
            "Expected the registered watcher and its original profile")
    require(data["media"] == dict(sha256=b["sha256"], bytes=b["bytes"]) and menu.digest(b["sha256"])
            and menu.positive(b["bytes"]) and str(uuid.UUID(b["asset"])) == b["asset"], "Invalid account mapping")
    upload = dict(status=201, id=b["asset"], bytes=b["bytes"], sha256=b["sha256"])
    require(counts == dict(uploads=1, originals=2, upload=upload, readbacks=[dict(upload,status=200)]*2),
            "Wrong login transfer")


def validate(events, report, counts):
    validate_transfer(events, report, counts)
    activation = events[-1]["reopened"].get("activation")
    require(isinstance(activation, dict) and activation.get("tray") is False
            and all(activation.get(key) is True for key in ("visibleAtLogin", "hiddenBeforeLaunch",
                    "visibleAfterLaunch", "settingsChecked", "sameBusOwner", "sameHiddenPair"))
            and activation.get("revision") == report["package"]["revision"][:12],
            "Missing trayless editor Close, second launch or checked login setting")


def historical_transfer():
    """Replay the pinned pre-activation observation only. Never admit it as a new launch."""
    folder = AREA/"run-bb98cf11-05"
    src.checked(folder/"verified.json", "c2c859123f65287c428dd15f5e4cc82ebaf0dc20865fe4a8b61be6819f5a8f69")
    report = json.loads((folder/"verified.json").read_bytes())
    src.checked(folder/"events.jsonl", report["events"])
    src.checked(folder/"inputs.sha256", report["inputs"])
    src.checked(folder/"relay.json", "39f8aa298d0ebb7a76f524f01d2684e65cb72c557e4b4936561ad0e1b3264649")
    src.checked(folder/"prepared.json", "293a9db92127b95453146853b170f8972bc8fb016b9b8e0b545623d7f9621330")
    events = [json.loads(line) for line in (folder/"events.jsonl").read_text().splitlines()]
    validate_transfer(events, report, report["transfers"])
    return dict(revision=report["revision"], transfer=True, activationVerified=False)


def consume(process, keys, trial, log, events, *, upload=False):
    deadline = time.monotonic()+960
    buffer = b""
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError("Workstation guest timeout")
            if not selector.select(1):
                continue
            data = os.read(process.stdout.fileno(), 8192)
            if not data:
                break
            buffer += data
            require(len(buffer)<65536, "Oversize guest report")
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n",1)
                if not line.startswith(b"IFW-LOGIN "):
                    continue
                event = json.loads(line[10:])
                if upload:
                    import end_host
                    require(event["trial"] == trial, "Wrong guest trial")
                    end_host.stage(events, event)
                    if event["stage"] == "greeter":
                        keys.sendall(b"sendkey ret\n")
                else:
                    require(event["trial"] == trial and event["stage"] in (*STAGES,"greeter","failed","observer-failure"),
                            "Unexpected guest marker")
                    if event["stage"] == "greeter":
                        require([e["stage"] for e in events if e["stage"] != "greeter"] == list(STAGES[:STAGES.index("second-session")])
                                and sum(e["stage"]=="greeter" for e in events) < 3, "Unexpected greeter")
                        keys.sendall(b"sendkey ret\n")
                events.append(event)
                log.write(json.dumps(event)+"\n")
                log.flush()
    require(process.wait(timeout=10) == 0, "Workstation guest failed")


def launch(build, out, report):
    require(Path.home()==Path(pwd.getpwuid(os.getuid()).pw_dir) and Path("/dev/kvm").is_char_device(),
            "Use the normal local account and shared KVM guest slot")
    with (build/"store.raw").open("xb") as disk:
        disk.truncate(STORE_BYTES)
    subprocess.run(["mkfs.ext4","-q","-L","IFWSTORE","-m","0","-N","100000",build/"store.raw"],check=True)
    guest_command = partial(command, area=work_area(report["revision"]))
    if report.get("logoutUpload"):
        import end_host
        return end_host.launch(build, out, report, guest_command, consume)
    events, trace, errors, counts = [], [], [], relay.observations()
    host, peer = socket.socketpair()
    keys, monitor = socket.socketpair()
    args = guest_command(report["trial"],peer.fileno(),monitor.fileno())
    with host, peer, keys, monitor, menu.SLOT["_locked_args"](args,menu.SLOT["SLOT"]) as (cmd,slot), \
            menu.fixture(build/"seed/drivers/prototype/immich_server.py") as (_,api), (out/"events.jsonl").open("x") as log:
        def pump():
            try:
                relay.forward(host,api,counts,trace)
            except Exception:
                errors.append("relay")
        thread = threading.Thread(target=pump,daemon=True)
        with subprocess.Popen(cmd,cwd=build,pass_fds=(slot,peer.fileno(),monitor.fileno()),stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE) as guest:
            peer.close()
            monitor.close()
            thread.start()
            try:
                consume(guest,keys,report["trial"],log,events)
            finally:
                if guest.poll() is None:
                    guest.kill()
                    guest.wait()
                thread.join(18)
                (out/"relay.json").write_text(json.dumps(trace,indent=2)+"\n")
    require(not thread.is_alive() and not errors, "Private relay did not finish normally")
    validate(events, report, counts)
    report.update(transfers=counts,events=sha(out/"events.jsonl"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export",action="store_true")
    parser.add_argument("--attempt",type=int)
    parser.add_argument("--revision", choices=sorted(src.PACKAGES), default=media.REVISION)
    parser.add_argument("--launch",action="store_true")
    parser.add_argument("--logout-upload", action="store_true", help="Separate three-session held upload test")
    args = parser.parse_args()
    require(not args.logout_upload or (not args.export and args.revision in src.LOGOUT_REVISIONS),
            "Select a reviewed session-end package for the held upload check")
    require(__debug__, "Keep Python checks enabled")
    os.umask(0o077)
    if args.export:
        require(args.revision not in src.PRIVATE_REVISIONS, "Use the reviewed runtime exports for the private build")
        require(not args.launch and args.attempt is None, "Separate export and boot")
        src.export_runtimes(RUNTIME_DIR)
        return
    require(args.attempt and 1 <= args.attempt <= 99, "Use a fresh attempt number")
    prefix = "run" if args.launch else "preflight"
    if args.logout_upload:
        prefix += "-logout-upload"
    if args.revision != media.REVISION:
        prefix += "-"+args.revision[:8]
    area = work_area(args.revision)
    out = area/f"{prefix}-{args.attempt:02}"
    out.mkdir(mode=0o700)
    receipt = area/"runtime-receipt.json"
    if args.launch:
        if args.revision in src.PRIVATE_REVISIONS:
            src.checked(receipt, src.LOCAL_RUNTIME_RECEIPT)
        baseline = json.loads(receipt.read_bytes())
        require(baseline["verified"] is True, "Check both exported runtimes offline")
        bundles = baseline["bundles"]
    else:
        bundles = src.verify_bundles(area/RUNTIME_DIR.name)
        if not receipt.exists():
            with receipt.open("x") as stream:
                stream.write(json.dumps(dict(bundles=bundles, verified=True),indent=2)+"\n")
        if args.revision in src.PRIVATE_REVISIONS:
            src.checked(receipt, src.LOCAL_RUNTIME_RECEIPT)
            require(json.loads(receipt.read_bytes())["bundles"] == bundles, "Different private runtime exports")
    with tempfile.TemporaryDirectory(dir=area) as tmp:
        build = Path(tmp)
        report = prepare(build, uuid.uuid4().hex, bundles, args.revision, upload=args.logout_upload)
        if args.logout_upload:
            report["logoutUpload"] = True
        shutil.copyfile(build/"seed/inputs.sha256",out/"inputs.sha256")
        (out/"prepared.json").write_text(json.dumps(report,indent=2)+"\n")
        if args.launch:
            try:
                launch(build,out,report)
            finally:
                src.verify_iso(area)
                src.checked(build/"seed.iso",report["seed"])
                for name, digest in report["boot"].items():
                    src.checked(build/name,digest)
            report["verified"] = True
            (out/"verified.json").write_text(json.dumps(report,indent=2)+"\n")
    print(out)


if __name__ == "__main__":
    main()
