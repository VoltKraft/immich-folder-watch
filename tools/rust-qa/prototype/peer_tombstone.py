"""One-shot downloads across an unnamed mirror and an upload-only child on NTFS."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3
import time


HERE = Path(__file__).resolve().parent
NAME = 'remote.jpg'
ALBUMS = {'summer': 'Summer', 'winter': 'Winter'}
TARGETS = {key: f'Mirror/{title}/{NAME}' for key, title in ALBUMS.items()}
ORIGINALS = {key: b'\xff\xd8synthetic ' + key.encode() + b' original\xff\xd9' for key in ALBUMS}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(row):
    return hashlib.sha256(json.dumps(row).encode()).hexdigest()


def trial(root, worker, env, restart):
    """Use a fresh private profile and launch a new process for every scan."""
    root.mkdir(mode=0o700)
    albums = runpy.run_path(str(HERE/'duplicate_album_titles.py'))
    call = restart['worker_calls'](root, worker, env, albums['download_order'].KEY)
    profile, mirror = root/'profile', root/'Mirror'
    child = mirror/'Summer'
    child.mkdir(parents=True)
    database = profile/'active/sync-state.db'
    with albums['running_peer']() as peer:
        peer.albums = {'summer': 'Summer'}
        peer.assets = {'former': albums['photo']('summer', NAME, 'former')}
        initial, = call(profile, 'describe')
        call(profile, 'save', draft=albums['settings'](initial, child, peer, 'Summer'))
        seed, = call(profile, 'scan')
        require(seed['downloaded'] == 1 and peer.originals == ['former']
                and (child/NAME).read_bytes() == peer.assets['former']['bytes'], 'Expected the original Summer download.')
        former = root/'former.jpg'
        (child/NAME).rename(former)
        retained = restart['identity'](former)
        initial, = call(profile, 'describe')
        draft = albums['settings'](initial, mirror, peer)
        # Exclude JPEGs from upload so an early download cannot produce an unrelated upload.
        draft['sources'].append(dict(mode='uploadAll', path=str(child), extensions=['.png'], albumName='Summer'))
        call(profile, 'save', draft=draft)
        changed, = call(profile, 'describe')
        first, second = changed['sources']
        require((first['mode'], first['albumName'], Path(first['path'])) == ('sync', '', mirror)
                and (second['mode'], Path(second['path'])) == ('uploadAll', child),
                'Expected a whole-library mirror and an upload-only child.')
        peer.albums = ALBUMS.copy()
        peer.assets = {key: dict(albums['photo'](key, NAME, key), bytes=data) for key, data in ORIGINALS.items()}

        # Preserve the worker's own source and relative keys. Model the shipping
        # path-only deletion in the stopped profile with its full 120-second lifetime.
        expiry = datetime.now(timezone.utc) + timedelta(seconds=15)
        mark, expires = (t.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00') for t in (expiry - timedelta(seconds=120), expiry))
        with closing(sqlite3.connect(database)) as db, db:
            require(db.execute("UPDATE sync_entries SET asset_id=NULL,file_size=0,direction=0,status=1,"
                               "last_write_time_utc='1970-01-01T00:00:00.0000000+00:00',"
                               "last_synchronized_at_utc=?,tombstone_expires_at_utc=? "
                               "WHERE asset_id='former' AND album_name='Summer'", (mark, expires)).rowcount == 1
                    and db.execute('UPDATE sync_account_status SET last_successful_sync_utc=?', (mark,)).rowcount == 1,
                    'Expected one mapping and one account clock.')
        (old,), ((clock_id, account, clock),) = restart['rows'](database, complete=True)
        require(clock == mark and old[1] == account and Path(old[2]) == child and old[4] == NAME
                and old[6] is None and old[11:] == (1, mark, expires), 'Wrong path-only mark.')
        result = dict(workerSha256=restart['digest'](worker), markedPath=(Path(old[2])/old[4]).relative_to(root).as_posix(),
                      markedAssetId=old[6], marked=mark, expires=expires, scans=[])
        for index in range(4):
            if index == 2:
                time.sleep(max(0, (expiry - datetime.now(timezone.utc)).total_seconds()) + .1)
            peer.events.clear()
            peer.originals.clear()
            started = datetime.now(timezone.utc)
            report, = call(profile, 'scan', '--expect-revision', changed['revision'])
            finished = datetime.now(timezone.utc)
            rows, ((seq, scope, clock),) = restart['rows'](database, complete=True)
            require((seq, scope) == (clock_id, account) and restart['identity'](former) == retained
                    and not peer.mutations and [r for r in rows if r[11]] == ([old] if index < 2 else []),
                    'The account, previous original, server or deletion history changed unexpectedly.')
            saved = {}
            for row in rows:
                if row[11]:
                    continue
                key = row[6]
                require(key in ALBUMS and key not in saved and row[1] == account and Path(row[2]) == mirror
                        and row[7:9] == (ALBUMS[key], len(ORIGINALS[key])) and row[10:12] == (1, 0)
                        and row[13] is None and Path(row[4]).as_posix() == f'{ALBUMS[key]}/{NAME}',
                        'Unexpected mirror mapping.')
                saved[key] = dict(rowId=row[0], rowSha256=checksum(row), synchronized=row[12],
                                  file=restart['identity'](mirror/row[4]))
            require({p.relative_to(root).as_posix() for p in mirror.rglob('*') if p.is_file()}
                    == {TARGETS[key] for key in saved}, 'An original is missing or not mapped.')
            summary = {k: report[k] for k in ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed')}
            require(report['lastSuccessfulSync'] == clock and not report['errors'], 'Worker clock or scan error.')
            result['scans'].append(dict(started=started.isoformat(), finished=finished.isoformat(),
                                        lists=[k for event, k in peer.events if event == 'list'],
                                        originals=peer.originals.copy(), clock=clock, scan=summary,
                                        tombstonePresent=old in rows, mappings=saved))
        return result


def verify_case(case, worker, *, previous):
    mark, expiry = (datetime.fromisoformat(case[key]) for key in ('marked', 'expires'))
    require(case['workerSha256'] == worker and case['markedPath'] == TARGETS['summer']
            and case['markedAssetId'] is None and mark.tzinfo and expiry.tzinfo
            and expiry - mark == timedelta(seconds=120) and len(case['scans']) == 4,
            'Incomplete upload peer comparison.')
    prior = mark
    saved = {}
    for index, record in enumerate(case['scans']):
        start, end = (datetime.fromisoformat(record[key]) for key in ('started', 'finished'))
        expected = set(ALBUMS) if previous or index >= 2 else {'winter'}
        new = expected - saved.keys()
        # The previous worker downloaded Summer too early. On the second
        # scan the final inventory sees the active deletion and skips that
        # path, even though its mapping and original must both still exist.
        counted = set(saved)
        if previous and index == 1:
            counted.remove('summer')
        # Scan aggregates downloads but counts unchanged files only in its
        # final inventory. A readiness retry can include the new Summer file.
        unchanged = record['scan']['unchanged']
        require(type(unchanged) is int and (unchanged == len(counted)
                or (index == 2 and not previous and unchanged == len(expected))),
                f'Unexpected unchanged count {unchanged} on scan {index + 1} (previous={previous}).')
        require(start.tzinfo and end.tzinfo and prior <= start <= end and (end < expiry if index < 2 else start >= expiry)
                and record['tombstonePresent'] is (index < 2) and set(record['lists']) == {None, *ALBUMS}
                and sorted(record['originals']) == sorted(new)
                and record['scan'] == dict(uploaded=0, downloaded=len(new), unchanged=unchanged, pending=0, failed=0),
                'Unexpected upload peer scan, original request, or expiry.')
        prior = end
        mappings = record['mappings']
        require(set(mappings) == expected and all(mappings[key] == row for key, row in saved.items())
                and len({row['rowId'] for row in mappings.values()}) == len(expected)
                and len({row['file'][1] for row in mappings.values()}) == len(expected)
                and max(row['synchronized'] for row in mappings.values()) == record['clock'],
                'Changed mapping, local original, or account clock.')
        for key in new:
            row = mappings[key]
            device, inode, links, size, digest = row['file']
            require(all(type(n) is int and n > 0 for n in (row['rowId'], device, inode)) and links == 1
                    and size == len(ORIGINALS[key]) and digest == hashlib.sha256(ORIGINALS[key]).hexdigest()
                    and re.fullmatch('[a-f0-9]{64}', row['rowSha256'])
                    and start <= datetime.fromisoformat(row['synchronized']) <= end,
                    'Unexpected upload peer mapping or file identity.')
        saved = mappings
