"""Stop a disposable album worker and inspect its completed NTFS and SQLite operations."""
import argparse
import base64
from contextlib import closing, contextmanager
import ctypes
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import zlib


OLD_REVISION = '5ec834d7e8f1f9ae0b475ba57681cc2817f0cfd0'
OLD_ZIP = 'e3dccd13439462057c86e1777785465381d9767bcb086aa6fd6d0cc8c5ad2dbb'
WORKER = 'immich-folder-watch-worker.exe'
MARK = 'status,last_synchronized_at_utc,tombstone_expires_at_utc'
SQLITE_SUFFIXES = ('','-journal','-wal','-shm')
trace_path = None
trace_report = {}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def database(root):
    return root / 'profile/active/sync-state.db'


def family(root):
    base=database(root)
    evidence={}
    for suffix in SQLITE_SUFFIXES:
        path=base.with_name(base.name+suffix)
        try:
            with path.open('rb') as f:
                evidence[path.name]=dict(bytes=os.fstat(f.fileno()).st_size,
                                         first128Sha256=hashlib.sha256(f.read(128)).hexdigest())
        except FileNotFoundError:
            evidence[path.name]=None
        except PermissionError as err:
            evidence[path.name]=dict(permissionError=err.errno)
    return evidence


def trace(root, phase, **details):
    if trace_path is not None:
        trace_report['observations'].append(dict(profile=str(root),phase=phase,family=family(root),**details))
        trace_path.write_text(json.dumps(trace_report,ensure_ascii=True),encoding='utf-8')


def finished(root, name, result):
    if trace_path is not None:
        trace_report['finishedCases'][name]=result
        trace(root,'completed-case',case=name)


@contextmanager
def copied_database(root):
    # A SQLite reader can create or clean up WAL companion files even when its
    # queries are read-only. Inspect completed native state only on a byte copy.
    base=database(root)
    with tempfile.TemporaryDirectory(prefix='stopped-sqlite-',dir=root) as tmp:
        target=Path(tmp)/base.name
        for suffix in SQLITE_SUFFIXES:
            source=base.with_name(base.name+suffix)
            if source.is_file():
                shutil.copyfile(source,target.with_name(target.name+suffix))
        with closing(sqlite3.connect(target)) as reader:
            reader.execute('PRAGMA schema_version').fetchone()
        yield target


def preserve_rollback(root):
    base=database(root)
    saved={}
    for suffix in SQLITE_SUFFIXES:
        path=base.with_name(base.name+suffix)
        if path.is_file():
            assert path.stat().st_size<=128*1024
            data=path.read_bytes()
            saved[path.name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                                  zlibBase64=base64.b64encode(zlib.compress(data)).decode('ascii'))
    return saved


def stopped_state(fixture, root):
    with copied_database(root) as copy:
        return fixture['trial']['snapshot'](root, copy)


def read_mark(root, rowid, *, live=False):
    if not live:
        with copied_database(root) as copy, closing(sqlite3.connect(copy)) as db:
            return db.execute('SELECT '+MARK+' FROM sync_entries WHERE rowid=?', (rowid,)).fetchone()
    with closing(sqlite3.connect(database(root).as_uri()+'?mode=ro', uri=True)) as db:
        return db.execute('SELECT '+MARK+' FROM sync_entries WHERE rowid=?', (rowid,)).fetchone()


def metadata(root, source=None):
    if source is None:
        with copied_database(root) as copy:
            return metadata(root,copy)
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as db:
        return dict(columns=[c[1] for c in db.execute('PRAGMA table_info(sync_entries)')],
                    rows=[list(r) for r in db.execute('SELECT rowid,* FROM sync_entries ORDER BY rowid')],
                    clocks=[list(r) for r in db.execute('SELECT * FROM sync_account_status ORDER BY rowid')])


