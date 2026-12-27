"""Offline regression checks for the historical Cargo source comparison."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cargo_history as history


KEY = 'example v1.2.3'
TARGET = 'linux-x64'
ARCHIVE = 'a'*64
DECISION = dict(sourceLicense='MIT', archiveSha256=ARCHIVE, targets=[TARGET])


def worksheet():
    original = dict(sha256='f'*64, observedSpdxLines=[], ranges=[dict(start=5, bytes=7, sha256='c'*64)])
    tree = dict(originalSha256=ARCHIVE, compilerTreeSha256='b'*64, transformations=[], files=4)
    review = dict(compilerTree=tree, archiveSha256=ARCHIVE, selected='MIT', grants={}, conclusion='NOASSERTION',
                  files={'src/lib.rs': original}, targets={TARGET: None},
                  notices={'crates/example/LICENSE': 'd'*64, 'source-notices/'+'c'*64+'.txt': 'c'*64})
    row = dict(declared='MIT', selected='MIT', archiveSha256=ARCHIVE, notices=2, attributedSources=1,
               protocolGrants=0, manifestRowSha256={TARGET: 'e'*64})
    return dict(openCargo={KEY: row}, fileReview={KEY: review})


def expanded(ranges=True, direct=True):
    result = worksheet()
    row, review = result['openCargo'][KEY], result['fileReview'][KEY]
    row['manifestRowSha256'][TARGET] = '1'*64
    if ranges:
        review['files']['README.md'] = deepcopy(review['files']['src/lib.rs'])
        # Two references in the same crate can reuse one excerpt already present.
        review['files']['src/lib.rs']['ranges'].append(dict(start=21, bytes=4, sha256='2'*64))
        review['notices']['source-notices/'+'2'*64+'.txt'] = '2'*64
        row['attributedSources'] += 1
    if direct:
        review['notices']['repository/new-credit'] = '3'*64
    row['notices'] = len(review['notices'])
    return result


class CargoHistory(unittest.TestCase):
    def test_only_the_existing_source_decisions_are_accepted(self):
        text = history.REVIEW.read_text(encoding='utf-8')
        decisions = history.source_decisions(text)
        self.assertEqual(len(decisions), 18)
        self.assertEqual(sum(len(d['targets']) for d in decisions.values()), 58)
        self.assertIn('zbus-lockstep-macros v0.5.2', decisions)
        self.assertNotIn('zbus-lockstep v0.5.2', decisions)
        with self.assertRaises(ValueError):
            history.source_decisions(text.replace('| Linux | MIT |', '| All four | MIT |', 1))

    def test_worksheet_identity_precedes_content_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'worksheet.json'
            path.write_bytes(b'{}')
            for revision in history.WORKSHEETS:
                with self.assertRaisesRegex(ValueError, 'Different worksheet SHA-256'):
                    history.read_worksheet(path, revision)

    def test_source_identification_does_not_assign_a_package_conclusion(self):
        with patch.object(history, 'ROW_SHA', history.sha((KEY+'  '+'e'*64+'\n').encode())):
            result = history.compare(worksheet(), worksheet(), {KEY: DECISION})
        self.assertEqual(result['counts']['reviewedNoticeOccurrences'], 2)
        self.assertEqual(result['sourceIdentifications'][KEY]['conclusion'], 'NOASSERTION')
        with self.assertRaisesRegex(ValueError, 'Different historical manifest rows'):
            history.compare(worksheet(), worksheet(), {KEY: DECISION})

    def test_changed_source_scope_archive_grants_or_declaration_are_refused(self):
        for field, value in (('archiveSha256', '1'*64), ('conclusion', 'MIT'), ('grants', {'extra': {}}),
                             ('targets', {'windows-x64': None})):
            report = worksheet()
            report['fileReview'][KEY][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                history.checked_row(KEY, DECISION, report)
        for field, value in (('declared', 'Zlib'), ('selected', 'Zlib'), ('manifestRowSha256', {'linux-arm64':'e'*64})):
            report = worksheet()
            report['openCargo'][KEY][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                history.checked_row(KEY, DECISION, report)

    def test_any_difference_in_reviewed_evidence_requires_a_fresh_comparison(self):
        for path, changed in ((('compilerTree', 'compilerTreeSha256'), '7'*64),
                              (('files', 'src/lib.rs', 'ranges', 0, 'start'), 6),
                              (('notices', 'crates/example/LICENSE'), '8'*64)):
            report = worksheet()
            node = report['fileReview'][KEY]
            for part in path[:-1]:
                node = node[part]
            node[path[-1]] = changed
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Original review'):
                history.compare(worksheet(), report, {KEY: DECISION})
        with self.assertRaisesRegex(ValueError, 'Original review'):
            history.compare(worksheet(), expanded(), {KEY: DECISION})

    def test_notice_additions_count_all_references_and_preserve_file_identity(self):
        for ranges, direct, label in ((True, True, 'both'), (False, True, 'direct'), (True, False, 'ranges')):
            result = history.additions(KEY, worksheet(), expanded(ranges, direct))
            self.assertEqual(result['category'], label)
            self.assertEqual(len(result['addedRanges']), 2 if ranges else 0)
            self.assertEqual(result['newSourcePaths'], ['README.md'] if ranges else [])
            self.assertEqual(result['addedExcerptNotices'], int(ranges))
            self.assertEqual(len(result['directNotices']), int(direct))

    def test_modified_evidence_cannot_be_classified_as_an_addition(self):
        for field in ('notice', 'range', 'source', 'tree', 'file', 'target', 'manifest'):
            changed = expanded()
            record = changed['fileReview'][KEY]
            if field == 'notice':
                del record['notices']['crates/example/LICENSE']
            elif field == 'range':
                record['files']['src/lib.rs']['ranges'][0]['bytes'] += 1
            elif field == 'source':
                record['files']['src/lib.rs']['sha256'] = '5'*64
            elif field == 'tree':
                record['compilerTree']['transformations'].append('edited')
            elif field == 'file':
                del record['files']['src/lib.rs']
            elif field == 'target':
                record['targets']['windows-arm64'] = None
            else:
                changed['openCargo'][KEY]['manifestRowSha256'][TARGET] = 'e'*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                history.additions(KEY, worksheet(), changed)
        with self.assertRaisesRegex(ValueError, 'Unexplained manifest'):
            history.additions(KEY, worksheet(), expanded(False, False))


if __name__ == '__main__':
    unittest.main()
