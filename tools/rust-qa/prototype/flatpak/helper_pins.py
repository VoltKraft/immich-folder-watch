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
APPROVED_170EB55A = "2bcc140a82f05ff8e27807ee8ff88aa5bc4fcda1"
APPROVED_448D53B9 = "f83ff77e2eedbe74f585b3bf1f449965229e25b8"
APPROVED_08551812 = "ab0b7922541392112bdf6bc7dd024ffb4628747e"
APPROVED_0BBAF0D7 = "856a79d0bf20ad45da4de8b3bf53cbe995ef7385"
APPROVED_EDBE2024 = "0ac69a2ba93eae9cab52349b0b248a750305c03b"
APPROVED_F69DED14 = "c5ba6439b662820b053f5b9c0b97281f6dd97418"
APPROVED_E2845A6C = "43062a49d10038cb360d56bee644d7e28dba06a9"
APPROVED_6860E960 = "502e6057fc67d4fb94c0b2039b33dd76f6da858b"
APPROVED_35097AB0 = "8158e5d4d9b142f9bf76ee7723c9eef11c83a29d"
APPROVED_C77A5A00 = "1edbda7a5e71f18bcdd4b41d57d6497d62da3fcd"
APPROVED_AF03720D = "2d10de2477a6bde6d50d0aebfc8705c22faa2e84"
APPROVED_07E3A7EF = "7f3802cdbb1c4a9dcb7cfe669ce0487244bfdf8f"
APPROVED_56A25007 = "6d4fa6c793c7b2a04091f57c083e3cdcdfdd566f"
APPROVED_6DB1B8EC = "1953cc6d479ad379afc9edfb6e8cfc1b524bdbe4"
APPROVED_BCB582C1 = "e8ea017a551fbbe7f4d8ee45498896386e702c0a"
APPROVED_D0E8D92E = "42237aaec9fcace955b874fb226da7270d185e15"
APPROVED_BC7B7918 = "dacaa2b70a7d9989a57991e812a9d0d70fcab874"
APPROVED_586C6C36 = "c8a646ed85d02cf6a79cf346df6e3f2abfc49492"
APPROVED_EB9E9ADB = "92888b2103875106f40833ce9d6ebc02189f29b7"
APPROVED_3C272064 = "9c153c3fb43486d55ee76be8af8717a7ce887dd0"
APPROVED_9BD98EB0 = "0be2975ee70f6836f329b19ec0a77a1e80ea2ddd"
APPROVED_EBFBE9F5 = "24b4ec46f64481ea25ec9d753b10c2dfec243f00"
APPROVED_83B43F00 = "3458c5ebcc7950a4f516eef33211612091b4bca0"
APPROVED_F6CA516C = "1112ae212d68ee542dd05b602e97b551b8d152ca"
APPROVED_58D54666 = "e307996e0857dcdcc9813ab129971c46346c670e"
AFTER_E2845A6C = {
    LINUX: "edd48110acaf48321a3410dded106f16a087a84be84f3a423f8c3f82f67dfee1",
    WRITER: "0ce714f2be67870cedaf865b92923504e15ec5338d1a68f78823b35e155f214f",
}
AFTER_6860E960 = {
    LINUX: "cd04e000bc2790eb33a59f5c8dbb8a0d5abaa9d21990a9ab8fb3d3191319b844",
    WRITER: "e694162dafdf282606d703cc8fa654339c174a8e656091e95426b15fac11c247",
}
AFTER_35097AB0 = {
    LINUX: "d11e14fb9be1992b927d3c740a03d749640dcfde0ba81e9321c70030afd33c1e",
    WRITER: "cb25b3609e4e579464e06ec07bd35be92904b662ee7752c3904e14b6e7738eb6",
}
AFTER_C77A5A00 = {
    LINUX: "89ada3774eb6991641f44d7c48faa66095ae15d185827f7209744c7c5c2e2244",
    WRITER: "32b0d696c107114e38f655a37cf33e44f169e81c468aee10467507968563a712",
}
AFTER_AF03720D = {
    LINUX: "2e7517024bca5afc1249b45ae687f042894b66a8e95f1373609a0a6ae9d28253",
    WRITER: "a3b28f6e5a1f746e3ff43401927cbfda196558ab8336668da644b102e047bcf2",
}
AFTER_07E3A7EF = {
    LINUX: "2a712ac0e6993190709be4d64a475a323580e82ab6f5ed3d5f12a771fd07ee1a",
    WRITER: "ace7474a5927bacfe52e7f2655b95dce9cdf175f1a60bc7e7b5965e6196ae1f6",
}
AFTER_56A25007 = {
    LINUX: "c08150d1bebfa6e9df19c2f235597975ee3a42fa63e7467efae3e4bd6dcb45e8",
    WRITER: "44e6032be598bc1626ab30de7aad1cf136fedd75bb81a3b443298f1a5f5cfc78",
}
AFTER_6DB1B8EC = {
    LINUX: "b7e64a36f20def71ba72fc30bb0b06e88e00a8afa7b52481374ec8b4778cd4a1",
    WRITER: "fa208059997821cb3650229949b17d1490862cbf6ced46199afd0891dbf28179",
}
AFTER_BCB582C1 = {
    LINUX: "803552c184b77f882e0881870a4168b37d7e747c7afa1f67c37cbc9b87cf448c",
    WRITER: "8a420da2a24fbc90e67e1fbfb6e2ec0173218b584d06e7ad0d14fe5e6dc87b5f",
}
AFTER_D0E8D92E = {
    LINUX: "34afec0a604fe4c57238d784d3fd4dd348c012fd049f18518d5b1a93e700924a",
    WRITER: "2e07da25b18ac3ac188100e7db6bbe27eed4f3894b4fbee813d5f8cd362048be",
}
AFTER_BC7B7918 = {
    LINUX: "5fdc8d099ba52fced9b780049e9b3c66b90ad530b69bc61eb50b2c39f7e0306c",
    WRITER: "4fd1e6aefe8daae462c91e2f63325ee0308faebd206d90dadc02c22ab731bb79",
}
AFTER_586C6C36 = {
    LINUX: "0f3d54ac245f95984c7b449a6888ba35b559ab73eb72e5c65d4b9deb7faa77a0",
    WRITER: "924d20606eb8887256de1e019565de393bcad6cbc04c16a19e39b4e0f2c0b26b",
}
AFTER_EB9E9ADB = {
    LINUX: "0a14eb912b80b586fafc1d1b56db566b198c12add3ec0ce3ddfa567b2620f920",
    WRITER: "1a5a706e49732312113140a17825cc7f711c7c9243b71e0ec79723befba70219",
}
AFTER_3C272064 = {
    LINUX: "c27b987bcccedcd6b31d28a889d3e196a025042a76d321e7593f35f66c2909ba",
    WRITER: "8b8438da753a00f6a8428b97106575de3662152af645852e525304dce7c5f771",
}
AFTER_9BD98EB0 = {
    LINUX: "78a7766eab1cc590c59234e0a39e84489ce7ac391a16628fa600a3c846790eab",
    WRITER: "3e3a23873b21a4421f9570ba900158c1477227f124ce8cb1057345753ad114ca",
}
AFTER_EBFBE9F5 = {
    LINUX: "cd1d40a8a19331d0f0d99ef92086e04826cb024b66771eddd53bcce561efcb3b",
    WRITER: "62a79e50b28eac934d336a88d0f5015d61327a82d19ac0564c02368a4c51d6ac",
}
AFTER_83B43F00 = {
    LINUX: "3cf7eb1020cd2f3beca8a61404ec6c8ef7daa15f26788ed50c5a21ebb205cf49",
    WRITER: "8213a6d4321456017b31d8a28a959a4ba0e6ffc680dcc23a70fbb693db24db73",
}
AFTER_F6CA516C = {
    LINUX: "a5cf17dee5a08058518fd40e80527874ae4e9140e129041018e98f547657227f",
    WRITER: "a95afa46697242821f7d9f9ede7c1d1cc8d1b33f162b5236f757d455519c820a",
}
AFTER_58D54666 = {
    LINUX: "30a3e63f7bffb677f2901e52c9780a32d84a7e6c36945367127cf47cab866c87",
    WRITER: "88e477275a7c1cdcad15ce421f194252fb20e440252e584bf2166a37d2c098c9",
}
APPROVED_2D37D918 = "6c1e01bfce9db224174fb175abc57b8fb4ff7b09"
AFTER_2D37D918 = {
    LINUX: "2748385eac3cf63eee26fced7a2db70f81f51e27ac0a4b36484071530ccbae14",
    WRITER: "0a5c85a4a6d140338e58ee38135e227b447153c27d832d32aab7463c432fe560",
}
APPROVED_37A79E77 = "4e023c355e63315716f9e91ad68691236a19969b"
AFTER_37A79E77 = {
    LINUX: "c0a39131502f8c39abf54ce0752aab12d53b8ebef898f27b6f808178c8e26f15",
    WRITER: "c4ee9b22c8a43cdac73d00aff1ed473a48278f1a97febc3357e3a129f74450ca",
}
APPROVED_BB98CF11 = "7f742c47c2b47deb5d870944339303e01109d17c"
AFTER_BB98CF11 = {
    LINUX: "5206ee5e01038f6c146eb1dc461196165fdc1070ea3579291529d60532987e7e",
    WRITER: "8c319cdcb54a7ec3e0ab1caf52bd11eb3f1b971a539c1fdc59df06a226b4a2dc",
}
APPROVED_00EF48F4 = "33d4d657ba2df1e896566588093d76760c0ca8b4"
AFTER_00EF48F4 = {
    LINUX: "1882c55187f6d3704690e8af339a2e60a4d69b980b4a72891206246d2960e52f",
    WRITER: "8c18f0308a3cb1c79bb7401efd2ed63a53cd86bc15ac0868c0a8aef3361a3009",
}
APPROVED_567C8472 = "adb0f742cb15df160de35bcc65624c79dabf2a4f"
AFTER_567C8472 = {
    LINUX: "d7e0020550cce9806a9d5e2f10dd29f01980a5ff1221259b2c852da880cb2f8f",
    WRITER: "d9a8f0df7f32cc81fd46f4397cc30ea2383aa629ebeb6948a41e6aa620caf220",
}
AFTER_F69DED14 = {
    LINUX: "ea9591bd3dd598b5b87a904944b8e0d57d5d5df6f9464ddb6e3251e3162324dd",
    WRITER: "2532a7ea36a64791fad178d7334230859b92b4e141841aed42a0f58fa38fe186",
}
AFTER_EDBE2024 = {
    LINUX: "3c0df15aa6f763354d845199c3817d175edc1bee572bba43c6935639ad465c83",
    WRITER: "d676aafa4ef1440659d7db19f22f8124156cb0f006062af13922e9a0cb737a71",
}
AFTER_0BBAF0D7 = {
    LINUX: "9eae4d2a35156efd0ec72571eb2b2451ac44b3681b283f796f616f56ce8acac5",
    WRITER: "0d8db2465dadaeefb3027524c1531ed0a1b53475b6a1c94d80a5920270de4e3c",
}
AFTER_448D53B9 = {
    LINUX: "bdb39bb627773e451d06c122923d1e9c2e46f56ed0b2b94b0f84185e70670d51",
    WRITER: "ff8475ce800d8c226b77dce4216b217853f3fc72fe6080f8da588fb9bc92410d",
}
AFTER_08551812 = {
    LINUX: "99b1932a718c20607523b4d9c5e434e525f76514276f05975754fa4176c7e39c",
    WRITER: "fe4b9775bd4391a1080810b6c2a00399022ddbd42b7f5001398d7dfbf6b29d48",
}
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


