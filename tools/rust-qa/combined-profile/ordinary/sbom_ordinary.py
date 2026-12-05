"""Create the Linux ordinary-build SPDX document and original notices from an authenticated Actions ZIP."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbom_inputs
import notices
import sbom
import source_notices

require = sbom.require


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def first_party(project, revision):
    rows = {}
    workspace = tomllib.loads(project["rust/Cargo.toml"].decode())["workspace"]["package"]
    for path, data in project.items():
        if not path.endswith("/Cargo.toml"):
            continue
        package = tomllib.loads(data.decode()).get("package")
        if package is None:
            continue
        name = package["name"]
        def field(key):
            value = package.get(key)
            return workspace[key] if value == {"workspace": True} else value
        version, license_id = field("version"), field("license")
        require(license_id == "AGPL-3.0-only" or license_id is None and path == "tools/rust-qa/gui/Cargo.toml",
                "Unexpected first-party license for " + path)
        key = name + " v" + version
        require(key not in rows, "Duplicate first-party manifest")
        entry = sbom.package(sbom.ident("Cargo", key), name, "SOURCE", license_id or sbom.UNKNOWN, "AGPL-3.0-only")
        entry.update(versionInfo=version, sourceInfo=f"{revision}, archived {path}, SHA-256 {sbom.sha(data)}",
                     licenseComments="First-party project sources carry the repository LICENSE.")
        rows[key] = entry
    return rows


def cargo_id(key):
    return sbom.ident("Cargo", key)


def source_components(build, caches, additional=None):
    """Emit rights for every compiled package, preserving native compiler roles and original notices."""
    additional = {} if additional is None else additional
    receipt, inventory = build["receipt"], build["inventory"]
    revision, target = receipt["revision"], receipt["target"]
    checked = {r["name"] + " v" + r["version"]: r for r in inventory["packages"]}
    local = first_party(build["project"], revision)
    groups = defaultdict(list)
    for unit in build["units"]["units"]:
        groups[unit["package"]].append({k: v for k, v in unit.items() if k != "package"})
    require(groups.keys() == build["graph"]["features"].keys() and groups.keys() - checked.keys() == local.keys() | additional.keys()
            and not (additional.keys() & checked.keys() or additional.keys() & local.keys()),
            "Unreviewed or missing first-party or dependency sources")
    reuse = source_notices.protocol_license_texts(inventory, groups)
    entries, extracts, edges = {}, {}, set()
    files = {"repository/LICENSE": build["project"]["LICENSE"]}
    package_notices = {}
    directives = build["units"]["nativeBuildDirectives"]
    for key, compiled in sorted(groups.items()):
        if key in additional:
            entry, refs = additional[key]
        elif key in local:
            entry = local[key]
            refs = {"notices": ["repository/LICENSE"], "source": entry["sourceInfo"], "reviewedTopLevelLicense": "AGPL-3.0-only"}
        else:
            row = checked[key]
            entry = sbom.external_package(key, row, extracts)
            refs = notices.external_notices(row, inventory, revision, caches, files, reuse, target)
            for path, protocol in row.get("protocols", {}).items():
                xml = sbom.protocol_package(key, path, protocol, row, extracts, reuse)
                entries[xml["SPDXID"]] = xml
                edges.add((cargo_id(key), "CONTAINS", xml["SPDXID"]))
            if row["name"] == "granit-parser" and entry["licenseConcluded"] == sbom.UNKNOWN:
                lic = sbom.extract(extracts, "GranitParserNotice", sbom.GRANIT_NOTICE)
                part = sbom.package(sbom.ident("Notice", key + "/LICENSE"), "granit-parser inherited LICENSE", "SOURCE",
                                    lic, lic, checksum=row["notices"]["LICENSE"])
                entries[part["SPDXID"]] = part
                edges.add((cargo_id(key), "CONTAINS", part["SPDXID"]))
        entry["comment"] = sbom.canonical(dict(compiledUnits=compiled, nativeLinkDirectives=directives.get(key, [])))
        entries[entry["SPDXID"]] = entry
        package_notices[key] = refs

    for source, role, dep in build["roles"]:
        if role == "DEPENDS_ON" and all(unit["compiledFor"] == ["host"] for unit in groups[dep]):
            source, role, dep = dep, "BUILD_DEPENDENCY_OF", source
        edges.add((cargo_id(source), role, cargo_id(dep)))

    return entries, extracts, edges, files, package_notices


def document(revision, target, platform, binary_ids, entries, extracts, edges, comment):
    epoch = int(sbom.git("show", "-s", "--format=%ct", revision))
    doc = dict(spdxVersion="SPDX-2.3", dataLicense="CC0-1.0", SPDXID=sbom.DOCUMENT, name="Ordinary " + platform + " " + target,
               documentDescribes=sorted(binary_ids), creationInfo=dict(created=datetime.fromtimestamp(
                   epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), creators=["Tool: ifw-ordinary-" + platform.lower() + "-sbom"]),
               comment=comment,
               packages=sorted(entries.values(), key=lambda p: p["SPDXID"]),
               relationships=[dict(spdxElementId=a, relationshipType=r, relatedSpdxElement=b) for a, r, b in sorted(edges)],
               hasExtractedLicensingInfos=sorted(extracts.values(), key=lambda p: p["licenseId"]))
    doc["documentNamespace"] = "https://github.com/VoltKraft/immich-folder-watch/spdx/" + sbom.sha(sbom.canonical(doc).encode())
    sbom.validate_references(doc)
    return json_bytes(doc)


def generate(build, archive_hash, caches):
    receipt, inventory = build["receipt"], build["inventory"]
    revision, target = receipt["revision"], receipt["target"]
    checked = {r["name"] + " v" + r["version"]: r for r in inventory["packages"]}
    groups, directives = build["graph"]["features"], build["units"]["nativeBuildDirectives"]
    entries, extracts, edges, files, package_notices = source_components(build, caches)
    sqlite, = (key for key in groups if key.startswith("libsqlite3-sys v"))
    ring, = (key for key in groups if key.startswith("ring v"))
    pin = json.loads(sbom.blob(revision, "tools/rust-qa/storage/inputs.json"))["sqlite"]
    require(pin["source_id"] == build["smoke"]["sqliteSourceId"] and "static=sqlite3" in directives[sqlite],
            "Different SQLite amalgamation or native identity")
    amalgam = sbom.package("SPDXRef-SQLiteSource", "SQLite amalgamation", "SOURCE", "blessing", "blessing",
                           checksum=checked[sqlite]["native"]["sqlite3/sqlite3.c"])
    amalgam.update(versionInfo=pin["version"], packageFileName="sqlite3/sqlite3.c", sourceInfo=pin["source_id"])
    entries[amalgam["SPDXID"]] = amalgam
    edges.add((cargo_id(sqlite), "CONTAINS", amalgam["SPDXID"]))
    font_rows = list(sbom.fonts(revision, inventory))
    for font in font_rows:
        entries[font["SPDXID"]] = font
        info = build["fonts"]["fonts"][font["name"]]
        notices.git_member(files, revision, info["notice"], info["noticeSha256"])

    programs, binary_ids = {}, []
    for name, keys in build["closures"].items():
        binary = sbom.package(sbom.ident("ELF", name), name, "APPLICATION", checksum=receipt["images"][name]["sha256"])
        bid = binary["SPDXID"]
        binary_ids.append(bid)
        native = build["imports"][name]
        symbols = native["definedFunctions"]
        require((symbols["sqlite3_sourceid"] > 0) == (sqlite in keys) and (symbols["ring_core"] > 0) == (ring in keys),
                "ELF native function evidence differs from the selected Cargo source")
        if sqlite in keys:
            edges.add((bid, "GENERATED_FROM", amalgam["SPDXID"]))
        if ring in keys:
            edges.add((bid, "STATIC_LINK", cargo_id(ring)))
        binary["sourceInfo"] = sbom.canonical(dict(cargo=receipt["programs"][name], nativeReceiptSha256=build["nativeSha"],
                                                    elfDynamic=native, archiveSha256=archive_hash))
        entries[bid] = binary
        edges.add((bid, "GENERATED_FROM", cargo_id(name + " v0.0.0")))
        for font in font_rows:
            edges.add((font["SPDXID"], "DATA_FILE_OF", bid))
        for soname in set(native["needed"]) | {native["interpreter"].rsplit("/", 1)[1]}:
            lib = sbom.package(sbom.ident("System", soname), soname, "LIBRARY")
            lib["comment"] = "ELF DT_NEEDED entry or required program interpreter on the native system."
            entries[lib["SPDXID"]] = lib
            edges.add((lib["SPDXID"], "RUNTIME_DEPENDENCY_OF", bid))
        programs[name] = dict(sha256=receipt["images"][name]["sha256"], direct=sorted(b for a, b in build["graph"]["edges"]
                             if a == name + " v0.0.0"), cargoClosure=keys, dynamic=native,
                             fonts=build["fonts"]["images"][name]["matches"])
    files["ordinary.spdx.json"] = document(revision, target, "Linux", binary_ids, entries, extracts, edges,
                                          "Cargo edges describe the joint normal/build resolution. Host-only units, ELF shared-library "
                                          "names and verified embedded fonts are identified separately.")
    manifest = dict(revision=revision, target=target, actionsArchiveSha256=archive_hash, nativeReceiptSha256=build["nativeSha"],
                    sourceInventorySha256=sbom.sha(sbom.canonical(inventory).encode()), projectArchiveSha256=receipt["projectArchiveSha256"],
                    lockSha256=receipt["lockSha256"], compiler=receipt["compiler"], programs=programs,
                    packages=package_notices, fonts=build["fonts"]["fonts"],
                    files={name: sbom.sha(data) for name, data in sorted(files.items())})
    files["manifest.json"] = json_bytes(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--crate-cache", type=Path, action="append", default=[], help="Additional offline .crate directory")
    parser.add_argument("--output", type=Path, required=True, help="Deterministic SPDX and notices ZIP")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        build = sbom_inputs.read(args.archive, args.archive_sha256, Path(tmp))
        members = generate(build, args.archive_sha256, [*args.crate_cache, *source_notices.caches()])
    print(notices.write_archive(args.output, members), args.output)


if __name__ == "__main__":
    main()
