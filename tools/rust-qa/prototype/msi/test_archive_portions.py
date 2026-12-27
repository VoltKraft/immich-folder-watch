"""Regression cases for evidence that cannot be inferred from package-wide license choices."""
import io
import tarfile
import unittest

import archive_portions as review


class ArchivePortions(unittest.TestCase):
    def test_exact_bounds_required_even_if_slice_reaches_eof(self):
        item = dict(start=2, bytes=2, sha256=review.digest(b'bc'))
        self.assertEqual(review.source_range(b'aabc', item, b'bc'), dict(start=2, bytes=2))
        for change in (dict(start=-2), dict(bytes=3), dict(sha256=review.digest(b'ab'))):
            with self.assertRaisesRegex(ValueError, 'source passage'):
                review.source_range(b'aabc', item | change, b'bc')

    def test_projection_is_the_actual_source_and_needs_the_originating_package(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w') as bundle:
            entry = tarfile.TarInfo('demo-1/source')
            entry.size = 3
            bundle.addfile(entry, io.BytesIO(b'abc'))
        data = buf.getvalue()
        key = 'source-notices/' + review.digest(b'a') + '.txt'
        meta = dict(sha256=review.digest(b'abc'), ranges=[dict(sha256=review.digest(b'a'), start=0, bytes=1)])
        record = dict(archiveSha256='upstream', sourceProjection=dict(archiveSha256=review.digest(data)),
                      sourceAttributions={'source': meta}, notices=[key])

        def check(info, owner='demo v1'):
            return review.owner_sources(data, 'demo v1', info, {key: b'a'}, {key: dict(packages=[owner])})

        self.assertEqual(check(record)['excerpts'][key][0]['source'], 'source')
        with self.assertRaisesRegex(ValueError, 'kit archive'):
            check(record | dict(sourceProjection=dict(archiveSha256='another kit')))
        with self.assertRaisesRegex(ValueError, 'owner'):
            check(record, 'other v1')
        with self.assertRaisesRegex(ValueError, 'owner'):
            check(record | dict(notices=[]))
        meta['sha256'] = review.digest(b'abd')
        with self.assertRaisesRegex(ValueError, 'Different source'):
            check(record)

    def test_every_owner_needs_a_full_grant_in_its_own_notices(self):
        files = {'crates/a/LICENSE': b'grant and disclaimer', 'crates/b/LICENSE': b'grant\nand disclaimer',
                 'repository/collated.md': b'grant and disclaimer'}
        row = dict(packages=['a', 'b'], credits=list(files))
        owners = {name: dict(reviewedTopLevelLicense='MIT', notices=[f'crates/{name}/LICENSE',
                                                                    'repository/collated.md']) for name in 'ab'}
        expected = b'grant and disclaimer'
        self.assertEqual(review.owner_grants(files, owners, row, expected)['b'], ['crates/b/LICENSE'])
        for bad in (dict(notices=[]), dict(reviewedTopLevelLicense='Apache-2.0')):
            with self.assertRaisesRegex(ValueError, 'permission'):
                review.owner_grants(files, owners | {'b': owners['b'] | bad}, row, expected)
        files['crates/b/LICENSE'] = b'grant'
        with self.assertRaisesRegex(ValueError, 'permission'):
            review.owner_grants(files, owners, row, expected)

    def test_vector_only_two_links_change(self):
        prefix = b'x' * 183 + b'\ny\n'
        last = b' point size.\n'
        donor = prefix + b' [`Point`] [`Size`].\n'
        self.assertEqual(len(donor), 207)
        text = b'heading\n\n' + prefix + last
        original = b' ' * 375 + donor
        self.assertEqual(review.vector_paragraph(text, original)['paragraphSha256'], review.digest(donor))
        for data in (text.replace(b'y', b'z'), text + b'another line\n'):
            with self.assertRaises(ValueError):
                review.vector_paragraph(data, original)

    def test_preserve_three_distinct_grants_in_one_xcb_notice(self):
        lines = (review.ROOT / 'rust/audit/notices/data-followup.md').read_bytes().splitlines(keepends=True)
        self.assertEqual([x['first'] for x in review.composite_terms(lines)], [622, 646, 667])
        for first, last in ((622, 644), (646, 665), (667, 685)):
            with self.assertRaisesRegex(ValueError, 'composite grant'):
                review.composite_terms(lines[:first-1] + [b''] * (last-first+1) + lines[last:])

    def test_protocol_references_and_separate_utility_source(self):
        lines = [b'#### common\n'] * 1087
        lines[557] = b'advertising'
        lines[599] = b'#### ' + b', '.join(str(i).encode() + b'.xml' for i in range(32))
        lines[600] = b'COPYING'
        lines[1086] = b'utility advertising'
        parts = [dict(subject='XCB notices', first=n, last=n, sha256=review.digest(lines[n-1]))
                 for n in (558, 601, 1087)]
        source = {'COPYING': b'advertising', **{f'{i}.xml': b'COPYING' for i in range(32)}}
        self.assertEqual(review.xcb(lines, parts, source, lines[-1])['0.xml']['grantFirst'], 558)
        with self.assertRaisesRegex(ValueError, 'XRM notice'):
            review.xcb(lines, parts, source, b'util')
        with self.assertRaisesRegex(ValueError, 'XCB file'):
            review.xcb(lines, parts, source | {'5.xml': b'other'}, lines[-1])
        with self.assertRaisesRegex(ValueError, 'coverage'):
            review.xcb(lines, parts, source | {'33.xml': b'COPYING'}, lines[-1])
        lines[-1] = b'utility'
        parts[-1]['sha256'] = review.digest(lines[-1])
        with self.assertRaisesRegex(ValueError, 'promotion restriction'):
            review.xcb(lines, parts, source, lines[-1])

    def test_only_direct_mit_choices(self):
        for text in (b'/* SPDX-License-Identifier: Apache-2.0 OR MIT */',
                     b'Copyright 2013 Google Inc.\n// Distributed under MIT license.'):
            self.assertTrue(review.direct_choice(text))
        for text in (b'Copyright. Licensed under the Apache license. Also see MIT.',
                     b'// SPDX-License-Identifier: MIT AND Apache-2.0',
                     b'# SPDX-License-Identifier: MIT-0', b'## Credits\nMIT License'):
            self.assertFalse(review.direct_choice(text))
