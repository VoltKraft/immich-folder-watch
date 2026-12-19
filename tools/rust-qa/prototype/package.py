"""Bundle the native programs and their local testing instructions."""
import argparse
import gzip
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NAMES = ("immich-folder-watch", "immich-folder-watch-worker")
WINDOWS_LAUNCHER = "Start-Immich-Folder-Watch.exe"
WINDOWS_LAUNCHER_SOURCE = "rust/apps/windows-portable-start/main.rs"
TARGETS = {
    "linux-x64": "x86_64-unknown-linux-gnu",
    "linux-arm64": "aarch64-unknown-linux-gnu",
    "windows-x64": "x86_64-pc-windows-gnullvm",
    "windows-arm64": "aarch64-pc-windows-gnullvm",
}
LAUNCHER_TARGETS = {
    "windows-x64": "x86_64-pc-windows-msvc",
    "windows-arm64": "aarch64-pc-windows-msvc",
}
LINUX_PLATFORMS = {target.split("-")[0]: name for name, target in TARGETS.items() if name.startswith("linux-")}
# Only the earlier x64 prototypes accepted unmodified historical notice archives.
NOTICES = {
    "linux-x64": "9bc581c723cee10b8b09b5ff2a12b08d8797cd183f54a816e4602ab4c9d25024",
    "windows-x64": "f22e570504e3cfc892779afe05c08fa247e4cc0c35bbaccd5f359ac56de76a4c",
}


def application_target(platform, revision):
    """Select the editor and worker ABI from the source commit, never from an unverified receipt."""
    if platform in LAUNCHER_TARGETS:
        if not re.fullmatch("[a-f0-9]{40}", revision):
            raise ValueError("Expected the complete Windows compiler source revision")
        marker = "tools/rust-qa/prototype/gnullvm_notices.py"
        if not subprocess.check_output(
                ["git", "--no-replace-objects", "ls-tree", "--name-only", revision, "--", marker], cwd=ROOT,
                env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""), timeout=30):
            return LAUNCHER_TARGETS[platform]
    return TARGETS[platform]


def linux_image(header, platform):
    """Check little-endian ELF64 and the architecture of the actual program."""
    machine = {"linux-x64": 62, "linux-arm64": 183}[platform]
    return header[:7] == b"\x7fELF\x02\x01\x01" and header[18:20] == machine.to_bytes(2, "little")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_project_files(stage, revision, guide_revision):
    guide = guide_revision or revision
    if guide != revision:
        if not re.fullmatch(r"[a-f0-9]{40}", guide):
            raise ValueError("Expected the full Git revision of the user guide")
        subprocess.run(["git", "merge-base", "--is-ancestor", revision, guide], cwd=ROOT, check=True)
        subprocess.run(["git", "diff", "--quiet", revision, guide, "--", "rust"], cwd=ROOT, check=True)
    for relative, name in [("LICENSE", "LICENSE"), ("docs/rust/prototype.md", "README.md")]:
        source = guide if name == "README.md" else revision
        data = subprocess.check_output(["git", "show", source + ":" + relative], cwd=ROOT)
        if name == "README.md":
            def repository_link(match):
                target = posixpath.normpath(posixpath.join("docs/rust", match.group(1)))
                return "](https://github.com/VoltKraft/immich-folder-watch/blob/" + source + "/" + target + ")"
            data = re.sub(r"\]\((\.\./[^)]+)\)", repository_link, data.decode()).encode()
            if guide != revision:
                data += f"\nGuide revision `{guide}`. Binary revision `{revision}`.\n".encode()
        (stage / name).write_bytes(data)


def windows_image(folder, archive, name, receipt_name, field, target):
    with zipfile.ZipFile(archive) as z:
        if z.namelist().count(receipt_name) != 1 or z.namelist().count(name) != 1:
            raise ValueError(f"Missing or ambiguous compiler input for {name}")
        manifest = z.read(receipt_name)
        receipt = json.loads(manifest)
        image = z.read(name)
    if (receipt["target"] != target or sha(image) != receipt[field].lower()
            or not re.fullmatch("[a-f0-9]{40}", receipt["revision"])):
        raise ValueError(f"Compiler receipt does not identify {name}")
    (folder / name).write_bytes(image)
    (folder / (Path(name).stem + "-compiler.json")).write_bytes(manifest)
    return receipt["revision"]


