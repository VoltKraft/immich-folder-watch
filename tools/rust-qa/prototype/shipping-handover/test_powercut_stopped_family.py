"""Rehearse both cold-boot observers using synthetic SQLite files and no product or VM."""
from contextlib import closing
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
DB = "sync-state.db"
TABLES = ("sync_entries", "sync_account_status", "sync_timestamp_repairs", "owned_albums")
ROWS = {name: [{"rowid": 1, "value": name}] for name in TABLES}


class FirstInvocation(Exception):
    pass


class StoppedFamily(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.active = self.root/"destination/active"
        self.active.mkdir(parents=True)
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root), HOME=str(self.root)), \
                patch.object(sys, "path", [str(HERE.parent), *sys.path]):
            self.linux = runpy.run_path(str(HERE/"powercut-linux/guest.py"))
            self.windows = runpy.run_path(str(HERE/"windows/accepted_guest.py"))
        self.observers = (self.windows["stopped_family"], self.linux["stopped_family"])
        self.seed()

    def seed(self):
        # The four committed rows are only in the WAL when the database family is frozen.
        with closing(sqlite3.connect(self.root/DB)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
            for table in TABLES:
                db.execute(f"CREATE TABLE {table}(value TEXT)")
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            for table in TABLES:
                db.execute(f"INSERT INTO {table} VALUES (?)", (table,))
            db.commit()
            for suffix in ("", "-wal", "-shm"):
                shutil.copyfile(self.root/(DB+suffix), self.active/(DB+suffix))
        shutil.copyfile(self.root/DB, self.root/"donor.db")

    def snapshot(self):
        return {p.name: (p.stat().st_ino, p.stat().st_mtime_ns, p.read_bytes())
                for p in self.active.glob(DB+"*")}

    def test_existing_missing_and_stale_index(self):
        shm = self.active/(DB+"-shm")
        for state in ("existing", "missing", "stale"):
            if state == "missing":
                shm.unlink()
            if state == "stale":
                shm.write_bytes(bytes(32768))
            for guest, observer in zip(("windows", "linux"), self.observers):
                with self.subTest(state=state, guest=guest):
                    original = self.snapshot()
                    with observer(self.active) as copy:
                        self.assertEqual({p.name: p.read_bytes() for p in copy.iterdir()},
                                         {n: v[2] for n, v in original.items()})
                        if guest == "windows":
                            actual = self.windows["TRIAL"]["rows"](copy, stopped=True)
                        else:
                            actual = self.linux["rows"](copy)
                        self.assertEqual(actual, ROWS)
                    self.assertFalse(copy.exists())
                    self.assertEqual(self.snapshot(), original)

    def test_sidecar_appearance_and_original_replacement(self):
        for observer in self.observers:
            journal = self.active/(DB+"-journal")
            with self.assertRaisesRegex(ValueError, "changed during observation"):
                with observer(self.active):
                    journal.write_bytes(b"synthetic journal")
            with self.assertRaisesRegex(ValueError, "changed during observation"):
                with observer(self.active) as copy:
                    self.assertEqual((copy/journal.name).read_bytes(), journal.read_bytes())
                    replacement = self.root/"other"
                    shutil.copy2(journal, replacement)
                    replacement.replace(journal)
            journal.unlink()

    def test_new_shm_during_observation(self):
        shm = self.active/(DB+"-shm")
        shm.unlink()
        for observer in self.observers:
            with self.assertRaisesRegex(ValueError, "changed during observation"):
                with observer(self.active):
                    shm.write_bytes(bytes(32768))
            shm.unlink()

    def test_modified_copy_refused(self):
        real_copy = shutil.copyfile

        def corrupt(source, target):
            real_copy(source, target)
            if source.name == DB+"-shm":
                target.write_bytes(b"other")

        for observer in self.observers:
            original = self.snapshot()
            with patch.object(shutil, "copyfile", side_effect=corrupt), self.assertRaises(ValueError):
                with observer(self.active):
                    self.fail("Different copied SHM must be rejected before the read")
            self.assertEqual(self.snapshot(), original)

    def test_modified_bytes_during_copy(self):
        real_copy = shutil.copyfile
        for observer in self.observers:
            def change(source, target):
                real_copy(source, target)
                if source.name == DB+"-wal":
                    stamp = source.stat()
                    with source.open("r+b") as stream:
                        value = stream.read(1)[0]
                        stream.seek(0)
                        stream.write(bytes([value ^ 1]))
                    os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))

            with patch.object(shutil, "copyfile", side_effect=change), self.assertRaises(ValueError):
                with observer(self.active):
                    self.fail("Changed WAL must be rejected before the read")

    def test_windows_recovery_opens_only_the_copy_before_import(self):
        trial = self.windows["TRIAL"]
        original = self.snapshot()
        with patch.dict(trial, DEST=self.active.parent, invoke=self.first_call), \
                patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connections, \
                self.assertRaises(FirstInvocation):
            self.windows["trial"]({"stage": "recover-accepted"}, {"before": ROWS}, {})
        connections.assert_called_once()
        self.assertNotIn(self.active.as_uri(), connections.call_args.args[0])
        self.assertEqual(self.snapshot(), original)

    def first_call(self, *args):
        self.assertIn("import-legacy", args)
        raise FirstInvocation

    def test_linux_recovery_opens_only_the_donor_and_copy_before_import(self):
        seed, source, registry, media = (self.root/n for n in ("seed", "source", "registry", "media"))
        for path in (seed, source, registry, media):
            path.mkdir()
        shutil.copyfile(self.root/"donor.db", source/DB)
        for directory in (source, self.active):
            (directory/"config.yaml").write_bytes(b"test")
        old, new = media/"shipping.jpg", media/"after-import.jpg"
        old.write_bytes(b"old")
        new.write_bytes(b"new")
        receipt = {"stagingName": "stage"}
        for path in (registry/"installed-profile-v1.json", self.active.parent/"legacy-import.json"):
            path.write_text(json.dumps(receipt))
        identity = self.linux["identity"]
        donor = {p.name: identity(p) for p in (source/DB, source/"config.yaml", old)}
        contract = dict(worker="worker", filesystems={"/tmp/home": "a", "/qa": "b"}, trial="test",
                        source={k: donor[k][1] for k in (DB, "config.yaml")}, before=ROWS,
                        oldSha256=donor[old.name][1], oldMtimeNs=donor[old.name][2], lostUploadResponse=True)
        (seed/"contract.json").write_text(json.dumps(contract))
        observed = {"import": dict(baseline=donor, ack=dict(importedProfile=receipt)),
                    "transfer": dict(baseline=dict(new=identity(new)))}
        (seed/"observed.json").write_text(json.dumps(observed))
        run = self.linux["main"]
        original = self.snapshot()
        events = {}
        original_umask = os.umask(0o077)
        try:
            with patch.dict(run.__globals__, SEED=seed, MEDIA=media, DEST=self.active.parent, ACTIVE=self.active,
                            SOURCE=source, REGISTRY=registry, worker=self.first_call, emit=events.__setitem__,
                            sha=lambda p: "worker" if p.name == "immich-folder-watch-worker" else self.linux["sha"](p)), \
                    patch("subprocess.check_output", side_effect=["a", "b"]), \
                    patch("subprocess.run", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")), \
                    patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connections, \
                    self.assertRaises(FirstInvocation):
                run("recover")
        finally:
            os.umask(original_umask)
        self.assertEqual(events["beforeRetry"]["rows"], ROWS)
        self.assertEqual(connections.call_count, 2)
        self.assertIn(source.as_uri(), connections.call_args_list[0].args[0])
        self.assertNotIn(self.active.as_uri(), connections.call_args_list[1].args[0])
        self.assertEqual(self.snapshot(), original)


if __name__ == "__main__":
    unittest.main()
