"""Read a quiescent clock race generation without opening the writers' original files."""
from contextlib import closing
import shutil
import sqlite3
import struct
import subprocess

from evidence import sha256, write_json
from product_backup import wal_checksum, wal_commits
from product_initialization import ROOT, standalone


MEMBERS = ("state.db", "state.db-wal", "state.db-shm", "state.db-journal")


def family(directory):
    return {name: sha256(directory / name) for name in MEMBERS if (directory / name).exists()}


def copy_family(original, target, hashes):
    target.mkdir(mode=0o700)
    for name, digest in hashes.items():
        path = target / name
        shutil.copyfile(original / name, path)
        if sha256(path) != digest:
            raise ValueError("Clock generation changed while making a private copy")
    return target / "state.db"


def validate_index(original):
    wal = original / "state.db-wal"
    pages, = wal_commits(wal)
    with wal.open("rb") as handle:
        header = handle.read(32)
        page_size = int.from_bytes(header[8:12], "big")
        frame_size = 24 + page_size
        frames = (wal.stat().st_size - 32) // frame_size
        handle.seek(32 + (frames - 1) * frame_size + 16)
        frame_checksum = struct.unpack(">II", handle.read(8))
    with (original / "state.db").open("rb") as main:
        main_header = main.read(100)
    main_page = int.from_bytes(main_header[16:18], "big")
    shm = original / "state.db-shm"
    with shm.open("rb") as handle:
        index = handle.read(100)
    words = struct.Struct("=II")
    if (len(main_header) != 100 or main_header[:16] != b"SQLite format 3\0" or main_header[18:20] != b"\x02\x02"
            or (65536 if main_page == 1 else main_page) != page_size or shm.stat().st_size % 32768
            or len(index) != 100 or index[:48] != index[48:96] or struct.unpack_from("=I", index)[0] != 3007000
            or index[12] != 1 or index[13] != (header[3] & 1)
            or struct.unpack_from("=H", index, 14)[0] != (1 if page_size == 65536 else page_size)
            or words.unpack_from(index, 16) != (frames, pages) or words.unpack_from(index, 24) != frame_checksum
            or index[32:40] != header[16:24] or words.unpack_from(index, 40) != wal_checksum(index[:40], (0, 0), words)
            or struct.unpack_from("=I", index, 96)[0] > frames):
        raise ValueError("The clock WAL index, database and final committed frame disagree")
    return pages, frames


def compare_live_index(original, rebuilt, frames):
    # SQLite WAL-index pages contain 4096 page numbers and 8192 hash slots.
    # The first page reserves 136 bytes for the duplicated header and locks.
    # Unused slots may retain old generation data.
    with original.open("rb") as first, rebuilt.open("rb") as second:
        skip = 136
        while frames:
            a, b = first.read(32768), second.read(32768)
            count = min(frames, (16384 - skip) // 4)
            end = skip + count * 4
            if len(a) != 32768 or len(b) != 32768 or a[skip:end] != b[skip:end]:
                raise ValueError("Original WAL-index page numbers disagree with the recovered generation")
            def active(data):
                return {i: slot for i, (slot,) in enumerate(struct.iter_unpack("=H", data[16384:]))
                        if 0 < slot <= count}
            if active(a) != active(b):
                raise ValueError("Original WAL-index lookup differs from the recovered generation")
            frames -= count
            skip = 0


def finish_race(original, area, commands, env, verify, read_result, ticks):
    members = family(original)
    source = original / "state.db"
    if set(members) == {"state.db"}:
        verify(source)
        return source, None

    # Both native processes have exited. Preserve their exact DB, WAL and SHM
    # even if validation fails. SQLite may recover or checkpoint only duplicates.
    write_json(original / "original-files.json", members)
    if set(members) != {"state.db", "state.db-wal", "state.db-shm"}:
        raise ValueError("Incomplete or unexpected files after the shipping WAL clock race")
    pages, frames = validate_index(original)
    evidence = area / "race-recovery"
    evidence.mkdir(mode=0o700)
    # Rebuild the transient index from the complete WAL in an independent copy.
    rebuilt = copy_family(original, evidence / "rebuilt", {k: v for k, v in members.items() if k != "state.db-shm"})
    committed = evidence / "committed.db"
    with closing(sqlite3.connect(rebuilt)) as db, closing(sqlite3.connect(committed)) as snapshot:
        if db.execute("PRAGMA journal_mode").fetchone() != ("wal",) or db.execute("PRAGMA page_count").fetchone() != (pages,):
            raise ValueError("Private WAL replay did not recover the final committed page count")
        db.backup(snapshot)
        compare_live_index(original / "state.db-shm", rebuilt.with_name("state.db-shm"), frames)
    verify(committed)

    observations = {}
    for engine, command in commands.items():
        copy = copy_family(original, evidence / engine, members)
        work = copy.parent
        shutil.copyfile(original / "qa.marker", work / "qa.marker")
        write_json(work / "read.json", [{"scope": "qa-race"}])
        out = work / "read.out.json"
        with out.open("xb") as stdout, (work / "read.log").open("xb") as stderr:
            subprocess.run([*command, work, "read"], cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                           check=True, timeout=60)
        if read_result(out, engine) != [ticks]:
            raise ValueError("A native reader missed the committed transfer clock")
        verify(copy)
        observations[engine] = sha256(out)

    closed = copy_family(original, evidence / "checkpoint", members)
    with closing(sqlite3.connect(closed)) as db:
        checkpoint = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    if checkpoint != (0, 0, 0):
        raise ValueError("Unable to checkpoint the private clock generation")
    verify(standalone(closed))
    if family(original) != members:
        raise ValueError("Original clock database or sidecars changed during readback")
    return closed, {"originalFiles": members, "committed": sha256(committed), "checkpoint": sha256(closed),
                    "nativeReads": observations, "checkpointResult": list(checkpoint)}
