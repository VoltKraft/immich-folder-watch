"""SQLite/ring evidence contracts. The full historical comparison needs retained private inputs."""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import compact_link_control
import linked_objects as objects


ARTIFACTS = Path(__file__).resolve().parents[4]/'artifacts/rust'
CONTROL = ARTIFACTS/'prototype/9b4e8e5/offline'
ARCHIVE_SHA256 = '6ab57cd429b3ceeae9a169b796498a4afee2624f9fe035591a31fa60bc723644'
INDEX_SHA256 = 'e4dbc08218c6185062feae749af5b7f2168f2cf8766bca3c4edf80a4a2d32f66'


class TextTests(unittest.TestCase):
    def test_only_displacement_changes_and_specific_relaxation(self):
        before = bytes.fromhex('48 8b 05 00 00 00 00 c3')
        after = bytes.fromhex('48 8d 05 ff fe fd fc c3')
        result = objects.compare_text(before, after, [(3, 42)])
        self.assertEqual((result['identicalBytes'], result['relocationBytes'], result['movToLea']), (3, 4, 1))
        for kind in (2, 4, 9):
            with self.assertRaisesRegex(ValueError, 'Text bytes differ'):
                objects.compare_text(before, after, [(3, kind)])
            self.assertEqual(objects.compare_text(before, before[:3]+after[3:], [(3, kind)])['identicalBytes'], 4)
        for i in (0, 1, 2, 7):
            changed = bytearray(after)
            changed[i] ^= 1
            with self.assertRaises(ValueError):
                objects.compare_text(before, changed, [(3, 42)])
        with self.assertRaisesRegex(ValueError, 'REX_GOTPCRELX'):
            objects.compare_text(b'\x90'+before[1:], b'\x90'+after[1:], [(3, 42)])

    def test_unsupported_and_overlapping_relocations(self):
        for entries in [[(3, 1)], [(1, 2), (4, 2)], [(-1, 4)], [(5, 9)]]:
            with self.assertRaisesRegex(ValueError, 'relocation'):
                objects.compare_text(bytes(8), bytes(8), entries)

    def test_mapped_section_name_size_address_and_index_totals(self):
        lines = ['VMA LMA Size Align Out In Symbol', '20 20 3 1 .text',
                 '20 20 3 1         /build/lib.rlib(a.o):(.text.foo)',
                 '20 20 3 1                 foo', '23 23 1 1 .data',
                 '23 23 1 1         /build/lib.rlib(a.o):(.data)']
        names = objects.text_map(iter(lines))
        mapped = names['build/lib.rlib(a.o)']
        self.assertEqual(mapped, [('.text.foo', 32, 3)])
        totals = dict(textBytes=3, textSections=1)
        with patch.object(objects, 'elf_sections', return_value=[(1, '.text.foo', 0, b'ABC', None)]):
            self.assertEqual(objects.verify_code(b'', mapped, totals, b'ABC', 32)['identicalBytes'], 3)
            for bad in [mapped*2, [('.text.foo', 31, 3)], [('.text.foo', 32, 2)], [('.text.bar', 32, 3)]]:
                with self.assertRaises(ValueError):
                    objects.verify_code(b'', bad, totals, b'ABC', 32)
            with self.assertRaisesRegex(ValueError, 'accounting'):
                objects.verify_code(b'', mapped, {}, b'ABC', 32)