def reviewed_policy(revision):
    """Select the last approved writer by Git history, then authenticate both files as a pair."""
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected the complete candidate commit")
    try:
        build.git("merge-base", "--is-ancestor", revision, "refs/heads/rewrite/rust")
        build.git("merge-base", "--is-ancestor", APPROVED_170EB55A, revision)
        for baseline, expected, previous in (
                (APPROVED_E2845A6C, AFTER_E2845A6C, "QA_E2845A6C_PROFILE_PACKAGE"),
                (APPROVED_6860E960, AFTER_6860E960, "QA_6860E960_PROFILE_PACKAGE"),
                (APPROVED_35097AB0, AFTER_35097AB0, "QA_35097AB0_PROFILE_PACKAGE"),
                (APPROVED_C77A5A00, AFTER_C77A5A00, "QA_C77A5A00_PROFILE_PACKAGE"),
                (APPROVED_AF03720D, AFTER_AF03720D, "QA_AF03720D_PROFILE_PACKAGE"),
                (APPROVED_07E3A7EF, AFTER_07E3A7EF, "QA_07E3A7EF_PROFILE_PACKAGE"),
                (APPROVED_56A25007, AFTER_56A25007, "QA_56A25007_PROFILE_PACKAGE"),
                (APPROVED_6DB1B8EC, AFTER_6DB1B8EC, "QA_6DB1B8EC_PROFILE_PACKAGE"),
                (APPROVED_BCB582C1, AFTER_BCB582C1, "QA_BCB582C1_PROFILE_PACKAGE"),
                (APPROVED_D0E8D92E, AFTER_D0E8D92E, "QA_D0E8D92E_PROFILE_PACKAGE"),
                (APPROVED_BC7B7918, AFTER_BC7B7918, "QA_BC7B7918_PROFILE_PACKAGE"),
                (APPROVED_586C6C36, AFTER_586C6C36, "QA_586C6C36_PROFILE_PACKAGE"),
                (APPROVED_EB9E9ADB, AFTER_EB9E9ADB, "QA_EB9E9ADB_PROFILE_PACKAGE"),
                (APPROVED_3C272064, AFTER_3C272064, "QA_3C272064_PROFILE_PACKAGE"),
                (APPROVED_9BD98EB0, AFTER_9BD98EB0, "QA_9BD98EB0_PROFILE_PACKAGE"),
                (APPROVED_EBFBE9F5, AFTER_EBFBE9F5, "QA_EBFBE9F5_PROFILE_PACKAGE"),
                (APPROVED_83B43F00, AFTER_83B43F00, "QA_83B43F00_PROFILE_PACKAGE"),
                (APPROVED_F6CA516C, AFTER_F6CA516C, "QA_F6CA516C_PROFILE_PACKAGE"),
                (APPROVED_58D54666, AFTER_58D54666, "QA_58D54666_PROFILE_PACKAGE"),
                (APPROVED_2D37D918, AFTER_2D37D918, "QA_2D37D918_PROFILE_PACKAGE"),
                (APPROVED_37A79E77, AFTER_37A79E77, "QA_37A79E77_PROFILE_PACKAGE"),
                (APPROVED_BB98CF11, AFTER_BB98CF11, "QA_BB98CF11_PROFILE_PACKAGE"),
                (APPROVED_00EF48F4, AFTER_00EF48F4, "QA_00EF48F4_PROFILE_PACKAGE"),
                (APPROVED_567C8472, AFTER_567C8472, "QA_567C8472_PROFILE_PACKAGE"),
                (APPROVED_F69DED14, AFTER_F69DED14, "QA_F69DED14_PROFILE_PACKAGE"),
                (APPROVED_EDBE2024, AFTER_EDBE2024, "QA_EDBE2024_PROFILE_PACKAGE"),
                (APPROVED_0BBAF0D7, AFTER_0BBAF0D7, "QA_0BBAF0D7_PROFILE_PACKAGE"),
                (APPROVED_08551812, AFTER_08551812, "QA_08551812_PROFILE_PACKAGE"),
                (APPROVED_448D53B9, AFTER_448D53B9, "QA_448D53B9_PROFILE_PACKAGE"),
                (APPROVED_170EB55A, BASE, "CURRENT_PROFILE_PACKAGE")):
            common = build.git("merge-base", revision, baseline).decode().strip()
            if common == baseline:
                break
            if common != revision:
                raise ValueError("Review divergent host helper history before adding a new pin")
        else:
            raise ValueError("No matching host helper baseline")
    except subprocess.CalledProcessError as error:
        raise ValueError("Missing or unrelated candidate history on rewrite/rust") from error
    if build.git("ls-tree", revision, "--", SOURCE) != build.git("ls-tree", baseline, "--", SOURCE):
        raise ValueError("Review changed host helper sources before adding a new pin")
    originals = {}
    for path, digest in expected.items():
        raw = build.git("show", f"{revision}:{path}")
        if build.sha(raw) != digest:
            raise ValueError("Review changed host helper sources before adding a new pin")
        originals[path] = raw.decode()
    return originals, previous


