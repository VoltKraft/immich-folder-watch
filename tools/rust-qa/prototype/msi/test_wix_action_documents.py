"""Static controls for the historical action source comparison. No release inputs required."""
import hashlib
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import wix_action_documents as reader


def archive(*paths):
    data = BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as tree:
        for path in paths:
            entry = tarfile.TarInfo(path)
            entry.size = 2
            tree.addfile(entry, BytesIO(b'x\n'))
    data.seek(0)
    return data


class ActionDocuments(unittest.TestCase):
    def test_digest_checks_precede_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'actions.json').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'Different archive'):
                reader.review(Path(tmp))
        with patch.object(reader, 'pdb_streams') as parse:
            with self.assertRaisesRegex(ValueError, 'database'):
                reader.compare(b'x', b'db', 'util', reader.sha(b'x'))
            with patch.dict(reader.DATABASES, util=reader.sha(b'db')):
                with self.assertRaisesRegex(ValueError, 'image'):
                    reader.compare(b'y', b'db', 'util', reader.sha(b'x'))
            parse.assert_not_called()

    def test_source_roots_and_exact_package_version(self):
        path = 'c:/users/runneradmin/.nuget/packages/wixtoolset.dutil/4.0.1/build/native/include/dutil.h'
        self.assertEqual(reader.document_path(path, '4.0.1'), 'src/libs/dutil/wixtoolset.dutil/inc/dutil.h')
        for other in ('util', '4.0.6'):
            self.assertIsNone(reader.document_path(path, other))
        self.assertEqual(reader.document_path('c:/agent/_work/8/s/src/common/precomp.cpp', 'util'),
                         'src/common/precomp.cpp')
        self.assertIsNone(reader.document_path('d:/a/wix/wix/build/ver.res', '4.0.1'))
        self.assertIsNone(reader.document_path('d:/a/_work/1/s/src/lib.cpp', '4.0.1'))

    def test_credit_prefix_and_multiplicity(self):
        with patch.object(reader, 'CREDIT', reader.sha(b'notice')):
            reader.check_credit(b'// notice\n', 'x.cpp')
            reader.check_credit(b'\xef\xbb\xbf; notice\r\n', 'x.def')
            for data in (b'; notice', b'// wrong', b'// notice\n// notice'):
                with self.assertRaisesRegex(ValueError, 'credit'):
                    reader.check_credit(data, 'x.h')

    @patch.object(reader, 'check_credit', lambda *args: None)
    def test_mixed_document_digests_and_original_archive_case(self):
        legacy = hashlib.md5(b'x\r\n', usedforsecurity=False).hexdigest()
        records = {'a': (1, legacy), 'b': (3, reader.sha(b'x\r\n'))}
        rows = reader.match_sources(archive('w/A', 'w/b'), 'w', records)
        self.assertEqual([r['path'] for r in rows], ['A', 'b'])
        self.assertEqual([r['algorithm'] for r in rows], ['MD5', 'SHA-256'])
        self.assertTrue(all(r['sha256'] == reader.sha(b'x\n') for r in rows))
        with self.assertRaisesRegex(ValueError, 'differs'):
            reader.match_sources(archive('w/A'), 'w', {'a': (3, legacy)})

    @patch.object(reader, 'check_credit', lambda *args: None)
    def test_missing_ambiguous_or_unrelated_source(self):
        records = {'a': (3, reader.sha(b'x\r\n'))}
        for names in (['w/other'], ['w/a', 'w/A'], ['other/a']):
            with self.subTest(names=names), self.assertRaises(ValueError):
                reader.match_sources(archive(*names), 'w', records)

    def test_project_requires_actual_filename_and_bytes(self):
        source = dict(project='ca/x.vcxproj', units={'osinfo.cpp': dict(path='OsInfo.cpp', sha256='pin')})
        reader.project_units(source, [dict(path='ca/OsInfo.cpp', sha256='pin')])
        for path, digest in [('ca/osinfo.cpp', 'pin'), ('other/OsInfo.cpp', 'pin'), ('ca/OsInfo.cpp', 'other')]:
            with self.subTest(path=path, digest=digest), self.assertRaisesRegex(ValueError, 'project'):
                reader.project_units(source, [dict(path=path, sha256=digest)])
