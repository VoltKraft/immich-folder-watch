"""Run GNOME inventory, folder scope or large deletion under a separate Linux x64 inotify UID."""
import argparse
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
EDITOR = "immich-folder-watch"
WORKER = EDITOR + "-worker"
SCRIPTS = ("gnome_inventory_uid.py", "gnome_desktop.py", "gnome_scan.py", "gnome_final_inventory.py", "sync_flow.py",
           "worker_flow.py", "native_watch.py", "upload_new_final_inventory.py", "upload_new_stop.py")
SCOPE = ("--new-folder-scope", "root")
DELETION = ("--large-deletion", "trash")
BATCH = ("--upload-batch-interval",)
EXTRA_SCRIPTS = {
    (): (),
    SCOPE: ("gnome_folder_scope.py", "gnome_logs.py", "accepted_clock.py"),
    BATCH: ("gnome_upload_queue_order.py", "upload_batch_interval.py",
            "upload_queue_order.py", "overlapping_uploads.py"),
    DELETION: ("gnome_large_deletion.py", "large_folder_deletion.py", "large_folder_moves.py",
               "gnome_logs.py", "accepted_clock.py"),
}
SYSTEM = ("/usr/bin", "/usr/lib64", "/usr/libexec", "/usr/share", "/etc/fonts", "/etc/ld.so.cache")
ICD = "/usr/share/vulkan/icd.d/lvp_icd.x86_64.json"
ETC = {"passwd": "observer:x:65532:65532:Test user:/tmp:/bin/false\n", "group": "observer:x:65532:\n",
       "machine-id": "12a12a12a12a12a12a12a12a12a12a12\n"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage(area, exe, case=()):
    """Match the copied siblings to the portable checksums before sharing the disposable copies."""
    image = runpy.run_path(str(HERE / "native_watch_container.py"))["IMAGE"]
    payload = area / "trial"
    payload.mkdir()
    checksums = exe.with_name("SHA256SUMS").read_text().splitlines()
    if exe.name != EDITOR:
        raise ValueError("Supply the packaged Linux editor")
    inputs = {}
    scripts = SCRIPTS + EXTRA_SCRIPTS[case]
    for name in (EDITOR, WORKER, "REVISION.txt", *scripts):
        source = (HERE if name in scripts else exe.parent) / name
        target = payload / name
        shutil.copyfile(source, target)
        target.chmod(0o555 if name in (EDITOR, WORKER) else 0o444)
        inputs[name] = digest(target)
        if name not in scripts and [s for s in checksums if s.endswith("  " + name)] != [inputs[name] + "  " + name]:
            raise ValueError("Different package input " + name)
    revision = (payload / "REVISION.txt").read_text().strip()
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected the full package revision")
    payload.chmod(0o755)
    for name, body in ETC.items():
        (area / name).write_text(body)
        (area / name).chmod(0o444)
    return dict(image=image, uid=65532, sourceRevision=revision, inputs=inputs, systemPaths=SYSTEM)


def command(area, image, preflight, case=()):
    """Only private copies receive SELinux labels. Host system paths exclude nested mounts."""
    args = ["docker", "run", "--rm", "--pull=never", "--network=none", "--read-only", "--log-driver=none",
            "--user", "65532:65532", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=2g", "--memory-swap=2g", "--pids-limit=512", "--cpus=2", "--shm-size=128m",
            "--tmpfs", "/tmp:rw,nodev,nosuid,noexec,size=1536m,mode=1777", "--workdir=/tmp",
            "--env", "HOME=/tmp", "--env", "PATH=/usr/bin:/bin", "--env", "LC_ALL=C.UTF-8",
            "--env", "LIBGL_ALWAYS_SOFTWARE=1", "--env", "VK_DRIVER_FILES=" + ICD, "--env", "LP_NUM_THREADS=2",
            "--volume", f"{area}/trial:/trial:ro,Z"]
    for path in SYSTEM:
        args += ["--mount", f"type=bind,src={path},dst={path},readonly,bind-recursive=disabled"]
    for name in ETC:
        args += ["--volume", f"{area}/{name}:/etc/{name}:ro,Z"]
    return [*args, image, "/usr/bin/timeout", "220", "/usr/bin/python3", "-B", "/trial/gnome_inventory_uid.py",
            "--inside-preflight" if preflight else "--inside", *case]


def probe():
    """Check the isolated observer's dependencies and sixteen independent watch descriptors."""
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio
    from PIL import Image
    import gnome_desktop
    import gnome_final_inventory
    import native_watch

    if os.getuid() != 65532 or os.getgid() != 65532 or {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise RuntimeError("Unexpected identity or network")
    status = Path("/proc/self/status").read_text()
    if not re.search(r"^CapEff:\s*0+$", status, re.M) or not re.search(r"^NoNewPrivs:\s*1$", status, re.M):
        raise RuntimeError("Unexpected process privileges")
    for tool in ("gnome-shell", "pipewire", "wireplumber", "gst-launch-1.0", "dbus-run-session", "dbus-daemon",
                 "dbus-update-activation-environment", "dbus-monitor", "gdbus", "gsettings", "stdbuf"):
        if not shutil.which(tool):
            raise FileNotFoundError(tool)
    if not Path(ICD).is_file() or not Gio.SettingsSchemaSource.get_default().lookup("org.gnome.desktop.interface", True):
        raise RuntimeError("Missing software renderer or GNOME settings schemas")
    libc = ctypes.CDLL(None, use_errno=True)
    with tempfile.TemporaryDirectory() as work, ExitStack() as stack:
        expected = set()
        for index in range(16):
            path = Path(work) / str(index)
            path.mkdir()
            fd = libc.inotify_init1(os.O_CLOEXEC)
            if fd < 0:
                raise OSError(ctypes.get_errno(), "inotify_init1")
            stack.callback(os.close, fd)
            if libc.inotify_add_watch(fd, os.fsencode(path), 0x100) < 0:  # IN_CREATE
                raise OSError(ctypes.get_errno(), "inotify_add_watch")
            expected.add(path.stat().st_ino)
        if not expected <= native_watch.registered_inodes(os.getpid()):
            raise RuntimeError("Missing inotify records in fdinfo")
    return dict(uid=os.getuid(), watchDescriptors=len(expected), pillow=Image.__version__,
                python=sys.version.split()[0], capabilities=0, network="loopback")


def inside(preflight, case=()):
    """Leave session logs and private profiles on tmpfs. Return only the bounded trial report."""
    report = dict(preflight=probe())
    if case == SCOPE:
        import gnome_folder_scope
    elif case == DELETION:
        import gnome_large_deletion
    elif case == BATCH:
        import gnome_upload_queue_order
        import upload_batch_interval
    if not preflight:
        output = Path("/tmp/observation")
        flags = case or ("--check-final-inventory",)
        process = subprocess.run([sys.executable, "-B", HERE / "gnome_desktop.py", "--exe", HERE / EDITOR,
                                  *flags, "--output", output], capture_output=True, timeout=200)
        if process.returncode:
            log = output / "private-session.log"
            data = log.read_bytes() if log.is_file() else process.stderr
            report["failure"] = dict(exit=process.returncode,
                                     frames=re.findall(r'File "/trial/([a-z_]+\.py)", line (\d+)', data.decode(errors="replace")))
        else:
            report["result"] = json.loads((output / "result.json").read_bytes())
    print(json.dumps(report))


def verify(result, inputs):
    """Require the exact pair, three distinct workers, one delayed upload and an ordinary Quit."""
    expected = {name: inputs[name] for name in (EDITOR, WORKER)}
    if (result["sha256"] != expected or result["protocol"] != "Wayland" or not result["normalQuit"]
            or len(result["watchers"]) != 3 or len(set(result["watchers"])) != 3
            or result["nativeSources"] != 16 or result["periodicOnlySources"] != 1
            or not 0 <= result["stopSeconds"] < result["localIntervalSeconds"] == 120
            or result["uploadsBeforeRestart"] != 0 or result["matchingUploadsAfterTwoStarts"] != 1
            or result["soleMapping"] != [["arrival.jpg", "synthetic-photo-id", 0, 0]]):
        raise ValueError("Unexpected final inventory result")


def verify_batch(result, inputs):
    """Keep admission, HTTP dispatch and the five restarted mappings distinct."""
    expected = {name: inputs[name] for name in (EDITOR, WORKER)}
    batch = result["trials"]["batch-interval"]
    sessions = result["sessions"]
    automatic = [item["name"] for item in batch["uploads"][:-1]]
    if (result["executableSha256"] != expected or result["session"] != "wayland"
            or len(sessions) != 2 or any(len({s[k] for s in sessions}) != 2 for k in ("editorPid", "watcherPid"))
            or batch["previous"] or not batch["firstFromLaunch"] >= 15.5
            or not 0 <= batch["fullAfterFirst"] < 15 or not batch["nextPartialFromFull"] >= 15.5
            or any(batch[k]["pending"] != 1 for k in ("firstQueue", "nextQueue"))
            or not 0 <= batch["manualScanSeconds"] < 8
            or len(batch["restartRows"]) != 5 or len(batch["uploads"]) != 6 or len(set(automatic)) != 5
            or {row[1] for row in batch["restartRows"]} != set(automatic) or "manual-scan.jpg" in automatic
            or batch["uploads"][-1]["name"] != "manual-scan.jpg"):
        raise ValueError("Unexpected upload batch result")


def verify_scope(result, inputs):
    """Only new child arrivals after opt-in and restart join the initial root upload."""
    expected = {name: inputs[name] for name in (EDITOR, WORKER)}
    final = ["child/after-opt-in.jpg", "child/after-restart.jpg", "root.jpg"]
    pids = result["watcherPids"]
    if (result["sha256"] != expected or result["protocol"] != "wayland"
            or not isinstance(pids, list) or len(pids) != 3 or not all(type(p) is int and p > 0 for p in pids)
            or len(set(pids)) != 3 or result["initialIncludeSubdirectories"] is not False
            or result["initialUploads"] != ["root.jpg"] or result["initialMappings"] != ["root.jpg"]
            or result["explicitScopeAfterRestart"] is not True
            or result["uploadsAfterOptInAndRestart"] != final or result["mappingsAfterRestart"] != final):
        raise ValueError("Unexpected new folder scope result")


def verify_deletion(result, inputs):
    """Check that the 257th photo alone reached recoverable trash across restart."""
    expected = {name: inputs[name] for name in (EDITOR, WORKER)}
    before, after = result["before"], result["after"]
    pids = result["watcherPids"]
    if (result["sha256"] != expected or result["protocol"] != "Wayland" or result["normalQuit"] is not True
            or len(pids) != 2 or not all(type(p) is int and p > 0 for p in pids) or pids[0] == pids[1]
            or result["initialFiles"] != 257 or result["otherOriginalsUnchanged"] != 256
            or result["initialHandles"] != {"count": 256, "tail": False}
            or len(before) != 5 or before[1:] != ["photo-256", "Large Album", 0, None]
            or len(after) != 5 or after[:3] != before[:3] or after[3] != 1 or not after[4]
            or result["trashed"] is not True
            or result["mutations"] != [["DELETE", "/api/assets", {"ids": ["photo-256"], "force": False}]]
            or result["afterRestartLabel"] != "0 uploaded  ·  0 downloaded  ·  256 unchanged  ·  0 pending  ·  0 failed"):
        raise ValueError("Unexpected large deletion result")


def run(exe, output, preflight, case=()):
    output.mkdir(mode=0o700)

    def save(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")

    with tempfile.TemporaryDirectory(prefix="ifw-gnome-inventory-") as private:
        area = Path(private)
        receipt = stage(area, exe, case)
        save("inputs.json", receipt)
        result = subprocess.run(command(area, receipt["image"], preflight, case), check=True, stdout=subprocess.PIPE,
                                timeout=245)
        report = json.loads(result.stdout)
        save("preflight.json", report["preflight"])
        if "failure" in report:
            save("failure.json", report["failure"])
            raise RuntimeError(f"GNOME inventory failed at {report['failure']['frames']}")
        if not preflight:
            check = {(): verify, SCOPE: verify_scope, DELETION: verify_deletion, BATCH: verify_batch}[case]
            check(report["result"], receipt["inputs"])
            save("result.json", report["result"])


if __name__ == "__main__":
    if sys.argv[1:2] in (["--inside"], ["--inside-preflight"]) and tuple(sys.argv[2:]) in EXTRA_SCRIPTS:
        inside(sys.argv[1] == "--inside-preflight", tuple(sys.argv[2:]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--exe", type=Path, required=True, help="Extracted Linux x64 editor beside the worker")
        parser.add_argument("--output", type=Path, required=True, help="New private evidence directory")
        parser.add_argument("--preflight", action="store_true", help="Check container prerequisites without starting GNOME")
        cases = parser.add_mutually_exclusive_group()
        cases.add_argument("--large-deletion", choices=["trash"], help="Check unlink of the 257th photo")
        cases.add_argument("--new-folder-scope", choices=["root"], help="Check the default folder and explicit opt-in")
        cases.add_argument("--upload-batch-interval", action="store_true", help="Check partial and full upload batches")
        options = parser.parse_args()
        case = ()
        if options.large_deletion:
            case = DELETION
        elif options.new_folder_scope:
            case = SCOPE
        elif options.upload_batch_interval:
            case = BATCH
        run(options.exe, options.output, options.preflight, case)
