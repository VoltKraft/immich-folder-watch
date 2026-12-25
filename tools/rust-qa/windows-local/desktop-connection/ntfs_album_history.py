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
CONFLICT_ERROR = 'renamed mapping destination is already occupied'
CONFLICTS = {case+'Conflict': ('album_rename_conflict.py', ('--case', case)) for case in ('remote', 'owned')}
STAGES = ('before', 'stable', 'refused', 'retry', 'reverted', 'renamed', 'reopened')


ACTIVE_MOVES = {'activeMove': ('indexed_album_move.py', ()),
                'heldMove': ('indexed_album_move.py', ('--hold',))}


def trial_cases(conflicts, ntfs_renames, indexed_moves=False):
    cases = CASES | CONFLICTS if conflicts else CASES
    if indexed_moves:
        if not ntfs_renames:
            raise ValueError('Indexed moves require the periodic album history trial.')
        cases = cases | ACTIVE_MOVES
    if ntfs_renames:
        return cases | {'periodic': ('large_filtered_move.py', ('--periodic',))}
    return cases


def exercise(area, worker, env, reports, errors, *, conflicts=False, ntfs_renames=False, indexed_moves=False):
    """Keep the per-case profiles, including the default tempfile root, on fixed NTFS."""
    private = dict(env, TEMP=str(area), TMP=str(area), TMPDIR=str(area))
    cases = trial_cases(conflicts, ntfs_renames, indexed_moves)
    for name, (script, options) in cases.items():
        command = [sys.executable, '-X', 'utf8', '-IB', HERE/script, worker, *options]
        output = None
        if name == 'cold' or name in RENAMES or name in CONFLICTS or name in ACTIVE_MOVES:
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


def verify_conflict(row, name):
    """The second target is occupied. No first-row change or lease loss may precede recovery."""
    owned = name == 'ownedConflict'
    mutations = [OWNED[0], ['PATCH', '/api/albums/left', {'albumName': 'Recovered'}]] if owned else []
    stages = row['stages']
    if (row['case']+'Conflict' != name or row['clean'] is not False or set(stages) != set(STAGES)
            or row['originals'] != ['early-holiday', 'first-holiday'] or row['mutations'] != mutations
            or len(row['identities']) != 3):
        raise ValueError('Different album history conflict trial.')
    identities(row['identities'], 2)
    clock = stages['before']['report']['lastSuccessfulSync']
    if not clock or datetime.fromisoformat(clock).tzinfo is None:
        raise ValueError('Missing album history conflict clock.')
    initial = stages['before']['leases']
    if owned and (len(initial) != 1 or len(initial[0]) != 5 or initial[0][0] != 1
                  or not re.fullmatch('[a-f0-9]{64}', initial[0][1]) or not initial[0][2]):
        raise ValueError('Different album history conflict owner.')
    reads = 0
    for label in STAGES:
        stage = stages[label]
        refused = label in ('refused', 'retry')
        mapped = 'Recovered' if label in ('renamed', 'reopened') else 'Holiday'
        folder = 'Moved' if refused and owned else mapped
        title = 'Moved' if refused and not owned else mapped
        leases = [[*initial[0][:3], mapped.upper(), 'left']] if owned and label != 'reopened' else []
        expected = {'early-holiday': [2 if owned else 1, mapped+r'\early.jpg'],
                    'first-holiday': [3 if owned else 2, mapped+r'\first.jpg'],
                    'stale-moved': [1 if owned else 3, r'Moved\first.jpg']}
        if label != 'reopened':
            if stage['albumReads'] < reads + 2:
                raise ValueError('Missing independent album history conflict inventory.')
            reads = stage['albumReads']
        report = stage['report']
        scan(report, unchanged=0 if refused else 2, errors=(CONFLICT_ERROR,) if refused else ())
        if (stage['folder'] != folder or stage['title'] != title or stage['leases'] != leases
                or stage['mappings'] != expected or report['lastSuccessfulSync'] != clock
                or report['syncError'] != (report['errors'][0] if refused else None)):
            raise ValueError('Different album history conflict result in ' + label)


def verify_local_renames(row, name):
    """Keep the Windows refusal and the fallback move distinct from a direct rename."""
    moves = []
    if name in RENAMES:
        if name == 'owned':
            scan(row.get('stable'), unchanged=1)
            moves = [('Holiday', 'Moved')]
        elif row['stable'] is not None:
            raise ValueError('Unexpected album history stabilization scan.')
        files = [row['directoryId'], row['photoId']]
    else:
        if name == 'ownedConflict':
            moves = [('Holiday', 'Moved'), ('Moved', 'Holiday'), ('Holiday', 'Recovered')]
        files = row['identities']
    if len(row['localRenames']) != len(moves):
        raise ValueError('Different number of local album history renames.')
    for event, (old, new) in zip(row['localRenames'], moves):
        error = event['winerror']
        if (error not in (None, 5, 32, 33) or event['method'] != ('direct' if error is None else 'parked')
                or event['from'] != old or event['to'] != new or event['barrier'] != 'unassigned'
                or event['before'] != files or event['after'] != files):
            raise ValueError('Different local album history rename or Windows refusal.')


