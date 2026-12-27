"""Submit the original compiled application tests to a local NTFS guest under both TEMP spellings."""
import argparse
import csv
import ctypes
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile


NEIGHBOR_TEST = 'upload_worker::tests::unavailable_literal_tilde_source_recovers_without_blocking_its_neighbor'
REPAIR_TEST = 'repair_write::short_shaped_literal_reopens_its_mapping_and_pending_repair_only_with_native_evidence'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def native_path(path, function):
    call = getattr(ctypes.windll.kernel32, function)
    call.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    size = call(str(path), None, 0)
    if not size:
        raise ctypes.WinError()
    buf = ctypes.create_unicode_buffer(size)
    if not 0 < call(str(path), buf, size) < size:
        raise ctypes.WinError()
    return Path(buf.value)


def tests(program, tmp, names='upload_worker::tests::'):
    env = dict(os.environ, TEMP=str(tmp), TMP=str(tmp))
    run = subprocess.run([program, *([names] if names else []), '--test-threads=2'], env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=360)
    log = run.stdout.decode('utf-8', errors='strict').replace('\r\n', '\n')
    results = dict(re.findall(r'^test ([^ ]+) \.\.\. (ok|FAILED|ignored)$', log, re.M))
    total = re.search(r'^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;', log, re.M)
    if not total or (len(results), sum(r=='ok' for r in results.values())) != (
            sum(map(int,total.groups())), int(total.group(1))) or int(total.group(3)):
        raise ValueError(f'Incomplete native test output (exit {run.returncode}): {log[-1500:]}')
    failures = {}
    for case, result in results.items():
        if result == 'FAILED':
            match = re.search(r'^---- '+re.escape(case)+r' stdout ----\n(.*?)(?:\n---- |\nfailures:|\Z)', log, re.M|re.S)
            failures[case] = match.group(1).strip() if match else 'Diagnostic missing'
    return dict(temp=str(tmp), exit=run.returncode, logSha256=hashlib.sha256(run.stdout).hexdigest(),
                passed=int(total.group(1)), failed=int(total.group(2)), tests=sorted(results), failures=failures)


def check_library(report, previous):
    long = report['long']
    short = report['short']
    library = report['completeLibrary']
    if long['exit'] != 0 or long['failed'] or len(long['tests']) != long['passed']:
        raise ValueError('Upload tests under the normal temporary path failed.')
    if not previous:
        if any(suite['exit'] or suite['failed'] for suite in (short, library)):
            raise ValueError('Application tests under the 8.3 temporary path failed.')
        return
    expected_failures = short['failures']
    if (len(expected_failures) != 18 or set(expected_failures) != set(library['failures'])
            or any(suite['exit'] != 101 or suite['failed'] != 18 for suite in (short, library))
            or any('UnresolvedMappingKey' not in panic for panic in expected_failures.values())):
        raise ValueError('The previous build did not reproduce the 18 known fixture failures.')


def mappings(profile):
    database = profile / 'active/sync-state.db'
    if not database.exists():
        return dict(rows=[], clocks=[])
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as sql:
        assert sql.execute('PRAGMA quick_check').fetchall() == [('ok',)]
        return dict(
            databaseFile=database.stat().st_ino,
            rows=sql.execute('SELECT rowid, source_path, relative_path, asset_id FROM sync_entries').fetchall(),
            clocks=sql.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status').fetchall(),
        )


