"""Synthetic source and license decisions for the VM notice supplement."""
import json
from pathlib import Path
import tempfile
import unittest

import vm_notices as n


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.peer = dict(package='fixture v1', targetName='fixture', kinds=['lib'], features=['a', 'b'])
        self.row = dict(reason='compiler-artifact', package_id='registry+example#fixture@1',
                        target=dict(name='fixture', kind=['lib']), features=['a'])

    def select(self):
        return n.selected({'one': json.dumps(self.row).encode()}, [self.peer])

    def test_subset_only(self):
        self.assertEqual(self.select(), ({'one': ['fixture v1']}, {'fixture v1'}))
        self.row['features'].append('other')
        with self.assertRaisesRegex(ValueError, 'external target'):
            self.select()

    def test_other_versions_or_targets_are_separate(self):
        for key, value in [('targetName', 'other'), ('package', 'fixture v2'), ('kinds', ['bin'])]:
            with self.subTest(key=key):
                before = self.peer[key]
                self.peer[key] = value
                with self.assertRaises(ValueError):
                    self.select()
                self.peer[key] = before

    def test_only_the_known_project_probe_can_extend_product_notices(self):
        manifest = dict(packages={}, notices={'repository/LICENSE': 'hash'})
        result = n.coverage(self.root, manifest, {n.TEST}, set())
        self.assertEqual(result[n.TEST]['licenseConcluded'], 'AGPL-3.0-only')
        for packages in [{n.TEST, 'unknown'}, set()]:
            with self.assertRaises(ValueError):
                n.coverage(self.root, manifest, packages, set())
        manifest['notices'].clear()
        with self.assertRaisesRegex(ValueError, 'Missing notices'):
            n.coverage(self.root, manifest, {n.TEST}, set())

    def test_reconstructed_tree_and_upstream_archive_are_independent(self):
        root = self.root / 'realtime-sources/hyper-util'
        root.mkdir(parents=True)
        (root / 'src').write_bytes(b'original')
        expected = n.kit.digest(json.dumps({'src': n.kit.digest(b'original')}, separators=(',', ':')).encode())
        row = dict(compilerTree=dict(originalSha256='archive', compilerTreeSha256=expected, files=1),
                   archiveSha256='archive', notices=['notice'], licenseConcluded='NOASSERTION')
        key = 'hyper-util v0.1.21'
        manifest = dict(packages={key: row}, notices={'notice': 'hash', 'repository/LICENSE': 'hash'})
        args = (self.root, manifest, {n.TEST, key}, {key})
        self.assertEqual(n.coverage(*args)[key]['licenseConcluded'], 'NOASSERTION')
        (root / 'src').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'input tree'):
            n.coverage(*args)
        row['archiveSha256'] = 'another'
        with self.assertRaisesRegex(ValueError, 'upstream source'):
            n.coverage(*args)
