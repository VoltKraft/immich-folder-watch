"""Small offline controls for the Fiat instruction and attribution checks."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import fiat_sources as audit


class InstructionTests(unittest.TestCase):
    def setUp(self):
        self.code = bytes.fromhex('55 c3')
        self.original = ['push rbp', 'ret']
        self.dump = ' 0:\t55 \tpush rbp\n 1:\tc3 \tret\n'

    def test_objdump_reads_selected_range(self):
        self.assertEqual(audit.match(self.code, self.original, audit.disassemble(self.code)), 2)

    def test_expected_syntax_and_changed_operands(self):
        for left, right in [('_CET_ENDBR', 'endbr64'), ('setc al', 'setb al'),
                            ('mov rdx, -0x2', 'mov rdx,0xfffffffffffffffe'),
                            ('mov rdx,[rdi+0x0]', 'mov rdx,QWORD PTR [rdi]'),
                            ('lea r8, [rax+rdx]', 'lea r8,[rax+rdx*1]')]:
            self.assertEqual(audit.canonical(left), audit.canonical(right))
        for value in ('mov rcx,[rdi]', 'mov rdx,DWORD PTR [rdi]', 'mov rdx,[rdi+0x8]', 'lea rdx,[rdi]'):
            self.assertNotEqual(audit.canonical('mov rdx,[rdi]'), audit.canonical(value))

    def test_rejects_gaps_omissions_extra_bytes_and_different_register(self):
        self.assertEqual(audit.match(self.code, self.original, self.dump), 2)
        for value in (self.dump.replace('1:', '2:'), self.dump.replace('c3', 'c2'),
                      self.dump.replace('rbp', 'rsp'), self.dump.splitlines()[0],
                      self.dump + ' 2:\t90 \tnop\n'):
            with self.assertRaises(ValueError):
                audit.match(self.code, self.original, value)

    def test_elf_source_boundaries_are_checked(self):
        source = (b'.type f, @function\n.hidden f\n.global f\nf:\n#endif\n.cfi_startproc\n'
                  b'_CET_ENDBR\npush rbp\n.cfi_def_cfa_register rbp\npop rbp\nret\n.cfi_endproc\n.size f, .-f\n')
        self.assertEqual(audit.source_lines('f', source), ['_CET_ENDBR', 'push rbp', 'pop rbp', 'ret'])
        for value in (source + source, source.replace(b'ret', b'nop'), source.replace(b'.global f', b'.global g')):
            with self.assertRaises(ValueError):
                audit.source_lines('f', value)

    def test_single_extracted_entry_identical_text_and_matching_source_required(self):
        name, code = next(iter(audit.ENTRIES.items()))
        source = dict(sha256=audit.sha(b'original'))
        member = dict(extracted=True, textBytes=len(code), textSections=1, source=source, objectSha256='a'*64)
        hosted = dict(sha256='a'*64, source=source,
                      text=dict(textBytes=len(code), textSections=1, identicalBytes=len(code)-4, relocationBytes=4))
        for raw, text, failure in [(b'original', code*2, 'one Fiat'), (b'changed', code, 'source'),
                                   (b'original', code, 'relocation-free')]:
            with self.assertRaisesRegex(ValueError, failure):
                audit.function(text, 0, name, raw, member, hosted)


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.version = audit.CRATES[audit.SQLITE]['version']
        self.prefix = f'crates/{audit.SQLITE}-{self.version}/'
        self.files = {'LICENSE': b'Original', 'sqlite3/sqlite3.h': b'Header'}
        self.notices = {self.prefix + path: data for path, data in self.files.items()}
        ranges = {}
        source = 'sqlite3/sqlite3.c'
        self.files[source] = b'/* Copyright Example */\n'
        rule = audit.provenance.source_notices
        rule.note_source(ranges, source, self.files[source])
        self.notices.update(rule.excerpt_members(ranges[source], self.files[source]))
        self.record = dict(sourceAttributions=ranges, notices=list(self.notices))

    def check(self):
        return audit.notice_set(audit.SQLITE, self.files, self.record, self.notices, 'a'*40)

    def test_full_selection_and_omitted_attribution(self):
        result = self.check()
        self.assertEqual((len(result['wholeFiles']), result['excerptFiles'], result['sourceRanges']), (2, 1, 1))
        self.record['sourceAttributions'].clear()
        with self.assertRaisesRegex(ValueError, 'source range'):
            self.check()

    def test_substituted_and_unassigned_notices(self):
        for name in self.notices:
            raw = self.notices[name]
            self.notices[name] = b'substitute'
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                self.check()
            self.notices[name] = raw
        self.record['notices'].remove(self.prefix + 'LICENSE')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.check()

    def test_preserve_declarations_and_dirty_metadata(self):
        cargo = (f'[package]\nname="{audit.SQLITE}"\nversion="{self.version}"\n'
                 'license="MIT"\nrepository="test"\n').encode()
        files = {'Cargo.toml': cargo, 'Cargo.toml.orig': cargo,
                 '.cargo_vcs_info.json': b'{"git":{"dirty":true,"sha1":"' + b'a'*40 + b'"}}'}
        record = dict(licenseDeclared='MIT', licenseConcluded='NOASSERTION',
                      archiveSha256=audit.CRATES[audit.SQLITE]['checksum'])
        row = dict(record, name=audit.SQLITE, versionInfo=self.version)
        spdx = dict(packages=[row])
        self.assertTrue(audit.metadata(audit.SQLITE, files, record, spdx)['crateVcsInfo']['git']['dirty'])
        with self.assertRaisesRegex(ValueError, 'declarations'):
            audit.metadata(audit.SQLITE, files | {'Cargo.toml': cargo.replace(b'MIT', b'ISC')}, record, spdx)
        row['licenseConcluded'] = 'MIT'
        with self.assertRaisesRegex(ValueError, 'declarations'):
            audit.metadata(audit.SQLITE, files, record, spdx)


class AuthorsTests(unittest.TestCase):
    def setUp(self):
        self.data = (audit.portable.ROOT / audit.AUTHORS).read_bytes()
        self.member = 'repository/' + audit.AUTHORS
        self.files = {name: b'original' for name in audit.NATIVE_NOTICES[audit.RING] | {'build.rs'}}
        self.names = {'crates/ring-0.17.14/' + path: data for path, data in self.files.items()}
        # A bare object store has no working tree or index to supply the expected notice.
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(audit.portable, 'ROOT', root))
        self.git('init', '--bare', '--quiet')

    def git(self, *args, data=b''):
        return subprocess.check_output(['git', '-C', audit.portable.ROOT, *args], input=data,
                                       env={'PATH': '/usr/bin:/bin', 'GIT_CONFIG_GLOBAL': '/dev/null',
                                            'GIT_CONFIG_NOSYSTEM': '1'}).decode().strip()

    def tree(self, data, mode='100644'):
        oid = self.git('hash-object', '-w', '--stdin', data=data)
        kind = 'blob'
        for name in reversed(Path(audit.AUTHORS).parts):
            oid = self.git('mktree', data=f'{mode} {kind} {oid}\t{name}\n'.encode())
            mode, kind = '040000', 'tree'
        return oid

    def check(self, revision, notices, assigned):
        record = dict(sourceAttributions={}, notices=list(assigned))
        return audit.notice_set(audit.RING, self.files, record, notices, revision)

    def test_require_exact_authors_and_assignment_for_new_tree(self):
        revision = self.tree(self.data)
        complete = self.names | {self.member: self.data}
        result = self.check(revision, complete, complete)
        self.assertEqual(result['wholeFiles'][self.member], audit.AUTHORS_SHA256)
        for notices, assigned in [(self.names, self.names), (complete, self.names),
                                  (complete | {self.member: self.data[:-1]}, complete),
                                  (complete, [*complete, self.member])]:
            with self.assertRaisesRegex(ValueError, 'Incomplete package notices'):
                self.check(revision, notices, assigned)

    def test_reviewed_ring_comment_requires_source_and_excerpt(self):
        revision = self.git('mktree')
        path, text = 'crypto/example.pl', b'# Written by Example\n'
        row = dict(sha256=audit.sha(text), ranges=[dict(start=0, bytes=len(text), sha256=audit.sha(text))])
        entry = dict(archiveSha256=audit.CRATES[audit.RING]['checksum'], files={path: row})
        excerpts = audit.provenance.source_notices.excerpt_members(row, text)
        notices = self.names | excerpts
        record = dict(sourceAttributions={path: row}, notices=list(notices))
        with patch.object(audit.provenance, 'source_credits', return_value={'ring v0.17.14': entry}):
            with self.assertRaisesRegex(ValueError, 'Unmatched source credits'):
                audit.notice_set(audit.RING, self.files, record, notices, revision)
            self.files[path] = text
            result = audit.notice_set(audit.RING, self.files, record, notices, revision)
            self.assertEqual(result['sourceRanges'], 1)
            with self.assertRaisesRegex(ValueError, 'Incomplete package notices'):
                audit.notice_set(audit.RING, self.files, record, self.names, revision)
            entry['archiveSha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'Wrong archive'):
                audit.notice_set(audit.RING, self.files, record, notices, revision)

    def test_old_tree_without_supplement_does_not_inherit_checkout_file(self):
        revision = self.git('mktree')
        result = self.check(revision, self.names, self.names)
        self.assertNotIn(self.member, result['wholeFiles'])
        with self.assertRaisesRegex(ValueError, 'Unexpected Fiat AUTHORS'):
            self.check(revision, self.names | {self.member: self.data}, self.names)

    def test_changed_source_and_symlink_are_not_historical_absence(self):
        for data, mode in [(self.data[:-1], '100644'), (self.data, '120000')]:
            notices = self.names | {self.member: data}
            with self.assertRaisesRegex(ValueError, 'Unexpected Fiat AUTHORS'):
                self.check(self.tree(data, mode), notices, notices)


if __name__ == '__main__':
    unittest.main()
