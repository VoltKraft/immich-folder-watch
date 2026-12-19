"""Mount a digest-checked portable Windows package and collect native worker trials."""
import argparse
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
import zipfile

from install import HERE, digest
from run_cases import INVENTORY_TIMEOUT, UPLOAD_ALL


UPLOAD_ALL_CONTROL = '0892ad1b16299840a7522444361119e1e55644af'


def unpack_worker(package, receipt_path, stage):
    receipt = json.loads(receipt_path.read_bytes())
    if digest(package) != receipt['packageSha256'] or receipt['repeatSha256'] != receipt['packageSha256']:
        raise ValueError('The portable archive differs from the verified double build.')
    with zipfile.ZipFile(package) as archive:
        for name in ['immich-folder-watch-worker.exe', 'REVISION.txt']:
            entry, = [e for e in archive.infolist() if e.filename.split('/')[-1] == name]
            with archive.open(entry) as source, (stage / name).open('xb') as target:
                shutil.copyfileobj(source, target)
            if digest(stage / name) != receipt['entries'][name]:
                raise ValueError('Package entry checksum mismatch.')
    if (stage / 'REVISION.txt').read_text().strip() != receipt['revision']:
        raise ValueError('The package commit marker does not match.')
    return receipt


def disk(root, package, receipt_path, previous, cases, legacy):
    with tempfile.TemporaryDirectory(dir=root / 'jobs') as tmp:
        stage = Path(tmp) / 'disc'
        stage.mkdir()
        receipt = unpack_worker(package, receipt_path, stage)
        revision = receipt['revision']
        controls = {**dict.fromkeys(UPLOAD_ALL, UPLOAD_ALL_CONTROL),
                    'watch': 'f44b0aecdc06553a388ea48446b56f81bf2f3dca',
                    'stop': 'f44b0aecdc06553a388ea48446b56f81bf2f3dca',
                    'connection-history': '8a3787200bb1df41a398841fdb8eea4abafc7215',
                    'realtime-history': '9b4e8e5d23a86ac45a86b7da9bbf857dcb5aad98',
                    'connection-stop': '8a3787200bb1df41a398841fdb8eea4abafc7215',
                    'large-album-directories': '5b4bdbea2eba616ace125510d5477f28bc962ae0',
                    'encoded-inventory': '589014bd62d2fed1c67958b826e7429aeced0bf1'}
        if any(previous != (revision == controls[case]) for case in cases if case in controls):
            raise ValueError('The selected cases and previous-mode flag do not match the reference revision.')
        if legacy:
            old_dir = stage / 'legacy'
            old_dir.mkdir()
            old = unpack_worker(*legacy, old_dir)
            if old['revision'] != '9bada23ad51689aae294893df9334efcd113e498':
                raise ValueError('The legacy queue must be created with the original 9bada23 worker.')
        prototype = HERE.parent.parent / 'prototype'
        scripts = set()
        connection = {case for case in cases if case.startswith('connection-')}
        if connection:
            scripts.add('connection_status.py')
            scripts.update(case.replace('-', '_') + '.py' for case in connection)
        if 'large-album-directories' in cases:
            scripts.update(('large_album_directories.py', 'download_order.py', 'sync_flow.py'))
        if 'encoded-inventory' in cases:
            scripts.update(('encoded_inventory.py', 'download_order.py', 'sync_flow.py'))
        if 'realtime-history' in cases:
            scripts.update(('realtime_history_worker.py', 'connection_status.py'))
        if set(cases).intersection(UPLOAD_ALL):
            scripts.update(('large_upload_inventory.py', 'upload_new_stop.py', 'worker_flow.py'))
        if set(cases) - connection - {'large-album-directories', 'encoded-inventory', 'realtime-history', *UPLOAD_ALL}:
            scripts.update(['large_upload_new.py', 'large_upload_inventory.py', 'upload_new_stop.py', 'worker_flow.py',
                            'upload_new_final_inventory.py', 'upload_new_legacy_scope.py'])
        for name in scripts:
            shutil.copyfile(prototype / name, stage / name)
        shutil.copyfile(HERE / 'run_cases.py', stage / 'run_cases.py')
        job = dict(revision=revision, packageSha256=receipt['packageSha256'], previous=previous, cases=cases,
                   trialNonce=secrets.token_hex(8), files={p.relative_to(stage).as_posix():digest(p) for p in sorted(stage.rglob('*')) if p.is_file()})
        return publish_dvd(root, stage, job)


