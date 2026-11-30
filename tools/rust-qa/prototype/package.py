"""Bundle the two ordinary executables and their local testing instructions."""
import argparse
import hashlib
import json
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NAMES = ("immich-folder-watch", "immich-folder-watch-worker")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def windows_image(folder, archive, name, receipt_name, field):
    with zipfile.ZipFile(archive) as z:
        receipt = json.loads(z.read(receipt_name))
        image = z.read(name)
    if receipt["target"] != "x86_64-pc-windows-msvc" or sha(image) != receipt[field].lower():
        raise ValueError(f"Compiler receipt does not identify {name}")
    (folder / name).write_bytes(image)
    return receipt["revision"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("linux-x64", "windows-x64"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--notices", type=Path, required=True, help="target-specific original third-party notices ZIP")
    parser.add_argument("--desktop", type=Path, required=True, help="native executable on Linux or compiler ZIP on Windows")
    parser.add_argument("--worker", type=Path, required=True, help="native executable on Linux or compiler ZIP on Windows")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        stage = Path(tmp) / f"immich-folder-watch-{args.platform}"
        stage.mkdir()
        win = args.platform == "windows-x64"
        if win:
            desktop = windows_image(stage, args.desktop, NAMES[0] + ".exe", "compiler.json", "executableSha256")
            worker = windows_image(stage, args.worker, NAMES[1] + ".exe", "build.json", "sha256")
            if desktop != worker:
                raise ValueError("Worker and desktop have different source revisions")
            (stage / "REVISION.txt").write_text(desktop + "\n", encoding="ascii")
        else:
            for source, name in zip((args.desktop, args.worker), NAMES, strict=True):
                shutil.copyfile(source, stage / name)
                (stage / name).chmod(0o755)
        shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE")
        shutil.copyfile(ROOT / "docs/rust/prototype.md", stage / "README.md")
        shutil.copyfile(args.notices, stage / "third-party-notices.zip")
        checks = [f"{sha(p.read_bytes())}  {p.name}" for p in sorted(stage.iterdir())]
        (stage / "SHA256SUMS").write_text("\n".join(checks) + "\n", encoding="utf-8", newline="\n")
        out = Path(tmp) / (stage.name + (".zip" if win else ".tar.gz"))
        if win:
            with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                for p in sorted(stage.iterdir()):
                    bundle.write(p, str(Path(stage.name) / p.name))
            with zipfile.ZipFile(out) as check:
                if check.testzip() is not None:
                    raise ValueError("Archive verification failed")
        else:
            with tarfile.open(out, "w:gz", compresslevel=5) as bundle:
                bundle.add(stage, arcname=stage.name)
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
