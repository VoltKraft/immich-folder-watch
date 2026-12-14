"""Observe disputed filenames and confirmed local removals in the disposable NTFS job."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import stat
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
OLD, NEW, OTHER = 'remote-id', 'uploaded-x.jpg', 'winter-id'
CONFLICT = 'local mapping belongs to the previous sync selection; both originals retained'
REMOTE = '6451bd60a1becd1a464ec76f3e404718e7c452c794cb28c095d7703c39cb01c8'
LOCAL = '8a4623aa0478850c56548be91ddb96e4f6ccb1789064ff3a5777940792c0b014'
WINTER = '9e33fe6dae1083fc5ad55c358ea40e464b9593e0434f2bc4c3bfedf7330c6862'
INDEPENDENT = '0f25f58ea504b41fb91d10b3df98d12bccea391c72a9c52acf5ec36ac85e7efa'
LIBRARY = ('library-expired', 'library-tick')
GAP = {'gap-library-expired': 'Library', 'gap-library-tick': 'Library',
       'gap-winter-expired': 'Winter', 'gap-winter-tick': 'Winter'}
EXPIRED = ('unlisted-expired', 'unlisted-tick', *LIBRARY, *GAP)
TICK = ('unlisted-tick', 'library-tick', 'gap-library-tick', 'gap-winter-tick')
CONFLICTS = ('retained', *EXPIRED)
NAMED = ('retained', 'marked', 'unlisted-live', 'unlisted-expired', 'unlisted-tick')
OCCUPIED = (*NAMED, *LIBRARY, *GAP)
MIRRORS = ('published', 'listed')
PREVIOUS_CASES = [(kind, order) for kind in (*NAMED, 'vacant')
                  for order in (['Winter', 'Inbox'], ['Inbox', 'Winter'])]
PREVIOUS_CASES.extend((kind, order) for kind in MIRRORS for order in (['Summer', 'Winter'], ['Winter', 'Summer']))
DIRECT_CASES = PREVIOUS_CASES + [(kind, order) for kind in LIBRARY
                                 for order in (['Library', 'Inbox'], ['Inbox', 'Library'])]
CASES = DIRECT_CASES + [(kind, order) for kind, album in GAP.items()
                        for order in ([album, 'Inbox'], ['Inbox', album])]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc)


def history(database, roots, account):
    """Read the rows and clock under the same SQLite snapshot, also during monitoring."""
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        (scope, clock), = db.execute('SELECT account_scope,last_successful_sync_utc FROM sync_account_status')
        require(scope == account, 'The account clock changed scope.')
        rows = []
        db.row_factory = sqlite3.Row
        for row in db.execute('SELECT rowid,* FROM sync_entries ORDER BY rowid'):
            require(row['account_scope'] == account and Path(row['source_path']) == roots[row['album_name']]
                    and row['relative_path'] == 'x.jpg',
                    'Unexpected mapping scope or name.')
            rows.append(dict(rowId=row['rowid'], asset=row['asset_id'], album=row['album_name'],
                             size=row['file_size'], direction=row['direction'], status=row['status'],
                             synchronized=row['last_synchronized_at_utc'], expires=row['tombstone_expires_at_utc'],
                             sha256=hashlib.sha256(json.dumps(tuple(row)).encode()).hexdigest()))
        return dict(clock=clock, rows=rows)


def watch_expiry(worker, env, watch, peer, state, target, expiry, kind):
    """Keep the original watcher across expiry, including two pulls after late publication."""
    polls = []
    peer.after_listing = lambda key: polls.append((key, now()))
    albums = ['summer', 'winter'] if kind in MIRRORS else ['winter']

    def pulled(since):
        return all(sum(key == album and stamp > since for key, stamp in polls) >= 2 for album in albums)

    def wait_for(predicate, seconds):
        end = time.monotonic() + seconds
        while not predicate():
            require(proc.poll() is None and time.monotonic() < end, 'Watcher exited or missed an album poll.')
            time.sleep(.1)

    visible, committed = now(), None
    with watch['monitoring']([worker], env) as (proc, reports):
        if kind in MIRRORS:
            wait_for(lambda: peer.assets.get(NEW, {}).get('album') == 'summer'
                     and any(r['asset'] == NEW and not r['status'] for r in state()['rows']), 25)
            committed = now()
            require(not peer.originals and not target.exists(), 'An old ID was requested during replacement.')
            if kind == 'published':
                peer.assets[OLD]['album'] = 'winter'
                visible = now()
        since = max(visible, committed or visible)
        wait_for(lambda: pulled(since), 34)
        before = state()
        observed = now()
        require(observed < expiry and not target.exists() and not peer.originals,
                'Original read or name reused while protected.')
        wait_for(lambda: pulled(expiry) and target.is_file() and any(
            r['album'] == 'Winter' and not r['status'] for r in state()['rows']), 85)
        after = state()
        require(watch['stop'](proc) == 0, 'Watcher did not stop cleanly.')
    peer.after_listing = None
    scans = list(iter(reports.get_nowait, None))
    require(scans and all(not r['failed'] and not r['errors'] for r in scans), 'Unexpected watch failure.')
    require(after == state(), 'History changed on Stop.')
    require({key for key, _ in polls} == set(albums), 'Unexpected album query.')
    # Keep two timestamps per source and phase in the bounded COM1 result.
    samples = []
    for key in albums:
        for start, end in ((since, observed), (expiry, now())):
            samples.extend([[key, t.isoformat()] for k, t in polls if key == k and start < t <= end][:2])
    return dict(visible=visible.isoformat(), committed=committed.isoformat() if committed else None,
                observed=observed.isoformat(), before=before, after=after, polls=samples, reports=len(scans))


def trial(root, worker, env, restart, donor, destination, created, peer, albums, media, watch, kind, order):
    mirrors = kind in MIRRORS
    library = 'Library' in order
    gap = kind in GAP
    seed, config = root/'seed', root/'config'
    roots = {'Summer': root/'Summer' if mirrors else root/'inbox/Winter',
             'Winter': root/'Winter' if mirrors else root/'inbox/Winter', 'Inbox': root/'inbox'}
    if library:
        roots['Library'] = roots['Summer']
    for key in order:
        roots[key].mkdir(parents=True, exist_ok=True)
    source, target, former = roots['Summer']/'x.jpg', roots['Winter']/'x.jpg', root/'former.jpg'
    local, remote = media['LOCAL'], media['REMOTE']
    y, independent = roots['Inbox']/'y.jpg', local[:2] + b'\xff\xfe\x00\x03y' + local[2:]
    winter = remote[:2] + b'\xff\xfe\x00\x03w' + remote[2:]

    def identity(path):
        return restart['identity'](path, modified=True)

    peer.albums = {'summer': 'Summer', 'winter': 'Winter'}
    peer.assets = {OLD: dict(albums['photo']('summer', source.name, OLD), bytes=remote)}
    key = albums['download_order'].KEY
    call = restart['worker_calls'](root, worker, env, key)
    initial, = call(seed, 'describe')
    draft = albums['settings'](initial, source.parent, peer)
    options = {name: dict(path=str(path), mode='uploadAll' if name == 'Inbox' else 'sync',
                          albumName='' if name == 'Inbox' else name, includeSubdirectories=True,
                          deleteAfterUpload=name == 'Inbox', extensions=['.jpg']) for name, path in roots.items()}
    if library:
        # The independent upload becomes an unassigned asset. Do not mirror it back into the nested folder.
        options['Library'].update(albumName='', excludeFileNames=[y.name])
    elif gap:
        options['Winter'].update(excludeFileNames=[y.name])
    call(seed, 'save', draft=dict(draft, sources=[options[s] for s in (order if mirrors else ['Summer'])]))
    first, = call(seed, 'scan')
    require(first['downloaded'] == 1 and not first['failed'] and not peer.mutations
            and peer.originals == [OLD] and source.read_bytes() == remote, 'Unexpected initial download.')
    sources = [options[s] for s in order]
    imported_sources = sources
    if gap:
        # Edit the downloaded original in place before importing a profile that no longer selects it.
        original_file = identity(source)
        shutil.copyfile(source, former)
        source.write_bytes(local)
        edited = identity(source)
        require(edited[:3] == original_file[:3], 'The edit replaced the downloaded file.')
        elsewhere = root/'elsewhere'
        elsewhere.mkdir()
        imported_sources = [dict(options['Inbox'], path=str(elsewhere), deleteAfterUpload=False)]
    else:
        source.rename(former)
    retained = identity(former)
    call(config, 'save', draft=dict(draft, sources=imported_sources))
    shutil.copyfile(config/'active/config.yaml', donor/'config.yaml')
    restart['_copy_seed'](seed, root, donor)
    remaining = -15 if kind in EXPIRED else (42 if mirrors else 28)
    expiry = now() + timedelta(seconds=remaining)
    if kind != 'retained':
        mark, expires = (t.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00') for t in (expiry - timedelta(seconds=120), expiry))
        if kind in TICK:
            # The shipping worker samples UTC twice. Preserve the seventh fractional digit.
            expires = expiry.strftime('%Y-%m-%dT%H:%M:%S.%f1+00:00')
        with closing(sqlite3.connect(donor/'sync-state.db')) as db, db:
            require(db.execute("UPDATE sync_entries SET status=1,last_synchronized_at_utc=?,tombstone_expires_at_utc=? "
                               "WHERE album_name='Summer' AND asset_id=?", (mark, expires, OLD)).rowcount == 1
                    and db.execute('UPDATE sync_account_status SET last_successful_sync_utc=?', (mark,)).rowcount == 1,
                    'Expected one source mapping and account clock.')
    saved = restart['inventory'](donor, ('config.yaml', 'sync-state.db'), modified=True)
    original = restart['rows'](donor/'sync-state.db', complete=True)
    (old,), ((_, account, _),) = original
    require(old[1] == account and old[6] == OLD, 'Unexpected donor account or asset.')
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

    def selected(expected):
        current, = call(None, 'describe')
        actual = [{k: s.get(k) for k in spec} for s, spec in zip(current['sources'], expected, strict=True)]
        require(actual == expected, 'Unexpected source selection or order.')
        return actual

    actual = selected(imported_sources)
    require(restart['rows'](database, complete=True) == original, 'The selected import changed the initial rows.')

    def state():
        return history(database, roots, account)

    result = dict(kind=kind, order=order, initial=state())
    peer.events.clear()
    peer.originals.clear()
    peer.requests, peer.cleanup = [], []
    peer.inbox = y
    if mirrors:
        peer.assets[OLD]['album'] = 'winter' if kind == 'listed' else None
        peer.allowed_uploads = {'x.jpg': (local, 'summer')}
    else:
        if library or gap:
            peer.assets[OLD].update(album=None, trashed=True)
        elif not kind.startswith('unlisted-'):
            peer.assets[OTHER] = dict(albums['photo']('winter', target.name, OTHER), bytes=winter)
        peer.allowed_uploads = {'x.jpg': (local, None if library else 'winter'), 'y.jpg': (independent, None)}
    result['winterInitially'] = [key for key, row in peer.assets.items() if row['album'] == 'winter']
    if gap:
        require(not any(elsewhere.iterdir()) and identity(source) == edited, 'Unexpected files before the empty scan.')
        unrelated = [[Path(s['path']).name, s['mode'], s['deleteAfterUpload']] for s in actual]
        started = now().isoformat()
        empty, = call(None, 'scan')
        inactive = state()
        require(inactive == result['initial'] and not any(elsewhere.iterdir()) and identity(source) == edited
                and not peer.mutations and not peer.originals, 'The unrelated start changed history or media.')
        current, = call(None, 'describe')
        call(None, 'save', draft=dict(current, sources=sources))
        actual = selected(sources)
        result['edited'] = edited
        result['gap'] = dict(started=started, sources=unrelated, scan=empty, inactive=inactive,
                             selected=state(), file=identity(source), original=original_file)
        require(result['gap']['selected'] == inactive and result['gap']['file'] == edited,
                'Selecting the mirror changed the previous mapping or file.')
    elif kind != 'vacant':
        source.write_bytes(local)
        result['edited'] = identity(source)
    if kind in OCCUPIED:
        y.write_bytes(independent)

        # One deliberate conflict has a scan report on stdout and exits with status 1.
        def scan():
            run = subprocess.run([worker, 'scan'], cwd=root, env=env, input=b'', capture_output=True, timeout=40)
            if library or gap:
                require(source.is_file() and identity(source) == result['edited']
                        and peer.mutations == [['POST', y.name, INDEPENDENT]],
                        'Mirror switch changed the disputed file or uploaded more than the inbox photo.')
            require(key.encode() not in run.stdout + run.stderr
                    and run.returncode == int(kind in CONFLICTS),
                    'Unexpected disputed scan outcome.')
            return json.loads(run.stdout)

        result.update(started=now().isoformat(), scan=scan(), after=state())
        require(not y.exists() and peer.assets['uploaded-y.jpg']['bytes'] == independent,
                'Missing independent upload or cleanup.')
        require(identity(source) == result['edited'], 'The first scan changed the disputed file.')
        result.update(restart=scan(), reopened=state(), finished=now().isoformat(), cleanup=peer.cleanup)
        if library or gap:
            child, = [s for s in actual if s['mode'] == 'sync']
            result.update(albumName=child['albumName'], excluded=child['excludeFileNames'],
                          previousInTrash=peer.assets[OLD]['trashed'])
    else:
        result.update(watch_expiry(worker, env, watch, peer, state, target, expiry, kind))
        result['file'] = identity(target)
        require(len(peer.requests) == 1, 'Expected one request before restart.')
        restarted, = call(None, 'scan')
        result.update(restart=restarted, reopened=state(), reopenedFile=identity(target))
        if mirrors:
            require(peer.assets[NEW]['album'] == 'summer' and peer.assets[NEW]['bytes'] == local
                    and peer.assets[OLD]['album'] == 'winter', 'Original or replacement was reassigned.')
    if kind != 'vacant':
        result['preserved'] = identity(source)
    require(identity(former) == retained and peer.assets[OLD]['bytes'] == remote
            and restart['inventory'](donor, saved['files'], modified=True) == saved,
            'Old media or donor changed.')
    result.update(mutations=peer.mutations, originals=peer.originals, requests=peer.requests,
                  listed=sorted({key for event, key in peer.events if event == 'list'}, key=lambda key: key or ''),
                  donorRetained=True)
    return result


def cases(area, worker, env, restart, donor, registry, destination, qa):
    albums = runpy.run_path(str(qa/'duplicate_album_titles.py'))
    media = runpy.run_path(str(qa/'large_sync_inventory.py'))
    watch = runpy.run_path(str(qa/'upload_new_stop.py'))

    class Observer(albums['Peer']):
        def do_GET(self):
            if self.path.endswith('/original') and hasattr(self.server, 'requests'):
                self.server.requests.append([self.path.split('/')[3], now().isoformat()])
                if self.path == '/api/assets/uploaded-y.jpg/original':
                    self.server.cleanup.append(hashlib.sha256(self.server.inbox.read_bytes()).hexdigest())
            super().do_GET()

    for kind, order in CASES:
        root = area/f'replace-{kind}-{order[0]}'
        root.mkdir(mode=0o700)
        with restart['claim_folders'](root, donor, registry) as created, albums['running_peer'](Observer) as peer:
            case = trial(root, worker, env, restart, donor, destination, created, peer, albums, media, watch,
                         kind, order)
        case['fixturesRemoved'] = all(not os.path.lexists(folder) for folder in created)
        yield case


TRASH_CASES = ((), ('--cold',), ('--cold', '--missing-receipt'))
HOLD = 'a previous removal left the filename occupied; preserve or move this file before retrying'
UPLOADS = ['440e679b29236cc6d08218491ecec647e5ca96f1ca56f059a6217c0c1341f321',
           '570d22d0ea7974af5f916ebf6400fd63ba141290dabbf9b9cd460512067c8701']


def local_trash(area, worker, env, qa, options):
    """Use the same unmodified unlink scenario as the packaged Linux worker."""
    temp = area/f'trash-{len(options)}'
    temp.mkdir(mode=0o700)
    run = subprocess.run([sys.executable, '-IB', '-X', 'utf8', qa/'local_trash_replacement.py', worker, *options],
                         cwd=temp, env=dict(env, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp)),
                         capture_output=True, timeout=300)
    if run.returncode:
        raise ValueError(f'Local removal comparison {options} exited with {run.returncode}: '
                         + run.stderr.decode('utf-8', errors='replace')[-1000:])
    require(not any(temp.iterdir()), f'Local removal comparison {options} left a profile behind.')
    return json.loads(run.stdout)


def exercise(area, worker, env, restart):
    """Only invoked after the guest job has checked all observer and fixture hashes."""
    clean, donor, registry, job = restart['guest_environment'](area, worker, env)
    destination = donor.parent/'immich-folder-watch-imported'
    sha = job['packageExecutables'][worker.name]
    result = dict(workerSha256=sha, cases=list(cases(area, worker, clean, restart, donor, registry, destination, HERE)),
                  localTrash=[local_trash(area, worker, clean, HERE, options) for options in TRASH_CASES])
    verify(result, sha)
    return result


def timestamp(text):
    stamp = datetime.fromisoformat(text)
    require(stamp.utcoffset() == timedelta(0), 'Expected a UTC timestamp.')
    return stamp


def check_file(file, expected, digest, size, *, edited=False):
    # An intentional edit preserves the volume, file ID and link count but can change the timestamp and bytes.
    require((file[:3] == expected[:3] if edited else file == expected)
            and len(file) == 6 and all(type(n) is int and n >= 0 for n in file[:5])
            and file[1] and file[2] == 1 and file[3] and file[4:] == [size, digest],
            'Expected the original file identity, mtime and bytes.')


def check_row(row, album, asset, direction, size, clock, status=0):
    require(row['album'] == album and row['asset'] == asset and row['direction'] == direction
            and row['status'] == status and row['size'] == size and row['synchronized'] == clock
            and ((row['expires'] is None) == (status == 0)) and type(row['rowId']) is int and row['rowId'] > 0
            and all(type(row[k]) is int for k in ('direction', 'status', 'size'))
            and len(row['sha256']) == 64 and len(bytes.fromhex(row['sha256'])) == 32,
            'Unexpected mapping or sync clock.')


def check_scan(scan, clock, upload=0, conflict=False):
    require(all(type(scan[k]) is int and scan[k] == value for k, value in
                [('downloaded', 0), ('uploaded', upload), ('pending', 0), ('failed', int(conflict))])
            and scan['lastSuccessfulSync'] == clock and (scan['errors'] == [scan['syncError']]
            and CONFLICT in scan['syncError'] if conflict else scan['errors'] == [] and scan['syncError'] is None),
            'Unexpected scan counters, conflict or account clock.')


def verify_case(case, kind, order):
    mirrors = kind in MIRRORS
    albums = ['summer', 'winter'] if mirrors else ['winter']
    advertised = [] if kind.startswith('unlisted-') or kind == 'published' else [OLD if mirrors else OTHER]
    if 'Library' in order or kind in GAP:
        advertised = []
        if 'Library' in order:
            albums = [None, 'summer', 'winter']
        require(case['albumName'] == ('' if 'Library' in order else 'Winter')
                and case['excluded'] == ['y.jpg'] and case['previousInTrash'] is True,
                'Unexpected mirror selection, excluded inbox photo or former asset status.')
    initial, after = case['initial'], case['after']
    old, = initial['rows']
    marked, clock = timestamp(initial['clock']), timestamp(after['clock'])
    require(case['kind'] == kind and case['order'] == order and case['listed'] == albums
            and case['winterInitially'] == advertised
            and ('gap' in case) == (kind in GAP)
            and case['donorRetained'] is True and case['fixturesRemoved'] is True and marked < clock,
            'Wrong replacement trial, source order, clock or cleanup.')
    check_row(old, 'Summer', OLD, 1, 160, initial['clock'], int(kind != 'retained'))
    expiry = timestamp(old['expires']) if kind != 'retained' else None
    if expiry:
        # datetime truncates the seventh fractional digit. Compare both exact .NET strings.
        fraction = '1' if kind in TICK else '0'
        require(initial['clock'] == marked.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00')
                and old['expires'] == (marked + timedelta(seconds=120)).strftime(
                    '%Y-%m-%dT%H:%M:%S.%f'+fraction+'+00:00'), 'Wrong tombstone lifetime.')
    if kind != 'vacant':
        check_file(case['edited'], case['preserved'], LOCAL, 160)
    (asset, request), = case['requests']
    requested = timestamp(request)
    require(case['originals'] == [asset], 'Original request evidence differs from the peer.')
    if kind in OCCUPIED:
        conflict = kind in CONFLICTS
        check_scan(case['scan'], after['clock'], upload=1, conflict=conflict)
        check_scan(case['restart'], after['clock'], conflict=conflict)
        started, finished = timestamp(case['started']), timestamp(case['finished'])
        if kind in GAP:
            gap = case['gap']
            check_scan(gap['scan'], initial['clock'])
            check_file(gap['original'], case['edited'], REMOTE, 160, edited=True)
            require(gap['sources'] == [['elsewhere', 'uploadAll', False]]
                    and expiry < timestamp(gap['started']) <= started
                    and type(gap['scan']['unchanged']) is int and gap['scan']['unchanged'] == 0
                    and gap['inactive'] == gap['selected'] == initial and gap['file'] == case['edited'],
                    'Unrelated start or source change lost the original row, clock or edit.')
        if expiry:
            require(expiry < started if kind in EXPIRED else finished < expiry,
                    'Disputed scan outside its intended deletion interval.')
        require(after['rows'] == initial['rows'] and case['reopened'] == after
                and marked <= started <= requested <= finished and started <= clock <= finished
                and case['cleanup'] == [INDEPENDENT]
                and asset == 'uploaded-y.jpg' and case['mutations'] == [['POST', 'y.jpg', INDEPENDENT]],
                'Cleanup touched the disputed file or did not verify the independent upload.')
        return

    visible, observed = timestamp(case['visible']), timestamp(case['observed'])
    since = visible
    if mirrors:
        committed = timestamp(case['committed'])
        require(visible <= committed if kind == 'listed' else committed <= visible,
                'Unexpected publication order.')
        since = max(committed, visible)
    polls = [(key, timestamp(stamp)) for key, stamp in case['polls']]
    require(marked < visible <= since < observed < expiry <= requested <= clock and type(case['reports']) is int
            and case['reports'] > 0 and len(set(polls)) == len(polls) == 4*len(albums)
            and sorted({key for key, _ in polls}) == albums and all(
                sum(k == key and since < t <= observed for k, t in polls) >= 2
                and sum(k == key and expiry < t for k, t in polls) >= 2 for key in albums),
            'Expected two live and two expired polls per album and only one later original.')
    before = case['before']
    if mirrors:
        replacement, = before['rows']
        check_row(replacement, 'Summer', NEW, 0, 160, before['clock'])
        require(replacement['rowId'] == old['rowId'] and marked < timestamp(before['clock']) <= committed
                and (kind != 'listed' or visible <= timestamp(before['clock']))
                and after['rows'][0] == replacement and case['mutations'] == [
                    ['POST', 'x.jpg', LOCAL], ['PUT', '/api/albums/summer/assets', {'ids': [NEW]}]],
                'Expected one committed replacement and the original row ID.')
    else:
        require(before == initial and case['mutations'] == [], 'The watcher changed a live deletion.')
    expected, digest, size = (OLD, REMOTE, 160) if mirrors else (OTHER, WINTER, 165)
    require(asset == expected and len(after['rows']) == 1 + int(mirrors) and case['reopened'] == after
            and len({r['rowId'] for r in after['rows']}) == len(after['rows']),
            'Wrong original, duplicate mapping or change on restart.')
    check_row(after['rows'][-1], 'Winter', expected, 1, size, after['clock'])
    check_file(case['file'], case['reopenedFile'], digest, size)
    check_scan(case['restart'], after['clock'])


def verify_trash(case, sha, options):
    missing = '--missing-receipt' in options
    offsets = case['uploadNsFromExpiry']
    require(case['workerSha256'] == sha and case['previous'] is False and case['afterExpiry'] is False
            and case['cold'] is ('--cold' in options) and case['missingReceipt'] is missing
            and case['lifetimeTicks'] == 1_200_000_000 and case['remotePreserved'] is True
            and case['replacementPreserved'] is True and case['originals'] == [OLD, 'local-id']
            and case['trash'] == [dict(path='/api/assets', body=dict(force=False, ids=['local-id']))]
            and case['trash'][0]['body']['force'] is False and case['uploadSha256'] == UPLOADS[:1 if missing else 2]
            and case['albumAssignments'] == ['local-id', 'replacement-id'][:len(case['uploadSha256'])]
            and len(offsets) == len(case['uploadSha256']) and all(type(t) is int for t in offsets)
            and offsets[0] < -120_000_000_000 and (missing or -120_000_000_000 < offsets[1] < 0),
            'Unexpected local deletion, receipt, upload or lifetime.')
    require(len(case['reports']) == 3, 'Expected live, expired and restart scans.')
    for index, scan in enumerate(case['reports']):
        require(scan['downloaded'] == scan['pending'] == 0 and scan['failed'] == int(missing)
                and scan['uploaded'] in ((0, 1) if index == 0 and not missing else (0,))
                and (len(scan['errors']) == 1 and HOLD in scan['errors'][0] if missing else scan['errors'] == []),
                'Unexpected local replacement scan.')
    rows = case['rowsAfterRestart']
    local, remote = rows['local.jpg'], rows['remote.jpg']
    require(len(rows) == 2 and local['rowid'] != remote['rowid']
            and all(local[k] == remote[k] and local[k] for k in ('account_scope', 'source_key', 'source_path'))
            and all(row['relative_path'] == name and row['album_name'] == 'Summer' for name, row in rows.items())
            and remote['asset_id'] == OLD and remote['direction'] == 1 and remote['status'] == 0
            and remote['tombstone_expires_at_utc'] is None and remote['file_size'] == 31
            and local['asset_id'] == ('local-id' if missing else 'replacement-id')
            and local['direction'] == 0 and local['status'] == int(missing)
            and local['file_size'] == (29 if missing else 49)
            and (timestamp(local['tombstone_expires_at_utc']) - timestamp(local['last_synchronized_at_utc'])
                 == timedelta(seconds=120) if missing else local['tombstone_expires_at_utc'] is None),
            'Wrong local replacement mapping after restart.')


def verify(result, worker_sha256, *, previous=False, direct=False):
    require(not (previous and direct), 'Conflicting replacement observer versions.')
    cases = PREVIOUS_CASES if previous else DIRECT_CASES if direct else CASES
    require(result['workerSha256'] == worker_sha256 and len(result['cases']) == len(cases)
            and len(result['localTrash']) == len(TRASH_CASES), 'Incomplete replacement evidence or wrong worker.')
    for case, (kind, order) in zip(result['cases'], cases):
        verify_case(case, kind, order)
    for case, options in zip(result['localTrash'], TRASH_CASES):
        verify_trash(case, worker_sha256, options)
