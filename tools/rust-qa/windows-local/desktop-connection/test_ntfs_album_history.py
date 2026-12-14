"""Check the large album observer and its COM1 evidence without launching Windows."""
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ntfs_album_history as albums


WORKER = '1'*64
REVISION = '2'*40


def evidence(worker, revision, *, conflicts=False, ntfs_renames=False, indexed_moves=False):
    def scan(unchanged, downloads=0, reasons=()):
        return dict(uploaded=0, failed=len(reasons), pending=0, downloaded=downloads, unchanged=unchanged,
                    errors=list(reasons), lastSuccessfulSync='2026-12-14T01:02:03.4567890+00:00')

    def cold_stage(restart):
        return dict(report=scan(2 if restart else 0, 0 if restart else 2, albums.COLD_ERRORS),
                    originals=[] if restart else ['root-photo', 'family-photo'], albumReads=1,
                    selected={'Holiday/first.jpg': [1, 'first-holiday'], 'root.jpg': [100003, 'root-photo'],
                              'Family/family.jpg': [100004, 'family-photo']})

    common = dict(workerSha256=worker, previous=False)
    files = {'Holiday': [9, 1, stat.S_IFDIR], 'Holiday/pending.jpg': [9, 2, stat.S_IFREG]}
    files.update({name: [9, index, stat.S_IFREG] for index, name in enumerate(albums.COLD_FILES, 3)})
    reports = dict(cold=dict(common, former=False, sourceRevision=revision, excludedRows=100001, historyPreserved=True,
                             historySha256='3'*64, stages=[cold_stage(False), cold_stage(True)],
                             mutations=[], identities=files))
    for name in ('remote', 'guard', 'owned'):
        owned = name == 'owned'
        rowid = 100002 if owned else 1
        reports[name] = dict(common, case=name, excluded=100001, excludedSha256='4'*64, initial=scan(0 if owned else 1),
                             refusal=scan(0, reasons=(albums.GUARD_ERROR,)) if name == 'guard' else None,
                             directoryId=[9, 1], photoId=[9, 2], rootId=[9, 3], oldRowId=rowid, rowId=rowid,
                             album='Moved', leases=[['MOVED', 'left']] if owned else [],
                             mutations=[['POST', '/api/albums', {'albumName': 'Holiday'}],
                                        ['PATCH', '/api/albums/left', {'albumName': 'Moved'}]] if owned else [],
                             changed=scan(1, 1), reopened=scan(2), originals=['first-holiday', 'root-photo'])
    for name, count in (('held', 2), ('indexed', 258)):
        reports[name] = dict(common, indexed=name == 'indexed', excluded=100000, mutations=[],
                             rowId=count-1, count=count, restart=scan(count))
    if conflicts:
        for case in ('owned', 'remote'):
            owned = case == 'owned'
            stages = {}
            for index, name in enumerate(('before', 'stable', 'refused', 'retry', 'reverted', 'renamed', 'reopened')):
                title = 'Recovered' if name in ('renamed', 'reopened') else 'Holiday'
                refused = name in ('refused', 'retry')
                error = 'mirror: renamed mapping destination is already occupied' if refused else None
                stage = dict(folder='Moved' if owned and refused else title,
                             title='Moved' if not owned and refused else title, leases=[],
                             report=dict(scan(0, reasons=[error]) if refused else scan(2), syncError=error),
                             mappings={'early-holiday': [2 if owned else 1, title+r'\early.jpg'],
                                       'first-holiday': [3 if owned else 2, title+r'\first.jpg'],
                                       'stale-moved': [1 if owned else 3, r'Moved\first.jpg']})
                if name != 'reopened':
                    stage['albumReads'] = 5 + 2*index
                    if owned:
                        stage['leases'] = [[1, 'f'*64, r'C:\IFW-UI\PRIVATE\MIRROR', title.upper(), 'left']]
                stages[name] = stage
            mutations = [['POST', '/api/albums', {'albumName': 'Holiday'}],
                         ['PATCH', '/api/albums/left', {'albumName': 'Recovered'}]] if owned else []
            reports[case+'Conflict'] = dict(common, case=case, clean=False, identities=[[9, 1], [9, 2], [9, 3]],
                                            originals=['early-holiday', 'first-holiday'], mutations=mutations, stages=stages)
    if ntfs_renames:
        reports['periodic'] = dict(reports['indexed'], excluded=0, periodic=True, nativeWatchSources=16,
                                   periodicOnlySources=1, restart=scan(258))
        for case in ('owned', 'remote', 'guard', 'ownedConflict', 'remoteConflict'):
            reports[case]['localRenames'] = []
        for case in ('owned', 'remote', 'guard'):
            reports[case]['stable'] = scan(1) if case == 'owned' else None
        for case in ('owned', 'ownedConflict'):
            row = reports[case]
            files = [row['directoryId'], row['photoId']] if case == 'owned' else row['identities']
            moves = [('Holiday', 'Moved', 5)]
            if case == 'ownedConflict':
                moves.extend([('Moved', 'Holiday', None), ('Holiday', 'Recovered', 32)])
            for old, new, code in moves:
                row['localRenames'].append({'from': old, 'to': new, 'barrier': 'unassigned',
                                            'method': 'parked' if code else 'direct', 'winerror': code,
                                            'before': files, 'after': files})
    if indexed_moves:
        reports['periodic']['secondRename'] = dict(
            workerHoldsFile=True, rowId=257, fileId=123, modifiedNs=123456,
            unchangedAfterRestart=258, to='renamed-again.jpg', **{'from': 'renamed.jpg'})
        for case in ('activeMove', 'heldMove'):
            held = case == 'heldMove'
            stages = {}
            for index, name in enumerate(('before', 'stable', 'refused', 'retry', 'renamed', 'settled', 'reopened')):
                refused = name in ('refused', 'retry')
                if refused and not held:
                    continue
                moved = name in ('renamed', 'settled', 'reopened')
                folder = 'Moved' if moved else 'Holiday'
                issue = ('mirror: could not verify or publish the album directory move',)
                stages[name] = dict(
                    folder=folder, title='Moved' if refused else folder, mappingSha256=('5' if moved else '4')*64,
                    albumReads=5 + 2*index, report=scan(0, reasons=issue) if refused else scan(257),
                    leases=[] if name == 'reopened' else [[1, 'f'*64, r'C:\IFW-UI\MIRROR', folder.upper(), 'left']])
            reports[case] = dict(common, count=257, originals=257, stages=stages, directoryId=[9, 1],
                                 tail=dict(rowId=257, asset='photo-257', identity=[9, 2]),
                                 obstruction='child-reader' if held else None,
                                 stopExit=int(held), stopError='storage worker reported unsuccessful writes' if held else None,
                                 mutations=albums.OWNED[:1], fileIdsSha256='6'*64, rowIdsSha256='7'*64)
    return reports


