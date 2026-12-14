"""Replay the portable active-source history checks and validate their guest reports."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import stat
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
HISTORIES = {
    'boundary': (100_001, ()),
    'wide': (99_999, ('--wide',)),
    'large': (320_000, ('--large',)),
}
GUARDS = {'guards': (513, ()), 'filter': (100_001, ('--large-filter',))}
UPLOAD = '8a4623aa0478850c56548be91ddb96e4f6ccb1789064ff3a5777940792c0b014'
DOWNLOAD = '6451bd60a1becd1a464ec76f3e404718e7c452c794cb28c095d7703c39cb01c8'
ORDERS = (['Summer', 'Winter'], ['Winter', 'Summer'])
TOMBSTONE_CASES = [(scope, order) for scope in ('asset', 'nested', 'separate') for order in ORDERS]


def exercise(area, worker, env, reports, errors):
    """Keep all five trial directories, profiles and JSON files inside the private NTFS area."""
    for name, (_, options) in (HISTORIES | GUARDS).items():
        script = HERE/('large_active_history.py' if name in HISTORIES else 'active_history_guards.py')
        output = area/f'active-history-{name}.json'
        command = [sys.executable, '-X', 'utf8', '-IB', script, worker, '--temp-root', area,
                   '--output', output, *options]
        try:
            result = subprocess.run(command, cwd=area, env=env, encoding='utf-8', capture_output=True, timeout=480)
            if result.returncode:
                errors['activeHistory.'+name] = dict(exit=result.returncode, log=result.stderr[-1500:])
            else:
                reports[name] = json.loads(output.read_bytes())
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            errors['activeHistory.'+name] = str(error)[-1500:]


def check_scan(scan, *, upload=0, download=0, unchanged=None, error=None):
    if (scan['uploaded'] != upload or scan['downloaded'] != download or scan['pending'] != 0
            or scan['failed'] != int(error is not None)
            or (unchanged is not None and scan['unchanged'] != unchanged)
            or (error is None and scan['errors'])
            or (error is not None and error not in str(scan['errors']))):
        raise ValueError('Unexpected active history scan or diagnostic.')


def verify_progress(progress, timings):
    """Validate compact peer and backup observations independently of transfer receipts."""
    if not isinstance(progress, dict) or set(progress) != set(timings):
        raise ValueError('Missing active history scan progress.')
    for stage, record in progress.items():
        limit = timings[stage] // 1_000_000
        requests, backup = record['requests'], record['backup']
        expected = {'api', 'albums', 'search'}
        if stage == 'firstScan':
            expected.add('upload')
        if (set(record) != {'requests', 'backup'} or set(requests) != expected
                or not {'samples', 'errors'} <= set(backup) <= {'samples', 'errors', 'partial', 'snapshot', 'manifest'}
                or type(backup['samples']) is not int or backup['samples'] <= 0
                or type(backup['errors']) is not int or not 0 <= backup['errors'] <= backup['samples']):
            raise ValueError('Incomplete active history observations.')
        for event in requests.values():
            if (set(event) != {'firstMs', 'lastMs', 'count'} or any(type(v) is not int for v in event.values())
                    or not 0 <= event['firstMs'] <= event['lastMs'] <= limit or event['count'] < 1):
                raise ValueError('Invalid active history request timings.')
        api = requests['api']
        if (sum(item['count'] for key, item in requests.items() if key != 'api') > api['count']
                or any(item['firstMs'] < api['firstMs'] or item['lastMs'] > api['lastMs']
                       for item in requests.values())
                or stage == 'firstScan' and requests['upload']['count'] != 1):
            raise ValueError('Inconsistent active history request counts or times.')
        for key in set(backup) - {'samples', 'errors'}:
            event = backup[key]
            if (set(event) != {'firstMs', 'peakMs', 'bytes'} or any(type(v) is not int for v in event.values())
                    or not 0 <= event['firstMs'] <= event['peakMs'] <= limit or event['bytes'] < 0):
                raise ValueError('Invalid active history backup observation.')


def verify_history(row, name, count, revision):
    if (row['sourceRevision'] != revision or row['previous'] is not False or row['historyPreserved'] is not True
            or row['historyRows'] != count or not re.fullmatch('[a-f0-9]{64}', row['historySha256'])
            or not 0 < row['historyTextBytes'] < row['databaseBytes']
            or (name == 'wide' and row['historyTextBytes'] <= 64*1024**2)
            or (name == 'large' and row['databaseBytes'] <= 128*1024**2)
            or row['uploadSha256'] != UPLOAD or row['downloadSha256'] != DOWNLOAD
            or row['selectedIds'] != ['local-id', 'remote-id']
            or row['clock'] != row['download']['lastSuccessfulSync']
            or row['clock'] != row['reopened']['lastSuccessfulSync']
            or datetime.fromisoformat(row['clock']).tzinfo is None):
        raise ValueError('Different active history, transfer or clock in ' + name)
    timings = row.get('scanElapsedNs')
    if (not isinstance(timings, dict) or set(timings) != {'firstScan', 'download', 'reopened'}
            or any(type(t) is not int or t <= 0 for t in timings.values())):
        raise ValueError('Missing or inconsistent active history timings in ' + name)
    if 'scanProgress' in row:  # Older observer DVDs reported only the elapsed times.
        verify_progress(row['scanProgress'], timings)
    check_scan(row['firstScan'], upload=1)
    check_scan(row['download'], download=1)
    check_scan(row['reopened'], unchanged=2)


def verify_guards(row, name, count, worker):
    cases = row['results']
    expected = {'filter_change'} if name == 'filter' else {'tombstone', 'duplicate', 'malformed', 'filter_change'}
    if row['seedSha256'] != worker or row['excludedRows'] != count or set(cases) != expected:
        raise ValueError('Missing active history guard or different seed.')
    for case, record in cases.items():
        if (record['deletes'] or record['uploads'] != int(case in ('duplicate', 'malformed'))
                or record['originals'] != ([] if case == 'duplicate' else ['remote-id'])):
            raise ValueError('Unexpected active history original or deletion in ' + case)
    edit = cases['filter_change']
    if (edit['historyRows'] != count or not re.fullmatch('[a-f0-9]{64}', edit['historySha256'])
            or edit['membershipGenerations'] != [1, 2, 3] or edit['staleReceipt'] is not False
            or edit['originalMembershipRestored'] is not True):
        raise ValueError('Missing active history filter change or membership proof.')
    check_scan(edit['excluded'], unchanged=0)
    check_scan(edit['restored'], unchanged=1)
    if name == 'filter':
        return
    tombstone = cases['tombstone']
    if len(tombstone['heldScans']) != 2:
        raise ValueError('Missing active history tombstone restart.')
    for scan in tombstone['heldScans']:
        check_scan(scan)
    check_scan(tombstone['afterExpiry'], download=1)
    check_scan(tombstone['restarted'], unchanged=1)
    duplicate = cases['duplicate']
    check_scan(duplicate['watched'], unchanged=1)
    for stage in ('refused', 'restarted'):
        check_scan(duplicate[stage], error='make local deletion ambiguous')
    malformed = cases['malformed']
    check_scan(malformed['refused'], error='invalid stored value in last_write_time_utc')
    check_scan(malformed['recovered'], upload=1, download=1)
    check_scan(malformed['restarted'], unchanged=2)


def verify(reports, worker, revision, *, account_tombstones=False):
    """Bind the raw COM1 reports to the selected worker and to each distinct workload."""
    expected = HISTORIES.keys() | GUARDS.keys()
    if account_tombstones:
        expected.add('accountTombstones')
    if set(reports) != expected:
        raise ValueError('Missing or unexpected active history results.')
    for name, row in reports.items():
        if row['workerSha256'] != worker:
            raise ValueError('Different active history worker.')
        if name in HISTORIES:
            verify_history(row, name, HISTORIES[name][0], revision)
        elif name == 'accountTombstones':
            verify_account_tombstones(row)
        else:
            verify_guards(row, name, GUARDS[name][0], worker)


def _account_case(root, worker, env, restart, donor, destination, created, peer, albums, original, scope, order):
    """Confirm a stopped donor and then launch four independent ordinary scans."""
    require = restart['require']
    call = restart['worker_calls'](root, worker, env, albums['download_order'].KEY)
    roots = {'Summer': root/'Summer', 'Winter': root/('Summer/Winter' if scope == 'nested' else 'Winter')}
    seed, source, target = root/'seed', roots['Summer']/'remote.jpg', roots['Winter']/'remote.jpg'
    for folder in roots.values():
        folder.mkdir(mode=0o700)
    peer.albums = {'summer': 'Summer', 'winter': 'Winter'}
    peer.assets = {'remote-id': dict(albums['photo']('summer', source.name, 'remote-id'), bytes=original)}
    initial, = call(seed, 'describe')
    draft = albums['settings'](initial, source.parent, peer)
    draft['sources'] = [dict(mode='sync', path=str(roots[title]), albumName=title, extensions=['.jpg'])
                        for title in order]
    call(seed, 'save', draft=draft)
    first, = call(seed, 'scan')
    check_scan(first, download=1)
    require(source.read_bytes() == original and peer.originals == ['remote-id'] and not target.exists(),
            'Expected the original exclusively in Summer.')
    former = root/'former.jpg'
    source.rename(former)
    retained = restart['identity'](former)
    peer.assets['remote-id']['album'] = 'winter'

    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    restart['_copy_seed'](seed, root, donor)
    # Start near the end of the .NET interval and let the guest clock cross it naturally.
    expiry = datetime.now(timezone.utc) + timedelta(seconds=15)
    mark, expires = (t.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00') for t in (expiry - timedelta(seconds=120), expiry))
    with closing(sqlite3.connect(donor/'sync-state.db')) as db, db:
        require(db.execute("UPDATE sync_entries SET status=1,last_synchronized_at_utc=?,tombstone_expires_at_utc=? "
                           "WHERE album_name='Summer' AND asset_id='remote-id'", (mark, expires)).rowcount == 1
                and db.execute('UPDATE sync_account_status SET last_successful_sync_utc=?', (mark,)).rowcount == 1,
                'Expected one source mapping and account clock.')
        if scope != 'asset':
            # A local delete can precede knowledge of the asset ID and file fingerprint.
            relative = str(Path('Winter')/source.name)
            require(db.execute("UPDATE sync_entries SET relative_path=?,relative_path_key="
                               "CASE WHEN relative_path_key=upper(relative_path) THEN upper(?) ELSE ? END,"
                               "asset_id=NULL,file_size=0,last_write_time_utc=?,direction=0 WHERE status=1",
                               (relative, relative, relative, '1970-01-01T00:00:00.0000000+00:00')).rowcount == 1,
                    'Expected one path-only tombstone.')
    saved = restart['inventory'](donor, ('config.yaml', 'sync-state.db'), modified=True)
    before = restart['rows'](donor/'sync-state.db', complete=True)
    (old,), ((_, account, clock),) = before
    held = Path(old[2])/old[4]
    require(clock == mark and old[1] == account and Path(old[2]) == source.parent and held.name == target.name
            and (held == target) == (scope == 'nested') and old[7] == 'Summer'
            and old[6] == ('remote-id' if scope == 'asset' else None) and old[11:] == (1, mark, expires),
            'Wrong synthetic deletion or account.')
    selection, = call(None, 'select-profile', '--offer-import')
    offer = selection['importOffer']
    require(Path(offer['source']) == donor and Path(offer['destination']) == destination and offer['token']
            and not offer.get('resume') and not os.path.lexists(destination), 'Expected a fresh import offer.')
    imported, = call(destination, 'import-legacy', donor, '--expect-offer', offer['token'])
    info = destination.lstat()
    receipt = imported['importedProfile']
    require(imported['alreadyImported'] is False and Path(receipt['destination']) == destination
            and Path(receipt['source']) == donor and stat.S_ISDIR(info.st_mode)
            and info.st_ino and destination.resolve(strict=True) == destination, 'Different import destination.')
    created[destination] = info
    database = destination/'active/sync-state.db'
    current, = call(None, 'describe')
    require([s['albumName'] for s in current['sources']] == order and restart['rows'](database, complete=True) == before,
            'The selected import changed the source order or initial rows.')

    scans = []
    for index in range(4):
        if index == 2:
            time.sleep(max(0, (expiry - datetime.now(timezone.utc)).total_seconds()) + .1)
        peer.events.clear()
        peer.originals.clear()
        started = datetime.now(timezone.utc)
        scan, = call(None, 'scan')
        finished = datetime.now(timezone.utc)
        history = restart['rows'](database, complete=True)
        rows, ((_, current_account, clock),) = history
        require(current_account == account and [r for r in rows if r[11]] == ([old] if index < 2 else [])
                and not source.exists() and restart['identity'](former) == retained and not peer.mutations
                and restart['inventory'](donor, saved['files'], modified=True) == saved,
                'Unexpected account, original, mutation or donor change.')
        file, mapping = None, None
        if index < 2 and scope != 'separate':
            require(history == before and not target.exists(), 'Expired or bypassed a live deletion.')
        else:
            row, = [r for r in rows if not r[11]]
            require(row[1] == account and Path(row[2]) == target.parent and row[4] == target.name
                    and row[6:9] == ('remote-id', 'Winter', len(original)) and row[10:] == (1, 0, clock, None),
                    'Expected one synchronized Winter mapping.')
            file = restart['identity'](target)
            mapping = hashlib.sha256(json.dumps(row).encode()).hexdigest()
        scans.append(dict(started=started.isoformat(), finished=finished.isoformat(), scan=scan, clock=clock,
                          lists=[key for event, key in peer.events if event == 'list'], originals=peer.originals.copy(),
                          tombstonePresent=old in rows, mappingSha256=mapping, file=file))
    return dict(scope=scope, order=order, marked=mark, expires=expires, scans=scans, donorRetained=True,
                markedPath=held.relative_to(root).as_posix(), markedAssetId=old[6],
                targetPath=target.relative_to(root).as_posix())


def exercise_account_tombstones(area, worker, env, restart):
    """Run after the staged active and album fixtures have both passed their digest checks."""
    clean, donor, registry, job = restart['guest_environment'](area, worker, env)
    destination = donor.parent/'immich-folder-watch-imported'
    albums = runpy.run_path(str(HERE/'duplicate_album_titles.py'))
    original = runpy.run_path(str(HERE/'large_sync_inventory.py'))['REMOTE']
    result = dict(workerSha256=job['packageExecutables'][worker.name], cases=[])
    for scope, order in TOMBSTONE_CASES:
        root = area/f'peer-mark-{scope}-{order[0]}'
        root.mkdir(mode=0o700)
        with restart['claim_folders'](root, donor, registry) as created, albums['running_peer']() as peer:
            case = _account_case(root, worker, clean, restart, donor, destination, created, peer, albums, original,
                                 scope, order)
        case['fixturesRemoved'] = all(not os.path.lexists(folder) for folder in created)
        result['cases'].append(case)
    verify_account_tombstones(result)
    return result


def verify_account_tombstones(result):
    """Verify both orders across the real expiry, including the account clock and NTFS identity."""
    if len(result['cases']) != len(TOMBSTONE_CASES):
        raise ValueError('Missing account tombstone source order.')
    for case, (scope, order) in zip(result['cases'], TOMBSTONE_CASES, strict=True):
        scans = case['scans']
        mark = datetime.fromisoformat(case['marked'])
        expiry = datetime.fromisoformat(case['expires'])
        if (case['scope'] != scope or case['order'] != order or case['donorRetained'] is not True
                or case['fixturesRemoved'] is not True or case['markedAssetId'] != ('remote-id' if scope == 'asset' else None)
                or case['markedPath'] != ('Summer/remote.jpg' if scope == 'asset' else 'Summer/Winter/remote.jpg')
                or case['targetPath'] != ('Summer/Winter/remote.jpg' if scope == 'nested' else 'Winter/remote.jpg')
                or len(scans) != 4 or mark.tzinfo is None or expiry.tzinfo is None
                or expiry - mark != timedelta(seconds=120)):
            raise ValueError('Incomplete account tombstone import or interval.')
        previous = mark
        download = 0 if scope == 'separate' else 2
        for index, record in enumerate(scans):
            scan, clock, file = record['scan'], record['clock'], record['file']
            start, end = (datetime.fromisoformat(record[k]) for k in ('started', 'finished'))
            check_scan(scan, download=int(index == download), unchanged=int(index > download))
            if (start.tzinfo is None or end.tzinfo is None or not previous <= start <= end
                    or (end >= expiry if index < 2 else start < expiry)
                    or set(record['lists']) != {'summer', 'winter'}
                    or record['originals'] != (['remote-id'] if index == download else [])
                    or scan['lastSuccessfulSync'] != clock or record['tombstonePresent'] is not (index < 2)):
                raise ValueError('Unexpected account tombstone scan or original read.')
            previous = end
            if index < download:
                if clock != case['marked'] or file is not None or record['mappingSha256'] is not None:
                    raise ValueError('Live account tombstone changed before expiry.')
            elif (not isinstance(file, list) or len(file) != 5 or file[2] != 1 or file[-1] != DOWNLOAD
                  or any(type(n) is not int or n <= 0 for n in file[:4])
                  or not re.fullmatch('[a-f0-9]{64}', record['mappingSha256'] or '')
                  or not datetime.fromisoformat(scans[download]['started']) <= datetime.fromisoformat(clock) <= end
                  or any(record[k] != scans[download][k] for k in ('file', 'mappingSha256', 'clock'))):
                raise ValueError('Unexpected account tombstone transfer or restart.')
