"""Check storage DVD admission and closed results without creating or booting a guest."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import storage_guest as trial


COMPILER = {'worker_snapshot.exe':'1'*64, 'worker_activity_backup.exe':'2'*64,
            'worker-tests/ImmichFolderWatch.Tests.Core.dll':'3'*64}


def history():
    data = {}
    def add(name, value):
        data[name] = value
        return hashlib.sha256(value).hexdigest()

    def family(name, suffixes, **fields):
        files = {'state.db'+suffix:add('databases/'+name+'/state.db'+suffix, (name+suffix).encode()) for suffix in suffixes}
        return dict(SourceBefore=files, SourceAfter=files.copy(), **fields)

    wal = [family(case, suffixes, Case=case, MainVersion=1, CommittedVersion=99, RejectedVersion=99)
           for case, suffixes in [('newer-with-index', ('','-shm','-wal')), ('newer-without-index', ('','-wal'))]]
    wal.append(dict(Case='supported-without-index', OpenedValue=1, WriteRolledBack=True))
    rust = dict(Os='windows', Arch='x86_64', QuiescentWalPreflight=wal,
                FinalizedRollbackJournal=family('newer-with-finalized-journal', ('','-journal'), RejectedVersion=99),
                ReadOnlyExisting=family('supported-read-only', ('',), Observed=True))
    csharp = dict(OperatingSystem='windows', Architecture='X64', OSArchitecture='X64', Runtime='10.0.12',
                  Assertions=40, QuiescentWalPreflight=[dict(Case=row['Case'], Version=v, Value=v) for row,v in zip(wal,(99,99,1))])
    add('databases/result.json', json.dumps(rust).encode())
    add('databases/csharp-readback.json', json.dumps(csharp).encode())
    activity = dict(productExecutable='1'*64, rustExecutable='2'*64, testAssembly='3'*64, vstestSha256=trial.VSTEST)
    for kind in ('', 'upload', 'deletion', 'repair'):
        path = 'product/ifw-backup-0000000000000001/snapshot.db'
        directory = 'worker-restarts/worker-'+(kind+'-' if kind else '')+'activity/'
        digest = add(directory+path, (kind+'-snapshot').encode())
        receipt = dict(sameFileAtHandoff=True, path=path, productExecutableSha256='1'*64,
                       validatorExecutableSha256='2'*64, snapshotSha256=digest)
        activity[kind+'Readback' if kind else 'readback'] = dict(target=trial.TARGET, productBackup=receipt,
                                                                restoredSha256=digest)
    report = dict(revision=trial.REVISION, compilerRun=str(trial.RUN), archiveSha256=trial.ARCHIVE,
                  target=trial.TARGET, host='IFW-QA25', dotnetSha256=trial.DOTNET,
                  workerActivity=activity, rust=rust, csharp=csharp,
                  files={k:hashlib.sha256(v).hexdigest() for k,v in data.items()})
    return report, data


class StorageGuestTest(unittest.TestCase):
    def result(self, edit):
        report, data = history()
        edit(report, data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'storage.zip'
            with zipfile.ZipFile(path, 'x') as out:
                out.writestr('storage/guest.json', json.dumps(report))
                for name, value in data.items():
                    out.writestr('storage/'+name, value)
            return trial.verify_result(path, COMPILER)

    def test_closed_results(self):
        result = self.result(lambda *_: None)
        self.assertEqual((result['workerRestarts'], result['csharpAssertions']), (4,40))

    def test_wrong_revision_and_partial_or_modified_output(self):
        for edit in (lambda r, d: r.update(revision=trial.BASELINE),
                     lambda r, d: r.update(host='IFW-CORE-QA'),
                     lambda r, d: d.pop('databases/newer-with-index/state.db-shm'),
                     lambda r, d: d.update({'databases/newer-with-index/state.db-wal':b'new bytes'}),
                     lambda r, d: r['csharp'].update(Assertions=39),
                     lambda r, d: d.update({'extra.log':b'extra'})):
            with self.assertRaises(ValueError):
                self.result(edit)

    def test_history_checks_wal_identity_and_all_restarts(self):
        for edit in (lambda r: r['rust']['QuiescentWalPreflight'][0]['SourceAfter'].pop('state.db-shm'),
                     lambda r: r['rust']['QuiescentWalPreflight'][1].update(RejectedVersion=1),
                     lambda r: r['rust']['QuiescentWalPreflight'][2].update(WriteRolledBack=False),
                     lambda r: r['rust']['FinalizedRollbackJournal']['SourceBefore'].pop('state.db-journal'),
                     lambda r: r['workerActivity']['deletionReadback']['productBackup'].update(sameFileAtHandoff=False),
                     lambda r: r['workerActivity']['uploadReadback'].update(restoredSha256='0'*64),
                     lambda r: r['workerActivity']['repairReadback']['productBackup'].update(snapshotSha256='3'*64),
                     lambda r: r['workerActivity']['readback']['productBackup'].update(productExecutableSha256='5'*64)):
            report, _ = history()
            edit(report)
            with self.assertRaises(ValueError):
                trial.verify_history(report, COMPILER)

    def test_seed_uses_existing_provisioning_and_only_the_private_hostname(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            python = directory/'runtime.zip'
            python.write_bytes(b'placeholder')
            def fake_disk(work, seed):
                (seed/'BOUND.ID').write_text('test-disk')
            def fake_dvd(path, label, seed):
                self.assertEqual(label, 'IFWGUISEED')
                self.assertIn(b'<ComputerName>IFW-QA25</ComputerName>', (seed/'Autounattend.xml').read_bytes())
                session = (seed/'session.ps1').read_text()
                self.assertIn('test-disk', session)
                self.assertIn(trial.MANIFEST, session)
                self.assertIn(trial.vm.SHA(trial.RUNNER), session)
                self.assertEqual((seed/'provision.ps1').read_bytes(), (trial.HERE/'desktop-connection/provision.ps1').read_bytes())
            with patch.dict(trial.vm.FAT, create_evidence_disk=fake_disk), patch.dict(trial.vm.DESKTOP, make_dvd=fake_dvd):
                self.assertEqual(trial.seed(directory, python, trial.MANIFEST), 'test-disk')
            self.assertFalse((directory/'seed').exists())

    def actions_record(self):
        return dict(id=trial.ARTIFACT, expired=False, name='rust-storage-windows-x64-'+trial.REVISION,
                    digest='sha256:'+trial.ARCHIVE, workflow_run=dict(
                        id=trial.RUN, head_sha=trial.REVISION, head_branch='rewrite/rust', repository_id=1152889808))

    def test_wrong_actions_record_prevents_download_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for key, value in [('id', 16677538825), ('expired', True), ('name', 'another-archive'),
                               ('digest', 'sha256:'+'0'*64), ('workflow_run.id', 49117965736),
                               ('workflow_run.head_sha', trial.BASELINE), ('workflow_run.head_branch', 'main'),
                               ('workflow_run.repository_id', 0)]:
                record = self.actions_record()
                section, _, field = key.rpartition('.')
                (record[section] if section else record)[field] = value
                (path/'storage.json').write_text(json.dumps(record))
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Actions artifact'):
                    trial.archive_input(path)

    def test_compiler_receipt_must_match_the_authenticated_archive(self):
        expected = dict(revision=trial.REVISION, compilerRun=str(trial.RUN), target=trial.TARGET)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            archive = path/(self.actions_record()['name']+'.zip')
            for change in ({}, dict(revision=trial.BASELINE), dict(compilerRun='49117965736'),
                           dict(target='aarch64-pc-windows-msvc')):
                with zipfile.ZipFile(archive, 'w') as out:
                    out.writestr('storage-build.json', json.dumps(dict(expected, **change)))
                with self.subTest(change=change), patch.object(trial, 'ARCHIVE', trial.vm.SHA(archive)):
                    (path/'storage.json').write_text(json.dumps(self.actions_record()))
                    if change:
                        with self.assertRaisesRegex(ValueError, 'native compiler receipt'):
                            trial.archive_input(path)
                    else:
                        self.assertEqual(trial.archive_input(path), (archive, expected))


if __name__ == '__main__':
    unittest.main()
