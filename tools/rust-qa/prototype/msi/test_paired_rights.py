"""Mutation checks for the current MSI pair and prior notice decisions."""
from copy import deepcopy
import unittest

import paired_rights as audit


class PairChecks(unittest.TestCase):
    def setUp(self):
        self.files = {audit.EDITOR: 'e', audit.WORKER: 'w', audit.NOTICES: 'n'}
        self.target = {
            'review': dict(msiSha256='m', openFiles=self.files.copy(), licenseConcluded=audit.UNKNOWN,
                           licenseDeclared=audit.PROJECT),
            'composition': dict(msiSha256='m', proposedFile=dict(licenseConcluded=audit.UNKNOWN)),
            'editor-lut': dict(links=dict(original=dict(imageSha256='e'))),
            'strings': dict(msiSha256='m', strings=234, references=887),
            'validation': dict(revision=audit.CURRENT, msiSha256='m', rowsSha256=audit.CONTROL,
                               platform=audit.PLATFORMS['x64'], rowCount=106, comment=audit.NOTICE,
                               descriptions=0, residualMatches=0, compoundStreams=27, cabinetFiles=12,
                               noticeMembers=1649)
        }
        for k in ('editor-rights', 'worker-rights', 'editor-portions', 'worker-portions', 'archive-rights', 'apache-rights', 'delta'):
            self.target[k] = dict(msiSha256='m', noticesSha256='n', licenseConcluded=audit.UNKNOWN)
            if k.endswith('-portions'):
                del self.target[k]['msiSha256']
            if k.startswith('editor'):
                self.target[k].update(imageSha256='e')
            if k.startswith('worker'):
                self.target[k].update(workerSha256='w')
        self.target['delta'].update(members=1649)

    def test_crossed_product_and_unsupported_conclusions(self):
        audit.reconcile('x64', 'm', self.files, self.target)
        for k, row in self.target.items():
            for field in row:
                with self.subTest(k=k, field=field):
                    altered = deepcopy(self.target)
                    altered[k][field] = {'links': dict(original=dict(imageSha256='wrong')),
                                         'proposedFile': dict(licenseConcluded=audit.PROJECT)}.get(field, 'wrong')
                    with self.assertRaises(ValueError):
                        audit.reconcile('x64', 'm', self.files, altered)
        with self.assertRaises(ValueError):
            audit.reconcile('arm64', 'm', self.files, self.target)

    def test_no_extra_open_file_even_when_review_matches(self):
        self.files['README.md'] = self.target['review']['openFiles']['README.md'] = 'r'
        with self.assertRaises(ValueError):
            audit.reconcile('x64', 'm', self.files, self.target)

    def test_only_three_indexes_can_change(self):
        generated = dict.fromkeys(audit.GENERATED, 'new')
        old = {**dict.fromkeys(audit.GENERATED, 'old'), 'grant': 'g'}
        now = {**generated, 'grant': 'g'}
        a = audit.PREVIOUS.encode()
        b = audit.CURRENT.encode()
        self.assertEqual(audit.unchanged(old, now, a, b, generated), 1)
        for altered in (generated, {**now, 'new': 'x'}, {**now, 'grant': 'x'}, {**now, 'manifest.json': 'x'}):
            with self.assertRaises(ValueError):
                audit.unchanged(old, altered, a, b, generated)
        for source, body, allow in [(a, b + b'x', generated), (a + a, b + b, generated),
                                    (a, b, now), (b, b, generated)]:
            with self.assertRaises(ValueError):
                audit.unchanged(old, now, source, body, allow)
