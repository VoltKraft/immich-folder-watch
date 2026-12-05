"""Verify the pinned Linux Flatpak and compile a development observer against its original assemblies."""
import hashlib
import json
from pathlib import Path
import platform
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[3]
LAUNCH = Path(__file__).resolve().parent / "launch/run.py"
PINS = runpy.run_path(str(LAUNCH))
RUNTIME_FILES = ("libcoreclr.so", "immich-folder-watch.runtimeconfig.json", "immich-folder-watch.deps.json")


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def run(args, env, timeout=90):
    return subprocess.run(args, check=True, env=env, capture_output=True, text=True,
                          timeout=timeout).stdout.strip()


def extract(originals, work, output, env, assemblies):
    from gi.repository import GLib
    arch = platform.machine()
    require(arch in PINS["COMMITS"], "A native x64 or ARM64 Linux host is required")
    commit = PINS["COMMITS"][arch]
    release = json.loads((LAUNCH.parent.parent / "release.json").read_bytes())
    asset = release["assets"]["linux-x64" if arch == "x86_64" else "linux-arm64"]
    bundle = originals / "legacy-installer-inputs/v3.0.4" / asset["name"]
    meta = originals / "shipping-flatpak-launch/signature" / (
        "3.0.4.commitmeta" if arch == "x86_64" else "3.0.4-arm64.commitmeta")
    key = ROOT / "packaging/flatpak/repository-signing-key.asc"
    require(bundle.stat().st_size == asset["bytes"] and sha(bundle) == asset["sha256"]
            and sha(meta) == PINS["SIGNATURES"][arch], "Unexpected release bundle or Pages signature")

    repo = work / "repo"
    ostree = ["ostree", "--repo=" + str(repo)]
    run([*ostree, "init", "--mode=archive"], env)
    run(["flatpak", "build-import-bundle", "--no-update-summary", repo, bundle], env)
    ref = f'app/{PINS["APP"]}/{arch}/master'
    obj = repo / "objects" / commit[:2] / (commit[2:] + ".commit")
    require(run([*ostree, "rev-parse", ref], env) == commit and sha(obj) == commit,
            "Imported OSTree object differs from the pinned release")
    metadata = GLib.Variant.new_from_bytes(GLib.VariantType.new("a{sv}"),
                                           GLib.Bytes.new(meta.read_bytes()), False)
    signature, = metadata.unpack()["ostree.gpgsigs"]
    sig = output / "commit.sig"
    sig.write_bytes(bytes(signature))
    keyring = work / "keyring.gpg"
    run(["gpg", "--batch", "--dearmor", "--output", keyring, key], env)
    status = run(["gpgv", "--status-fd=1", "--keyring", keyring, sig, obj], env)
    (output / "signature.log").write_text(status + "\n")
    valid = [line.split() for line in status.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    require(len(valid) == 1 and len(valid[0]) == 12 and valid[0][2] == valid[0][-1] == PINS["KEY"],
            "Unexpected signing key")
    run([*ostree, "fsck"], env)
    package = work / "package"
    run([*ostree, "checkout", "--user-mode", "--force-copy", "--subpath=/files/lib/immich-folder-watch",
         commit, package], env)
    PINS["native_elf_machine"](package / "libcoreclr.so", arch)
    return package, dict(release=release["tag"], arch=arch, asset=asset, commit=commit,
                         signature=sha(meta), signingKey=PINS["KEY"],
                         files={name: sha(package / name) for name in (*assemblies, *RUNTIME_FILES)})


def observer_command(sdk, package, output, env, source, assemblies):
    csc = sdk / "sdk/10.0.401/Roslyn/bincore/csc.dll"
    refs = sorted((sdk / "packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0").glob("*.dll"))
    require(refs, "The original .NET 10 reference pack is required")
    managed = output / (source.stem + ".dll")
    run([sdk / "dotnet", csc, "-nologo", "-nullable:enable", "-deterministic", "-target:exe",
         "-out:" + str(managed), *["-r:" + str(path) for path in refs],
         *["-r:" + str(package / name) for name in assemblies],
         source], env)
    return [sdk / "dotnet", "exec", "--runtimeconfig", package / "immich-folder-watch.runtimeconfig.json",
            "--depsfile", package / "immich-folder-watch.deps.json", managed]