def verify_active_move(row, held):
    """Compare the live ownership, every mapping and the retry after releasing an NTFS child."""
    stages = row['stages']
    labels = ['before', 'stable'] + (['refused', 'retry'] if held else []) + ['renamed', 'settled', 'reopened']
    tail = row['tail']
    if (row['count'] != 257 or row['originals'] != 257 or tail['rowId'] != 257
            or tail['asset'] != 'photo-257' or row['mutations'] != OWNED[:1]
            or row['stopExit'] != int(held)
            or row['stopError'] != ('storage worker reported unsuccessful writes' if held else None)
            or row['obstruction'] != ('child-reader' if held else None) or set(stages) != set(labels)):
        raise ValueError('Different active album history move.')
    identities([row['directoryId'], tail['identity']], 2)
    old, new = (stages[label]['mappingSha256'] for label in ('before', 'renamed'))
    if old == new or not all(re.fullmatch('[a-f0-9]{64}', value)
                              for value in (old, new, row['fileIdsSha256'], row['rowIdsSha256'])):
        raise ValueError('Different active album history digests.')
    owner = stages['before']['leases']
    if (len(owner) != 1 or len(owner[0]) != 5 or not re.fullmatch('[a-f0-9]{64}', owner[0][1])
            or not owner[0][2]):
        raise ValueError('Missing active album history owner.')
    reads = 0
    for label in labels:
        stage = stages[label]
        refused = label in ('refused', 'retry')
        moved = label in ('renamed', 'settled', 'reopened')
        folder = 'Moved' if moved else 'Holiday'
        leases = stage['leases']
        if (stage['folder'] != folder or stage['title'] != ('Moved' if refused else folder)
                or stage['mappingSha256'] != (new if moved else old)
                or stage['albumReads'] < reads + (1 if label == 'reopened' else 2)
                or (leases != [] if label == 'reopened' else
                    len(leases) != 1 or leases[0][0] < 1
                    or leases[0][1:] != [*owner[0][1:3], folder.upper(), 'left'])):
            raise ValueError('Different active album history at ' + label)
        reads = stage['albumReads']
        scan(stage['report'], unchanged=0 if refused else 257,
             errors=('could not verify or publish the album directory move',) if refused else ())


def verify(reports, worker, revision, *, conflicts=False, ntfs_renames=False, indexed_moves=False):
    """Require each independent trial and its packaged worker in the COM1 evidence."""
    cases = trial_cases(conflicts, ntfs_renames, indexed_moves)
    if set(reports) != cases.keys():
        raise ValueError('Missing or unexpected album history results.')
    for name, row in reports.items():
        if row['workerSha256'] != worker or row['previous'] is not False:
            raise ValueError('Different album history worker or pre-fix control.')
        if name in ACTIVE_MOVES:
            verify_active_move(row, name == 'heldMove')
        elif name == 'cold':
            verify_cold(row, revision)
        elif name in RENAMES:
            verify_rename(row, name)
        elif name in CONFLICTS:
            verify_conflict(row, name)
        else:
            periodic = name == 'periodic'
            indexed = name in ('indexed', 'periodic')
            count = 258 if indexed else 2
            if (row['indexed'] is not indexed or row['excluded'] != (0 if periodic else 100_000)
                    or row['mutations'] != []
                    or row['rowId'] != count - 1 or row['count'] != count):
                raise ValueError('Different filtered album history rename in ' + name)
            if ntfs_renames and row.get('periodic', False) is not periodic:
                raise ValueError('Different periodic album history mode.')
            if periodic and (row['nativeWatchSources'] != 16 or row['periodicOnlySources'] != 1):
                raise ValueError('Different periodic album history inventory.')
            if periodic and indexed_moves:
                second = row.get('secondRename') or {}
                if (second.get('from') != 'renamed.jpg' or second.get('to') != 'renamed-again.jpg'
                        or second.get('workerHoldsFile') is not True or second.get('rowId') != 257
                        or second.get('unchangedAfterRestart') != count
                        or any(type(second.get(k)) is not int or second[k] <= 0 for k in ('fileId', 'modifiedNs'))):
                    raise ValueError('Different second album history rename.')
            scan(row['restart'], unchanged=count)
        if ntfs_renames and (name in RENAMES or name in CONFLICTS):
            verify_local_renames(row, name)
