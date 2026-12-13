"""Run GNOME final inventory or folder scope under a separate Linux x64 inotify UID."""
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
SCOPE_SCRIPTS = ("gnome_folder_scope.py", "gnome_logs.py", "accepted_clock.py")
SYSTEM = ("/usr/bin", "/usr/lib64", "/usr/libexec", "/usr/share", "/etc/fonts", "/etc/ld.so.cache")
ICD = "/usr/share/vulkan/icd.d/lvp_icd.x86_64.json"
ETC = {"passwd": "observer:x:65532:65532:Test user:/tmp:/bin/false\n", "group": "observer:x:65532:\n",
       "machine-id": "12a12a12a12a12a12a12a12a12a12a12\n"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage(area, exe, folder_scope=False):
    """Match the copied siblings to the portable checksums before sharing the disposable copies."""
    image = runpy.run_path(str(HERE / "native_watch_container.py"))["IMAGE"]
    payload = area / "trial"
    payload.mkdir()
    checksums = exe.with_name("SHA256SUMS").read_text().splitlines()
    if exe.name != EDITOR:
        raise ValueError("Supply the packaged Linux editor")
    inputs = {}
    scripts = SCRIPTS + SCOPE_SCRIPTS if folder_scope else SCRIPTS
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


def command(area, image, preflight, folder_scope=False):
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
            "--inside-preflight" if preflight else "--inside", *(["--new-folder-scope", "root"] if folder_scope else [])]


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


def inside(preflight, folder_scope=False):
    """Leave session logs and private profiles on tmpfs. Return only the bounded trial report."""
    report = dict(preflight=probe())
    if folder_scope:
        import gnome_folder_scope
    if not preflight:
        output = Path("/tmp/observation")
        flags = ["--new-folder-scope", "root"] if folder_scope else ["--check-final-inventory"]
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


def run(exe, output, preflight, folder_scope=False):
    output.mkdir(mode=0o700)

    def save(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")

    with tempfile.TemporaryDirectory(prefix="ifw-gnome-inventory-") as private:
        area = Path(private)
        receipt = stage(area, exe, folder_scope)
        save("inputs.json", receipt)
        result = subprocess.run(command(area, receipt["image"], preflight, folder_scope), check=True, stdout=subprocess.PIPE,
                                timeout=245)
        report = json.loads(result.stdout)
        save("preflight.json", report["preflight"])
        if "failure" in report:
            save("failure.json", report["failure"])
            raise RuntimeError(f"GNOME inventory failed at {report['failure']['frames']}")
        if not preflight:
            check = verify_scope if folder_scope else verify
            check(report["result"], receipt["inputs"])
            save("result.json", report["result"])


if __name__ == "__main__":
    if sys.argv[1:2] in (["--inside"], ["--inside-preflight"]) and sys.argv[2:] in ([], ["--new-folder-scope", "root"]):
        inside(sys.argv[1] == "--inside-preflight", bool(sys.argv[2:]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--exe", type=Path, required=True, help="Extracted Linux x64 editor beside the worker")
        parser.add_argument("--output", type=Path, required=True, help="New private evidence directory")
        parser.add_argument("--preflight", action="store_true", help="Check container prerequisites without starting GNOME")
        parser.add_argument("--new-folder-scope", choices=["root"], help="Check the default folder and explicit opt-in")
        options = parser.parse_args()
        run(options.exe, options.output, options.preflight, options.new_folder_scope == "root")
