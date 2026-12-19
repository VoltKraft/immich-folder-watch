"""Source attribution tests use synthetic files and cc-rs records only."""
from pathlib import Path
import tempfile
import unittest

import worker_native_sources as native


class WorkerObjects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / 'src'
        self.out = self.root / 'out'
        self.source.mkdir()
        self.out.mkdir()
        (self.source / 'unit.c').write_bytes(b'input')
        (self.out / 'unit.o').write_bytes(b'native object')
        self.obj = native.sha(self.out / 'unit.o')
        self.row = dict(candidate='unit.c', candidateSha256=native.sha(self.source / 'unit.c'),
                        exactObject=False, memberSha256=self.obj)
        self.members = [dict(name='unit.o', sha256=self.obj)]

    def test_require_unique_command_with_source_and_output_in_checked_directories(self):
        def parse(lines):
            return native.commands(lines, Path('/clang'), self.source, self.out)
        line = f'running: "/clang" "-o" "{self.out}/unit.o" "-c" "unit.c"'
        self.assertEqual(parse(line), {'unit.o': 'unit.c'})
        self.assertEqual(parse(line.replace('/clang', '/other')), {})
        for bad in (line + '\n' + line, line.replace('unit.c', '../other.c'),
                    line.replace(str(self.out), '/other')):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_compiled_member_must_match_log_output_and_archive(self):
        def check(logs, members):
            return native.identify(self.row, 'unit.o', self.source, self.out, logs, members)
        log = {'unit.o': 'unit.c'}
        self.assertEqual(check(log, self.members)['sourceIdentity'], 'compiled')
        for logs, members in (({}, self.members), (log, self.members * 2), (log, [])):
            with self.assertRaises(ValueError):
                check(logs, members)
        (self.out / 'unit.o').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'object'):
            check(log, self.members)

    def test_direct_member_is_a_crate_input(self):
        (self.source / 'unit.o').write_bytes(b'native object')
        row = dict(self.row, candidate='unit.o', candidateSha256=self.obj, exactObject=True)
        args = row, 'unit.o', self.source, self.out
        self.assertEqual(native.identify(*args, {}, self.members)['sourceIdentity'], 'crate-object')
        with self.assertRaisesRegex(ValueError, 'prebuilt'):
            native.identify(*args, {'unit.o': 'unit.c'}, self.members)

    def test_new_link_preserves_member_set_but_can_change_debug_paths(self):
        image = dict(object='unit.o', library='libtest.rlib', objectSha256='new')
        expected = {'unit.o': self.row}
        self.assertEqual(native.retained([image], expected)['unit.o']['memberSha256'], 'new')
        self.assertEqual(self.row['memberSha256'], self.obj)
        for actual in ([], [image, image], [dict(image, object='other.o')]):
            with self.assertRaisesRegex(ValueError, 'member set'):
                native.retained(actual, expected)

    def test_private_stage_never_replaces_existing_directory(self):
        with self.assertRaises(FileExistsError):
            with native.private(self.source):
                self.fail('unexpected reuse')
        self.assertTrue((self.source / 'unit.c').is_file())


if __name__ == '__main__':
    unittest.main()
