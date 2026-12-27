"""Compare the normalized Rust server diagnostics with the signed Linux x64 3.0.4 application."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "storage"))
from product_recovery import MARKER, command, marked, sha256


# Original components of the signed 3.0.4 Linux x64 Flatpak, verified against its OSTree commit.
PACKAGE = {
    "ImmichFolderWatch.Core.dll": "22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03",
    "YamlDotNet.dll": "d618138109a40e4a7250e49e2abad8c450e3636bee18d7499ab231e37fa9150a",
    "System.Private.Uri.dll": "dce56b911dec93cfaeaa759fb069714d397663ead3a8cac855f66bd72098aff1",
    "System.Private.CoreLib.dll": "26304a2985357b9ee277f273667fcd9c892edae3ee6eba76f739033e95eb39b3",
    "libcoreclr.so": "df5cfe7ba5abf7931f4836726f2fbb0d47dc32caa45d3c209ddf7ccd25c32f4c",
    "immich-folder-watch.runtimeconfig.json": "542c92af19efa01d5f899547dda634acddfdd16ff03970f25584a81ebd3f4a3d",
    "immich-folder-watch.deps.json": "0029f47709c9e4b0571819a1b8551cbcc1c4e4eb0bd74b34d0f90c18c8a30eae",
}


def urls(fixtures):
    corpus = json.loads(fixtures.read_bytes())
    yield from corpus["urls"].items()
    prefix, suffix = "https://x.invalid/", "/api"
    for length in corpus["lengths"]:
        yield f"uri-length-{length}", prefix + "a" * (length - len(prefix) - len(suffix)) + suffix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product", required=True, type=Path, help="built initialize_profile example")
    parser.add_argument("--storage-readback", required=True, type=Path, help="built StorageReadback.dll driver")
    parser.add_argument("--signed-package", required=True, type=Path, help="original Flatpak files/lib/immich-folder-watch")
    parser.add_argument("--dotnet", required=True, type=Path, help="dotnet host with the Linux x64 architecture")
    parser.add_argument("--output", required=True, type=Path, help="fresh directory below artifacts/rust")
    args = parser.parse_args()
    output = args.output.resolve()
    package = args.signed_package.resolve(strict=True)
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("This reference package requires native Linux x64")
    if not output.is_relative_to(ROOT / "artifacts/rust") or output.exists():
        raise ValueError("Use a fresh output directory below artifacts/rust")
    if any(sha256(package / name) != digest for name, digest in PACKAGE.items()):
        raise ValueError("The reference components differ from the signed 3.0.4 Linux x64 package")
    output.mkdir(mode=0o700, parents=True)
    product = output / "initialize_profile"
    checker = output / "StorageReadback.dll"
    shutil.copy2(args.product, product)
    shutil.copy2(args.storage_readback, checker)
    binaries = {path.name: sha256(path) for path in (product, checker)}
    env = dict(os.environ, IFW_ORACLE_EXPECT_ARCH="x64", LC_ALL="C.UTF-8", DOTNET_MULTILEVEL_LOOKUP="0",
               DOTNET_EnableDiagnostics="0", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="0")
    shipping = [args.dotnet.resolve(strict=True), "exec", "--runtimeconfig", package / "immich-folder-watch.runtimeconfig.json",
                "--depsfile", package / "immich-folder-watch.deps.json", checker, "--check-local-settings"]
    cases = {}
    trace = output / "signed-host.log"
    fixtures = HERE / "server-uri-cases.json"
    for name, url in urls(fixtures):
        for allow in (False, True):
            label = name + ("-allow" if allow else "-require")
            profile = marked(output / label)
            (profile / "Média").mkdir(mode=0o700)
            config = profile / "config.yaml"
            raw = json.dumps({"immich": {"serverApiUrl": url, "apiKey": "synthetic", "allowInsecureHttp": allow},
                              "watch": {"extensions": ["JPG"], "sources": [{"path": "Média"}]}}, ensure_ascii=False).encode()
            config.write_bytes(raw)
            original = hashlib.sha256(raw).hexdigest()
            observed = command([product, "--check-local-settings", profile], env, profile / "rust.json")
            # One complete trace identifies the private runtime and the validator loaded by the driver.
            oracle_env = {**env, "DOTNET_HOST_TRACE": "1", "DOTNET_HOST_TRACEFILE": str(trace)} if not cases else env
            reference = command([*shipping, profile], oracle_env, profile / "shipping.json")
            identity = {"os": "linux", "arch": "x64", "runtime": "10.0.12", "assembly": binaries[checker.name],
                        "core": PACKAGE["ImmichFolderWatch.Core.dll"], "sha256": original}
            messages = reference.get("messages")
            if (not isinstance(messages, list) or len(messages) > 1
                    or not all(isinstance(m, str) and m.startswith("immich.serverApiUrl ") for m in messages)
                    or reference != {**identity, "messages": messages}
                    or bytes(observed["originalSha256"]).hex() != original or config.read_bytes() != raw
                    or (profile / "qa.marker").read_bytes() != MARKER):
                raise ValueError("Unexpected profile or reference identity for " + label)
            if observed == {"originalSha256": list(bytes.fromhex(original)), "unresolvedUri": True}:
                status = "unresolved"
            elif set(observed) == {"originalSha256", "messages"} and isinstance(observed["messages"], list):
                status = "matched" if observed["messages"] == messages else "disagreement"
            else:
                raise ValueError("Unexpected product response for " + label)
            cases[label] = {"status": status, "yaml": original, "shipping": messages,
                            "product": observed.get("messages"), "rustReport": sha256(profile / "rust.json"),
                            "shippingReport": sha256(profile / "shipping.json")}
    if len(cases) != 176:
        raise ValueError("Expected 88 distinct URLs checked with HTTP disabled and enabled")
    host = trace.read_text()
    if (f"CoreCLR path = '{package / 'libcoreclr.so'}'" not in host
            or any(f"Adding tpa entry: {package / name}, " not in host for name in PACKAGE if name.endswith(".dll"))):
        raise ValueError("The reference driver did not use the complete signed runtime selection")
    if binaries != {path.name: sha256(path) for path in (product, checker)}:
        raise ValueError("A diagnostic executable changed during the comparison")
    if any(sha256(package / name) != digest for name, digest in PACKAGE.items()):
        raise ValueError("A shipping reference component changed during the comparison")
    counts = dict(Counter(row["status"] for row in cases.values()))
    report = {"cases": cases, "counts": counts, "executables": binaries, "inputSha256": sha256(fixtures),
              "package": PACKAGE, "signedHostTraceSha256": sha256(trace)}
    (output / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(counts, sort_keys=True))
    return 1 if "disagreement" in counts else 2 if "unresolved" in counts else 0


if __name__ == "__main__":
    sys.exit(main())
