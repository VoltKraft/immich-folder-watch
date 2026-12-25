"""Verify independent name opens against both original local Windows file handles."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def require(value, detail):
    if not value:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_id(state, expected_bytes):
    raw = bytes.fromhex(state["id"])
    require(len(raw) == 24 and any(raw[:8]) and any(raw[8:]), "Incomplete volume or file ID")
    require(bytes.fromhex(state["bytesHex"]) == expected_bytes, "Held file lost its expected YAML")
    return raw


def check_phase(report, live, draft, locked, guard_data, parent):
    require(isinstance(report["pid"], int) and report["pid"] > 0 and report["pid"] != parent,
            "File observation did not use a separate process")
    names = ["config.yaml", "writer.lock"] if draft is None else ["config.yaml", "draft.yaml", "writer.lock"]
    require(report["entries"] == names, "File inventory differs from the intended destination")
    files = report["files"]
    require(set(files) == {"config.yaml", "draft.yaml", "writer.lock"}, "Unexpected inventory")
    for path, expected in [("config.yaml", live), ("draft.yaml", draft)]:
        if expected is None:
            require(files[path] == dict.fromkeys(("identity", "read", "write"), {"error": 2}), "Draft name survived rename")
        else:
            require(files[path]["identity"] == {"id": expected["id"]}, "Named file identity changed")
            expected_read = {"error": 32} if locked and guard_data else expected
            require(files[path]["read"] == expected_read, "Unexpected reader access or file content")
            expected_write = {"error": 32} if locked else {"opened": True}
            require(files[path]["write"] == expected_write, "Unexpected writer access for " + path)
    lock = files["writer.lock"]
    if locked:
        require(lock["read"] == lock["write"] == {"error": 32}, "Second process acquired writer")
    else:
        check_id(lock["read"], b"")
        require(lock["identity"] == {"id": lock["read"]["id"]}, "Released lock identity mismatch")
        require(lock["write"] == {"opened": True}, "Writer lock did not release")


def verify(archive, media):
    with ZipFile(archive) as z:
        require(z.testzip() is None and sorted(z.namelist()) == ["host.json", "observations.json", "stderr.txt"],
                "Unexpected guest ZIP members")
        host = json.loads(z.read("host.json").decode("utf-8-sig"))
        require(host["account"].lower() == r"ifw-qa25\ifw-test" and host["session"].lower() == "console"
                and host["elevated"] is False and host["exit"] == 0 and not z.read("stderr.txt"),
                "Guest did not complete as the expected local user")
        obs = json.loads(z.read("observations.json"))
    require(obs["probeSha256"] == digest((media / "probe.py").read_bytes()), "Native probe source mismatch")
    require(obs["architecture"] == "AMD64" and host["build"] in (obs["host"], obs["host"] + ".0"), "Unexpected Windows architecture/build")
    inputs = {name: (media / name).read_bytes() for name in ["original.yaml", "checked.yaml"]}
    pinned = {"original.yaml": "b1e69783e1c277a896b74810190d0c5362f4f4df403e7be63bfe623d8a394404",
              "checked.yaml": "71260f4346c163674593c172e5b78ef8eb959d463be13de7a4afa2755c3c6a4b"}
    require(obs["inputs"] == pinned == {name: digest(data) for name, data in inputs.items()}, "Input digest mismatch")
    matrix = {}
    for row in obs["observations"]:
        info, flags, share = (row[key] for key in ("informationClass", "flags", "targetShareMode"))
        key = (info, flags, share)
        guard_data = share in (0, 4)
        access = 0xc0010000 if guard_data else 0x80000000
        require(row["guardData"] == guard_data and row["targetAccess"] == access
                and row["sourceAccess"] == (access | 0x10000)
                and row["sourceShareMode"] == (4 if guard_data else 5), "Unexpected native handle permissions")
        require(key not in matrix and row["filesystem"] == "NTFS", "Duplicate case or unexpected filesystem")
        original, new = row["before"]["original"], row["before"]["draft"]
        id_old = check_id(original, inputs["original.yaml"])
        id_new = check_id(new, inputs["checked.yaml"])
        require(id_old[:8] == id_new[:8] and id_old != id_new, "Expected distinct files on one volume")
        require(row["after"] == row["before"], "Held readers lost their original content or identity")
        check_phase(row["namedBefore"], original, new, True, guard_data, obs["pid"])
        error = row["error"]
        require(isinstance(error, int) and error >= 0, "Missing native operation result")
        live_after, draft_after = (original, new) if error else (new, None)
        check_phase(row["namedAfter"], live_after, draft_after, True, guard_data, obs["pid"])
        check_phase(row["released"], live_after, draft_after, False, guard_data, obs["pid"])
        lock_id = row["released"]["files"]["writer.lock"]["identity"]
        require(all(row[phase]["files"]["writer.lock"]["identity"] == lock_id for phase in ("namedBefore", "namedAfter")),
                "Writer lock identity changed")
        matrix[key] = error
    expected = {(info, flags, share) for info, flags in ((3, 1), (22, 1), (22, 3)) for share in (0, 1, 4, 5)}
    require(set(matrix) == expected, "Incomplete NTFS matrix")
    for (info, flags, share), error in matrix.items():
        if (info, flags) == (22, 3):
            wanted = 0 if share & 4 else 32
        else:
            wanted = 5
        require(error == wanted, f"Unexpected native result for class {info}, flags {flags}, share {share}: {error}")
    return {"guestZipSha256": digest(archive.read_bytes()), "build": host["build"],
            "pythonSha256": host["pythonSha256"], "probeSha256": obs["probeSha256"],
            "cases": [{"informationClass": cls, "flags": flags, "targetShareMode": share, "win32Error": error}
                      for (cls, flags, share), error in sorted(matrix.items())]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("media", type=Path)
    options = parser.parse_args()
    print(json.dumps(verify(options.archive, options.media), indent=2))
