"""Stage, run and verify the MSI/portable uploadNew comparison in an offline Windows guest."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback


HERE = Path(__file__).resolve().parent
WORKER = 'immich-folder-watch-worker.exe'
MODE = 'upload-new-in-place'
KIT_FILES = ('shipping-worker.json', 'msi-worker.zip', 'runtime.zip', 'queue-observer.json', 'QueueReference.dll')
MSI_INVENTORY = 'e76b89282d1d2eb9ff0fb9bc9aca08925d6d274961545cb4884107a8f253d1ed'
OBSERVER_INVENTORY = 'add6c1dcc13413eef9b146d4a0a4941788a3740b8131ab9c9786173bd9a8869d'
QUEUED_EDIT = '107e3955b6c62560ca9f5c94031367e427d46303'
COMMIT_EDIT = '38ed921dfec50b5d487bc96c90ce2124aba99f7a'
MAPPING_EDIT = '0e2739813656741a71b6a1222638ae322f29e89a'
INCOMPLETE_EDIT = '98cc6afe2fbe5bb306585a733a246aff424912af'
BATCH_EDIT = '44fb4fa42b348de1486359c37bc80fbe2d0d8920'
PARENT_EDIT = 'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d'
CLOSE_EDIT = '43976a0479b5139ecf1fe094486fcd25fff20d47'
NTFS_EDIT = 'f685f996f37dac4c818e0c3bd62e5eeeccef16cd'
PUBLICATION_EDIT = '1e7ddbf0afe509286597cd4ccfcfa2b820c5948f'
RUST_2862 = '239ac522b75e520faef213caf4c8eb60f67006d4'
RUST_2930 = '55eead6822509b025979cf925052a50540d51928'
HANDOFF_EDIT = '089b679d0bf7d2ad8dd049741880dc111fb9be71'
SEPARATION_EDIT = '04b07ae3bc045409d0c16af98aebc5d40e0700a6'
WAL_EDIT = '45924d7e08441ee5e244d18eb462d8bd6001cc9c'
HELD_SCRIPTS = ('upload_new_held_edits.py', 'upload_new_stop.py', 'upload_new_final_inventory.py', 'worker_flow.py')
COMMIT_SCRIPTS = HELD_SCRIPTS + ('upload_new_commit_edits.py',)
MAPPING_SCRIPTS = COMMIT_SCRIPTS + ('upload_new_mapping_edits.py',)
INCOMPLETE_SCRIPTS = MAPPING_SCRIPTS + ('upload_new_incomplete_owner.py',)
BATCH_SCRIPTS = INCOMPLETE_SCRIPTS + ('upload_batch_interval.py', 'upload_batch_overlap.py')


def edit_scripts(revision):
    return {QUEUED_EDIT: HELD_SCRIPTS, COMMIT_EDIT: COMMIT_SCRIPTS, MAPPING_EDIT: MAPPING_SCRIPTS,
            INCOMPLETE_EDIT: INCOMPLETE_SCRIPTS, BATCH_EDIT: BATCH_SCRIPTS,
            PARENT_EDIT: BATCH_SCRIPTS, CLOSE_EDIT: BATCH_SCRIPTS, NTFS_EDIT: BATCH_SCRIPTS,
            WAL_EDIT: BATCH_SCRIPTS, SEPARATION_EDIT: BATCH_SCRIPTS, HANDOFF_EDIT: BATCH_SCRIPTS,
            PUBLICATION_EDIT: BATCH_SCRIPTS, RUST_2862: BATCH_SCRIPTS, RUST_2930: BATCH_SCRIPTS}.get(revision, ())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(job, qa, kit, preflight, package, receipt, files):
    expected = json.loads(preflight.read_bytes())
    if expected['inputsOnly'] is not True or expected['portable'] != dict(
            revision=receipt['revision'], zipSha256=receipt['packageSha256'], workerSha256=receipt['entries'][WORKER]):
        raise ValueError('The NTFS input receipt belongs to a different portable package.')
    if digest(kit/'shipping-worker.json') != MSI_INVENTORY or digest(kit/'queue-observer.json') != OBSERVER_INVENTORY:
        raise ValueError('Expected the verified MSI file inventory and queue-observer build receipt.')
    destination = job/'kit'
    destination.mkdir()
    scripts = ('shipping-handover/windows/upload_new_ntfs.py', 'shipping-handover/windows/upload_order.py',
               'shipping-handover/windows/remote_time.py', 'windows_editor.py', 'windows_guest.py',
               'upload_queue_order.py', 'upload_new_replacement.py', 'overlapping_uploads.py', 'dotnet/OverlapReference.cs')
    scripts += edit_scripts(receipt['revision'])
    for source in [*(qa/name for name in scripts), *(kit/name for name in KIT_FILES)]:
        target = destination/source.name
        shutil.copyfile(source, target)
        files['kit/' + target.name] = digest(target)
    target = destination/'candidate.zip'
    shutil.copyfile(package, target)
    files['kit/candidate.zip'] = digest(target)
    checked = subprocess.check_output([sys.executable, '-IB', destination/'upload_new_ntfs.py', target,
                                       '--shipping', destination, '--observer', destination, '--check-inputs'])
    if json.loads(checked) != expected:
        raise ValueError('The staged MSI assemblies, observer, runtime or portable worker differ from the input receipt.')
    return expected


def verify_held_edits(observed, worker_sha):
    """Reconstruct the six native request sequences and NTFS mappings on the host."""
    expected = dict(workerSha256=worker_sha)
    sequences = {
        'mapped': ['prev', 'sent', 'edit'],
        'interrupted': ['sent', 'next', 'edit', 'next'],
        'committed': ['sent', 'next', 'next'],
        'remapped': ['prev', 'sent', 'edit', 'next', 'next'],
        'debounce': ['prev', 'edit'],
        'rejected': ['prev', 'sent', 'edit'],
    }
    for case, bodies in sequences.items():
        prefix = 'batch\\' if case in ('committed', 'interrupted') else ''
        live = b'sent' if case == 'committed' else b'edit'
        rows = [[prefix + 'live.jpg', hashlib.sha256(live).hexdigest(), 0, 0]]
        if 'next' in bodies:
            rows.append([prefix + 'next.jpg', hashlib.sha256(b'next').hexdigest(), 0, 0])
        expected[case] = dict(nativeWatchSources=1, requests=len(bodies), received=bodies,
                              afterRestart=rows, repeatedUploads=0)
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError('Missing or inconsistent queued uploadNew edits on NTFS.')


def verify_commit_edits(observed, worker_sha):
    """Reconstruct HTTP bodies, NTFS identities and committed SQLite IDs at all three checkpoints."""
    error = 'Missing or inconsistent SQLite commit edits on NTFS.'
    if not isinstance(observed, dict) or not isinstance(observed.get('cases'), dict):
        raise ValueError(error)
    expected = dict(workerSha256=worker_sha, cases={})
    sent = hashlib.sha256(b'sent').hexdigest()
    edited = hashlib.sha256(b'edit').hexdigest()
    stamp = 1700000001000000000
    for case in ('in-place', 'atomic', 'previous', 'live', 'unchanged', 'new-time'):
        record = observed['cases'].get(case)
        if not isinstance(record, dict) or not all(isinstance(record.get(k), dict) for k in ('before', 'after')):
            raise ValueError(error)
        size = record.get('journalBytes')
        before, after = (record[k].get('file') for k in ('before', 'after'))
        if (type(size) is not int or size <= 512 or any(type(v) is not int or v <= 0 for v in (before, after))
                or (before != after) != (case == 'atomic')):
            raise ValueError(error)
        bodies = (['prev'] if case == 'previous' else []) + ['sent'] + ([] if case == 'unchanged' else ['edit'])
        current = sent if case == 'unchanged' else edited
        rows = [['live.jpg', current, 0, 0]]
        first = int(case not in ('live', 'unchanged'))
        expected['cases'][case] = dict(
            passed=True, nativeWatchSources=1, periodicOnlySources=0, journalBytes=size,
            before=dict(file=before, sha256=sent, mtimeNs=stamp),
            after=dict(file=after, sha256=current, mtimeNs=stamp + (10**9 if case == 'new-time' else 0)),
            received=[[201, body] for body in bodies], expectedId=current,
            afterStop=[['live.jpg', edited if case == 'live' else sent, 0, 0]],
            scans=[dict(uploaded=first, mappings=rows), dict(uploaded=0, mappings=rows)])
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(error)


def verify_mapping_edits(observed, worker_sha, *, stable_album=False):
    """Reconstruct the busy lookup, album selection and live retry on the host."""
    error = 'Missing or inconsistent uploadNew mapping edits on NTFS.'
    expected = dict(workerSha256=worker_sha, cases={})
    ids = {body: hashlib.sha256(body.encode('ascii')).hexdigest() for body in ('prev', 'edit', 'gate')}

    def row(actual, body, album=''):
        # Windows can preserve a different spelling of the same ASCII filename.
        path, _, _, _, _, _, stamp = actual
        name, index = ('gate.jpg', 2) if body == 'gate' else ('live.jpg', 1)
        if (not isinstance(path, str) or not path.isascii() or path.lower() != name
                or not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', stamp)):
            raise ValueError(error)
        return [path, ids[body], 0, 0, album, index, stamp]

    cases = ('locked', 'locked-stop', 'album', 'rejected-live')
    if stable_album:
        cases += ('owner-first',)
    for case in cases:
        record = dict(passed=True, nativeWatchSources=1, periodicOnlySources=0, stopExit=0)
        expected['cases'][case] = record
        try:
            data = observed['cases'][case]
            first, second = data['scans']
            if case == 'rejected-live':
                edited = [row(data['beforeStop'][0], 'edit')]
                received = [[503, 'sent'], [201, 'edit']]
                record.update(barrier=dict(rejectedStatus=503, mappingBusy=True, pending=1),
                              staleReports=0, receivedBeforeStop=received, received=received,
                              beforeStop=edited, afterStop=edited,
                              scans=[dict(uploaded=0, mappings=edited, assignments=[]) for _ in range(2)])
                continue
            previous = [row(data['previous'][0], 'prev')]
            record.update(previous=previous, afterStop=previous, afterSave=previous)
            if case in ('album', 'owner-first'):
                # The second source can refresh album metadata. Only the edit may be assigned.
                assignment = [['one', ids['edit']]]
                repeat = len(second['assignments'])
                album = second['mappings'][0][4]
                if repeat not in (1, 2) or album not in ('', 'A'):
                    raise ValueError(error)
                if stable_album and (repeat != 1 or second['mappings'] != first['mappings']):
                    raise ValueError(error)
                record.update(barrier=None, received=[[201, 'prev'], [201, 'sent'], [201, 'edit']],
                              scans=[dict(uploaded=1, mappings=[row(first['mappings'][0], 'edit', 'A')],
                                          assignments=assignment),
                                     dict(uploaded=0, mappings=[row(second['mappings'][0], 'edit', album)],
                                          assignments=assignment * repeat)])
            else:
                gate, live = first['mappings']
                edited = [row(gate, 'gate'), row(live, 'edit')]
                record.update(barrier=dict(processed=2, failed=2, gateStatus=503, mappingBusy=True,
                                           lockedThroughStop=case == 'locked-stop'),
                              received=[[201, 'prev'], [503, 'gate'], [201, 'edit'], [201, 'gate']],
                              scans=[dict(uploaded=n, mappings=edited, assignments=[]) for n in (2, 0)])
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValueError(error) from exc
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(error)


def verify_incomplete_owner(observed, worker_sha, *, stable_album=False):
    """Compare both orders with the prior row and all three scans, including the independent source."""
    error = 'Missing or inconsistent incomplete owner inventory on NTFS.'
    expected = dict(workerSha256=worker_sha, cases={})
    ids = {body: hashlib.sha256(body.encode('ascii')).hexdigest() for body in ('prev', 'edit', 'free')}
    initial = [[201, body] for body in ('prev', 'sent', 'free')]

    def row(actual, body, album=''):
        stamp = actual[6]
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', stamp):
            raise ValueError(error)
        name, index = ('new.jpg', 2) if body == 'free' else ('live.jpg', 1)
        return [name, ids[body], 0, 0, album, index, stamp]

    for case in ('owner-first', 'album-first'):
        try:
            data = observed['cases'][case]
            partial, recovery, repeat = data['scans']
            previous = row(data['previous'][0], 'prev')
            free = row(partial['mappings'][1], 'free')
            reason, = partial['errors']
            if not isinstance(reason, str) or not reason.endswith(r'\media: watch tree exceeds 128 levels'):
                raise ValueError(error)
            scans = [dict(uploaded=1, failed=1, pending=0, downloaded=0, errors=[reason], mappings=[previous, free],
                          assignments=[], received=initial)]
            for scan, count in ((recovery, 1), (repeat, 0)):
                album = 'A' if stable_album or count or case == 'owner-first' else ''
                edited = row((recovery if stable_album else scan)['mappings'][0], 'edit', album)
                assignments = [['one', ids['edit']]] * (2 if not stable_album and not count and album else 1)
                scans.append(dict(uploaded=count, failed=0, pending=0, downloaded=0, errors=[], mappings=[edited, free],
                                  assignments=assignments, received=initial + [[201, 'edit']]))
            expected['cases'][case] = dict(passed=True, nativeWatchSources=1, periodicOnlySources=0, stopExit=0,
                                           previous=[previous], scans=scans)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValueError(error) from exc
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(error)


def verify_overlap_batches(observed, worker_sha):
    """Reconstruct the twelve native batch checks, including the second scan."""
    error = 'Missing or inconsistent overlapping upload batches on NTFS.'

    def seconds(value):
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError(error)
        return value

    expected = dict(workerSha256=worker_sha, maxBatchSize=2, intervalSeconds=16, previous=False, rust=[])
    order = [(mode, count, first) for mode in (None, 'uploadNew', 'uploadAll')
             for count in (1, 2) for first in (False, True)]
    try:
        for case, (mode, count, first) in zip(observed['rust'], order, strict=True):
            names = ['first.jpg', 'second.jpg'][:count]
            queue = case['pending']
            sent = case['uploadsByReport']
            if (not isinstance(queue, list) or not all(type(n) is int and n >= 0 for n in queue)
                    or not isinstance(sent, list) or len(sent) != len(queue)
                    or not all(type(n) is int and n >= 0 for n in sent) or [n for n in sent if n] != [count]
                    or not queue or queue[0] or queue[-1] or sent[0]
                    or not any(queue[:next(i for i, n in enumerate(sent) if n)])
                    or (count == 1 and queue[sent.index(1)-1] != 1)):
                raise ValueError(error)
            arrival = seconds(case['arrivalFromLaunch'])
            start = seconds(case['firstFromLaunch'])
            uploads = case['uploads']
            times = [seconds(upload['secondsFromArrival']) for upload in uploads]
            if (arrival >= 4 or sorted(upload['name'] for upload in uploads) != names
                    or times != sorted(times) or abs(arrival + times[0] - start) > 1e-6
                    or (count == 1 and not 15.5 <= start < 22) or (count == 2 and arrival + times[-1] >= 15)):
                raise ValueError(error)
            rows = [['child' if mode and first else 'pictures',
                     ('Child/' if mode and not first else '') + name, 'Child', 'id-' + name] for name in names]
            saved = []
            for name, (asset, rowid, stamp) in zip(names, case['checkpoints'], strict=True):
                if (asset != 'id-' + name or type(rowid) is not int or rowid <= 0 or not isinstance(stamp, str)
                        or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', stamp)):
                    raise ValueError(error)
                saved.append([asset, rowid, stamp])
            if len({r[1] for r in saved}) != count:
                raise ValueError(error)
            assignments = [['Child', name] for name in names]
            expected['rust'].append(dict(childMode=mode, albumFirst=first, originals=count,
                                         nativeWatchSources=2, pending=queue, uploadsByReport=sent, firstFromLaunch=start,
                                         arrivalFromLaunch=arrival,
                                         uploads=[dict(name=u['name'], secondsFromArrival=t)
                                                  for u, t in zip(uploads, times)], mappings=rows,
                                         watchAssignments=assignments, checkpoints=saved,
                                         restart=dict(uploaded=0, failed=0, pending=0, mappings=rows, posts=names,
                                                      checkpoints=saved, assignments=assignments)))
    except (KeyError, IndexError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError(error) from exc
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(error)


def verify(inputs, report, qa):
    expected = inputs['ntfsInputs']
    if (report['portable'] != expected['portable'] or report['msiInputs'] != expected['msiInputs']
            or report['inputsOnly'] is not False):
        raise ValueError('The native result does not refer to the verified MSI and ZIP inputs.')
    fixture = runpy.run_path(str(qa/'shipping-handover/windows/upload_new_ntfs.py'))
    originals = fixture['ORIGINALS']
    hashes = {n: hashlib.sha256(body).hexdigest() for n, body in originals.items()}
    for side in ('shipping', 'rust'):
        case = report[side]
        if 'error' in case:
            raise ValueError(f"{side}: {case['error']}")
        ids = case['baselineIdentities']
        if (set(ids) != set(fixture['BEFORE']) or len({i['file'] for i in ids.values()}) != len(ids)
                or any(not i['file'] or i['size'] != len(originals[n]) or i['mtimeNs'] != fixture['STAMP']
                       for n, i in ids.items()) or case['originalSha256'] != hashes):
            raise ValueError(f'{side} did not retain the expected NTFS originals.')
        admitted = case['admitted']
        rows = case['committedBeforeRestart']
        final = case['finalRows']
        restart = 'after-restart.jpg'
        if (admitted != sorted(set(admitted)) or not {'arrival.jpg', 'after-events.jpg'} <= set(admitted)
                or not set(admitted) <= hashes.keys() - {'untouched.jpg', restart}
                or case['editedOriginalAdmitted'] != ('edited.jpg' in admitted)
                or Counter(case['uploaded']) != Counter([*admitted, restart]) or case['repeatedUploads'] != 0
                or Counter(r[1] for r in rows) != Counter(admitted)
                or Counter(r[1] for r in final) != Counter(case['uploaded'])
                or any(r[2] != 'id-' + r[1] or r[3] != len(originals[r[1]]) for r in final)
                or [r for r in final if r[1] != restart] != rows
                or len(case['beforeClock']) != 1 or len(case['finalClock']) != 1):
            raise ValueError(f'{side} returned unexpected uploads or SQLite history across restart.')
    if report['sameAdmissions'] is not True or report['shipping']['admitted'] != report['rust']['admitted']:
        raise ValueError('The MSI and portable workers admitted different files. Both native observations were saved.')
    scripts = edit_scripts(inputs['revision'])
    if 'upload_new_held_edits.py' in scripts:
        verify_held_edits(report.get('heldEdits'), expected['portable']['workerSha256'])
    elif 'heldEdits' in report:
        raise ValueError('Unexpected queued edit observation for an earlier worker.')
    if 'upload_new_commit_edits.py' in scripts:
        verify_commit_edits(report.get('commitEdits'), expected['portable']['workerSha256'])
    elif 'commitEdits' in report:
        raise ValueError('Unexpected SQLite commit edit observation for an earlier worker.')
    if 'upload_new_mapping_edits.py' in scripts:
        verify_mapping_edits(report.get('mappingEdits'), expected['portable']['workerSha256'],
                             stable_album='upload_batch_overlap.py' in scripts)
    elif 'mappingEdits' in report:
        raise ValueError('Unexpected uploadNew mapping edit observation for an earlier worker.')
    if 'upload_new_incomplete_owner.py' in scripts:
        verify_incomplete_owner(report.get('incompleteOwner'), expected['portable']['workerSha256'],
                                stable_album='upload_batch_overlap.py' in scripts)
    elif 'incompleteOwner' in report:
        raise ValueError('Unexpected incomplete owner inventory for an earlier worker.')
    if 'upload_batch_overlap.py' in scripts:
        verify_overlap_batches(report.get('overlapBatches'), expected['portable']['workerSha256'])
    elif 'overlapBatches' in report:
        raise ValueError('Unexpected overlapping upload batches for an earlier worker.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or args.editor != work/'app/immich-folder-watch.exe' or args.output.parent != work):
        parser.error('Expected the disposable Windows x64 standard-user desktop.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {n: digest(args.editor.parent/n) for n in (args.editor.name, WORKER)}
    if job['mode'] != MODE or pair != job['packageExecutables']:
        raise ValueError('Different worker or job on the standard desktop.')
    kit = HERE/'kit'
    fixture = runpy.run_path(str(kit/'upload_new_ntfs.py'))
    with tempfile.TemporaryDirectory(dir=work, prefix='upload-new-') as name:
        area = Path(name)
        fixture['require_local_ntfs'](area)
        worker, portable = fixture['portable'](kit/'candidate.zip', area)
        with fixture['shipping_command'](kit, kit, area) as (command, msi):
            if dict(portable=portable, msiInputs=msi, inputsOnly=True) != job['ntfsInputs']:
                raise ValueError('The executable inputs on the guest differ from the checked host inputs.')
            result = dict(sourceRevision=job['sourceRevision'], sha256=pair, standardUser=True,
                          architecture=platform.machine(), portable=portable, msiInputs=msi, inputsOnly=False)
            for side, observer in (('shipping', command), ('rust', None)):
                try:
                    result[side] = fixture['case'](worker, area/side, observer)
                except Exception:
                    result[side] = dict(error=traceback.format_exc()[-3000:])
            result['sameAdmissions'] = (all('admitted' in result[side] for side in ('shipping', 'rust'))
                                        and result['shipping']['admitted'] == result['rust']['admitted'])
        scripts = edit_scripts(portable['revision'])
        for field, helper in (('heldEdits', 'upload_new_held_edits.py'), ('commitEdits', 'upload_new_commit_edits.py'),
                              ('mappingEdits', 'upload_new_mapping_edits.py'),
                              ('incompleteOwner', 'upload_new_incomplete_owner.py')):
            if helper not in scripts:
                continue
            try:
                edits = runpy.run_path(str(kit/helper))
                options = {}
                if field == 'mappingEdits' and 'upload_batch_overlap.py' in scripts:
                    options['cases'] = edits['BOTH_ORDERS']
                result[field] = edits['run'](worker, root=area, **options)
            except Exception:
                # Preserve the preceding MSI comparison even if a queue assertion fails.
                result[field] = dict(error=traceback.format_exc()[-3000:])
        if 'upload_batch_overlap.py' in scripts:
            try:
                data = subprocess.check_output([sys.executable, '-IB', kit/'upload_batch_overlap.py', worker,
                                                '--work-root', area],
                                               cwd=area, timeout=300)
                result['overlapBatches'] = json.loads(data)
            except Exception:
                result['overlapBatches'] = dict(error=traceback.format_exc()[-3000:])
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
