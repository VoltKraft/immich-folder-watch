"""Check the complete transport with only the ARM64 import library substituted."""

import hashlib
import json
import os
import shutil
import sys
import tomllib
import uuid
from pathlib import Path

from formats import pe_imports
from inputs import BASE, HERE, LIBRARY, ROOT, sha

REALTIME = HERE.parent / "realtime"
NAME = "windows_aarch64_msvc"
TARGET = "aarch64-pc-windows-msvc"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
sys.path.insert(0, str(REALTIME))
import hyper_util_source


def registry_cache(dst, lock, suite="transport"):
    caches = [BASE.parent / "realtime-cargo", BASE.parent / "realtime-assessment/cargo-home",
              BASE.parent / "assessment-cache"]
    for home in caches:
        for index in (home / "registry/index").glob("index.crates.io-*"):
            cache = home / "registry/cache" / index.name
            expected = [(cache / f"{p['name']}-{p['version']}.crate", p["checksum"])
                        for p in lock["package"] if "source" in p]
            if not all(file.is_file() for file, _ in expected):
                continue
            shutil.copytree(index, dst / "index" / index.name)
            isolated = dst / "cache" / index.name
            isolated.mkdir(parents=True)
            for file, checksum in expected:
                if sha(file) != checksum:
                    raise ValueError(f"Locked {suite} source changed: {file.name}")
                shutil.copyfile(file, isolated / file.name)
            return len(expected)
    raise ValueError(f"The {suite} (--locked) assessment must first populate its job-local registry cache")


def compare_lock(before, after, name=NAME, suite="transport"):
    before = {**before, "package": [dict(pkg) for pkg in before["package"]]}
    for pkg in before["package"]:
        if pkg["name"] == name and pkg["version"] == "0.52.6":
            del pkg["source"]
            del pkg["checksum"]
            break
    else:
        raise ValueError("Missing original Microsoft registry package")
    if before != after:
        raise ValueError(f"Replacing the single import package changed the remaining {suite} lock")


def check_link_response(response, library):
    """Require the exact isolated path in the full-path MSVC link response."""
    raw = response.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else (
        "utf-16-le" if b"\0" in raw[:16] else "utf-8-sig")
    matches = [line.strip(' "\t') for line in raw.decode(encoding).splitlines()
               if line.strip(' "\t').lower().endswith(LIBRARY)]
    if len(matches) != 1 or not Path(matches[0]).samefile(library):
        raise ValueError("The final link response did not resolve the isolated import library")


def stage_transport(folder):
    project = folder / "tools/rust-qa/realtime"
    originals = [REALTIME / "Cargo.toml", REALTIME / "Cargo.lock", ROOT / "rust/Cargo.toml"]
    for crate in (REALTIME, ROOT / "rust/crates/ifw-immich", ROOT / "rust/crates/ifw-http"):
        if crate != REALTIME:
            originals.append(crate / "Cargo.toml")
        originals.extend(sorted((crate / "src").rglob("*.rs")))
    sources = {}
    for original in originals:
        relative = original.relative_to(ROOT)
        dest = folder / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, dest)
        sources[relative.as_posix()] = sha(dest)
    settings = tomllib.loads((project / "Cargo.toml").read_text("utf-8"))
    if settings["patch"]["crates-io"] != {"hyper-util": {"path": "../../../artifacts/rust/realtime-sources/hyper-util"}}:
        raise ValueError("Unexpected transport source patch")
    hyper = folder / "artifacts/rust/realtime-sources/hyper-util"
    ref = hyper_util_source.verify(hyper_util_source.ARCHIVE, hyper_util_source.SOURCE)
    shutil.copytree(hyper_util_source.SOURCE, hyper)
    if hyper_util_source.verify(hyper_util_source.ARCHIVE, hyper) != ref:
        raise ValueError("The isolated hyper-util source differs from its reviewed original")
    return project, sources, ref


def graph_signature(metadata, paths, home):
    """Preserve target features, package IDs and all dependency edges across one input replacement."""
    identities = {}
    found = set()
    for pkg in metadata["packages"]:
        name = pkg["name"]
        parent = Path(pkg["manifest_path"]).resolve().parent
        if name in paths:
            if pkg["source"] is not None or parent != paths[name]:
                raise ValueError("Unexpected local Cargo source for " + name)
            found.add(name)
        elif pkg["source"] != REGISTRY or not parent.is_relative_to(home / "registry/src"):
            raise ValueError("Unexpected Cargo source for " + name)
        identities[pkg["id"]] = (name, pkg["version"])
    if found != paths.keys() or len(set(identities.values())) != len(identities):
        raise ValueError("Missing or ambiguous Cargo package identity")
    nodes = []
    for node in metadata["resolve"]["nodes"]:
        edges = [(dep["name"], identities[dep["pkg"]], sorted(
            (kind["kind"] or "normal", kind["target"] or "") for kind in dep["dep_kinds"])) for dep in node["deps"]]
        nodes.append((identities[node["id"]], sorted(node["features"]), sorted(edges)))
    return hashlib.sha256(json.dumps(sorted(nodes), separators=(",", ":")).encode()).hexdigest()


