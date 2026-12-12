import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from native_link import PROGRAMS, original
from rebuild import ARCHIVE, TARGET, digest
from native_link_map import archive_member, extraction_records, hash_members, member_names, retained_sections


class LinkEvidenceTests(unittest.TestCase):
    def test_receipt_and_program_bytes_are_checked_inside_the_selected_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit, build = root / 'kit', root / 'build'
            package = build / 'linux-x64'
            kit.mkdir()
            package.mkdir(parents=True)
            revision = 'test'
            (package / 'compiler.json').write_text(json.dumps({'revision': revision}))
            for _, name in PROGRAMS.values():
                (package / name).write_bytes(name.encode())
            hashes = {}
            with tarfile.open(package / ARCHIVE, 'w:gz') as archive:
                for file in sorted(package.iterdir()):
                    if file.name == ARCHIVE:
                        continue
                    hashes[file.name] = digest(file)
                    archive.add(file, arcname=ARCHIVE.removesuffix('.tar.gz') + '/' + file.name)
            sha = digest(package / ARCHIVE)
            verified = dict(revision=revision, changedMembers=[], archiveSha256=sha)
            manifest = dict(revision=revision, linuxArchiveSha256=sha, target=TARGET, packageMembers=hashes)
            (build / 'result.json').write_text(json.dumps(verified))
            (kit / 'kit.json').write_text(json.dumps(manifest))
            self.assertEqual(original(build, kit, sha)[0], manifest)
            name = PROGRAMS['worker'][1]
            (package / name).write_bytes(b'another ELF')
            hashes[name] = digest(package / name)
            (kit / 'kit.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Different portable program'):
                original(build, kit, sha)

    def test_map_counts_retained_input_sections_and_text_bytes(self):
        rows = ['VMA LMA Size Align Out In Symbol',
                '10 10 5 1 .text',
                '10 10 5 1         a.rlib(start.o):(.text.foo)',
                '10 10 5 1                 foo',
                '15 15 1 1 .data',
                '15 15 1 1         a.rlib(start.o):(.data.store)',
                '16 16 1 1         <internal>:(.data)']
        values = retained_sections(iter(rows))
        self.assertEqual(values['a.rlib(start.o)'], dict(sections=2, textSections=1, textBytes=5))
        self.assertEqual(values['<internal>'], dict(sections=1))
        with self.assertRaises(ValueError):
            retained_sections(iter([rows[0], '10 10 5 1         a.rlib(start.o):(.text.foo)']))

    def test_extractions_include_unused_archives_and_require_consistent_stats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'why-extract.tsv').write_text('reference\textracted\tsymbol\nmain.o\t/usr/lib/x.a(foo.o)\tfoo\n')
            stats = root / 'archive-stats.tsv'
            stats.write_text('members\textracted\tarchive\n2\t1\tusr/lib/x.a\n0\t0\tunused.a\n0\t0\tunused.a\n')
            sizes, selected = extraction_records(root)
            self.assertEqual(sizes, {'usr/lib/x.a': 2, 'unused.a': 0})
            self.assertEqual(selected, {'usr/lib/x.a': {'foo.o'}, 'unused.a': set()})
            stats.write_text('members\textracted\tarchive\n2\t0\tusr/lib/x.a\n')
            with self.assertRaises(ValueError):
                extraction_records(root)
        with self.assertRaises(ValueError):
            archive_member('standalone.o')

    def test_hash_exact_archive_member_and_reject_duplicate_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'member.o').write_bytes(b'actual archive input')
            archive = path / 'test.a'
            subprocess.run(['ar', 'rc', archive, 'member.o'], cwd=path, check=True)
            selected = {'member.o'}
            expected = hashlib.sha256(b'actual archive input').hexdigest()
            self.assertEqual(hash_members(archive, member_names(archive), selected), {'member.o': expected})
            subprocess.run(['ar', 'q', archive, 'member.o'], cwd=path, check=True)
            with self.assertRaises(ValueError):
                hash_members(archive, member_names(archive), selected)


if __name__ == '__main__':
    unittest.main()
