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
