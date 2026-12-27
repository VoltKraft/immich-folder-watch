import hashlib
import io
import json
from pathlib import Path, PureWindowsPath
import runpy
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

guest = runpy.run_path(str(Path(__file__).with_name("ordinary_combined_guest.py")))
TARGET, HEAD = guest["TARGET"], "1" * 40


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(files):
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return output.getvalue()


def image(identifier):
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<HH", data, 132, 0x8664, 1)
    struct.pack_into("<H", data, 148, 240)
    struct.pack_into("<H", data, 152, 0x20B)
    struct.pack_into("<II", data, 272, 4096, 40)
    struct.pack_into("<IIII", data, 400, 512, 4096, 512, 512)
    struct.pack_into("<IIIII", data, 512, 4160, 0, 0, 4192, 0)
    data[608:621] = b"KERNEL32.dll\0"
    data[-1] = identifier
    return bytes(data)


def js(value):
    return json.dumps(value).encode()


def fixture(area):
    project = PureWindowsPath(r"C:\qa\work\project")
    features, stream, programs, images, files = {}, [], {}, {}, {}
    for i, (name, crate) in enumerate(guest["BINARIES"].items()):
        source = project / "tools/rust-qa" / crate
        manifest, main = str(source / "Cargo.toml"), str(source / "src/main.rs")
        exe = str(project.parent / "build" / TARGET / "release" / (name + ".exe"))
        row = dict(reason="compiler-artifact", package_id="path+file:///" + source.as_posix() + "#" + name + "@0.0.0",
                   manifest_path=manifest, target=dict(name=name, kind=["bin"], crate_types=["bin"], src_path=main),
                   profile=dict(test=False), fresh=False, executable=exe, filenames=[exe], features=[])
        stream.append(row)
        features[name + " v0.0.0"] = [[]]
        programs[name] = dict(manifest=manifest, source=main, executable=exe)
        path = "bin/" + name + ".exe"
        files[path] = image(i)
        imports = f"Dump of file {exe}\r\nFile Type: EXECUTABLE IMAGE\r\nImage has the following dependencies:\r\n KERNEL32.dll\r\nSummary\r\n".encode()
        files["imports/" + name + ".txt"] = imports
        images[name] = dict(path=path, sha256=sha(files[path]), machine=0x8664, importsSha256=sha(imports))
    for key, native in (("libsqlite3-sys@0.40.0", "sqlite3"), ("ring@0.17.14", "ring_core_test")):
        stream.append(dict(reason="build-script-executed", package_id="registry+https://example.invalid#" + key,
                           linked_libs=["static=" + native]))
    stream.append(dict(reason="build-finished", success=True))
    files["build.log"] = b"\n".join(js(row) for row in stream)
    graph = TARGET + ".json"
    files[graph] = js(dict(features=features))
    for name in ("build.log", graph):
        (area / name).write_bytes(files[name])
    units = guest["compiler_units"](area, TARGET)
    files["compiler-units.json"] = (area / "compiler-units.json").read_bytes()
    source = "tools/rust-qa/gui/src/main.rs"
    selected = {"project-sources.json": js({source: sha(b"main")}), "Cargo.toml": b"manifest", "Cargo.lock": b"lock",
                "cpu-source.zip": b"painter", "additional-notices.zip": b"notices", "integrated-sources.json": b"{}",
                graph: js(dict(resolution=dict(features=features)))}
    files.update({"selection/" + k: v for k, v in selected.items()})
    files["project-sources.zip"] = pack({source: b"main", "tools/rust-qa/combined-profile/Cargo.lock": b"lock", "LICENSE": b"grant"})
    index = dict(format="ifw-ordinary-x64-selection-v1", target=TARGET, selection={k: sha(v) for k, v in selected.items()},
                 selectionSource="2" * 40, selectionReceiptSha256="3" * 64)
    record = dict(index, format=guest["FORMAT"], passed=True, revision=HEAD, run="1234", attempt="1",
                  rustc=["host: " + TARGET, "release: 1", "commit-hash: selected"], compiler=units,
                  images=images, programs=programs)
    blobs = {guest["INDEX"]: js(index), "rust/toolchain-inputs.json": js(dict(version="1", commit="selected")), "LICENSE": b"grant"}
    return files, record, blobs


class OriginalWindowsDualBuild(unittest.TestCase):
    def verify(self, folder, files, record, blobs, expected=None):
        record["outputs"] = {k: sha(v) for k, v in files.items()}
        archive = folder / "inputs.zip"
        archive.write_bytes(pack({**files, "compiler.json": js(record)}))

        def git_file(head, name):
            self.assertEqual(head, HEAD)
            return blobs[name]

        with patch.dict(guest["unpack"].__globals__, git_file=git_file):
            return guest["unpack"](archive, expected or sha(archive.read_bytes()), HEAD, folder / "stage")

    def test_complete_archive_compiler_stream_pe_imports_and_source_index(self):
        with TemporaryDirectory() as path:
            folder = Path(path)
            files, record, blobs = fixture(folder)
            result = self.verify(folder, files, record, blobs)
            self.assertEqual(result["images"], record["images"])
            self.assertEqual(result["selectionReceiptSha256"], record["selectionReceiptSha256"])

    def test_inconsistent_originals_are_refused_even_if_archive_and_member_hashes_match(self):
        for change, error in [("index", "source selection"), ("pe", "machine"), ("imports", "dependencies"),
                              ("project", "compiler sources"), ("program", "program records"), ("graph", "features"),
                              ("units", "Cargo units"), ("extra", "archive members"), ("zip", "Actions digest")]:
            with self.subTest(change=change), TemporaryDirectory() as path:
                folder = Path(path)
                files, record, blobs = fixture(folder)
                name = "ifw-combined-assessment"
                if change == "index":
                    record["selectionSource"] = "f" * 40
                elif change == "pe":
                    file = record["images"][name]["path"]
                    data = bytearray(files[file])
                    struct.pack_into("<H", data, 132, 0xaa64)
                    files[file] = bytes(data)
                    record["images"][name]["sha256"] = sha(data)
                elif change == "imports":
                    file = "imports/" + name + ".txt"
                    files[file] = files[file].replace(b"KERNEL32.dll", b"other.dll")
                    record["images"][name]["importsSha256"] = sha(files[file])
                elif change == "project":
                    files["project-sources.zip"] = pack({"LICENSE": b"grant"})
                elif change == "program":
                    record["programs"][name]["source"] += ".old"
                elif change == "graph":
                    files[TARGET + ".json"] = b"{}"
                elif change == "units":
                    files["compiler-units.json"] += b" "
                elif change == "extra":
                    files["../escape"] = b"foreign"
                with self.assertRaisesRegex(ValueError, error):
                    self.verify(folder, files, record, blobs, "0" * 64 if change == "zip" else None)
                self.assertFalse((folder / "escape").exists())
