"""Bind Windows retained libraries and x64-only painter grants to their original compiler selection."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tomllib
from zipfile import ZipFile

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from source_index import ARCHIVES, TARGET
import sbom_ordinary as ordinary
from sbom_ordinary import sbom
from gui import windows_arm64, windows_painter_audit, windows_retained

require = sbom.require

# The checked CPU review describes these file-local credits by their original source and affected algorithm.
CPU_NOTICES = {
    "constify": ("hdrshot-egui-backend-LICENSE-MIT", "hdrshot-egui-backend-LICENSE-APACHE", "const-currying-MIT.txt"),
    "strength_reduce": ("strength_reduce-LICENSE-MIT", "strength_reduce-LICENSE-APACHE", "num-bigint-MIT.txt"),
    "hdrshot-egui-backend": ("hdrshot-egui-backend-LICENSE-MIT", "hdrshot-egui-backend-LICENSE-APACHE",
                              "hdrshot-upstream-README.md", "rust-core-MIT.txt", "egui-MIT.txt",
                              "imgui-software-renderer.txt", "hash-prospector-UNLICENSE.txt", "Fae-MIT.txt"),
}


def verify_rights(source, wrapped):
    """Compare every notice byte in the indexed original-source and redistribution ZIPs."""
    with ZipFile(source) as bundle, ZipFile(BytesIO(bundle.read("eframe-source.zip"))) as retained:
        expected = {"retained/" + n: retained.read(n) for n in retained.namelist() if n.startswith("notices/")}
        expected.update({n: bundle.read(n) for n in bundle.namelist() if n.startswith("notices/")})
    with ZipFile(wrapped) as notices:
        require(sorted(notices.namelist()) == sorted(expected)
                and all(notices.read(n) == data for n, data in expected.items()), "Windows source notice archive differs")
    return {"windows/" + key: value for key, value in expected.items()}


def confirm_source_notices(bundle, inventory, libraries, target):
    """Keep the archived upstream file-local grant ranges valid for the reconstructed libraries."""
    checked = {row["name"]: row for row in inventory["packages"] if row["name"] in (*libraries, "egui-wgpu")}
    with ZipFile(BytesIO(bundle.read("eframe-source.zip"))) as retained:
        for name in (windows_painter_audit.PATHS if target == TARGET else libraries):
            for path, pin in checked.get(name, {}).get("sourceAttributions", {}).items():
                if target == TARGET:
                    data = bundle.read("compiled/" + windows_painter_audit.PATHS[name] + "/" + path)
                else:
                    model = json.loads(retained.read("pins.json" if name == "eframe" else "winit-pins.json"))
                    require(path not in model["modified"], "ARM64 patch changes an attributed original: " + path)
                    crate = model["crate"]
                    with tarfile.open(fileobj=BytesIO(retained.read(crate + ".crate")), mode="r:gz") as upstream:
                        data = upstream.extractfile(crate + "/" + path).read()
                require(sbom.sha(data) == pin["sha256"], "Changed source with file-local rights: " + name + "/" + path)


def renderer_identity(policy, records, inventory):
    """Distinguish a historical original archive from the selected input to the WARP patches."""
    upstream = policy["eguiWgpuArchiveSha256"]
    selected = records["archives"]["egui-wgpu-0.37.0.crate"]
    renderer, = [row for row in inventory["packages"] if row["name"] == "egui-wgpu"]
    require(renderer["archiveSha256"] == upstream, "Different upstream x64 painter")
    if "eguiWgpuProjectedArchiveSha256" not in policy:
        require(selected == upstream and "sourceProjection" not in renderer, "Expected the original x64 painter")
        return {"upstreamArchiveSha256": upstream}
    require(selected == policy["eguiWgpuProjectedArchiveSha256"]
            and renderer.get("sourceProjection", {}).get("archiveSha256") == selected,
            "Different source projection for the x64 painter")
    return {"upstreamArchiveSha256": upstream, "sourceProjection": renderer["sourceProjection"]}


def additions(selection, target, revision, inventory):
    path = selection / ARCHIVES[target]
    files = verify_rights(path, selection / "additional-notices.zip")
    records = json.loads((selection / "integrated-sources.json").read_bytes())
    x64 = target == TARGET
    policy_path = "rust/audit/gui-windows-x64-painter.json" if x64 else windows_arm64.POLICY.as_posix()
    policy = json.loads(sbom.blob(revision, policy_path))
    with ZipFile(path) as bundle:
        libraries = windows_retained.library_receipt(bundle, policy)
        confirm_source_notices(bundle, inventory, libraries, target)
        if x64:
            require(windows_painter_audit.source_records(path, policy) == records, "Changed x64 painter source reconstruction")
            trees = records["compilerTrees"]
        else:
            with ZipFile(BytesIO(bundle.read("eframe-source.zip"))) as retained:
                require(records == dict(sourceArchiveSha256=sbom.sha(path.read_bytes()),
                                        resolutionSha256=sbom.sha(bundle.read("resolution.json")),
                                        compilerManifestSha256=sbom.sha(retained.read("retained/Cargo.toml")),
                                        compilerLockSha256=sbom.sha(retained.read("retained/Cargo.lock")))
                        and records["resolutionSha256"] == policy["resolutionSha256"], "Different ARM64 renderer selection")
            trees = {name: row["compilerTree"] for name, row in libraries.items()}
        changes, new, manifests = {}, {}, {}
        for name, row in libraries.items():
            changes[name] = dict(upstream=row, compiledTree=trees[name],
                                 notices=sorted(p for p in files if p.startswith("windows/retained/notices/" + name + "/")))
        changes["eframe"]["notices"].extend(sorted(p for p in files if p.startswith("windows/retained/notices/cargo-home/")))
        if not x64:
            return files, changes, new, manifests
        review = json.loads(sbom.blob(revision, "tools/rust-qa/windows-cpu-paint/upstream.json"))
        require(set(review["packages"]) == CPU_NOTICES.keys()
                and {n for names in CPU_NOTICES.values() for n in names} == review["notices"].keys(),
                "Unattributed x64-only painter source or notice")
        changes["egui-wgpu"] = dict(renderer_identity(policy, records, inventory),
                                    compiledTree=trees["egui-wgpu"],
                                    notices=sorted(n for n in files if n.startswith(("windows/notices/egui-wgpu/",
                                                                                  "windows/notices/first-party/"))))
        for name, relative in windows_painter_audit.PATHS.items():
            manifest = tomllib.loads(bundle.read("compiled/" + relative + "/Cargo.toml").decode())
            fields = manifest["package"]
            key = fields["name"] + " v" + fields["version"]
            manifests[key] = manifest
            if name not in review["packages"]:
                continue
            pin = review["packages"][name]
            require(fields["name"] == name and fields["version"] == pin["version"] and fields["license"] == "MIT OR Apache-2.0"
                    and records["archives"][name + "-" + pin["version"] + ".crate"] == pin["sha256"],
                    "Different compiled painter dependency")
            paths = ["windows/notices/cpu/" + n for n in CPU_NOTICES[name]]
            rights = {p: review["notices"][p.rsplit("/", 1)[1]] for p in paths}
            require(all(sbom.sha(files[p]) == r["sha256"] for p, r in rights.items()), "Different painter grant")
            entry = sbom.package(ordinary.cargo_id(key), name, "SOURCE", fields["license"], sbom.UNKNOWN)
            entry.update(versionInfo=pin["version"], sourceInfo=sbom.canonical(dict(original=pin, compiledTree=trees[name])),
                         licenseComments="Original top-level grants and file-local attributions: " + sbom.canonical(rights))
            new[key] = (entry, dict(upstream=pin, compiledTree=trees[name], notices=paths, originalRights=rights))
    return files, changes, new, manifests


def apply_changes(changes, entries, package_notices):
    for name, change in changes.items():
        key, = (k for k in package_notices if k.startswith(name + " v"))
        refs = package_notices[key]
        entry = entries[ordinary.cargo_id(key)]
        upstream = json.loads(entry["sourceInfo"])
        # These upstream grants remain relevant to the source from which the Windows libraries were reconstructed.
        # Their stock tree and checksum do not describe the actual compiled version.
        description = {"reviewedUpstream": upstream, "selectedWindowsSource": change}
        entry["sourceInfo"] = sbom.canonical(description)
        entry.pop("checksums", None)
        entry["downloadLocation"] = sbom.UNKNOWN
        entry["licenseConcluded"] = sbom.UNKNOWN
        refs["reviewedUpstreamTree"] = refs.pop("compilerTree")
        refs["compilerTree"] = change["compiledTree"]
        refs["selectedWindowsSource"] = change
        refs["notices"] = sorted(set(refs["notices"]) | set(change["notices"]))
