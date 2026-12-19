"""Use tiny synthetic DVDs and serial reports. No Windows binaries or media trees run here."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_cases
import trial


WORKER = 'immich-folder-watch-worker.exe'


def report(case, previous=False):
    def phase(name, uploaded=1, failed=0, **extra):
        return dict(phase=name, summary=dict(uploaded=uploaded, failed=failed), **extra)

    blocked = phase('above-former-limit', 0, 1)
    if case == 'eligible':
        first = phase('first-original', maxReportedPending=100_001, mappings=[dict(relative_path='selected.jpg')])
        first['summary']['pending'] = 100_000
        phases = [blocked if previous else first]
    elif case == 'filtered':
        saved = dict(mappings=[1] if previous else [1, 2], accountClock=[2])
        phases = ([blocked, phase('at-former-limit', **saved)] if previous else
                  [phase('first-original'), phase('new-arrival', **saved)])
        phases.append(phase('cold-restart', 0, **saved))
        if not previous:
            phases.extend([phase('new-arrival-after-restart'),
                           phase('manual-scan-short-readiness-timeout', mappings=[1, 2, 3, 4])])
    else:
        before = dict(retainedRows=100_000, retainedRowsSha256='e'*64, removedPhotoRows=1,
                      newPhotoRows=[], accountClock=1)
        after = before if previous else dict(before, removedPhotoRows=0, newPhotoRows=[[42, 'asset']], accountClock=2)
        phases = [phase('original-seed-transfer'), dict(phase='prepared-history', **before),
                  phase('scan-existing-history', int(not previous), int(previous), **after)]
        if not previous:
            phases.append(phase('reopen-existing-history', 0, **after))
    return dict(case=case, previous=previous, phases=phases, sourceRevision=trial.UPLOAD_ALL_CONTROL if previous else 'b'*40,
                workerSha256='c'*64, batchSize=1, transferOrder='oldestFirst', timeoutSeconds=900,
                initialEntries=2 if case == 'history' else 100_001, eligibleAtStart=100_001 if case == 'eligible' else 1,
                existingHistoryRows=100_001 if case == 'history' else 0, tempRemoved=True)


class UploadAllTests(unittest.TestCase):
    def test_select_all_inventory_cases_or_keep_the_original_defaults(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            root = Path(tmp)
            (root/'jobs').mkdir()
            (root/'qemu.pid').touch()
            base = ['trial.py', tmp, 'program.zip', 'receipt.json', 'results']
            options = ['--case', 'filtered', '--case', 'history', '--case', 'eligible']
            for args, cases in [([], ['watch', 'stop']), (options, ['filtered', 'history', 'eligible']),
                                (['--previous', *options], ['filtered', 'history', 'eligible'])]:
                with patch.object(sys, 'argv', base+args), patch.object(trial, 'run_trial') as run:
                    trial.main()
                    request, selected = run.call_args.args
                    self.assertEqual(selected, cases)
                    self.assertEqual(request.previous, '--previous' in args)

    def test_disc_selects_the_fixture_and_rejects_crossed_controls(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root/'jobs').mkdir()
            package, receipt = root/'worker.zip', root/'build.json'
            for previous, revision in [(False, 'b'*40), (True, '0892ad1b16299840a7522444361119e1e55644af')]:
                with zipfile.ZipFile(package, 'w') as archive:
                    for member, value in [(WORKER, b'synthetic'), ('REVISION.txt', revision.encode())]:
                        (root/member).write_bytes(value)
                        archive.writestr('portable/'+member, value)
                receipt.write_text(json.dumps(dict(revision=revision, packageSha256=trial.digest(package),
                                                   repeatSha256=trial.digest(package),
                                                   entries={key:trial.digest(root/key) for key in (WORKER, 'REVISION.txt')})))
                with patch.object(trial, 'publish_dvd', side_effect=lambda root, stage, job: job):
                    for case in ('filtered', 'eligible', 'history'):
                        job = trial.disk(root, package, receipt, previous, [case], None)
                        self.assertEqual(set(job['files']), {WORKER, 'REVISION.txt', 'run_cases.py',
                                                             'large_upload_inventory.py', 'upload_new_stop.py', 'worker_flow.py'})
                        with self.assertRaisesRegex(ValueError, 'reference revision'):
                            trial.disk(root, package, receipt, not previous, [case], None)
                    if previous:
                        with self.assertRaisesRegex(ValueError, 'reference revision'):
                            trial.disk(root, package, receipt, True, ['history', 'watch'], None)

    def test_guest_runs_the_selected_case_in_a_clean_directory(self):
        disc = Path('disc')
        with tempfile.TemporaryDirectory() as name, patch.object(sys, 'argv', []):
            root = Path(name)
            for previous in (False, True):
                for case in ('filtered', 'eligible', 'history'):
                    expected = report(case, previous)
                    output = root/'result.json'
                    script = str(disc/'large_upload_inventory.py')
                    with patch.object(run_cases.runpy, 'run_path',
                                      side_effect=lambda *a, **k: output.write_text(json.dumps(expected))) as run:
                        self.assertEqual(run_cases.upload_all(disc, disc/WORKER, case, root, previous), expected)
                        run.assert_called_once_with(script, run_name='__main__')
                        self.assertEqual(sys.argv, [script, str(disc/WORKER), '--case', case, '--temp-root', name,
                                                    '--output', str(output), '--timeout-seconds', '900']
                                         + (['--previous'] if previous else []))
                    output.unlink()
            (root/'profile').mkdir()
            with patch.object(run_cases.runpy, 'run_path'), self.assertRaisesRegex(ValueError, 'left a profile'):
                run_cases.upload_all(disc, disc/WORKER, 'eligible', root, False)

    def test_host_collects_all_three_cases_under_one_job(self):
        for previous in (False, True):
            with tempfile.TemporaryDirectory() as name:
                root = Path(name)
                cases = ['filtered', 'eligible', 'history']
                reports = [report(case, previous) for case in cases]
                job = dict(revision=reports[0]['sourceRevision'], previous=previous, files={WORKER:'c'*64})
                lines = ['IFW-CORE START job', *['IFW-CORE RESULT '+json.dumps(r) for r in reports], 'IFW-CORE EXIT job 0']
                (root/'serial.log').write_text('\n'.join(lines)+'\n')
                trial.submit(root, root/'out', 'job', 'd'*64, job, cases)
                for case, expected in zip(cases, reports):
                    self.assertEqual(json.loads((root/'out'/(case+'.json')).read_bytes()), expected)

    def test_incomplete_or_different_observations_are_rejected(self):
        job = dict(revision='b'*40, previous=False, files={WORKER:'c'*64})
        for case in ('filtered', 'eligible', 'history'):
            for change in (dict(workerSha256='e'*64), dict(previous=True), dict(tempRemoved=False),
                           dict(timeoutSeconds=300), dict(initialEntries=100_000), dict(phases=[])):
                with self.subTest(case=case, change=change), self.assertRaises(ValueError):
                    trial.verify_upload_all(job, dict(report(case), **change))
        for case, index, change in [('filtered', 2, dict(accountClock=[3])), ('eligible', 0, dict(maxReportedPending=1)),
                                    ('history', 2, dict(retainedRowsSha256='f'*64)), ('history', 3, dict(newPhotoRows=[]))]:
            result = report(case)
            result['phases'][index].update(change)
            with self.subTest(case=case, change=change), self.assertRaises(ValueError):
                trial.verify_upload_all(job, result)


if __name__ == '__main__':
    unittest.main()