def add_windows_launcher(stage, worker_archive, revision, target=LAUNCHER_TARGETS["windows-x64"]):
    # Historical worker archives predate the launcher. Use the source revision
    # to distinguish them from an incomplete current compiler artifact.
    tracked = subprocess.check_output(
        ["git", "ls-tree", "--name-only", revision, "--", WINDOWS_LAUNCHER_SOURCE], cwd=ROOT, text=True)
    if not tracked.strip():
        return
    built = windows_image(stage, worker_archive, WINDOWS_LAUNCHER, "launcher-compiler.json", "sha256", target)
    if built != revision:
        raise ValueError("Launcher and worker have different source revisions")
    manifest = json.loads((stage / (Path(WINDOWS_LAUNCHER).stem + "-compiler.json")).read_bytes())
    source = subprocess.check_output(["git", "show", revision + ":" + WINDOWS_LAUNCHER_SOURCE], cwd=ROOT)
    if manifest["sourceSha256"] != sha(source):
        raise ValueError("The launcher compiler receipt does not identify its source")


def windows_programs(stage, platform, desktop_archive, worker_archive):
    """Require one revision and the matching target for each of the three Windows programs."""
    with zipfile.ZipFile(desktop_archive) as archive:
        revision = json.loads(archive.read("compiler.json"))["revision"]
    target = application_target(platform, revision)
    desktop = windows_image(stage, desktop_archive, NAMES[0] + ".exe", "compiler.json", "executableSha256", target)
    worker = windows_image(stage, worker_archive, NAMES[1] + ".exe", "build.json", "sha256", target)
    if desktop != worker or desktop != revision:
        raise ValueError("Worker and desktop have different source revisions")
    add_windows_launcher(stage, worker_archive, revision, LAUNCHER_TARGETS[platform])
    return revision


