"""Read the synthetic transaction from a frozen, unmounted Windows test overlay."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import sqlite3
import struct
import subprocess
import tempfile
from uuid import UUID


BASIC_DATA = UUID("EBD0A0A2-B9E5-4433-87C0-68B6B72699C7")
TABLES = ("owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs")
SAVED_FILES = ("config.yaml", "snapshot.db", "recovery.manifest")
QA = Path.home() / ".local/share/ifw-qa/server2025-x64"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def transaction_members():
    paths = ["profile/config.yaml", "profile/writer.lock", "profile/settings-transactions"]
    paths.extend("profile/sync-state.db" + suffix for suffix in ("", "-wal", "-shm", "-journal"))
    prefix = "ifw-apply-0000000000000192"
    paths.extend(f"profile/{prefix}.{suffix}" for suffix in
                 ("rollback.yaml", "candidate.yaml", "receipt", "applied", "withdrawn"))
    paths.extend([f"backups/{prefix}.manifest", "backups/ifw-settings-0000000000000192/proposed.yaml"])
    for folder in ("before-publication", "backups/ifw-backup-0000000000000002", "backups/ifw-backup-0000000000000192"):
        paths.extend(f"{folder}/{name}" for name in SAVED_FILES)
    return paths


def extract_partition(image, temp):
    gpt = temp / "gpt"
    subprocess.run(["qemu-img", "dd", "-f", "qcow2", "bs=512", "count=34", f"if={image}", f"of={gpt}"],
                   check=True, capture_output=True)
    data = gpt.read_bytes()
    require(data[512:520] == b"EFI PART", "The test image must use GPT")
    sectors, count, size = struct.unpack_from("<QII", data, 512 + 72)
    require(sectors == 2 and 0 < count <= 128 and size == 128, "Unexpected GPT entries")
    matches = []
    for index in range(count):
        start = sectors * 512 + size * index
        if UUID(bytes_le=data[start:start + 16]) == BASIC_DATA:
            first, last = struct.unpack_from("<QQ", data, start + 32)
            matches.append((first * 512, (last - first + 1) * 512))
    require(len(matches) == 1 and 4 * 1024**3 < matches[0][1] < 120 * 1024**3,
            "Expected one Windows test data partition")
    offset, length = matches[0]
    require(shutil.disk_usage(temp).free > length + 1024**3, "Insufficient space for NTFS extraction")
    raw = temp / "partition"
    require("," not in str(image), "Unexpected QEMU option delimiter in image path")
    spec = f"driver=raw,offset={offset},size={length},file.driver=qcow2,file.file.driver=file,file.file.filename={image}"
    subprocess.run(["qemu-img", "convert", "-m", "1", "-T", "none", "-S", "4k", "-O", "raw", "--image-opts", spec, raw],
                   check=True, capture_output=True)
    with raw.open("rb") as stream:
        boot = stream.read(512)
    require(boot[3:11] == b"NTFS    ", "The extracted partition must be NTFS")
    return raw, {"offset": offset, "length": length, "volumeSerial": int.from_bytes(boot[72:80], "little")}


def capture(raw, area, output):
    listing = subprocess.run(["ntfsls", "-f", "-a", "-p", area, raw], capture_output=True)
    if listing.returncode:
        return {"directoryReadable": False, "exit": listing.returncode,
                "diagnostic": listing.stderr.decode(errors="replace").strip()}
    directories = {area: listing.stdout.decode().splitlines()}

    def children(path):
        if path not in directories:
            parent, name = path.rsplit("/", 1)
            if name in children(parent):
                members = subprocess.check_output(["ntfsls", "-f", "-a", "-p", path, raw])
                directories[path] = members.decode().splitlines()
            else:
                directories[path] = []
        return directories[path]

    files = {}
    for relative in transaction_members():
        directory, name = relative.rsplit("/", 1)
        if name not in children(f"{area}/{directory}"):
            files[relative] = None
            continue
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            subprocess.run(["ntfscat", "-f", raw, f"{area}/{relative}"], check=True, stdout=stream)
        files[relative] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    return {"directoryReadable": True, "files": files}


def logical_state(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        require(conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failed")
        schema = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
        rows = {t: conn.execute(f"SELECT rowid,* FROM {t} ORDER BY rowid").fetchall() for t in TABLES}
        state = [conn.execute("PRAGMA user_version").fetchone()[0], schema, rows]
    return hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inspect(image, media, out):
    work = image.parent
    require(work.parent == QA.resolve() and work.name.startswith("ntfs-cut-"), "Select a private test trial")
    require(image.name in ("post-control-frozen.qcow2", "after-cut.qcow2"), "Select a frozen test overlay")
    config = json.loads((media / "inputs.json").read_bytes())["contract"]
    first = json.loads((work / "first.json").read_bytes())
    journal = first["boot"]["mode"]
    require(journal in ("wal", "delete") and config["trial"] == first["ack"]["trial"], "Unrelated test trial")
    root = PureWindowsPath(config["root"])
    require(root.parts[:3] == ("C:\\", "Users", "ifw-test") and len(root.parts) == 5
            and re.fullmatch(r"ws[0-9a-f]{10}", root.parts[3]) and root.name == "s", "Unexpected synthetic profile")
    area = "/" + "/".join(root.parts[1:]) + f"/artifacts/rust/workers/product-startup/{journal}/publication"
    original = sha(image)
    if image.name == "after-cut.qcow2":
        require(original == json.loads((work / "postcut-inputs.json").read_bytes())["osOverlay"], "Crash image changed")
    out.mkdir(mode=0o700, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cut-inventory-", dir=QA) as tmp:
        temp = Path(tmp)
        raw, partition = extract_partition(image, temp)
        report = capture(raw, area, out)
        if report["directoryReadable"] and report["files"]["profile/sync-state.db"]:
            # Opening SQLite may rebuild the SHM index. Preserve every extracted byte.
            for file in (out / "profile").glob("sync-state.db*"):
                shutil.copyfile(file, temp / file.name)
            try:
                report["logical"] = logical_state(temp / "sync-state.db")
            except (sqlite3.Error, ValueError) as error:
                report["sqliteError"] = str(error)
    require(sha(image) == original, "Frozen Windows image changed during readback")
    report.update(journal=journal, trial=config["trial"], source=config["revision"], frozen=original, partition=partition,
                  expectedLogical=config["cases"][journal]["logical"], firstBoot=sha(work / "first.json"))
    result = out / "result.json"
    result.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{journal} NTFS inventory {sha(result)}; directory readable: {report['directoryReadable']}")
    return report["directoryReadable"] and report.get("logical") == report["expectedLogical"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("media", type=Path)
    parser.add_argument("new_output", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if inspect(args.image.resolve(strict=True), args.media.resolve(strict=True),
                                  args.new_output.resolve()) else 1)
