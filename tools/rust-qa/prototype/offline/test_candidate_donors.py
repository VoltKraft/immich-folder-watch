"""Small in-memory donor kits for missing-source comparisons."""
from io import BytesIO
from pathlib import Path
import runpy
import tarfile
import unittest
from zipfile import ZipFile


audit = runpy.run_path(str(Path(__file__).with_name('candidate_donors.py')))
sha = audit['sha']
REVISION = 'a' * 40


def kit(entries):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name, body in entries:
            member = tarfile.TarInfo(name)
            member.size = len(body)
            archive.addfile(member, BytesIO(body))
    return stream.getvalue()


def transfer(entries):
    source = BytesIO()
    with ZipFile(source, 'w') as z:
        z.writestr('windows-x64-sources.tar', kit(entries))
    raw = source.getvalue()
    outer = BytesIO()
    with ZipFile(outer, 'w') as z:
        z.writestr(f'archives/windows-x64-sources-{REVISION}.zip', raw)
    return outer, dict(bytes=len(raw), digest='sha256:' + sha(raw))


class DonorTests(unittest.TestCase):
    def test_only_external_inputs_can_fill_the_cache(self):
        outer, entry = transfer([('inputs/registry/sample.crate', b'one'), ('project.pack', b'two')])
        audit['check_cache'](outer, REVISION, entry, {'registry/sample.crate': sha(b'one')})

    def test_unrelated_zip_digest_cannot_authenticate_identical_input_names(self):
        outer, entry = transfer([('inputs/X', b'one')])
        entry['digest'] = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(ValueError, 'digest'):
            audit['check_cache'](outer, REVISION, entry, {'X': sha(b'one')})

    def test_missing_extra_or_changed_inputs_fail(self):
        for expected in ({}, {'X': sha(b'changed')}, {'X': sha(b'one'), 'Y': sha(b'two')}):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, 'external input'):
                outer, entry = transfer([('inputs/X', b'one')])
                audit['check_cache'](outer, REVISION, entry, expected)

    def test_duplicate_input_paths_fail_even_when_the_bytes_match(self):
        stream = BytesIO(kit([('inputs/X', b'one'), ('inputs/X', b'one')]))
        with self.assertRaisesRegex(ValueError, 'duplicate cache'):
            audit['read_inputs'](stream)

    def test_projected_and_obsolete_entries_are_distinct(self):
        observed = audit['difference']({'libc': 'upstream', 'zbus': 'old'}, {'libc': 'projected', 'new': 'pin'})
        self.assertEqual(observed, dict(missing=['new'], changed=['libc'], unused=['zbus']))


if __name__ == '__main__':
    unittest.main()