class SourceTests(unittest.TestCase):
    def test_ring_unit_must_identify_reviewed_source_in_original_root(self):
        compiler = dict(revision='a'*40, sources=dict(workerRegistry='b'*64))
        vendor = Path('/project/artifacts/rust/workspace-sources')/('b'*64)/'vendor/ring-0.17.14'
        files = {'crypto/source.c': 'sha'}
        for hosted in (True, False):
            roots = objects.source_roots(compiler, vendor, hosted)
            if hosted:
                self.assertIn(Path('/project/rust/..')/vendor.relative_to('/project'), roots)
            else:
                self.assertEqual(roots, {Path('/worker-registry/ring-0.17.14')})
            for root in roots | {Path('/unrelated')}:
                line = f'(DW_TAG_compile_unit)\n DW_AT_name : (string) {root}/crypto/source.c'
                info = line.replace('(string)', '(indirect line string, offset: 0x123):')
                with patch.object(objects.subprocess, 'check_output', return_value=info):
                    def inspect():
                        return objects.object_source(Path('abc-source.o'), 'ring', vendor, files, b'', roots)
                    if root in roots:
                        self.assertEqual(inspect(), dict(kind='DWARF', path='crypto/source.c', sha256='sha'))
                    else:
                        with self.assertRaisesRegex(ValueError, 'root'):
                            inspect()

    def test_sqlite_source_id_must_match_object_and_worker(self):
        with tempfile.TemporaryDirectory() as name:
            vendor = Path(name)
            source = vendor/'sqlite3.c'
            source.write_bytes(b'#define SQLITE_SOURCE_ID "example-identifier"')
            obj = vendor/'abc-sqlite3.o'
            obj.write_bytes(b'example-identifier')
            symbols = ' 1: 000000 0 FILE LOCAL DEFAULT ABS sqlite3.c\n'

            def inspect(worker):
                return objects.object_source(obj, 'libsqlite3-sys', vendor, {'sqlite3.c': 'sha'}, worker, set())
            with patch.object(objects.subprocess, 'check_output', return_value=symbols):
                self.assertEqual(inspect(obj.read_bytes())['sourceId'], 'example-identifier')
                with self.assertRaisesRegex(ValueError, 'ID mismatch'):
                    inspect(b'other ID')
                obj.write_bytes(b'not the amalgamation')
                with self.assertRaisesRegex(ValueError, 'ID mismatch'):
                    inspect(b'example-identifier')
            with patch.object(objects.subprocess, 'check_output', return_value=symbols*2):
                with self.assertRaisesRegex(ValueError, 'STT_FILE'):
                    inspect(b'example-identifier')

    def test_link_input_must_match_local_rlib_in_both_layouts(self):
        with tempfile.TemporaryDirectory() as name:
            target = Path(name)
            rlib = target/'native.rlib'
            rlib.write_bytes(b'actual')
            for root in (Path('/build'), target):
                key = str(root/'native.rlib').lstrip('/')
                for contents in (b'actual', b'other!'):
                    with tarfile.open(fileobj=io.BytesIO(), mode='w') as archive:
                        item = tarfile.TarInfo('final-link/'+key)
                        item.size = len(contents)
                        archive.addfile(item, io.BytesIO(contents))
                        data = archive.fileobj
                    data.seek(0)
                    info = dict(sha256=objects.file_hash(rlib))
                    with tarfile.open(fileobj=data, mode='r:') as archive:
                        if contents == b'actual':
                            self.assertEqual(objects.linked_archive(archive, target, root, key, info), rlib)
                        else:
                            with self.assertRaisesRegex(ValueError, 'Rlib mismatch'):
                                objects.linked_archive(archive, target, root, key, info)

    def test_evidence_digest_is_checked_before_parsing(self):
        with tempfile.TemporaryDirectory() as name:
            evidence = Path(name)
            (evidence/'object-index.json').write_bytes(b'bad input')
            with self.assertRaisesRegex(ValueError, 'Hash mismatch'):
                objects.verify(evidence, evidence, ARCHIVE_SHA256, INDEX_SHA256)

    def test_native_archive_order_and_separate_test_member_are_pinned(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as name:
            root = Path(name)
            first, second, test = [f'0123456789abcdef-{label}.o' for label in ('first', 'second', 'test')]
            for member in (first, second, test):
                (root/member).write_bytes(member.encode())

            def archive(filename, *members):
                subprocess.run(['ar', 'crsD', filename, *members], cwd=root, check=True)
                return root/filename

            groups = [dict(path='out/core.a', archiveMemberCount=2, sha256=objects.file_hash(
                          archive('core.a', first, second))),
                      dict(path='out/test.a', archiveMemberCount=1, sha256=objects.file_hash(
                          archive('test.a', test)))]
            library = archive('worker.rlib', first, second, test)
            compact_link_control.rebuild_archives(library, groups, root/'recovered')
            self.assertEqual((root/'recovered/out/test.a').read_bytes(), (root/'test.a').read_bytes())
            wrong = archive('reordered.rlib', second, first, test)
            with self.assertRaisesRegex(ValueError, 'Hash mismatch for core.a'):
                compact_link_control.rebuild_archives(wrong, groups, root/'reordered')
            with self.assertRaisesRegex(ValueError, 'Unexpected native members'):
                compact_link_control.rebuild_archives(library, groups[:1], root/'missing')


@unittest.skipUnless((CONTROL/'final-native-link/object-index.json').is_file(),
                     'Requires retained private Linux x64 build and final link at 9b4e8e5')
class HistoricalControl(unittest.TestCase):
    def test_exact_9b4e8e5_worker(self):
        if (CONTROL/'build/cargo-target/worker'/objects.TARGET/'release/build').is_dir():
            result = objects.verify(CONTROL/'build', CONTROL/'final-native-link', ARCHIVE_SHA256, INDEX_SHA256)
        else:
            result = compact_link_control.verify(CONTROL, ARTIFACTS, ARCHIVE_SHA256, INDEX_SHA256)
        self.assertEqual(result['revision'], '9b4e8e5d23a86ac45a86b7da9bbf857dcb5aad98')
        sqlite = result['packages']['libsqlite3-sys']['libraries']['static=sqlite3']['totals']
        ring = result['packages']['ring']['libraries']
        core = ring['static=ring_core_0_17_14_']['totals']
        self.assertEqual((sqlite['textSections'], sqlite['textBytes'], sqlite['movToLea']), (1875, 1618183, 25))
        self.assertEqual((core['textSections'], core['textBytes'], core['movToLea']), (90, 259456, 14))
        self.assertEqual((core['objects'], core['extracted'], core['withText']), (29, 27, 26))
        self.assertEqual(ring['static=ring_core_0_17_14__test']['totals'].get('extracted', 0), 0)
        data = (json.dumps(result, sort_keys=True, indent=2)+'\n').encode()
        self.assertEqual(objects.sha(data), '84ab1008d99ced0556b5daa7fd56c22f9914542c9b2a6859041594fbf3c0b6cc')


if __name__ == '__main__':
    unittest.main()
