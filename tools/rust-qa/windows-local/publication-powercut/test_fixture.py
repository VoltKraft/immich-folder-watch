"""Check the host's cut decision and the two independent recovery references."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import guest
from prepare import use_candidate
from supervisor import backing_files, check_ack, check_survivors, metadata


class PublicationEvidence(unittest.TestCase):
    def setUp(self):
        self.original = b"old settings\n"
        approved = b"approved settings\n"
        def sha(data):
            return hashlib.sha256(data).digest()
        original_hash, approved_hash, snapshot = (sha(self.original), sha(approved), sha(b"database"))
        profile_id = sha(b"synthetic profile")
        ids = [i.to_bytes(24, "big") for i in range(10, 18)]
        self.cfg = {"trial": "session", "original": original_hash.hex(), "originalBytes": len(self.original)}
        self.case = {"profileId": profile_id.hex(), "approved": approved_hash.hex(), "approvedBytes": len(approved),
                     "logical": sha(b"rows").hex()}
        generations = {}
        for seq in (2, 402):
            generation = (b"IFWREC01" + seq.to_bytes(8, "big") + profile_id + bytes((1, 7, 0, 0)) +
                          len(self.original).to_bytes(8, "big") + original_hash + (8).to_bytes(8, "big") + snapshot)
            generations[str(seq)] = {"config.yaml": original_hash.hex(), "snapshot.db": snapshot.hex(),
                                     "recovery.manifest": sha(generation).hex()}
        record = b"IFWAPW01" + generation + len(approved).to_bytes(8, "big") + approved_hash + b"".join(ids)
        self.yamls = {"rollback": [ids[-2].hex(), 1, len(self.original), original_hash.hex()],
                      "active": [ids[-1].hex(), 1, len(approved), approved_hash.hex()]}
        result = {"sequence": 402, "original": list(original_hash), "published": list(approved_hash), "snapshot": list(snapshot)}
        self.events = {"boot": {"mode": "wal"},
                       "baseline": {"logical": self.case["logical"], "oldId": ids[-2].hex(),
                                    "mainBefore": snapshot.hex(), "mainAfter": snapshot.hex(), "walBytes": 4152},
                       "ack": {"trial": "session", "oldId": ids[-2].hex(), "sampleNs": 123, "result": result,
                               "receipt": record.hex(), "generations": generations, "yamls": self.yamls}}

    def test_complete_receipt_requires_both_independently_observed_live_files(self):
        check_ack(self.events, self.cfg, self.case, "publish")
        for name in self.yamls:
            for index, incorrect in enumerate(("ff" * 24, 2, 0, "ff" * 32)):
                with self.subTest(name=name, index=index):
                    rows = deepcopy(self.events)
                    rows["ack"]["yamls"][name][index] = incorrect
                    with self.assertRaisesRegex(ValueError, "Pre-cut YAML"):
                        check_ack(rows, self.cfg, self.case, "publish")

    def test_wrong_application_snapshot_never_qualifies_for_a_cut(self):
        self.events["ack"]["result"]["snapshot"] = [0] * 32
        with self.assertRaisesRegex(ValueError, "application receipt"):
            check_ack(self.events, self.cfg, self.case, "publish")

    def test_first_recovery_inventory_must_match_every_pre_cut_backup_file(self):
        reference = self.events["ack"]
        files = {"profile/config.yaml": self.yamls["active"],
                 "profile/ifw-apply-0000000000000192.rollback.yaml": self.yamls["rollback"]}
        for sequence, members in reference["generations"].items():
            for name, digest in members.items():
                files[f"backups/ifw-backup-{int(sequence):016x}/{name}"] = ["irrelevant", 1, 1, digest]
        check_survivors({"files": files}, reference)
        for name in files:
            with self.subTest(name=name):
                changed = deepcopy(files)
                changed[name][3] = "00" * 32
                with self.assertRaisesRegex(ValueError, "Pre-cut"):
                    check_survivors({"files": changed}, reference)

    def test_both_fixture_seeds_are_flushed_individually_before_sqlite_opens(self):
        with tempfile.TemporaryDirectory() as tmp, patch("guest.os.fsync", wraps=os.fsync) as flush:
            root = Path(tmp)
            donor = root / "donor"
            for name, value in (("config.yaml", self.original), ("sync-state.db", b"synthetic database")):
                donor.write_bytes(value)
                guest.seed_file(donor, root / name)
                self.assertEqual((root / name).read_bytes(), value)
                with self.assertRaises(FileExistsError):
                    guest.seed_file(donor, root / name)
            self.assertEqual(flush.call_count, 2)

    def test_candidate_requires_exact_actions_revision_target_and_archive(self):
        revision = "a" * 40
        branch = {"id": 8, "repository_id": 70, "head_repository_id": 70,
                  "head_branch": "rewrite/rust", "head_sha": revision}
        reference = {"workflow_run": branch}
        with tempfile.TemporaryDirectory() as tmp, patch("prepare.subprocess.check_output", return_value=b"fixture"):
            directory = Path(tmp)
            media = directory / "disc"
            media.mkdir()
            exe = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0\x64\x86"
            digest = hashlib.sha256(exe).hexdigest()
            files = {name: digest for name in ("storage_startup.exe", "initialize_profile.exe")}
            archive = directory / "original-storage.zip"
            with ZipFile(archive, "w") as z:
                for name in files:
                    z.writestr(name, exe)
                z.writestr("storage-build.json", json.dumps({"revision": revision, "compilerRun": 8,
                           "target": "x86_64-pc-windows-msvc", "files": files}))
            metadata = {"workflow_run": branch, "id": 45, "name": "rust-storage-windows-x64-" + revision,
                        "digest": "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest()}
            pin = directory / "storage-actions-metadata.json"
            pin.write_text(json.dumps(metadata))
            self.assertEqual(use_candidate(directory, revision, reference, media, b"fixture")[0], files)
            with self.assertRaisesRegex(ValueError, "identity"):
                use_candidate(directory, "b" * 40, reference, media, b"fixture")
            with self.assertRaisesRegex(ValueError, "fixture differs"):
                use_candidate(directory, revision, reference, media, b"different")
            metadata["digest"] = "sha256:" + "f" * 64
            pin.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "identity"):
                use_candidate(directory, revision, reference, media, b"fixture")

    @unittest.skipUnless(shutil.which("qemu-img") and shutil.which("qemu-io"), "requires QEMU disk tools")
    def test_relocated_disks_must_have_identical_guest_visible_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original, copy, base = (root / name for name in ("original", "copy", "base"))
            firmware = root / "uefi.qcow2"
            firmware.write_bytes(b"test variables")
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", base, "2M"], check=True)
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", base, original], check=True)
            shutil.copyfile(original, copy)
            stamps = {str(f): metadata(f)[1:] for f in (original, base, firmware)}
            firmware_hash = hashlib.sha256(firmware.read_bytes()).hexdigest()
            with patch("supervisor.QA", root):
                self.assertEqual(backing_files(copy, firmware, stamps, [original, base], firmware_hash),
                                 [copy, base, original])
                with self.assertRaisesRegex(ValueError, "firmware"):
                    backing_files(copy, firmware, stamps, [original, base], "00" * 32)
                subprocess.run(["qemu-io", "-f", "qcow2", "-c", "write -P 0xa5 0 512", copy],
                               check=True, capture_output=True)
                with self.assertRaises(subprocess.CalledProcessError):
                    backing_files(copy, firmware, stamps, [original, base], firmware_hash)

    def test_guest_binds_the_bytes_and_id_to_the_same_reader(self):
        file_id = self.events["ack"]["oldId"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            path.write_bytes(self.original)
            metadata = path.stat()
            info = SimpleNamespace(st_mode=metadata.st_mode, st_nlink=1, st_size=metadata.st_size, st_file_attributes=0)
            with (patch("guest.shared_reader", side_effect=lambda p: p.open("rb")),
                  patch("guest.os.fstat", return_value=info),
                  patch("guest.msvcrt", SimpleNamespace(get_osfhandle=int), create=True),
                  patch("guest.handle_id", return_value=file_id)):
                self.assertEqual(guest.checked_yaml(path, self.original, file_id), self.yamls["rollback"])
                with self.assertRaisesRegex(ValueError, "Wrong NTFS file"):
                    guest.checked_yaml(path, self.original, "ff" * 24)
                path.write_bytes(b"0" * metadata.st_size)
                with self.assertRaisesRegex(ValueError, "Wrong bytes"):
                    guest.checked_yaml(path, self.original, file_id)


if __name__ == "__main__":
    unittest.main()
