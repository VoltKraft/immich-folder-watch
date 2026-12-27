"""Synthetic source and receipt checks. No compiler or Windows programs run here."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mingw_crt_headers as crt


class CrtHeaderReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for path, text in [(crt.WINE, 'Wine project, placed in the Public Domain'),
                           (crt.GCC, 'GNU General Public License'), (crt.CLANG, 'Clang')]:
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)

    def test_header_review_rejects_lost_dedication_and_unexpected_lgpl(self):
        names = {crt.GCC, crt.CLANG, crt.WINE}
        crt.review_headers(self.root, names, {crt.GCC, crt.WINE})
        (self.root / crt.WINE).write_text('Wine project')
        with self.assertRaisesRegex(ValueError, 'license markers'):
            crt.review_headers(self.root, names, {crt.GCC, crt.WINE})
        (self.root / crt.WINE).write_text('Wine project, placed in the Public Domain')
        (self.root / crt.CLANG).write_text('GNU Lesser General Public License')
        with self.assertRaisesRegex(ValueError, 'license markers'):
            crt.review_headers(self.root, names, {crt.GCC, crt.WINE})

    def test_control_must_reproduce_bytes_and_deps_and_restore_header(self):
        for drift in ('digest', 'extra', 'unchanged', 'missing-clang', 'none'):
            with self.subTest(drift=drift):
                def compile_stub(root, arch, source, group):
                    if (root / crt.GCC).exists():
                        return dict(inputs=[crt.GCC, crt.CLANG, crt.WINE], objectSha256='a')
                    inputs = {'extra': [crt.CLANG, 'other.h'], 'unchanged': [crt.GCC, crt.CLANG],
                              'missing-clang': []}.get(drift, [crt.CLANG])
                    return dict(inputs=[*inputs, crt.WINE], objectSha256='b' if drift == 'digest' else 'a')

                with patch.object(crt, 'rebuild', compile_stub), patch.object(
                        crt, 'sources', return_value={str(i): 'mingw32' for i in range(7)}):
                    if drift == 'none':
                        self.assertEqual(len(crt.audit(self.root, 'aarch64')), 7)
                    else:
                        with self.assertRaisesRegex(ValueError, 'stdarg.h control'):
                            crt.audit(self.root, 'aarch64')
                self.assertTrue((self.root / crt.GCC).exists())

    def test_role_specific_receipts_reject_missing_duplicate_or_changed_member(self):
        for arch, count in [('x86_64', 34), ('aarch64', 26)]:
            rows = {src: dict(member=src, objectSha256='a') for src in crt.sources(arch)}
            self.assertEqual(len(rows), count)
            desktop = [dict(object=src, library='libmingwex.a', objectSha256='a') for src in rows]
            worker = [row for row in desktop if row['object'] not in crt.EDITOR_ONLY]
            self.assertEqual(len(worker), count - 3)
            crt.compare_objects(rows, desktop, 'desktop')
            crt.compare_objects(rows, worker, 'worker')
            for bad in [worker, desktop + desktop[:1], [dict(desktop[0], objectSha256='b'), *desktop[1:]]]:
                with self.assertRaisesRegex(ValueError, 'retained MinGW'):
                    crt.compare_objects(rows, bad, 'desktop')

    def test_header_outside_source_and_release_roots_is_rejected(self):
        source = self.root / 'crt/test.c'
        source.parent.mkdir()
        source.touch()
        build = source.parent / 'build'
        build.mkdir()
        (self.root / 'unexpected.h').touch()
        (build / 'inputs.d').write_text('result.o: ../test.c ../../unexpected.h')
        with self.assertRaisesRegex(ValueError, 'Undeclared compiler input'):
            crt.dependencies(self.root, build, 'test.c')


if __name__ == '__main__':
    unittest.main()