def publish_dvd(root, stage, job):
    """Seal the guest inputs and their manifest before mounting the read-only DVD."""
    description = json.dumps(job, indent=2).encode()
    job_id = hashlib.sha256(description).hexdigest()
    (stage / 'job.json').write_bytes(description)
    (stage / 'job-id.txt').write_text(job_id)
    image = stage.parent / 'test.iso'
    subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-J', '-R', '-V', 'IFWCORETEST',
                    '-o', image, stage], check=True)
    img_sha = digest(image)
    image.rename(root / 'jobs' / (img_sha + '.iso'))
    (root / 'jobs' / (img_sha + '.json')).write_bytes(description)
    return job_id, img_sha, job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch', type=Path)
    parser.add_argument('package', type=Path)
    parser.add_argument('package_receipt', type=Path)
    parser.add_argument('output', type=Path, help='new evidence directory')
    parser.add_argument('--previous', action='store_true')
    parser.add_argument('--case', choices=[*UPLOAD_ALL, 'watch', 'stop', 'restart', 'final-inventory', 'reorder', 'legacy-scope',
                                          'connection-history', 'connection-status', 'connection-stop', 'connection-deadline',
                                          'large-album-directories', 'encoded-inventory', 'realtime-history'], action='append')
    parser.add_argument('--legacy', nargs=2, type=Path, metavar=('PACKAGE', 'RECEIPT'), help='original 9bada23 queue donor')
    args = parser.parse_args()
    root = args.scratch
    if root.parent != Path('/tmp') or root.resolve() != root or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError('Expected the private scratch directory created by the installer.')
    if not (root / 'qemu.pid').exists() or (root / 'finish').exists():
        raise ValueError('The Core test VM is not accepting new work.')
    cases = args.case or ['watch','stop']
    if len(cases) != len(set(cases)):
        parser.error('Select each case once.')
    if args.previous and set(cases) - {*UPLOAD_ALL, 'watch', 'stop', 'connection-history', 'connection-stop',
                                      'large-album-directories', 'encoded-inventory', 'realtime-history'}:
        parser.error('Previous mode requires a documented control package for each selected case.')
    if bool(args.legacy) != bool(set(cases) & {'reorder', 'legacy-scope'}):
        parser.error('The two legacy tests require --legacy PACKAGE RECEIPT.')
    with (root / 'jobs' / 'trial.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_trial(args, cases)


def current_job_finished(root):
    """Treat the inserted DVD as in use until its own guest process has exited."""
    marker = root / 'insert'
    if not marker.exists():
        return
    selected = marker.read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}', selected):
        raise RuntimeError('Invalid active media marker.')
    manifest = root / 'jobs' / (selected + '.json')
    if not manifest.is_file():
        raise RuntimeError('The inserted DVD has no recorded job identifier. Keep it mounted until shutdown.')
    job_id = digest(manifest)
    records = (root / 'serial.log').read_text(errors='replace').splitlines()
    start = 'IFW-CORE START ' + job_id
    exits = re.compile('IFW-CORE EXIT ' + job_id + r' -?\d+')
    state = None
    for line in records:
        if line == start:
            state = 'running'
        elif state == 'running' and exits.fullmatch(line):
            state = 'finished'
    if state != 'finished':
        raise RuntimeError(f'The guest has not completed {job_id}. Its DVD remains mounted.')


def run_trial(args, cases):
    root = args.scratch
    current_job_finished(root)
    job_id, img_sha, job = disk(root, args.package, args.package_receipt, args.previous, cases, args.legacy)
    submit(root, args.output, job_id, img_sha, job, cases)


