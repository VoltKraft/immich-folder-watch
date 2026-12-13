"""Small synthetic controls for the offline Fiat instruction and attribution checks."""
import unittest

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
        return audit.notice_set(audit.SQLITE, self.files, self.record, self.notices)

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


if __name__ == '__main__':
    unittest.main()
