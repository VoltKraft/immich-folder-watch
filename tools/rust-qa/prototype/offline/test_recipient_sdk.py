"""Private SDK receipt controls with inert data, including the operator's independent check."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_sdk as trial

sha, encode = trial.sha, trial.encode


def crlf(value):
    return encode(value).replace(b'\n', b'\r\n')


class SdkRecord(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.area, self.inputs, self.private = (self.root / name for name in ('area', 'public', 'native'))
        for p in (self.area / 'inputs', self.area / 'sdk', self.inputs / 'binding', self.private / 'linked'):
            p.mkdir(parents=True)
        (self.area / 'source-notices').mkdir()
        notices = {key: sha(key.encode()) for key in trial.NOTICES}
        for key in notices:
            (self.area / key).write_bytes(key.encode())
        self.enterContext(patch.object(trial, 'NOTICES', notices))
        web = {key: sha(key.encode()) for key in trial.WEB}
        for key in web:
            (self.area / key).write_bytes(key.encode())
        self.enterContext(patch.object(trial, 'WEB', web))
        self.windows = 'source-notices/windows-sys-MIT.txt'
        (self.area / self.windows).write_bytes(self.windows.encode())
        self.enterContext(patch.object(trial, 'EDITED_NOTICES', {self.windows: sha(self.windows.encode())}))
        handoff = {'build.json': sha(b'receipt'), 'project.pack': sha(b'pack')}
        for path in (self.inputs / 'binding', self.private):
            (path / 'build.json').write_bytes(b'receipt')
            (path / 'project.pack').write_bytes(b'pack')
        historical = 'out/historical-build.json'
        (self.inputs / 'out').mkdir()
        (self.inputs / historical).write_bytes(b'receipt')
        profile = {'binding/'+k: v for k, v in handoff.items()}
        profile[historical] = handoff['build.json']
        self.enterContext(patch.dict(trial.public.PUBLIC, {trial.ID: profile}))
        self.enterContext(patch.object(trial.public, 'BIND', [handoff]))
        self.enterContext(patch.multiple(trial, MSI=sha(b'msi'), SDK=sha(b'sdk'),
                                         TOOLS={'project.pack': sha(b'pack')}, SELECTION={}))
        (self.area / 'project.pack').write_bytes(b'pack')
        (self.area / 'sdk/private.nupkg').write_bytes(b'sdk')
        self.program = self.private / 'linked/prototype.msi'
        self.program.write_bytes(b'msi')
        (self.private / 'linked/build.json').write_bytes(b'receipt')
        self.log, self.record, self.output = (self.root / k for k in ('log', 'record', 'output'))
        self.log.write_bytes(b'private test log')
        received = self.root / 'received'
        received.write_bytes(b'msi')
        trial.public.observe(trial.ID, self.inputs, received, self.program, self.log, self.record, public=True)
        self.archive = self.root / 'original.zip'
        self.inventory = self.root / 'inventory'
        self.sdk = self.area / 'sdk/sdk.json'
        self.packs = [sha(b'first'), sha(b'second')]
        self.base = dict(sourceSha256=trial.TAR, package=dict(sha256=trial.SDK), native={'helper': 'x64'})
        self.enterContext(patch.object(trial, 'RECEIPT', sha(encode(self.base))))
        with ZipFile(self.archive, 'w') as z:
            z.writestr('prototype.msi', b'msi')
            z.writestr('sdk.json', self.receipt(trial.TAR, [sha(b'old')]*2))
        item = dict(id=trial.ID, name=trial.public.TRIALS[trial.ID][0], bytes=self.archive.stat().st_size,
                    digest='sha256:'+trial.digest(self.archive))
        self.inventory.write_bytes(encode(dict(runs=[dict(revision=trial.public.REVISION, artifacts=[item])])))
        self.enterContext(patch.object(trial.public, 'SNAPSHOT', trial.digest(self.inventory)))
        self.guest = dict(dotnet_report=self.root / 'dotnet.json', vs_report=self.root / 'vs.json')
        self.reports = {}
        for key in ('dotnet', 'vs'):
            path = self.guest[key + '_report']
            path.write_bytes(encode({'profile': key}))
            self.reports[key] = trial.digest(path)
        self.expected_hosts = trial.HOST_CHECKS.copy()
        self.enterContext(patch.dict(trial.HOST_CHECKS, self.reports))
        # Replace only the large archive reconstruction. The source must still match our fixture.
        self.enterContext(patch.object(trial.subset, 'compressed_digest', side_effect=lambda data: sha(data)))
        self.enterContext(patch.object(trial.subset, 'source_files',
                                       side_effect=lambda route, folder, pins: b'subset-' + route.encode()))
        self.route('whole')

    def receipt(self, source, packs):
        return crlf(dict(self.base, sourceSha256=source, package=dict(self.base['package'], rawPackSha256=packs)))

    def route(self, name):
        self.mode = name
        selected = name != 'whole'
        self.source = sha(('subset-' + name).encode()) if selected else trial.TAR
        self.sdk.write_bytes(self.receipt(self.source, self.packs))
        (self.area / 'inputs/test').write_bytes(name.encode())
        files = {'test': sha(name.encode())}
        p = dict(inputs=files, sdkBuilt=False)
        if name == 'edited':
            reader = self.area / 'wix_sdk_selected.py'
            reader.write_bytes(b'edited reader')
            self.enterContext(patch.object(trial, 'EDITED_READER', sha(reader.read_bytes())))
            p['editedTextsSha256'] = sha(b'edited texts')
        self.enterContext(patch.dict(trial.INPUTS, {name: sha(encode(files))}))
        self.enterContext(patch.dict(trial.PREVIEW, {name: sha(encode(p))}))
        p['inputs']['wix.tar.gz'] = self.source
        self.before = self.area / ('preview.json' if selected else 'inputs.json')
        self.after = self.area / (name + '.json' if selected else 'local.json')
        self.before.write_bytes(encode(p))
        if selected:
            p['sdkSha256'] = trial.SDK
        self.after.write_bytes(encode(dict(p, sdkBuilt=True)))

    def observe(self):
        trial.observe(self.mode, self.inputs, self.area, self.private, self.record, self.log, self.output, **self.guest)

    def check(self):
        return trial.check(self.mode, self.inventory, self.archive, self.record, self.log, self.output, **self.guest)

    def test_both_hosts_require_the_right_tool_reports(self):
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            self.observe()
            good = self.output.read_bytes()
            self.output.unlink()
            for name, path in self.guest.items():
                original = path.read_bytes()
                other, = [p for p in self.guest.values() if p != path]
                for wrong in (b'changed', other.read_bytes()):
                    with self.subTest(route=route, name=name, wrong=wrong):
                        path.write_bytes(wrong)
                        with self.assertRaisesRegex(ValueError, 'guest tool reports'):
                            self.observe()
                        self.assertFalse(self.output.exists())
                        self.output.write_bytes(good)
                        with self.assertRaisesRegex(ValueError, 'guest tool reports'):
                            self.check()
                        self.output.unlink()
                        path.write_bytes(original)

    def test_missing_and_spliced_host_evidence(self):
        self.observe()
        document = trial.json.loads(self.output.read_bytes())
        for field in ('guestReportSha256', 'toolEntitlementVerified'):
            changed = document.copy()
            del changed[field]
            self.output.write_bytes(encode(changed))
            with self.assertRaisesRegex(ValueError, 'supplement'):
                self.check()
        document['guestReportSha256']['vs'] = self.reports['dotnet']
        self.output.write_bytes(encode(document))
        with self.assertRaisesRegex(ValueError, 'supplement'):
            self.check()

    def test_known_other_subset_is_never_an_alternate_compression(self):
        for route, other in [('selected', 'edited'), ('edited', 'selected')]:
            self.route(route)
            swapped = trial.REFERENCE_ARCHIVES[other]
            for report in (self.before, self.after, self.sdk):
                report.write_bytes(report.read_bytes().replace(self.source.encode(), swapped.encode()))
            with self.assertRaisesRegex(ValueError, 'source route'):
                trial.preflight(route, self.inputs, self.area, self.before)
            with self.assertRaisesRegex(ValueError, 'source route'):
                self.observe()
            self.assertFalse(self.output.exists())
            with self.assertRaisesRegex(ValueError, 'source route'):
                trial.supplement(route, trial.digest(self.record), swapped, self.sdk.read_bytes(), self.reports)
            trial.source_identity(route, trial.REFERENCE_ARCHIVES[route])

    def test_consistent_but_unreproducible_archive_is_rejected(self):
        for route in ('selected', 'edited'):
            self.route(route)
            for report in (self.before, self.after, self.sdk):
                report.write_bytes(report.read_bytes().replace(self.source.encode(), sha(b'unknown').encode()))
            with self.assertRaisesRegex(ValueError, 'regenerated'):
                trial.preflight(route, self.inputs, self.area, self.before)
            with self.assertRaisesRegex(ValueError, 'regenerated'):
                self.observe()
            self.assertFalse(self.output.exists())

    def test_optional_operator_replay_requires_own_matching_files(self):
        def replay():
            return trial.check(self.mode, self.inventory, self.archive, self.record, self.log, self.output,
                               replay_area=self.area, **self.guest)

        self.observe()
        with self.assertRaisesRegex(ValueError, 'text selections'):
            replay()
        for route in ('selected', 'edited'):
            self.output.unlink()
            self.route(route)
            self.observe()
            self.assertFalse(self.check()['subsetReplayedLocally'])
            result = replay()
            self.assertTrue(result['subsetReplayedLocally'])
            self.assertFalse(result['sourceArchiveMatchesReference'])
            self.assertFalse(result['independentRecipientVerified'])
            self.assertFalse(result['distributionApproved'])
            with patch.object(trial.subset, 'compressed_digest', return_value=sha(b'other compressor')):
                with self.assertRaisesRegex(ValueError, 'regenerated'):
                    replay()
            (self.area / 'inputs/test').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SDK inputs'):
                replay()

    def test_earlier_or_changed_subset_receipt_cannot_claim_current_validation(self):
        for route in ('selected', 'edited'):
            self.route(route)
            self.observe()
            doc = trial.json.loads(self.output.read_bytes())
            self.assertEqual(doc['subsetContentsSha256'], trial.subset.CONTENTS[route])
            self.assertEqual(doc['subsetReaderSha256'], trial.SUBSET_READER)
            for name in ('subsetContentsSha256', 'subsetReaderSha256'):
                self.output.write_bytes(encode(dict(doc, **{name: sha(b'other')})))
                with self.assertRaisesRegex(ValueError, 'supplement'):
                    self.check()
                self.output.write_bytes(encode({k: v for k, v in doc.items() if k != name}))
                with self.assertRaisesRegex(ValueError, 'supplement'):
                    self.check()
            self.output.unlink()

    def test_guest_report_outside_the_build_trees(self):
        report = self.area / 'sdk/vs.json'
        report.write_bytes(self.guest['vs_report'].read_bytes())
        self.guest['vs_report'] = report
        with self.assertRaisesRegex(ValueError, 'outside'):
            self.observe()
        self.assertFalse(self.output.exists())

    def test_previous_supplement_diagnostic_and_check_are_not_notes(self):
        self.observe()
        supplement = self.output.read_bytes()
        result = encode(self.check())
        self.output.unlink()
        diagnostic = dict(sourceRevision='other', sourceSha256=trial.TAR, generatorSha256=sha(b'generator'),
                          managed={}, native={}, package={'files': 193}, msiBuilt=False, sdkExecuted=True, signed=False)
        for raw in (supplement, result, encode(diagnostic), crlf(dict(diagnostic, binding={}, commentTrial={}))):
            self.reject_copied_notes(raw)
            self.reject_copied_notes(b'\xef\xbb\xbf' + trial.json.dumps(trial.json.loads(raw)).encode())

    def test_whole_route(self):
        self.roundtrip()

    def test_selected_route(self):
        self.route('selected')
        self.roundtrip()

    def test_edited_roundtrip(self):
        self.route('edited')
        self.roundtrip()

    def test_edited_and_unedited_evidence_cannot_be_interchanged(self):
        self.route('selected')
        before = self.before.read_bytes()
        self.route('edited')
        self.observe()
        with self.assertRaisesRegex(ValueError, 'supplement'):
            trial.check('selected', self.inventory, self.archive, self.record, self.log, self.output, **self.guest)
        self.before.write_bytes(before)
        with self.assertRaisesRegex(ValueError, 'preview'):
            trial.preflight('edited', self.inputs, self.area, self.before)
        (self.area / 'wix_sdk_selected.py').write_bytes(b'previous reader')
        with self.assertRaisesRegex(ValueError, 'recipe'):
            trial.inputs_for('edited', self.area)

    def roundtrip(self):
        self.assertFalse(trial.preflight(self.mode, self.inputs, self.area, self.before)['sdkBuilt'])
        self.observe()
        self.assertNotIn(str(self.root).encode(), self.output.read_bytes())
        result = self.check()
        self.assertTrue(result['sdkReceiptMatched'])
        self.assertTrue(result['guestReportsMatched'])
        self.assertEqual(result['sourceArchiveMatchesReference'], self.mode == 'whole')
        self.assertFalse(result['toolEntitlementVerified'])
        self.assertEqual(trial.json.loads(self.output.read_bytes())['guestReportSha256'], self.reports)
        for field in ('sameAsOriginalSdkReceipt', 'accessVerified', 'distributionApproved', 'independentRecipientVerified'):
            self.assertFalse(result[field])
        with self.assertRaises(FileExistsError):
            self.observe()
        self.log.write_bytes(b'different notes')
        with self.assertRaises(ValueError):
            self.check()

    def test_mixed_preflight_build_and_receipt(self):
        self.route('selected')
        self.after.write_bytes(self.after.read_bytes().replace(self.source.encode(), b'0'*64))
        with self.assertRaisesRegex(ValueError, 'preflight'):
            self.observe()
        self.route('selected')
        self.sdk.write_bytes(self.receipt(trial.TAR, self.packs))
        with self.assertRaisesRegex(ValueError, 'receipt or source'):
            self.observe()
        self.after.write_bytes(self.before.read_bytes())
        with self.assertRaisesRegex(ValueError, 'status'):
            self.observe()

    def test_changed_files_or_script_and_extra_inputs(self):
        for p in (self.area / 'project.pack', self.area / 'inputs/test', self.area / 'sdk/private.nupkg',
                  self.inputs / 'binding/project.pack', self.private / 'project.pack', self.program,
                  self.private / 'linked/build.json', self.sdk, self.record):
            raw = p.read_bytes()
            p.write_bytes(raw + b' ')
            with self.subTest(file=p), self.assertRaises(ValueError):
                self.observe()
            p.write_bytes(raw)
        (self.area / 'inputs/another').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'SDK inputs'):
            self.observe()
        self.assertFalse(self.output.exists())

    def test_invalid_raw_pack_hashes_and_mutated_native_report(self):
        for value in ([], [None]*2, ['x'*64]*2, [sha(b'ok')], 'ab'):
            self.sdk.write_bytes(self.receipt(trial.TAR, value))
            with self.assertRaisesRegex(ValueError, 'pack hashes'):
                self.observe()
        self.sdk.write_bytes(self.receipt(trial.TAR, self.packs).replace(b'x64', b'x86'))
        with self.assertRaisesRegex(ValueError, 'compilation'):
            self.observe()

    def test_operator_reconstructs_the_exact_local_receipt(self):
        self.observe()
        raw = self.output.read_bytes()
        for change in (raw+b' ', raw.replace(self.packs[0].encode(), b'1'*64),
                       raw.replace(b'false', b'true'), raw.replace(trial.MSI.encode(), b'2'*64)):
            self.output.write_bytes(change)
            with self.assertRaisesRegex(ValueError, 'supplement'):
                self.check()
        self.output.write_bytes(raw)
        self.mode = 'selected'
        with self.assertRaisesRegex(ValueError, 'route'):
            self.check()

    def test_original_receipt_reuse_is_visible(self):
        self.sdk.write_bytes(self.receipt(trial.TAR, [sha(b'old')]*2))
        self.observe()
        self.assertTrue(self.check()['sameAsOriginalSdkReceipt'])

    def test_selected_and_swapped_pack_matches_are_reported_individually(self):
        self.route('selected')
        prior = self.root / 'prior'
        old, earlier = sha(b'old'), sha(b'earlier')
        prior.write_bytes(self.receipt(trial.TAR, [earlier, old]))
        for first, second in [(old, old), (old, earlier), (earlier, old), self.packs]:
            self.output = self.root / (first + second)
            self.sdk.write_bytes(self.receipt(self.source, [first, second]))
            self.observe()
            result = trial.check(self.mode, self.inventory, self.archive, self.record, self.log, self.output, [prior], **self.guest)
            self.assertFalse(result['sameAsOriginalSdkReceipt'])
            self.assertEqual(result['originalRawPackMatches'], [first == old, second == old])
            self.assertEqual(result['priorSdkComparisons'], [dict(
                receiptSha256=trial.digest(prior), rawPackMatches=[first in (old, earlier), second in (old, earlier)])])
            self.assertFalse(result['independentRecipientVerified'])
        prior.write_bytes(self.receipt(self.source, self.packs))
        with self.assertRaisesRegex(ValueError, 'receipt or source'):
            trial.check(self.mode, self.inventory, self.archive, self.record, self.log, self.output, [prior], **self.guest)

    def test_disjoint_roots_required(self):
        for left, right in [(self.inputs, self.inputs), (self.area, self.area / 'sdk'),
                            (self.private / 'linked', self.private)]:
            with self.subTest(root=left), self.assertRaisesRegex(ValueError, 'trees separate'):
                trial.separate(left, right)
        self.private = self.area
        with self.assertRaisesRegex(ValueError, 'trees separate'):
            self.observe()
        with self.assertRaisesRegex(ValueError, 'trees separate'):
            trial.preflight(self.mode, self.inputs, self.inputs, self.before)
        self.assertFalse(self.output.exists())

    def test_windows_notice_required_only_for_edited_and_bound_to_supplement(self):
        path = self.area / self.windows
        path.unlink()
        for route in ('whole', 'selected'):
            self.route(route)
            self.assertNotIn(self.windows, trial.notices(route))
            trial.preflight(route, self.inputs, self.area, self.before)
        self.route('edited')
        with self.assertRaisesRegex(ValueError, 'regular file'):
            trial.preflight('edited', self.inputs, self.area, self.before)
        with self.assertRaisesRegex(ValueError, 'regular file'):
            self.observe()
        path.write_bytes(self.windows.encode())
        self.observe()
        self.assertTrue(self.check()['sdkReceiptMatched'])
        with patch.object(trial, 'EDITED_NOTICES', {}), self.assertRaisesRegex(ValueError, 'supplement'):
            self.check()

    def test_windows_notice_cannot_serve_as_trial_notes_on_either_host(self):
        self.replace_notes((self.area / self.windows).read_bytes())
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, 'separate'):
                self.observe()
            with self.assertRaisesRegex(ValueError, 'separate'):
                self.check()
        self.assertFalse(self.output.exists())

    def test_project_and_source_terms_are_required_on_all_routes(self):
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            for key in trial.notices(route):
                path = self.area / key
                raw = path.read_bytes()
                path.write_bytes(b'changed')
                with self.subTest(route=route, path=key), self.assertRaisesRegex(ValueError, 'source notices'):
                    trial.preflight(route, self.inputs, self.area, self.before)
                with self.assertRaisesRegex(ValueError, 'source notices'):
                    self.observe()
                path.write_bytes(raw)
        self.assertFalse(self.output.exists())

    def replace_notes(self, data):
        self.log.write_bytes(data)
        # Model a previously captured record with matching hashes, even for newly rejected notes.
        record = trial.json.loads(self.record.read_bytes())
        self.record.write_bytes(encode(dict(record, logSha256=sha(data))))

    def test_log_cannot_be_an_input_or_an_sdk_report(self):
        for data in (self.before.read_bytes(), self.after.read_bytes(), self.sdk.read_bytes(),
                     (self.area / 'inputs/test').read_bytes()):
            self.replace_notes(data)
            with self.assertRaises(ValueError):
                self.observe()
        self.assertFalse(self.output.exists())

    def test_both_hosts_reject_previews_build_reports_and_summaries_from_either_route(self):
        reports = {}
        for route, count in [('whole', 9), ('selected', 11), ('edited', 11)]:
            self.route(route)
            reports[route + '-before'] = self.before.read_bytes()
            reports[route + '-after'] = self.after.read_bytes()
            summary = trial.preflight(route, self.inputs, self.area, self.before)
            reports[route + '-summary'] = encode(dict(summary, sdkInputs=count))
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            for name, raw in reports.items():
                for data in (raw, b'\xef\xbb\xbf' + raw.replace(b'\n', b'\r\n')):
                    with self.subTest(route=route, report=name, bom=data != raw):
                        self.output = self.root / f'{route}-{name}-{data != raw}'
                        self.replace_notes(data)
                        with self.assertRaisesRegex(ValueError, 'separate'):
                            self.observe()
                        self.assertFalse(self.output.exists())
                        # Model an old capture with all digests consistent, even for a copied report.
                        supplement = trial.supplement(route, trial.digest(self.record), self.source,
                                                      self.sdk.read_bytes(), self.reports)
                        self.output.write_bytes(encode(supplement))
                        with self.assertRaisesRegex(ValueError, 'separate'):
                            self.check()

    def test_copied_selected_report_with_another_compression_digest_is_rejected(self):
        self.route('selected')
        report = self.after.read_bytes().replace(self.source.encode(), sha(b'other archive').encode())
        self.replace_notes(report)
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.observe()
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.check()

    def test_retired_edited_reports_are_neither_current_evidence_nor_notes(self):
        self.route('edited')
        old = trial.PREVIEW['edited']
        before = self.before.read_bytes()
        after = self.after.read_bytes()
        summary = encode(trial.preflight_summary('edited', 11, self.source))
        # Keep the route name and change the expected preview after the selection changes.
        with patch.object(trial, 'RETIRED_EDITED_PREVIEWS', {old}), patch.dict(
                trial.PREVIEW, {'edited': sha(b'new preview')}):
            with self.assertRaisesRegex(ValueError, 'preview'):
                trial.preflight('edited', self.inputs, self.area, self.before)
            with self.assertRaisesRegex(ValueError, 'preview'):
                trial.preview('edited', after, True)
            for report in (before, after, summary):
                for raw in (report, b'\xef\xbb\xbf' + report.replace(b'\n', b'\r\n')):
                    with self.subTest(size=len(raw)):
                        self.replace_notes(raw)
                        with self.assertRaisesRegex(ValueError, 'separate'):
                            self.observe()
                        with self.assertRaisesRegex(ValueError, 'separate'):
                            self.check()
                        self.assertFalse(self.output.exists())

    def test_retired_readers_are_not_notes_on_either_host(self):
        for raw in (b'old edited reader', b'old supplement reader'):
            with patch.object(trial, 'RETIRED_READERS', {sha(raw)}):
                self.replace_notes(raw)
                with self.assertRaisesRegex(ValueError, 'separate'):
                    self.observe()
                with self.assertRaisesRegex(ValueError, 'separate'):
                    self.check()
                self.assertFalse(self.output.exists())

    def test_escaped_key_in_complete_preflight_does_not_make_it_trial_notes(self):
        self.replace_notes(self.before.read_bytes().replace(b'"sdkBuilt"', br'"sdk\u0042uilt"'))
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.observe()

    def test_narrative_and_unrelated_json_notes_remain_usable(self):
        report = self.before.read_bytes()
        for data in ('Empfängerprüfung, Teil 1\n'.encode() + report, b'{"sdkBuilt":false}',
                     b'{"sdkBuilt": false, "inputs": []}', b'{"sdkBuilt": not JSON',
                     b'{"sdkBuilt":true,"notes":' + b'['*2000 + b']'*2000 + b'}',
                     b'{"sdkBuilt":false,"details":' + report + b'}',
                     report.replace(b'{', b'{"notes":"separately verified",', 1)):
            self.replace_notes(data)
            self.observe()
            self.assertTrue(self.check()['sdkReceiptMatched'])
            self.output.unlink()

    def test_large_notes_are_hashed_without_parsing_the_whole_log_as_json(self):
        self.replace_notes(b'{"sdkBuilt":false,"notes":"' + b'x'*200000 + b'"}')
        loads = trial.json.loads

        def bounded(raw, *args, **kwargs):
            self.assertLessEqual(len(raw), 65536)
            return loads(raw, *args, **kwargs)

        with patch.object(trial.json, 'loads', bounded):
            self.observe()
            self.assertTrue(self.check()['sdkReceiptMatched'])

    def test_guest_diagnostics_and_readers_cannot_replace_notes(self):
        msi = Path(__file__).resolve().parents[1] / 'msi'
        files = {name: (msi / name).read_bytes() for name in ('wix_dotnet_inputs.py', 'wix_vs_inputs.py')}
        dotnet = runpy.run_path(str(msi / 'wix_dotnet_inputs.py'))
        vs = runpy.run_path(str(msi / 'wix_vs_inputs.py'))
        files['dotnet'] = encode(dict(trees=dotnet['SDK6'] | dotnet['SDK10'], fileCount=7338,
                                      dotnetExeSha256=dotnet['HOST'], installedBuildVerified=False,
                                      entitlementVerified=False))
        files['vs'] = encode(dict(nativeSha256=vs['NATIVE'], msbuildSha256=vs['MSBUILD'],
                                  entitlementVerified=False, sdkBuilt=False))
        self.assertEqual({key: sha(data) for key, data in files.items()}, self.expected_hosts)
        trial.HOST_CHECKS.update(self.expected_hosts)
        files['observer'] = Path(trial.__file__).read_bytes()
        files['subset'] = Path(trial.subset.__file__).read_bytes()
        for key, data in files.items():
            with self.subTest(key=key):
                self.replace_notes(data)
                with self.assertRaisesRegex(ValueError, 'separate'):
                    self.observe()
                self.assertFalse(self.output.exists())
                with self.assertRaisesRegex(ValueError, 'separate'):
                    self.check()

    def reject_copied_notes(self, data):
        self.replace_notes(data)
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.observe()
        self.assertFalse(self.output.exists())
        # Also test an earlier observer's otherwise consistent capture.
        old = trial.supplement(self.mode, trial.digest(self.record), self.source, self.sdk.read_bytes(), self.reports)
        self.output.write_bytes(encode(old))
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.check()
        self.output.unlink()

    def test_reformatted_guest_reports_are_not_notes(self):
        for kind in ('dotnet', 'vs'):
            report = dict(fileCount=7338, entitlementVerified=False)
            with self.subTest(kind=kind), patch.dict(trial.HOST_CHECKS, {kind: sha(encode(report))}):
                self.reject_copied_notes(b'\xef\xbb\xbf' + trial.json.dumps(report).encode())
                self.reject_copied_notes(crlf(report))

    def test_previous_sdk_receipt_is_not_notes_even_without_an_archive_argument(self):
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            for source in (trial.TAR, sha(b'other staging')):
                raw = self.receipt(source, [sha(b'older')] * 2)
                for data in (raw, trial.json.dumps(trial.json.loads(raw)).encode()):
                    with self.subTest(route=route, source=source):
                        self.reject_copied_notes(data)

    def test_recipient_can_quote_a_receipt_in_actual_notes(self):
        raw = self.receipt(trial.TAR, [sha(b'older')] * 2)
        self.replace_notes('Separate observations on the receiving host\n'.encode() + raw)
        self.observe()
        self.assertTrue(self.check()['sdkReceiptMatched'])

    def test_linked_receipt_must_be_distinct(self):
        target = self.private / 'linked/build.json'
        originals = (self.private / 'build.json', self.inputs / 'binding/build.json',
                     self.inputs / 'out/historical-build.json')
        for route in ('whole', 'selected', 'edited'):
            self.route(route)
            for original in originals:
                with self.subTest(route=route, original=original):
                    target.unlink()
                    os.link(original, target)
                    self.output = self.root / (route + '-' + original.parent.name)
                    with self.assertRaisesRegex(ValueError, 'separate linked'):
                        self.observe()
                    self.assertFalse(self.output.exists())

    def test_no_output_inside_source_or_guest_trees(self):
        for folder in (self.inputs, self.area / 'sdk', self.private):
            self.output = folder / 'result'
            with self.assertRaisesRegex(ValueError, 'outside'):
                self.observe()
            self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
