"""Compile the scheduling-validator consumer offline and check ordered diagnostics on typed YAML."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "yaml"))
from prepare import file_digest, graph


FIELDS = (("watch", "batchIntervalSeconds"), ("watch", "maxBatchSize"),
          ("watch", "fileReadyTimeoutSeconds"), ("retry", "maxAttempts"), ("retry", "baseDelayMilliseconds"))


def cases():
    # Keep all other runtime settings valid for the independent shipping comparison.
    prefix = ("immich: {serverApiUrl: https://example.invalid/api, apiKey: synthetic}\n")
    source = "  sources: [{path: ., extensions: [.jpg]}]\n"
    base = prefix + "watch:\n" + source

    def case(name, text, failed=(), parsed=True):
        raw = b"\xff\xfe" + text.replace("\n", "\r\n").encode("utf-16-le")
        messages = [f"{group}.{field} must be greater than zero." for group, field in failed]
        return name, raw, {"parsed": True, "messages": messages} if parsed else {"parsed": False}

    yield case("defaults", base)
    for values in itertools.product((0, 2147483647), repeat=5):
        sections = {"watch": source, "retry": ""}
        failed = []
        for (group, field), value in zip(FIELDS, values, strict=True):
            sections[group] += f"  {field}: {value}\n"
            if value == 0:
                failed.append((group, field))
        text = prefix + "".join(f"{group}:\n{body}" for group, body in sections.items())
        yield case("mask-" + "".join("1" if value else "0" for value in values), text, failed)
    yield case("minimum", base + "retry: {maxAttempts: -2147483648}\n", [FIELDS[3]])
    yield case("repeated-final-valid", base + "retry: {maxAttempts: -1, maxAttempts: 1}\n")
    yield case("repeated-final-zero", base + "retry: {maxAttempts: 1, maxAttempts: 0}\n", [FIELDS[3]])
    yield case("malformed-repeated", base + "retry: {maxAttempts: broken, maxAttempts: 1}\n", parsed=False)
    yield case("overflow", base + "retry: {maxAttempts: 2147483648}\n", parsed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filtered-sources", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True, help="native YAML oracle's reference directory")
    parser.add_argument("--output", type=Path, required=True, help="new directory for the synthetic cases")
    args = parser.parse_args()
    review = json.loads((HERE.parent / "yaml/inputs.json").read_bytes())
    locked = tomllib.loads((HERE / "Cargo.lock").read_text(encoding="utf-8"))["package"]
    archives = {(p["name"], p["version"], p["checksum"]) for p in locked if "source" in p}
    if archives != {(p["name"], p["version"], p["archive_sha256"]) for p in review["packages"]}:
        raise ValueError("The consumer's external archives differ from the reviewed YAML inputs")
    bundle = args.filtered_sources.resolve()
    casing = args.reference.resolve() / "casing.json"
    reference = json.loads((casing.parent / "reference.json").read_bytes())
    if (file_digest(bundle) != review["filtered_bundle_sha256"]
            or file_digest(casing) != reference["casingSha256"]):
        raise ValueError("The filtered YAML sources or native casing reference differ from their original receipt")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    result = {"filteredSourceSha256": file_digest(bundle), "casingSha256": file_digest(casing), "cases": {}}
    with tempfile.TemporaryDirectory(prefix="ifw-scheduling-") as tmp:
        work = Path(tmp)
        with tarfile.open(bundle, "r:") as archive:
            archive.extractall(work, filter="data")
        env = {**os.environ, "CARGO_HOME": str(work / "empty-cargo"), "CARGO_TARGET_DIR": str(work / "target")}
        cargo = ["cargo", "--config", 'source.crates-io.replace-with="reviewed"',
                 "--config", "source.reviewed.directory=" + json.dumps(str(work / "vendor"))]
        native = subprocess.check_output(["rustc", "-vV"], text=True, env=env)
        target, = [line.removeprefix("host: ") for line in native.splitlines() if line.startswith("host: ")]
        platform, arch = ("windows" if "windows" in target else "linux"), ("Arm64" if target.startswith("aarch64") else "X64")
        if reference["platform"] != platform or reference["architecture"].lower() != arch.lower():
            raise ValueError("The casing observation is from another native target")
        metadata = subprocess.check_output([*cargo, "metadata", "--frozen", "--format-version", "1", "--filter-platform", target],
                                           cwd=HERE, env=env)
        if graph(json.loads(metadata)) != review["target_graphs"][target]:
            raise ValueError("The consumer did not use the reviewed YAML features")
        subprocess.run([*cargo, "build", "--frozen", "--release", "--target", target], cwd=HERE, env=env, check=True)
        exe = work / "target" / target / "release" / ("ifw-config-validation-assessment" + (".exe" if os.name == "nt" else ""))
        result.update(target=target, rustc=native.splitlines()[0], checkerSha256=file_digest(exe))
        for name, raw, expected in cases():
            case = output / name
            case.mkdir()
            (case / "config.yaml").write_bytes(raw)
            readback = subprocess.check_output([exe, casing], input=raw, cwd=case, env=env, timeout=30)
            (case / "rust.json").write_bytes(readback)
            if json.loads(readback) != expected:
                raise ValueError(f"Unexpected ordered result for {name}")
            result["cases"][name] = {"yaml": hashlib.sha256(raw).hexdigest(), "rust": file_digest(case / "rust.json")}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{target}: {len(result['cases'])} scheduling profiles checked")


if __name__ == "__main__":
    main()
