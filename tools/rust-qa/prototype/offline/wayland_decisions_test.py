"""Offline regression tests for mixed Wayland sources and their explicit SPDX relationships."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import wayland_decisions as review
finally:
    sys.path.pop(0)


TEXT = review.KDE + 'LICENSES/LGPL-2.1-or-later.txt'
XML = 'crates/wayland-protocols-misc-0.3.12/protocols/server-decoration.xml'


class WaylandSources(unittest.TestCase):
    def test_exact_cache_layout_for_each_generation(self):
        for reduced, home in [(False, 'assessment-cache'), (True, 'cargo-home')]:
            with patch.object(review.native, 'projected_sources', return_value=reduced):
                paths = review.archive_names('a' * 40)
            self.assertEqual(set(paths.values()), review.ARCHIVES.keys())
            self.assertEqual(len(paths), 6)
            for path, key in paths.items():
                self.assertEqual(path, 'artifacts/rust/' + home + '/registry/cache/reviewed/'
                                 + key.replace(' v', '-') + '.crate')

    def test_authenticate_before_accessing_kit(self):
        with tempfile.TemporaryDirectory() as work:
            worksheet = Path(work) / 'sheet.json'
            worksheet.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'Different worksheet'):
                review.review(Path(work) / 'missing', worksheet, 'a' * 40, 'b' * 64)

    def test_server_decoration_reuses_plasma_license(self):
        xml = b'<protocol><copyright>SPDX-License-Identifier: LGPL-2.1-or-later</copyright></protocol>'
        copyrights = {}
        self.assertEqual(review.xml_grant(XML, xml, copyrights), dict(license=review.LGPL, text=TEXT))
        self.assertEqual(set(copyrights), {XML})
        for altered in [xml.replace(b'LGPL-2.1-or-later', b'MIT-0'),
                        xml.replace(b'LGPL-2.1-or-later', b'MIT\nSPDX-License-Identifier: LGPL-2.1-or-later')]:
            with self.assertRaises(ValueError):
                review.xml_grant(XML, altered, {})

    def test_only_the_reviewed_fullscreen_shell_can_omit_its_attribution(self):
        path = review.KDE + 'src/protocols/fullscreen-shell.xml'
        with self.assertRaisesRegex(ValueError, 'without attribution'):
            review.xml_grant(path, b'<protocol/>', {})

    def test_preserve_complete_permission_and_disclaimer(self):
        source = review.native.QA.parents[1] / review.WESTON.removeprefix('repository/')
        body = source.read_text(encoding='utf-8').split('For libbacklight.c:')[0]
        self.assertEqual(review.inline_terms(body), review.HPND)
        with self.assertRaisesRegex(ValueError, 'disclaimer'):
            review.inline_terms(body.split('THE COPYRIGHT HOLDERS DISCLAIM')[0])

    def test_unreferenced_backup_still_requires_matching_terms(self):
        path = 'protocols/xx-input-method/xx-input-method-v2.xml'
        files = {path: b'<copyright>text</copyright>', path + '.orig': b'stale <copyright>text</copyright>'}
        review.verify_backup(files)
        files[path + '.orig'] += b'<copyright>another grant</copyright>'
        with self.assertRaisesRegex(ValueError, 'backup'):
            review.verify_backup(files)

    def test_scanner_ignores_undeclared_modules(self):
        files = {'src/lib.rs': b'mod protocol_macro;\nwayland_protocol!( "./input.xml", []);',
                 'src/protocol_macro.rs': b'wayland_scanner::generate_client_code!($path);',
                 'src/xx.rs': b'wayland_protocol!("unused.xml", []);'}
        self.assertEqual(review.scanner_paths(review.EXPERIMENTAL, files), {'input.xml'})
        files['src/lib.rs'] += b'\npub mod xx;'
        self.assertEqual(review.scanner_paths(review.EXPERIMENTAL, files), {'input.xml', 'unused.xml'})

    def test_auxiliary_files_require_both_texts_and_excerpts(self):
        files, evidence, notices = {}, {}, {}
        for i in range(7):
            term = 'CC0-1.0' if i < 2 else 'BSD-3-Clause'
            data = ('# SPDX-License-Identifier: ' + term + '\n').encode()
            name, digest = str(i), review.sha(data)
            files[name] = data
            evidence[name] = dict(sha256=digest, ranges=[dict(sha256=digest, start=0, bytes=len(data))],
                                  observedSpdxLines=[term])
            notices['source-notices/' + digest + '.txt'] = digest
            notices[review.KDE + 'LICENSES/' + term + '.txt'] = 'a' * 64
        self.assertEqual(len(review.additional_terms(review.PLASMA, files, evidence, notices)), 7)
        for omit in notices:
            with self.subTest(omit=omit), self.assertRaises(ValueError):
                review.additional_terms(review.PLASMA, files, evidence, {p: d for p, d in notices.items() if p != omit})
        files['unrecorded'] = files['0']
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            review.additional_terms(review.PLASMA, files, evidence, notices)


class WaylandSPDX(unittest.TestCase):
    def setUp(self):
        self.parents = {review.MISC: 'owner'}
        self.rows = {review.MISC: dict(grants={XML: dict(license=review.LGPL, text=TEXT)}, notices={XML: 'e' * 64})}
        self.entry = dict(name=XML, SPDXID='SPDXRef-Protocol-xml', licenseConcluded=review.LGPL,
                          licenseComments='Original licensing text: ' + TEXT,
                          checksums=[dict(algorithm='SHA256', checksumValue='e' * 64)])
        self.edge = dict(relationshipType='CONTAINS', spdxElementId='owner', relatedSpdxElement=self.entry['SPDXID'])

    def check(self, entries, edges):
        review.verify_spdx(dict(packages=entries, relationships=edges), self.parents, self.rows)

    def test_protocol_has_a_single_correct_parent(self):
        self.check([self.entry], [self.edge])
        for edges in ([], [self.edge] * 2, [dict(self.edge, spdxElementId='wrong')]):
            with self.subTest(edges=edges), self.assertRaisesRegex(ValueError, 'owner'):
                self.check([self.entry], edges)
        with self.assertRaisesRegex(ValueError, 'repeated protocol'):
            self.check([self.entry] * 2, [self.edge])

    def test_spdx_preserves_checksum_term_and_full_grant_destination(self):
        for key, value in [('checksums', []), ('licenseConcluded', 'MIT'), ('licenseComments', XML)]:
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, 'Changed SPDX'):
                self.check([{**self.entry, key: value}], [self.edge])


if __name__ == '__main__':
    unittest.main()