def extend(originals, previous, receipt, pin):
    if any(receipt["commit"] in source for source in originals.values()):
        raise ValueError("This commit is already known to the helper")
    short = receipt["revision"][:8]
    name = "QA_" + short.upper() + "_PROFILE_PACKAGE"
    if name in originals[LINUX]:
        raise ValueError("The candidate identifier collides with an existing package")
    # Keep historical proposals byte-identical, including the original test name.
    initial = "signed_trial" if previous == "CURRENT_PROFILE_PACKAGE" else f"signed_trial_{short}"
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
    fn {initial}_selects_only_the_authenticated_initial_commit() {{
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
    end = f"    {previous},\n];"
    extended = f"    {previous},\n    {name},\n];"
    linux = linux.replace(end, extended)
    linux = linux.replace("    #[test]", test + "    #[test]", 1)
    writer = originals[WRITER].replace(end, extended)
    anchor = "use super::super::{"
    # rustfmt orders numeric runs in these standalone imports by value.
    # The package array above always retains its chronological upgrade order.
    def import_order(label):
        return [(0, int(part)) if part.isdigit() else (1, part)
                for part in re.findall(r"[0-9]+|[^0-9]+", label.removeprefix("QA_"))]

    for existing in re.findall(r"^use super::super::(QA_[0-9A-F]{8}_PROFILE_PACKAGE);$", writer, re.M):
        if import_order(name) < import_order(existing):
            anchor = f"use super::super::{existing};"
            break
    writer = writer.replace(anchor, f"use super::super::{name};\n" + anchor, 1)
    updated = f"        verify_installed_update({previous}, {name});\n"
    if previous == "CURRENT_PROFILE_PACKAGE":
        transition = "        verify_installed_update(PORTAL_PATH_PROFILE_PACKAGE, CURRENT_PROFILE_PACKAGE);\n"
        writer = writer.replace(transition, transition + updated)
    else:
        origin = previous.split("_")[1].lower()
        transition = f"    #[test]\n    fn installed_update_from_{origin}_to_{short}() {{\n" + updated + "    }\n\n"
        writer = writer.replace("    #[test]", transition + "    #[test]", 1)
    return {LINUX: linux, WRITER: writer}, name


def proposal(receipt, pin):
    originals, previous = reviewed_policy(receipt["revision"])
    sources = originals
    if receipt["revision"] == "586c6c36fd6116e6927dae12b23f188ab5b7ae96":
        # Both packages shipped with the same helper sources. Reproduce the
        # reviewed intermediate pin before generating the second transition.
        predecessor = dict(
            revision="89770be31685d810e66b12843d9d9a5d41d1a5ae",
            commit="ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3",
            bundleSha256="2c886bd28ca85282fb9f80dcc15b01e19dddbb161929473e38f46fe33beb18e0",
            bundleBytes=21_848_760, files={
                "bin/immich-folder-watch": "25fd345059f28b7278b1fe3990042ebb0e5422e638b74b03bb398015f96e8ce1",
                "bin/immich-folder-watch-worker": "07edb94ba922629d78ccf6ae1e1fc367da1f2444e1d40406880a78deacaf0684"})
        if reviewed_policy(predecessor["revision"]) != (originals, previous):
            raise ValueError("Review the shared helper baseline before adding both pins")
        sources, previous = extend(originals, previous, predecessor,
                                   "11e087397a5dee920ad2e72d7bda12496cd3a54a400a78dc53b0f5e66a7a8b19")
    sources, _ = extend(sources, previous, receipt, pin)
    return "".join(line for path, text in sources.items()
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
    diff = proposal(receipt, args.receipt_sha256)
    builder = build.git("show", args.revision + ":tools/rust-qa/prototype/flatpak/build.py")
    if builder != Path(build.__file__).read_bytes() or build.sha(builder) != receipt["builderSha256"]:
        raise ValueError("The selected Flatpak builder differs from the authenticated receipt")
    files = compiler_inputs(args.revision, args.archive, receipt["portableSha256"], args.notices)
    with tempfile.TemporaryDirectory() as work:
        os.environ.update(HOME=work, TMPDIR=work, XDG_RUNTIME_DIR=work, XDG_CACHE_HOME=work + "/cache",
                          XDG_CONFIG_HOME=work + "/config", XDG_DATA_HOME=work + "/data",
                          FLATPAK_USER_DIR=work + "/flatpak")
        reimport(args.bundle, receipt, files, Path(work))
    with args.output.open("x", encoding="utf-8") as output:
        output.write(diff)
    print(f"{args.output} SHA-256 {build.sha(diff.encode())}")


if __name__ == "__main__":
    main()
