"""No inference from packaging prose, a partial text match, or another profile."""
import unittest
from unittest.mock import patch

import notice_composition as review


class Composition(unittest.TestCase):
    def test_exact_delta_excludes_every_other_member_and_decision_change(self):
        delta = review.delta
        originals = {name: b'old' for name in (*delta.GENERATED, delta.NATIVE, 'static')}
        hashes = {k: review.digest(v) for k, v in originals.items()}
        old = {k: dict(sha256=v) for k, v in hashes.items()}
        before = dict(added={}, removed=[], regenerated={}, members=len(old), excerpts={}, noticesSha256='prior')
        current = dict(excerpts={})
        self.assertEqual(review.equivalence(originals, old, current, before)['unchanged'], 5)
        files = {k: b'new' for k in delta.GENERATED}
        for path in (delta.NATIVE, delta.RUNTIME):
            files[path] = (review.ROOT / path.removeprefix('repository/')).read_bytes()
        files['static'] = b'old'
        result = review.equivalence(files, old, current, before)
        self.assertEqual(result['unchanged'], 1)
        self.assertEqual(result['changed'].keys(), {delta.NATIVE, *delta.GENERATED})
        self.assertEqual(result['added'].keys(), {delta.RUNTIME})
        division = (review.ROOT / delta.DIVISION.removeprefix('repository/')).read_bytes()
        extended = files | {delta.DIVISION: division}
        with self.assertRaisesRegex(ValueError, 'path changes'):
            review.equivalence(extended, old, current, before)
        receipt = dict(path=delta.DIVISION, sha256=delta.DIVISION_SHA)
        with patch.dict(current, documents=dict(divisionCredits=receipt)):
            result = review.equivalence(extended, old, current, before)
            self.assertEqual(result['added'].keys(), {delta.RUNTIME, delta.DIVISION})
            for bad in [files, files | {delta.DIVISION: division[:-1]}]:
                with self.assertRaisesRegex(ValueError, 'division'):
                    review.equivalence(bad, old, current, before)
            with patch.dict(receipt, path='other'), self.assertRaisesRegex(ValueError, 'division'):
                review.equivalence(extended, old, current, before)
        for change in ({'static': b'other'}, {delta.RUNTIME: b'other'}, {'extra': b'hidden'},
                       {delta.NATIVE: originals[delta.NATIVE]}):
            with self.assertRaises(ValueError):
                review.equivalence(files | change, old, current, before)
        with patch.dict(current, excerpts={'reassigned': 'MIT'}), self.assertRaises(ValueError):
            review.equivalence(files, old, current, before)

    def test_scope_and_exact_short_references(self):
        delta = review.delta
        files = {p: (review.ROOT / p.removeprefix('repository/')).read_bytes()
                 for p in (delta.NATIVE, delta.PORTS, 'repository/LICENSE')}
        names = ['repository/LICENSE'] + [str(i) for i in range(4)]
        files.update({p: files['repository/LICENSE'] for p in names})
        docs = dict(verbatimFSF=names)
        self.assertEqual(len(review.references(files, docs)), 2)
        files[delta.RUNTIME] = b'present'
        items = {x['licenseId']: x['extractedText'] for x in review.references(files, docs)}
        self.assertEqual(len(items), 3)
        self.assertIn('3.c.iii', items['LicenseRef-RFC7230-Excerpt'])
        self.assertNotIn('Redistribution and use', items['LicenseRef-RFC7230-Excerpt'])
        self.assertIn('wildcard', items['LicenseRef-RFC6125-Excerpt'])
        files['0'] = b'license subject only'
        with self.assertRaisesRegex(ValueError, 'verbatim'):
            review.references(files, docs)

    def test_authorized_layout_changes_do_not_mask_substitutions(self):
        canonical = (b'Apache License Version 2.0, January 2004 http://www.apache.org/licenses/ '
                     b'(a) First (b) Second END OF TERMS AND CONDITIONS')
        doubled = b'context\n' + canonical + b'\n' + canonical.replace(b'http:', b'https:')
        files = {review.APACHE: canonical, 'doubled': doubled,
                 'list': canonical.replace(b'(a) ', b'').replace(b'(b) ', b'')}
        with patch.object(review, 'APACHE_SHA', review.digest(canonical)):
            result = review.apache(files)
            self.assertEqual(result['doubled'], ['matching terms']*2)
            self.assertEqual(result['list'], ['unlabelled clauses'])
            with self.assertRaisesRegex(ValueError, 'wording'):
                review.apache(files | {'changed': canonical.replace(b'Second', b'Other')})

    def test_cargo_choice_requires_the_owners_permission_text(self):
        path = 'crates/package/COPYRIGHT'
        hashes = {path: dict(sha256=review.digest(b'MIT'), observed=[], packages=['owner']),
                  'grant': dict(observed=['MIT'])}
        with patch.dict(review.SUBJECTS, {'MIT choice': hashes[path]['sha256'][:11]}, clear=True):
            with self.assertRaisesRegex(ValueError, 'accompanying'):
                review.unmatched({path: b'MIT'}, hashes, {'owner': dict(notices=['grant'])})

    def test_supplement_does_not_change_the_installed_file_decision(self):
        source = b'test case'
        entries = [dict(algorithm='SHA1', checksumValue=review.spdx_sha1(source)),
                   dict(algorithm='SHA256', checksumValue=review.digest(source))]
        original = dict(fileName='./data/' + review.NOTICES, fileTypes=['ARCHIVE'], checksums=entries,
                        licenseConcluded=review.UNKNOWN)
        doc = dict(files=[original])
        self.assertEqual(review.file_decision(doc, source), original | dict(licenseComments=review.COMMENT))
        self.assertNotIn('licenseComments', original)
        for changed in [dict(fileTypes=['BINARY']), dict(checksums=entries[1:]), dict(licenseConcluded='NONE')]:
            with patch.dict(original, changed), self.assertRaisesRegex(ValueError, 'installed'):
                review.file_decision(doc, source)
        with self.assertRaisesRegex(ValueError, 'installed'):
            review.file_decision(doc, b'other')

    def test_owner_links_cannot_be_substituted_by_global_archive_members(self):
        files = {'index': b'credits', 'terms': b'license'}
        package = dict(reviewedTopLevelLicense='Apache-2.0 AND ISC', notices=list(files))

        def compare():
            return review.documents.related(files, {'owner': package}, 'owner', 'index', 'Apache-2.0 AND ISC',
                                            ['terms'])

        self.assertEqual(compare()['retain']['terms'], review.digest(files['terms']))
        with patch.dict(package, notices=['index']), self.assertRaisesRegex(ValueError, 'Missing context'):
            compare()
        with patch.dict(package, reviewedTopLevelLicense='ISC'), self.assertRaisesRegex(ValueError, 'Missing context'):
            compare()
        del files['terms']
        with self.assertRaisesRegex(ValueError, 'Missing context'):
            compare()

    def test_cc_dedication_controls_only_the_two_quoted_codes(self):
        docs = review.documents
        files = {docs.AUDIT + name: (review.ROOT / 'rust/audit/notices' / name).read_bytes()
                 for name in ('data-17.md', 'data-resolution.md')}
        by = docs.AUDIT + 'data-resolution.md'
        rows = docs.legal_codes(files)
        self.assertEqual(rows[by]['selection'], 'CC0-1.0')
        self.assertEqual(rows[by]['publisherSha256'], docs.CC_BY)
        self.assertNotEqual(rows[by]['sha256'], docs.CC_BY)
        self.assertEqual(rows, docs.legal_codes(files | {by: files[by] + b'other material'}))
        with self.assertRaisesRegex(ValueError, 'Creative Commons'):
            docs.legal_codes(files | {by: files[by].replace(b'More_considerations', b'Additional guidance')})

    def test_template_forms_keep_the_entire_disclaimer(self):
        docs = review.documents
        notices = review.ROOT / 'rust/audit/notices'
        isc = b''.join((notices/'data-17.md').read_bytes().splitlines(keepends=True)[305:318])
        docs.isc_template(isc)
        with self.assertRaisesRegex(ValueError, 'ISC wording'):
            docs.isc_template(isc.replace(b'THE AUTHOR ', b'THE AUTHORS '))
        mit = (notices/'accesskit-MIT').read_bytes()
        reference = ' '.join(mit.decode().split())
        self.assertEqual(docs.mit_template(mit, reference), 'MIT')
        self.assertEqual(docs.mit_template(mit.rstrip()[:-1], reference), 'MIT without final period')
        with self.assertRaisesRegex(ValueError, 'Different MIT'):
            docs.mit_template(mit.replace(b'NONINFRINGEMENT', b'CHANGED'), reference)

    def test_font_notice_alone_does_not_replace_the_font_copyright(self):
        copies = {n: (review.ROOT / 'rust/assets/fonts' / n).read_bytes()
                  for n in ('OFL-1.1.txt', 'OFL-CJK-1.1.txt')}
        fonts = {str(i): dict(license='OFL-1.1', copyright='synthetic', notice='OFL-1.1.txt') for i in range(5)}
        fonts['0']['notice'] = 'OFL-CJK-1.1.txt'
        self.assertEqual(review.documents.font_notices(copies, fonts)['OFL-CJK-1.1.txt'], {'0': 'synthetic'})
        with patch.dict(fonts['0'], copyright=''), self.assertRaisesRegex(ValueError, 'font credit'):
            review.documents.font_notices(copies, fonts)
        copies['OFL-1.1.txt'] += b'Changed'
        with self.assertRaisesRegex(ValueError, 'OFL'):
            review.documents.font_notices(copies, fonts)

    def test_new_cargo_text_requires_an_explicit_treatment(self):
        path = 'crates/adler2-2.0.1/LICENSE-MIT'
        files = {path: b'license', 'crates/package/novel': b'new'}
        with self.assertRaisesRegex(ValueError, 'Unreviewed Cargo notice'):
            review.documents.cargo(files, {}, {path: 'MIT'}, {}, {}, {})

    def test_donor_review_rejects_reassigned_excerpts(self):
        rows = {'source-notices/example.txt': dict(treatment='MIT-primary')}
        with self.assertRaisesRegex(ValueError, 'Changed MIT-primary set'):
            review.documents.donor_excerpts({}, rows)