def verify_upload_all(job, result):
    case = result['case']
    previous = job['previous']
    if (result['sourceRevision'] != job['revision'] or result['previous'] is not previous
            or result['workerSha256'] != job['files']['immich-folder-watch-worker.exe']
            or result['tempRemoved'] is not True or result['timeoutSeconds'] != INVENTORY_TIMEOUT
            or result['initialEntries'] != (2 if case == 'history' else 100_001)
            or result['eligibleAtStart'] != (100_001 if case == 'eligible' else 1)
            or result['existingHistoryRows'] != (100_001 if case == 'history' else 0)
            or result['batchSize'] != 1 or result['transferOrder'] != 'oldestFirst'):
        raise ValueError('Wrong uploadAll worker, inventory or cleanup report.')

    phases = result['phases']
    if case == 'history':
        expected = ['original-seed-transfer', 'prepared-history', 'scan-existing-history']
        if not previous:
            expected.append('reopen-existing-history')
    elif previous:
        expected = ['above-former-limit']
        if case == 'filtered':
            expected.extend(['at-former-limit', 'cold-restart'])
    else:
        expected = ['first-original']
        if case == 'filtered':
            expected.extend(['new-arrival', 'cold-restart', 'new-arrival-after-restart',
                             'manual-scan-short-readiness-timeout'])
    if [phase['phase'] for phase in phases] != expected:
        raise ValueError('Incomplete uploadAll observation sequence.')
    for phase in phases:
        if phase['phase'] == 'prepared-history':
            continue
        blocked = previous and phase['phase'] in ('above-former-limit', 'scan-existing-history')
        transfer = not blocked and phase['phase'] not in ('cold-restart', 'reopen-existing-history')
        if phase['summary']['failed'] != int(blocked) or phase['summary']['uploaded'] != int(transfer):
            raise ValueError('Unexpected uploadAll transfer or failure.')
    if case == 'eligible' and not previous:
        first, = phases
        if (first['maxReportedPending'] != 100_001 or first['summary']['pending'] != 100_000
                or [row['relative_path'] for row in first['mappings']] != ['selected.jpg']):
            raise ValueError('Unexpected first uploadAll batch.')
    if case == 'filtered':
        before, restart = phases[1:3]
        if (len(before['mappings']) != (1 if previous else 2) or len(phases[-1]['mappings']) != (1 if previous else 4)
                or any(before[k] != restart[k] for k in ('mappings', 'accountClock'))):
            raise ValueError('Unexpected filtered uploadAll restart.')
    if case == 'history':
        before, scan = phases[1:3]
        if any(p['retainedRows'] != 100_000 or p['retainedRowsSha256'] != before['retainedRowsSha256']
               for p in phases[1:]):
            raise ValueError('The retained uploadAll history changed.')
        unchanged = before if previous else phases[-1]
        if (before['removedPhotoRows'] != 1 or before['newPhotoRows'] or scan['removedPhotoRows'] != int(previous)
                or len(scan['newPhotoRows']) != int(not previous)
                or (not previous and scan['accountClock'] <= before['accountClock'])
                or any(scan[k] != unchanged[k] for k in ('removedPhotoRows', 'newPhotoRows', 'accountClock'))):
            raise ValueError('Unexpected uploadAll history after scanning or restarting.')


def submit(root, output, job_id, img_sha, job, cases):
    """Mount a prepared job and retain its verified per-case serial results."""
    output.mkdir(parents=True, exist_ok=False)
    (output / 'inputs.json').write_text(json.dumps(dict(jobId=job_id, dvdSha256=img_sha, **job), indent=2) + '\n')
    marker = root / ('insert-' + job_id)
    marker.write_text(img_sha)
    marker.replace(root / 'insert')
    start = 'IFW-CORE START ' + job_id
    exit_marker = 'IFW-CORE EXIT ' + job_id + ' '
    deadline = time.monotonic() + 5400
    while time.monotonic() < deadline:
        serial = (root / 'serial.log').read_text(errors='replace')
        if start in serial:
            relevant = serial.split(start, 1)[1]
            if exit_marker in relevant:
                code = int(relevant.split(exit_marker, 1)[1].splitlines()[0])
                raw = start + relevant.split(exit_marker, 1)[0] + exit_marker + str(code) + '\n'
                (output / 'serial.log').write_text(raw)
                if code:
                    raise RuntimeError(f'The guest trial exited with code {code}.')
                results = [json.loads(l.removeprefix('IFW-CORE RESULT ')) for l in raw.splitlines() if l.startswith('IFW-CORE RESULT ')]
                if [v['case'] for v in results] != cases:
                    raise ValueError('The guest did not report all selected cases.')
                for result in results:
                    assert result['sourceRevision'] == job['revision']
                    if result['case'] in UPLOAD_ALL:
                        verify_upload_all(job, result)
                    if result['case'] == 'encoded-inventory':
                        assert result['package']['workerSha256'] == job['files']['immich-folder-watch-worker.exe']
                        assert result['old'] == job['previous']
                    if result['case'] in ('watch', 'stop', 'connection-history', 'connection-stop', 'large-album-directories', 'realtime-history'):
                        assert result['tempRemoved']
                    (output / (result['case'] + '.json')).write_text(json.dumps(result, indent=2) + '\n')
                return
        if not (root / 'qemu.pid').exists():
            break
        time.sleep(2)
    raise RuntimeError('No completed native trial. Inspect the guest serial and QMP logs.')


if __name__ == '__main__':
    main()
