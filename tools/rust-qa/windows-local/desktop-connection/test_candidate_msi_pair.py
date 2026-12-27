"""Offline checks for the original x64 installer pair. Never invoke Windows Installer."""
from contextlib import ExitStack, redirect_stderr
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import candidate_msi_pair as pair
import candidate_pair as portable
import install
import prototype_msi_disc as disc


class CandidateInputs(unittest.TestCase):
    def test_require_the_installed_version_and_powershell_check_after_each_change(self):
        for revision, script in disc.INSTALLATION_CHECKS.items():
            with self.subTest(revision=revision):
                self.check_installed(revision, script)

    def check_installed(self, revision, script):
        build = dict(revision=revision, productCode='current', version='synthetic')
        digest = disc.sha(disc.HERE/script)
        media = {disc.INSTALLED_CHECK: digest}
        result = dict(scriptSha256=digest, productCode='current', versionString='synthetic',
                      message='All twelve installed files match the verified build receipt.')
        if revision == disc.NAMED_REVISION or revision in disc.RUST_DATABASES:
            with self.assertRaises(AssertionError):
                disc.verify_installed_check(dict(stage='upgrade', installedCheck=result), build, media)
            result['msiExportMatched'] = True
        for stage in ('upgrade', 'repair-update'):
            disc.verify_installed_check(dict(stage=stage, installedCheck=result), build, media)
            for other in set(disc.INSTALLATION_CHECKS.values()) - {script}:
                different = disc.sha(disc.HERE/other)
                with self.assertRaises(AssertionError):
                    disc.verify_installed_check(dict(stage=stage, installedCheck=dict(result, scriptSha256=different)),
                                                build, {disc.INSTALLED_CHECK: different})
            for key in result:
                row = dict(stage=stage, installedCheck={**result, key: 'other'})
                with self.subTest(stage=stage, key=key), self.assertRaises(AssertionError):
                    disc.verify_installed_check(row, build, media)
            with self.assertRaises(KeyError):
                disc.verify_installed_check(dict(stage=stage), build, media)
            disc.verify_installed_check(dict(stage=stage), dict(build, revision='earlier'), {})
        disc.verify_installed_check(dict(stage='blocked'), build, media)

    def test_current_installed_check_is_for_the_portable_candidate_only(self):
        self.assertEqual(disc.INSTALLATION_CHECKS[portable.REVISION], disc.INSTALLED_CHECK)
        self.assertNotEqual(disc.INSTALLATION_CHECKS[portable.STOP_CONTROL], disc.INSTALLED_CHECK)
        self.assertEqual(pair.UPDATE_2526['old.msi'], pair.UPDATE_2518['new.msi'])
        self.assertEqual(pair.UPDATE_2526['old-build.json'], pair.UPDATE_2518['new-build.json'])
        self.assertEqual(pair.UPDATE_2518['old.msi'], pair.UPDATE_2511['new.msi'])
        self.assertEqual(pair.UPDATE_2518['old-build.json'], pair.UPDATE_2511['new-build.json'])
        self.assertEqual(pair.UPDATE_2511['old.msi'], pair.UPDATE_2508['new.msi'])
        self.assertEqual(pair.UPDATE_2511['old-build.json'], pair.UPDATE_2508['new-build.json'])
        self.assertEqual(pair.UPDATE_2508['old.msi'], pair.UPDATE_2505['new.msi'])
        self.assertEqual(pair.UPDATE_2508['old-build.json'], pair.UPDATE_2505['new-build.json'])
        self.assertEqual(pair.UPDATE_2505['old.msi'], pair.UPDATE_2495['new.msi'])
        self.assertEqual(pair.UPDATE_2505['old-build.json'], pair.UPDATE_2495['new-build.json'])
        self.assertEqual(pair.UPDATE_2495['old.msi'], pair.UPDATE_2436['new.msi'])
        self.assertEqual(pair.UPDATE_2495['old-build.json'], pair.UPDATE_2436['new-build.json'])
        self.assertEqual(pair.UPDATE_2436['old.msi'], pair.UPDATE_2420['new.msi'])
        self.assertEqual(pair.UPDATE_2436['old-build.json'], pair.UPDATE_2420['new-build.json'])

    def test_source_binder_is_bound_to_the_reviewed_revisions(self):
        old = dict(revision='07e3a7efc245916cccf2236985b6cb91d56fd93c', sdkSha256=disc.EXPECTED['wix.nupkg'])
        new = dict(revision=disc.SOURCE_REVISION, sdkSha256=disc.SOURCE_SDK,
                   sourceBinder=disc.SOURCE_BINDER, processGuard={'revision': disc.SOURCE_REVISION})
        disc.verify_sdk(old)
        disc.verify_sdk(new)
        current = dict(new, revision=disc.MINGW_REVISION, processGuard={'revision': disc.MINGW_REVISION},
                       applicationTarget='x86_64-pc-windows-gnullvm')
        disc.verify_sdk(current)
        self.assertEqual(disc.INSTALLATION_CHECKS[disc.MINGW_REVISION], 'prototype_msi_installed_2505.ps1')
        current.update(revision=disc.CREDITS_REVISION, processGuard={'revision': disc.CREDITS_REVISION})
        disc.verify_sdk(current)
        self.assertEqual(disc.INSTALLATION_CHECKS[disc.CREDITS_REVISION], 'prototype_msi_installed_2508.ps1')
        current.update(revision=disc.DIVISION_REVISION, processGuard={'revision': disc.DIVISION_REVISION})
        disc.verify_sdk(current)
        self.assertEqual(disc.INSTALLATION_CHECKS[disc.DIVISION_REVISION], 'prototype_msi_installed_2511.ps1')
        successor = dict(current, revision=disc.TEXT_REVISION, processGuard={'revision': disc.TEXT_REVISION},
                         sdkSha256=disc.TEXT_SDK, sourceBinder=disc.TEXT_BINDER, templateSha256=disc.TEXT_TEMPLATE)
        disc.verify_sdk(successor)
        self.assertEqual(disc.INSTALLATION_CHECKS[disc.TEXT_REVISION], 'prototype_msi_installed_2518.ps1')
        guard = dict(revision=disc.NAMED_REVISION, sha256=disc.NAMED_GUARD, repeatedSha256=disc.NAMED_GUARD,
                     importBuilderSha256=disc.IMPORT_BUILDER, generatedImportSha256=disc.NAMED_IMPORTS,
                     imports={'msi.dll': ['MsiSetPropertyW']})
        named = dict(successor, revision=disc.NAMED_REVISION, processGuard=guard)
        disc.verify_sdk(named)
        for change in (dict(sha256='other'), dict(repeatedSha256='other'), dict(importBuilderSha256='other'),
                       dict(generatedImportSha256={}), dict(sdkImportLibrarySha256={}),
                       dict(imports={'msi.dll': ['#145']}), dict(imports=None)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'named x64 guard'):
                disc.verify_sdk(dict(named, processGuard={**guard, **change}))
        with self.assertRaisesRegex(ValueError, 'project summary comment'):
            disc.verify_sdk(dict(successor, templateSha256='0' * 64))
        for build, other in ((current, successor), (successor, current)):
            for field in ('sdkSha256', 'sourceBinder', 'processGuard'):
                with self.subTest(field=field, revision=build['revision']), self.assertRaises(ValueError):
                    disc.verify_sdk({**build, field: other[field]})
        for key in disc.TEXT_BINDER:
            with self.subTest(key=key), self.assertRaises(ValueError):
                disc.verify_sdk(dict(successor, sourceBinder={**disc.TEXT_BINDER, key: 'other'}))
        for target in ('aarch64-pc-windows-gnullvm', 'x86_64-pc-windows-msvc', None):
            for build in (current, successor, named):
                with self.subTest(target=target, revision=build['revision']), self.assertRaisesRegex(ValueError, 'LLVM-MinGW'):
                    disc.verify_sdk(dict(build, applicationTarget=target))
        with self.assertRaisesRegex(ValueError, 'historical MSI'):
            disc.verify_sdk(dict(new, applicationTarget=current['applicationTarget']))
        with self.assertRaises(ValueError):
            disc.verify_sdk(dict(old, revision=disc.MINGW_REVISION))
        self.assertEqual(disc.INSTALLATION_CHECKS[old['revision']], 'prototype_msi_installed_2436.ps1')
        for change in (dict(revision=old['revision']), dict(sdkSha256=old['sdkSha256']), dict(sourceBinder=None),
                       dict(processGuard=None), dict(utilSha256=disc.EXPECTED['util.nupkg']),
                       *(dict(sourceBinder={**new['sourceBinder'], key: 'other'}) for key in new['sourceBinder'])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                disc.verify_sdk({**new, **change})
        for change in (dict(sdkSha256=new['sdkSha256']), dict(sourceBinder=new['sourceBinder'])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                disc.verify_sdk({**old, **change})

    def test_checklist_uses_the_shared_event_resource(self):
        script = (disc.HERE/disc.INSTALLED_CHECK).read_text()
        checklist = (install.REPO/'docs/rust/candidate-checks.md').read_text().split(
            '### Verify the Windows installation\n')[1].split('```powershell\n')[1].split('```')[0]
        self.assertIn("Join-Path $env:CommonProgramFiles 'Immich Folder Watch'", script)
        for pin in (disc.TEXT_SDK, disc.TEXT_TEMPLATE, *disc.TEXT_BINDER.values(), '0.2.2526',
                    '{A47BC22C-DF79-5202-9C06-FBFCF36AE8DD}', disc.NAMED_GUARD, disc.IMPORT_BUILDER,
                    *disc.NAMED_IMPORTS.values(), 'MsiSetPropertyW'):
            self.assertIn(pin, script)
        for revision, name in disc.INSTALLATION_CHECKS.items():
            self.assertIn(revision, (disc.HERE/name).read_text())
        self.assertEqual(script.split('\n', 1)[1], checklist)

    def test_a_rejected_desktop_report_survives_for_diagnosis_and_normal_shutdown(self):
        trial = dict(trial='prototype-msi', candidateImages={}, msiBuildInputs={})
        stats = dict(desktop={})
        payload = b'{"missing": "images"}'
        with patch.object(install, 'validate_result', side_effect=AssertionError('wrong image')):
            install.save_result(self.root, trial, stats, base64.b64encode(payload))
        self.assertEqual((self.root/'native-com1-result.json').read_bytes(), payload)
        self.assertFalse(stats['uiResultAccepted'])
        with self.assertRaisesRegex(RuntimeError, 'wrong image'):
            install.require_combined_checks(trial, stats)

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.seed = self.root/'seed'
        self.seed.mkdir()
        for generation in ('old', 'new'):
            package = self.root/(generation+'.msi')
            package.write_bytes(generation.encode())
            build = dict(revision=generation, archiveSha256=generation+'-zip', target='x86_64-pc-windows-msvc',
                         sha256=disc.sha(package), repeatedSha256=disc.sha(package))
            (self.root/(generation+'-build.json')).write_text(json.dumps(build))
        self.files = [self.root/name for name in ('old.msi', 'old-build.json', 'new.msi', 'new-build.json')]
        self.hashes = {path.name: disc.sha(path) for path in self.files}
        self.inputs = dict(revision='new', packageSha256='new-zip', msiBuildInputs=dict(self.hashes))

    def test_require_the_storage_mode_checked_after_shutdown(self):
        argv = ['install.py', 'iso', 'python', 'zip', 'receipt', 'output', '--trial', 'prototype-msi',
                '--prototype-candidate-inputs', 'old', 'old-build', 'new', 'new-build', 'redist']
        for options in ([], ['--storage', 'ram-zstd']):
            error = io.StringIO()
            with patch('sys.argv', argv+options), redirect_stderr(error), self.assertRaises(SystemExit):
                install.main()
            self.assertIn('requires --storage encrypted-local', error.getvalue())

    def test_self_consistent_substitutes_are_rejected_before_staging_disk(self):
        with patch.object(disc, 'create_evidence_disk') as create, self.assertRaisesRegex(ValueError, 'old.msi'):
            disc.stage_candidate(self.root, self.seed, self.inputs, *self.files)
        create.assert_not_called()

    def test_corrected_rust_pair_requires_the_exact_preceding_installer_and_receipt(self):
        for suffix in ('.msi', '-build.json'):
            self.assertEqual(pair.RUST_2862['old'+suffix], pair.RUST_2858['new'+suffix])
        with patch.dict(pair.RUST_2862, self.hashes):
            self.assertEqual(pair.verify_pair(self.root)['new']['revision'], 'new')
            for name in ('new.msi', 'new-build.json'):
                with self.subTest(name=name), patch.dict(pair.RUST_2862, {name: pair.RUST_2858[name]}):
                    with self.assertRaisesRegex(ValueError, name):
                        pair.verify_pair(self.root)

    def test_rust_2858_cannot_be_mixed_with_the_standalone_or_wix_predecessor(self):
        with patch.dict(pair.RUST_2858, self.hashes):
            self.assertEqual(pair.verify_pair(self.root)['new']['revision'], 'new')
            self.files[0].write_bytes(b'other')
            digest = disc.sha(self.files[0])
            wix = dict(revision='other', target='x86_64-pc-windows-msvc', sha256=digest, repeatedSha256=digest)
            self.files[1].write_text(json.dumps(wix))
            alternate = {'old.msi': digest, 'old-build.json': disc.sha(self.files[1])}
            with patch.dict(pair.UPDATE_2526, alternate), self.assertRaisesRegex(ValueError, 'new.msi'):
                pair.verify_pair(self.root)
            standalone = dict(revision='170eb55a178f121aa570d42730b572cfc4bf9093', version='0.1.4',
                              sha256=alternate['old.msi'], repeatedSha256=alternate['old.msi'])
            self.files[1].write_text(json.dumps(standalone))
            alternate['old-build.json'] = disc.sha(self.files[1])
            with patch.dict(pair.STANDALONE, alternate), self.assertRaisesRegex(ValueError, 'new.msi'):
                pair.verify_pair(self.root)

    def test_mixed_generations_and_missing_media(self):
        with patch.dict(pair.PINS, self.hashes):
            self.assertEqual(list(pair.verify_pair(self.root)), ['old', 'new'])
            for source, target in zip(self.files[:2], self.files[2:]):
                original = target.read_bytes()
                target.write_bytes(source.read_bytes())
                with self.subTest(target=target), self.assertRaises(ValueError):
                    pair.verify_pair(self.root)
                target.write_bytes(original)
            self.files[-1].unlink()
            with self.assertRaises(FileNotFoundError):
                pair.verify_pair(self.root)

    def test_wrong_payload_or_revision(self):
        with patch.dict(pair.PINS, self.hashes):
            candidate = pair.verify_pair(self.root)['new']
        pair.verify_payload(candidate, self.inputs)
        for field in ('packageSha256', 'revision'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                pair.verify_payload(candidate, {**self.inputs, field: 'other'})

    def test_standalone_is_a_distinct_pinned_predecessor_only(self):
        receipt = self.files[1]
        original = receipt.read_bytes()
        build = json.loads(original)
        del build['target']
        build.update(version='0.1.4', revision='170eb55a178f121aa570d42730b572cfc4bf9093')
        receipt.write_text(json.dumps(build))
        standalone = {'old.msi': self.hashes['old.msi'], 'old-build.json': disc.sha(receipt)}
        with patch.dict(pair.STANDALONE, standalone), patch.dict(pair.PINS, self.hashes):
            self.assertEqual(pair.verify_pair(self.root)['old'], build)
            self.files[2].write_bytes(self.files[0].read_bytes())
            with self.assertRaisesRegex(ValueError, 'new.msi'):
                pair.verify_pair(self.root)
            receipt.write_bytes(original)
            with self.assertRaisesRegex(ValueError, 'old-build.json'):
                pair.verify_pair(self.root)

    def test_prebuilt_pair_requires_the_x64_target(self):
        build = json.loads(self.files[1].read_bytes())
        del build['target']
        self.files[1].write_text(json.dumps(build))
        with patch.dict(pair.PINS, {**self.hashes, 'old-build.json': disc.sha(self.files[1])}):
            with self.assertRaisesRegex(ValueError, 'x64 MSI target'):
                pair.verify_pair(self.root)

    def test_replacement_requires_its_predecessor_and_successor_receipts(self):
        with patch.dict(pair.REPLACEMENT, self.hashes):
            self.assertEqual(pair.verify_pair(self.root, inputs=self.inputs)['new']['revision'], 'new')
            for name in ('old-build.json', 'new.msi', 'new-build.json'):
                with self.subTest(name=name), patch.dict(pair.REPLACEMENT, {name: 'other'}):
                    with self.assertRaisesRegex(ValueError, name):
                        pair.verify_pair(self.root)

    def test_only_the_pinned_upgrade_paths_allow_matching_receipts(self):
        # A previous successor is itself a legitimate predecessor. Pairing
        # arbitrary known hashes would also permit a downgrade or skipped build.
        def image(name):
            payload = name.encode()
            sha = hashlib.sha256(payload).hexdigest()
            facts = dict(revision=name, archiveSha256=name+'-zip', sha256=sha, repeatedSha256=sha)
            if name == 'standalone':
                facts.update(version='0.1.4', revision='170eb55a178f121aa570d42730b572cfc4bf9093')
            else:
                facts.update(target='x86_64-pc-windows-msvc')
            if name in ('e2845a6c', '9d5307ff', 'ac066754', '239ac522', '55eead68'):
                facts.update(applicationTarget='x86_64-pc-windows-gnullvm')
            return payload, json.dumps(facts).encode()

        def pins(generation, name):
            payload, receipt = image(name)
            return {generation+'.msi': hashlib.sha256(payload).hexdigest(),
                    generation+'-build.json': hashlib.sha256(receipt).hexdigest()}

        transitions = [('cf96c667', '182d21a4'), ('182d21a4', 'a531bdfd'),
                       ('08551812', '0bbaf0d7'), ('0bbaf0d7', '77569b9f'),
                       ('77569b9f', 'dab7a4d5'), ('dab7a4d5', '63f54660'), ('63f54660', '9c2f5565'), ('9c2f5565', 'b97c7ae0'), ('b97c7ae0', '6fb3f711'), ('6fb3f711', '5f8f3644'), ('5f8f3644', 'df8cb56f'), ('df8cb56f', 'db0ade09'), ('db0ade09', '25221fec'), ('25221fec', 'c4612411'),
                       ('c4612411', '473eca1e'), ('473eca1e', '659dcc94'),
                       ('659dcc94', '6d89e7d4'), ('6d89e7d4', 'fea47882'), ('fea47882', '982ec3a9'), ('982ec3a9', 'e1b3b728'), ('e1b3b728', 'e9d077f7'), ('e9d077f7', '47f0cd28'), ('47f0cd28', '78c47669'), ('78c47669', '600e58ab'), ('600e58ab', '1782c07f'), ('1782c07f', 'b38fec32'), ('b38fec32', '9153d990'), ('9153d990', '49418a6f'), ('49418a6f', 'a83ecf87'), ('a83ecf87', '49860d2b'), ('49860d2b', '635d0c64'), ('635d0c64', 'd1ef8a39'), ('d1ef8a39', '0b717dbc'), ('0b717dbc', '0c18cca7'), ('0c18cca7', '01d41985'), ('01d41985', 'edbe2024'), ('edbe2024', 'f20c4f99'), ('f20c4f99', '11ed12c4'), ('11ed12c4', '7fb475ba'), ('7fb475ba', '567c8472'), ('567c8472', '00ef48f4'), ('00ef48f4', 'bb98cf11'),
                       ('bb98cf11', '37a79e77'), ('37a79e77', '2d37d918'), ('2d37d918', '58d54666'), ('58d54666', 'f6ca516c'), ('f6ca516c', '83b43f00'), ('83b43f00', 'ebfbe9f5'), ('ebfbe9f5', '9bd98eb0'), ('9bd98eb0', '3c272064'), ('3c272064', 'eb9e9adb'), ('eb9e9adb', '89770be3'), ('89770be3', '586c6c36'), ('586c6c36', 'bc7b7918'),
                       ('bc7b7918', 'd0e8d92e'), ('d0e8d92e', 'bcb582c1'), ('bcb582c1', '6db1b8ec'), ('6db1b8ec', '56a25007'),
                       ('56a25007', '07e3a7ef'), ('07e3a7ef', '0caf8165'), ('0caf8165', 'af03720d'), ('af03720d', 'c77a5a00'),
                       ('c77a5a00', '35097ab0'), ('35097ab0', '6860e960'), ('6860e960', 'e2845a6c')]
        permitted = set(transitions) | {('standalone', new) for _, new in transitions}
        rust = [('9d5307ff', 'ac066754'), ('ac066754', '239ac522'), ('239ac522', '55eead68')]
        permitted.update(rust)
        permitted.update({('standalone', '239ac522'), ('e2845a6c', '239ac522'), ('standalone', '55eead68')})
        with ExitStack() as stack:
            stack.enter_context(patch.dict(pair.STANDALONE, pins('old', 'standalone')))
            for binding, (old, new) in zip(pair.UPGRADES, transitions, strict=True):
                stack.enter_context(patch.dict(binding, pins('old', old) | pins('new', new)))
            for binding, (old, new) in zip((pair.RUST_2858, pair.RUST_2862, pair.RUST_2930), rust, strict=True):
                stack.enter_context(patch.dict(binding, pins('old', old) | pins('new', new)))
            versions = {name for choice in permitted for name in choice}
            for old in versions:
                for new in versions:
                    with self.subTest(old=old, new=new):
                        for path, data in zip(self.files, (*image(old), *image(new)), strict=True):
                            path.write_bytes(data)
                        inputs = dict(revision=new, packageSha256=new+'-zip',
                                      msiBuildInputs=pins('old', old) | pins('new', new))
                        if (old, new) in permitted:
                            builds = pair.verify_pair(self.root, inputs=inputs)
                            self.assertEqual(builds['new']['revision'], new)
                            if new in ('239ac522', '55eead68'):
                                self.check_corrected_pair(builds, system_ucrt=old != 'standalone')
                        else:
                            with self.assertRaisesRegex(ValueError, r'(old|new)\.msi'):
                                pair.verify_pair(self.root, inputs=inputs)

    def check_corrected_pair(self, builds, *, system_ucrt):
        disc.verify_runtime_selection(builds, system_ucrt)
        with self.assertRaisesRegex(ValueError, 'Use --prototype-'):
            disc.verify_runtime_selection(builds, not system_ucrt)
        for receipt, other in ((self.files[1], self.files[3]), (self.files[3], self.files[1])):
            original = receipt.read_bytes()
            receipt.write_bytes(other.read_bytes())
            with self.assertRaisesRegex(ValueError, receipt.name):
                pair.verify_pair(self.root)
            receipt.write_bytes(original)

    def test_repeated_build_required_both_generations(self):
        for generation in ('old', 'new'):
            receipt = self.root/(generation+'-build.json')
            original = receipt.read_bytes()
            receipt.write_text(json.dumps({**json.loads(original), 'repeatedSha256': 'another'}))
            pins = {**self.hashes, receipt.name: disc.sha(receipt)}
            with self.subTest(generation=generation), patch.dict(pair.PINS, pins):
                with self.assertRaisesRegex(ValueError, 'repeated Windows x64 MSI'):
                    pair.verify_pair(self.root)
            receipt.write_bytes(original)

    def test_returned_bytes_and_staging_record_are_independently_bound(self):
        for generation in ('old', 'new'):
            destination = self.root/generation
            destination.mkdir()
            (self.root/(generation+'.msi')).rename(destination/'prototype.msi')
            (self.root/(generation+'-build.json')).rename(destination/'build.json')
        with patch.dict(pair.PINS, self.hashes):
            def verify():
                return pair.verify_pair(self.root, exported=True, inputs=self.inputs)
            self.assertEqual(verify()['new']['revision'], 'new')
            with patch.dict(self.inputs['msiBuildInputs'], {'new.msi': 'other'}), self.assertRaises(ValueError):
                verify()
            returned = self.root/'new'/'prototype.msi'
            returned.write_bytes(b'changed')
            self.inputs['msiBuildInputs']['new.msi'] = disc.sha(returned)
            with self.assertRaises(ValueError):
                verify()


if __name__ == '__main__':
    unittest.main()
