"""Follow existing Immich assets when their saved chooser path changes to its direct host folder."""
from contextlib import closing
import fcntl
import json
from pathlib import Path
import sqlite3

from gnome_named_mirror import observe_transfers, publish
from gnome_trial import APP, OUT, REF, command, desktop, files_at, installed_worker, sha
from immich_server import Peer, PERMISSIONS, create_api_keys, png
from repair_portal import edit_existing


def mappings(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as sql:
        sql.row_factory = sqlite3.Row
        return [dict(row) for row in sql.execute("""
            SELECT rowid, source_path, relative_path, asset_id, album_name, file_size, direction,
                   status, last_write_time_utc, last_synchronized_at_utc
            FROM sync_entries ORDER BY rowid
        """)]


def interrupted_save(active, db, baseline, media):
    """Make Save stop after exchanging the YAML, then retry with a different directory first."""
    config = active/'config.yaml'
    receipt = active/'settings-save.receipt'
    assert not receipt.exists()
    draft = installed_worker('describe')
    assert draft['sources'] == [baseline]
    draft['sources'] = [dict(baseline, path=str(media))]
    before = sha(config)

    def history():
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as sql:
            sql.row_factory = sqlite3.Row
            entries = [dict(row) for row in sql.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
            clocks = [dict(row) for row in sql.execute('SELECT rowid, * FROM sync_account_status ORDER BY rowid')]
            return entries, clocks

    original, clock = history()
    assert original and clock and all(row['source_key'] == row['source_path'] == baseline['path'] for row in original)
    declined = []
    for label, proposal in (
        ('extra-separator', dict(baseline, path=str(media)+'/')),
        ('changed-mode', dict(baseline, path=str(media), mode='uploadNew')),
    ):
        try:
            installed_worker('save', dict(draft, sources=[proposal]))
        except RuntimeError:
            declined.append(label)
        else:
            raise AssertionError(f'Unexpected path change for {label}')
        assert sha(config) == before and not receipt.exists()
        assert history() == (original, clock) and installed_worker('describe')['sources'] == [baseline]
    with closing(sqlite3.connect(db.as_uri()+'?mode=rw', uri=True)) as lock:
        lock.execute('BEGIN IMMEDIATE')
        try:
            installed_worker('save', draft)
        except RuntimeError:
            pass
        else:
            raise AssertionError('The path change was accepted under a competing SQLite writer')
        assert sha(config) != before and history() == (original, clock)
        marker = sha(receipt)
        assert json.loads(receipt.read_bytes())['format'] == 'ifw-prototype-settings-v3'
        lock.rollback()

    held = media.with_name(media.name + '-held')
    assert not held.exists()
    media.rename(held)
    try:
        media.mkdir()
        try:
            installed_worker('describe')
        except RuntimeError:
            pass
        else:
            raise AssertionError('A replacement directory was accepted on restart')
        assert sha(receipt) == marker and history() == (original, clock)
    finally:
        media.rmdir()
        held.rename(media)
    assert installed_worker('describe')['sources'] == draft['sources']
    assert not receipt.exists()
    expected = [dict(row, source_key=str(media), source_path=str(media)) for row in original]
    assert history() == (expected, clock)
    assert installed_worker('describe')['sources'] == draft['sources'] and history() == (expected, clock)
    return dict(rows=len(original), markerSha256=marker, declined=declined, heldWriter=True, replacementRefused=True,
                accountUnchanged=True, reopens=2)


def trial(report, ip, grant, media):
    pins = json.loads((OUT/'inputs.json').read_text())
    mode = pins['checkPortalHistory']
    assert mode in ('uploadAll', 'sync') and pins['patchedDocuments'] == sha(Path('/usr/libexec/xdg-document-portal'))
    profile = Path.home()/'.var/app'/APP/'data/immich-folder-watch-prototype'
    active = profile/'active'
    db = active/'sync-state.db'
    report.update(profile=str(profile), folderMode=mode, documentsBinary=pins['patchedDocuments'], phases={}, sessions=[])
    target = media/'camera.png'
    target.write_bytes(png())
    with (grant/target.name).open('rb') as original:
        fcntl.flock(original, fcntl.LOCK_SH | fcntl.LOCK_NB)
        assert original.read() == target.read_bytes()
    def access():
        return command(['flatpak', '--user', 'info', '--file-access='+str(media), REF])
    assert access() == 'hidden'
    api = Peer(ip)
    token, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key': key}
    report['immichVersion'] = api.call('GET', '/server/version', headers=auth)
    album = api.call('POST', '/albums', {'albumName': 'Existing portal uploads'}, auth)
    source = {'path':str(grant), 'mode':mode, 'albumName':album['albumName'], 'extensions':['.png']}
    originals = {target.name: sha(target)}
    if mode == 'sync':
        donor = Path.home()/'remote.png'
        donor.write_bytes(png())
        report['publishedAsset'] = publish(api, token, album['id'], donor)
        originals[donor.name] = sha(donor)

    def has_rows(names, root):
        rows = mappings(db)
        return all(any(r['relative_path'] == name and r['source_path'] == str(root) and r['status'] == 0
                       for r in rows) for name in names)

    def files():
        return {p.name:dict(inode=p.stat().st_ino, size=p.stat().st_size, sha256=sha(p)) for p in media.iterdir() if p.is_file()}

    def member_ids():
        result = api.call('POST', '/search/metadata', {'albumIds':[album['id']], 'page':1, 'size':100}, auth)['assets']
        assert not result.get('nextPage')
        return sorted(asset['id'] for asset in result['items'])

    def snapshot(name, transfers):
        phase = {'rows':mappings(db), 'files':files(), 'transferCount':len(transfers),
                 'albumIds':member_ids(), 'databaseInode':db.stat().st_ino}
        report['phases'][name] = phase
        report['transfers'] = list(transfers)
        return phase

    with observe_transfers(api) as (url, transfers, reads):
        draft = installed_worker('describe')
        draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1, sources=[source])
        installed_worker('save', draft)
        baseline, = installed_worker('describe')['sources']
        def session(name, ready, action=None):
            report['sessions'].append(desktop(name, report['first'], ready, profile, transfers, after_map=action))
            return snapshot(name, transfers)

        initial = session('initial-grant', lambda: has_rows(originals, grant))
        original_ids = {row['relative_path']:row['asset_id'] for row in initial['rows']}
        assert set(original_ids) == set(originals) and sorted(original_ids.values()) == initial['albumIds']
        assert {k:v['sha256'] for k,v in initial['files'].items()} == originals
        assert [(t['name'], t['id']) for t in transfers if t['method']=='POST'] == [(target.name, original_ids[target.name])]
        if mode == 'sync':
            assert report['publishedAsset'] == original_ids['remote.png']
        command(['flatpak','override','--user','--filesystem='+str(media),APP])
        assert access() == 'read-write'
        # Force a whole live scan from the grant even though its host spelling is already accessible.
        before_edit = media/'before-edit.png'
        before_edit.write_bytes(png())
        same = session('same-grant-control', lambda: has_rows([before_edit.name], grant))
        retained = [r for r in same['rows'] if r['relative_path'] in originals]
        assert retained == initial['rows']
        assert not any(t['id'] in original_ids.values() and t['method']=='POST' for t in transfers[initial['transferCount']:])
        with_originals = {row['relative_path']:row for row in same['rows']}
        tracked_ids = {row['asset_id'] for row in same['rows']}
        after_edit = media/'after-edit.png'
        def change():
            edit_existing(report, media, grant, baseline, active/'config.yaml', False, None)
            assert installed_worker('describe')['sources'] == [dict(baseline, path=str(media))]
            after_edit.write_bytes(png())
        if pins['interruptPortalSave']:
            report['interruption'] = interrupted_save(active, db, baseline, media)
            after_edit.write_bytes(png())
            changed = session('changed-to-direct', lambda: has_rows([after_edit.name], media))
        else:
            changed = session('changed-to-direct', lambda: has_rows([after_edit.name], media), change)
        reopened_probe = media/'after-reopen.png'
        reopened_probe.write_bytes(png())
        reopened = session('direct-reopened', lambda: has_rows([reopened_probe.name], media))
        assert installed_worker('describe')['sources'] == [dict(baseline, path=str(media))]
        assert all(p['databaseInode']==initial['databaseInode'] for p in (same,changed,reopened))
        summary = {}
        for name, old in with_originals.items():
            current = [r for r in reopened['rows'] if r['relative_path']==name]
            assert reopened['files'][name] == same['files'][name]
            original = api.call('GET','/assets/'+old['asset_id']+'/original',headers=auth,raw=True)
            assert original == (media/name).read_bytes() and old['asset_id'] in reopened['albumIds']
            records = [t for t in transfers[same['transferCount']:] if t['method']=='POST' and t['sha256']==sha(media/name)]
            summary[name] = dict(oldRow=old['rowid'], activeRows=[r['rowid'] for r in current if r['status']==0],
                                 sourcePaths=[r['source_path'] for r in current], sentAgain=len(records))
        latest_ids = {r['asset_id'] for r in reopened['rows'] if r['status']==0}
        assert latest_ids==set(reopened['albumIds']) and tracked_ids<=latest_ids
        inventory = api.call('POST', '/search/metadata', {'page':1, 'size':100}, auth)['assets']
        assert not inventory.get('nextPage') and latest_ids=={item['id'] for item in inventory['items']}
        report.update(albumId=album['id'], originals=summary, inventoryReads=len(reads), finalProfile=files_at(profile),
                      mappedPathRetained=all(item['activeRows']==[item['oldRow']] and item['sentAgain']==0
                                             and item['sourcePaths']==[str(media)] for item in summary.values()))
