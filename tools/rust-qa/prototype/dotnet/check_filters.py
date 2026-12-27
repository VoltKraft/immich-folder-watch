"""Reproduce the portable filter fixture and its expected files with the signed Flatpak assemblies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unicode_filters import ALLOWED, EXCLUDED, prepare_media


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--signed-package", type=Path, required=True)
    args = parser.parse_args()
    sdk, package = args.sdk.resolve(), args.signed_package.resolve()
    inputs = {
        "ImmichFolderWatch.App.Shared.dll": "4787464c2b9619b7b09b1d61740c76b9862edfb1153a64e85c8779eab303ada8",
        "ImmichFolderWatch.Core.dll": "22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03",
        "YamlDotNet.dll": "d618138109a40e4a7250e49e2abad8c450e3636bee18d7499ab231e37fa9150a",
        "System.Text.RegularExpressions.dll": "258c27c22aeace5c0f6ba236c848bde98f891f1ef403f05da0f3f7dfdf9fa4d4",
    }
    for name, digest in inputs.items():
        assert hashlib.sha256((package / name).read_bytes()).hexdigest() == digest, name
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        media = root / "synthetic-media"
        prepare_media(media)
        # dotnet exec resolves the self-contained runtime next to the development-only entry assembly.
        local = root / "package"
        local.mkdir()
        for item in package.iterdir():
            (local / item.name).symlink_to(item)
        references = sorted(sdk.glob("packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/*.dll"))

        def oracle(source, *arguments):
            assembly = local / ("Prototype" + source + ".dll")
            subprocess.run([sdk / "dotnet", sdk / "sdk/10.0.401/Roslyn/bincore/csc.dll", "-nologo", "-nostdlib",
                            "-target:exe", "-out:" + str(assembly),
                            *["-reference:" + str(p) for p in references + [
                                local / "ImmichFolderWatch.Core.dll", local / "ImmichFolderWatch.App.Shared.dll"]],
                            HERE / (source + ".cs")], check=True)
            return json.loads(subprocess.check_output([
                sdk / "dotnet", "exec", "--runtimeconfig", local / "immich-folder-watch.runtimeconfig.json",
                "--depsfile", local / "immich-folder-watch.deps.json", assembly, *arguments],
                env=dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root / "config"),
                         XDG_DATA_HOME=str(root / "data"))))

        yaml = root / "config.yaml"
        results = oracle("FilterReference", media, yaml, *sorted(ALLOWED | EXCLUDED))
        assert yaml.read_bytes() == (HERE / "filter-profile.yaml").read_bytes()
        assert {name for name, allowed in results.items() if allowed} == ALLOWED
        assert set(results) == ALLOWED | EXCLUDED
        rules = HERE.parents[3] / "rust/crates/ifw-persistence/src/config_yaml/profiles/managed-10.0.12.json"
        regex = oracle("RegexCaseReference", rules)
        editor = oracle("EditorFilterReference", media)
        expected = {"Extensions": [".jpg", ".png", ".tif"], "ExcludeFileNames": ["private.jpg", "passport.jpg", "cover.png"],
                    "ExcludeDirectories": ["Hidden", "Archive", "Expired"]}
        assert editor == {"saved": expected, "connectionDraft": expected}
        print(json.dumps({"assemblies": inputs, "regex": regex, "editor": editor, "yamlSha256": hashlib.sha256(yaml.read_bytes()).hexdigest(),
                          "admitted": results}, indent=2))


if __name__ == "__main__":
    main()
