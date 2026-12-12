"""Build an offline DVD and check the released Windows 3.0.4 file filters in the local guest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
MSI = "419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187"
RUNTIME = "da3947e6acbb5228e4e987c7585aa40ce2d7000856e3da0804e6ee3771e806dc"
MSI_FILES = {
    "ImmichFolderWatch.Core.dll": ("flsmeJJN5fv7LQg3T1xLy63aKVgd0M", "b0d7149e316afc1b36c3a5283e85a213f222b49deeb4f0ae2763e90883459b40"),
    "YamlDotNet.dll": ("flsdvgmodh2MMafWrqhhnG7xbll4FA", "d618138109a40e4a7250e49e2abad8c450e3636bee18d7499ab231e37fa9150a"),
    "System.Text.RegularExpressions.dll": ("flsfFOr9utzBejgv_U3L1.KXSHrXpE", "060bcc88a688e687ff1404b83b5fb5cf17e19ec57f33d5b8a48ab494da83c134"),
    "coreclr.dll": ("flsjhTFujAFbPGe8Jfh4.GjUxGoHto", "128aee8c62a673d64739e585e3876b61133571cec83a46240a62581d5465639b"),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(msi, runtime, sdk, output):
    if digest(msi) != MSI or digest(runtime) != RUNTIME:
        raise ValueError("Select the Windows x64 3.0.4 MSI and the original .NET 10.0.12 x64 runtime ZIP")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        disc = Path(temporary).resolve()
        shutil.copyfile(runtime, disc / "runtime.zip")
        for name, (member, expected) in MSI_FILES.items():
            contents = subprocess.check_output(["7z", "x", "-so", msi, member])
            if hashlib.sha256(contents).hexdigest() != expected:
                raise ValueError("Unexpected MSI member for " + name)
            if name in ("ImmichFolderWatch.Core.dll", "YamlDotNet.dll"):
                (disc / name).write_bytes(contents)
        for name in ("windows_guest.py", "windows_filter_reference.py", "unicode_filters.py", "worker_flow.py",
                     "dotnet/FilterReference.cs", "dotnet/filter-profile.yaml"):
            shutil.copyfile(HERE / name, disc / Path(name).name)
        refs = sorted((sdk / "packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0").glob("*.dll"))
        subprocess.run([sdk / "dotnet", sdk / "sdk/10.0.401/Roslyn/bincore/csc.dll", "-nologo", "-deterministic",
                        "-nostdlib", "-target:exe", "-out:" + str(disc / "Probe.dll"),
                        *["-reference:" + str(f) for f in [*refs, disc / "ImmichFolderWatch.Core.dll"]],
                        disc / "FilterReference.cs"], check=True)
        config = {"runtimeOptions": {"tfm": "net10.0", "framework": {"name": "Microsoft.NETCore.App", "version": "10.0.12"},
                                     "rollForward": "Disable"}}
        (disc / "Probe.runtimeconfig.json").write_text(json.dumps(config), encoding="utf-8")
        manifest = {"mode": "shipping-filter", "revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
                    "originalMsiSha256": MSI, "files": {p.name: digest(p) for p in sorted(disc.iterdir())}}
        (disc / "inputs.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        bootstrap = runpy.run_path(str(HERE / "windows_media.py"))["BOOTSTRAP"]
        (disc / "run.ps1").write_text(bootstrap.replace("windows_guest.py", "windows_filter_reference.py"), encoding="ascii")
        (disc / "run.cmd").write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        iso = output / "inputs.iso"
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-iso-level", "3", "-J", "-R", "-V", "IFWFILTER",
                        "-o", iso.resolve(), disc], check=True)
    (output / "inputs.json").write_text(json.dumps({**manifest, "dvdSha256": digest(iso)}, indent=2) + "\n", encoding="utf-8")


def observe():
    host = runpy.run_path(str(HERE / "windows_guest.py"))
    native = host["preflight"]()
    manifest = json.loads((HERE / "inputs.json").read_bytes())
    assert manifest["originalMsiSha256"] == MSI and digest(HERE / "runtime.zip") == RUNTIME
    assert all(digest(HERE / name) == expected for name, expected in manifest["files"].items())
    case = runpy.run_path(str(HERE / "unicode_filters.py"))
    names = sorted(case["ALLOWED"] | case["EXCLUDED"])
    with tempfile.TemporaryDirectory(prefix="ifw-shipping-filter-") as temporary:
        root = Path(temporary)
        with zipfile.ZipFile(HERE / "runtime.zip") as bundled:
            bundled.extractall(root / "runtime")
        libraries = root / "runtime/shared/Microsoft.NETCore.App/10.0.12"
        for name, (_, expected) in MSI_FILES.items():
            if name in ("coreclr.dll", "System.Text.RegularExpressions.dll"):
                assert digest(libraries / name) == expected
            else:
                shutil.copyfile(HERE / name, root / name)
                assert digest(root / name) == expected
        for name in ("Probe.dll", "Probe.runtimeconfig.json"):
            shutil.copyfile(HERE / name, root / name)
        case["prepare_media"](root / "media")
        executable = root / "runtime/dotnet.exe"
        env = dict(os.environ, DOTNET_ROOT=str(executable.parent), DOTNET_MULTILEVEL_LOOKUP="0")
        query = subprocess.run([executable, root / "Probe.dll", root / "media", root / "shipping.yaml", *names],
                               env=env, encoding="utf-8", capture_output=True, timeout=30)
        if query.returncode:
            raise RuntimeError(query.stderr)
        matches = json.loads(query.stdout)
        assert set(matches) == set(names) and {n for n in names if matches[n]} == case["ALLOWED"]
        yaml = (root / "shipping.yaml").read_bytes()
        assert yaml.replace(b"\r\n", b"\n") == (HERE / "filter-profile.yaml").read_bytes()
        return {"preflight": native, "sourceRevision": manifest["revision"], "files": manifest["files"],
                "filterMatches": matches, "nativeYamlSha256": hashlib.sha256(yaml).hexdigest(),
                "normalizedYamlSha256": digest(HERE / "filter-profile.yaml"), "originalMsiSha256": MSI,
                "assemblies": {n: h for n, (_, h) in MSI_FILES.items()}, "runtimeExecutableSha256": digest(executable)}


if __name__ == "__main__":
    if os.name == "nt":
        print(json.dumps(observe(), ensure_ascii=True))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        for option in ("msi", "runtime", "sdk", "output"):
            parser.add_argument("--" + option, type=Path, required=True)
        args = parser.parse_args()
        prepare(args.msi, args.runtime, args.sdk.resolve(), args.output)
