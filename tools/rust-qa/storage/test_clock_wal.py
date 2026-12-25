"""Exercise the live WAL-index validation on a private one-commit SQLite generation."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from clock_wal import compare_live_index, validate_index


class ClockWalTests(unittest.TestCase):
    def test_valid_and_damaged_generations(self):
        with tempfile.TemporaryDirectory() as directory:
            area = Path(directory)
            captured = area / "captured"
            captured.mkdir()
            with closing(sqlite3.connect(area / "state.db")) as db:
                self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                db.execute("CREATE TABLE fixture(value INTEGER)")
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                db.execute("INSERT INTO fixture VALUES(71)")
                db.commit()
                for suffix in ("", "-shm", "-wal"):
                    shutil.copyfile(area / ("state.db" + suffix), captured / ("state.db" + suffix))
            pages, frames = validate_index(captured)
            self.assertGreater(pages, 0)
            rebuilt = area / "rebuilt.db"
            shutil.copyfile(captured / "state.db", rebuilt)
            shutil.copyfile(captured / "state.db-wal", area / "rebuilt.db-wal")
            with closing(sqlite3.connect(rebuilt)) as db:
                self.assertEqual(db.execute("SELECT value FROM fixture").fetchall(), [(71,)])
                index = captured / "state.db-shm"
                fresh = area / "rebuilt.db-shm"
                compare_live_index(index, fresh, frames)
                raw = bytearray(index.read_bytes())
                raw[136] ^= 1
                index.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "page numbers"):
                    compare_live_index(index, fresh, frames)
            wal = captured / "state.db-wal"
            data = bytearray(wal.read_bytes())
            data[-1] ^= 1
            wal.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "frame checksum"):
                validate_index(captured)


if __name__ == "__main__":
    unittest.main()
