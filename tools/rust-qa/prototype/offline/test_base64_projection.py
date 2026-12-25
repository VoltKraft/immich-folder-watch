"""Private source replacement controls without a checkout cache or product files."""
import io
import json
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import base64_projection as trial


class Base64ProjectionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.originals = root / 'originals.tar'
        self.inventory = root / 'inventory.json'
        self.out = root / 'new.tar'
        self.files = {'src/lib.rs': b'pub fn example() {}', 'LICENSE-MIT': b'Synthetic notice',
                      'README.md': b'Crate\nEnd\n'}
        raw = dict(self.files, **{'icon_CLion.svg': b'Synthetic placeholder',
                                 'README.md': b'Crate\n' + trial.yaml['PROMOTION'] + b'End\n'})
        self.original = trial.kit['_pack'](trial.NAME, raw)
        upstream = root / 'upstream'
        upstream.write_bytes(self.original)
        digest = trial.sha(self.original)
        _, changes = trial.yaml['source_files'](upstream, trial.NAME, digest)
        hashes = {p: trial.sha(b) for p, b in self.files.items()}
        self.record = dict(name='base64', version='0.23.1', archiveSha256=digest, compilerTree=dict(
            originalSha256=digest, files=len(self.files), transformations=changes,
            compilerTreeSha256=trial.sha(trial.yaml['canonical'](hashes))))
        self.filtered = trial.kit['_pack'](trial.NAME, self.files)
        self.tar(self.originals, self.original)
        baseline = root / 'baseline.tar'
        self.tar(baseline, self.filtered)
        pins = patch.multiple(trial, STAGED=trial.sha(baseline.read_bytes()), CRATE=trial.sha(self.filtered))
        pins.start()
        self.addCleanup(pins.stop)

    def tar(self, path, crate, other=b'Other source'):
        with tarfile.open(path, 'w:') as archive:
            for name, data in [(trial.MEMBER, crate), ('other', other)]:
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))

    def stage(self):
        self.inventory.write_text(json.dumps(dict(packages=[self.record])))
        with patch.multiple(trial, ORIGINALS=trial.sha(self.originals.read_bytes()),
                            INVENTORY=trial.sha(self.inventory.read_bytes())):
            return trial.stage(self.originals, self.inventory, self.out)

    def test_exact_promotion_removed_with_code_and_notices_intact(self):
        old = self.originals.read_bytes()
        result = self.stage()
        self.assertEqual(self.originals.read_bytes(), old)
        self.assertFalse(result['distributionApproved'])
        self.assertFalse(result['rebuilt'])
        self.assertEqual(result['unchangedMembers'], 1)
        with tarfile.open(self.out, 'r:') as archive:
            self.assertEqual(archive.extractfile('other').read(), b'Other source')
            crate = archive.extractfile(trial.MEMBER).read()
            self.assertEqual(trial.kit['_read'](trial.NAME, crate), self.files)

    def test_refuse_second_original_under_another_name(self):
        self.tar(self.originals, self.original, self.original)
        with self.assertRaisesRegex(ValueError, 'misplaced'):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_refuse_changed_compiler_tree(self):
        self.record['compilerTree']['compilerTreeSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'compiler receipt'):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_refuse_changed_other_member(self):
        self.tar(self.originals, self.original, b'Changed')
        with self.assertRaisesRegex(ValueError, 'staged TAR'):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_existing_original_cannot_be_overwritten(self):
        old = self.originals.read_bytes()
        self.out = self.originals
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(self.originals.read_bytes(), old)


@unittest.skipUnless(shutil.which('git'), 'requires Git')
class RecipientPatchTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        patch_file = Path(__file__).with_name('base64-recipient.patch').resolve()
        target = self.root / 'tools/rust-qa'
        # Exercise the historical patch only against its original input readers.
        revision = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
        git = ['git', '--no-replace-objects', '-C', str(trial.QA), 'cat-file']
        if subprocess.run([*git, '-e', revision], stderr=subprocess.DEVNULL).returncode:
            self.skipTest('Historical patch requires the original e2845a6c tree')
        for name in ('yaml/prepare.py', 'yaml/inputs.json', 'combined-profile/sources.py',
                     'combined-profile/source_notices.py', 'gui/startup/vendor.py', 'audit-graph.py', 'prototype/build_linux.py'):
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            raw = subprocess.check_output([*git, 'blob', revision + ':tools/rust-qa/' + name])
            (target / name).write_bytes(raw)
        subprocess.run(['git', 'apply', str(patch_file)], cwd=self.root, check=True)
        self.loader = runpy.run_path(str(target / 'yaml/prepare.py'))
        self.lock = next(p['archive_sha256'] for p in json.loads(
            (target / 'yaml/inputs.json').read_bytes())['packages'] if p['name'] == 'base64')

    def test_only_the_original_lock_selects_the_recipient_crate(self):
        expected = self.loader['recipient_sha']
        self.assertEqual(expected(trial.NAME, self.lock), trial.CRATE)
        self.assertEqual(expected('other-0.1.0', 'a' * 64), 'a' * 64)
        with self.assertRaisesRegex(ValueError, 'upstream base64 lock'):
            expected(trial.NAME, trial.CRATE)

    def test_modified_recipient_archive_is_refused_before_unpacking(self):
        archive = self.root / (trial.NAME + '.crate')
        archive.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'archive checksum mismatch'):
            self.loader['source_files'](archive, trial.NAME, self.lock)

    @unittest.skipUnless(sys.platform == 'linux', 'Linux build staging')
    def test_second_checkout_reapplies_only_authenticated_readers(self):
        target = self.root / 'tools/rust-qa'
        staged = self.root / 'staging'
        readers = ('yaml/prepare.py', 'combined-profile/sources.py',
                   'combined-profile/source_notices.py', 'gui/startup/vendor.py', 'audit-graph.py')
        for path in readers:
            (staged / 'tools/rust-qa' / path).parent.mkdir(parents=True, exist_ok=True)
        with patch.object(sys, 'path', [str(trial.QA / 'prototype'), *sys.path]):
            builder = runpy.run_path(str(target / 'prototype/build_linux.py'))
        copy = builder['stage_recipient_readers']
        copy(staged)
        self.assertEqual({str(p.relative_to(staged / 'tools/rust-qa')): p.read_bytes()
                          for p in staged.rglob('*') if p.is_file()},
                         {path: (target / path).read_bytes() for path in readers})
        (target / 'yaml/prepare.py').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'recipient reader'):
            copy(staged)
