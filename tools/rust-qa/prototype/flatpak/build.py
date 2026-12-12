"""Create a local x86_64 Flatpak from a checked portable archive. Requires Git, OSTree and Flatpak."""
import argparse
import configparser
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from package import NOTICES
from portable_sbom import create, uses_package_inventory
from flatpak.bundle_time import bundle_time

ROOT = Path(__file__).resolve().parents[4]
APP = "io.github.voltkraft.immich-folder-watch"
COMMAND = "immich-folder-watch"
PROGRAMS = (COMMAND, COMMAND + "-worker")
ARCH = "x86_64"
BRANCH = "master"
REF = f"app/{APP}/{ARCH}/{BRANCH}"
PREFIX = "immich-folder-watch-linux-x64"
DEFAULT_NOTICES = ROOT / "artifacts/rust/combined-profile/qualified-notices-7517e3b/first/linux-x64.zip"
PORTABLE_FILES = {*PROGRAMS, "LICENSE", "README.md", "third-party-notices.zip", "compiler.json",
                  "REVISION.txt", "SHA256SUMS"}
SHIPPING_ARGUMENTS = {"--share=ipc", "--share=network", "--socket=x11", "--device=dri",
                      "--talk-name=org.kde.StatusNotifierWatcher"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args])


def portable(archive, digest, revision, corpus=DEFAULT_NOTICES):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("Portable archive SHA-256 differs from the supplied digest")
        stream.seek(0)
        files = {}
        with tarfile.open(fileobj=stream, mode="r|gz") as bundle:
            for item in bundle:
                if item.isdir() and item.name == PREFIX:
                    continue
                name = item.name.removeprefix(PREFIX + "/")
                if (item.name != PREFIX + "/" + name or name not in PORTABLE_FILES or name in files
                        or not item.isreg() or item.mode != (0o755 if name in PROGRAMS else 0o644)):
                    raise ValueError(f"Unexpected portable archive member: {item.name}")
                files[name] = bundle.extractfile(item).read()
    if files.keys() != PORTABLE_FILES or files["REVISION.txt"] != (revision + "\n").encode():
        raise ValueError("The archive does not contain the expected files and revision")
    sums = "".join(f"{sha(files[name])}  {name}\n" for name in sorted(PORTABLE_FILES - {"SHA256SUMS"}))
    if files["SHA256SUMS"] != sums.encode():
        raise ValueError("Packaged checksums differ from the original files")
    compiler = json.loads(files["compiler.json"])
    if (compiler["revision"] != revision or compiler["target"] != "x86_64-unknown-linux-gnu"
            or compiler["profile"] != "release" or files["LICENSE"] != git("show", revision + ":LICENSE")):
        raise ValueError("The portable license or compiler receipt differs from the selected build")
    for name in PROGRAMS:
        image = files[name]
        # ELF64, little endian, EM_X86_64 (62). Both files must be the actual compiler outputs.
        if (image[:7] != b"\x7fELF\x02\x01\x01" or image[18:20] != b"\x3e\x00"
                or compiler["executables"][name] != {"sha256": sha(image), "mode": "0o755"}):
            raise ValueError(f"Expected the original x86_64 compiler image for {name}")
    notice_hash = sha(files["third-party-notices.zip"])
    if uses_package_inventory(revision) or notice_hash != NOTICES["linux-x64"]:
        if "compilerUnits" not in compiler:
            raise ValueError("The original notice archive differs and there are no per-program compiler units")
        with tempfile.TemporaryDirectory() as work:
            stage = Path(work)
            for name in (*PROGRAMS, "compiler.json"):
                (stage / name).write_bytes(files[name])
            expected = create(stage, "linux-x64", revision, corpus, stage / "expected.zip")
            if notice_hash != expected:
                raise ValueError("The original notices or SPDX inventory do not match these portable programs")
    return files


def stage(tree, revision, files):
    def source(name):
        return git("show", f"{revision}:packaging/flatpak/{name}")

    manifest = source(f"flathub/{APP}.yml").decode()
    if manifest.split("\n\n", 1)[0].splitlines() != [
        f"app-id: {APP}", "runtime: org.freedesktop.Platform", 'runtime-version: "26.08"',
        "sdk: org.freedesktop.Sdk", f"command: {COMMAND}",
    ]:
        raise ValueError("The shipping app ID, runtime or command changed")
    policy = manifest.split("\nfinish-args:\n", 1)[1].split("\n\n", 1)[0]
    arguments = [line.removeprefix("  - ") for line in policy.splitlines() if not line.lstrip().startswith("#")]
    if sorted(arguments) != sorted(SHIPPING_ARGUMENTS):
        raise ValueError("Review the changed shipping Flatpak permissions before preparing a candidate")
    arguments.append("--socket=wayland")
    assets = {f"bin/{name}": files[name] for name in PROGRAMS}
    licenses = f"share/licenses/{APP}/"
    for name in ["LICENSE", "third-party-notices.zip"]:
        assets[licenses + name] = files[name]
    for name in ["compiler.json", "REVISION.txt"]:
        assets[f"share/doc/{APP}/{name}"] = files[name]
    desktop = source(APP + ".desktop")
    # The Rust desktop accepts profile and launch options, not URLs.
    exec_line = b"\nExec=immich-folder-watch %U\n"
    wm_class = b"\nStartupWMClass=immich-folder-watch\n"
    if desktop.count(exec_line) != 1 or desktop.count(wm_class) != 1:
        raise ValueError("The shipping desktop entry changed")
    desktop = desktop.replace(exec_line, b"\nExec=immich-folder-watch\n")
    assets[f"share/applications/{APP}.desktop"] = desktop.replace(wm_class, f"\nStartupWMClass={APP}\n".encode())
    for size, ext in [("scalable", "svg"), ("512x512", "png")]:
        icon = f"{size}/apps/{APP}.{ext}"
        assets["share/icons/hicolor/" + icon] = source("icons/" + icon)
    for name, data in assets.items():
        dest = tree / "files" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        dest.chmod(0o755 if name.startswith("bin/") else 0o644)
    (tree / "metadata").write_text(
        f"[Application]\nname={APP}\nruntime=org.freedesktop.Platform/{ARCH}/26.08\n"
        f"sdk=org.freedesktop.Sdk/{ARCH}/26.08\n")
    subprocess.run(["desktop-file-validate", tree / "files/share/applications" / (APP + ".desktop")], check=True)
    subprocess.run(["flatpak", "build-finish", "--command=" + COMMAND, *arguments, tree], check=True)
    return assets


