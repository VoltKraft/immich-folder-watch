"""Assemble the offline installed-handover DVD from identified release and compiler inputs."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
REPO = PROTO.parents[2]
MEDIA = runpy.run_path(str(PROTO / "windows_media.py"))
sha = MEDIA["digest"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help="Previously verified Windows checkpoint DVD directory")
    parser.add_argument("powershell", type=Path, help="Original Windows x64 PowerShell 7.7.0 ZIP")
    parser.add_argument("output", type=Path, help="New directory for this immutable disc")
    args = parser.parse_args()
    cert = json.loads((args.checkpoint / "inputs.json").read_bytes())
    assert sha(args.checkpoint / "inputs.iso") == cert["dvdSha256"]
    assert sha(args.powershell) == "7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f"
    args.output.mkdir()
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        dvd = Path(tmp)
        for name in ("runtime.zip", "reader.zip", "immich-folder-watch-worker.exe"):
            subprocess.run(["xorriso", "-osirrox", "on", "-indev", args.checkpoint / "inputs.iso",
                            "-extract", "/" + name, dvd / name], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=True)
            assert sha(dvd / name) == cert["files"][name]
        shutil.copyfile(args.powershell, dvd / "powershell.zip")
        sources = [
            REPO / "packaging/windows/Test-InstalledUpgrade.ps1",
            PROTO.parent / "windows-msi-interop/reverse/quit-source.ps1",
            *(PROTO / name for name in ("checkpoint.py", "checkpoint_dates.py", "checkpoint_deletion.py",
                                         "sync_flow.py", "worker_flow.py", "windows_guest.py")),
            HERE.parent / "handover.py", *(HERE / name for name in ("disc_guest.py", "guest.py", "quit.ps1"))]
        for src in sources:
            dst = dvd / src.relative_to(REPO)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        scripts = r"tools\rust-qa\prototype\shipping-handover\windows\disc_guest.py"
        (dvd / "run.ps1").write_text(MEDIA["BOOTSTRAP"].replace("windows_guest.py", scripts), encoding="ascii")
        (dvd / "run.cmd").write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        files = {p.relative_to(dvd).as_posix(): sha(p) for p in sorted(dvd.rglob("*")) if p.is_file()}
        manifest = {"revision": cert["revision"], "files": files, "checkpointDvdSha256": cert["dvdSha256"]}
        (dvd / "inputs.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        iso = args.output / "inputs.iso"
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-iso-level", "3", "-J", "-R",
                        "-V", "IFWHANDOVER", "-o", iso.resolve(), dvd], check=True)
        (args.output / "inputs.json").write_text(json.dumps({**manifest, "dvdSha256": sha(iso)}, indent=2))


if __name__ == "__main__":
    main()
