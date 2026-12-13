"""Verify an x64 candidate and emit a review-only diff for the private host helper.

Obtain --receipt-sha256 from the authenticated Actions archive. The bundle must
be adjacent to build.json. Supply the original portable .tar.gz and the reviewed
inventory.json with its adjacent target graph. No installation or Git writes.
"""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import build
from bundle_time import bundle_time


SOURCE = "rust/apps/immich-folder-watch/src/flatpak_upgrade/"
LINUX = SOURCE + "linux.rs"
WRITER = SOURCE + "writer_update.rs"
# Require manual review if the installer policy or the transition tests change.
BASE = {
    LINUX: "b67cd099d6f0fb587d3ac1f19bed1c0ddcd2b52b72af5c22458e02ae87437a31",
    WRITER: "671be5fd3bdf8368bb12e73510dbe79feeb2b21a21e52beb9928614d6465d6e1",
}
PREVIOUS = "170eb55a178f121aa570d42730b572cfc4bf9093"
METADATA = "743c2647f9d9a66c3af32f8fc83a1cb3c2f3a5a4a7b01200224f52c9faf53365"


def receipt_for(raw, pin, revision):
    if build.sha(raw) != pin:
        raise ValueError("The original build.json SHA-256 differs from its pin")
    receipt = json.loads(raw)
    if (not re.fullmatch("[0-9a-f]{40}", revision) or receipt["revision"] != revision
            or receipt["ref"] != build.REF or receipt["experimental"] is not False
            or not isinstance(receipt["commit"], str) or not re.fullmatch("[0-9a-f]{64}", receipt["commit"])
            or receipt["metadataSha256"] != METADATA):
        raise ValueError("Expected the selected revision and approved x64 Flatpak policy")
    if raw != (json.dumps(receipt, indent=2) + "\n").encode():
        raise ValueError("Expected the original builder JSON without duplicate fields")
    return receipt


def compiler_inputs(revision, archive, digest, notices):
    if notices.name != "inventory.json":
        raise ValueError("Supply the reviewed inventory.json with its target graph")
    files = build.portable(archive, digest, revision, notices)
    compiler = json.loads(files["compiler.json"])
    locks = {path: build.sha(build.git("show", f"{revision}:rust/{path}"))
             for path in ("Cargo.lock", "desktop/Cargo.lock")}
    with subprocess.Popen(["git", "archive", "--format=tar", revision], cwd=build.ROOT,
                          stdout=subprocess.PIPE) as archive_process:
        source = hashlib.file_digest(archive_process.stdout, "sha256").hexdigest()
    if (archive_process.returncode or compiler["gitArchiveSha256"] != source
            or compiler["locks"] != locks or set(compiler["executables"]) != set(build.PROGRAMS)):
        raise ValueError("Compiler receipt differs from the original sources or programs")
    return files


def check_tree(listing, assets):
    entries = {"/metadata": "-00644"}
    for path in assets:
        entries["/files/" + path] = "-00755" if path.startswith("bin/") else "-00644"
        if path.startswith(("share/applications/", "share/icons/")):
            entries["/export/" + path] = "-00644"
    for name in list(entries):
        entries.update({str(parent): "d00755" for parent in Path(name).parents})
    for row in listing.splitlines():
        mode, uid, gid, _, name = row.split(maxsplit=4)
        if uid != "0" or gid != "0" or entries.pop(name, None) != mode:
            raise ValueError(f"Unexpected OSTree member, mode or owner at {name}")
    if entries:
        raise ValueError("The imported OSTree is incomplete")


def reimport(bundle, receipt, files, work):
    revision = receipt["revision"]
    # Hash and import the same private snapshot, even if the original path changes.
    snapshot = work / "original.flatpak"
    data = bundle.read_bytes()
    if (type(receipt["bundleBytes"]) is not int or len(data) != receipt["bundleBytes"]
            or build.sha(data) != receipt["bundleSha256"]):
        raise ValueError("Bundle bytes differ from the authenticated receipt")
    snapshot.write_bytes(data)
    commit, timestamp = bundle_time(snapshot, build.REF, expected_commit=receipt["commit"])
    if timestamp != int(build.git("show", "-s", "--format=%ct", revision)):
        raise ValueError("Bundle timestamp differs from the selected revision")
    assets = build.stage(work / "expected", revision, files, "x86_64")
    if receipt["files"] != {path: build.sha(data) for path, data in assets.items()}:
        raise ValueError("The file inventory differs from the original archive and sources")
    repo = work / "imported"
    ostree = ["ostree", f"--repo={repo}"]
    subprocess.run([*ostree, "init", "--mode=archive"], check=True)
    subprocess.run(["flatpak", "build-import-bundle", "--no-update-summary", repo, snapshot], check=True)
    if subprocess.check_output([*ostree, "rev-parse", build.REF], text=True).strip() != commit:
        raise ValueError("Imported OSTree commit differs from the original")
    check_tree(subprocess.check_output([*ostree, "ls", "-R", commit], text=True), assets)
    metadata, digest = build.verify(repo, commit, assets, "x86_64")
    if metadata != receipt["metadata"] or digest != METADATA:
        raise ValueError("The imported permissions differ from the approved metadata")


