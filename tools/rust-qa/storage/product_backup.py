"""Read both product backups against all four physical tables in the C# writer's frozen WAL sets."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import struct
from tempfile import TemporaryDirectory

from evidence import sha256
from product_repairs import closed_rows, rows


def wal_checksum(data, state, words):
    first, second = state
    for x, y in words.iter_unpack(data):
        first = (first + x + second) & 0xFFFFFFFF
        second = (second + y + first) & 0xFFFFFFFF
    return first, second


def wal_commits(wal, before_size=None, before_digest=None):
    """Verify every WAL frame and return the final or both captured commit sizes."""
    after_size = wal.stat().st_size
    with wal.open("rb") as stream:
        header = stream.read(32)
        if len(header) != 32:
            raise ValueError("Incomplete WAL header")
        magic, version, page_size = struct.unpack_from(">III", header)
        if (magic not in (0x377F0682, 0x377F0683) or version != 3007000
                or not 512 <= page_size <= 65536 or page_size & (page_size - 1)):
            raise ValueError("Invalid SQLite WAL header")
        if (before_size is None) != (before_digest is None):
            raise ValueError("Incomplete earlier WAL capture")
        ends = [after_size] if before_size is None else [before_size, after_size]
        if (after_size <= 32 or before_size is not None and not 32 < before_size < after_size
                or any((n - 32) % (24 + page_size) for n in ends)):
            raise ValueError("The captured WAL does not end on a complete frame")

        # The low magic bit selects the checksum word order. Stored checksum
        # fields are always big endian. SQLite chains the header and all frames.
        words = struct.Struct(">II" if magic & 1 else "<II")

        state = wal_checksum(header[:24], (0, 0), words)
        if state != struct.unpack_from(">II", header, 24):
            raise ValueError("Invalid SQLite WAL header checksum")
        prefix = hashlib.sha256(header)
        commits = []
        while stream.tell() < after_size:
            frame, page = stream.read(24), stream.read(page_size)
            if len(frame) != 24 or len(page) != page_size:
                raise ValueError("Truncated SQLite WAL frame")
            number, size = struct.unpack_from(">II", frame)
            if number == 0 or frame[8:16] != header[16:24]:
                raise ValueError("Invalid WAL page number or generation salt")
            state = wal_checksum(page, wal_checksum(frame[:8], state, words), words)
            if state != struct.unpack_from(">II", frame, 16):
                raise ValueError("Invalid SQLite WAL frame checksum")
            end = stream.tell()
            if before_size is not None and end <= before_size:
                prefix.update(frame)
                prefix.update(page)
            if end in ends:
                if size == 0:
                    raise ValueError("The captured WAL ends with an uncommitted frame")
                commits.append(size)
        if before_digest is not None and prefix.hexdigest() != before_digest:
            raise ValueError("The later WAL does not begin with the original WAL bytes")
    return commits


def schema(db):
    return db.execute("SELECT type, name, tbl_name, sql FROM main.sqlite_schema ORDER BY type, name").fetchall()


def observation(output, writer, oracle, core, os_name, arch, *, fixtures=None):
    receipt = json.loads((output / "result.json").read_bytes())
    if (receipt["os"], receipt["arch"], receipt["writerSha256"], receipt["oracleSha256"],
            receipt["coreSha256"]) != (os_name, arch, sha256(writer), sha256(oracle), sha256(core)):
        raise ValueError("Unexpected backup executable or runtime identity")
    if [case["mode"] for case in receipt["cases"]] != ["sensitive", "insensitive"]:
        raise ValueError("Missing backup case mode")
    if fixtures is None:
        fixtures = Path(__file__).resolve().parents[3] / "rust/tests/fixtures/legacy"
    for case in receipt["cases"]:
        area = output / case["mode"]
        sql = fixtures / os_name / "sqlite" / (case["mode"] + ".sql")
        if case["fixtureSha256"] != sha256(sql):
            raise ValueError("The writer used different fixture SQL")
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(sql.read_text(encoding="utf-8"))
            expected_schema, expected_rows = schema(db), rows(db)
        # Open a copy of the initially checkpointed main file with no WAL.
        # SQLite may create or checkpoint sidecars only inside this directory.
        with TemporaryDirectory() as tmp:
            isolated = Path(tmp) / "state.db"
            shutil.copyfile(area / "original-before/state.db", isolated)
            with closing(sqlite3.connect(isolated)) as db:
                if (schema(db), rows(db)) != (expected_schema, expected_rows):
                    raise ValueError("The original main database differs from the checked-in corpus")
        commits = wal_commits(area / "original-after/state.db-wal", case["beforeSize"], case["beforeWal"])
        for sequence, phase, field in [(1, "before", "pinnedSha"), (2, "after", "laterSha")]:
            originals = area / ("original-" + phase)
            main, wal = originals / "state.db", originals / "state.db-wal"
            archive = area / "copies" / f"ifw-backup-{sequence:016x}" / "snapshot.db"
            if (sha256(main), sha256(wal), wal.stat().st_size, sha256(archive)) != (
                    case["mainSha"], case[phase + "Wal"], case[phase + "Size"], case[field]):
                raise ValueError("Backup or retained WAL files differ from the writer receipt")
            with TemporaryDirectory() as tmp:
                scratch = Path(tmp)
                shutil.copy(main, scratch / main.name)
                shutil.copy(wal, scratch / wal.name)
                with closing(sqlite3.connect(scratch / main.name)) as db:
                    if db.execute("PRAGMA page_count").fetchone() != (commits[sequence - 1],):
                        raise ValueError("Replayed page count differs from the final WAL commit")
                    if rows(db) != closed_rows(archive):
                        raise ValueError("The backup differs from the original committed WAL snapshot")
            if (sha256(main), sha256(wal), sha256(archive)) != (case["mainSha"], case[phase + "Wal"], case[field]):
                raise ValueError("The original WAL or product backup changed during readback")
    return receipt
