"""Replay the portable active-source history checks and validate their guest reports."""
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
HISTORIES = {
    'boundary': (100_001, ()),
    'wide': (99_999, ('--wide',)),
    'large': (320_000, ('--large',)),
}
GUARDS = {'guards': (513, ()), 'filter': (100_001, ('--large-filter',))}
UPLOAD = '8a4623aa0478850c56548be91ddb96e4f6ccb1789064ff3a5777940792c0b014'
DOWNLOAD = '6451bd60a1becd1a464ec76f3e404718e7c452c794cb28c095d7703c39cb01c8'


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


def verify(reports, worker, revision):
    """Bind the raw COM1 reports to the selected worker and to each distinct workload."""
    if set(reports) != HISTORIES.keys() | GUARDS.keys():
        raise ValueError('Missing or unexpected active history results.')
    for name, row in reports.items():
        if row['workerSha256'] != worker:
            raise ValueError('Different active history worker.')
        if name in HISTORIES:
            verify_history(row, name, HISTORIES[name][0], revision)
        else:
            verify_guards(row, name, GUARDS[name][0], worker)
