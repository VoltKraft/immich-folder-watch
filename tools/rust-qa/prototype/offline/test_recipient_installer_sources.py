"""Test the separate recipient source comparison without downloading compiler inputs."""
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import recipient_installer_sources as sources
from recipient_installer_sources import digest, imports
import recipient_outputs
import test_recipient_installer as fixtures


def archive(path, files):
    with tarfile.open(path, 'w:gz' if path.suffix == '.crate' else 'w') as package:
        for name, raw in files.items():
            item = tarfile.TarInfo(name)
            item.size = len(raw)
            package.addfile(item, BytesIO(raw))
    return digest(path.read_bytes())


class ImportSources(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.bundle, self.rebuilt = self.root / 'sources.tar', self.root / 'rebuilt.json'
        self.notices = {'license-mit': b'MIT', 'license-apache-2.0': b'Apache'}
        hashes = {name: digest(raw) for name, raw in self.notices.items()}
        common = imports.inputs.manifest(hashes)
        tools = {name: name.encode() for name in sources.git_imports.GNU}
        hashes.update({name: digest(raw) for name, raw in tools.items()})
        pin = archive(self.bundle, self.notices | tools | {'source-sha256.txt': common})
        self.enterContext(patch.object(imports, 'SELECTION', pin))
        self.enterContext(patch.object(imports.inputs, 'SOURCE_DIGEST', digest(common)))
        self.enterContext(patch.object(sources.git_imports, 'CONTENTS', digest(imports.inputs.manifest(hashes))))
        self.libraries = {key: key.encode() for key in imports.EXPECTED}
        self.enterContext(patch.object(imports, 'EXPECTED', {k: digest(v) for k, v in self.libraries.items()}))
        result = dict(sourceTarSha256=pin, rebuilt=imports.EXPECTED, signatures=1)
        self.rebuilt.write_bytes(json.dumps(result).encode())
        self.enterContext(patch.object(sources, 'REBUILT', digest(self.rebuilt.read_bytes())))

    def compare(self, change=None):
        records = {}
        for target, image in self.libraries.items():
            crate = 'windows_' + target + '-0.52.6'
            path = self.root / (crate + '.crate')
            vcs = dict(git=dict(sha1=imports.inputs.REVISION), path_in_vcs='crates/targets/' + target)
            files = self.notices | {imports.library(target): image, '.cargo_vcs_info.json': json.dumps(vcs).encode()}
            if change and target == 'i686_gnullvm':
                files[change] = b'{}'
            pin = archive(path, {crate + '/' + name: data for name, data in files.items()})
            records['inputs/' + path.name] = ('test', pin)
        return sources.microsoft(self.bundle, self.rebuilt, self.root, records)

    def test_three_imports_and_original_terms(self):
        result = self.compare()
        self.assertEqual(result['libraries'], imports.EXPECTED)
        self.assertEqual(set(result['notices']), self.notices.keys())
        self.assertEqual(result['sourceFiles'], 5)
        for key in (*self.notices, imports.library('i686_gnullvm'), '.cargo_vcs_info.json'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'library or notice'):
                self.compare(key)

    def test_reject_changed_sources_and_unrelated_reconstruction(self):
        for path in (self.rebuilt, self.bundle):
            raw = path.read_bytes()
            path.write_bytes(raw + b'changed')
            with self.subTest(name=path.name), self.assertRaisesRegex(ValueError, 'Different'):
                self.compare()
            path.write_bytes(raw)
        with patch.object(imports.inputs, 'SOURCE_DIGEST', '0'*64), self.assertRaisesRegex(ValueError, 'manifest'):
            self.compare()


class RecipeSources(TestCase):
    def setUp(self):
        self.case = case = fixtures.InstallerOnly()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.pin = case.prepare()
        self.early = case.root / 'restored'
        self.listing_sha = digest(case.listing.read_bytes())
        self.enterContext(patch.object(recipient_outputs, 'ROOT', case.root))
        self.reconstruct = self.enterContext(patch.object(sources.project.inputs, 'reconstruct', return_value={}))
        self.windows = self.enterContext(patch.object(sources, 'microsoft', return_value={'matched': 3}))
        self.wix = self.enterContext(patch.object(sources, 'verify_wix', return_value={'textFiles': 1033}))

    def restore(self, pin):
        c = self.case
        sources.restore(c.rev, c.listing, pin, c.archives, self.early)

    def verify(self):
        c = self.case
        return sources.verify(c.rev, self.early, c.root, c.root / 'imports', c.root / 'rebuilt',
                              c.root / 'wix', c.out, self.pin)

    def test_project_first_and_checked_recipe(self):
        c = self.case
        (c.archives / (c.rows[fixtures.FINAL]['name'] + '.zip')).unlink()
        with self.assertRaisesRegex(ValueError, 'listing'):
            self.restore('0'*64)
        self.assertFalse(self.early.exists())
        self.restore(self.listing_sha)
        result = self.verify()
        self.assertEqual(result['reportSha256'], self.pin)
        self.assertEqual(result['windowsRs'], {'matched': 3})
        self.assertEqual(result['wix'], {'textFiles': 1033})
        self.wix.assert_called_once_with(c.root / 'wix', json.loads((c.out / 'build.json').read_bytes())['sourceBinder'])
        self.reconstruct.assert_called_once()
        for key in ('accessVerified', 'distributionApproved', 'independentRecipientVerified',
                    'nativeBuildVerified', 'completeSourceDeliveryVerified'):
            self.assertIs(result[key], False)

    def test_no_result_on_different_recipe_pack_or_manifest(self):
        self.restore(self.listing_sha)
        for path in (self.case.out / 'installer-inputs.json', self.case.out / 'project.pack',
                     self.case.out / 'build.json', self.early / 'inputs.json'):
            raw = path.read_bytes()
            path.write_bytes(raw + b' ')
            with self.subTest(name=path), self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(raw)
        self.windows.assert_not_called()
        self.wix.assert_not_called()
