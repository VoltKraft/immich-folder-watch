"""Run and check the large album and filtered rename trials in the private NTFS account."""
from datetime import datetime
import json
from pathlib import Path
import re
import stat
import subprocess
import sys


HERE = Path(__file__).resolve().parent
RENAMES = ('remote', 'guard', 'owned')
CASES = {
    'cold': ('large_cold_history.py', ()),
    **{name: ('large_album_rename.py', ('--case', name)) for name in RENAMES},
    'held': ('large_filtered_move.py', ()),
    'indexed': ('large_filtered_move.py', ('--indexed',)),
}
OWNED = [['POST', '/api/albums', {'albumName': 'Holiday'}],
         ['PATCH', '/api/albums/left', {'albumName': 'Moved'}]]
COLD_FILES = {'Holiday/first.jpg': 'first-holiday', 'root.jpg': 'root-photo', 'Family/family.jpg': 'family-photo'}
COLD_ERRORS = ('.ifw-internal-test', 'previous album membership cannot verify this directory')
GUARD_ERROR = 'remote rename would move unrelated or edited files'


def exercise(area, worker, env, reports, errors):
    """Keep the per-case profiles, including the default tempfile root, on fixed NTFS."""
    private = dict(env, TEMP=str(area), TMP=str(area), TMPDIR=str(area))
    for name, (script, options) in CASES.items():
        command = [sys.executable, '-X', 'utf8', '-IB', HERE/script, worker, *options]
        output = None
        if name == 'cold' or name in RENAMES:
            output = area/f'album-history-{name}.json'
            command.extend(['--temp-root', area, '--output', output])
        try:
            result = subprocess.run(command, cwd=area, env=private, encoding='utf-8', capture_output=True, timeout=900)
            if result.returncode:
                errors['albumHistory.'+name] = dict(exit=result.returncode, log=result.stderr[-1500:])
            else:
                reports[name] = json.loads(output.read_bytes() if output else result.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            errors['albumHistory.'+name] = str(error)[-1500:]


def scan(report, *, downloads=(0,), unchanged=None, errors=()):
    if (not isinstance(report, dict) or report['uploaded'] != 0 or report['pending'] != 0
            or report['downloaded'] not in downloads
            or (unchanged is not None and report['unchanged'] != unchanged)
            or report['failed'] != len(errors) or len(report['errors']) != len(errors)
            or any(sum(reason in text for text in report['errors']) != 1 for reason in errors)
            or any(sum(reason in text for reason in errors) != 1 for text in report['errors'])):
        raise ValueError('Different album history scan or diagnostic.')


def identities(items, size):
    if (any(len(item) != size or not item[1] for item in items)
            or len({item[0] for item in items}) != 1 or len({item[1] for item in items}) != len(items)):
        raise ValueError('Missing or reused NTFS album history identity.')


def verify_cold(row, revision):
    if (row['former'] is not False or row['sourceRevision'] != revision or row['excludedRows'] != 100_001
            or row['historyPreserved'] is not True or not re.fullmatch('[a-f0-9]{64}', row['historySha256'])
            or row['mutations'] != [] or len(row['stages']) != 2):
        raise ValueError('Different cold album history.')
    saved = row['identities']
    if (set(saved) != COLD_FILES.keys() | {'Holiday', 'Holiday/pending.jpg'}
            or any(not (stat.S_ISDIR if name == 'Holiday' else stat.S_ISREG)(value[2])
                   for name, value in saved.items())):
        raise ValueError('Missing protected album history file or directory.')
    identities(saved.values(), 3)
    first, restart = row['stages']
    selected = first['selected']
    if (selected != restart['selected'] or {path: asset for path, (_, asset) in selected.items()} != COLD_FILES
            or selected['Holiday/first.jpg'][0] != 1
            or {pair[0] for pair in selected.values()} != {1, 100_003, 100_004}
            or sorted(first['originals']) != ['family-photo', 'root-photo'] or restart['originals'] != []
            or min(first['albumReads'], restart['albumReads']) < 1
            or not first['report']['lastSuccessfulSync']
            or first['report']['lastSuccessfulSync'] != restart['report']['lastSuccessfulSync']
            or datetime.fromisoformat(first['report']['lastSuccessfulSync']).tzinfo is None):
        raise ValueError('Different album history mappings, downloads or clock after restart.')
    scan(first['report'], downloads=(2,), unchanged=0, errors=COLD_ERRORS)
    scan(restart['report'], unchanged=2, errors=COLD_ERRORS)


def verify_rename(row, name):
    owned = name == 'owned'
    if (row['case'] != name or row['excluded'] != 100_001 or not re.fullmatch('[a-f0-9]{64}', row['excludedSha256'])
            or row['oldRowId'] != (100_002 if owned else 1) or row['rowId'] != row['oldRowId']
            or row['album'] != 'Moved' or row['leases'] != ([['MOVED', 'left']] if owned else [])
            or row['mutations'] != (OWNED if owned else []) or row['originals'] != ['first-holiday', 'root-photo']
            or not row['reopened']['lastSuccessfulSync']
            or row['changed']['lastSuccessfulSync'] != row['reopened']['lastSuccessfulSync']
            or datetime.fromisoformat(row['reopened']['lastSuccessfulSync']).tzinfo is None):
        raise ValueError('Different album history rename, lease or transfer in ' + name)
    identities([row['directoryId'], row['photoId'], row['rootId']], 2)
    scan(row['initial'], unchanged=0 if owned else 1)
    if name == 'guard':
        scan(row['refusal'], errors=(GUARD_ERROR,))
    elif row['refusal'] is not None:
        raise ValueError('Unexpected album history rename refusal.')
    # The watcher can already have emitted the download report when both paths become visible.
    scan(row['changed'], downloads=(0, 1))
    scan(row['reopened'], unchanged=2)


def verify(reports, worker, revision):
    """Require each independent trial and its packaged worker in the COM1 evidence."""
    if set(reports) != CASES.keys():
        raise ValueError('Missing or unexpected album history results.')
    for name, row in reports.items():
        if row['workerSha256'] != worker or row['previous'] is not False:
            raise ValueError('Different album history worker or pre-fix control.')
        if name == 'cold':
            verify_cold(row, revision)
        elif name in RENAMES:
            verify_rename(row, name)
        else:
            indexed = name == 'indexed'
            count = 258 if indexed else 2
            if (row['indexed'] is not indexed or row['excluded'] != 100_000 or row['mutations'] != []
                    or row['rowId'] != count - 1 or row['count'] != count):
                raise ValueError('Different filtered album history rename in ' + name)
            scan(row['restart'], unchanged=count)