FALLBACK_CASES = {"fallback", "fallback-bounded", "fallback-redirect", "fallback-rejected"}


def access_observations(report):
    cases = report["cases"]
    # Older compiler receipts used fourteen GET-only scenarios.
    has_posts = "fallback-rejected" in cases
    if len(cases) != (17 if has_posts else 14) or has_posts and not FALLBACK_CASES <= cases.keys():
        raise ValueError("Incomplete native access checks")
    boundaries = set()
    observations = {}
    for name, case in cases.items():
        requests = [dict(request) for request in case["requests"]]
        posts = [i for i, request in enumerate(requests) if request.get("method") == "POST"]
        if posts != ([len(requests) - 1] if has_posts and name in FALLBACK_CASES else []):
            raise ValueError("Unexpected empty upload sequence for " + name)
        for index in posts:
            request = requests[index]
            boundary = request.pop("boundary", None)
            if not isinstance(boundary, str):
                raise ValueError("Missing observed multipart boundary")
            parsed = uuid.UUID(boundary)
            if (parsed.version != 4 or str(parsed) != boundary or boundary in boundaries
                    or request.get("emptyMultipart") is not True
                    or request.get("keyMatched") is not True or request.get("userAgentMatched") is not True
                    or request["path"] != "/reverse/Media/API/assets"):
                raise ValueError("Invalid observed empty multipart request")
            boundaries.add(boundary)
        observations[name] = requests, case["result"], case["redirectConnected"]
    return observations


def check_access(original, rebuilt, executable_sha):
    if (rebuilt["probeSha256"] != executable_sha
            or access_observations(original) != access_observations(rebuilt)):
        raise ValueError("The relinked native access observations differ")