def packaged_worker(disc, directory, source_name, *, reselect_alias=False):
    from http.server import ThreadingHTTPServer
    import threading
    fixture = runpy.run_path(str(disc/'worker_flow.py'))
    with ThreadingHTTPServer(('127.0.0.1', 0), fixture['Peer']) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            profile = directory/'profile'
            media = directory/source_name
            media.mkdir()
            assert native_path(media, 'GetLongPathNameW') == media
            photo = media/'photo.jpg'
            photo.write_bytes(fixture['PHOTO'])
            original = photo.stat()
            argv = [disc/'immich-folder-watch-worker.exe', '--profile', profile]
            report = dict(source=str(media), expanded=str(native_path(media, 'GetLongPathNameW')))
            described = json.loads(subprocess.check_output([*argv, 'describe'], timeout=30))
            draft = dict(described, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                         apiKey=fixture['KEY'], allowInsecureHttp=True, batchIntervalSeconds=1,
                         sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
            for verb in ['save', 'scan', 'scan']:
                run = subprocess.run([*argv, verb], input=json.dumps(draft) if verb=='save' else '',
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
                assert fixture['KEY'] not in run.stdout+run.stderr
                data = json.loads(run.stderr if run.returncode else run.stdout)
                if run.returncode:
                    report.update(failedOperation=verb, exit=run.returncode, error=data)
                    break
                if verb=='scan':
                    report.setdefault('uploadsByScan', []).append(data['uploaded'])
                    report.setdefault('scanErrors', []).append(data.get('errors', []))
                    report.setdefault('stateAfterScan', []).append(mappings(profile))
            report['originalBodies'] = [hashlib.sha256(body).hexdigest() for body in peer.uploads]
            report['photo'] = dict(inode=original.st_ino, sha256=digest(photo),
                                   same=os.path.samestat(original, photo.stat()) and photo.read_bytes() == fixture['PHOTO'])
            assert report['photo']['same']
            state = mappings(profile)
            report['mappings'] = [row[1:] for row in state['rows']]
            if not report.get('exit'):
                assert report['stateAfterScan'] == [state, state] and len(state['clocks']) == 1
            if '~' not in source_name:
                assert report['uploadsByScan'] == [1, 0] and peer.uploads == [fixture['PHOTO']], report
                assert len(report['mappings'])==1 and report['mappings'][0][1:] == ('photo.jpg','synthetic-photo-id'), report
            if reselect_alias:
                alias = native_path(media, 'GetShortPathNameW')
                assert alias != media and os.path.samefile(alias, media)
                assert native_path(alias, 'GetLongPathNameW') == media
                current = json.loads(subprocess.check_output([*argv, 'describe'], timeout=30))
                assert len(current['sources']) == 1
                current['sources'][0]['path'] = str(alias)
                changed = subprocess.run([*argv, 'save'], input=json.dumps(current), text=True,
                                         capture_output=True, timeout=30)
                assert fixture['KEY'] not in changed.stdout + changed.stderr
                assert changed.returncode == 0, changed.stderr
                reopened = json.loads(subprocess.check_output([*argv, 'describe'], timeout=30))
                assert os.path.samefile(reopened['sources'][0]['path'], media)
                rescanned = json.loads(subprocess.check_output([*argv, 'scan'], timeout=40))
                assert rescanned['uploaded'] == 0 and not rescanned['errors'] and mappings(profile) == state
                assert peer.uploads == [fixture['PHOTO']] and os.path.samestat(original, photo.stat())
                report['reselectedAlias'] = dict(alias=str(alias), saved=reopened['sources'][0]['path'],
                                                 inode=original.st_ino, state=state, uploaded=rescanned['uploaded'])
            return report
        finally:
            peer.shutdown()
            thread.join()


def guest():
    disc = Path(__file__).parent
    job = json.loads((disc/'job.json').read_bytes())
    program = disc/('immich-folder-watch-worker.exe' if job.get('workerOnly') else 'app-tests.exe')
    assert all(digest(disc/name) == expected for name,expected in job['files'].items())
    work = Path(os.environ['TEMP'])
    assert work == Path(r'C:\ifw-core-work') and os.environ['PROCESSOR_ARCHITECTURE'] == 'AMD64'
    identity = subprocess.check_output(['whoami', '/user', '/fo', 'csv', '/nh'])
    _, sid = next(csv.reader([identity.decode('oem').strip()]))
    assert sid == 'S-1-5-19'
    fs = ctypes.create_unicode_buffer(32)
    label = ctypes.create_unicode_buffer(64)
    if not ctypes.windll.kernel32.GetVolumeInformationW(work.anchor, label,len(label), None,None,None,fs,len(fs)):
        raise ctypes.WinError()
    assert fs.value == 'NTFS' and label.value == 'IFWCore'
    with tempfile.TemporaryDirectory(dir=work, prefix='Temporary folder with a long name ') as directory:
        long = Path(directory)
        subprocess.run(['icacls', long, '/inheritance:r', '/grant:r', '*S-1-5-19:(OI)(CI)F',
                        '*S-1-5-18:(OI)(CI)F', '*S-1-5-32-544:(OI)(CI)F'], stdout=subprocess.PIPE, check=True)
        short = native_path(long, 'GetShortPathNameW')
        assert '~' in short.name and native_path(short, 'GetLongPathNameW') == long and os.path.samefile(short, long)
        result = dict(case='source-spellings' if job.get('workerOnly') else 'short-temp',
                      sourceRevision=job['revision'], programSha256=digest(program),
                      volume=fs.value, label=label.value, user=sid, directoryId=long.stat().st_ino,
                      sameDirectory=os.path.samefile(short,long), expanded=str(native_path(short,'GetLongPathNameW')))
        if not job.get('workerOnly'):
            for spelling, path in [('long', long), ('short', short)]:
                result[spelling] = tests(program, path)
                print('IFW-CORE PROGRESS ' + spelling + ' ' + str(result[spelling]['passed']), flush=True)
            assert result['long']['tests'] == result['short']['tests'] and len(result['long']['tests']) > 18
            literal = long/'Camera originals~edited'
            literal.mkdir()
            assert native_path(literal, 'GetLongPathNameW') == literal
            result['literalLongName'] = tests(program, literal, 'upload_worker::tests::upload_new_observes_baseline_changes_and_preserves_restart_history')
            result['completeLibrary'] = tests(program,short,None)
            if job.get('literalHistory'):
                result['literalUploads'] = tests(program, literal)
                result['neighborAndReconnect'] = tests(program, short, NEIGHBOR_TEST)
                result['mappingAndRepair'] = tests(disc / 'storage-tests.exe', long, REPAIR_TEST)
        if 'portableRevision' in job or job.get('workerOnly'):
            result['portableRevision'] = job.get('portableRevision', job['revision'])
            result['portableWorker'] = {}
            for name in ['Camera originals edited', 'Camera originals~edited']:
                with tempfile.TemporaryDirectory(dir=long) as td:
                    result['portableWorker'][name] = packaged_worker(disc, Path(td), name,
                        reselect_alias=bool(job.get('workerOnly') and '~' not in name))
            if job.get('workerOnly'):
                literal = result['portableWorker']['Camera originals~edited']
                if job['previous']:
                    assert literal['failedOperation'] == 'scan' and literal['exit'] == 1
                    assert literal['error'] == {'error': 'could not establish the original file key'}
                    assert not literal['originalBodies'] and not literal['mappings']
                else:
                    assert literal['uploadsByScan'] == [1, 0] and literal['scanErrors'] == [[], []]
                    assert literal['originalBodies'] == [literal['photo']['sha256']]
                    assert literal['mappings'] == [(literal['source'], 'photo.jpg', 'synthetic-photo-id')]
                    with tempfile.TemporaryDirectory(dir=long) as td:
                        reconnect = runpy.run_path(str(disc / 'reconnect_source.py'))['trial']
                        result['sourceReconnected'] = reconnect(disc, Path(td), mappings)
    print('IFW-CORE RESULT '+ json.dumps(result, separators=(',',':')), flush=True)


def host():
    import fcntl
    from trial import current_job_finished, publish_dvd, submit, unpack_worker
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256', help='GitHub Actions artifact digest')
    parser.add_argument('revision', help='full compiler revision')
    parser.add_argument('output', type=Path)
    parser.add_argument('--portable', nargs=2, type=Path, metavar=('ZIP','RECEIPT'),
                        help='also test the actual worker with a long source name containing a literal tilde')
    parser.add_argument('--worker-only', action='store_true',
                        help='use the ordinary compiler worker ZIP to check the sources and restart')
    parser.add_argument('--previous', action='store_true',
                        help='check the known failure in the original library suite or ordinary worker')
    parser.add_argument('--literal-history', action='store_true',
                        help='also run the new native neighbor and storage-history regression tests')
    args = parser.parse_args()
    if args.worker_only and args.portable:
        parser.error('Choose the compiler worker or the application test suite with its optional portable worker.')
    if args.literal_history and (args.previous or args.worker_only):
        parser.error('--literal-history requires the corrected workspace compiler archive.')
    root = args.scratch
    if (root.parent != Path('/tmp') or root.resolve() != root or root.stat().st_uid != os.getuid()
            or root.stat().st_mode & 0o077 or not (root/'qemu.pid').exists() or (root/'finish').exists()):
        raise ValueError('Expected the active private Server Core scratch directory.')
    if digest(args.archive) != args.sha256.removeprefix('sha256:') or not re.fullmatch('[a-f0-9]{40}',args.revision):
        raise ValueError('Expected the original archive digest and full commit.')
    workspace = runpy.run_path(str(Path(__file__).resolve().parents[1]/'workspace.py'))
    with (root/'jobs/trial.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current_job_finished(root)
        with tempfile.TemporaryDirectory(dir=root/'jobs') as tmp, zipfile.ZipFile(args.archive) as z:
            folder = Path(tmp)/'disc'
            folder.mkdir()
            receipt = json.loads(z.read('build.json'))
            if receipt['revision'] != args.revision:
                raise ValueError('Compiler target or revision mismatch.')
            if args.worker_only:
                if receipt['target'] != workspace['TARGET']:
                    raise ValueError('Expected the original native worker.')
                name = 'immich-folder-watch-worker.exe'
                program = folder/name
                expected = receipt['sha256']
            else:
                compiler = z.read('compiler.jsonl')
                if (receipt['suite'] != 'workspace'
                        or receipt['compilerSha256'] != hashlib.sha256(compiler).hexdigest()):
                    raise ValueError('Application test compiler stream mismatch.')
                harnesses = workspace['harnesses'](compiler)
                workspace['workspace_target'](receipt, harnesses)
                name, = [name for name, row in harnesses.items()
                         if row['kind'] == ['lib'] and row['target'] == 'immich_folder_watch']
                program = folder/'app-tests.exe'
                expected = receipt['binaries'][name]['sha256']
                if args.literal_history:
                    storage, = [item for item, row in harnesses.items() if row['target'] == 'storage_worker'
                                and row['kind'] == ['test'] and '/ifw-persistence#' in row['package']]
                    if z.namelist().count(storage) != 1:
                        raise ValueError('Missing or ambiguous storage test executable.')
                    out = folder / 'storage-tests.exe'
                    with out.open('xb') as dest, z.open(storage) as src:
                        shutil.copyfileobj(src, dest)
                    if digest(out) != receipt['binaries'][storage]['sha256']:
                        raise ValueError('Storage test executable does not match the compiler receipt.')
            if z.namelist().count(name) != 1:
                raise ValueError('Missing or ambiguous native executable.')
            with program.open('xb') as out, z.open(name) as src:
                shutil.copyfileobj(src, out)
            if digest(program) != expected:
                raise ValueError('Original image does not match the compiler receipt.')
            shutil.copyfile(__file__,folder/'run_cases.py')
            portable = None
            if args.portable:
                portable = unpack_worker(*args.portable,folder)
            if args.portable or args.worker_only:
                shutil.copyfile(Path(__file__).resolve().parents[2]/'prototype/worker_flow.py', folder/'worker_flow.py')
            if args.worker_only and not args.previous:
                shutil.copyfile(Path(__file__).with_name('reconnect_source.py'), folder / 'reconnect_source.py')
                for script in ('upload_new_stop.py', 'offline_connection_check.py'):
                    shutil.copyfile(Path(__file__).resolve().parents[2] / 'prototype' / script, folder / script)
            job = dict(revision=args.revision, archiveSha256=digest(args.archive), workerOnly=args.worker_only, previous=args.previous,
                       executable=name, files={p.name:digest(p) for p in folder.iterdir()})
            if not args.worker_only:
                job['compilerSha256'] = receipt['compilerSha256']
                job['literalHistory'] = args.literal_history
            if portable:
                job['portableRevision'] = portable['revision']
                job['portableSha256'] = portable['packageSha256']
            identifier, image, job = publish_dvd(root, folder, job)
        submit(root, args.output, identifier, image, job, ['source-spellings' if args.worker_only else 'short-temp'])
        if not args.worker_only:
            result = json.loads((args.output / 'short-temp.json').read_bytes())
            check_library(result, args.previous)
            if args.literal_history:
                literal = result['literalLongName']
                if literal['exit'] != 0 or literal['passed'] != 1:
                    raise ValueError('The upload test under a literal tilde temporary path did not pass.')
                uploads = result['literalUploads']
                if uploads['exit'] or uploads['tests'] != result['long']['tests']:
                    raise ValueError('The upload suite under a literal tilde temporary path did not pass.')
                for key, case in [('neighborAndReconnect', NEIGHBOR_TEST), ('mappingAndRepair', REPAIR_TEST)]:
                    suite = result[key]
                    if suite['tests'] != [case] or suite['passed'] != 1 or suite['exit'] != 0:
                        raise ValueError(f'The native regression {case} did not pass.')


if __name__ == '__main__':
    if sys.platform == 'win32':
        guest()
    else:
        host()
