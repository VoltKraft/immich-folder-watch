"""Keep member accounting distinct from file, package and operator decisions."""
from copy import deepcopy
import unittest

import msi_coverage as review


class CoverageTests(unittest.TestCase):
    def test_overlapping_reviews_count_a_member_once(self):
        result = review.partition({'a': b'a', 'b': b'b'}, {'first': ['a'], 'second': ['a', 'b']})
        self.assertEqual(result['counts'], dict(first=1, second=1))
        self.assertEqual(result['overlaps'], {'a': ['first', 'second']})
        self.assertEqual(result['members']['a']['sha256'], review.digest(b'a'))

    def test_unmatched_and_duplicate_paths_rejected(self):
        for names in [[], ['a', 'a'], ['a', 'b']]:
            with self.assertRaises(ValueError):
                review.partition({'a': b'a'}, {'group': names})

    def test_keep_port_credit_and_full_grant(self):
        line = b'/* origin: musl src/math/fma.c.' + review.PORT
        path = 'src/math/fma.rs'
        result = review.origin(line, {line: [dict(source=path)]})
        self.assertEqual(result['retain'], [review.GRANT])
        self.assertEqual(result['selection'], 'MIT')
        for inputs in [[], [path, path], ['src/other.rs']]:
            with self.assertRaises(ValueError):
                review.origin(line, {line: [dict(source=p) for p in inputs]})

    def test_extra_text_is_not_just_a_path(self):
        plain = b'/* origin: musl src/math/ceilf.c */\n'
        donors = {plain: [dict(source='src/math/ceilf.rs')]}
        self.assertEqual(review.origin(plain, donors)['kind'], 'source location')
        altered = plain.replace(b' */', b' New author */')
        with self.assertRaises(ValueError):
            review.origin(altered, {altered: donors[plain]})
        with self.assertRaises(ValueError):
            review.origin(plain, {})

    def test_substituted_executable_notice_or_conclusion_fails(self):
        hashes = {review.EDITOR: 'e', review.WORKER: 'w', review.NOTICES: 'n'}
        facts = dict(msiSha256='p', installed={k: dict(sha256=v) for k, v in hashes.items()})
        old = dict(paired=dict(files=hashes, msiSha256='p', licenseConcluded=review.UNKNOWN),
                   strings=dict(retainedSha256='s', retainedUses={'key': 1}))
        old['apache-rights'] = dict(documents={})
        target = {k: dict(msiSha256='p', noticesSha256='n', licenseConcluded=review.UNKNOWN)
                  for k in review.REPORTS}
        target['origin'].update(stringsSha256='s', groups={'key': 'schema'})
        target['operator'].update(images=facts['installed'])
        target['editor'].update(imageSha256='e')
        target['worker'].update(workerSha256='w')
        target['composite'].update(documents={})
        target['standalone'].update(documents={'file': dict(sha256=review.digest(b'original'))})
        def check(items, data=b'original'):
            return review.reconcile(facts, old, items, {'file': data})
        self.assertEqual(check(target), hashes)
        for key, field in [('origin', 'stringsSha256'), ('worker', 'workerSha256'),
                           ('editor', 'imageSha256'), ('standalone', 'noticesSha256'),
                           ('composite', 'licenseConcluded'), ('operator', 'msiSha256')]:
            altered = deepcopy(target)
            altered[key][field] = 'different'
            with self.subTest(report=key), self.assertRaises(ValueError):
                check(altered)
        altered = deepcopy(target)
        altered['operator']['images'][review.EDITOR]['sha256'] = 'another editor'
        with self.assertRaises(ValueError):
            check(altered)
        with self.assertRaises(ValueError):
            check(target, b'changed')
