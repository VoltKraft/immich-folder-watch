"""Build the ordinary Windows SPDX document and original notice bundle from native Actions archives."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbom_inputs_windows as inputs
from sbom_sources import ordinary, sbom
from sbom_ordinary import notices, source_notices
from source_index import ARM64, TARGET


def generate(build, archive_hash, baseline_hash, caches):
    rec = build["receipt"]
    revision, target = rec["revision"], rec["target"]
    inventory = build["inventory"]
    entries, extracts, edges, files, package_notices = ordinary.source_components(build, caches, build["addedPackages"])
    files.update(build["extraFiles"])
    inputs.sbom_sources.apply_changes(build["integratedSources"], entries, package_notices)
    covered = {n for row in package_notices.values() for n in row["notices"]}
    sbom.require(build["extraFiles"].keys() <= covered, "Unattributed original Windows notice")
    font_rows = list(sbom.fonts(revision, inventory))
    for font in font_rows:
        entries[font["SPDXID"]] = font
        rights = build["fonts"]["fonts"][font["name"]]
        notices.git_member(files, revision, rights["notice"], rights["noticeSha256"])
    sqlite, = (r for r in inventory["packages"] if r["name"] == "libsqlite3-sys")
    key = sqlite["name"] + " v" + sqlite["version"]
    sbom.require("static=sqlite3" in build["units"]["nativeBuildDirectives"][key], "Missing native SQLite build directive")
    amalgam = sbom.package("SPDXRef-SQLiteSource", "SQLite amalgamation", "SOURCE", "blessing", "blessing",
                           checksum=sqlite["native"]["sqlite3/sqlite3.c"])
    amalgam.update(packageFileName="sqlite3/sqlite3.c", sourceInfo="Windows native build script selected static=sqlite3.")
    entries[amalgam["SPDXID"]] = amalgam
    edges.add((ordinary.cargo_id(key), "CONTAINS", amalgam["SPDXID"]))
    programs, binary_ids = {}, []
    for name, packages in build["closures"].items():
        image = rec["images"][name]
        binary = sbom.package(sbom.ident("PE", name), name + ".exe", "APPLICATION", checksum=image["sha256"])
        bid = binary["SPDXID"]
        binary_ids.append(bid)
        iat = build["imports"][name]
        binary["sourceInfo"] = sbom.canonical(dict(cargo=rec["programs"][name], compilerReceiptSha256=build["nativeSha"],
                                                    actionsArchiveSha256=archive_hash, importReportSha256=image["importsSha256"]))
        entries[bid] = binary
        edges.add((bid, "GENERATED_FROM", ordinary.cargo_id(name + " v0.0.0")))
        for font in font_rows:
            edges.add((font["SPDXID"], "DATA_FILE_OF", bid))
        for dll in sorted({descriptor.lower() for descriptor in iat}):
            lib = sbom.package(sbom.ident("System", dll), dll, "LIBRARY")
            lib["comment"] = "Native PE import descriptor, confirmed by the compiler's dumpbin listing."
            entries[lib["SPDXID"]] = lib
            edges.add((lib["SPDXID"], "RUNTIME_DEPENDENCY_OF", bid))
        programs[name] = dict(sha256=image["sha256"], imports=iat, cargoClosure=packages,
                              direct=sorted(dst for src, dst in build["graph"]["edges"] if src == name + " v0.0.0"),
                              fonts=build["fonts"]["images"][name]["matches"])
    files["ordinary.spdx.json"] = ordinary.document(revision, target, "Windows", binary_ids, entries, extracts, edges,
        "The native compiler selected these Cargo source and build dependencies. Each application has a separately "
        "checked PE import table and five embedded fonts. Loaded DLL file identities and static object maps "
        "require additional evidence.")
    manifest = dict(revision=revision, target=target, actionsArchiveSha256=archive_hash, baselineArchiveSha256=baseline_hash,
                    nativeReceiptSha256=build["nativeSha"], compiler=rec["compiler"], programs=programs,
                    packages=package_notices, fonts=build["fonts"]["fonts"], sourceSelection=rec["selection"],
                    originalSelectionSource=rec["selectionSource"], originalSelectionReceiptSha256=rec["selectionReceiptSha256"],
                    projectArchiveSha256=rec["outputs"]["project-sources.zip"],
                    sourceInventorySha256=sbom.sha(sbom.canonical(inventory).encode()),
                    files={name: sbom.sha(data) for name, data in sorted(files.items())})
    files["manifest.json"] = ordinary.json_bytes(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--baseline", type=Path, help="Separate native x64 baseline Actions ZIP")
    parser.add_argument("--baseline-sha256", help="Actions digest of that baseline ZIP")
    parser.add_argument("--selection-original", required=True, type=Path,
                        help="Original seven-file selection and its authenticated receipt.json")
    parser.add_argument("--crate-cache", action="append", default=[], type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if bool(args.baseline) != bool(args.baseline_sha256):
        parser.error("supply both baseline arguments together")
    with ExitStack() as stack:
        archive = stack.enter_context(inputs.verified_archive(args.archive, args.archive_sha256))
        baseline = stack.enter_context(inputs.verified_archive(args.baseline, args.baseline_sha256)) if args.baseline else archive
        scratch = Path(stack.enter_context(TemporaryDirectory()))
        build = inputs.read(archive, baseline, scratch, args.selection_original)
        sbom.require(build["receipt"]["target"] == (TARGET if args.baseline else ARM64), "Unexpected Windows archive layout")
        members = generate(build, args.archive_sha256, args.baseline_sha256 or args.archive_sha256,
                           [*args.crate_cache, *source_notices.caches()])
    print(notices.write_archive(args.output, members), args.output)


if __name__ == "__main__":
    main()
