"""Synthetic host replay and isolated DVD checks. No guest or worker starts here."""
import base64
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import album_names as suite
import clock_notifications as candidate
import install


WORKER = candidate.PAIR[suite.WORKER]


def live(case):
    early = case == 'early'
    asset = 'photo-000' if early else 'photo-256'
    original = ('synthetic original ' + asset).encode()
    content = {'edit': b'X'*len(original), 'held-writer': b'W'*len(original)}.get(case, original)
    recovery = case in ('early', 'tail', 'held-writer')
    before = [1 if early else 257, asset, 'Large Album', 0, None]
    stamp = dict(size=len(original), mtimeNs=123)
    return dict(asset=asset, workerSha256=WORKER, initial=before, mutations=[], otherOriginalsUnchanged=256,
                remoteActive=True, remoteAlbum=None, initialFileId=7, localFileId=8 if case == 'replacement' else 7,
                originalSha256=sha256(original).hexdigest(), localSha256=sha256(content).hexdigest(),
                liveErrors=[] if recovery else ['held'], restart=[] if recovery else ['held'],
                after=before[:3]+[1, 'expires'] if recovery else before,
                recoveryFile=('.ifw-internal-album-removals\\'+'a'*32+'\\'+asset+'.jpg') if recovery else None,
                replacementMetadata=dict(original=stamp, beforeSwap=stamp, afterSwap=stamp))


def files():
    cases = {}
    for case in ('oldest', 'newest', 'tie', 'tie-reverse', 'missing', 'modified', 'failure', 'fallback',
                 'mapped', 'occupied', 'occupied-identical', 'case-fold'):
        if case.startswith('occupied'):
            cases[case] = dict(first=dict(rows={}), restartBeforeResolution=dict(report=dict(failed=1), rows={}))
            continue
        winner = 'camera-b' if case in ('newest', 'tie', 'mapped', 'fallback') else 'camera-a'
        phase = dict(report=dict(failed=0), requests=[], accountClock=1,
                     rows={'IMG_0001.jpg': [1, winner], 'IMG_0002.jpg': [2, 'control']},
                     files={'IMG_0001.jpg': sha256(('private original ' + winner).encode()).hexdigest()})
        cases[case] = dict(winner=winner, preservedFileId=4, first=phase, resolved=phase, restartReordered=phase)
    return dict(workerSha256=WORKER, cases=cases)


def titles():
    cases = {}
    for case in ('empty', 'existing', 'local-guard', 'case-only', 'named-conflict', 'named-family', 'uploads'):
        other = {'Family/family.jpg': 2, 'root.jpg': 3}
        resolved = {**other, 'Holiday/first.jpg': 1, 'Holiday 2/second.jpg': 4}
        first = dict(rows=other, accountClock=1, report=dict(downloaded=0, uploaded=0, failed=int(case != 'named-family')))
        last = dict(rows=resolved, accountClock=2, report=dict(downloaded=0, uploaded=0, failed=0))
        cases[case] = dict(collision=first, restartCollision=first, resolved=last, restartResolved=last)
    cases['uploads']['unavailableAlbumPage'] = dict(mutations=[])
    return dict(workerSha256=WORKER, cases=cases)


def separator_fixture():
    peer = SimpleNamespace(originals=[], mutations=[])
    rows = {}

    def session(worker, area, server, paths, selection):
        def call(command, ok):
            conflict = server.albums.get('underscore') == 'Family_2026'
            assert ok != conflict and command == 'scan'
            count = 0
            for value, (album, name) in server.assets.items():
                if conflict and album == 'underscore':
                    continue
                title = server.albums.get(album, '')
                relative = Path(title.replace('\\', '_')) / name
                path = paths[0] / relative
                if not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(('private original ' + value).encode())
                    rows[relative.as_posix()] = [len(rows) + 1, value, title]
                    server.originals.append(value)
                    count += 1
            return [dict(downloaded=count, uploaded=0, failed=int(conflict), pending=0)]
        return SimpleNamespace(call=call)

    albums = SimpleNamespace(running_peer=lambda: nullcontext(peer), download_order=SimpleNamespace(Session=session),
        photo=lambda album, name, key: (album, name), state=lambda path: (dict(rows), len(rows)))
    with mock.patch.dict(sys.modules, duplicate_album_titles=albums), tempfile.TemporaryDirectory() as name:
        return suite.separators(None, Path(name))


