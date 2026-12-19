"""Run the 3.0.4 folder model tests against the retained shipping assemblies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[4]
TEST_SOURCE = "src/ImmichFolderWatch.Tests.Core/Models/WatchSourceItemTests.cs"
ASSEMBLIES = {
    "ImmichFolderWatch.App.Shared.dll": "4787464c2b9619b7b09b1d61740c76b9862edfb1153a64e85c8779eab303ada8",
    "ImmichFolderWatch.Core.dll": "22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03",
}


def verify(sdk, package, runner):
    source = subprocess.check_output(["git", "show", "v3.0.4:" + TEST_SOURCE], cwd=ROOT)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for name in ("xunit.core.dll", "xunit.assert.dll", "xunit.abstractions.dll"):
            shutil.copyfile(runner / name, root / name)
        for name, digest in ASSEMBLIES.items():
            if hashlib.sha256((package / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unexpected shipping assembly: {name}")
            shutil.copyfile(package / name, root / name)

        model_tests = root / "WatchSourceItemTests.cs"
        model_tests.write_bytes(source)
        usings = root / "GlobalUsings.cs"
        usings.write_text("global using System.Collections.Generic;\nglobal using Xunit;\n")
        refs = sorted((sdk / "packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0").glob("*.dll"))
        refs.extend(root / name for name in [*ASSEMBLIES, "xunit.core.dll", "xunit.assert.dll"])
        dotnet = sdk / "dotnet"
        env = {**os.environ, "DOTNET_ROOT": str(sdk), "DOTNET_CLI_HOME": str(root),
               "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}
        executable = root / "FolderAlbumTests.dll"
        subprocess.run([dotnet, sdk / "sdk/10.0.401/Roslyn/bincore/csc.dll", "-nologo", "-nostdlib",
                        "-deterministic", "-nullable:enable", "-target:exe", "-out:" + str(executable),
                        *["-reference:" + str(p) for p in refs], usings, model_tests,
                        Path(__file__).with_name("FolderAlbumTests.cs")], env=env, check=True, stdout=sys.stderr)
        result = json.loads(subprocess.check_output([dotnet, "exec", "--runtimeconfig",
                            runner / "ImmichFolderWatch.Tests.Core.runtimeconfig.json", executable],
                            cwd=root, env=env))
        if len(result["tests"]) != 19 or result["assemblies"] != ASSEMBLIES:
            raise ValueError("Expected 19 passing cases from the released folder model test source")
        return {"source": TEST_SOURCE, "tag": "v3.0.4", "testSourceSha256": hashlib.sha256(source).hexdigest(),
                "assemblies": result["assemblies"], "passed": len(result["tests"]), "tests": result["tests"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--signed-package", type=Path, required=True)
    parser.add_argument("--test-runner", type=Path, required=True,
                        help="built Tests.Core directory providing the runtime configuration and xUnit assertions")
    args = parser.parse_args()
    print(json.dumps(verify(args.sdk.resolve(), args.signed_package.resolve(), args.test_runner.resolve()), indent=2))
