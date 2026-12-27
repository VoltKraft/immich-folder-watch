"""Verify a second Linux profile import when the latest .NET rows exist only in the WAL."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile


TABLES = ('sync_entries', 'sync_account_status', 'sync_timestamp_repairs', 'owned_albums')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def family(directory):
    return {p.name: (p.stat().st_ino, sha(p)) for p in directory.iterdir() if p.is_file()}


def stopped_rows(database):
    with tempfile.TemporaryDirectory() as work:
        for ending in ('', '-wal', '-shm'):
            member = database.with_name(database.name + ending)
            if member.exists():
                shutil.copyfile(member, Path(work) / member.name)
        with closing(sqlite3.connect(Path(work) / database.name)) as conn:
            assert conn.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            return {t: conn.execute(f'SELECT rowid, * FROM {t} ORDER BY rowid').fetchall() for t in TABLES}


def change_wal(database, generation):
    # Exit the writer immediately after COMMIT so sqlite3_close cannot checkpoint the WAL.
    pid = os.fork()
    if pid == 0:
        try:
            conn = sqlite3.connect(database)
            conn.execute('PRAGMA wal_autocheckpoint=0')
            stamp = f'2026-03-01T12:00:00.000000{generation}+00:00'
            conn.execute('UPDATE owned_albums SET album_id=? WHERE rowid=1', (f'album-{generation}',))
            conn.execute('UPDATE sync_account_status SET last_successful_sync_utc=? WHERE rowid=1', (stamp,))
            conn.execute('UPDATE sync_entries SET asset_id=? WHERE rowid=1', (f'returned-{generation}',))
            value, = conn.execute('SELECT repair_json FROM sync_timestamp_repairs WHERE rowid=1').fetchone()
            repair = dict(json.loads(value), LastWriteTimeUtc=stamp)
            conn.execute('UPDATE sync_timestamp_repairs SET repair_json=? WHERE rowid=1', (json.dumps(repair),))
            conn.commit()
        except BaseException:
            os._exit(1)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    assert os.waitstatus_to_exitcode(status) == 0, 'WAL writer failed'


def trial(home, worker, fixture):
    env = dict(os.environ, HOME=str(home))
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                'FLATPAK_CONFIG_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR'):
        directory = home / key.lower()
        directory.mkdir(mode=0o700)
        env[key] = str(directory)
        if key == "FLATPAK_SYSTEM_DIR":
            subprocess.run(["ostree", f"--repo={directory}/repo", "init", "--mode=bare-user-only"], check=True)
    donor = home / '.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    (donor / 'config.yaml').write_text('{}\n', encoding='utf-8')
    db = donor / 'sync-state.db'
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(fixture.read_text(encoding='utf-8'))
        assert conn.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)

    def run(*args, expected=0):
        result = subprocess.run([worker, *args], env=env, capture_output=True, timeout=30)
        assert result.returncode == expected, (args, result.stderr)
        return json.loads(result.stderr if expected else result.stdout)

    def offer():
        return run('select-profile', '--offer-import')['importOffer']

    def confirm(proposal, expected=0):
        return run('--profile', proposal['destination'], 'import-legacy', donor,
                   '--expect-offer', proposal['token'], expected=expected)

    base = sha(db)
    original = stopped_rows(db)
    assert all(original.values())
    first = offer()
    confirm(first)
    prior = Path(first['destination']) / 'active/sync-state.db'
    assert stopped_rows(prior) == original
    change_wal(db, 1)
    stale = offer()
    change_wal(db, 2)
    donor_files = family(donor)
    assert db.name + '-shm' in donor_files and sha(db) == base
    refusal = confirm(stale, expected=1)['error']
    assert 'source or destination changed' in refusal and not Path(stale['destination']).exists()
    assert family(donor) == donor_files
    current = offer()
    assert current['previousDestination'] == first['destination'] and current['token'] != stale['token']
    expected = stopped_rows(db)
    assert all(expected[t] != original[t] for t in TABLES)
    accepted = confirm(current)
    assert run('select-profile')['selection'] == accepted['selection']
    assert stopped_rows(Path(current['destination']) / 'active/sync-state.db') == expected
    assert stopped_rows(prior) == original and family(donor) == donor_files
    return dict(workerSha256=sha(worker), fixtureSha256=sha(fixture), unchangedDonorDatabaseSha256=base,
                walSha256=donor_files[db.name + '-wal'][1], confirmedAccountTime=expected['sync_account_status'][0][-1],
                tables={t: len(expected[t]) for t in TABLES}, staleOfferRefusal=refusal,
                originalRustCopyPreserved=True, allRowsAndRowIdsEqual=True, donorFamilyUnchanged=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('fixture', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home:
        print(json.dumps(trial(Path(home), args.worker.resolve(strict=True), args.fixture.resolve(strict=True)), indent=2))