def saved_history(root, initial, mark):
    backups=sorted((root/'profile/backups').glob('ifw-backup-*/snapshot.db'))
    assert backups
    latest=backups[-1]
    sequence=int(latest.parent.name.removeprefix('ifw-backup-'),16)
    stamp=mark[1]
    assert len(stamp)==33 and stamp[19]=='.' and stamp.endswith('+00:00') and stamp[20:27].isdigit()
    seconds=datetime.fromisoformat(stamp[:19])-datetime(1,1,1)
    marked=(seconds.days*86400+seconds.seconds)*10_000_000+int(stamp[20:27])
    assert sequence<=marked, 'The supporting recovery generation must precede the interrupted removal.'
    saved=metadata(root,latest)
    assert saved==initial, (root.name, latest.parent.name, len(saved['rows']), len(initial['rows']),
                            saved['clocks']==initial['clocks'],saved['rows']==initial['rows'])
    members={}
    for path in (root/'profile').glob('album-members-*.pending'):
        data=path.read_bytes()
        assert data[:8]==b'IFWMEM01' and hashlib.sha256(data[:-32]).digest()==data[-32:]
        members[path.name]=dict(sha256=sha(path),rows=(len(data)-80)//120)
    assert members and max(value['rows'] for value in members.values())>=2
    return dict(generation=latest.parent.name,generationTicks=str(sequence),markedAtTicks=str(marked),snapshotSha256=sha(latest),
                manifestSha256=sha(latest.with_name('recovery.manifest')),
                bothCompleteRowsAndClockMatch=True,membershipJournals=members)


@contextmanager
def subject(fixture, worker, root):
    root.mkdir()
    trial = fixture['trial']
    with trial['receiver'](fixture['DuplicatePeer']) as peer:
        argv, env = trial['prepare'](worker, root, peer)
        initial = trial['start'](argv, env, lambda r:r['downloaded']==2 and r['failed']==0)
        trace(root,'after-initial-watch-stop')
        before = stopped_state(fixture,root)
        assert before['local'] and before['survivor'] and before['local']['fileId'] != before['survivor']['fileId']
        assert before['local']['sha256']==before['survivor']['sha256']==hashlib.sha256(trial['PHOTO']).hexdigest()
        assert before['recovery'] is None and not peer.mutations
        peer.assets[fixture['ASSET']]['albums'].remove(fixture['FIRST'])
        yield argv, env, peer, before, initial


@contextmanager
def scanning(argv, env):
    proc = subprocess.Popen([*argv, 'scan'], env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=15)


def stop_own_scan(proc):
    if proc.poll() is not None:
        raise RuntimeError('The selected scan exited before the intended filesystem boundary.')
    proc.kill()
    code = proc.wait(timeout=12)
    assert code != 0
    return dict(workerPid=proc.pid, terminated=True, exit=code)


def scan(fixture, argv, env, root, peer, *, observe_rollback=False):
    trace(root,'before-cold-scan')
    proc = subprocess.run([*argv,'scan'], env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=100, check=False)
    streams = ({'stdoutBase64':base64.b64encode(proc.stdout).decode('ascii'),
                'stderrBase64':base64.b64encode(proc.stderr).decode('ascii'),
                'diagnostic':proc.stderr.decode('utf-8','replace')} if proc.returncode or not proc.stdout else {})
    trace(root,'after-cold-scan',exit=proc.returncode,**streams)
    assert proc.returncode in (0,1), proc.stderr[-256:]
    if not proc.stdout.strip():
        if (observe_rollback and proc.returncode==1
                and json.loads(proc.stderr)=={'error':'the database journal requires inspection'}):
            files=family(root)
            assert files['sync-state.db-journal']['bytes']>=512 and files['sync-state.db-wal'] is None
            return dict(exit=1,earlyRefusal=json.loads(proc.stderr),family=files,state=stopped_state(fixture,root),
                        memberships=sorted(peer.assets[fixture['ASSET']]['albums']),mutations=list(peer.mutations))
        raise RuntimeError(f'{root.parent.name}/{root.name}: scan returned {proc.returncode} before its report: '
                           +proc.stderr.decode('utf-8','replace')[-1400:])
    report = json.loads(proc.stdout)
    assert bool(report['failed']) == bool(proc.returncode)
    return dict(exit=proc.returncode, report=report, state=stopped_state(fixture,root),
                memberships=sorted(peer.assets[fixture['ASSET']]['albums']),
                mutations=list(peer.mutations), originals=list(peer.originals))


def capture_old(fixture, argv, env, root, peer, rowid):
    """Observe the old worker's own SQLite commit, then terminate only this scan."""
    original = threading.Event()
    peer.on_original = original.set
    with closing(sqlite3.connect(database(root).as_uri()+'?mode=ro', uri=True)) as reader, scanning(argv,env) as proc:
        assert original.wait(35), 'Old worker did not fetch the selected original.'
        deadline = time.monotonic()+15
        query = 'SELECT '+MARK+' FROM sync_entries WHERE rowid=?'
        while time.monotonic()<deadline:
            mark = reader.execute(query, (rowid,)).fetchone()
            if mark and mark[0]==1:
                # The child may naturally finish between observing its row and
                # terminating it. An exit of zero identifies the later boundary.
                running = proc.poll() is None
                if running:
                    proc.kill()
                code = proc.wait(timeout=12)
                assert running or code==0, 'The control worker exited with an unrelated error.'
                stop = dict(workerPid=proc.pid,terminated=running and code!=0,exit=code)
                trace(root,'old-worker-exit-before-reader-close',**stop)
                return dict(**stop, mark=list(mark), state=stopped_state(fixture,root))
            if proc.poll() is not None:
                raise RuntimeError('Old scan ended without committing the expected tombstone.')
        raise TimeoutError('No native tombstone from the old scan.')


def apply_observed_mark(root, rowid, mark):
    """Reconstruct only the three values the former worker changed before its move."""
    before = metadata(root)
    with closing(sqlite3.connect(database(root))) as conn:
        with conn:
            changed = conn.execute('UPDATE sync_entries SET status=?,last_synchronized_at_utc=?,'
                                   'tombstone_expires_at_utc=? WHERE rowid=? AND status=0 AND tombstone_expires_at_utc IS NULL',
                                   (*mark,rowid))
            assert changed.rowcount==1
    after = metadata(root)
    expected = json.loads(json.dumps(before))
    row, = (r for r in expected['rows'] if r[0]==rowid)
    for name,value in zip(MARK.split(','),mark,strict=True):
        row[1+expected['columns'].index(name)] = value
    assert after==expected and read_mark(root,rowid)==tuple(mark)
    return dict(columns=MARK.split(','),beforeSha256=hashlib.sha256(json.dumps(before).encode()).hexdigest(),
                afterSha256=hashlib.sha256(json.dumps(after).encode()).hexdigest())


def old_state(fixture, old, destination, work, *, without_witness=False):
    # Both profiles exist BEFORE the old release emits its tombstone. If NTFS
    # wins the race against process termination, the untouched second profile
    # can receive these precise, later values without moving either local file.
    with subject(fixture,old,work/'untouched') as spare, subject(fixture,old,work/'cut') as original:
        argv, env, peer, before, initial = original
        prepared={folder:metadata(work/folder) for folder in ('untouched','cut')}
        # Both legitimate checkpoints must predate the old worker's removal
        # timestamp. Let the spare's own scanner create its ordinary checkpoint
        # and stop it at the private original GET before starting the other scan.
        spare_argv,spare_env,spare_peer,spare_before,_ = spare
        reached,release=threading.Event(),threading.Event()
        def at_original():
            reached.set()
            assert release.wait(25)
        spare_peer.on_original=at_original
        with scanning(spare_argv,spare_env) as proc:
            try:
                assert reached.wait(35)
                spare_stop=stop_own_scan(proc)
            finally:
                release.set()
        trace(work/'untouched','old-worker-stopped-at-original-response',**spare_stop)
        assert stopped_state(fixture,work/'untouched')==spare_before and not spare_peer.mutations
        rowid = before['mappings']['first']['rowId']
        observed = capture_old(fixture,argv,env,work/'cut',peer,rowid)
        state = observed['state']
        assert state['mappings']['first']['status']==1 and state['clock']==before['clock'] and not peer.mutations
        assert state['survivor']==before['survivor'] and state['mappings']['second']==before['mappings']['second']
        mode = 'native-process-stop'
        root = work/'cut'
        reconstruction = None
        if state['local'] != before['local'] or state['recovery'] is not None or not observed['terminated']:
            root = work/'untouched'
            argv, env, peer, before, initial = spare
            rowid = before['mappings']['first']['rowId']
            reconstruction = apply_observed_mark(root,rowid,observed['mark'])
            reconstruction['preparationAtOriginalRequest']=spare_stop
            mode = 'reconstructed-from-native-tombstone'
        trace(root,'old-removal-state-before-restart',mode=mode)
        cut = stopped_state(fixture,root)
        assert cut['local']==before['local'] and not cut['recovery'] and cut['clock']==before['clock']
        assert cut['survivor']==before['survivor'] and cut['mappings']['second']==before['mappings']['second']
        assert cut['mappings']['first']['status']==1 and not peer.mutations
        history=saved_history(root,prepared[root.name],observed['mark'])
        held_aside={}
        if without_witness:
            absent=work/'excluded-membership'
            absent.mkdir()
            for name in history['membershipJournals']:
                path=root/'profile'/name
                path.rename(absent/name)
                held_aside[name]=sha(absent/name)
            assert not list((root/'profile').glob('album-members-*.pending'))
        argv[0] = str(destination)
        first = scan(fixture,argv,env,root,peer)
        again = scan(fixture,argv,env,root,peer)
        assert not peer.assets[fixture['ASSET']]['trashed'] and peer.assets[fixture['ASSET']]['bytes']==fixture['trial']['PHOTO']
        return dict(sourceMode=mode,attempt=observed,reconstruction=reconstruction,initial=initial,
                    history=history,membershipRemovedBeforeNextStart=held_aside,
                    before=before,afterCut=cut,nextStart=first,secondStart=again)


def wait_for(predicate, seconds, failure):
    end = time.monotonic()+seconds
    while time.monotonic()<end:
        result = predicate()
        if result:
            return result
        time.sleep(.002)
    raise TimeoutError(failure)


def journal_set(profile):
    generations = {}
    for path in profile.glob('album-removals-*.pending'):
        data = path.read_bytes()
        # A removal retains three 120-byte records for identity, content and
        # completion times. The 48-byte header and trailing SHA also cover an
        # empty generation after a superseded observation.
        if (len(data) not in (80,440) or data[:8]!=b'IFWREM01'
                or hashlib.sha256(data[:-32]).digest()!=data[-32:]):
            raise ValueError('Invalid removal history in the synthetic profile.')
        if len(data)==440 and ([data[n] for n in (48,168,288)]!=[0,1,2]
                or data[49:136]!=data[169:256]):
            raise ValueError('The removal identity, contents and completion time are not paired.')
        generation = int.from_bytes(data[40:48],'big')
        if not generation or path.name!=f'album-removals-{data[8:40].hex()}-{generation%2}.pending':
            raise ValueError('Removal history scope or generation differs from its name.')
        generations[path] = data
    assert len(generations)<=2
    return generations


def pending_document(profile):
    versions = journal_set(profile)
    if not versions:
        return None
    path=max(versions,key=lambda k:int.from_bytes(versions[k][40:48],'big'))
    return path if len(versions[path])==440 else None


def published_intent(profile):
    # NTFS may expose a new slot before its writer has finished publishing
    # the checksummed bytes. No unvalidated document can release the test.
    try:
        return pending_document(profile)
    except (FileNotFoundError,PermissionError,ValueError):
        return None


def restore_precommit(root, observed, prior, rowid):
    # Only the two certified slots of this already-stopped synthetic attempt
    # are eligible. A later empty generation would supersede the saved one.
    saved = next(iter(observed)).parent
    current = journal_set(root/'profile')
    names = {path.name.rsplit('-',1)[0] for path in observed}
    for path,data in current.items():
        assert path.parent==saved and path.name.rsplit('-',1)[0] in names
        if observed.get(path)!=data:
            path.unlink()
    for path,data in observed.items():
        if not path.exists():
            with path.open('xb') as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
    mark = read_mark(root,rowid)
    assert mark[0] in (0,1)
    if mark!=prior:
        assert mark[0]==1
        with closing(sqlite3.connect(database(root))) as conn:
            with conn:
                rowcount = conn.execute('UPDATE sync_entries SET status=?,last_synchronized_at_utc=?,'
                                        'tombstone_expires_at_utc=? WHERE rowid=? AND status=1 '
                                        'AND last_synchronized_at_utc=? AND tombstone_expires_at_utc=?',
                                        (*prior,rowid,mark[1],mark[2])).rowcount
                assert rowcount==1
    assert journal_set(root/'profile')==observed and read_mark(root,rowid)==prior
    return dict(observedPostStopMark=mark,restoredMark=prior,pendingSha256=sha(pending_document(root/'profile')))


def candidate_cut(fixture, worker, root, phase, *, completed=False):
    trial = fixture['trial']
    with subject(fixture,worker,root) as (argv,env,peer,before,initial):
        rowid = before['mappings']['first']['rowId']
        prior = read_mark(root,rowid)
        original_database = metadata(root)
        assert prior[0]==0 and prior[2] is None
        reached, release = threading.Event(),threading.Event()
        def gate():
            reached.set()
            assert release.wait(25), 'Test never released its single synthetic original response.'
        peer.on_original = gate
        profile = root/'profile'
        first_path = root/'first/photo.jpg'
        source = 'native-process-stop'
        reconstruction = None
        with trial['watch']['monitoring'](argv, env) as (proc,reports), closing(sqlite3.connect(database(root))) as writer:
            try:
                assert reached.wait(35), 'New worker did not verify the selected remote original.'
                writer.execute('BEGIN IMMEDIATE')
                release.set()
                try:
                    record = wait_for(lambda: published_intent(profile),18,'No complete checksummed album-removal intent before the SQLite writer reservation.')
                except TimeoutError as error:
                    slots = [(p.name,len(d),d[:8].hex(),hashlib.sha256(d[:-32]).digest()==d[-32:])
                             for p in profile.glob('album-removals-*.pending') for d in [p.read_bytes()]]
                    emitted=[]
                    while not reports.empty():
                        item=reports.get_nowait()
                        if item:
                            emitted.append(item.get('errors',[]))
                    raise TimeoutError(f'{error} slots={slots}, workerErrors={emitted[-2:]}') from error
                observed = journal_set(profile)
                payload = record.read_bytes()
                assert payload and first_path.exists() and read_mark(root,rowid,live=True)==prior
                if phase=='after-move':
                    writer.rollback()
                    # Check promptly while the worker is in its short commit
                    # interval. If SQLite has to retry, switch to low-rate checks.
                    soon = time.monotonic() + 0.1
                    while first_path.exists() and time.monotonic()<soon:
                        pass
                    if first_path.exists():
                        wait_for(lambda:not first_path.exists(),25,'The published original did not enter recovery after releasing SQLite.')
                if completed:
                    trial['watch']['wait_report'](reports,lambda r:not r['failed'] and not first_path.exists(),timeout=35)
                    code=trial['watch']['stop'](proc)
                    assert code==0, proc.stderr.read()
                    terminated=dict(workerPid=proc.pid,terminated=False,exit=code)
                else:
                    terminated = stop_own_scan(proc)
                trace(root,'immediately-after-native-stop',phaseRequested=phase,**terminated)
            finally:
                release.set()
                writer.rollback()
        trace(root,'after-outer-writer-closed',phaseRequested=phase)
        at_exit = stopped_state(fixture,root)
        persisted = pending_document(profile)==record and record.read_bytes()==payload
        assert at_exit['clock']==before['clock'] and at_exit['survivor']==before['survivor']
        assert at_exit['mappings']['second']==before['mappings']['second'] and not peer.mutations
        if phase=='before-move':
            assert at_exit['local']==before['local'] and at_exit['recovery'] is None
            assert at_exit['mappings']==before['mappings'] and persisted and record.read_bytes()==payload
        else:
            assert at_exit['local'] is None and at_exit['recovery']==before['local']
            if completed:
                # This distinct fresh profile reached a successful ordinary Stop.
                # Open it twice before reconstructing a copy of the pre-commit
                # state. The earlier, actually interrupted profile stays untouched.
                assert at_exit['mappings']['first']['status']==1
                clean=[scan(fixture,argv,env,root,peer) for _ in range(2)]
                assert all(not x['exit'] and x['state']==at_exit and not x['mutations'] for x in clean)
                assert all(not any(x['report'][k] for k in ('uploaded','downloaded','failed')) for x in clean)
                sealed=Path(tempfile.mkdtemp(prefix='completed-profile-',dir=root))
                shutil.copytree(profile,sealed/'profile')
                assert metadata(sealed)==metadata(root)
                copy_argv=list(argv)
                copy_argv[copy_argv.index('--profile')+1]=str(sealed/'profile')
                from_copy=[]
                for _ in range(2):
                    run=subprocess.run([*copy_argv,'scan'],env=env,capture_output=True,timeout=60)
                    with copied_database(sealed) as db:
                        viewed=trial['snapshot'](root,db)
                    item=dict(exit=run.returncode,stdout=run.stdout.decode('utf-8'),stderr=run.stderr.decode('utf-8'),state=viewed)
                    from_copy.append(item)
                    if run.returncode:
                        break
                    assert not any(json.loads(run.stdout)[k] for k in ('uploaded','downloaded','failed')) and viewed==at_exit
                assert not peer.mutations
            if completed or at_exit['mappings']!=before['mappings'] or not persisted:
                reconstruction = restore_precommit(root,observed,prior,rowid)
                source = 'reconstructed-after-complete-scan' if completed else 'reconstructed-after-native-move'
        trace(root,'selected-state-before-restart',mode=source,phaseRequested=phase)
        cut = stopped_state(fixture,root)
        assert cut['mappings']==before['mappings'] and record.read_bytes()==payload
        assert metadata(root)==original_database
        allow=phase=='after-move' and source=='native-process-stop'
        original_family = family(root) if allow else None
        stopped_copy = (preserve_rollback(root) if original_family
                        and original_family.get('sync-state.db-journal') else None)
        first = scan(fixture,argv,env,root,peer,observe_rollback=allow)
        again = scan(fixture,argv,env,root,peer,observe_rollback=allow)
        if 'earlyRefusal' in first:
            assert first==again and not first['mutations'] and first['state']==cut and first['memberships']==[fixture['SECOND']]
            return dict(sourceMode=source,atProcessExit=at_exit,afterCut=cut,before=before,process=terminated,
                        firstRefusal=first,secondRefusal=again,pendingSha256=sha(record),nativeRollbackFamily=preserve_rollback(root))
        final_receipt = pending_document(profile)
        assert not peer.assets[fixture['ASSET']]['trashed']
        assert peer.assets[fixture['ASSET']]['bytes']==trial['PHOTO']
        return dict(sourceMode=source,phase=phase,process=terminated,initial=initial,before=before,
                    atProcessExit=at_exit,intentStillAtExit=persisted,afterCut=cut,
                    pending=dict(name=record.name,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()),
                    finalReceiptSha256=sha(final_receipt) if final_receipt else None, originalRestartFamily=original_family,
                    retainedRestartFiles=stopped_copy,
                    reconstruction=reconstruction,nextStart=first,secondStart=again,completedCommitRestarts=clean if completed else None,
                    completedCopyRestarts=from_copy if completed else None)


def verify_completed_restarts(original, copied):
    assert len(original) == len(copied) == 2
    for first, second in zip(original, copied):
        assert first['exit'] == second['exit'] == 0
        assert first['state'] == second['state'] and not first['mutations']
        assert first['report'] == json.loads(second['stdout'])
        assert not any(first['report'][key] for key in ('uploaded','downloaded','pending','failed'))


def verify(inputs, result):
    control=result['control']
    if (control!=inputs['membershipControl'] or control['revision']!=OLD_REVISION or control['packageSha256']!=OLD_ZIP
            or result['packageSha256']!=inputs['packageSha256'] or result['sourceRevision']!=inputs['revision']
            or not result['temporaryProfilesRemoved'] or not result['standardUser'] or result['architecture'].upper()!='AMD64'):
        raise ValueError('The test did not use both authorized Windows releases and fresh profiles.')
    verify_cases(result['assetId'],result['firstAlbumId'],result['survivorAlbumId'],result['cases'])
    if 'rollbackControl' in inputs:
        completed = result.get('completedAfterMoveControl')
        if completed:
            verify_completed_restarts(completed['original'], completed['copy'])
        else:
            completed = result['cases']['after-move']
            verify_completed_restarts(completed['completedCommitRestarts'], completed['completedCopyRestarts'])
    if inputs.get('trial')=='guided-handover':
        refusal = result['refusedMove']
        case = refusal['occupied-recovery-cleared']
        assert refusal['workerSha256']==result['sha256'][WORKER] and not refusal.get('failures')
        assert case['refusedFile']=='photo.jpg' and case['firstLocalCopy']=='moved to recovery'
        assert case['otherCopyIntact'] and case['remoteOriginalIntact'] and not case['serverMutations']
        assert case['stopCheckpoint']['matchingRows']==2 and len(case['stopCheckpoint']['databaseSha256'])==64
        assert case['stopCheckpoint']['watchExitCode']==0 and int(case['stopCheckpoint']['sequence'])>0
        assert len(case['fileErrors'])==1 and 'photo.jpg: ' in case['fileErrors'][0]
        assert case['reopenedTransfers']==[0,0]


def verify_cases(asset, first_album, second_album, cases):
    for name in ('previous','upgrade','upgrade-without-witness','before-move','after-move'):
        case = cases[name]
        before,cut=case['before'],case['afterCut']
        one,two=case['nextStart'],case['secondStart']
        assert before['clock'] and cut['clock']==before['clock']
        for state in (cut,one['state'],two['state']):
            assert state['survivor']==before['survivor'] and state['mappings']['second']==before['mappings']['second']
        assert two['state']==one['state'] and not two['report']['uploaded'] and not two['report']['downloaded']
        assert two['memberships']==one['memberships'] and two['mutations']==one['mutations']
        assert not one['report']['downloaded']
        if name in ('previous','upgrade','upgrade-without-witness'):
            assert cut['mappings']['first']['status']==1 and cut['local']==before['local'] and cut['recovery'] is None
            assert case['attempt']['mark'][0]==1 and case['attempt']['mark'][2]
            assert case['history']['bothCompleteRowsAndClockMatch'] and case['history']['membershipJournals']
            assert int(case['history']['generationTicks'])<=int(case['history']['markedAtTicks'])
            expected={k:v['sha256'] for k,v in case['history']['membershipJournals'].items()} if name=='upgrade-without-witness' else {}
            assert case['membershipRemovedBeforeNextStart']==expected
            if case['sourceMode']=='native-process-stop':
                assert case['attempt']['terminated'] and case['attempt']['state']==cut and case['reconstruction'] is None
            else:
                assert case['sourceMode']=='reconstructed-from-native-tombstone' and case['reconstruction']['columns']==MARK.split(',')
        if name=='previous':
            assert set(one['memberships'])=={first_album,second_album} and one['report']['uploaded']==1 and not one['exit']
            assert one['mutations']==[['POST','/api/assets',before['local']['sha256']],['PUT',f'/api/albums/{first_album}/assets',[asset]]]
            assert one['state']['local']==before['local'] and not one['state']['recovery'] and one['state']['clock']!=before['clock']
            continue
        assert not one['mutations'] and one['memberships']==[second_album] and not one['report']['uploaded']
        assert one['state']['clock']==before['clock']
        if name=='upgrade-without-witness':
            assert one['state']['local']==before['local'] and one['state']['recovery'] is None
            assert one['state']['mappings']==cut['mappings'] and one['exit'] and two['exit']
            assert one['report']['failed'] and any('photo.jpg' in e for e in one['report']['errors'])
            continue
        assert one['state']['local'] is None and one['state']['recovery']==before['local'] and not one['exit'] and not two['exit']
        assert not one['report']['pending'] and not two['report']['pending']
        assert one['originals']==two['originals']
        row = one['state']['mappings'].get('first')
        assert row is None or (row['id']==asset and row['status']==1)
        if name in ('before-move','after-move'):
            if case['sourceMode']=='reconstructed-after-complete-scan':
                assert not case['process']['terminated'] and case['process']['exit']==0 and len(case['completedCommitRestarts'])==2
            else:
                assert case['process']['terminated'] and case['process']['exit']
            assert case['pending']['bytes']>0
            assert cut['mappings']==before['mappings'] and case['pending']['sha256']
            if name=='before-move':
                assert case['sourceMode']=='native-process-stop' and case['atProcessExit']==cut and case['intentStillAtExit']
                assert cut['local']==before['local'] and cut['recovery'] is None
            else:
                assert cut['local'] is None and cut['recovery']==before['local']
                if case['sourceMode']=='native-process-stop':
                    assert case['atProcessExit']==cut and case['intentStillAtExit']
                    if case.get('retainedRestartFiles'):
                        observed = case['originalRestartFamily']
                        for filename, member in case['retainedRestartFiles'].items():
                            data = zlib.decompress(base64.b64decode(member['zlibBase64'], validate=True))
                            assert len(data) == member['bytes'] == observed[filename]['bytes']
                            assert hashlib.sha256(data).hexdigest() == member['sha256']
                            assert hashlib.sha256(data[:128]).hexdigest() == observed[filename]['first128Sha256']
                else:
                    assert case['sourceMode'] in ('reconstructed-after-native-move','reconstructed-after-complete-scan')
                    assert case['reconstruction']['pendingSha256']==case['pending']['sha256']


def main():
    global trace_path, trace_report
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name!='nt' or os.environ.get('USERNAME','').lower()!='ifw-ui' or args.output.parent!=work
            or args.editor!=work/'app/immich-folder-watch.exe' or ctypes.windll.shell32.IsUserAnAdmin()):
        parser.error('Run in the disposable NTFS standard account with the supplied editor package.')
    dvd = Path(__file__).parent
    job = json.loads((dvd/'manifest.json').read_bytes())
    control = job['membershipControl']
    worker,old=args.editor.with_name(WORKER),work/'membership-control'/WORKER
    pair = {p.name:sha(p) for p in (args.editor,worker)}
    identities = [(p.with_name('REVISION.txt').read_text(encoding='ascii').strip(),sha(p)) for p in (old,worker)]
    if (job['mode'] not in ('membership-interruption','guided-handover') or pair!=job['packageExecutables']
            or identities!=[(OLD_REVISION,control['workerSha256']),(job['sourceRevision'],pair[WORKER])]):
        raise ValueError('The installed workers differ from the selected archives.')
    trace_path=args.output.with_suffix('.trace.json')
    trace_report=dict(sourceRevision=job['sourceRevision'],nonce=control['nonce'],observations=[],finishedCases={})
    fixture=runpy.run_path(str(dvd/'tools/rust-qa/prototype/offline_membership_interruption.py'))
    with tempfile.TemporaryDirectory(prefix='interruption-',dir=work) as name:
        private=Path(name)
        cases={}
        for case,dest in [('previous',old),('upgrade',worker),('upgrade-without-witness',worker)]:
            folder=private/case
            folder.mkdir()
            cases[case]=old_state(fixture,old,dest,folder,without_witness=case=='upgrade-without-witness')
            finished(folder,case,cases[case])
        nativeresult=None
        completed_control=None
        for phase in ('before-move','after-move'):
            cases[phase]=candidate_cut(fixture,worker,private/phase,phase)
            if phase=='after-move' and 'firstRefusal' in cases[phase]:
                nativeresult=cases[phase]
                finished(private,'native-after-move-refused',nativeresult)
                cases[phase]=candidate_cut(fixture,worker,private/'separate-completed-profile',phase,completed=True)
            elif phase=='after-move' and 'rollbackControl' in job:
                # The actual interrupted run succeeded. Still compare with a
                # genuinely committed profile and a copy of that entire profile.
                complete=candidate_cut(fixture,worker,private/'separate-completed-profile',phase,completed=True)
                verify_completed_restarts(complete['completedCommitRestarts'],complete['completedCopyRestarts'])
                completed_control=dict(original=complete['completedCommitRestarts'],copy=complete['completedCopyRestarts'])
            finished(private,phase,cases[phase])
        if job['mode']=='guided-handover':
            occupied = subprocess.run([sys.executable,'-X','utf8','-IB',
                                       str(dvd/'tools/rust-qa/prototype/album_unassign.py'),
                                       str(worker),'--case','occupied-recovery-cleared'],
                                      capture_output=True,text=True,encoding='utf-8',timeout=130,
                                      env=dict(os.environ,TMP=str(private),TEMP=str(private)))
            if occupied.returncode:
                trace(private,'refused-move-observer-exit',exit=occupied.returncode,
                      stdout=occupied.stdout,stderr=occupied.stderr)
                raise RuntimeError(f'The refused NTFS move did not recover: {occupied.stdout[-1600:]} {occupied.stderr[-600:]}')
            moved = json.loads(occupied.stdout)
            finished(private,'occupied-recovery-cleared',moved)
    result=dict(sourceRevision=job['sourceRevision'],packageSha256=job['packageSha256'],sha256=pair,
                standardUser=True,architecture=os.environ['PROCESSOR_ARCHITECTURE'],control=control,
                temporaryProfilesRemoved=not private.exists(),assetId=fixture['ASSET'],firstAlbumId=fixture['FIRST'],
                survivorAlbumId=fixture['SECOND'], cases=cases)
    if job['mode']=='guided-handover':
        result['refusedMove'] = moved
    result['nativeAfterMoveRefusal']=nativeresult
    if completed_control is not None:
        result['completedAfterMoveControl'] = completed_control
    verify(dict(trial=job['mode'],revision=job['sourceRevision'],packageSha256=job['packageSha256'],membershipControl=control),result)
    args.output.write_text(json.dumps(result,indent=2)+'\n', encoding='utf-8')


if __name__=='__main__':
    main()