def write_windows_zip(stage, out):
    with zipfile.ZipFile(out, "w") as bundle:
        for path in sorted(stage.iterdir(), key=lambda p: p.name):
            # ZIP timestamps otherwise reflect local time, and permissions inherit the packager's umask.
            member = zipfile.ZipInfo(f"{stage.name}/{path.name}", date_time=(1980, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            member.compress_type = zipfile.ZIP_DEFLATED
            member.file_size = path.stat().st_size
            with path.open("rb") as source, bundle.open(member, "w") as target:
                shutil.copyfileobj(source, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=sorted(TARGETS))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--notices", type=Path, required=True, help="combined-profile inventory.json or historical target notices ZIP")
    parser.add_argument("--desktop", type=Path, required=True, help="native executable on Linux or compiler ZIP on Windows")
    parser.add_argument("--worker", type=Path, required=True, help="native executable on Linux or compiler ZIP on Windows")
    parser.add_argument("--linux-build", type=Path, help="Linux release compiler receipt for the selected Git commit")
    parser.add_argument("--portable-inventory", action="store_true",
                        help="also emit a package-specific SPDX for earlier binaries with per-program compiler units")
    parser.add_argument("--guide-revision", help="later user guide commit with the same Rust sources")
    args = parser.parse_args()
    target = TARGETS[args.platform]
    win = args.platform.startswith("windows-")
    if (args.guide_revision or args.portable_inventory or args.platform == "linux-arm64") and not win and not args.linux_build:
        parser.error("Provide --linux-build for this Linux package")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        stage = Path(tmp) / f"immich-folder-watch-{args.platform}"
        stage.mkdir()
        if win:
            desktop = windows_programs(stage, args.platform, args.desktop, args.worker)
            (stage / "REVISION.txt").write_bytes((desktop + "\n").encode("ascii"))
        else:
            for source, name in zip((args.desktop, args.worker), NAMES, strict=True):
                shutil.copyfile(source, stage / name)
                (stage / name).chmod(0o755)
        if args.linux_build:
            data = json.loads(args.linux_build.read_bytes())
            if win or data["target"] != target or data["profile"] != "release":
                raise ValueError("The compiler receipt belongs to a different platform or profile")
            revision = data["revision"]
            for name in NAMES:
                if data["executables"][name] != {"sha256": sha((stage / name).read_bytes()), "mode": "0o755"}:
                    raise ValueError(f"The Linux compiler receipt does not identify {name}")
            commit = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                              revision + "^{commit}"], cwd=ROOT, text=True).strip()
            if commit != revision:
                raise ValueError("The Linux compiler receipt must identify a complete commit")
            (stage / "REVISION.txt").write_text(revision + "\n", encoding="ascii")
            shutil.copyfile(args.linux_build, stage / "compiler.json")
            write_project_files(stage, revision, args.guide_revision)
            if "runtime" in data:
                with (stage / "README.md").open("a", encoding="utf-8", newline="\n") as notes:
                    notes.write("\n## Linux runtime for this archive\n\n")
                    notes.write("The desktop requires a GNOME session with a compatible Vulkan driver. ")
                    notes.write("Desktop integration uses the session D-Bus and the native file chooser portal. ")
                    notes.write("HTTPS connections use the platform trust store.\n\n")
                    for name in NAMES:
                        runtime = data["runtime"][name]
                        libraries = ", ".join(f"`{entry}`" for entry in runtime["needed"])
                        notes.write(f"- `{name}` imports symbols through GLIBC_{runtime['highestGlibcImport']} ")
                        notes.write(f"and dynamically links {libraries}.\n")
        elif win:
            write_project_files(stage, desktop, args.guide_revision)
        else:
            shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE")
            shutil.copyfile(ROOT / "docs/rust/prototype.md", stage / "README.md")
        from portable_sbom import create, uses_package_inventory
        revision_file = stage / "REVISION.txt"
        revision = revision_file.read_text().strip() if revision_file.exists() else None
        if revision and (args.portable_inventory or uses_package_inventory(revision)):
            create(stage, args.platform, revision, args.notices, stage / "third-party-notices.zip")
        else:
            if not revision and uses_package_inventory(
                    subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()):
                raise ValueError("Supply --linux-build to identify this portable build and its original notices")
            if sha(args.notices.read_bytes()) != NOTICES.get(args.platform):
                raise ValueError("Expected the historical reviewed notice archive for this platform")
            shutil.copyfile(args.notices, stage / "third-party-notices.zip")
        if args.platform.endswith("-arm64"):
            with (stage / "README.md").open("a", encoding="utf-8", newline="\n") as notes:
                notes.write("\n## Experimental ARM64 build\n\nOnly package creation is required on ARM64. "
                            "Native runtime behavior remains unqualified.\n")
        checks = [f"{sha(p.read_bytes())}  {p.name}" for p in sorted(stage.iterdir(), key=lambda p: p.name)]
        (stage / "SHA256SUMS").write_text("\n".join(checks) + "\n", encoding="utf-8", newline="\n")
        out = Path(tmp) / (stage.name + (".zip" if win else ".tar.gz"))
        if win:
            write_windows_zip(stage, out)
            with zipfile.ZipFile(out) as check:
                if check.testzip() is not None:
                    raise ValueError("Archive verification failed")
        else:
            def metadata(info):
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                info.mode = 0o755 if info.isdir() or Path(info.name).name in NAMES else 0o644
                return info
            with out.open("wb") as target, gzip.GzipFile(filename="", fileobj=target, mode="wb", compresslevel=5, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w|") as bundle:
                    bundle.add(stage, arcname=stage.name, filter=metadata)
            with tarfile.open(out, "r:gz") as check:
                for p in stage.iterdir():
                    with check.extractfile(stage.name + "/" + p.name) as member:
                        if sha(member.read()) != sha(p.read_bytes()):
                            raise ValueError("Archive verification failed")
        final = args.output / out.name
        out.replace(final)
        print(final, sha(final.read_bytes()))


if __name__ == "__main__":
    main()