class AlbumHistory(unittest.TestCase):
    def test_require_the_second_rename_and_ownership_through_both_refusals(self):
        opts = dict(conflicts=True, ntfs_renames=True, indexed_moves=True)
        albums.verify(evidence(WORKER, REVISION, **opts), WORKER, REVISION, **opts)
        for case, edit in (
            ('periodic', lambda r: r.pop('secondRename')),
            ('periodic', lambda r: r['secondRename'].update(workerHoldsFile=False)),
            ('periodic', lambda r: r['secondRename'].update(fileId=0)),
            ('periodic', lambda r: r['secondRename'].update(unchangedAfterRestart=257)),
            ('periodic', lambda r: r['secondRename'].update(modifiedNs=None)),
            ('activeMove', lambda r: r.update(stopExit=1)),
            ('activeMove', lambda r: r['tail'].update(rowId=256)),
            ('activeMove', lambda r: r['stages']['renamed'].update(leases=[])),
            ('heldMove', lambda r: r.update(obstruction=None)),
            ('heldMove', lambda r: r['stages']['retry'].update(leases=[])),
            ('heldMove', lambda r: r['stages']['refused'].update(mappingSha256='0'*64)),
            ('heldMove', lambda r: r['stages']['reopened']['report'].update(unchanged=256)),
            ('heldMove', lambda r: r.update(stopError=None)),
        ):
            with self.subTest(case=case, edit=edit):
                proof = evidence(WORKER, REVISION, **opts)
                edit(proof[case])
                with self.assertRaisesRegex(ValueError, 'album history'):
                    albums.verify(proof, WORKER, REVISION, **opts)

    def test_require_the_periodic_source_and_distinguish_parked_moves_from_direct_moves(self):
        proof = evidence(WORKER, REVISION, conflicts=True, ntfs_renames=True)
        albums.verify(proof, WORKER, REVISION, conflicts=True, ntfs_renames=True)
        with self.assertRaisesRegex(ValueError, 'album history'):
            albums.verify(proof, WORKER, REVISION, conflicts=True)
        for case, edit in (
            ('periodic', lambda r: r.update(excluded=100000)),
            ('periodic', lambda r: r.update(periodic=False)),
            ('indexed', lambda r: r.update(periodic=True)),
            ('periodic', lambda r: r.update(nativeWatchSources=15)),
            ('periodic', lambda r: r.update(periodicOnlySources=0)),
            ('periodic', lambda r: r.update(rowId=258)),
            ('periodic', lambda r: r['restart'].update(pending=1)),
            ('owned', lambda r: r['stable'].update(unchanged=0)),
            ('owned', lambda r: r['localRenames'][0].update(method='direct')),
            ('owned', lambda r: r['localRenames'][0].update(winerror=2)),
            ('owned', lambda r: r['localRenames'][0].update(after=[[9, 1], [9, 8]])),
            ('ownedConflict', lambda r: r['localRenames'][1].update(method='parked')),
            ('ownedConflict', lambda r: r['localRenames'][1].update(barrier='none')),
            ('ownedConflict', lambda r: r['localRenames'][2].update(to='Moved')),
            ('ownedConflict', lambda r: r['localRenames'].pop()),
            ('remoteConflict', lambda r: r.update(localRenames=[{}])),
        ):
            with self.subTest(case=case, edit=edit):
                proof = evidence(WORKER, REVISION, conflicts=True, ntfs_renames=True)
                edit(proof[case])
                with self.assertRaisesRegex(ValueError, 'album history'):
                    albums.verify(proof, WORKER, REVISION, conflicts=True, ntfs_renames=True)

    def test_require_two_complete_conflicts_only_after_the_fix(self):
        proof = evidence(WORKER, REVISION, conflicts=True)
        albums.verify(proof, WORKER, REVISION, conflicts=True)
        with self.assertRaisesRegex(ValueError, 'album history'):
            albums.verify(proof, WORKER, REVISION)
        for case in ('ownedConflict', 'remoteConflict'):
            for edit in (
                lambda r: r.update(clean=True),
                lambda r: r.update(previous=True),
                lambda r: r.update(workerSha256='5'*64),
                lambda r: r['stages'].pop('reverted'),
                lambda r: r['stages']['retry'].update(albumReads=r['stages']['refused']['albumReads']),
                lambda r: r['stages']['retry']['report'].update(errors=['different']),
                lambda r: r['stages']['refused']['mappings'].update({'early-holiday': [1, r'Moved\early.jpg']}),
                lambda r: r['stages']['retry'].update(leases=[] if case == 'ownedConflict' else [['unexpected']]),
                lambda r: r['stages']['retry'].update(title='invalid'),
                lambda r: r['stages']['reverted']['report'].update(lastSuccessfulSync=None),
                lambda r: r['stages']['renamed']['mappings'].pop('stale-moved'),
                lambda r: r['stages']['reopened']['report'].update(downloaded=1),
                lambda r: r['mutations'].append(['PATCH', '/api/albums/left', {'albumName': 'Moved'}]),
            ):
                with self.subTest(case=case, edit=edit):
                    proof = evidence(WORKER, REVISION, conflicts=True)
                    edit(proof[case])
                    with self.assertRaisesRegex(ValueError, 'album history'):
                        albums.verify(proof, WORKER, REVISION, conflicts=True)

    def test_require_all_six_worker_results_and_no_previous_control(self):
        albums.verify(evidence(WORKER, REVISION), WORKER, REVISION)
        for name in albums.CASES:
            for change in (None, dict(workerSha256='0'*64), dict(previous=True)):
                with self.subTest(case=name, change=change):
                    result = evidence(WORKER, REVISION)
                    if change:
                        result[name].update(change)
                    else:
                        del result[name]
                    with self.assertRaisesRegex(ValueError, 'album history'):
                        albums.verify(result, WORKER, REVISION)

    def test_reject_changed_mapping_missing_guard_or_replayed_transfer(self):
        for case, edit in (
            ('cold', lambda r: r.update(former=True)),
            ('cold', lambda r: r.update(sourceRevision='a'*40)),
            ('cold', lambda r: r.update(excludedRows=16)),
            ('cold', lambda r: r.update(historyPreserved=False)),
            ('cold', lambda r: r['identities'].pop('Holiday/pending.jpg')),
            ('cold', lambda r: r['stages'][0]['report'].update(errors=['other', 'missing'])),
            ('cold', lambda r: r['stages'][1]['selected']['root.jpg'].reverse()),
            ('cold', lambda r: r['stages'][1].update(originals=['root-photo'])),
            ('cold', lambda r: r['stages'][1]['report'].update(lastSuccessfulSync=None)),
            ('remote', lambda r: r.update(case='guard')),
            ('remote', lambda r: r.update(rowId=100003)),
            ('remote', lambda r: r.update(mutations=[['PATCH', '/api/albums/left']])),
            ('guard', lambda r: r.update(refusal=None)),
            ('guard', lambda r: r['refusal'].update(errors=['mapping read exceeds its resource limit'])),
            ('guard', lambda r: r['reopened'].update(downloaded=1)),
            ('owned', lambda r: r['mutations'].reverse()),
            ('owned', lambda r: r.update(leases=[])),
            ('owned', lambda r: r.update(rootId=r['photoId'])),
            ('owned', lambda r: r.update(originals=['first-holiday'])),
            ('held', lambda r: r.update(excluded=99999)),
            ('held', lambda r: r.update(mutations=[['DELETE', '/api/assets']])),
            ('indexed', lambda r: r.update(indexed=False)),
            ('indexed', lambda r: r.update(rowId=1)),
            ('indexed', lambda r: r['restart'].update(unchanged=257)),
        ):
            with self.subTest(case=case, edit=edit):
                result = evidence(WORKER, REVISION)
                edit(result[case])
                with self.assertRaisesRegex(ValueError, 'album history'):
                    albums.verify(result, WORKER, REVISION)

    def test_private_profiles_distinct_options_and_failure_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            area = Path(tmp)
            worker = area/'worker.exe'
            reports, errors = {}, {}

            def observe(command, *, cwd, env, **kwargs):
                self.assertEqual(command[:4], [sys.executable, '-X', 'utf8', '-IB'])
                self.assertEqual(command[5], worker)
                self.assertEqual(cwd, area)
                for key in ('TEMP', 'TMP', 'TMPDIR'):
                    self.assertEqual(env[key], str(area))
                script = command[4].name
                args = command[6:]
                if script == 'large_filtered_move.py':
                    return subprocess.CompletedProcess(command, 0, json.dumps([script, *args]))
                self.assertEqual(args[-4:-1], ['--temp-root', area, '--output'])
                if '--case' in args and args[1] == 'guard':
                    return subprocess.CompletedProcess(command, 1, '', 'trial failed')
                with args[-1].open('x') as stream:
                    json.dump([script, *args[:-4]], stream)
                return subprocess.CompletedProcess(command, 0, '')

            with patch.object(subprocess, 'run', side_effect=observe):
                albums.exercise(area, worker, {}, reports, errors, conflicts=True, ntfs_renames=True)
            self.assertEqual(errors, {'albumHistory.guard': dict(exit=1, log='trial failed')})
            self.assertEqual(reports, dict(cold=['large_cold_history.py'],
                                           remote=['large_album_rename.py', '--case', 'remote'],
                                           owned=['large_album_rename.py', '--case', 'owned'],
                                           remoteConflict=['album_rename_conflict.py', '--case', 'remote'],
                                           ownedConflict=['album_rename_conflict.py', '--case', 'owned'],
                                           held=['large_filtered_move.py'],
                                           periodic=['large_filtered_move.py', '--periodic'],
                                           indexed=['large_filtered_move.py', '--indexed']))
