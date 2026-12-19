import unittest
from unittest.mock import patch

import llvm_review as review


class EvidenceTests(unittest.TestCase):
    def test_build_scripts_do_not_hide_target_dependencies(self):
        packages = {name: dict(reviewedTopLevelLicense='MIT', licenseConcluded=review.UNKNOWN)
                    for name in ('shared', 'macro', 'lib')}
        units = [dict(package=name, compiledFor=[context]) for name, context in
                 [('shared', 'host'), ('macro', 'host'), ('shared', 'target'), ('lib', 'target')]]
        result = review.cargo(units, 'target', packages)
        self.assertEqual(result['counts'], dict(both=1, host=1, target=1))
        self.assertEqual(result['counts'], result['unresolved'])
        self.assertEqual(result['inputs']['shared']['sourceChoice'], 'MIT')
        with self.assertRaisesRegex(ValueError, 'target'):
            review.cargo(units, 'another', packages)
        del packages['macro']
        with self.assertRaisesRegex(ValueError, 'Unlisted'):
            review.cargo(units, 'target', packages)

    def test_preassembled_member_requires_byte_identity(self):
        path = 'pregenerated/example.o'
        selection = dict(archSourceCandidates=[], generatedFrom={path: 'source.pl'})
        packages = {'ring v0.17.14': dict(ringTargetSelection=selection, ringSourceInputs={path: 'digest'}),
                    'libsqlite3-sys v0.40.0': dict(retainedNativeInputs={})}
        member = dict(library='libring-example.rlib', object='example.o', objectSha256='digest', mappedBytes=5)
        rows = review.native_objects([member], packages)
        self.assertTrue(rows['example.o']['exactObject'])
        member['objectSha256'] = 'another'
        with self.assertRaisesRegex(ValueError, 'preassembled'):
            review.native_objects([member], packages)

    def test_attribution_search_keeps_years_and_does_not_infer_a_grant(self):
        from io import BytesIO
        from zipfile import ZipFile
        buf = BytesIO()
        with ZipFile(buf, 'w') as bundle:
            bundle.writestr('grant', '// Copyright (c) 2016 Name\nCopyright 2017 Name')
        with ZipFile(BytesIO(), 'w') as notices:
            notices.writestr('credits', 'Example Copyright (c) 2016 Name')
            result = review.credit_lines(notices, buf.getvalue(), ['grant'])
        self.assertEqual(result, {'Copyright (c) 2016 Name': ['credits'], 'Copyright 2017 Name': []})

    def test_only_one_complete_copy_of_the_tray_file(self):
        with patch.object(review, 'TRAY_SHA256', review.digest(b'PNG')):
            self.assertEqual(review.icon(b'xPNG', b'PNG')['offset'], 1)
            for raw in (b'PN', b'PNGPNG'):
                with self.assertRaisesRegex(ValueError, 'tray'):
                    review.icon(raw, b'PNG')

    def test_an_extra_file_or_unsupported_package_decision_stops_review(self):
        def row(name):
            return dict(fileName='./' + name, checksums=[dict(algorithm='SHA256', checksumValue=name)],
                        licenseConcluded=review.UNKNOWN)
        package = dict(row('MSI'), licenseDeclared=review.PROJECT)
        files = [row(n) for n in (review.EDITOR, review.WORKER, review.NOTICES)]
        document = dict(packages=[package], files=files)
        self.assertEqual(len(review.unresolved(document, 'MSI')), 3)
        files.append(files[0])
        with self.assertRaisesRegex(ValueError, 'open files'):
            review.unresolved(document, 'MSI')
        files.pop()
        package['licenseConcluded'] = review.PROJECT
        with self.assertRaisesRegex(ValueError, 'MSI declaration'):
            review.unresolved(document, 'MSI')
