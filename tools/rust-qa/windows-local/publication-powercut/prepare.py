"""Create read-only test media from the original local x64 runtime and its compiler archive."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TABLES = ("owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def logical_after_change(src):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "control.db"
        shutil.copyfile(src, path)
        with closing(sqlite3.connect(path)) as db:
            cursor = db.execute("update sync_entries set file_size=8742 where relative_path='download.bin' and file_size=742")
            if cursor.rowcount != 1:
                raise ValueError("Missing the independently observed publication control row")
            db.commit()
            schema = db.execute("select type,name,tbl_name,sql from sqlite_schema order by type,name").fetchall()
            rows = {t: db.execute(f"select rowid,* from {t} order by rowid").fetchall() for t in TABLES}
            obj = [db.execute("pragma user_version").fetchone()[0], schema, rows]
    return hashlib.sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def use_candidate(directory, revision, donor_pin, media, fixture_bytes):
    """Select the two Rust programs from an independently identified compiler run."""
    pin = json.loads((directory / "storage-actions-metadata.json").read_bytes())
    archive = directory / "original-storage.zip"
    workflow = pin["workflow_run"]
    repository = donor_pin["workflow_run"]["repository_id"]
    require(re.fullmatch(r"[a-f0-9]{40}", revision)
            and workflow["head_sha"] == revision and workflow["head_branch"] == "rewrite/rust"
            and workflow["repository_id"] == workflow["head_repository_id"] == repository
            and pin["name"] == "rust-storage-windows-x64-" + revision
            and pin["digest"] == "sha256:" + sha(archive), "Wrong candidate compiler identity")
    fixture_path = "rust/tests/fixtures/legacy/windows/sqlite/insensitive.expected.json"
    require(subprocess.check_output(["git", "show", revision + ":" + fixture_path], cwd=ROOT) == fixture_bytes,
            "The candidate's Windows fixture differs from the measured shipping reference")
    with ZipFile(archive) as z:
        require(len(z.namelist()) == len(set(z.namelist())), "Duplicate candidate compiler archive member")
        build = json.loads(z.read("storage-build.json"))
        require(build["revision"] == revision and build["target"] == "x86_64-pc-windows-msvc" and "gnullvm" not in build
                and int(build["compilerRun"]) == workflow["id"], "Wrong native candidate manifest")
        programs = {}
        for name in ("storage_startup.exe", "initialize_profile.exe"):
            data = z.read(name)
            digest = hashlib.sha256(data).hexdigest()
            pe = int.from_bytes(data[60:64], "little")
            require(data[:2] == b"MZ" and data[pe:pe+6] == b"PE\0\0\x64\x86"
                    and build["files"][name] == digest, "Wrong candidate AMD64 image " + name)
            programs[name] = digest
            (media / name).write_bytes(data)
    return programs, {"revision": revision, "actions": pin["id"], "run": workflow["id"],
                      "buildArchive": pin["digest"].removeprefix("sha256:")}


def run(source, out, candidate=None, revision=None, *, llvm_archive=None, sha256=None):
    require(candidate is None or llvm_archive is None, "Select a single candidate compiler")
    require((llvm_archive is None) == (sha256 is None), "Supply both the LLVM archive and its SHA-256")
    require((candidate is None and llvm_archive is None) == (revision is None),
            "Select both a candidate compiler and its exact revision")
    source, out = source.resolve(), out.resolve()
    pin = json.loads((source / "storage-actions-metadata.json").read_bytes())
    checked = json.loads((source / "publication-verified.json").read_bytes())
    compiler = source / "original-storage.zip"
    guest = source / "original-guest.zip"
    require(checked["revision"] == pin["workflow_run"]["head_sha"] and checked["actions"] == pin["id"],
            "The ordinary guest and compiler must measure the same revision")
    require(sha(compiler) == pin["digest"].removeprefix("sha256:") and sha(guest) == checked["guest"],
            "The retained compiler or guest archive differs from its receipt")
    out.mkdir(mode=0o700, exist_ok=False)
    media = out / "disc"
    media.mkdir(mode=0o700)
    with ZipFile(compiler) as a:
        build = json.loads(a.read("storage-build.json"))
        require(build["revision"] == checked["revision"] and build["target"] == "x86_64-pc-windows-msvc",
                "Expected the ordinary Windows x64 compiler archive")
        for f in ("storage_startup.exe", "initialize_profile.exe", *(x for x in build["files"] if x.startswith("dotnet/"))):
            data = a.read(f)
            dest = media / (("oracle/" + f[7:]) if f.startswith("dotnet/") else f)
            require(dest.is_relative_to(media) and ".." not in dest.parts and not any(c in f for c in ":\\")
                    and hashlib.sha256(data).hexdigest() == build["files"][f], "Unexpected compiler member " + f)
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
    with ZipFile(guest) as a:
        members = {k.replace(chr(92), "/"): k for k in a.namelist()}
        require(len(members) == len(a.namelist()), "Duplicate ordinary guest archive member")
        def original(path):
            return a.read(members[path])
        stem = "storage/product-startup/"
        reports = json.loads(original(stem + "result.json"))
        require(reports["os"] == "windows" and reports["arch"] == "x64", "Expected the local x64 guest trial")
        cases = {}
        for mode in ("delete", "wal"):
            base = stem + mode + "/publication/"
            c = reports["cases"][mode]["publication"]
            donor = media / (mode + ".db")
            donor.write_bytes(original(base + "checkpoint-control.db"))
            expected = original(base + "profile/config.yaml")
            old = original(base + "backups/ifw-backup-0000000000000192/config.yaml")
            require(expected == original(base + "checked.yaml")
                    and old == original(base + "profile/ifw-apply-0000000000000192.rollback.yaml")
                    and old != expected, "The ordinary native transaction did not retain both expected YAML files")
            if mode == "delete":
                (media / "original.yaml").write_bytes(old)
            require(old == (media / "original.yaml").read_bytes() and sha(media / "original.yaml") == c["oldSha256"],
                    "Original approval differs between journal modes")
            require(hashlib.sha256(expected).hexdigest() == c["publishedSha256"], "Wrong proposed YAML from the ordinary guest")
            (media / (mode + "-approved.yaml")).write_bytes(expected)
            # A native ordinary trial normalizes paths against its absolute fixture root.
            # Reproduce the exact private root on fresh overlays and reuse its original approval.
            match = re.search(r'C:\\\\Users\\\\ifw-test\\\\(ws[0-9a-f]{10})\\\\s\\\\artifacts\\\\rust\\\\workers\\\\product-startup\\\\'+mode+r'\\\\publication\\\\profile', expected.decode())
            if not match:
                raise ValueError("Unexpected native fixture path in the measured YAML")
            winroot = str(PureWindowsPath("C:/Users/ifw-test", match[1], "s"))
            if mode == "delete":
                root = winroot
            require(winroot == root, "Both journal cases require the same synthetic checkout")
            cases[mode] = {"approved": c["publishedSha256"], "profileId": c["profileId"], "donor": sha(donor),
                           "approvedBytes": len(expected),
                           "logical": logical_after_change(donor), "shippingActive": json.loads(original(base+"shipping-active.json")),
                           "shippingRollback": json.loads(original(base+"shipping-rollback.json"))}
    rt = source / "disc/dotnet.zip"
    rt_pin = json.loads((source / "runtime-source.json").read_bytes())
    with rt.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha512").hexdigest() == rt_pin["hash"], "Unexpected .NET runtime archive")
    with ZipFile(rt) as z:
        require(hashlib.sha256(z.read("dotnet.exe")).hexdigest() == rt_pin["dotnetSha256"], "Unexpected .NET apphost")
    shutil.copyfile(rt, media / "runtime.zip")
    fixture = ROOT / "rust/tests/fixtures/legacy/windows/sqlite/insensitive.expected.json"
    fixture_bytes = subprocess.check_output(["git", "show", checked["revision"] + ":" + fixture.relative_to(ROOT).as_posix()], cwd=ROOT)
    (media / "insensitive.expected.json").write_bytes(fixture_bytes)
    programs = {p.name: sha(p) for p in (media / "storage_startup.exe", media / "initialize_profile.exe", media / "oracle/StorageReadback.dll")}
    require(all(checked["programs"][k] == v for k, v in programs.items()), "Compiler differs from the ordinary guest")
    programs["dotnet.exe"] = rt_pin["dotnetSha256"]
    selected = {"revision": checked["revision"], "actions": pin["id"], "run": pin["workflow_run"]["id"],
                "buildArchive": sha(compiler)}
    if candidate is not None:
        replacements, selected = use_candidate(candidate, revision, pin, media, fixture_bytes)
        programs.update(replacements)
    if llvm_archive is not None:
        pair = runpy.run_path(str(HERE / "llvm_pair.py"))
        replacements, selected = pair["select"](revision, llvm_archive, sha256, media, fixture_bytes)
        programs.update(replacements)
    inputs = json.loads((source / "base-before.json").read_bytes())
    cfg = {"knownBackingImages": inputs, "root": root, "cases": cases, "programs": programs, "trial": secrets.token_hex(16),
           "original": sha(media / "original.yaml"), "originalBytes": (media / "original.yaml").stat().st_size,
           "account": json.loads(fixture_bytes)["Account"],
           "runtime": sha(rt), **selected, "donorRevision": checked["revision"], "donorActions": pin["id"],
           "donorCompilerArchive": sha(compiler), "donorArchive": sha(guest)}
    (media / "contract.json").write_text(json.dumps(cfg, indent=2)+"\n")
    for f in ("guest.py", "launch.ps1", "run.cmd"):
        shutil.copyfile(HERE / f, media / f)
    # The observed journal and phase are fixed on each DVD. Recovery can never recreate a profile.
    for mode in cases:
        for phase in ("publish", "recover"):
            (media / "phase.txt").write_text(mode+" "+phase+"\n")
            subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-iso-level", "3", "-J", "-R", "-V", "IFWNTFSCUT",
                            "-o", out/(mode+"-"+phase+".iso"), media], check=True)
    (out / "inputs.json").write_text(json.dumps({"contract": cfg, "media":{f.name:sha(f) for f in out.glob("*.iso")}},indent=2)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("out", type=Path)
    compiler = cli.add_mutually_exclusive_group()
    compiler.add_argument("--candidate", type=Path, help="directory with historical MSVC ZIP and Actions metadata")
    compiler.add_argument("--llvm-archive", type=Path, help="private GNU LLVM publication pair")
    cli.add_argument("--sha256", help="independently retained digest of --llvm-archive")
    cli.add_argument("--revision", help="independently selected full commit of the candidate")
    args = cli.parse_args()
    run(args.source, args.out, args.candidate, args.revision, llvm_archive=args.llvm_archive, sha256=args.sha256)