def variant(work, source, rebuilt, compiler, target, run, env, native, result):
    folder = work / "variant"
    if target != TARGET:
        raise ValueError("The transport import comparison needs the native ARM64 Windows target")
    project, result["sourceFiles"], result["reconstructedHyperUtil"] = stage_transport(folder)
    pins = json.loads((REALTIME / "inputs.json").read_bytes())
    if sha(project / "Cargo.lock") != pins["lockSha256"]:
        raise ValueError("The original transport lock differs from its source review")
    override = folder / "imports"
    shutil.copytree(source, override)
    shutil.copyfile(rebuilt, override / "lib" / LIBRARY)
    changed = [path.relative_to(source).as_posix() for path in source.rglob("*")
               if path.is_file() and sha(path) != sha(override / path.relative_to(source))]
    if changed != ["lib/" + LIBRARY]:
        raise ValueError(f"Unexpected changes in private transport input: {changed}")
    original = tomllib.loads((project / "Cargo.lock").read_text("utf-8"))
    home = work / "cargo"
    result["lockedRegistryArchives"] = registry_cache(home / "registry", original)
    env = {k: v for k, v in env.items() if not (k.startswith(("CARGO_", "RUSTC_", "RUSTDOC", "RING_"))
           or k in ("RUSTFLAGS", "RUSTC", "CFLAGS", "LDFLAGS", "CPPFLAGS", "CXXFLAGS"))}
    env.update(CARGO_HOME=str(home), CARGO_TARGET_DIR=str(work / "target"), RUSTC=str(compiler),
               CARGO_NET_OFFLINE="true", PATH=str(compiler.parent) + os.pathsep + env["PATH"])
    cargo = compiler.with_name("cargo" + compiler.suffix)
    paths = {"ifw-realtime-probe": project, "ifw-immich": folder / "rust/crates/ifw-immich",
             "ifw-http": folder / "rust/crates/ifw-http", "hyper-util": folder / "artifacts/rust/realtime-sources/hyper-util"}

    def metadata():
        return json.loads(run([cargo, "metadata", "--frozen", "--format-version=1",
                               "--filter-platform", target], project, env=env))

    baseline = graph_signature(metadata(), paths, home)
    with (project / "Cargo.toml").open("a", encoding="ascii", newline="\n") as file:
        file.write('\n[patch.crates-io.windows_aarch64_msvc]\npath = "../../../imports"\n')
    run([cargo, "update", "--offline", "-p", NAME, "--precise", "0.52.6"], project, env=env)
    compare_lock(original, tomllib.loads((project / "Cargo.lock").read_text("utf-8")))
    if graph_signature(metadata(), {**paths, NAME: override}, home) != baseline:
        raise ValueError("Replacing the import archive changed the remaining ARM64 dependency graph")
    result["originalAndRelinkedTargetGraphSha256"] = baseline
    result.update(changedInput=changed[0], librarySha256=sha(rebuilt), isolatedLockSha256=sha(project / "Cargo.lock"))
    if not native:
        return
    # The full-path response file lists resolved inputs loaded by the final MSVC link.
    response = work / "transport-link.rsp"
    link_map = work / "transport.map"
    run([cargo, "rustc", "--release", "--frozen", "--target", target, "--bin", "ifw-realtime-probe", "--", "-C", f"link-arg=/LINKREPROFULLPATHRSP:{response}",
         "-C", f"link-arg=/MAP:{link_map}"],
        project, env=env, timeout=1500)
    check_link_response(response, override / "lib" / LIBRARY)
    result["linkerConfirmedIsolatedLibrary"] = True
    result["featureMapProviders"] = sorted({line.split()[-1] for line in
           link_map.read_text(encoding="utf-8-sig", errors="replace").splitlines()
           if "IsProcessorFeaturePresent" in line})
    original_exe = BASE.parent / "realtime-build" / target / "release/ifw-realtime-probe.exe"
    reference = BASE.parent / "realtime-native" / target
    receipt = json.loads((reference / "result.json").read_bytes())
    original_sessions = json.loads((reference / "sessions.json").read_bytes())
    original_access = json.loads((reference / "access-check.json").read_bytes())
    original_hash = sha(original_exe)
    if (receipt.get("passed") is not True or receipt["target"] != target or receipt["lockSha256"] != pins["lockSha256"]
            or receipt["inputs"]["canonicalInventorySha256"] != pins["graphs"][target]["sha256"]
            or receipt["reconstructedHyperUtil"] != result["reconstructedHyperUtil"]
            or any(receipt["sourceFiles"].get(path) != value for path, value in result["sourceFiles"].items())
            or any(sha(reference / filename) != receipt["outputs"][filename] for filename in ("sessions.json", "access-check.json"))
            or any(data["probeSha256"] != original_hash for data in (original_sessions, original_access))):
        raise ValueError("Original transport sources or executable differ from their passing ARM64 evidence")
    for filename in ("verify.py", "access_check.py", "https_proxy.py", "namespace_refusal.py", "windows_system_fixture.py"):
        path = REALTIME / filename
        if sha(path) != receipt["sourceFiles"][path.relative_to(ROOT).as_posix()]:
            raise ValueError("The native peer changed since the source build")
    result["originalRunSha256"] = sha(reference / "result.json")
    candidate = work / "target" / target / "release/ifw-realtime-probe.exe"
    original_imports, candidate_imports = pe_imports(original_exe), pe_imports(candidate)
    if original_imports != candidate_imports or not any(
            "IsProcessorFeaturePresent" in symbols for dll, symbols in candidate_imports.items()
            if dll.lower() == "kernel32.dll"):
        raise ValueError("The original and relinked transport's OS imports differ or omit the CPU feature query")
    sessions = work / "sessions.json"
    run([sys.executable, REALTIME / "verify.py", "--probe", candidate, "--output", sessions],
        project, env=env, timeout=900)
    observations = json.loads(sessions.read_bytes())
    cases = observations["cases"]
    if (len(cases) != 53 or observations["probeSha256"] != sha(candidate) or cases.keys() != original_sessions["cases"].keys()
            or not {"wrong-host-tls", "stop-before-ack", "close-timeout", "ack-after-upgrade", "stalled-probe",
                    "escaped-namespace", "escaped-root-api", "server-disconnect-poll", "server-disconnect-ws",
                    "server-disconnect-then-close", "engine-close-poll", "engine-close-ws",
                    "peer-close-root", "peer-close-namespace", "reconnect", "reconnect-namespace",
                    "reconnect-refused", "reconnect-redirect", "reconnect-polling", "reconnect-no-max-payload",
                    "upgrade-http-503", "upgrade-redirect", "probe-refused"} <= cases.keys()
            or observations["redirectTargetRequests"] != 0 or observations["redirectTargetCredentials"] != 0):
        raise ValueError("Native transport observations are incomplete")
    access = work / "access-check.json"
    run([sys.executable, "-B", REALTIME / "access_check.py", "--probe", candidate, "--output", access], project, env=env)
    checked = json.loads(access.read_bytes())
    check_access(original_access, checked, sha(candidate))
    result.update(accessCheck=checked, accessCheckSha256=sha(access),
                  originalSessionsSha256=sha(reference / "sessions.json"), originalAccessCheckSha256=sha(reference / "access-check.json"),
                  probeSha256=sha(candidate), originalProbeSha256=sha(original_exe),
                  peerSourceSha256=sha(REALTIME / "verify.py"), peImportCount=sum(map(len, candidate_imports.values())),
                  sessions=observations, sessionsSha256=sha(sessions))
