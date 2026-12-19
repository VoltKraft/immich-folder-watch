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
        self.upstream = review['PINS']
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
