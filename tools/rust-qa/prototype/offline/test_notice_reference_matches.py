"""Synthetic whole-file matches, version distinctions and negative controls."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import notice_reference_matches as audit


def archive(items, mode='w:gz'):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode=mode) as tar:
        for name, value in items:
            info = tarfile.TarInfo(name)
            if value is None:
                info.type = tarfile.SYMTYPE
                info.linkname = 'elsewhere'
                tar.addfile(info)
            else:
                info.size = len(value)
                tar.addfile(info, io.BytesIO(value))
    return output.getvalue()


class ReferenceMatches(unittest.TestCase):
    def setUp(self):
        self.body = b'upstream text\n'
        self.sha = audit.sha(self.body)
        self.refs = {self.sha: ('pinned', self.body)}
        self.path = 'example-1/LICENSE'

    def test_only_complete_bytes_of_a_regular_member_match(self):
        valid = [(self.path, self.body)]
        cases = [[(self.path, None)], valid * 2, [('elsewhere', self.body)],
                 [(self.path, self.body.upper())], [(self.path, self.body.replace(b'\n', b'\r\n'))],
                 [(self.path, b'prefix ' + self.body)]]
        for case in cases:
            raw = archive(case)
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit.compare_crate(raw, audit.sha(raw), {self.path: self.sha}, self.refs)
        with self.assertRaisesRegex(ValueError, 'crate digest'):
            audit.compare_crate(archive(valid), '0' * 64, {self.path: self.sha}, self.refs)

    def test_cross_crate_protocol_references_and_supplements_do_not_count(self):
        paths = ('crates/provider-1/LICENSE', 'repository/pinned', 'source-notices/' + self.sha + '.txt')
        review = {'example v1': dict(notices=dict.fromkeys(paths, self.sha))}
        self.assertEqual(audit.candidates(review, self.refs), {})

    def test_identical_references_keep_both_versions_and_all_target_hashes(self):
        source, review, rows = [], {}, {}
        for n in ('1', '2'):
            key, prefix = 'example v' + n, 'example-' + n
            path = prefix + '/LICENSE'
            package = archive([(path, self.body)])
            source.append(('originals/' + prefix + '.crate', package))
            review[key] = dict(notices={'crates/' + path: self.sha})
            targets = {'linux-x64': n * 64}
            if n == '2':
                targets['windows-x64'] = 'f' * 64
            rows[key] = dict(archiveSha256=audit.sha(package), manifestRowSha256=targets, ranges=int(n))
        index = dict(cargo=rows, singleRange=[dict(cargo='example v1', excerptSha256='a' * 64)])
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'kit.tar'
            path.write_bytes(archive(source, 'w:'))
            result = audit.match(path, review, index, self.refs)
            self.assertEqual(result['counts'], dict(cargo=2, files=2, filesByReference={'pinned': 2},
                                                    targetRows=3, singleRangeCargo=1))
            for key, row in rows.items():
                self.assertEqual(result['matches'][key]['manifestRowSha256'], row['manifestRowSha256'])
                self.assertEqual(result['matches'][key]['archiveSha256'], row['archiveSha256'])
            for changed in [source[:1], source + source[:1]]:
                path.write_bytes(archive(changed, 'w:'))
                with self.assertRaises(ValueError):
                    audit.match(path, review, index, self.refs)

    def test_changed_reference_inventory_is_refused(self):
        with patch.object(audit.subprocess, 'check_output', return_value=b'changed'):
            with self.assertRaisesRegex(ValueError, 'Changed reference'):
                audit.references('a' * 40)


if __name__ == '__main__':
    unittest.main()
