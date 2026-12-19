"""Host checks for the pipe-loss observer. No desktop, network or product process."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import clock_notifications as candidate
import install
import pipe_loss as trial
import snapshot_batch as batch
import verify_snapshot_batch as replay


def example():
    files = {'app/'+key: value for key, value in candidate.PAIR.items()}
    files.update({name: sha256(data).hexdigest() for name, data in trial.observer_sources().items()})
    inputs = dict(trial=trial.MODE, revision=candidate.REVISION, packageSha256=candidate.PACKAGE, files=files)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    state = dict(session=2, activeConsoleSession=2, windowStation='WinSta0', stationVisible=True,
                 inputDesktop='Default', threadDesktop='Default', threadReceivesInput=True,
                 inputObjectReceivesInput=True, wts=dict(session=2, connectionState=0, lockFlags=1))
    probe = trial.load_probe(install.QA)
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=candidate.REVISION, sha256=candidate.PAIR,
                  packageSha256=candidate.PACKAGE, profilesRemoved=True, freeBytes=2**30, explorerBefore=11,
                  explorerAfter=11, before=state, after=deepcopy(state), originals=trial.originals(probe),
                  watchArguments=probe['WATCH'], cases={})
    names = ['held.png', 'late.png']
    rows = [[index, name, probe['IDS'][name], len(probe['FILES'][name]), 0, 0] for index, name in enumerate(names, 1)]
    before = dict(rows=rows[:1], clocks=['2026-12-17T13:00:00.0000000+00:00'], posts=names[:1])
    after = dict(rows=rows, clocks=['2026-12-17T13:00:01.0000000+00:00'], posts=names)
    for pid, name in enumerate(('stdinOnly', 'bothPipes', 'logControl', 'allPipes'), 40):
        report['cases'][name] = dict(
            passed=True, pid=pid, watchExit=0, nativeWatchSources=1, stopBeforeReply='EOF', brokenPipe=False,
            stdoutClosed=name in ('bothPipes', 'allPipes'), stderrClosed=name == 'allPipes',
            stderrBytes={'logControl': 141, 'allPipes': None}.get(name, 0),
            logBlocked=name in ('logControl', 'allPipes'), logDiagnostic=name == 'logControl',
            afterExit=deepcopy(before), firstRestart=deepcopy(after), secondRestart=deepcopy(after), restartUploads=[1, 0])
    return inputs, desktop, report


class PipeLoss(unittest.TestCase):
    def test_isolated_staging_and_snapshot_replay(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            self.assertEqual(batch.options(trial.MODE, job), {})
            observer = install.product_observer(trial.MODE)
            inventory = observer['stage'](job)
            self.assertEqual(set(inventory), {*trial.HELPERS, 'pipe_loss.py', 'windows_guest.py', 'console_win32.py'})
            self.assertEqual(inventory, {path.name: trial.digest(path) for path in job.iterdir()})
            for helper in trial.HELPERS:
                self.assertEqual((job/helper).read_bytes(), (install.QA/helper).read_bytes())
            with self.assertRaises(FileExistsError):
                observer['stage'](job)
            subprocess.run([sys.executable, '-IB', '-c',
                            'import runpy; ns=runpy.run_path("pipe_loss.py"); probe=ns["load_probe"](ns["HERE"]); '
                            'assert all(k in probe for k in ("trial", "serving", "verdict")); '
                            'assert "preflight" in runpy.run_path("windows_guest.py"); '
                            'assert "Desktop" in runpy.run_path("console_win32.py")'], cwd=job, check=True)
            inputs, _, _ = example()
            hashes = {k: candidate.PAIR.get(k, '1'*64) for k in install.PACKAGE_FILES}
            inputs['files'] = {**{'app/'+k: v for k, v in hashes.items()}, **inventory}
            manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2)+'\n'
            inputs['manifestSha256'] = sha256(manifest.encode()).hexdigest()
            replay.extra_inventory(inputs, {}, {}, hashes, None)
            with self.assertRaisesRegex(ValueError, 'replacement'):
                replay.extra_inventory(inputs, {'retryInputs': {'2': inventory}}, {}, hashes, None)
            inputs['files']['editor_disconnect.py'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'inventory'):
                replay.extra_inventory(inputs, {}, {}, hashes, None)

    def test_requires_pinned_inputs(self):
        inputs, desktop, report = example()
        install.validate_result(inputs, desktop, report)
        for field in ('revision', 'packageSha256'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = deepcopy(inputs)
                bad[field] = '0'*len(inputs[field])
                trial.verify(bad, desktop, report)
        for path in inputs['files']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                bad = deepcopy(inputs)
                bad['files'][path] = '0'*64
                trial.verify(bad, desktop, report)

    def test_requires_all_four_and_original_console(self):
        inputs, desktop, report = example()
        for path, replacement in (
            (('before', 'inputDesktop'), 'Private'), (('after', 'wts', 'lockFlags'), 0),
            (('after', 'session'), 4), (('explorerAfter',), 12), (('profilesRemoved',), False),
            (('freeBytes',), 0), (('originals', 'late.png'), 'a'*64), (('watchArguments',), ['watch']),
            (('packageSha256',), 'a'*64), (('error',), {'kind': 'OSError'}),
            (('cases',), {k: v for k, v in report['cases'].items() if k != 'allPipes'}),
            (('cases', 'bothPipes'), report['cases']['stdinOnly']),
            (('cases', 'logControl', 'logDiagnostic'), False), (('cases', 'logControl', 'stderrBytes'), 0),
            (('cases', 'allPipes', 'stderrClosed'), False), (('cases', 'allPipes', 'stderrBytes'), 0),
            (('cases', 'allPipes', 'logBlocked'), False),
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                bad = deepcopy(report)
                target = bad
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = replacement
                trial.verify(inputs, desktop, bad)

    def test_recomputes_each_observation_even_if_marked_passed(self):
        _, _, report = example()
        probe = trial.load_probe(install.QA)
        for name, case in report['cases'].items():
            trial.check_case(probe, name, dict(case, stopBeforeReply='TCP reset'))
            for path, replacement in (
                (('watchExit',), 101), (('watchExit',), False), (('nativeWatchSources',), 0),
                (('stopBeforeReply',), 'timeout'), (('brokenPipe',), True),
                (('restartUploads',), [0, 0]), (('restartUploads',), [1, 1]),
                (('afterExit', 'posts'), ['held.png', 'late.png']),
                (('afterExit', 'rows', 0, 2), 'another'), (('afterExit', 'clocks'), ['old']),
                (('firstRestart', 'rows', 1, 0), 1), (('firstRestart', 'rows', 1, 3), 9),
                (('firstRestart', 'rows', 1, 5), 1), (('firstRestart', 'posts'), ['held.png']),
                (('firstRestart', 'clocks'), case['afterExit']['clocks']),
                (('secondRestart', 'rows'), []), (('secondRestart', 'posts'), ['held.png', 'late.png', 'late.png']),
            ):
                with self.subTest(case=name, path=path), self.assertRaises(ValueError):
                    bad = deepcopy(case)
                    target = bad
                    for key in path[:-1]:
                        target = target[key]
                    target[path[-1]] = replacement
                    if path[0] == 'firstRestart':
                        bad['secondRestart'] = deepcopy(bad['firstRestart'])
                    trial.check_case(probe, name, bad)


if __name__ == '__main__':
    unittest.main()
