"""Reopen an authentic pre-digest import receipt on offline NTFS before its first Rust scan."""
from contextlib import closing
import json
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess

TRIAL = runpy.run_path(str(Path(__file__).with_name('import_trial.py')))
DISC, WORKER, SOURCE, DEST, LOCAL = (TRIAL[k] for k in ('DISC','WORKER','SOURCE','DEST','LOCAL'))
CLAIM = LOCAL/'immich-folder-watch-imports/installed-profile-v1.json'
DEFAULT = LOCAL/'immich-folder-watch-prototype'
DB = 'sync-state.db'


def files(directory):
    return {f.name:[f.stat().st_ino,TRIAL['digest'](f)] for f in directory.iterdir() if f.is_file()}


def worker(exe, *args, success=True):
    child = subprocess.run([exe,*args],capture_output=True,timeout=35)
    assert TRIAL['FIXTURE']['KEY'].encode() not in child.stdout + child.stderr
    result = json.loads(child.stdout if child.returncode == 0 else child.stderr)
    assert (child.returncode == 0) == success, (args,result.get('error'))
    return result


def trial(seed):
    old = DISC/'old'/WORKER.name
    assert TRIAL['digest'](old) == 'd6d278e57cf811096d680cdd14eb248655c977686a9b9e9d26973b5055d37a71'
    assert not any(p.exists() for p in (CLAIM,DEST,DEFAULT))
    package = TRIAL['unpack_package']()
    before = worker(old,'--profile',DEST,'import-legacy',SOURCE)
    record = json.loads(CLAIM.read_bytes())
    assert before['alreadyImported'] is False and before['importedProfile'] == record and 'stagedDatabase' not in record
    claim = TRIAL['digest'](CLAIM)
    assert claim == TRIAL['digest'](DEST/'legacy-import.json')
    staged = DEST.parent/record['stagingName']
    assert staged.parent == DEST.parent and not staged.exists()
    dir_id = DEST.stat().st_ino
    DEST.rename(staged)
    active = staged/'active'
    originals = files(active)
    assert all(originals[name][1] == seed['files'][name][1] for name in ('config.yaml',DB))
    assert not any(name.startswith(DB+'-') for name in originals)
    assert staged.stat().st_ino == dir_id and TRIAL['rows'](active,stopped=True) == seed['before']
    offer = worker(WORKER,'select-profile','--offer-import')['importOffer']
    assert offer['resume'] and offer['destination'] == str(DEST) and offer['source'] == str(SOURCE)
    args = ('--profile',DEST,'import-legacy',SOURCE)

    def reject():
        stage_files = files(active)
        discovered = worker(WORKER,'select-profile','--offer-import',success=False)
        stale = worker(WORKER,*args,'--expect-offer',offer['token'],success=False)
        direct = worker(WORKER,*args,success=False)
        for refusal in (discovered,stale,direct):
            assert 'older staged import lacks a database checksum' in refusal['error']
            assert str(staged) in refusal['error'] and str(CLAIM) in refusal['error']
        assert not DEST.exists() and not DEFAULT.exists() and staged.stat().st_ino == dir_id
        assert files(active) == stage_files and TRIAL['digest'](CLAIM) == claim
        assert TRIAL['fingerprints']() == seed['files']
        return dict(files=stage_files,discovery=discovered['error'],confirmation=stale['error'],manual=direct['error'])

    held = DEST.parent/'original-before-any-rust-scan.db'
    assert not held.exists()
    db = active/DB
    db.rename(held)
    shutil.copyfile(held,db)
    with closing(sqlite3.connect(db)) as cx:
        assert cx.execute("UPDATE sync_entries SET asset_id='substituted-asset'").rowcount == 1
        cx.commit()
    assert TRIAL['rows'](active,stopped=True)['sync_entries'][0]['asset_id'] == 'substituted-asset'
    assert TRIAL['digest'](db) != originals[DB][1]
    changed = reject()
    db.rename(DEST.parent/'rejected-substituted-database.db')

    shutil.copyfile(held,db)
    with closing(sqlite3.connect(db)) as cx:
        assert cx.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
        cx.execute('PRAGMA wal_autocheckpoint=0')
        assert cx.execute("UPDATE sync_entries SET asset_id='wal-only-asset'").rowcount == 1
        cx.commit()
        assert (active/(DB+'-wal')).stat().st_size > 32 and (active/(DB+'-shm')).is_file()
        assert TRIAL['digest'](db) == originals[DB][1]
        wal = reject()
    db.rename(DEST.parent/'rejected-advanced-database.db')
    held.rename(db)
    assert files(active) == originals
    offer = worker(WORKER,'select-profile','--offer-import')['importOffer']
    assert offer['resume'] and offer['destination'] == str(DEST)
    restored = worker(WORKER,*args,'--expect-offer',offer['token'])
    assert restored['alreadyImported'] and restored['importedProfile'] == record and restored['selection'] == claim
    assert not staged.exists() and DEST.stat().st_ino == dir_id and not DEFAULT.exists()
    assert TRIAL['digest'](CLAIM) == TRIAL['digest'](DEST/'legacy-import.json') == claim
    assert files(DEST/'active') == originals and TRIAL['rows'](DEST/'active',stopped=True) == seed['before']
    assert TRIAL['fingerprints']() == seed['files']
    return dict(packageSha256=package['sha256'],guiSha256=TRIAL['digest'](WORKER.with_name(TRIAL['WINDOWS']['GUI'])),
                workerSha256=TRIAL['digest'](WORKER),oldWorkerSha256=TRIAL['digest'](old),claim=record,claimSha256=claim,
                destination=str(DEST),stagingDirectoryId=dir_id,originals=originals,donorFiles=TRIAL['fingerprints'](),
                wrongDatabase=changed,activeWal=wal,recovered=restored['selection'],rows=seed['before'])
