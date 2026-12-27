"""Private synthetic trials without an external recipient, real program or network."""
import hashlib
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

module = runpy.run_path(str(Path(__file__).with_name('recipient_record.py')))
observe = module['observe']
check = module['check']


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RecipientRecordTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.artifact = '1700'
        self.inventory = self.root / 'inventory.json'
        self.archive = self.root / 'original.zip'
        self.received = self.root / 'received'
        self.rebuilt = self.root / 'rebuilt'
        self.log = self.root / 'log'
        self.source = self.root / 'source'
        self.record = self.root / 'record.json'
        self.source.write_bytes(b'filtered input')
        self.received.write_bytes(b'example')
        self.rebuilt.write_bytes(b'example')
        self.log.write_bytes(b'private notes from the trial')
        self.pin()

    def pin(self, member='example.bin', revision=module['REVISION'], profiles=None, expected_member='example.bin'):
        content = BytesIO()
        with ZipFile(content, 'w') as archive:
            archive.writestr(member, b'example')
        raw = content.getvalue()
        self.archive.write_bytes(raw)
        item = dict(id=self.artifact, name='example-zip', bytes=len(raw), digest='sha256:' + sha(raw))
        inventory = json.dumps(dict(runs=[dict(revision=revision, artifacts=[item])])).encode()
        self.inventory.write_bytes(inventory)
        trials = {self.artifact: ('example-zip', expected_member, profiles or [{'source': sha(b'filtered input')}])}
        context = patch.dict(observe.__globals__, SNAPSHOT=sha(inventory), TRIALS=module['TRIALS'] | trials)
        context.start()
        self.addCleanup(context.stop)

    def capture(self):
        observe(self.artifact, self.root, self.received, self.rebuilt, self.log, self.record)

    def review(self):
        return check(self.inventory, self.archive, self.record, self.log)

    def public_trial(self, profile):
        self.inputs = self.root / 'public'
        values = {name: sha(value.encode()) for name, value in profile.items()}
        for name in profile:
            path = self.inputs / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(profile[name].encode())
        context = patch.dict(observe.__globals__, PUBLIC={self.artifact: values})
        context.start()
        self.addCleanup(context.stop)

    def observe_public(self):
        observe(self.artifact, self.inputs, self.received, self.rebuilt, self.log, self.record, public=True)

    def review_public(self):
        return check(self.inventory, self.archive, self.record, self.log, public=True)

    def test_public_recipe_and_kit_pins(self):
        linux, windows = module['PUBLIC_LINUX'], module['PUBLIC_WINDOWS']
        self.assertEqual((len(linux), len(windows)), (12, 22))
        self.assertEqual(windows, windows | linux)
        for name, digest in windows.items():
            if name.endswith(('.py', 'public_pair.sh')):
                self.assertEqual(sha((Path(__file__).parent / name).read_bytes()), digest)
        sums = ''.join(f'{digest}  {name[4:]}\n' for name, digest in sorted(linux.items())
                       if name.startswith('kit/') and name != 'kit/SHA256SUMS')
        self.assertEqual(sha(sums.encode()), linux['kit/SHA256SUMS'])
        for artifact, (_, _, profiles) in module['TRIALS'].items():
            if profiles is module['BIND']:
                binding = module['PUBLIC'][artifact]
                self.assertEqual(len(binding), 26)
                self.assertEqual(binding, windows | {'binding/' + name: value for name, value in profiles[0].items()})
                self.assertEqual(binding['binding/project.pack'], linux['kit/project.pack'])
                self.assertEqual(binding['binding/payload.zip'], windows['out/payload-x64.zip'])
                self.assertEqual(binding['binding/build.json'], windows['out/historical-build.json'])
                provider = Path(__file__).resolve().parents[1] / 'msi' / 'recipient_msi.py'
                self.assertEqual(binding['binding/recipient_msi.py'], sha(provider.read_bytes()))
            else:
                self.assertEqual(module['PUBLIC'][artifact], linux if profiles is module['LINUX'] else windows)

    def test_public_windows_round_trip_rejects_profile_switch(self):
        self.public_trial(module['PUBLIC_WINDOWS'])
        self.observe_public()
        self.assertTrue(self.review_public()['fileHashesMatched'])
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review()
        data = json.loads(self.record.read_bytes())
        data['inputSha256'].pop('pair/prototype-desktop/compiler.json')
        self.record.write_bytes(module['encode'](data))
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review_public()

    def test_legacy_record_cannot_replace_public_trial(self):
        self.public_trial(module['PUBLIC_LINUX'])
        self.capture()
        self.assertTrue(self.review()['fileHashesMatched'])
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review_public()

    def test_public_linux_preserves_mismatch_and_checks_notes(self):
        self.public_trial(module['PUBLIC_LINUX'])
        self.observe_public()
        self.assertFalse(self.review_public()['independentRecipientVerified'])
        self.log.write_bytes(b'other notes')
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review_public()
        self.record = self.root / 'different.json'
        self.rebuilt.write_bytes(b'another host')
        self.observe_public()
        self.assertEqual(json.loads(self.record.read_bytes())['rebuiltSha256'], sha(b'another host'))
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review_public()

    def test_mixed_or_incomplete_public_directories_are_rejected(self):
        self.public_trial(module['PUBLIC_WINDOWS'])
        for extra in ('facts', 'kit/unused.patch'):
            path = self.inputs / extra
            path.mkdir()
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                self.observe_public()
            path.rmdir()
        for name in module['PUBLIC_WINDOWS']:
            path = self.inputs / name
            with self.subTest(name=name):
                path.write_bytes(b'wrong')
                with self.assertRaisesRegex(ValueError, 'mismatched'):
                    self.observe_public()
                path.unlink()
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    self.observe_public()
                path.write_bytes(module['PUBLIC_WINDOWS'][name].encode())
        self.assertFalse(self.record.exists())

    def test_links_in_public_evidence_are_rejected(self):
        self.public_trial(module['PUBLIC_WINDOWS'])
        for name in ('pair/prototype-desktop', 'kit/LICENSE', 'kit'):
            path = self.inputs / name
            moved = self.root / path.name
            path.rename(moved)
            path.symlink_to(moved, target_is_directory=moved.is_dir())
            with self.assertRaises(ValueError):
                self.observe_public()
            path.unlink()
            moved.rename(path)

    def test_public_record_cannot_change_its_own_inputs(self):
        self.public_trial(module['PUBLIC']['17383916296'])
        alias = self.root / 'alias'
        alias.symlink_to(self.inputs / 'binding', target_is_directory=True)
        for folder in (self.inputs, self.inputs / 'binding', alias):
            self.record = folder / 'record.json'
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, 'outside'):
                self.observe_public()
            self.assertFalse(self.record.exists())
        self.record = self.root / 'record.json'
        self.observe_public()
        self.assertTrue(self.review_public()['fileHashesMatched'])

    def test_public_directories_reject_windows_junctions(self):
        self.public_trial(module['PUBLIC']['17383916296'])
        for junction in (self.inputs, self.inputs / 'binding'):
            with patch.object(Path, 'is_junction', lambda p: p == junction):
                with self.subTest(junction=junction), self.assertRaisesRegex(ValueError, 'directory'):
                    self.observe_public()
                self.assertFalse(self.record.exists())

    def test_public_directory_names_are_exact_even_with_windows_paths(self):
        self.public_trial(module['PUBLIC']['17383916296'])
        with patch.dict(observe.__globals__, Path=PureWindowsPath):
            self.observe_public()
            self.assertTrue(self.review_public()['fileHashesMatched'])
            extra = self.inputs / 'KiT'
            if extra.exists():
                self.skipTest('Case-sensitive directory required for the duplicate name')
            extra.mkdir()
            self.record = self.root / 'another.json'
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                self.observe_public()

    def test_public_binding_uses_only_the_received_installer(self):
        self.pin(member='prototype.msi', expected_member='prototype.msi')
        self.public_trial(module['PUBLIC']['17383916296'])
        self.observe_public()
        item = json.loads(self.record.read_bytes())
        self.assertEqual(item['member'], 'prototype.msi')
        self.assertEqual(len(item['inputSha256']), 26)
        self.assertFalse(any(Path(key).name == 'prototype.msi' for key in item['inputSha256']))
        self.assertFalse(self.review_public()['independentRecipientVerified'])
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review()
        for prefix in ('binding/', 'pair/', 'out/', 'kit/'):
            shortened = {k: v for k, v in item['inputSha256'].items() if not k.startswith(prefix)}
            self.record.write_bytes(module['encode'](dict(item, inputSha256=shortened)))
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, 'inputs'):
                self.review_public()

    def test_public_binding_requires_the_exact_native_handoff(self):
        self.public_trial(module['PUBLIC']['17383916296'])
        for name in module['BIND'][0]:
            path = self.inputs / 'binding' / name
            with self.subTest(name=name):
                original = path.read_bytes()
                path.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'mismatched'):
                    self.observe_public()
                path.unlink()
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    self.observe_public()
                path.write_bytes(original)
        self.assertFalse(self.record.exists())

    def test_original_binding_record_cannot_replace_public_reconstruction(self):
        self.pin(member='prototype.msi', expected_member='prototype.msi')
        self.public_trial(module['PUBLIC']['17383916296'])
        self.capture()
        self.assertTrue(self.review()['fileHashesMatched'])
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review_public()

    def test_unknown_public_trial_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported public'):
            observe(self.artifact, self.root, self.received, self.rebuilt, self.log, self.record, public=True)
        self.capture()
        with self.assertRaisesRegex(ValueError, 'Unsupported public'):
            self.review_public()

    def linux_profiles(self):
        original = {name: name.encode() for name in module['LINUX'][0]}
        reduced = {name: name.encode() for name in module['LINUX'][1]}
        reduced['projected.tar'] = b'fixture-free test input'
        self.pin(profiles=[{name: sha(data) for name, data in case.items()} for case in (original, reduced)])
        return original, reduced

    def test_linux_pins_match_the_projection_and_checked_in_patches(self):
        here = Path(__file__).parent
        projection = runpy.run_path(str(here / 'fixture_projection.py'))
        original, reduced = module['LINUX']
        self.assertEqual(original['projected.tar'], projection['PROJECTED'])
        self.assertEqual(reduced['projected.tar'], projection['REDUCED'])
        self.assertEqual(len(original), 3)
        self.assertEqual(len(reduced), 6)
        for name in ('base64-recipient.patch', 'linux-fixtures.patch', 'fixture-recipient.patch',
                     'recipient_inventory.patch'):
            folder = here / 'windows' if name in ('fixture-recipient.patch', 'recipient_inventory.patch') else here
            self.assertEqual(sha((folder / name).read_bytes()), reduced[name])

    def test_both_linux_sets_round_trip_without_unused_patches(self):
        for number, case in enumerate(self.linux_profiles()):
            self.record = self.root / str(number)
            for name, data in case.items():
                (self.root / name).write_bytes(data)
            self.capture()
            self.assertEqual(json.loads(self.record.read_bytes())['inputSha256'], {n: sha(v) for n, v in case.items()})
            self.assertTrue(self.review()['fileHashesMatched'])

    def test_crossed_linux_tars_and_partial_patch_sets_are_rejected(self):
        original, reduced = self.linux_profiles()
        extras = reduced.keys() - original.keys()
        for source in (original, reduced):
            for count in range(4):
                if (source is original and count == 0) or (source is reduced and count == 3):
                    continue
                inputs = self.root / (str(len(source)) + '-' + str(count))
                inputs.mkdir()
                for name in original.keys() | set(sorted(extras)[:count]):
                    (inputs / name).write_bytes(source.get(name, reduced[name]))
                with self.assertRaisesRegex(ValueError, 'Linux'):
                    observe(self.artifact, inputs, self.received, self.rebuilt, self.log, self.record)
                self.assertFalse(self.record.exists())

    def test_changed_linux_patch_prevents_capture(self):
        _, reduced = self.linux_profiles()
        for name, data in reduced.items():
            (self.root / name).write_bytes(data)
        (self.root / 'linux-fixtures.patch').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Linux'):
            self.capture()
        self.assertFalse(self.record.exists())

    def test_operator_rejects_spliced_linux_record(self):
        original, reduced = self.linux_profiles()
        for name, data in reduced.items():
            (self.root / name).write_bytes(data)
        self.capture()
        data = json.loads(self.record.read_bytes())
        data['inputSha256']['projected.tar'] = sha(original['projected.tar'])
        self.record.write_bytes(module['encode'](data))
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review()

    def test_windows_profiles_require_all_original_packaging_records(self):
        pin = runpy.run_path(str(Path(__file__).with_name('windows') / 'recipient_package.py'))['PINS']
        expected = {'facts/' + name: value for name, value in pin.items()}
        self.assertEqual(len(expected), 7)
        for profile in module['WINDOWS']:
            self.assertEqual({name: value for name, value in profile.items() if name != 'filtered.tar'}, expected)

    def test_only_hashes_are_confirmed(self):
        self.capture()
        raw = self.record.read_bytes()
        self.assertNotIn(str(self.root).encode(), raw)
        self.assertNotIn(self.log.read_bytes(), raw)
        self.assertEqual(self.review(), dict(artifactId='1700', recordSha256=sha(raw), fileHashesMatched=True,
                                             independentRecipientVerified=False, accessVerified=False,
                                             distributionApproved=False))
        with self.assertRaises(FileExistsError):
            self.capture()
        self.assertEqual(self.record.read_bytes(), raw)

    def test_changed_log_is_rejected(self):
        self.capture()
        self.log.write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()

    def test_changed_source_is_rejected_even_when_programs_match(self):
        self.source.write_bytes(b'another cache')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review()

    def test_equal_but_incorrect_results_are_rejected(self):
        self.rebuilt.write_bytes(b'other')
        self.received.write_bytes(b'other')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()

    def test_failed_build_digest_is_preserved(self):
        self.rebuilt.write_bytes(b'different result')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()
        self.assertEqual(json.loads(self.record.read_bytes())['rebuiltSha256'], sha(b'different result'))

    def test_aliased_program_is_rejected(self):
        alias = self.root / 'alias'
        alias.hardlink_to(self.received)
        self.rebuilt = alias
        with self.assertRaisesRegex(ValueError, 'distinct'):
            self.capture()
        self.assertFalse(self.record.exists())

    def test_program_or_input_cannot_substitute_for_trial_notes(self):
        for other in (self.rebuilt, self.source):
            self.log.write_bytes(other.read_bytes())
            with self.assertRaisesRegex(ValueError, 'separate'):
                self.capture()

    def test_empty_log_is_rejected(self):
        self.log.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.capture()

    def test_invalid_notes_fail_at_capture_and_review_even_with_matching_digests(self):
        self.public_trial(module['PUBLIC_LINUX'])
        reader = Path(__file__).with_name('recipient_record.py').read_bytes()
        for capture, review in [(self.capture, self.review), (self.observe_public, self.review_public)]:
            self.log.write_bytes(b'notes')
            capture()
            data = json.loads(self.record.read_bytes())
            self.record.unlink()
            for value in (b' ', b'\xef\xbb\xbf\r\n', b'bad\xff', b'log\x00', b'a' * 65536 + b'\xe2', reader):
                with self.subTest(profile=capture.__name__, size=len(value)):
                    self.log.write_bytes(value)
                    with self.assertRaises(ValueError):
                        capture()
                    self.assertFalse(self.record.exists())
                    self.record.write_bytes(module['encode'](dict(data, logSha256=sha(value))))
                    with self.assertRaises(ValueError):
                        review()
                    self.record.unlink()

    def test_utf8_notes_across_chunks_preserve_bom_and_line_endings(self):
        notes = b'\xef\xbb\xbf' + b' ' * 65532 + 'Übung\r\n'.encode()
        self.log.write_bytes(notes)
        self.capture()
        self.assertEqual(json.loads(self.record.read_bytes())['logSha256'], sha(notes))
        self.assertTrue(self.review()['fileHashesMatched'])

    def test_complete_records_and_reformatted_inputs_cannot_be_notes(self):
        self.capture()
        data = json.loads(self.record.read_bytes())
        self.record.unlink()
        comparison = {'inputs': ['official'], 'source': 'binding'}
        for newline in (b'\n', b'\r\n'):
            digest = sha(module['encode'](comparison).replace(b'\n', newline))
            with patch.dict(observe.__globals__['PUBLIC_WINDOWS'], {'comparison.json': digest}):
                for prior in (data, comparison, dict(artifactId='1700', recordSha256='0'*64, fileHashesMatched=True,
                                                     accessVerified=False, independentRecipientVerified=False,
                                                     distributionApproved=False)):
                    raw = b'\xef\xbb\xbf' + json.dumps(prior).encode() + b'\r\n'
                    self.log.write_bytes(raw)
                    with self.assertRaisesRegex(ValueError, 'separate'):
                        self.capture()
                    self.assertFalse(self.record.exists())
                    self.record.write_bytes(module['encode'](dict(data, logSha256=sha(raw))))
                    with self.assertRaisesRegex(ValueError, 'separate'):
                        self.review()
                    self.record.unlink()
        self.log.write_bytes(b'Observed independently\n' + module['encode'](data))
        self.capture()
        self.assertTrue(self.review()['fileHashesMatched'])

    def test_historical_source_directories_must_be_direct(self):
        base = self.root / 'facts'
        actual = base / 'x64'
        actual.mkdir(parents=True)
        (actual / 'input').write_bytes(b'bytes')
        self.pin(profiles=[{'facts/x64/input': sha(b'bytes')}])
        for path in (self.root, base, actual):
            for method in ('is_junction', 'is_symlink'):
                with patch.object(Path, method, lambda item: item == path):
                    with self.assertRaisesRegex(ValueError, 'direct source'):
                        self.capture()
                    self.assertFalse(self.record.exists())

    def test_linux_record_cannot_add_patch_to_its_own_inputs(self):
        original, _ = self.linux_profiles()
        for name, data in original.items():
            (self.root / name).write_bytes(data)
        self.record = self.root / 'unexpected.PATCH'
        with self.assertRaisesRegex(ValueError, 'patch selection'):
            self.capture()
        self.assertFalse(self.record.exists())
        self.record.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'patch selection'):
            self.capture()

    def test_wrong_edition_and_archive_are_rejected(self):
        self.capture()
        self.inventory.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.review()
        self.pin(revision='9' * 40)
        with self.assertRaisesRegex(ValueError, 'row'):
            self.review()
        self.pin(member='different.bin')
        with self.assertRaisesRegex(ValueError, 'member'):
            self.review()
        self.archive.write_bytes(b'other ZIP')
        with self.assertRaisesRegex(ValueError, 'archive'):
            self.review()

    def test_mixed_record_or_added_claim_is_rejected(self):
        self.capture()
        original = json.loads(self.record.read_bytes())
        for field, value in [('artifactId', '1701'), ('member', 'other'), ('revision', 'f' * 40),
                             ('receivedSha256', '1' * 64), ('distributionApproved', True)]:
            with self.subTest(field=field):
                self.record.write_bytes(module['encode']({**original, field: value}))
                with self.assertRaises(ValueError):
                    self.review()


if __name__ == '__main__':
    unittest.main()
