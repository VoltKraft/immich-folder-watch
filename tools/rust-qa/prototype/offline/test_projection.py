"""Both offline source kits must omit superseded archives even under other names."""
import copy
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

import kit
import projection


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        review = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'kit_sources.py'))
        self.names = {name + '.crate': value for name, value in review['DERIVED'].items()}
        base = kit.kit_base64
        self.names[base.FILE] = base.FILTERED
        self.upstream = {**review['PINS'], base.NAME: base.ORIGINAL}
        self.names.update(kit.kit_fixtures.REDUCED)
        self.upstream.update({k.removesuffix('.crate'): v for k, v in kit.kit_fixtures.ORIGINALS.items()})
        self.paths = {projection.REGISTRY + '/' + name: value for name, value in self.names.items()}
        self.manifest = dict(revision='a' * 40,
                             inputs=dict(registry=projection.REGISTRY, registryArchives=len(self.names),
                                         projectedArchives=self.names,
                                         files={k: dict(sha256=v) for k, v in self.paths.items()}),
                             files={'inputs/' + k: v for k, v in self.paths.items()})

    def test_current_and_historical_selection_uses_the_requested_git_tree(self):
        with patch.object(kit, 'git', return_value=b'tools/rust-qa/kit-sources.json'):
            kit.verify_projection(self.manifest)
            previous = copy.deepcopy(self.manifest)
            del previous['inputs']['projectedArchives']
            with self.assertRaisesRegex(ValueError, 'Different projected'):
                kit.verify_projection(previous)
        with patch.object(kit, 'git', return_value=b''):
            kit.verify_projection(previous)
            with self.assertRaisesRegex(ValueError, 'historical source kit'):
                kit.verify_projection(self.manifest)

    def test_older_revision_and_current_replay_require_their_own_archive_sets(self):
        old = copy.deepcopy(self.manifest)
        for name, digest in kit.kit_fixtures.ORIGINALS.items():
            del old['inputs']['projectedArchives'][name]
            path = projection.REGISTRY + '/' + name
            old['files']['inputs/' + path] = digest
            old['inputs']['files'][path]['sha256'] = digest
        with patch.object(kit, 'git', side_effect=[b'marker', b'base', b'']):
            kit.verify_projection(old)
        with self.assertRaisesRegex(ValueError, 'Different projected'):
            projection.verify(old)
        with self.assertRaisesRegex(ValueError, 'Different projected'):
            projection.verify(self.manifest, filtered_fixtures=False)
        base = kit.kit_base64
        del old['inputs']['projectedArchives'][base.FILE]
        path = projection.REGISTRY + '/' + base.FILE
        old['files']['inputs/' + path] = base.ORIGINAL
        old['inputs']['files'][path]['sha256'] = base.ORIGINAL
        with patch.object(kit, 'git', side_effect=[b'marker', b'', b'']):
            kit.verify_projection(old)
        with self.assertRaisesRegex(ValueError, 'Different projected'):
            projection.verify(old)
        with self.assertRaisesRegex(ValueError, 'Different projected'):
            projection.verify(self.manifest, filtered_base64=False)
        old['inputs']['projectedArchives'][base.FILE] = base.FILTERED
        with self.assertRaisesRegex(ValueError, 'unfiltered'):
            projection.verify(old, filtered_fixtures=False)

    def test_reject_renamed_original_duplicate_or_missing_archive(self):
        for name, upstream in self.upstream.items():
            filename = name + '.crate'
            path = 'inputs/' + projection.REGISTRY + '/' + filename
            for extra in (upstream, self.names[filename]):
                data = copy.deepcopy(self.manifest)
                data['files']['inputs/unrelated.backup'] = extra
                with self.subTest(name=name, extra=extra), self.assertRaisesRegex(ValueError, 'unfiltered'):
                    projection.verify(data)
            data = copy.deepcopy(self.manifest)
            del data['files'][path]
            with self.assertRaisesRegex(ValueError, 'Missing'):
                projection.verify(data)

    def test_registry_count_includes_projected_archives(self):
        self.manifest['inputs']['registryArchives'] = 0
        with self.assertRaisesRegex(ValueError, 'archive count'):
            projection.verify(self.manifest)

    def test_input_receipt_and_physical_files_must_agree(self):
        for path in self.paths:
            data = copy.deepcopy(self.manifest)
            data['inputs']['files'][path]['sha256'] = 'b' * 64
            with self.assertRaisesRegex(ValueError, 'Input record differs'):
                projection.verify(data)
