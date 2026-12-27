"""Verify the boundary between the downloaded Actions archives and the offline replay."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import candidate_inputs as candidate


REVISION = 'a' * 40
PROJECT = candidate.candidate_receipt.PROJECT


class CandidateInputs(unittest.TestCase):
    def setUp(self):
        self.workflow = self.enterContext(patch.object(candidate.candidate_receipt, 'workflow', return_value=b''))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.verified = self.root / 'verified.json'
        self.output = self.root / 'local'
        self.archives = self.root / 'archives'
        self.archives.mkdir()
        self.rows = {key: dict(archive=f'{key}-{REVISION}.zip', sha256='0'*64, id=i, run=27)
                     for i, key in enumerate(candidate.MEMBERS, start=1)}

    def write_archives(self, sources, payload, *, extra=False, compiler=None):
        files = {candidate.SOURCES: sources, candidate.PAYLOAD: payload}
        if compiler is not None:
            files[candidate.COMPILER] = compiler
        for key, contents in files.items():
            path = self.archives / self.rows[key]['archive']
            with zipfile.ZipFile(path, 'w') as archive:
                for name in dict.fromkeys((*candidate.MEMBERS[key], *contents)):
                    archive.writestr(name, contents.get(name, b'test data'))
                if extra and key == candidate.PAYLOAD:
                    archive.writestr('../unexpected', b'other')
            self.rows[key]['sha256'] = candidate.digest(path)
        self.verified.write_text(json.dumps({key: self.rows[key] for key in files}))

    def test_compiler_requires_its_own_record_in_the_same_run(self):
        self.write_archives({}, {})
        self.assertEqual(set(candidate.paired_archives(self.verified, REVISION)), {candidate.SOURCES, candidate.PAYLOAD})
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        for change in (dict(id=1), dict(id=2), dict(run=28)):
            records = {**self.rows, candidate.COMPILER: {**self.rows[candidate.COMPILER], **change}}
            self.verified.write_text(json.dumps(records))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'distinct archives'):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        self.assertFalse(self.output.exists())

    def compiler_inputs(self):
        compiler = {name: name.encode() for name in candidate.MEMBERS[candidate.COMPILER]}
        self.assertEqual(len(compiler), 9)
        payload = {name: compiler[name] for name in candidate.MESSAGES}
        sources = {}
        for role, names in candidate.COMPILER_FILES.items():
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as archive:
                for name in names:
                    archive.writestr(name, compiler[f'prototype-{role}/{name}'])
            sources[role + '.zip'] = buf.getvalue()
        return sources, payload, compiler

    def test_all_nine_compiler_files_must_match_before_accepting_the_kit(self):
        sources, payload, compiler = self.compiler_inputs()
        for name in compiler:
            self.write_archives(sources, payload, compiler={**compiler, name: b'changed'})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different compiler file'):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            self.assertEqual(list(self.output.iterdir()), [])
        self.write_archives(sources, payload, compiler=compiler)
        with patch.object(candidate, 'check_package', return_value={}) as package:
            report = candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        package.assert_called_once()
        self.assertEqual(report['archives'], self.rows)
        self.assertFalse(report['nativeBuilt'])
        self.assertFalse((self.output / 'compiler').exists())

    def test_native_guard_is_an_exact_pair_in_both_archives(self):
        sources, payload, compiler = self.compiler_inputs()
        guard = {'process-guard/process-guard.dll': b'guard', 'process-guard/compiler.json': b'receipt'}
        for name in guard:
            for side in (payload, compiler):
                with self.subTest(name=name, side='payload' if side is payload else 'compiler'), \
                        patch.dict(side, {name: guard[name]}), self.assertRaisesRegex(ValueError, 'ZIP members'):
                    self.write_archives(sources, payload, compiler=compiler)
                    candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            self.write_archives(sources, {**payload, **guard}, compiler={**compiler, **guard, name: b'changed'})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different compiler file'):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        for side in (payload, compiler):
            with patch.dict(side, guard), self.assertRaisesRegex(ValueError, 'guard'):
                self.write_archives(sources, payload, compiler=compiler)
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        self.assertEqual(list(self.output.iterdir()), [])
        self.write_archives(sources, {**payload, **guard}, compiler={**compiler, **guard})
        for verify in (True, False):
            output = self.output / str(verify)
            with patch.object(candidate, 'check_package', return_value={}):
                candidate.restore(self.verified, REVISION, output, verify_compiler=verify)
            for name, data in guard.items():
                self.assertEqual((output / 'payload' / name).read_bytes(), data)
                self.assertFalse((output / 'isolated' / name).exists())

    def test_artifacts_require_one_run_distinct_ids_and_an_exact_revision(self):
        for changed in (dict(id=1), dict(run=28), dict(archive='windows-payload-x64-wrong.zip')):
            rows = {**self.rows, candidate.PAYLOAD: {**self.rows[candidate.PAYLOAD], **changed}}
            self.verified.write_text(json.dumps(rows))
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                candidate.paired_archives(self.verified, REVISION)
            self.assertFalse(self.output.exists())

    def compiler_download(self, *, omit=(), kit=False, omit_kit=(), changed=None, payload_texts=()):
        self.workflow.return_value = b'python3 -IB tools/rust-qa/prototype/offline/candidate_binaries.py applications '
        sources, payload, compiler = self.compiler_inputs()
        guard = {name: name.encode() for name in candidate.GUARD}
        attachments = {name: name.encode() for name in candidate.COMPILER_NOTICES}
        payload.update({name: attachments[name] for name in payload_texts})
        if kit:
            self.workflow.return_value += b'\ncp artifacts/compiled/third-party-notices.zip artifacts/'
            sources[candidate.TAR] = b'synthetic sources'
            sources['SHA256SUMS'] = ''.join(
                f'{hashlib.sha256(sources[name]).hexdigest()}  {name}\n'
                for name in (candidate.TAR, 'desktop.zip', 'worker.zip')).encode()
            sources.update({name: data for name, data in attachments.items() if name not in omit_kit})
            if changed:
                sources[changed] = b'changed'
            inputs = {role: dict(digest='sha256:' + hashlib.sha256(sources[role + '.zip']).hexdigest())
                      for role in candidate.COMPILER_FILES}
            payload['windows-package.json'] = json.dumps(dict(revision=REVISION, compilerInputs=inputs)).encode()
        extras = {key: value for key, value in (guard | attachments).items() if key not in omit}
        self.write_archives(sources, payload | guard, compiler=compiler | extras)
        self.rows[PROJECT] = dict(archive=f'{PROJECT}-{REVISION}.zip', sha256='d' * 64, id=4, run=27)
        self.verified.write_text(json.dumps(self.rows))

    def test_require_the_two_payload_texts_but_keep_them_out_of_the_replay(self):
        marker = b'\ncandidate_binaries.py payload '
        with (patch('candidate_binaries.check_compiler'), patch('candidate_binaries.check_kit'),
              patch.object(candidate, 'check_package', return_value={}) as package):
            for name in candidate.PAYLOAD_TEXTS:
                self.compiler_download(kit=True, payload_texts=(name,))
                self.workflow.return_value += marker
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'ZIP members'):
                    candidate.restore(self.verified, REVISION, self.output)
            self.compiler_download(kit=True, payload_texts=candidate.PAYLOAD_TEXTS)
            with self.assertRaisesRegex(ValueError, 'ZIP members'):
                candidate.restore(self.verified, REVISION, self.output)
            package.assert_not_called()
            self.workflow.return_value += marker
            candidate.restore(self.verified, REVISION, self.output)
        for name in candidate.PAYLOAD_TEXTS:
            self.assertFalse((self.output / 'payload' / name).exists())

    def test_check_new_compiler_download_before_unpacking_and_keep_side_files_out_of_replay(self):
        self.compiler_download()
        with patch('candidate_binaries.check_compiler', side_effect=ValueError('bad source')), \
                patch.object(candidate, 'unpack_zip') as unpack, self.assertRaisesRegex(ValueError, 'bad source'):
            candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        unpack.assert_not_called()
        self.assertFalse(self.output.exists())
        with (patch('candidate_binaries.check_compiler') as check,
              patch.object(candidate, 'check_package', return_value={})):
            report = candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
        check.assert_called_once_with(self.archives, self.rows, REVISION, 'x64')
        self.assertEqual(report['archives'], self.rows)
        for name in candidate.COMPILER_NOTICES:
            self.assertFalse(list(self.output.rglob(name)))

    def test_new_compiler_requires_the_matching_project_record(self):
        self.compiler_download()
        for change in (None, dict(id=1), dict(run=28), dict(archive='other.zip')):
            rows = dict(self.rows)
            if change is None:
                del rows[PROJECT]
            else:
                rows[PROJECT] = rows[PROJECT] | change
            self.verified.write_text(json.dumps(rows))
            with self.subTest(change=change), self.assertRaises(ValueError):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            self.assertFalse(self.output.exists())

    def test_historical_kit_without_notices_still_works_with_just_the_pair(self):
        self.compiler_download()
        pair = {key: self.rows[key] for key in (candidate.SOURCES, candidate.PAYLOAD)}
        self.verified.write_text(json.dumps(pair))
        with patch.object(candidate, 'check_package', return_value={}):
            report = candidate.restore(self.verified, REVISION, self.output)
        self.workflow.assert_called_once_with(REVISION)
        self.assertEqual(report['archives'], pair)

    def test_kit_notices_force_both_checks_even_without_the_compiler_flag(self):
        self.compiler_download(kit=True)
        with (patch('candidate_binaries.check_compiler') as compiler,
              patch('candidate_binaries.check_kit', side_effect=ValueError('bad kit notice')) as kit,
              patch.object(candidate, 'unpack_zip') as unpack, self.assertRaisesRegex(ValueError, 'bad kit notice')):
            candidate.restore(self.verified, REVISION, self.output)
        compiler.assert_called_once_with(self.archives, self.rows, REVISION, 'x64')
        kit.assert_called_once_with(self.archives, self.rows, REVISION)
        unpack.assert_not_called()
        self.assertFalse(self.output.exists())
        with (patch('candidate_binaries.check_compiler'), patch.object(candidate, 'check_package', return_value={}),
              patch.object(candidate, 'check_compiler', wraps=candidate.check_compiler) as local):
            report = candidate.restore(self.verified, REVISION, self.output)
        local.assert_called_once()
        self.assertEqual(report['archives'], self.rows)
        inputs = self.output / 'isolated'
        self.assertEqual({p.name for p in inputs.iterdir()}, set(candidate.MEMBERS[candidate.SOURCES]))
        self.assertEqual((inputs / 'SHA256SUMS').read_bytes(), ''.join(
            f'{candidate.digest(inputs / name)}  {name}\n'
            for name in (candidate.TAR, 'desktop.zip', 'worker.zip')).encode())

    def test_kit_notices_require_the_project_and_compiler_receipts(self):
        self.compiler_download(kit=True)
        for missing in (PROJECT, candidate.COMPILER):
            self.verified.write_text(json.dumps({k: v for k, v in self.rows.items() if k != missing}))
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, 'Missing required'):
                candidate.restore(self.verified, REVISION, self.output)
            self.assertFalse(self.output.exists())

    def test_kit_notices_must_match_compiler_even_with_a_new_zip_digest(self):
        with patch('candidate_binaries.check_compiler'), patch.object(candidate, 'unpack_zip') as unpack:
            for name in candidate.COMPILER_NOTICES:
                self.compiler_download(kit=True, changed=name)
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'source kit notices'):
                    candidate.restore(self.verified, REVISION, self.output)
            unpack.assert_not_called()

    def test_kit_layout_cannot_be_downgraded_or_applied_to_an_older_revision(self):
        with (patch('candidate_binaries.check_compiler'), patch('candidate_binaries.check_kit'),
              patch.object(candidate, 'check_package') as package):
            for name in candidate.COMPILER_NOTICES:
                self.compiler_download(kit=True, omit_kit=(name,))
                with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'ZIP members'):
                    candidate.restore(self.verified, REVISION, self.output)
            self.compiler_download(kit=True)
            self.workflow.return_value = b'candidate_binaries.py applications'
            with self.assertRaisesRegex(ValueError, 'ZIP members'):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            package.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_compiler_layout_follows_workflow_even_with_matching_archive_digests(self):
        with patch('candidate_binaries.check_compiler'), patch.object(candidate, 'check_package') as package:
            for name in (*candidate.COMPILER_NOTICES, *candidate.GUARD):
                self.compiler_download(omit=(name,))
                with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'ZIP members'):
                    candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            self.compiler_download()
            self.workflow.return_value = b'old workflow'
            with self.assertRaisesRegex(ValueError, 'ZIP members'):
                candidate.restore(self.verified, REVISION, self.output, verify_compiler=True)
            package.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_replaced_outer_archive_and_unexpected_member_never_reach_the_kit(self):
        self.write_archives({}, {})
        (self.archives / self.rows[candidate.PAYLOAD]['archive']).write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'ZIP digest'):
            candidate.restore(self.verified, REVISION, self.output)
        self.write_archives({}, {}, extra=True)
        with self.assertRaisesRegex(ValueError, 'ZIP members'):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def source_pair(self, entries):
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode='w:') as archive:
            for name, data in entries:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        files = {candidate.TAR: tar.getvalue(), 'desktop.zip': b'editor', 'worker.zip': b'worker'}
        files['SHA256SUMS'] = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                                      for name, data in files.items()).encode()
        return files

    def test_changed_compiler_archive_is_refused_even_when_outer_digest_matches(self):
        inputs = self.source_pair([])
        inputs['worker.zip'] = b'changed'
        self.write_archives(inputs, {})
        with self.assertRaisesRegex(ValueError, 'SHA256SUMS'):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_self_consistent_kit_cannot_change_the_replay_code_or_substitute_the_receipt(self):
        def checksum(data):
            return hashlib.sha256(data).hexdigest()

        entries = [('replay.py', b'kit code'), ('reference/portable-package.json', b'other receipt')]
        manifest = dict(revision=REVISION, target='x86_64-pc-windows-msvc',
                        files={name: checksum(data) for name, data in entries},
                        compilerArchives=dict(package=checksum(b'test data'), desktop=checksum(b'editor'),
                                              worker=checksum(b'worker')))
        self.write_archives(self.source_pair(entries + [('kit.json', json.dumps(manifest).encode())]), {})
        for original, message in [(b'reviewed code', 'replay script'), (b'kit code', 'package receipts')]:
            with (self.subTest(original=original), patch.object(candidate.subprocess, 'check_output', return_value=original),
                  self.assertRaisesRegex(ValueError, message)):
                candidate.restore(self.verified, REVISION, self.output)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_unexpected_or_duplicate_kit_paths_cannot_replace_the_replay_script(self):
        for bad in ('../escape', 'C:/other', 'folder\\entry', 'replay.py'):
            inputs = self.source_pair([('replay.py', b'original'), (bad, b'other')])
            self.write_archives(inputs, {})
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'Unexpected source kit entry'):
                candidate.restore(self.verified, REVISION, self.output)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_fresh_output_is_required_even_for_identical_inputs(self):
        self.write_archives({}, {})
        prior = self.output / 'isolated'
        prior.mkdir(parents=True)
        (prior / 'saved').write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual((prior / 'saved').read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