def sample():
    reports = {case: {case: live(case)} for case in suite.LIVE}
    reports['separators'] = separator_fixture()
    for case, name in [('reserved-file', '.ifw-internal-test-photo.jpg'), ('long-file', 'A'*80)]:
        reports[case] = dict(transferClock=9, reopened=dict(lastSuccessfulSync=9, failed=1, uploaded=0, pending=0,
            downloaded=0, syncError=name), first=dict(failed=1, uploaded=0, downloaded=2, syncError=name),
            keptIdentity=[4, 5], mappedIds=['kept', 'other', 'sibling'], originalsWhileIncomplete=['sibling', 'other'],
            recoveryOriginals=['reserved'], assetDetailRequests=[], trashRequests=[])
    reports['original-path'] = dict(transferClock=2, originalPath=r'/library/Roll One\Slide Two.jpg',
        originals=['regular'], mappings={'regular.jpg': [1, 'regular']},
        reopened=dict(lastSuccessfulSync=2, failed=1, uploaded=0, pending=0, downloaded=0))
    reports.update(files=files(), titles=titles(), ownership=dict(workerSha256=WORKER, requestedOriginals=['first-holiday'],
        postCreateLists=[dict(right=name) for name in ('Other', 'Holiday', 'Holiday 2')], ownedBeforeReplacement={'key': 1},
        ownedAfterReplacement={}, originalOwnedDirectory=8, removedReplacementDirectory=11, finalAlbums={'owned-id': 'Owned'}))
    phases = ('initial', 'reserved', 'embedded-slash', 'embedded-backslash', 'restartWithReservedTitle', 'restoredTitle')
    stages = {name: dict(clock=5, fileIds={'Holiday': 4, 'Holiday/first.jpg': 2}, rows={'Holiday/first.jpg': 2})
              for name in phases}
    stages['restoredTitle']['rows'].update(a=1, b=3, c=4)
    reports['reserved-title'] = dict(control=False, watcherPids=[2, 4], remoteMutations=[], stages=stages,
        coldRestart=dict(coldStarts=[{}, {}], emptyOverlongAlbumErrors=1), guards=dict(reusedFileId=4),
        liveRetries=dict(otherCollision={}, independentReplacement={}),
        folderChanges=dict(postCreation={}, twoRenames={}, claimedDestination={}),
        ownedReplacement=dict(albumStillPresent=True, finalLeases={}, remainingMembership='owned-id'))
    inputs = dict(revision=candidate.REVISION, packageSha256=candidate.PACKAGE, trial=suite.MODE,
                  files={'app/' + k: v for k, v in candidate.PAIR.items()})
    desktop = dict(session=7, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False,
                   preparationMediumAbsent=True, logonCleanup=True)
    return inputs, desktop, dict(session=7, standardUser=True, architecture='AMD64', sourceRevision=candidate.REVISION,
        packageSha256=candidate.PACKAGE, sha256=dict(candidate.PAIR), profilesRemoved=True, reports=reports, errors={})


