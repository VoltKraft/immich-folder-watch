"""Synthetic controls for matching replay evidence to separately listed sources."""
from io import BytesIO
from pathlib import Path
import runpy
import tarfile
import unittest
from zipfile import ZipFile

review = runpy.run_path(str(Path(__file__).with_name('replay_sources.py')))
sha = review['sha']
CRATE = 'artifacts/rust/assessment-cache/registry/cache/reviewed/demo.crate'
COPY = 'artifacts/rust/cargo-home/registry/cache/ifw-originals/demo.crate'


def cache(*items):
    raw = BytesIO()
    with tarfile.open(fileobj=raw, mode='w') as archive:
        for name, data in items:
            item = tarfile.TarInfo(name)
            item.size = len(data)
            archive.addfile(item, BytesIO(data))
    return raw.getvalue()


def report(outputs):
    raw = BytesIO()
    with ZipFile(raw, 'w') as z:
        z.writestr('SHA256SUMS', ''.join(f'{sha(v)}  {k}\n' for k, v in outputs.items()))
        z.writestr(review['BUILD'], outputs[review['BUILD']])
    return raw.getvalue()


class ReplayTests(unittest.TestCase):
    def test_identical_copies_count_twice_but_satisfy_one_pin(self):
        raw = cache((CRATE, b'a'), (COPY, b'a'))
        self.assertEqual(review['check_cache'](raw, {CRATE: sha(b'a')}), 2)

    def test_reject_conflicting_copy_in_either_order(self):
        for first, second in ((CRATE, COPY), (COPY, CRATE)):
            with self.subTest(first=first), self.assertRaisesRegex(ValueError, 'Unexpected original'):
                review['check_cache'](cache((first, b'a'), (second, b'b')), {CRATE: sha(b'a')})

    def test_reject_duplicate_path_even_when_identical(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            review['check_cache'](cache((CRATE, b'a'), (CRATE, b'a')), {CRATE: sha(b'a')})

    def test_reject_missing_source(self):
        with self.assertRaisesRegex(ValueError, 'Missing source'):
            review['check_cache'](cache(), {CRATE: sha(b'a')})

    def test_match_product_even_if_driver_differs_and_candidate_run_failed(self):
        row = dict(driver='driver', revision='control', source_run='10', source_id='80', source_sha256='a')
        run = dict(workflow='linux', id='10', revision='control', outcome='failure',
                   artifacts=[dict(name=review['SOURCE'], id='80', digest='sha256:a')])
        self.assertEqual(review['product_run']([run], row), run)
        for field, value in [('revision', 'driver'), ('source_id', '81'), ('source_sha256', 'b')]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Wrong source'):
                review['product_run']([run], row | {field: value})

    def test_named_source_rejects_swapped_archives_and_missing_local_manifest(self):
        packages = {'demo v1': {'archiveSha256': 'a'}, 'app v0': {}}
        pins = {'first/demo-1.crate': 'a', 'second/other-1.crate': 'b'}
        self.assertEqual(review['check_packages'](packages, pins, {'app v0'}), 1)
        with self.assertRaisesRegex(ValueError, 'Unknown local'):
            review['check_packages'](packages, pins, {'app v1'})
        packages['demo v1']['archiveSha256'] = 'b'
        with self.assertRaisesRegex(ValueError, 'Different source'):
            review['check_packages'](packages, pins, {'app v0'})

    def test_report_covers_receipt_and_both_outputs(self):
        outputs = {review['TAR']: b'tar', review['BUILD']: b'build', review['BUNDLE']: b'bundle'}
        data = report(outputs)
        row = dict(report_sha256=sha(data), portable_sha256=sha(b'tar'), bundle_sha256=sha(b'bundle'))
        review['verify_report'](row, data, outputs)
        for key in outputs:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Different replay'):
                review['verify_report'](row, data, outputs | {key: b'changed'})
        with self.assertRaisesRegex(ValueError, 'Changed replay'):
            review['verify_report'](row, data + b'changed', outputs)


if __name__ == '__main__':
    unittest.main()
