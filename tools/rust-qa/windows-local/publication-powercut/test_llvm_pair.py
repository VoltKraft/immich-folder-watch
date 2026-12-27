"""Portable receipt and media checks. The simulated PE headers are data only."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import guest
import llvm_pair as pair
import prepare


def image(machine=0x8664, library=b"api-ms-win-crt-runtime-l1-1-0.dll"):
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    struct.pack_into("<4sHH", data, 128, b"PE\0\0", machine, 1)
    struct.pack_into("<H", data, 148, 240)
    struct.pack_into("<H", data, 152, 0x20B)
    struct.pack_into("<II", data, 272, 4096, 40)
    struct.pack_into("<IIII", data, 400, 512, 4096, 512, 512)
    struct.pack_into("<5I", data, 512, 4160, 0, 0, 4192, 0)
    data[608:608+len(library)] = library
    return bytes(data)


def example(name, owner):
    path = Path("/project/rust") / owner
    exe = "/work/target/" + pair.TARGET + "/release/examples/" + name + ".exe"
    return dict(reason="compiler-artifact", manifest_path=str(path / "Cargo.toml"),
                package_id="path+" + path.as_uri() + "#0.0.0",
                target=dict(name=name, src_path=str(path / "examples" / (name + ".rs")),
                            kind=["example"], crate_types=["bin"]),
                profile=dict(test=False, debug_assertions=False, opt_level="3"), executable=exe, filenames=[exe])


def stream(row):
    return (json.dumps(row) + '\n{"reason":"build-finished","success":true}\n').encode()


class PublicationPair(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.media = Path(temp.name) / "disc"
        self.media.mkdir()
        self.archive = Path(temp.name) / "storage.zip"
        self.revision = "a"*40
        self.originals = {"rust/Cargo.toml": b'[workspace.package]\nversion = "0.0.0"',
                          "rust/toolchain-inputs.json": b'{"commit":"abcd","version":"1.100.0"}',
                          "rust/Cargo.lock": b"lock", pair.FIXTURE: b"original"}
        self.version = "release: 1.100.0\ncommit-hash: abcd\nhost: x86_64-unknown-linux-gnu\n"
        self.files = {pair.SOURCES: json.dumps(dict(
            target=pair.HOST, lockSha256=pair.sha(b"lock"),
            filteredSourceManifestSha256="8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937")).encode()}
        for name, owner in pair.EXAMPLES.items():
            self.files[name + ".exe"] = image() + name.encode()
            self.files[name + ".jsonl"] = stream(example(name, owner))
        source = patch.object(pair, "sources", return_value=self.originals)
        source.start()
        self.addCleanup(source.stop)

    def write(self, change=None, extra=False):
        record = pair.manifest(self.revision, self.originals, self.version, self.files)
        if change:
            change(record)
        with ZipFile(self.archive, "w") as archive:
            for name, data in self.files.items():
                archive.writestr(name, data)
            archive.writestr(pair.MANIFEST, pair.encode(record))
            if extra:
                archive.writestr("unchecked.exe", b"extra")
        return pair.digest(self.archive)

    def test_selects_two_examples_and_guest_checks_the_same_receipt(self):
        pin = self.write()
        files, contract = pair.select(self.revision, self.archive, pin, self.media, b"original")
        self.assertEqual(files, {n: pair.digest(self.media / n) for n in self.files if n.endswith(".exe")})
        self.assertEqual(set(files), {"storage_startup.exe", "initialize_profile.exe"})
        self.assertNotIn("actions", contract)
        cfg = dict(contract, programs=files)
        boot = guest.compiler_identity(self.media, cfg)
        self.assertEqual((boot["compilerTarget"], boot["buildArchive"]), (pair.TARGET, pin))
        for bad in (dict(cfg, actions=11), dict(cfg, revision="b"*40), dict(cfg, compilerTarget="x86_64-pc-windows-msvc"),
                    dict(cfg, programs={k: "a"*64 for k in files}), dict(cfg, compilerManifest="f"*64)):
            with self.assertRaises(ValueError):
                guest.compiler_identity(self.media, bad)
        with self.assertRaises(ValueError):
            guest.compiler_identity(self.media, dict(actions=1, run=2))

    def test_historical_boot_and_separate_cli_selection(self):
        self.assertEqual(guest.compiler_identity(self.media, dict(actions=1, run=2)), {})
        for args in (dict(revision=self.revision), dict(llvm_archive=self.archive),
                     dict(sha256="0"*64), dict(candidate=self.media, llvm_archive=self.archive)):
            with self.assertRaises(ValueError):
                prepare.run(self.media, self.media, **args)

    def test_external_pin_inventory_receipt_and_source_bindings(self):
        pin = self.write()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            pair.verify(self.revision, self.archive, "")
        with self.assertRaisesRegex(ValueError, "ZIP"):
            pair.verify(self.revision, self.archive, "0"*64)
        with self.assertRaisesRegex(ValueError, "fixture"):
            pair.verify(self.revision, self.archive, pin, fixture=b"different")
        with self.assertRaisesRegex(ValueError, "inventory"):
            pair.verify(self.revision, self.archive, self.write(extra=True))
        for change in (lambda r: r.update(target="x86_64-pc-windows-msvc"),
                       lambda r: r.update(revision="f"*40), lambda r: r.update(compilerRun="11"),
                       lambda r: r["files"].update({"storage_startup.exe": "0"*64}),
                       lambda r: r["gnullvm"].update(linkerSha256="0"*64),
                       lambda r: r["inputs"].update({"rust/Cargo.lock": "0"*64})):
            with self.assertRaisesRegex(ValueError, "compiler receipt"):
                pair.verify(self.revision, self.archive, self.write(change))

    def test_rejects_another_architecture_and_wrong_crt_even_with_updated_digests(self):
        for data in (image(0xAA64), image(library=b"vcruntime140.dll")):
            self.files["initialize_profile.exe"] = data
            with self.assertRaises(ValueError):
                pair.verify(self.revision, self.archive, self.write())

    def test_exact_release_stream(self):
        name = "storage_startup"
        for change in (lambda r: r["profile"].update(test=True),
                       lambda r: r["target"].update(src_path="/tmp/other.rs"),
                       lambda r: r.update(package_id="path+file:///other#0.0.0"),
                       lambda r: r.update(executable=r["executable"].replace("gnullvm", "msvc"))):
            value = example(name, pair.EXAMPLES[name])
            change(value)
            with self.assertRaisesRegex(ValueError, "release artifact"):
                pair.check_stream(stream(value), name, self.originals)
        for data in (b"", self.files[name + ".jsonl"]*2, self.files["initialize_profile.jsonl"]):
            with self.assertRaises(ValueError):
                pair.check_stream(data, name, self.originals)


if __name__ == "__main__":
    unittest.main()
