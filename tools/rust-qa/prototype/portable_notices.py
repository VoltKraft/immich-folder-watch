"""Reproduce the original notices for the Cargo units in a portable build."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
QA = ROOT / "tools/rust-qa"
sys.path.insert(0, str(QA / "combined-profile"))
import notices
import sbom
import source_notices
import unix_adapter
from gui.startup import vendor
import workspace_http
from package import LAUNCHER_TARGETS, TARGETS, application_target

CACHE = ROOT / "artifacts/rust"
COMBINED = CACHE / "combined-profile"
# Byte digest of inventory.json identified by the later Linux notice archive's sourceInventorySha256.
INVENTORY_SHA = "b635fdcf25d4b316fbcc49d8bc8a7f429cbb7d89cf8910018d9f44abc6ce9551"
INVENTORY = COMBINED / "runs/windows-startup-source-review-01/inventory.json"
BASELINES = {
    "linux-x64": {"9bc581c723cee10b8b09b5ff2a12b08d8797cd183f54a816e4602ab4c9d25024",
                  "83d831bb30d23a9f8bec9393954b96692401992c951cfbdcff3b81d417eb5d30"},
    "windows-x64": {"f22e570504e3cfc892779afe05c08fa247e4cc0c35bbaccd5f359ac56de76a4c",
                    "59c882e7b690ca74e645417cac5e76d02ab07f4ab03864d0f072671f0b592502"},
}
BROTLI_PACKAGES = {"alloc-no-stdlib v3.0.0", "alloc-stdlib v0.3.0", "brotli-decompressor v6.4.2"}


def decoder_inventory(revision, selected, inventory):
    """Supplement the historical GUI inventory only for the newly linked worker crates."""
    if not selected:
        return {}
    source = workspace_http.DECODERS.relative_to(ROOT)
    review = workspace_http.decoder_packages(sbom.blob(revision, source.as_posix()))
    rows = {}
    for item in review:
        key = item["name"] + " v" + item["version"]
        if key not in selected:
            continue
        supplemental = {(source.parent / "notices" / notice["file"]).as_posix(): notice["sha256"]
                        for notice in item.get("upstreamNotices", {}).values()}
        for path, digest in supplemental.items():
            sbom.require(inventory["originalNoticeFiles"].setdefault(path, digest) == digest,
                         "Conflicting original decoder notice: " + path)
        rows[key] = dict(item, source="registry+https://github.com/rust-lang/crates.io-index",
                         supplementalNotices=supplemental, native={}, shaders={})
    sbom.require(rows.keys() == selected, "Missing source review for a linked metadata decoder")
    return rows


def source_manifests(revision):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Expected the full Git commit for the portable programs")
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", revision, "--", "rust", "tools/rust-qa/yaml/Cargo.toml"], cwd=ROOT, text=True).splitlines()
    local, locked = {}, {}
    manifests = {p: tomllib.loads(sbom.blob(revision, p).decode()) for p in paths if p.endswith("/Cargo.toml")}
    for path, manifest in manifests.items():
        package = manifest.get("package")
        if not package:
            continue
        workspace = next(manifests[str(parent / "Cargo.toml")]["workspace"]
                         for parent in PurePosixPath(path).parents
                         if "workspace" in manifests.get(str(parent / "Cargo.toml"), {}))
        values = {k: workspace["package"][k] if package[k] == {"workspace": True} else package[k]
                  for k in ("version", "license")}
        key = package["name"] + " v" + values["version"]
        sbom.require(key not in local and values["license"] == "AGPL-3.0-only", "Unreviewed project package: " + key)
        local[key] = path
    for path in paths:
        if path.endswith("/Cargo.lock"):
            for row in tomllib.loads(sbom.blob(revision, path).decode())["package"]:
                key = row["name"] + " v" + row["version"]
                identity = (row.get("source"), row.get("checksum"))
                sbom.require(locked.setdefault(key, identity) == identity, "Conflicting locked sources: " + key)
    return local, locked


HYPER_PATCH = "tools/rust-qa/realtime/hyper-util-connect.patch"
HYPER_DNS = "src/client/legacy/connect/dns.rs"
HYPER_DNS_PATCH_SHA = "479be6a6b9192fb85ac631904516ab00a49e4c4bd408d1e612a6c499648133d0"
HYPER_DNS_TREE_SHA = "b96c83f9e7f9a9e07afb6555bf6e4c83a0bea55f7354324bd348fbf512d32a97"
HYPER_DNS_CHANGE = {
    "originalSha256": "3a4225a352ecc10c5724793697d967a58a5a6ac1e8f908eb4c0248e8e7d36657",
    "patchedSha256": "8560d9d5933d649446222b59171590e7edd0887dc807677cd4c219e1327d9355",
}


def hyper_source_row(row, revision):
    """Select the previous review or its three-file successor by the actual Git patch."""
    previous = row["reconstructedSource"]
    patch_sha = sbom.sha(sbom.blob(revision, HYPER_PATCH))
    if patch_sha == previous["patchSha256"]:
        return row
    sbom.require(patch_sha == HYPER_DNS_PATCH_SHA, "Unreviewed hyper-util patch in the selected Git revision")
    expected = {**previous, "patchSha256": patch_sha, "treeSha256": HYPER_DNS_TREE_SHA,
                "changes": {**previous["changes"], HYPER_DNS: HYPER_DNS_CHANGE}}
    # Verify the original archive, every compiler input, the unchanged license and
    # both CONNECT preimages and postimages before carrying the old review forward.
    actual = source_notices.hyper_util_source.verify(source_notices.hyper_util_source.ARCHIVE, source_notices.HYPER_ROOT)
    sbom.require(actual == expected, "The hyper-util compiler source differs from the reviewed DNS update")
    dns = (source_notices.HYPER_ROOT / HYPER_DNS).read_bytes()
    sbom.require(not source_notices.ranges(dns, ".rs") and HYPER_DNS not in row["sourceAttributions"],
                 "The changed DNS source requires a new attribution review")
    return {**row, "reconstructedSource": actual, "compilerTree": source_notices.hyper_tree(actual)}


@contextmanager
def compiler_source(row, revision):
    """Keep the exact reviewed source available while reading its attributions."""
    receipt = row.get("reconstructedSource")
    if not receipt:
        yield None
        return
    hyper = source_notices.hyper_util_source
    if row["name"] != "hyper-util" or receipt["patchSha256"] == hyper.PATCH_SHA:
        yield source_notices.reconstructed_root(row)
        return
    # Older packages can be rebuilt in the current checkout without switching
    # its active Cargo dependency. Start with the same original crates.io bytes.
    original = hyper.archive_files(hyper.ARCHIVE)
    expected = {name: sbom.sha(data) for name, data in original.items()}
    for path, change in receipt["changes"].items():
        sbom.require(expected[path] == change["originalSha256"], "Historical hyper-util preimage differs")
        expected[path] = change["patchedSha256"]
    patch = sbom.blob(revision, HYPER_PATCH)
    sbom.require(sbom.sha(patch) == receipt["patchSha256"] and receipt["archiveSha256"] == hyper.ARCHIVE_SHA
                 and receipt["upstreamCommit"] == hyper.UPSTREAM, "Historical hyper-util inputs differ")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "hyper-util"
        for name, data in original.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CEILING_DIRECTORIES=str(Path(work).resolve()), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error-all", "-"],
                       input=patch, cwd=root, env=env, check=True)
        files = list(root.rglob("*"))
        actual = {p.relative_to(root).as_posix(): hyper.sha(p) for p in files if p.is_file()}
        tree_sha = sbom.sha(json.dumps(actual, sort_keys=True, separators=(",", ":")).encode())
        sbom.require(not any(p.is_symlink() for p in files) and actual == expected and tree_sha == receipt["treeSha256"]
                     and len(actual) == receipt["fileCount"] and source_notices.hyper_tree(receipt) == row["compilerTree"],
                     "Historical hyper-util compiler tree differs")
        yield root


def patched_inputs(row, revision, members, text_review):
    name = row["name"]
    exclusions = source_notices.fixture_exclusions(row)
    if exclusions:
        return exclusions
    reconstruction = row.get("reconstructedSource")
    if reconstruction:
        if name == "hyper-util":
            notices.git_member(members, revision, HYPER_PATCH, reconstruction["patchSha256"])
        else:
            sbom.require(name in text_review["trees"] and row["compilerTree"] == text_review["trees"][name],
                         "GUI text tree differs from the selected Git revision: " + name)
            if name == "unicode-bidi":
                sbom.require(reconstruction["upstreamCommit"] == text_review["unicodeBidiRevision"] and
                             reconstruction["unicodeTableSha256"] == text_review["reconstructedTableSha256"],
                             "Unreviewed Unicode source or bidi table")
            else:
                sbom.require(reconstruction["patchCommit"] == text_review["patchHead"] and
                             reconstruction["appliedRustDiffSha256"] == text_review["appliedRustDiffSha256"] and
                             row["archiveSha256"] == text_review["baseCrates"][name], "Unreviewed GUI text changes")
        return reconstruction
    if "sourceProjection" in row:
        review = sbom.blob(revision, "tools/rust-qa/kit-sources.json")
        pins = json.loads(review)
        crate = name + "-" + row["version"]
        sbom.require(row["sourceProjection"] == {"archiveSha256": pins["archives"][crate],
                                                "reviewSha256": sbom.sha(review)}
                     and row["archiveSha256"] == pins["upstream"][crate]
                     and row["compilerTree"]["transformations"] == pins["changes"][crate],
                     "Source kit differs from reviewed changes")
        return row["sourceProjection"]
    if row.get("registryCorrection"):
        atspi = name == "atspi-common"
        sbom.require(atspi or name == "accesskit_unix", "Unexpected registry correction")
        filename = "atspi-review.json" if atspi else "source-review.json"
        review = json.loads(sbom.blob(revision, "tools/rust-qa/gui/flatpak-accessibility/" + filename))
        correction = (unix_adapter.atspi_correction(row["compilerTree"], row["notices"]) if atspi else
                      unix_adapter.correction(row["compilerTree"], row["supplementalNotices"]))
        sbom.require(review["archiveSha256"] == row["archiveSha256"] and correction == row["registryCorrection"],
                     "Unreviewed accessibility correction")
        crate = name + "-" + row["version"]
        lock = sbom.sha(sbom.blob(revision, "tools/rust-qa/gui/Cargo.lock"))
        directory = CACHE / "gui-registry" / vendor.GUI_LOCK_RECEIPTS[lock] / "registry/src/reviewed"
        vendor.verify_sources(directory, {(name, row["version"]): row["archiveSha256"]}, {crate: row["compilerTree"]})
        if not atspi:
            for path, change in review["files"].items():
                actual = (directory / crate / path).read_bytes()
                spans = row["sourceAttributions"][path]
                sbom.require(spans["sha256"] == change["before"], "Changed original AccessKit attribution")
                members.update(source_notices.excerpt_members({**spans, "sha256": change["after"]}, actual))
        return review
    return None


def source_record(key, row, inventory, revision, target, caches, reuse, text_review):
    content, extracted = {}, {}
    with compiler_source(row, revision) as root:
        reconstructed = patched_inputs(row, revision, content, text_review)
        source = notices.external_notices(row, inventory, revision, caches, content, reuse, target, compiler_root=root)
    package = sbom.external_package(key, row, extracted)
    prefix = row["name"] + "-" + row["version"]
    for path, info in row.get("protocols", {}).items():
        grant = sbom.protocol_package(prefix, path, info, row, extracted, reuse)["licenseConcluded"]
        sbom.require(source["protocolGrants"][f"crates/{prefix}/{path}"]["license"] == grant,
                     "Protocol grant differs from the reviewed XML")
    # Keep both the redistribution texts and the maps to their original source paths.
    names = set(content)
    names.update(grant["text"] for grant in source.get("protocolGrants", {}).values())
    record = {k: source[k] for k in ("reviewedTopLevelLicense", "sourceProjection", "sourceAttributions", "protocolXml",
              "protocolGrants", "coreProtocolGenerator", "ringSourceInputs", "ringTargetSelection",
              "compressionSource", "sqlitePublicDomainHeader") if k in source}
    record.update(licenseDeclared=package["licenseDeclared"], licenseConcluded=package["licenseConcluded"],
                  archiveSha256=row["archiveSha256"], upstreamArchive=source["upstreamArchive"],
                  compilerTree=source["compilerTree"], sourceInfo=source["upstreamArchive"],
                  notices=sorted(names))
    if "standardDictionary" in row:
        # The exact crate declares slash-separated alternatives. Its retained Google inputs
        # carry MIT, while its implementation and binary redistribution notice carry BSD.
        record.update(licenseDeclared="BSD-3-Clause OR MIT", licenseConcluded=row["selected"],
                      standardDictionary=row["standardDictionary"])
        record["sourceInfo"] += " with the RFC 7932 dictionary, SHA-256 " + row["standardDictionary"]["sha256"]
    if reconstructed:
        record["verifiedReconstruction"] = reconstructed
        record["sourceInfo"] += " with reviewed changes; " + sbom.canonical(reconstructed)
    if row["native"]:
        record["retainedNativeInputs"] = row["native"]
    if row["shaders"]:
        record["retainedShaderInputs"] = row["shaders"]
    if extracted:
        record["extractedLicenses"] = extracted
    return content, record


def font_notices(revision, previous, inventory, text_review, members):
    original = json.loads(sbom.blob(revision, "rust/audit/gui-inputs.json"))["files"]
    base = {Path(r["path"]).name: r for r in original if r["path"].endswith((".ttf", ".otf"))}
    extra = text_review["fonts"]
    sbom.require(previous.keys() == inventory["fonts"].keys() == base.keys() | extra.keys() and len(previous) == 5,
                 "Unexpected portable font inventory")
    for name, font in previous.items():
        if name in base:
            facts = base[name]
            data = sbom.blob(revision, "rust/" + facts["path"])
        else:
            facts = extra[name]
            data = (QA / "gui/artifacts/fonts" / name).read_bytes()
        path = "rust/assets/fonts/" + facts.get("notice", "OFL-1.1.txt")
        sbom.require(sbom.sha(data) == font["assetSha256"] == inventory["fonts"][name]["sha256"] == facts["sha256"]
                     and font["source"] == facts.get("url", facts.get("source"))
                     and font["notice"] == "repository/" + path and font["license"] == "OFL-1.1",
                     "Font source or grant differs: " + name)
        notices.git_member(members, revision, path, inventory["originalNoticeFiles"][path])
    return previous


def current_review(revision, target, path):
    """Authenticate the regenerated source review and target graph against the selected commit."""
    review = json.loads(sbom.blob(revision, "tools/rust-qa/combined-profile/review.json"))
    inventory = json.loads(path.read_bytes())
    sbom.require(sbom.sha(sbom.canonical(inventory).encode()) == review["inventorySha256"],
                 "Unreviewed source and attribution inventory")
    features = json.loads((path.parent / (target + ".json")).read_bytes())["features"]
    fingerprint = review["targets"][target]["normalBuildFeatureSetsSha256"]
    sbom.require(sbom.sha(sbom.canonical(features).encode()) == fingerprint, "Unreviewed target graph")
    fonts = {font["name"]: dict(source=font["downloadLocation"], assetSha256=font["checksums"][0]["checksumValue"],
                                version=font["versionInfo"], copyright=font["copyrightText"],
                                trademark=font["attributionTexts"], license=font["licenseConcluded"])
             for font in sbom.fonts(revision, inventory)}
    text_fonts = json.loads(sbom.blob(revision, "rust/audit/gui-text-inputs.json"))["fonts"]
    for name, font in fonts.items():
        font["notice"] = "repository/rust/assets/fonts/" + text_fonts.get(name, {}).get("notice", "OFL-1.1.txt")
    return inventory, features.keys(), fonts


def historical_review(platform, baseline):
    with baseline.open("rb") as stream:
        sbom.require(hashlib.file_digest(stream, "sha256").hexdigest() in BASELINES.get(platform, set()),
                     "Expected reviewed original notices for " + platform)
    inventory_path = baseline.parent / "inventory.json"
    if not inventory_path.is_file():
        inventory_path = INVENTORY
    raw = inventory_path.read_bytes()
    sbom.require(sbom.sha(raw) == INVENTORY_SHA, "Unreviewed source and attribution inventory")
    with ZipFile(baseline) as archive:
        previous = json.loads(archive.read("manifest.json"))
        sbom.require(previous["target"] == LAUNCHER_TARGETS.get(platform, TARGETS[platform]) and previous["format"] == 2, "Unreviewed native notice target")
    return json.loads(raw), previous["packages"].keys(), previous["fonts"]


def assemble(platform, revision, components, baseline):
    target = application_target(platform, revision)
    # The reviewed four-platform graph includes the matching MSVC import
    # description. The actual GNU target's units are pinned in gnullvm.py.
    baseline_target = target.replace("-gnullvm", "-msvc")
    current = baseline.name == "inventory.json"
    if current:
        inventory, reviewed, assets = current_review(revision, baseline_target, baseline)
    else:
        inventory, reviewed, assets = historical_review(platform, baseline)
    external = {r["name"] + " v" + r["version"]: r for r in inventory["packages"]}
    if target != baseline_target:
        import gnullvm, gnullvm_notices
        arch = target.split("-")[0]
        prior = f"windows_{arch}_msvc v0.52.6"
        replacement = f"windows_{arch}_gnullvm v0.52.6"
        sbom.require(current and prior in reviewed and prior not in components and replacement in components,
                     "Expected reviewed GNU Windows import descriptions")
        row = gnullvm_notices.row(target, external.pop(prior))
        name = f"{row['name']}-{row['version']}.crate"
        cache = CACHE / "gui-registry" / gnullvm.GUI / "registry/cache/reviewed"
        gnullvm_notices.verify_source(target, (cache / name).read_bytes())
        external[replacement] = row
        reviewed = (set(reviewed) - {prior}) | {replacement}
    local, locked = source_manifests(revision)
    decoder_rows = decoder_inventory(revision, components & locked.keys() & BROTLI_PACKAGES, inventory)
    sbom.require(not decoder_rows.keys() & external.keys(), "Duplicate reviewed decoder source")
    external.update(decoder_rows)
    packages, members = {}, {}
    unknown = components - (local.keys() | external.keys()) | (components - locked.keys())
    sbom.require(not unknown, "Unreviewed portable Cargo packages: " + ", ".join(sorted(unknown)))
    caches = [*source_notices.caches(), COMBINED / "ordinary-ubuntu-supply-01/registry/cache/reviewed",
              *(CACHE / "cargo-home/registry/cache").glob("*")]
    if target != baseline_target:
        caches.insert(0, cache)
    reuse = source_notices.protocol_license_texts(inventory, external)
    text_review = json.loads(sbom.blob(revision, "rust/audit/gui-text-inputs.json"))
    for key in sorted(components):
        if key in local:
            sbom.require(key not in external and locked[key] == (None, None), "Ambiguous project source: " + key)
            notice = "repository/LICENSE"
            members[notice] = sbom.blob(revision, "LICENSE")
            packages[key] = dict(licenseDeclared="AGPL-3.0-only", licenseConcluded="AGPL-3.0-only",
                                 sourceInfo=f"Git {revision}, {local[key]}", notices=[notice])
            continue
        row = external[key]
        if key == "hyper-util v0.1.21":
            row = hyper_source_row(row, revision)
        if locked[key] == (None, None):
            sbom.require(bool(row.get("reconstructedSource")), "Unreviewed path dependency: " + key)
        else:
            sbom.require(locked[key] == (row["source"], row["archiveSha256"]), "Changed Cargo source: " + key)
        sbom.require(key in reviewed or key in decoder_rows
                     or target in row.get("compressionSourceByTarget", {}), "Package not reviewed for this platform: " + key)
        # The reviewed ring recipe selects by Windows OS and CPU. Both
        # ABIs use the same NASM inputs on x64 and win64 sources on ARM64.
        content, packages[key] = source_record(key, row, inventory, revision, baseline_target, caches, reuse, text_review)
        for path, data in content.items():
            sbom.require(members.setdefault(path, data) == data, "Conflicting notice source: " + path)
    fonts = (font_notices(revision, assets, inventory, text_review, members)
             if any(local.get(k) == "rust/desktop/Cargo.toml" for k in components) else {})
    # A selected Wayland XML may refer to a full REUSE license carried by a different crate.
    # Retain that text even when the crate providing the license was not compiled.
    referenced = {path for record in packages.values() for path in record["notices"]}
    for grant in reuse.values():
        path = grant["path"]
        if path in referenced and path not in members:
            _, prefix, relative = path.split("/", 2)
            package, version = prefix.rsplit("-", 1)
            row = external[package + " v" + version]
            members.update(notices.crate_members(prefix, row["archiveSha256"], {relative: grant["sha256"]}, caches))
    if not current:
        with ZipFile(baseline) as archive:
            previous = json.loads(archive.read("manifest.json"))
            for path, data in members.items():
                if path in previous["files"]:
                    sbom.require(archive.read(path) == data, "Changed historical notice bytes: " + path)
    for record in packages.values():
        sbom.require(set(record["notices"]) <= members.keys(), "Missing referenced original notice")
    return members, packages, fonts