def proposal(receipt, pin):
    originals = {}
    for path, digest in BASE.items():
        raw = build.git("show", f"{receipt['revision']}:{path}")
        if build.sha(raw) != digest:
            raise ValueError("Review changed host helper sources before adding a new pin")
        originals[path] = raw.decode()
    if any(receipt["commit"] in source for source in originals.values()):
        raise ValueError("This commit is already known to the helper")
    name = "QA_" + receipt["revision"][:8].upper() + "_PROFILE_PACKAGE"
    package = f"""// Private x64 trial for {receipt['revision']}.
// build.json SHA-256 {pin}
const {name}: Package = Package {{
    commit: "{receipt['commit']}",
    bytes: {receipt['bundleBytes']:_},
    sha256: "{receipt['bundleSha256']}",
    images: &[
        (
            "immich-folder-watch",
            "{receipt['files']['bin/immich-folder-watch']}",
        ),
        (
            "immich-folder-watch-worker",
            "{receipt['files']['bin/immich-folder-watch-worker']}",
        ),
    ],
}};
"""
    test = f"""    #[test]
    fn signed_trial_selects_only_the_authenticated_initial_commit() {{
        let expected = {name};
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') {{ "1" }} else {{ "0" }});
        assert!(initial_profile_package(&changed).is_err());
    }}

"""
    linux = originals[LINUX].replace("const SIGNED_INITIAL_UPDATES", package + "const SIGNED_INITIAL_UPDATES")
    end = "    CURRENT_PROFILE_PACKAGE,\n"
    linux = linux.replace(end, end + f"    {name},\n")
    linux = linux.replace("    #[test]", test + "    #[test]", 1)
    writer = originals[WRITER].replace("use super::super::{", f"use super::super::{name};\nuse super::super::{{")
    writer = writer.replace(end, end + f"    {name},\n")
    transition = "        verify_installed_update(PORTAL_PATH_PROFILE_PACKAGE, CURRENT_PROFILE_PACKAGE);\n"
    updated = f"        verify_installed_update(CURRENT_PROFILE_PACKAGE, {name});\n"
    writer = writer.replace(transition, transition + updated)
    return "".join(line for path, text in [(LINUX, linux), (WRITER, writer)]
                   for line in difflib.unified_diff(originals[path].splitlines(True), text.splitlines(True),
                                                    "a/" + path, "b/" + path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="Full 40-character candidate commit")
    parser.add_argument("--receipt-sha256", required=True)
    for name in ("bundle", "archive", "notices", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    raw = args.bundle.with_name("build.json").read_bytes()
    receipt = receipt_for(raw, args.receipt_sha256, args.revision)
    build.git("merge-base", "--is-ancestor", PREVIOUS, args.revision)
    builder = build.git("show", args.revision + ":tools/rust-qa/prototype/flatpak/build.py")
    if builder != Path(build.__file__).read_bytes() or build.sha(builder) != receipt["builderSha256"]:
        raise ValueError("The selected Flatpak builder differs from the authenticated receipt")
    files = compiler_inputs(args.revision, args.archive, receipt["portableSha256"], args.notices)
    with tempfile.TemporaryDirectory() as work:
        os.environ.update(HOME=work, TMPDIR=work, XDG_RUNTIME_DIR=work, XDG_CACHE_HOME=work + "/cache",
                          XDG_CONFIG_HOME=work + "/config", XDG_DATA_HOME=work + "/data",
                          FLATPAK_USER_DIR=work + "/flatpak")
        reimport(args.bundle, receipt, files, Path(work))
    diff = proposal(receipt, args.receipt_sha256)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(diff)
    print(f"{args.output} SHA-256 {build.sha(diff.encode())}")


if __name__ == "__main__":
    main()
