"""Portable controls for the MSI database, compound streams and cabinet comparison."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import validation_readback as check


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        rows = [['Example', f'Column{i:03}', 'Y', '0', '10', '', '', 'Integer', '', ''] for i in range(106)]
        self.rows = [dict(zip(check.COLUMNS, row)) for row in rows]
        control = patch.object(check, 'CONTROL', check.sha(check.encode(rows)))
        control.start()
        self.addCleanup(control.stop)

    def test_row_order_and_unchanged_constraints(self):
        self.assertEqual(check.validation(self.rows[::-1]), check.CONTROL)
        for column in check.COLUMNS:
            with self.subTest(column=column), self.assertRaises(ValueError):
                altered = dict(self.rows[0])
                altered[column] += '1'
                check.validation([altered, *self.rows[1:]])

    def test_reject_duplicate_missing_extra_or_renamed_columns(self):
        missing = dict(self.rows[0])
        del missing['Description']
        for altered in (self.rows[:-1], self.rows + self.rows[:1], [self.rows[1], *self.rows[1:]],
                        [missing, *self.rows[1:]], [dict(self.rows[0], More=''), *self.rows[1:]]):
            with self.assertRaises(ValueError):
                check.validation(altered)

    def test_summary_requires_exact_comment_and_platform(self):
        path = Path('mock.msi')
        comment = dict(PropertyId='6', Value=check.NOTICE)
        platform = dict(PropertyId='7', Value='x64;1033')
        with patch.object(check, 'table', side_effect=[self.rows, [comment, platform]]):
            self.assertEqual(check.check_database(path, 'x64')['rowCount'], 106)
        for arch, fields in [('arm64', [comment, platform]), ('x64', [platform]),
                             ('x64', [comment, comment, platform]), ('x64', [comment]),
                             ('x64', [dict(comment, Value=check.NOTICE + ' '), platform])]:
            with patch.object(check, 'table', side_effect=[self.rows, fields]), self.assertRaises(ValueError):
                check.check_database(path, arch)

    def test_require_the_original_msi_before_using_its_strings(self):
        with tempfile.TemporaryDirectory() as work:
            example = Path(work) / 'other.msi'
            example.write_bytes(b'wrong input')
            with self.assertRaisesRegex(ValueError, 'original'):
                check.reference_texts(example)


class StreamTests(unittest.TestCase):
    def test_require_complete_strings_in_either_encoding(self):
        sample = 'obsolete condition'
        check.check_bytes('test', b'unchanged condition', [sample])
        for codec in ('cp1252', 'utf-16le'):
            with self.subTest(codec=codec), self.assertRaisesRegex(ValueError, 'Residual'):
                check.check_bytes('test', b'x' + sample.encode(codec) + b'y', [sample])

    def test_require_exact_coverage_for_each_stream(self):
        one = 'Path = one\nSize = 3\n'
        two = 'Path = two\nSize = 4\n'
        data = b'abcdefg'
        with patch.object(check.subprocess, 'check_output', side_effect=[one + two, data]):
            self.assertEqual(list(check.members(Path('input'), 'Compound')), [('one', b'abc'), ('two', b'defg')])
        for listing, payload in [(one + two, data[:-1]), (one + two, data + b'0'), (one + one, b'abcdef'),
                                 (one + 'Path = missing\n', b'abc')]:
            with patch.object(check.subprocess, 'check_output', side_effect=[listing, payload]), self.assertRaises(ValueError):
                list(check.members(Path('input'), 'Cab'))

    def test_search_across_storage_layers(self):
        with BytesIO() as data:
            with ZipFile(data, 'w') as notices:
                notices.writestr('grant', b'credit')
            notice_zip = data.getvalue()
        streams = {'!_StringData': b'old pool entry', '!_Validation': b'table', 'prototype.cab': b'cab',
                   check.GUARD_STREAM: b'guard', '[5]SummaryInformation': b'comment'}
        streams.update({str(i): b'test' for i in range(22)})
        payload = {'revision': b'a'*40, 'grant': notice_zip}
        payload.update({str(i): b'file' for i in range(10)})
        names = {'revision': 'REVISION.txt', 'grant': 'third-party-notices.zip'}
        files = [dict(File=k, FileName=names.get(k, k), FileSize=str(len(v))) for k, v in payload.items()]
        with tempfile.TemporaryDirectory() as work, patch.object(check, 'table', return_value=files), \
                patch.object(check, 'members', side_effect=lambda path, kind: (streams if kind == 'Compound' else payload).items()), \
                patch.object(check, 'stream', side_effect=lambda path, name: streams[name.replace('\x05', '[5]')]):
            path = Path(work) / 'candidate.msi'
            path.write_bytes(b'raw text')
            self.assertEqual(check.sweep(path, ['absent'])['noticeMembers'], 1)
            for text in ('raw text', 'pool entry', 'comment', 'guard', 'file', 'credit'):
                with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Residual'):
                    check.sweep(path, [text])
            streams.pop('!_StringData')
            with self.assertRaisesRegex(ValueError, 'directory'):
                check.sweep(path, ['absent'])

    def test_reject_mixed_product_revisions(self):
        with patch.object(check, 'reference_texts', return_value=['old']), \
                patch.object(check, 'check_database', return_value={}), \
                patch.object(check, 'sweep', side_effect=[dict(revision='a'), dict(revision='b')]), \
                self.assertRaisesRegex(ValueError, 'Different product revisions'):
            check.review(Path('x64'), Path('arm64'), Path('reference'))
