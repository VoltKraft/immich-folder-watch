"""Replay the portable worker fixtures in the private NTFS desktop session."""
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
CASES = ('connection_stop', 'download_clock', 'download_order', 'overlap_delete',
         'upload_new_stop', 'download_retry', 'album_unassign', 'cleanup_open_writer')
SCRIPTS = tuple(name + '.py' for name in (*CASES, 'connection_status', 'accepted_clock', 'cleanup_retry'))
ENTRY = """import runpy, sys
from pathlib import Path
script = Path(sys.argv.pop(1)).resolve(strict=True)
sys.path.insert(0, str(script.parent))
runpy.run_path(str(script), run_name='__main__')
"""


def exercise(area, worker, env, reports, errors):
    with worker.open('rb') as binary:
        image = hashlib.file_digest(binary, 'sha256').hexdigest()
    for case in CASES:
        command = [sys.executable, '-X', 'utf8', '-IB', '-c', ENTRY, HERE / (case + '.py'), worker]
        variants = {'result': ()}
        if case == 'download_clock':
            variants['result'] = ('--expected', 'atomic')
        elif case == 'cleanup_open_writer':
            # Keep the original live result key for archived reports.
            variants = {'scan': (), 'result': ('--live',), 'keep': ('--keep-after-upload',)}
        reports[case] = dict(worker=image)
        for field, flags in variants.items():
            label = case if field == 'result' else f'{case}.{field}'
            try:
                result = subprocess.run([*command, *flags], cwd=area, env=env,
                                        encoding='utf-8', capture_output=True, timeout=300)
                if result.returncode:
                    errors[label] = dict(exit=result.returncode, log=result.stderr[-1800:])
                    continue
                reports[case][field] = json.loads(result.stdout)
            except (ValueError, OSError, subprocess.TimeoutExpired) as error:
                errors[label] = type(error).__name__


def verify_writer(result, worker, *, live=True):
    held = result['secondsHeldAfterUpload']
    stamp = result['committedBeforeEdit']
    if ('failures' in result or result['workerSha256'] != worker or result['control'] is not False
            or result['live'] is not live or type(held) not in (int, float) or not math.isfinite(held)
            or (held < 11 if live else held != 0) or result['retainedAfterClose'] is not True
            or type(result['linksBeforeClose']) is not int or result['linksBeforeClose'] != 1
            or result['restoredMtime'] is not True or not isinstance(stamp, str)
            or datetime.fromisoformat(stamp).tzinfo is None
            or result['quietRestart'] is not True or result['originals'] != [
                '6977cb43c4d8dafcd327d5e188725d391b3f25d365894db09b74966c88d2574a',
                'ef5284881ab103e6884c054cbd8ef51c763d2881d2a21013e88931b6c5c148ae']):
        raise ValueError('Missing shared-writer retention or verified retry.')


def verify_keep(result, worker, originals):
    if result['workerSha256'] != worker or len(result['cases']) != 4:
        raise ValueError('Different worker or missing keep-after-upload case.')
    names = ('unchanged', 'edited', 'refused', 'baseline')
    expected = ([201], [201, 201], [201, 201, 200], None)
    for row, name, statuses in zip(result['cases'], names, expected, strict=True):
        edited = name in ('edited', 'refused')
        if (row['case'] != name or row['quietRestart'] is not True or row['restoredMtime'] is not True
                or row.get('uploadStatuses') != statuses or row['originals'] != (originals if edited else originals[:1])
                or not row['committedBeforeEdit']
                or (row['finalClock'] <= row['committedBeforeEdit'] if edited
                    else row['finalClock'] != row['committedBeforeEdit'])):
            raise ValueError('Unexpected retained upload history in ' + name)
        if name == 'baseline':
            if (row['mode'] != 'uploadNew' or row['independentFile'] is not True
                    or [row['previousSha256'], row['localSha256']] != originals):
                raise ValueError('An offline replacement must stay outside the new upload queue.')
        elif (row['retainedAfterClose'] is not True or row['asset'] != row['originals'][-1]
              or row['refusedAssignments'] != (originals[1:] if name == 'refused' else [])):
            raise ValueError('Missing retained file or incorrect album retry.')


def verify_writer_trials(row, worker, *, keep, scan):
    expected = {'worker', 'result'}
    if keep:
        expected.add('keep')
    if scan:
        expected.add('scan')
    if set(row) != expected or row['worker'] != worker:
        raise ValueError('Missing or unexpected shared-writer trial.')
    verify_writer(row['result'], worker)
    if scan:
        verify_writer(row['scan'], worker, live=False)
    if keep:
        verify_keep(row['keep'], worker, row['result']['originals'])


