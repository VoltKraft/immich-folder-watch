"""Portable controls for the additional archive. Use only synthetic files and process results."""
import json
import ssl
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import workspace_guest as w


class GuestTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.zip = self.base / 'workspace.zip'
        self.stage = self.base / 'stage'
        self.stage.mkdir()
        self.programs = [dict(name=f'test{i}.exe', target='native_http' if i == 0 else str(i),
                              profile='debug', kind=['test'], current={'vc': 0, 'ucrt': 1},
                              sha256=w.sha(str(i).encode())) for i in range(43)]
        self.programs.append(dict(name=w.READER, profile='release', kind=['example'], target='snapshot_rows',
                                  current={'vc': 0, 'ucrt': 1}, sha256=w.sha(b'43')))
        shared = dict(revision=w.kit.REVISION, target=w.kit.TARGET, distributionApproved=False)
        self.report = dict(shared, programs=self.programs)
        self.source = dict(shared, format=w.kit.FORMAT, applyPeer={'program': 'test0.exe', 'sources': {}})
        self.enterContext(patch.multiple(w.kit, WORKSPACE='', SOURCE='', ARCHIVE=''))
        self.enterContext(patch.multiple(w, PEER=w.identity({}), SNAPSHOT=w.identity({})))

    def package(self, *, extra=False, changed=False):
        workspace = json.dumps(self.report).encode()
        self.source['workspaceSha256'] = w.kit.WORKSPACE = w.sha(workspace)
        source = json.dumps(self.source).encode()
        w.kit.SOURCE = w.sha(source)
        with ZipFile(self.zip, 'w') as archive:
            archive.writestr('workspace.json', workspace)
            archive.writestr('source.json', source)
            for i, program in enumerate(self.programs):
                archive.writestr(program['name'], str(i + int(changed)).encode())
            if extra:
                archive.writestr('other.dll', b'extra')
        w.kit.ARCHIVE = w.DIGEST(self.zip)

    def test_check_is_non_executing_and_does_not_extract_programs(self):
        self.package()
        with patch('subprocess.run') as command:
            rows, name, reader = w.prepare(self.zip, self.base, self.stage, extract=False)
            self.assertEqual((len(rows), name, reader), (43, 'test0.exe', w.sha(b'43')))
            self.assertFalse(list(self.stage.iterdir()))
            command.assert_not_called()

    def test_extraction_selects_release_reader(self):
        self.package()
        w.prepare(self.zip, self.base, self.stage, extract=True)
        self.assertEqual((self.stage / w.READER).read_bytes(), b'43')

    def test_different_program_or_companion_fails(self):
        for option, message in [('changed', 'Different executable'), ('extra', 'archive members')]:
            self.package(**{option: True})
            with self.assertRaisesRegex(ValueError, message):
                w.prepare(self.zip, self.base, self.stage, extract=False)

    def test_archive_and_receipt_pins_are_independent(self):
        for pin in ('WORKSPACE', 'SOURCE', 'ARCHIVE'):
            self.package()
            with patch.object(w.kit, pin, 'different'), self.assertRaises(ValueError):
                w.prepare(self.zip, self.base, self.stage, extract=False)

    def test_cross_build_cannot_claim_original_target_or_transfer(self):
        for field, value in [('target', 'x86_64-pc-windows-msvc'), ('distributionApproved', True)]:
            with patch.dict(self.source, {field: value}), self.assertRaisesRegex(ValueError, 'Different workspace'):
                w.programs(self.report, self.source)

    def test_reject_wrong_helper_and_windows_name_collision(self):
        for field, value in [('name', '../outside.exe'), ('name', 'TEST1.EXE'), ('target', 'other')]:
            with patch.dict(self.programs[0], {field: value}):
                self.package()
                with self.assertRaises(ValueError):
                    w.programs(self.report, self.source)
        with patch.dict(self.programs[-1], {'profile': 'debug'}), self.assertRaisesRegex(ValueError, 'reader'):
            w.programs(self.report, self.source)

    def test_modified_product_source_cannot_run(self):
        peer = {'build.py': w.sha(b'original')}
        (self.base / 'build.py').write_bytes(b'changed')
        with patch.object(w, 'PEER', w.identity(peer)), self.assertRaisesRegex(ValueError, 'product source'):
            w.stage_sources(self.base, peer, self.stage)

    def test_guest_runner_rejects_hosted_execution_before_opening_archive(self):
        with patch.dict('os.environ', GITHUB_ACTIONS='true'), self.assertRaisesRegex(ValueError, 'local Windows'):
            w.guest['run'](self.zip, '', self.stage)

    def test_legacy_gui_exercise_does_not_start_workspace_observers(self):
        exercise = w.guest['exercise']
        def fake(command, **kwargs):
            self.assertEqual(command, [self.base / 'gui.exe'])
            kwargs['stdout'].write(b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n')
            return SimpleNamespace(returncode=0)
        with (patch.dict(exercise.__globals__, require_guest=lambda: None), patch('platform.platform', return_value='VM'),
              patch('subprocess.run', side_effect=fake)):
            result = exercise(self.base, self.stage, {'gui.exe': {}}, suite='gui', revision='revision',
                              expected='archive', target=w.guest['TARGET'], project=self.base, peer_program=None,
                              disposable_windows_user=False)
        self.assertTrue(result['passed'])
        self.assertEqual(result['target'], 'x86_64-pc-windows-msvc')
        self.assertNotIn('applyHttp', result)

    def test_ntfs_observations_and_unfiltered_summary_are_required(self):
        name = 'handles.exe'
        rows = {name: {'target': 'handles'}}
        summary = b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n'
        proof = b'distinct_short_name=true\nshort_name_denial_verified=true\nshort_config_spelling_verified=true\n'
        for data, error in [(summary, 'NTFS'), (proof + summary.replace(b'0 filtered', b'1 filtered'), 'counts'),
                            (proof + summary, '')]:
            (self.base / (name + '.log')).write_bytes(data)
            record = dict(exit=0, logSha256=w.sha(data), counts=w.guest['test_counts'](data))
            result = dict(tests={name: record}, windowsDistinctShortName=w.guest['short_name_observations'](proof.decode()))
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    w.verify_harnesses(self.base, result, rows)
            else:
                w.verify_harnesses(self.base, result, rows)

    def tls_sources(self, folder):
        qa = self.base / 'tools/rust-qa'
        for file in ('config-validation/apply-connection/check.py', 'config-validation/apply-connection/windows-trust.ps1',
                     'realtime/verify.py'):
            (qa / file).parent.mkdir(parents=True, exist_ok=True)
            (qa / file).write_bytes(b'observer')
        cert = ssl.DER_cert_to_PEM_cert(b'fixture').encode()
        (folder / 'ca.crt').write_bytes(cert)
        return dict(observer=w.sha(b'observer'), loopbackFixture=w.sha(b'observer'), caPem=w.sha(cert))

    def test_untrusted_result_requires_cleanup_and_no_requests(self):
        folder = self.base / 'apply-http-untrusted'
        folder.mkdir()
        (folder / 'untrusted').mkdir()
        for path in [folder / 'untrusted/config.yaml', folder / 'ca.crt', folder / 'process.log', self.base / 'apply-http-untrusted.log']:
            path.write_bytes(b'fixture')
        sources = self.tls_sources(folder)
        trust = dict(scope='system-default', store='ROOT', absentBefore=True, absentAfter=True, caDerSha256=w.sha(b'fixture'))
        case = dict(clientHellos=3, tlsAlerts=['TLSV1_ALERT_UNKNOWN_CA'] * 3, acceptedTls=0, requests=[])
        for mutation in ('none', 'accepted', 'cleanup'):
            case['acceptedTls'] = int(mutation == 'accepted')
            trust['absentAfter'] = mutation != 'cleanup'
            (folder / 'peer.json').write_text(json.dumps({'untrusted': case}))
            report = dict(program='peer', peer=w.DIGEST(folder / 'peer.json'), testLog=w.sha(b'fixture'),
                          trust=trust, files={'untrusted': w.sha(b'fixture')}, **sources)
            (folder / 'result.json').write_text(json.dumps(report))
            child = dict(exit=0, reportSha256=w.DIGEST(folder / 'result.json'), logSha256=w.sha(b'fixture'))
            if mutation == 'none':
                w.verify_tls(self.base, {'applyHttpUntrusted': child}, 'peer', False, self.base)
            else:
                with self.assertRaises(ValueError):
                    w.verify_tls(self.base, {'applyHttpUntrusted': child}, 'peer', False, self.base)

    def test_trusted_result_requires_cleanup_and_both_permission_trials(self):
        folder = self.base / 'apply-http'
        folder.mkdir()
        expected = {'first': 2, 'second': 4, 'invalid': 0}
        trust = dict(scope='CurrentUser/Root', absentBefore=True, absentAfter=True, publicOnly=True, helper=w.sha(b'observer'),
                     caDerSha256=w.sha(b'fixture'))
        (folder / 'windows-trust.json').write_text(json.dumps(trust))
        result = dict(peer=w.sha(b'fixture'), testLog=w.sha(b'fixture'), **self.tls_sources(folder),
                      trust=trust, files={n: w.sha(b'fixture') for n in expected}, program='peer', requests=expected)
        for name in ['ca.der', 'process.log', 'peer.json', *(f'{n}/config.yaml' for n in expected)]:
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'fixture')
        for field, directory in [('permissionCheck', 'permissions'), ('optionalDelete', 'optional-delete')]:
            result[field] = {}
            for name in ['peer.json', 'process.log', 'second/config.yaml']:
                path = folder / directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
                result[field][name] = w.sha(b'fixture')
        (self.base / 'apply-http.log').write_bytes(b'log')
        (folder / 'result.json').write_text(json.dumps(result))
        child = dict(exit=0, reportSha256=w.DIGEST(folder / 'result.json'), logSha256=w.sha(b'log'))
        w.verify_tls(self.base, {'applyHttp': child}, 'peer', True, self.base)
        (folder / 'ca.der').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'trusted trial'):
            w.verify_tls(self.base, {'applyHttp': child}, 'peer', True, self.base)
        (folder / 'ca.der').write_bytes(b'fixture')
        (folder / 'optional-delete/second/config.yaml').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'permission evidence'):
            w.verify_tls(self.base, {'applyHttp': child}, 'peer', True, self.base)
        (folder / 'windows-trust.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'trusted trial'):
            w.verify_tls(self.base, {'applyHttp': child}, 'peer', True, self.base)

    def test_original_and_alternative_digests_are_not_interchangeable(self):
        self.package()
        # The original reader still demands the MSVC compiler stream and build.json.
        original = w.guest['run']
        with patch.dict(original.__globals__, require_guest=lambda: None), patch('subprocess.run') as child:
            with self.assertRaisesRegex(KeyError, 'build.json'):
                original(self.zip, w.kit.ARCHIVE, self.base / 'result')
            child.assert_not_called()

    def test_workspace_exercise_selects_reader_and_both_peer_modes(self):
        calls = []
        exercise = w.guest['exercise']

        def fake(command, **kwargs):
            calls.append(command)
            if '--reader' in command:
                self.assertEqual(command[command.index('--reader') + 1], self.base / w.READER)
                (self.stage / 'product-snapshot.json').write_bytes(b'snapshot')
            elif '--binary' in command:
                self.assertEqual(command[command.index('--binary') + 1], self.base / 'app.exe')
                self.assertEqual(command[command.index('--sha256') + 1], 'peer-hash')
                directory = command[command.index('--output') + 1]
                directory.mkdir()
                (directory / 'result.json').write_bytes(b'peer')
            else:
                self.assertEqual(kwargs['env']['IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME'], '1')
                if '--show-output' in command:
                    kwargs['stdout'].write(b'distinct_short_name=true\nshort_name_denial_verified=true\n'
                                           b'short_config_spelling_verified=true\n')
                kwargs['stdout'].write(b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n')
            return SimpleNamespace(returncode=0)

        rows = {'app.exe': {'target': 'native_http'}, 'handles.exe': {'target': 'handles', 'kind': ['test']}}
        with (patch.dict(exercise.__globals__, require_guest=lambda: None), patch('platform.platform', return_value='VM'),
              patch('subprocess.run', side_effect=fake)):
            result = exercise(self.base, self.stage, rows, suite='workspace', revision=w.kit.REVISION,
                              expected='test', target=w.kit.TARGET, project=self.base / 'product',
                              peer_program=('app.exe', 'peer-hash'), disposable_windows_user=True)
        self.assertTrue(result['passed'])
        self.assertEqual([command[-1] for command in calls[-2:]], ['--system-untrusted', '--disposable-windows-user'])
        self.assertEqual(result['target'], w.kit.TARGET)
        self.assertEqual(result['productSnapshot']['reportSha256'], w.sha(b'snapshot'))

    def test_guest_receipt_checks_snapshot_contract_and_both_tls_results(self):
        rows = {'app.exe': {'target': 'native_http', 'sha256': 'peer'}}
        log = b'test result: ok. 1 passed; 0 failed; 4 ignored; 0 measured; 0 filtered out;\n'
        (self.base / 'app.exe.log').write_bytes(log)
        (self.base / 'product-snapshot.log').write_bytes(b'log')
        snapshot = dict(readerSha256='reader', host=['Windows', 'AMD64'], signedWorkerRuns={},
                        corpus={family + '-' + mode: {} for family in ('linux', 'windows')
                                for mode in ('sensitive', 'insensitive')},
                        additionalCases=dict(historicalV1Layouts=dict.fromkeys('abcdefgh'),
                                             malformedOptionalTables=dict.fromkeys('ab'),
                                             historicalStoredKeysAndMissingAccountTable={'rows': 1},
                                             storedAlbumKeysAndLiteralRepairJson={'rows': 2},
                                             refusedWithoutChanges={'unsupportedVersion': {}, 'committedWalOnlyVersion': {}}))
        result = dict(revision=w.kit.REVISION, archiveSha256=w.kit.ARCHIVE, target=w.kit.TARGET, suite='workspace',
                      passed=True, observer=w.observer(), host='local-vm',
                      tests={'app.exe': dict(exit=0, logSha256=w.sha(log), counts=w.guest['test_counts'](log))})
        for key, value in [(None, None), ('host', ['Linux', 'x86_64']), ('signedWorkerRuns', {'fake': True}),
                           ('readerSha256', 'other')]:
            data = json.dumps(snapshot if not key else {**snapshot, key: value}).encode()
            (self.base / 'product-snapshot.json').write_bytes(data)
            result['productSnapshot'] = dict(exit=0, logSha256=w.sha(b'log'), reportSha256=w.sha(data))
            (self.base / 'result.json').write_text(json.dumps(result))
            args = (self.base, rows, 'app.exe', 'reader', self.stage)
            with patch.object(w, 'verify_tls') as tls:
                if key:
                    with self.assertRaisesRegex(ValueError, 'snapshot trial'):
                        w.verify(*args)
                    tls.assert_not_called()
                else:
                    self.assertEqual(w.verify(*args), 1)
                    self.assertEqual([call.args[3] for call in tls.call_args_list], [False, True])
