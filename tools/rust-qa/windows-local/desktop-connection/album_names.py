"""Live album removal and Windows filename rules on one fresh offline NTFS console."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import traceback


HERE = Path(__file__).resolve().parent
MODE = 'album-names'
EDITOR = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
LIVE = ('early', 'tail', 'edit', 'replacement', 'recreated-album', 'held-writer')
OBSERVERS = {
    **{case: ('large_album_unassign', '--case', case) for case in LIVE},
    'reserved-file': ('remote_filenames',),
    'long-file': ('remote_filenames', '--new-album'),
    'original-path': ('remote_filenames', '--original-path'),
    'files': ('duplicate_names',),
    'titles': ('duplicate_album_titles',),
    'ownership': ('album_title_ownership',),
    'reserved-title': ('reserved_album',),
}
HELPERS = ('large_folder_deletion', 'large_folder_moves', 'album_unassign', 'overlap_delete',
           'sync_flow', 'worker_flow', 'upload_new_stop', 'download_order', 'reserved_album_restart',
           'reserved_album_retry', 'reserved_album_refresh', 'reserved_album_owned')
SEPARATOR_PHASES = ('fresh', 'collision', 'resolved')
FIRST = 'Family_2026/photo.jpg'
SECOND = 'Second family/photo.jpg'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_package(revision, package, entries):
    # The same bc7b7918 input pins as the clock comparison. No earlier worker is needed.
    runpy.run_path(str(HERE/'clock_notifications.py'))['check_package'](revision, package, entries)


def stage(job):
    qa = HERE.parents[1] / 'prototype'
    names = {script for script, *_ in OBSERVERS.values()} | set(HELPERS)
    files = {name+'.py': (qa/(name+'.py')).read_bytes() for name in sorted(names)}
    files['album_names.py'] = Path(__file__).read_bytes()
    # Reuse the hash-checked adaptation to the fresh guest's standard account.
    sources = runpy.run_path(str(HERE/'clock_notifications.py'))['observer_sources']()
    files['windows_guest.py'] = next(data for name, data in sources if name == 'windows_guest.py')
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def check_live(case, report, worker):
    require(set(report) == {case}, 'Unexpected large-album case.')
    row = report[case]
    asset = 'photo-000' if case == 'early' else 'photo-256'
    original = ('synthetic original ' + asset).encode()
    local = {'edit': b'X', 'held-writer': b'W'}.get(case)
    before = [1 if case == 'early' else 257, asset, 'Large Album', 0, None]
    recovered = case in ('early', 'tail', 'held-writer')
    require(row['asset'] == asset and row['workerSha256'] == worker and row['initial'] == before
            and row['remoteActive'] is True and row['remoteAlbum'] is None and row['mutations'] == []
            and row['otherOriginalsUnchanged'] == 256 and row['localFileId'] and row['initialFileId']
            and (row['localFileId'] != row['initialFileId']) == (case == 'replacement')
            and row['originalSha256'] == sha256(original).hexdigest()
            and row['localSha256'] == sha256(local * len(original) if local else original).hexdigest()
            and bool(row['liveErrors']) == bool(row['restart']) == (not recovered),
            'Wrong live or restarted NTFS observation: ' + case)
    if recovered:
        require(row['after'][:4] == before[:3] + [1] and row['after'][4]
                and re.fullmatch(r'\.ifw-internal-album-removals\\(?:[a-f0-9]{32}){1,2}\\' + asset + r'\.jpg',
                                 row['recoveryFile'] or ''), 'Missing NTFS recovery: ' + case)
    else:
        require(row['after'] == before and row['recoveryFile'] is None, 'Unexpected recovery: ' + case)
    if case == 'replacement':
        stamps = row['replacementMetadata']
        require(stamps['beforeSwap'] == stamps['original'] == stamps['afterSwap']
                and stamps['original']['size'] == len(original), 'The replacement was distinguishable by metadata.')


def check_remote(case, result):
    restart = result['reopened']
    require(result['transferClock'] and restart['lastSuccessfulSync'] == result['transferClock']
            and restart['failed'] and not (restart['uploaded'] or restart['pending'] or restart['downloaded']),
            'Wrong incomplete inventory on restart: ' + case)
    if case == 'original-path':
        require(result['originalPath'] == r'/library/Roll One\Slide Two.jpg' and result['originals'] == ['regular']
                and set(result['mappings']) == {'regular.jpg'} and result['mappings']['regular.jpg'][1] == 'regular',
                'The Linux basename was shortened or mapped on Windows.')
        return
    first = result['first']
    # The worker displays only the first 80 characters of the 300-byte name.
    name = 'A' * 80 if case == 'long-file' else '.ifw-internal-test-photo.jpg'
    require(first['failed'] and first['downloaded'] == 2 and not first['uploaded']
            and name in first['syncError'] and name in restart['syncError']
            and result['keptIdentity'][1] and result['mappedIds'] == ['kept', 'other', 'sibling']
            and result['originalsWhileIncomplete'] == ['sibling', 'other'] and result['recoveryOriginals'] == ['reserved']
            and result['assetDetailRequests'] == result['trashRequests'] == [],
            'Incomplete library lost a mapping or an independent download: ' + case)


def check_collisions(reports, worker):
    names, titles, owned = (reports[k] for k in ('files', 'titles', 'ownership'))
    require(names['workerSha256'] == titles['workerSha256'] == owned['workerSha256'] == worker,
            'Wrong worker during the collision tests.')
    files = names['cases']
    require(set(files) == {'oldest', 'newest', 'tie', 'tie-reverse', 'missing', 'modified', 'failure', 'fallback',
                           'mapped', 'occupied', 'occupied-identical', 'case-fold'}, 'Missing filename collision.')
    for case, result in files.items():
        if case.startswith('occupied'):
            restart = result['restartBeforeResolution']
            require(restart['report']['failed'] and result['first']['rows'] == restart['rows']
                    and 'IMG_0001.jpg' not in restart['rows'], 'Occupied filename was replaced.')
            continue
        winner = 'camera-b' if case in ('newest', 'tie', 'mapped', 'fallback') else 'camera-a'
        before = result['resolved' if case in ('failure', 'fallback') else 'first']
        restart = result['restartReordered']
        require(result['winner'] == winner and result['preservedFileId'] and not restart['requests']
                and not restart['report']['failed'] and before['rows'] == restart['rows']
                and before['accountClock'] == restart['accountClock'] and before['files'] == restart['files']
                and set(restart['rows']) == {'IMG_0001.jpg', 'IMG_0002.jpg'}
                and restart['rows']['IMG_0001.jpg'][1] == winner
                and restart['files']['IMG_0001.jpg'] == sha256(('private original ' + winner).encode()).hexdigest(),
                'Different original after restart: ' + case)
    albums = titles['cases']
    require(set(albums) == {'empty', 'existing', 'local-guard', 'case-only', 'named-conflict', 'named-family', 'uploads'},
            'Missing title collision.')
    for case, stages in albums.items():
        for phase in ('collision', 'resolved'):
            before, after = stages[phase], stages['restart' + phase.capitalize()]
            require(before['rows'] == after['rows'] and before['accountClock'] == after['accountClock']
                    and not (after['report']['downloaded'] or after['report']['uploaded'])
                    and bool(before['report']['failed']) == bool(after['report']['failed'])
                    == (phase == 'collision' and case != 'named-family'), 'Wrong title restart: ' + case)
    folded = albums['case-only']
    require(set(folded['collision']['rows']) == {'Family/family.jpg', 'root.jpg'}
            and set(folded['resolved']['rows']) == {'Family/family.jpg', 'root.jpg', 'Holiday/first.jpg', 'Holiday 2/second.jpg'}
            and not albums['uploads']['unavailableAlbumPage']['mutations']
            and [r['right'] for r in owned['postCreateLists']] == ['Other', 'Holiday', 'Holiday 2']
            and owned['ownedBeforeReplacement'] and not owned['ownedAfterReplacement']
            and owned['originalOwnedDirectory'] != owned['removedReplacementDirectory']
            and owned['finalAlbums']['owned-id'] == 'Owned' and owned['requestedOriginals'] == ['first-holiday'],
            'Wrong NTFS title collision or directory ownership.')


def check_reserved(result):
    stages = result['stages']
    require(result['control'] is False and len(set(result['watcherPids'])) == 2 and not result['remoteMutations']
            and set(stages) == {'initial', 'reserved', 'embedded-slash', 'embedded-backslash',
                                'restartWithReservedTitle', 'restoredTitle'}
            and stages['reserved']['rows'] == stages['restartWithReservedTitle']['rows']
            and stages['reserved']['clock'] == stages['restartWithReservedTitle']['clock']
            and len(stages['restoredTitle']['rows']) == 4 and len(result['coldRestart']['coldStarts']) == 2
            and result['coldRestart']['emptyOverlongAlbumErrors'] and result['guards']['reusedFileId']
            and set(result['liveRetries']) == {'otherCollision', 'independentReplacement'}
            and set(result['folderChanges']) == {'postCreation', 'twoRenames', 'claimedDestination'}
            and result['ownedReplacement']['albumStillPresent'] is True
            and not result['ownedReplacement']['finalLeases']
            and result['ownedReplacement']['remainingMembership'] == 'owned-id', 'Incomplete reserved-title recovery.')
    for name, stage in stages.items():
        require(all(stage['fileIds'][key] == stages['initial']['fileIds'][key] for key in ('Holiday', 'Holiday/first.jpg'))
                and stage['rows']['Holiday/first.jpg'] == stages['initial']['rows']['Holiday/first.jpg'],
                'Changed identity during reserved title: ' + name)


def separators(worker, area):
    """The literal Windows title shares its destination with an underscore title."""
    import duplicate_album_titles as albums
    with albums.running_peer() as peer:
        mirror = area/'mirror'
        session = albums.download_order.Session(worker, area, peer, [mirror], selection=('',))
        peer.albums = {'literal': r'Family\2026'}
        peer.assets = {'first': albums.photo('literal', 'photo.jpg', 'first')}
        stages = {}
        for phase in SEPARATOR_PHASES:
            if phase == 'collision':
                peer.albums.update(underscore='Family_2026', other='Independent')
                peer.assets.update(second=albums.photo('underscore', 'photo.jpg', 'second'),
                                   other=albums.photo('other', 'other.jpg', 'other'),
                                   root=albums.photo(None, 'root.jpg', 'root'))
            if phase == 'resolved':
                peer.albums['underscore'] = 'Second family'
            for key in (phase, phase + 'Restart'):
                start = len(peer.originals)
                scan = session.call('scan', ok=phase != 'collision')[-1]
                rows, clock = albums.state(area/'profile')
                files = {path.relative_to(mirror).as_posix(): [path.stat().st_ino, sha256(path.read_bytes()).hexdigest()]
                         for path in mirror.rglob('*.jpg')}
                require(not (mirror/'Family').exists(), 'Unexpected nested album.')
                stages[key] = dict(rows=rows, clock=clock, files=files, directory=(mirror/'Family_2026').stat().st_ino,
                                   originals=peer.originals[start:], report={k: scan[k] for k in
                                   ('downloaded', 'uploaded', 'failed', 'pending')})
        return dict(stages=stages, mutations=peer.mutations)


def check_separators(result):
    expected = {FIRST: 'first'}
    prior = None
    require(result['mutations'] == [], 'The worker changed an album during a title collision.')
    for phase in SEPARATOR_PHASES:
        if phase == 'collision':
            expected.update({'Independent/other.jpg': 'other', 'root.jpg': 'root'})
        if phase == 'resolved':
            expected[SECOND] = 'second'
        for key in (phase, phase + 'Restart'):
            stage = result['stages'][key]
            report = stage['report']
            previous = prior['rows'] if prior else {}
            added = [v for k, v in expected.items() if k not in previous]
            require(sorted(stage['originals']) == sorted(added) and report['downloaded'] == len(added)
                    and bool(report['failed']) == (phase == 'collision') and not (report['uploaded'] or report['pending'])
                    and {k: row[1] for k, row in stage['rows'].items()} == expected and stage['clock']
                    and stage['rows'][FIRST][2] == r'Family\2026' and stage['directory']
                    and set(stage['files']) == set(expected)
                    and all(stage['files'][k][0] and stage['files'][k][1] == sha256(('private original ' + v).encode()).hexdigest()
                            for k, v in expected.items()), 'Wrong Windows separator observations: ' + key)
            if prior:
                require(stage['directory'] == prior['directory'] and (added or stage['clock'] == prior['clock'])
                        and all(stage['rows'][k] == previous[k] and stage['files'][k] == prior['files'][k] for k in previous),
                        'Windows separator changed a mapping or file: ' + key)
            prior = stage


def verify(inputs, desktop, result):
    pair = {name: inputs['files']['app/' + name] for name in (EDITOR, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision'] and result['sha256'] == pair
            and result['session'] == desktop['session'] and result['packageSha256'] == inputs['packageSha256']
            and result['profilesRemoved'] is True, 'Wrong package, console or profile cleanup.')
    require(result['errors'] == {}, f"Failed worker observations: {sorted(result['errors'])}")
    reports = result['reports']
    require(set(reports) == set(OBSERVERS) | {'separators'}, 'Incomplete worker observations.')
    for case in LIVE:
        check_live(case, reports[case], pair[WORKER])
    for case in ('reserved-file', 'long-file', 'original-path'):
        check_remote(case, reports[case])
    check_collisions(reports, pair[WORKER])
    check_reserved(reports['reserved-title'])
    check_separators(reports['separators'])


# -I omits the script directory. Add only the read-only DVD for sibling fixture imports.
LAUNCH = ("import runpy,sys,pathlib,tempfile; del sys.argv[0]; "
          "sys.path.insert(0,str(pathlib.Path(sys.argv[0]).resolve().parent)); "
          "tempfile.tempdir=str(pathlib.Path.cwd()); runpy.run_path(sys.argv[0],run_name='__main__')")


def observe(worker, area, report):
    for case, (script, *options) in OBSERVERS.items():
        try:
            with tempfile.TemporaryDirectory(dir=area) as private:
                command = [sys.executable, '-X', 'utf8', '-IB', '-c', LAUNCH, HERE/(script+'.py'), worker, *options]
                run = subprocess.run(command, cwd=private, capture_output=True, encoding='utf-8', timeout=900,
                                     env=dict(os.environ, TEMP=private, TMP=private, TMPDIR=private))
                if run.returncode:
                    frames = re.findall(r'File "[^"]*[\\/]([a-z_]+\.py)", line (\d+)', run.stderr)
                    report['errors'][case] = dict(exit=run.returncode, frames=frames[-5:])
                    continue
                require(not any(Path(private).iterdir()), 'Profile cleanup failed.')
                report['reports'][case] = json.loads(run.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            report['errors'][case] = dict(error=type(error).__name__)
            if isinstance(error, subprocess.TimeoutExpired):
                break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == work/'app'/EDITOR
            and args.output == work/'result-1.json' and not args.output.exists(), 'Expected one fresh console trial.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: sha256((args.editor.parent/name).read_bytes()).hexdigest() for name in (EDITOR, WORKER)}
    require(job['mode'] == MODE and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Wrong guest input.')
    guest = runpy.run_path(str(HERE/'windows_guest.py'))
    guest['preflight']()
    session = guest['run_ps']('(Get-Process -Id $PID).SessionId | ConvertTo-Json')
    report = dict(standardUser=True, architecture='AMD64', session=session, sourceRevision=job['sourceRevision'],
                  sha256=pair, packageSha256=job['packageSha256'], reports={}, errors={})
    with tempfile.TemporaryDirectory(dir=work, prefix='albums-') as name:
        area = Path(name)
        observe(args.editor.with_name(WORKER), area, report)
        sys.path.insert(0, str(HERE))
        try:
            with tempfile.TemporaryDirectory(dir=area) as private:
                report['reports']['separators'] = separators(args.editor.with_name(WORKER), Path(private))
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__)[-5:]
            report['errors']['separators'] = dict(error=type(error).__name__,
                frames=[(Path(frame.filename).name, frame.lineno) for frame in frames])
    report['profilesRemoved'] = not area.exists()
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
