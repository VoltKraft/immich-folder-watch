"""Synthetic run 1 controls without a historical checkout or saved artifact."""
from io import BytesIO
import json
from pathlib import Path
import runpy
import tarfile
import unittest
from unittest.mock import patch


audit = runpy.run_path(str(Path(__file__).with_name('candidate_first.py')))
sha = audit['sha']
reviewed = audit['REVIEWED'] + 'fixture.crate'
cargo = audit['CARGO'] + 'fixture.crate'


def tape(rows, mode='w'):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode=mode) as archive:
        for name, data in rows:
            entry = tarfile.TarInfo(name)
            if data is None:
                entry.type = tarfile.SYMTYPE
                entry.linkname = reviewed
            else:
                entry.size = len(data)
            archive.addfile(entry, BytesIO(data or b''))
    stream.seek(0)
    return stream


class RunOne(unittest.TestCase):
    def test_expected_duplicates_and_cargo_only(self):
        pins = {reviewed: sha(b'one'), reviewed + '2': sha(b'two')}
        rows = [(reviewed, b'one'), (cargo, b'one'), (cargo + '2', b'two')]
        self.assertEqual(audit['cached'](tape(rows), pins), dict(files=3, inputs=2, duplicated=1, cargoOnly=1))

    def test_product_comparison_counts_both_caches_and_requires_matching_bytes(self):
        crate = 'windows_x86_64_msvc-0.52.6.crate'
        key = audit['REVIEWED'] + crate
        pins = {key: sha(b'one')}
        rows = [(key, b'one'), (audit['CARGO'] + crate, b'one')]
        self.assertEqual(audit['cached'](tape(rows), pins, pins)['sharedCrateCopies'], {crate: 2})
        for product in ({}, {key: sha(b'other')}):
            with self.assertRaisesRegex(ValueError, 'Different product input'):
                audit['cached'](tape(rows), pins, product)

    def test_reject_changed_second_copy(self):
        with self.assertRaisesRegex(ValueError, 'Different cache'):
            audit['cached'](tape([(reviewed, b'ok'), (cargo, b'changed')]), {reviewed: sha(b'ok')})

    def test_reject_absent_repeated_misplaced_or_linked_inputs(self):
        for rows in ([], [(cargo, b'ok')] * 2, [('other/fixture.crate', b'ok')], [(cargo, None)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                audit['cached'](tape(rows), {reviewed: sha(b'ok')})

    def test_outer_pin_before_reading_zip(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected run 1 ZIP'):
            audit['verify'](Path(__file__))

    def test_pack_comparison(self):
        project = audit['project']
        with (patch.dict(project.__globals__, git=lambda *args: b'blob\nblob\n' if args[0] == 'ls-tree' else b'tree'),
              patch.object(audit['subprocess'], 'check_output', return_value=b'expected') as pack):
            self.assertEqual(project(b'expected'), 3)
            objects = sorted((audit['REVISION'].encode(), b'blob', b'tree'))
            self.assertEqual(pack.call_args.kwargs['input'], b'\n'.join(objects) + b'\n')
            with self.assertRaisesRegex(ValueError, 'Git pack'):
                project(b'wrong')

    def test_portable_binding(self):
        revision = audit['REVISION']
        executables = ('immich-folder-watch', 'immich-folder-watch-worker')
        data = {k: k.encode() for k in (*executables, 'README.md', 'LICENSE', 'third-party-notices.zip')}
        data['REVISION.txt'] = (revision + '\n').encode()
        data['compiler.json'] = json.dumps(dict(revision=revision, target='aarch64-unknown-linux-gnu',
                                               gitArchiveSha256=sha(b'git archive'),
                                               executables={k: dict(sha256=sha(data[k])) for k in executables})).encode()
        files = {k: sha(v) for k, v in data.items() if k != 'README.md'}
        files.update(desktop='a', svg='b', png='c')
        data['SHA256SUMS'] = ''.join(f'{sha(v)}  {k}\n' for k, v in sorted(data.items())).encode()
        portable = audit['portable']

        def compare():
            rows = [('immich-folder-watch-linux-arm64/' + k, v) for k, v in data.items()]
            return portable(tape(rows, 'w:gz'), dict(files=files))

        with patch.dict(portable.__globals__, git=lambda *args: b'git archive'):
            self.assertEqual(compare(), sha(b'git archive'))
            files['immich-folder-watch'] = 'changed'
            with self.assertRaisesRegex(ValueError, 'Flatpak'):
                compare()
            data['LICENSE'] = b'changed'
            with self.assertRaisesRegex(ValueError, 'portable checksums'):
                compare()


if __name__ == '__main__':
    unittest.main()
