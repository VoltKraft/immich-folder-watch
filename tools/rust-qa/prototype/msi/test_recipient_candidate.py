"""Inert tests for current private installer receipt and shallow checkout validation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_candidate as reader


class RecipientCandidate(unittest.TestCase):
    def setUp(self):
        area = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.report = area / 'projects.json'
        self.payload = area / 'payload.zip'
        self.payload.write_bytes(b'payload')
        self.receipt = area / 'build.json'
        self.revision = 'a' * 40
        self.facts = dict(version='0.2.2707', architecture='x64', revision=self.revision, experimental=False,
                          sha256='b' * 64, repeatedSha256='b' * 64)
        self.row = dict(revision=self.revision, version=self.facts['version'], sourceId=10,
                        payloadSha256=reader.digest(self.payload), msiSha256=self.facts['sha256'])
        self.write()

    def write(self, **changes):
        self.receipt.write_bytes(json.dumps(self.facts | changes).encode())
        self.row['buildSha256'] = reader.digest(self.receipt)
        report = dict(revision=self.revision, tree='c'*40, sources={'windows-project-sources': dict(id=10, sha256={'project.pack': 'd'*64})},
                      installers=dict(x64=self.row))
        self.report.write_bytes(json.dumps(report).encode())
        self.expected = reader.digest(self.report)

    def verify(self):
        return reader.authenticate(self.report, self.expected, self.revision, self.receipt, self.payload)

    def test_build_number_from_full_history_and_fresh_identifiers_from_builder(self):
        tree, pack, row, facts = self.verify()
        self.assertEqual(pack, 'd'*64)
        self.assertEqual((tree, row, facts), ('c'*40, self.row, self.facts))
        family = uuid.UUID('12345678-abcd-4321-8888-001122334455')
        candidate = SimpleNamespace(FAMILIES={'x64': family}, TARGETS={'x64': 'x86_64-pc-windows-msvc'})
        data = reader.identity(candidate, row, 'x64', self.revision)
        self.assertEqual(data['version'], '0.2.2707')
        self.assertEqual(data['productCode'], '{' + str(uuid.uuid5(family, 'product ' + self.revision)).upper() + '}')
        for arch, rev in [('arm64', self.revision), ('x64', 'e'*40)]:
            with self.assertRaises(ValueError):
                reader.identity(candidate, row, arch, rev)

    def test_reject_wrong_input_before_git(self):
        for path in (self.report, self.receipt, self.payload):
            before = path.read_bytes()
            path.write_bytes(before + b' ')
            with self.subTest(path=path), patch.object(reader, 'checkout') as checkout, self.assertRaises(ValueError):
                reader.compare(self.revision, self.report, self.expected, self.payload, self.receipt)
            checkout.assert_not_called()
            path.write_bytes(before)

    def test_reject_wrong_source_even_with_matching_digests(self):
        for change in (dict(revision='c'*40), dict(sourceId=11)):
            with patch.dict(self.row, change), self.assertRaisesRegex(ValueError, 'project download'):
                self.write()
                self.verify()

    def test_reject_wrong_build_or_architecture(self):
        for change in (dict(version='0.2.1'), dict(architecture='arm64'), dict(experimental=True),
                       dict(sha256='c'*64), dict(repeatedSha256='c'*64), dict(revision='d'*40)):
            self.write(**change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'identity'):
                self.verify()
        for version in ('0.2.0', '0.2.65536', '0.2.0001', '1.0.1'):
            self.row['version'] = version
            self.write(version=version)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'identity'):
                self.verify()

    def test_local_mode_binds_original_pack_portable_and_compiler_records_without_outer_zip(self):
        self.payload.unlink()
        self.row.update(portableSha256='1'*64, sdkSha256='2'*64)
        self.write(archiveSha256='1'*64, files={'app': '3'*64}, sdkSha256='2'*64)
        data = json.loads(self.report.read_bytes())
        binary = dict(sourceId=10, files={'app': '3'*64}, supportFiles={'record': '4'*64})
        data['windowsBinaries'] = {'x64': binary}

        def verify():
            self.report.write_text(json.dumps(data))
            return reader.authenticate(self.report, reader.digest(self.report), self.revision,
                                       self.receipt, self.payload, local_inputs=True)

        self.assertEqual(verify()[2]['supportFiles'], binary['supportFiles'])
        with patch.dict(data, windowsBinaries={}), self.assertRaisesRegex(ValueError, 'Repeat the private import'):
            verify()
        for record, change in [(binary, dict(sourceId=9)), (binary, dict(files={})),
                               (data['installers']['x64'], dict(portableSha256='5'*64)),
                               (data['installers']['x64'], dict(sdkSha256='6'*64))]:
            with self.subTest(change=change), patch.dict(record, change), self.assertRaisesRegex(ValueError, 'references'):
                verify()

    def test_all_five_files_checked_before_recipe_and_only_local_inputs_staged(self):
        import offline_msi_private as driver
        folder = self.payload.parent / 'local'
        offline = driver.offline
        guard = dict(generatedImportSha256={'library': '1'*64})
        sources = {driver.GUARD: b'guard', driver.GUARD_RECORD: json.dumps(guard).encode(),
                   offline.MESSAGE: b'message', offline.COMPILER: b'record', offline.PORTABLE: b'zip'}
        for name, value in sources.items():
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(value)
        digests = {key: reader.digest(folder / key) for key in sources}
        row = dict(self.row, portableSha256=digests[offline.PORTABLE],
                   supportFiles={k: v for k, v in digests.items() if k != offline.PORTABLE})
        facts = dict(self.facts, processGuard=guard)
        expected = {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')}
        recipe = self.enterContext(patch.object(driver.inventory, 'windows_recipe', return_value=expected))
        verify = self.enterContext(patch.object(driver.process_guard, 'verify_guard'))

        def run():
            work = Path(self.enterContext(tempfile.TemporaryDirectory()))
            self.assertEqual(reader.inspect_local(driver, folder, work, row, facts), digests)
            return work

        for name in sources:
            (folder / name).write_bytes(b'changed')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different local'):
                run()
            (folder / name).write_bytes(sources[name])
        extra = folder / 'windows-package.json'
        extra.write_bytes(b'hosted')
        with self.assertRaisesRegex(ValueError, 'Unexpected local'):
            run()
        extra.unlink()
        verify.assert_not_called()
        recipe.assert_not_called()
        work = run()
        self.assertFalse((work / 'payload' / driver.GUARD).exists())
        self.assertEqual({p.relative_to(work / 'payload').as_posix() for p in (work / 'payload').rglob('*')
                          if p.is_file()}, {offline.PORTABLE, offline.MESSAGE, offline.COMPILER})
        verify.assert_called_once_with(work / driver.GUARD, 'x64', guard)
        recipe.assert_called_once_with(work / 'payload', 'x64', self.revision, guard, private=True)
        with patch.dict(recipe.return_value, packageCode='different'), self.assertRaisesRegex(ValueError, 'recipe'):
            run()
        with patch.dict(facts, processGuard={}), self.assertRaisesRegex(ValueError, 'process guard'):
            run()

    def test_require_the_native_evidence_before_rebuilding(self):
        for options in (dict(rebuild=[self.report]*3), dict(wix=[self.report]*3)):
            with self.assertRaisesRegex(ValueError, 'together'):
                reader.compare(self.revision, self.report, self.expected, self.payload, self.receipt, **options)

    def test_match_uses_authenticated_tree_and_pack_and_original_report(self):
        import wix_recipient_subset as observer
        tree, pack, _, _ = self.verify()
        paths = (self.payload, self.report, self.receipt)
        with patch.object(observer, 'verify', return_value='checked') as verify, patch.object(observer, 'match') as match:
            reader.native_match(paths, self.payload, self.revision, tree, pack)
            verify.assert_called_once_with(*paths[:2])
            match.assert_called_once_with('checked', self.receipt.read_bytes(), 'native', self.revision, tree,
                                          pack, self.payload)

    def test_binding_records_only_verified_files_and_never_replaces_evidence(self):
        folder = self.payload.parent
        target = folder / 'recipient.json'
        image = folder / 'prototype.msi'
        image.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'linked files'):
            reader.record_binding(folder, {}, self.row, {})
        self.assertFalse(target.exists())
        self.row['msiSha256'] = reader.digest(image)
        matched = dict(comparisonMode='native', verifiedSdkSha256='f'*64)
        result = dict(rebuilt=False, reportSha256=self.expected)
        reader.record_binding(folder, result, self.row, matched)
        self.assertEqual(json.loads(target.read_bytes()), dict(rebuilt=True, reportSha256=self.expected,
                         buildSha256=reader.digest(self.receipt), msiSha256=reader.digest(image), wixComparison=matched))
        with self.assertRaises(FileExistsError):
            reader.record_binding(folder, {}, self.row, {})

    def test_checkout_requires_clean_single_commit_and_expected_tree(self):
        git = [self.revision, 'c'*40, '1', 'true', '']
        with patch.object(subprocess, 'check_output', side_effect=git):
            reader.checkout(self.revision, 'c'*40)
        for index, value in enumerate(('e'*40, 'd'*40, '2', 'false', '!! ignored')):
            altered = git.copy()
            altered[index] = value
            with self.subTest(index=index), patch.object(subprocess, 'check_output', side_effect=altered), \
                    self.assertRaisesRegex(ValueError, 'clean'):
                reader.checkout(self.revision, 'c'*40)


if __name__ == '__main__':
    unittest.main()