def verify(reports, worker, revision, *, open_writer=True, keep=True, scan=True):
    expected = set(CASES) if open_writer else set(CASES) - {'cleanup_open_writer'}
    if set(reports) != expected:
        raise ValueError('Missing or unexpected transfer trial.')
    data = {}
    for name, row in reports.items():
        result = row['result']
        if row['worker'] != worker or 'failures' in result:
            raise ValueError(f'Wrong worker or incomplete transfer case in {name}.')
        if name in ('connection_stop', 'download_clock', 'overlap_delete', 'album_unassign'):
            if result['workerSha256'] != worker:
                raise ValueError(f'Worker changed in {name}.')
        data[name] = result
    if open_writer:
        verify_writer_trials(reports['cleanup_open_writer'], worker, keep=keep, scan=scan)
    stop = data['connection_stop']
    if (stop['sourceRevision'] != revision or stop['previous'] is not False or stop['watchExit'] != 0
            or stop['statusAfterStop'] or len(stop['mappings']) != 1 or stop['unchangedAfterRestart'] != 1
            or stop['tempRemoved'] is not True):
        raise ValueError('Stop failed to preserve the interrupted upload.')
    clock = data['download_clock']
    quiet = clock['quietRestart']
    if (clock['expected'] != 'atomic' or len(set(clock['originalIds'])) != 2 or not clock['mappingRefused']
            or clock['before'] != clock['mappingRefused']
            or quiet['unchanged'] != 2 or any(quiet[k] != 0 for k in ('uploaded', 'downloaded', 'failed', 'pending'))):
        raise ValueError('The refused download changed the account clock or repeated on restart.')
    order = data['download_order']
    if (order['orders'] != {
            'oldestFirst': ['old', 'middle-one', 'middle-two', 'new', 'unknown-one', 'unknown-two'],
            'newestFirst': ['new', 'middle-one', 'middle-two', 'old', 'unknown-one', 'unknown-two']}
            or order['batch'] != 2 or not all(order[key] is True for key in (
                'existingAdoptionExcluded', 'excludedAlbumFileDidNotBlockSelectedPhoto',
                'incompletePeerPreservedLocalFile', 'concurrentEditPreserved',
                'missingRootPreservedLocalFile', 'identicalAndNestedRootsDownloadedOnce'))):
        raise ValueError('Unexpected cross-source download order or unsafe comparison.')
    overlap = data['overlap_delete']
    if (overlap['overlap']['nestedOriginalPreserved'] is not True
            or overlap['changed-during-pull']['concurrentCopyPreserved'] is not True
            or overlap['reoccupied-during-pull']['survivingAsset'] != 'local-id'):
        raise ValueError('Overlapping folder protection failed.')
    queue = data['upload_new_stop']
    if (set(queue) != {'batch', 'temporarilyUnavailable', 'replacementsWhileStopped', 'editedWhileRunning'}
            or any(item['firstExit'] or item['secondExit'] or item['allExpectedBytesReceivedOnce'] is not True
                   for item in queue.values())):
        raise ValueError('An upload-new arrival was lost or repeated.')
    retry = data['download_retry']
    if (retry['oldControl'] is not False or len(retry['savedMappings']) != 4
            or retry['downloadedOriginals'] != ['earlier', 'middle', 'later', 'repairable']):
        raise ValueError('Unexpected retry order or mapping count.')
    moved = {'stable', 'cold', 'held-writer', 'separate-inbox', 'album-folders', 'occupied-recovery-cleared'}
    retained = {'replaced-album', 'restore-membership', 'restore-after-hash', 'edit', 'occupied-name',
                'occupied-recovery', 'wrong-id', 'unreadable-peer', 'unsafe-peer-link'}
    albums = data['album_unassign']
    if set(albums) != moved | retained | {'workerSha256'}:
        raise ValueError('Incomplete album comparison.')
    for case in moved | retained:
        event = albums[case]
        if (event['firstLocalCopy'] != ('moved to recovery' if case in moved else 'preserved')
                or event['otherCopyIntact'] is not True or event['remoteOriginalIntact'] is not True
                or event['serverMutations'] != []):
            raise ValueError(f'Unexpected album removal in {case}.')