def verify(repo, ref, assets):
    def read(path):
        return subprocess.check_output(["ostree", f"--repo={repo}", "cat", ref, path])

    keyfile = configparser.ConfigParser(interpolation=None)
    keyfile.optionxform = str
    keyfile.read_string(read("/metadata").decode())
    application = {"name": APP, "runtime": f"org.freedesktop.Platform/{ARCH}/26.08",
                   "sdk": f"org.freedesktop.Sdk/{ARCH}/26.08", "command": COMMAND}
    if (set(keyfile.sections()) != {"Application", "Context", "Session Bus Policy"}
            or dict(keyfile["Application"]) != application
            or keyfile["Context"].keys() != {"shared", "sockets", "devices"}
            or set(keyfile["Context"]["shared"].rstrip(";").split(";")) != {"ipc", "network"}
            or set(keyfile["Context"]["sockets"].rstrip(";").split(";")) != {"x11", "wayland"}
            or keyfile["Context"]["devices"] != "dri;"
            or dict(keyfile["Session Bus Policy"]) != {"org.kde.StatusNotifierWatcher": "talk"}):
        raise ValueError("Reimported bundle has unexpected application metadata or permissions")
    for name, data in assets.items():
        if read("/files/" + name) != data:
            raise ValueError(f"Bundle contents differ at {name}")
        if name.startswith(("share/applications/", "share/icons/")) and read("/export/" + name) != data:
            raise ValueError(f"Exported desktop asset differs at {name}")
    return {section: dict(keyfile[section]) for section in keyfile.sections()}


def build(args):
    revision = git("rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}").decode().strip()
    files = portable(args.archive, args.sha256, revision, args.notices)
    date = int(git("show", "-s", "--format=%ct", revision))
    timestamp = datetime.fromtimestamp(date, timezone.utc).isoformat()
    dest = args.output.resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise ValueError("Select a fresh output directory")
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        work = Path(temp)
        result = work / "result"
        result.mkdir()
        repo = result / "repo"
        bundle = result / "immich-folder-watch.flatpak"
        assets = stage(work / "app", revision, files)
        subprocess.run(["flatpak", "build-export", "--arch=" + ARCH, "--timestamp=" + timestamp, repo,
                        work / "app", BRANCH], check=True)
        subprocess.run(["flatpak", "build-bundle", "--arch=" + ARCH, repo, bundle, APP, BRANCH], check=True)
        bundle_time(bundle, REF, timestamp=date)
        imported = work / "check"
        subprocess.run(["ostree", f"--repo={imported}", "init", "--mode=archive"], check=True)
        subprocess.run(["flatpak", "build-import-bundle", imported, bundle], check=True)
        def resolve(path):
            return subprocess.check_output(["ostree", f"--repo={path}", "rev-parse", REF], text=True).strip()
        commit = resolve(imported)
        if commit != resolve(repo):
            raise ValueError("Imported bundle differs from the exported Flatpak commit")
        metadata = verify(imported, commit, assets)
        with bundle.open("rb") as stream:
            bundle_sha = hashlib.file_digest(stream, "sha256").hexdigest()
        receipt = {"revision": revision, "portableSha256": args.sha256, "ref": REF, "commit": commit,
                   "builderSha256": sha(Path(__file__).read_bytes()),
                   "bundleSha256": bundle_sha, "files": {p: sha(data) for p, data in sorted(assets.items())},
                   "metadata": metadata}
        (result / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
        result.rename(dest)
        print(dest / bundle.name, commit, bundle_sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--notices", type=Path, default=DEFAULT_NOTICES,
                        help="reviewed original Linux notice ZIP for reproducing the package inventory")
    parser.add_argument("--sha256", required=True, help="Expected portable archive SHA-256")
    parser.add_argument("--revision", required=True, help="Git revision of the packaged binaries")
    parser.add_argument("--output", required=True, type=Path, help="New directory for the local repo, bundle and receipt")
    build(parser.parse_args())
