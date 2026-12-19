"""Portable tests for the pinned pxfm notice and attribution transform."""

import argparse
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import pxfm
    import pxfm_review as review
finally:
    sys.path.pop(0)


class AttributionTests(unittest.TestCase):
    def test_exact_credit_block_and_variants(self):
        data = pxfm.credits()
        self.assertNotIn(b'\r', data)
        for marker in (b'Copyright (c) 2016, 2017 Lewis Van Winkle',
                       b'Copyright (C) 1993 by Sun Microsystems',
                       b'Copyright (c) 2005 David Schultz',
                       b'Copyright (c) 2018 Jorge Aparicio',
                       b'Copyright Naoki Shibata and contributors',
                       b'Author: Tom Hubrecht', b'exp_dRESS OR',
                       b'---- LLVM Exceptions to the Apache 2.0 License ----'):
            self.assertIn(marker, data)

    def test_windows_checkout_and_altered_terms(self):
        with tempfile.TemporaryDirectory() as folder:
            original = pxfm.credits()
            path = Path(folder) / 'notice.txt'
            with patch.object(pxfm, 'NOTICE', path):
                path.write_bytes(original.replace(b'\n', b'\r\n'))
                self.assertEqual(pxfm.credits(), original)
                path.write_bytes(original.replace(b'exp_dRESS OR', b'EXPRESS OR'))
                with self.assertRaisesRegex(ValueError, 'Different pxfm credits'):
                    pxfm.credits()

    def test_unauthenticated_tree_is_unchanged(self):
        files = {'src/lib.rs': b'/* synthetic */', 'README.md': b'test'}
        snapshot = files.copy()
        with self.assertRaisesRegex(ValueError, 'original pxfm tree'):
            pxfm.project(files)
        self.assertEqual(files, snapshot)

    def test_missing_permission_or_credit(self):
        header = b'Copyright A\n\nThis file is part of B\nPermission text\n*/'
        self.assertIn(b'Permission text', review.check_core(header, header))
        for omitted in (b'Copyright A', b'Permission text'):
            with self.assertRaisesRegex(ValueError, 'CORE-MATH'):
                review.check_core(header, header.replace(omitted, b''))

    def test_reject_incomplete_source_group(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / next(iter(review.INPUTS))).mkdir()
            with self.assertRaisesRegex(ValueError, 'Unexpected source group'):
                review.check_upstream(Path(folder), {}, pxfm.credits())

    def test_reject_untrusted_archive_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'wrong.crate'
            path.write_bytes(b'wrong input')
            with self.assertRaisesRegex(ValueError, 'archive digest'):
                review.read_crate(path, pxfm.UPSTREAM)


class ArchiveTests(unittest.TestCase):
    archive = None

    @classmethod
    def setUpClass(cls):
        if cls.archive is None:
            raise unittest.SkipTest('Pass --archive for the source archive tests')
        cls.original = review.read_crate(cls.archive, pxfm.UPSTREAM)
        cls.output = pxfm.project(cls.original.copy())

    def test_preserve_source_and_reject_second_application(self):
        review.check_projection(self.original, self.output, pxfm.credits())
        self.assertEqual(pxfm.tree(self.output), pxfm.PROJECTED_TREE)
        self.assertEqual(sum(self.original[p] != data for p, data in self.output.items()), 260)
        for path, data in self.output.items():
            if path.endswith('.rs') and Path(path).stem not in pxfm.ROUNDING:
                self.assertEqual(data.count(b'\n'), self.original[path].count(b'\n'))
        with self.assertRaisesRegex(ValueError, 'original pxfm tree'):
            pxfm.project(self.output.copy())

    def test_markers_body_appendix_and_manifest_are_bound(self):
        for path in ('README.md', 'src/gamma/betainc.rs', 'src/powf.rs', 'Cargo.toml'):
            with self.subTest(path=path):
                bad = self.output.copy()
                bad[path] = bad[path][1:]
                with self.assertRaisesRegex(ValueError, 'Unexpected pxfm content'):
                    review.check_projection(self.original, bad, pxfm.credits())

    def test_omitted_rounding_replacement_rejected(self):
        for name in pxfm.ROUNDING:
            path = f'src/rounding/{name}.rs'
            with self.subTest(path=path):
                bad = self.output.copy()
                bad[path] = pxfm.PREFIX + self.original[path]
                with self.assertRaisesRegex(ValueError, 'Unexpected pxfm content'):
                    review.check_projection(self.original, bad, pxfm.credits())

    def test_retained_math_change_rejected(self):
        bad = self.output.copy()
        bad['src/acos.rs'] += b'// unreviewed content'
        with self.assertRaisesRegex(ValueError, 'Unexpected pxfm content'):
            review.check_projection(self.original, bad, pxfm.credits())


class DonorTests(unittest.TestCase):
    sources = None

    def test_full_replay(self):
        if self.sources is None:
            self.skipTest('Pass --archive and --sources for the complete comparison')
        files = review.read_crate(self.archive, pxfm.UPSTREAM)
        sources = review.check_upstream(self.sources, files, pxfm.credits())
        self.assertEqual(len(sources), 646)
        pairs = review.comparisons(files, sources)
        self.assertEqual(len(pairs), 326)
        self.assertEqual(len({name for name, _, _ in pairs}), 106)
        self.assertIn(('powf.rs', 'llvm/libc/src/math/generic/powf.cpp', 79), pairs)
        self.assertIn(('exponents/auxiliary.rs', 'libm/src/math/generic/scalbn.rs', 6), pairs)
        self.assertIn(('gamma/lgamma_rf.rs', 'openlibm/src/e_lgamma_r.c', 6), pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--sources', type=Path)
    args = parser.parse_args()
    if args.sources and not args.archive:
        parser.error('--sources requires --archive')
    tests = [AttributionTests]
    if args.archive:
        ArchiveTests.archive = args.archive
        tests.append(ArchiveTests)
    if args.sources:
        DonorTests.archive = args.archive
        DonorTests.sources = args.sources
        tests.append(DonorTests)
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(t) for t in tests)
    raise SystemExit(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == '__main__':
    main()
