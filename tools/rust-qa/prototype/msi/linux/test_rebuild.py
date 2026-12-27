"""Portable controls for the distinction between an original product and a replay."""
import json
from itertools import pairwise, permutations
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import rebuild as check


class OfflineReplay(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_only_full_history_supplies_the_version(self):
        for label, product in check.PRODUCTS.items():
            identity = product.revision + '\n' + product.tree
            full = ['false', identity, label, product.parent, '']
            shallow = ['true', identity, '1', '']
            for values, expected, count in [(full, False, int(label)), (shallow, True, 1)]:
                with self.subTest(label=label, shallow=expected), patch.object(check, 'git', side_effect=values):
                    self.assertEqual(check.history(product, self.home, shallow=expected), count)
            for values in [shallow, ['false', identity, '1'], ['false', 'wrong'],
                           [*full[:3], 'other'], [*full[:4], ' M changed']]:
                with patch.object(check, 'git', side_effect=values), self.assertRaises(ValueError):
                    check.history(product, self.home, shallow=False)

    def test_reject_other_commit_before_reading_any_archive(self):
        for selected, actual in permutations(check.PRODUCTS.values(), 2):
            identity = actual.revision + '\n' + actual.tree
            with patch.object(check, 'git', side_effect=['false', identity]), self.assertRaisesRegex(
                    ValueError, 'Different product commit'):
                check.original(selected, self.home, self.home, self.home)

    def test_candidate_pairs_and_source_kits_cannot_be_interchanged(self):
        products = sorted(check.PRODUCTS.values(), key=lambda p: p.count)
        for first, second in pairwise(products):
            self.assertEqual(second.installer['old.msi'], first.linked['prototype.msi'])
            self.assertEqual(second.installer['old-build.json'], first.installer['new-build.json'])
        for product, wrong in permutations(products, 2):
            for field in ('kit', 'manifest', 'receipt', 'companion', 'portable'):
                self.assertNotEqual(getattr(product, field), getattr(wrong, field))
            with self.assertRaises(ValueError):
                check.programs.check_package(product.revision, wrong.portable, product.images)
            with self.assertRaises(ValueError):
                check.programs.check_package(product.revision, product.portable, wrong.images)

    def test_package_and_installer_records_must_belong_to_one_product(self):
        for label, product in check.PRODUCTS.items():
            self.assertEqual(product.version, '0.2.' + label)
            self.assertEqual(set(product.images), {row[0] for row in check.PE.values()})
            check.programs.check_package(product.revision, product.portable, product.images)
            self.assertEqual(product.installer, getattr(check.installers, 'RUST_' + label))
            for digest in (product.kit, product.manifest, product.receipt, product.companion,
                           *product.linked.values(), *product.images.values(), product.portable):
                self.assertRegex(digest, r'^[0-9a-f]{64}$')

    def test_never_inherit_external_git_selection_or_online_mode(self):
        with patch.dict('os.environ', GIT_DIR='/other', GIT_WORK_TREE='/wrong', CARGO_NET_OFFLINE='false'):
            env = check.environment()
            self.assertNotIn('GIT_DIR', env)
            self.assertNotIn('GIT_WORK_TREE', env)
            self.assertEqual(env['GIT_ALLOW_PROTOCOL'], '')
            self.assertEqual(env['GIT_NO_LAZY_FETCH'], '1')
            self.assertEqual(env['CARGO_NET_OFFLINE'], 'true')

    def test_only_host_writer_hash_may_differ(self):
        original = dict(writerSha256='a'*64, version='0.2.2858', readback={'columns': 104})
        actual = dict(original, writerSha256='b'*64)
        check.compare_build(original, actual, 'b'*64)
        for modified in (original, dict(actual, version='0.2.1'), dict(actual, readback={'columns': 103})):
            with self.assertRaisesRegex(ValueError, 'readback'):
                check.compare_build(original, modified, 'b'*64)

    def test_comparison_rechecks_actual_images_and_keeps_original_metadata_separate(self):
        records = self.home / 'kit/reference'
        records.mkdir(parents=True)
        work = self.home / 'work'
        target = work / 'cross-build/target' / check.replay.GNULLVM / 'release'
        target.mkdir(parents=True)
        product = check.PRODUCTS['2858']
        sources = dict(revision=product.revision, target=check.replay.GNULLVM,
                       starterTarget=check.replay.TARGET, workspaceProjection=check.replay.HOST)
        for key, name in [('workerSources', 'worker-sources'), ('desktopVendor', 'desktop-vendor'),
                          ('workerVendor', 'worker-vendor')]:
            path = records / (name + '.json')
            path.write_bytes(b'{}')
            sources[key + 'Sha256'] = check.replay.digest(path)
        (work / 'sources.json').write_text(json.dumps(sources))
        (work / 'worker-sources.json').write_bytes(b'{}')
        expected = {}
        for role, (image, name) in check.PE.items():
            current = work / 'programs' / ('prototype-' + role)
            current.mkdir(parents=True)
            for path in (current / image, target / image):
                path.write_bytes(role.encode())
            digest = expected[image] = check.replay.digest(target / image)
            key = 'executableSha256' if role == 'desktop' else 'sha256'
            for path, value in ((records / (role + '.json'), 'old'), (current / name, 'new')):
                link = dict(replaySha256=digest, objects=[], inputs={'rust.rlib': value})
                path.write_text(json.dumps({key: digest, 'target': check.replay.GNULLVM, 'gnullvm': link}))
        (work / 'programs/prototype-worker/sources.json').write_bytes(b'{}')
        comparison = check.replay.compare_cross(records, work / 'programs')
        receipt = work / 'pe-comparison.json'
        receipt.write_text(json.dumps(comparison))
        pairs = {product.revision: (product.portable, expected)}
        with patch.object(check, 'history', return_value=1), patch.dict(check.programs.PACKAGES, pairs):
            result = check.checked_replay(product, records.parent, work)
            for row in result['programs'].values():
                self.assertTrue(row['identical'])
                self.assertNotEqual(row['freshReceiptSha256'], row['originalReceiptSha256'])
            receipt.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'PE comparison'):
                check.checked_replay(product, records.parent, work)
            receipt.write_text(json.dumps(comparison))
            (target / image).write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'Different'):
                check.checked_replay(product, records.parent, work)


if __name__ == '__main__':
    unittest.main()
