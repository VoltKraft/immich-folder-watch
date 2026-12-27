"""Portable controls for notice provenance without the private Windows kits."""
from io import BytesIO
import tarfile
import unittest

import notice_terms as terms


class NoticeTerms(unittest.TestCase):
    def setUp(self):
        self.name = 'example v1.0.0'
        self.path = 'crates/example-1.0.0/LICENSE'
        self.text = b'project notice'
        self.sha = terms.digest(self.text)
        self.member = dict(sha256=self.sha, observed=['MIT'], packages=[self.name])
        self.members = {self.path: self.member}
        self.row = dict(notices=[self.path], licenseConcluded=terms.UNKNOWN, reviewedTopLevelLicense='MIT',
                        archiveSha256='upstream', compilerTree=dict(compilerTreeSha256='tree'),
                        sourceProjection=dict(archiveSha256='kit'))
        review = dict(archiveSha256='upstream', compilerTree=self.row['compilerTree'], selected='MIT',
                      targets=['windows-x64'], notices={self.path: self.sha})
        result = dict(kitSha256='kit', upstreamSha256='upstream', compilerTree='tree', retainedTerms='MIT AND ISC')
        self.sheets = dict(inventory=dict(fileReview={self.name: review}), regular=dict(records={self.name: result}))

    def decision(self, platform='windows-x64'):
        return terms.decision(self.name, self.row, platform, self.members, self.sheets)

    def test_selected_grant_and_retained_terms_do_not_replace_the_conclusion(self):
        result = self.decision()
        self.assertEqual(result['selected'], 'MIT')
        self.assertEqual(result['terms'], 'MIT AND ISC')
        self.assertEqual(result['manifestConclusion'], 'NOASSERTION')
        self.assertEqual(result['projectAdditions'], terms.PROJECT)

    def test_plural_disclaimer_is_distinct_from_the_declared_isc(self):
        self.name = 'untrusted v0.9.0'
        self.row.update(reviewedTopLevelLicense='ISC', licenseConcluded='NOASSERTION')
        self.member['observed'] = ['ISC']
        with self.assertRaisesRegex(ValueError, 'Missing selected grant'):
            self.decision()

    def test_do_not_treat_a_quoted_search_pattern_as_a_declaration(self):
        declaration = '// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception.'
        self.assertEqual(terms.spdx_lines(f"grep -e '{declaration}'\n  {declaration}"), [declaration])

    def test_scope_and_projection_must_match(self):
        with self.assertRaisesRegex(ValueError, 'Different inventory'):
            self.decision('windows-arm64')
        self.row['sourceProjection']['archiveSha256'] = 'upstream'
        with self.assertRaisesRegex(ValueError, 'Different projection'):
            self.decision()

    def test_grant_in_an_unrelated_notice_does_not_count(self):
        self.members['elsewhere'] = dict(observed=['MIT'])
        self.member['observed'] = ['ISC']
        with self.assertRaisesRegex(ValueError, 'Missing selected grant'):
            self.decision()

    def test_kit_digest_alone_cannot_cover_a_different_notice(self):
        output = BytesIO()
        with tarfile.open(fileobj=output, mode='w:gz') as crate:
            member = tarfile.TarInfo(self.path.removeprefix('crates/'))
            member.size = len(self.text)
            crate.addfile(member, BytesIO(self.text))
        data = output.getvalue()
        self.row['sourceProjection']['archiveSha256'] = terms.digest(data)
        terms.verify_crate(self.name, data, [(self.row, self.members)])
        self.member['sha256'] = terms.digest(b'other notice')
        with self.assertRaisesRegex(ValueError, 'Changed'):
            terms.verify_crate(self.name, data, [(self.row, self.members)])

    def test_identical_excerpts_retain_every_source_and_offset(self):
        members = {'source-notices/' + self.sha + '.txt': self.member}
        self.member['packages'].append('other')
        data = self.text * 2
        intervals = [dict(start=n, bytes=len(self.text), sha256=self.sha) for n in (0, len(self.text))]
        source = dict(sha256=terms.digest(data), ranges=intervals)
        for package in self.member['packages']:
            terms.verify_ranges(package, 'lib.rs', data, source, members)
        self.assertEqual([(r['package'], r['start']) for r in self.member['ranges']],
                         [(self.name, 0), (self.name, len(self.text)), ('other', 0), ('other', len(self.text))])
        with self.assertRaisesRegex(ValueError, 'Different range'):
            terms.verify_ranges('unrelated', 'lib.rs', data, source, members)
        for field, value in [('start', -1), ('start', 1), ('bytes', len(self.text) + 1)]:
            altered = dict(source, ranges=[dict(intervals[-1], **{field: value})])
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, 'Different range'):
                terms.verify_ranges(self.name, 'lib.rs', data, altered, members)


if __name__ == '__main__':
    unittest.main()
