"""Verify the read-only test DVD and return the original guest evidence on COM1."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile


DISC = Path(__file__).resolve().parents[5]
manifest = json.loads((DISC / "inputs.json").read_bytes())
for name, expected in manifest["files"].items():
    with (DISC / name).open("rb") as src:
        assert hashlib.file_digest(src, "sha256").hexdigest() == expected
report = {"files": manifest["files"], "revision": manifest["revision"]}
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for name in ("runtime", "reader", "powershell"):
        target = work / name
        target.mkdir()
        with zipfile.ZipFile(DISC / (name + ".zip")) as archive:
            for member in archive.infolist():
                path = PurePosixPath(member.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in member.filename or ":" in member.filename:
                    raise ValueError("Unexpected archive member")
                archive.extract(member, target)
    # Execute the verified observer from the private NTFS folder, the same way
    # the original MSI upgrade observer runs from its local checkout.
    for name, expected in manifest["files"].items():
        if name.startswith(("tools/", "packaging/")):
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(DISC / name, target)
            with target.open("rb") as copy:
                assert hashlib.file_digest(copy, "sha256").hexdigest() == expected
    worker = work / "immich-folder-watch-worker.exe"
    shutil.copyfile(DISC / worker.name, worker)
    evidence = work / "evidence"
    cmd = [sys.executable, "-IB", work / Path(__file__).with_name("guest.py").relative_to(DISC), "--worker", worker,
           "--reader", work / "reader/StorageReadback.dll", "--dotnet", work / "runtime/dotnet.exe",
           "--pwsh", work / "powershell/pwsh.exe", "--output", evidence]
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=340)
    if result.returncode:
        report["failedSteps"] = {"installedHandover": (result.stderr + result.stdout)[-7500:]}
    if evidence.is_dir():
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for member in sorted(evidence.rglob("*")):
                if member.is_file() and not member.is_symlink():
                    bundle.write(member, member.relative_to(evidence).as_posix())
        data = raw.getvalue()
        assert len(data) < 12 * 1024**2
        report.update(evidenceZip=base64.b64encode(data).decode("ascii"),
                      evidenceSha256=hashlib.sha256(data).hexdigest())
print(json.dumps(report, ensure_ascii=True))