class AlbumNames(unittest.TestCase):
    def test_isolated_staging_imports_without_the_checkout(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            files = install.observer_files(job, suite.MODE, None)
            self.assertEqual(files, {p.name: sha256(p.read_bytes()).hexdigest() for p in job.iterdir()})
            self.assertIn(r'ifw-desktop-qa\ifw-ui', (job/'windows_guest.py').read_text())
            self.assertFalse(any(p.endswith('.exe') for p in files))
            self.assertNotIn('cold', suite.OBSERVERS)
            self.assertNotIn('restored_album_edit.py', files)
            for script in sorted({s for s, *_ in suite.OBSERVERS.values()} | {'album_names'}):
                with self.subTest(script=script):
                    run = subprocess.run([sys.executable, '-X', 'utf8', '-IB', '-c', suite.LAUNCH, job/(script+'.py'),
                                          '--help'], cwd=job, text=True, capture_output=True, timeout=15)
                    self.assertEqual(run.returncode, 0, run.stderr)
            # Lazy imports in the held-writer and reserved-title cases.
            imports = 'import sys; sys.path.insert(0,sys.argv[1]); import ' + ','.join(suite.HELPERS)
            subprocess.run([sys.executable, '-IB', '-c', imports, job], check=True, cwd=job, timeout=15)

    def test_wrong_package_never_reaches_seed(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            receipt = root/'receipt.json'
            for patch in [dict(revision='a'*40), dict(entries={**candidate.PAIR, suite.WORKER: 'c'*64}),
                          dict(packageSha256='b'*64, repeatSha256='b'*64)]:
                data = dict(revision=candidate.REVISION, packageSha256=candidate.PACKAGE, repeatSha256=candidate.PACKAGE,
                            entries=candidate.PAIR)
                data.update(patch)
                receipt.write_text(json.dumps(data))
                with mock.patch.object(install.bootstrap, 'digest', side_effect=[
                        install.bootstrap.ISO_SHA, install.bootstrap.PYTHON_SHA, data['packageSha256']]):
                    with self.assertRaisesRegex(ValueError, 'bc7b7918'):
                        install.prepare(root, None, None, None, receipt, 'encrypted-local', suite.MODE, None)
                self.assertFalse((root/'seed').exists())

    def test_no_retry_or_reused_profile_after_a_failed_observation(self):
        report = dict(reports={}, errors={})
        failed = subprocess.CompletedProcess([], 1, '', '  File "D:\\qa\\large_album_unassign.py", line 197\nprivate text')
        with tempfile.TemporaryDirectory() as name, mock.patch.object(suite.subprocess, 'run', return_value=failed) as run:
            suite.observe(Path('synthetic-worker'), Path(name), report)
            self.assertFalse(list(Path(name).iterdir()))
            self.assertEqual(run.call_count, len(suite.OBSERVERS))
            self.assertEqual(len({c.kwargs['cwd'] for c in run.call_args_list}), run.call_count)
            self.assertTrue(all(c.kwargs['cwd'] == c.kwargs['env']['TEMP'] for c in run.call_args_list))
            self.assertEqual(report['errors']['early'], dict(exit=1, frames=[('large_album_unassign.py', '197')]))
            self.assertNotIn('private text', json.dumps(report))

    def test_replay_preserves_failed_reports(self):
        inputs, desktop, result = sample()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for failed in (False, True):
                if failed:
                    result['errors']['edit'] = dict(exit=1)
                raw = json.dumps(result).encode()
                stats = dict(desktop=desktop)
                install.save_result(root, inputs, stats, base64.b64encode(raw))
                self.assertEqual((root/'native-com1-result.json').read_bytes(), raw)
                self.assertIs(stats['uiResultAccepted'], not failed)
                if failed:
                    with self.assertRaises(RuntimeError):
                        install.require_combined_checks(inputs, stats)
                else:
                    install.require_combined_checks(inputs, stats)

    def test_crossed_or_incomplete_ntfs_results_fail(self):
        inputs, desktop, result = sample()
        for change in (
                lambda r: r.update(session=8),
                lambda r: r.update(profilesRemoved=False),
                lambda r: r.update(sourceRevision='1'*40),
                lambda r: r['reports'].pop('recreated-album'),
                lambda r: r['reports']['early']['early'].update(localFileId=3),
                lambda r: r['reports']['tail']['tail'].update(recoveryFile='photo-256.jpg'),
                lambda r: r['reports']['tail']['tail'].update(workerSha256='a'*64),
                lambda r: r['reports']['edit']['edit'].update(restart=[]),
                lambda r: r['reports']['held-writer']['held-writer'].update(localSha256='b'*64),
                lambda r: r['reports']['replacement']['replacement'].update(localFileId=7),
                lambda r: r['reports']['reserved-file'].update(trashRequests=['kept']),
                lambda r: r['reports']['long-file'].update(recoveryOriginals=[]),
                lambda r: r['reports']['original-path']['mappings'].update({'Slide Two.jpg': [2, 'literal']}),
                lambda r: r['reports']['files']['cases']['case-fold'].update(winner='camera-b'),
                lambda r: r['reports']['titles']['cases']['case-only']['collision']['report'].update(failed=0),
                lambda r: r['reports']['ownership'].update(ownedAfterReplacement={'key': 'owned-id'}),
                lambda r: r['reports']['separators']['stages']['collisionRestart'].update(directory=0),
                lambda r: r['reports']['separators']['stages']['resolved']['files'].pop('Second family/photo.jpg'),
                lambda r: r['reports']['separators'].update(mutations=[['POST', '/api/albums']]),
                lambda r: r['reports']['reserved-title']['stages'].pop('embedded-backslash')):
            changed = deepcopy(result)
            change(changed)
            with self.subTest(line=change.__code__.co_firstlineno), self.assertRaises((ValueError, RuntimeError)):
                install.validate_result(inputs, desktop, changed)
