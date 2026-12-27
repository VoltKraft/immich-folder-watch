"""Private Windows projection controls using only synthetic TARs."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

import filtered_sources as kit


class FilteredWindowsTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.raw = self.root / 'original.tar'
        self.out = self.root / 'filtered.tar'
        self.members = {
            'project.pack': b'project',
            'inputs/' + kit.CRATE: b'original',
            'replay.py': (b'def prepare(kit, work, manifest):\n'
                          b'    repo, cache = restore(kit, work, manifest)\n'
                          b"    if actual.read_bytes() != (records / 'worker-sources.json').read_bytes():\n"
                          b"        raise ValueError('Worker receipt mismatch')\n"
                          b'    return repo, env, gui_env, sources\n'),
        }

    def original(self):
        record = dict(files={n: kit.sha(data) for n, data in self.members.items()}, inputs=dict(files={}))
        with tarfile.open(self.raw, 'w:') as src:
            kit.write_member(src, 'kit.json', json.dumps(record).encode())
            for name, data in self.members.items():
                kit.write_member(src, name, data)

    def convert(self):
        self.original()
        candidate = io.BytesIO()
        with patch.object(kit, 'filtered', return_value=b'filtered'), tarfile.open(self.raw, 'r:') as src, \
                tarfile.open(mode='w:', fileobj=candidate) as dst:
            kit.rewrite(src, dst, self.root)
        return candidate.getvalue()

    def test_patch_and_new_registry_archive_are_in_the_manifest(self):
        result = self.convert()
        with patch.multiple(kit, TAR=kit.sha(self.raw.read_bytes()), OUT=kit.sha(result)), \
                patch.object(kit, 'filtered', return_value=b'filtered'):
            self.assertFalse(kit.stage(self.raw, self.out)['distributionApproved'])
            with self.assertRaises(FileExistsError):
                kit.stage(self.raw, self.out)
        self.assertEqual(self.out.read_bytes(), result)
        with tarfile.open(self.out, 'r:') as dst:
            manifest = json.load(dst.extractfile('kit.json'))
            expected = manifest['files']
            self.assertEqual(set(expected), set(dst.getnames()) - {'kit.json'})
            for member, digest in expected.items():
                self.assertEqual(kit.sha(dst.extractfile(member).read()), digest)
            self.assertEqual(expected['base64-recipient.patch'], kit.PATCH)
            self.assertEqual(manifest['inputs']['files'][kit.CRATE], dict(bytes=8, sha256=kit.sha(b'filtered')))
            self.assertEqual(manifest['base64Projection'], expected['inputs/' + kit.CRATE])
            self.assertNotIn(kit.sha(b'original'), expected.values())
            self.assertEqual(dst.extractfile('project.pack').read(), self.members['project.pack'])
            compile(dst.extractfile('replay.py').read(), 'replay.py', 'exec')

    def test_filtered_replay_accepts_only_the_reviewed_yaml_reader_change(self):
        old = b'aba4b8c3fddacddd901518877a419e403be8a5b1718be5ecc4f79f3a088eb263'
        new = b'39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733'
        reference = self.root / 'worker-sources.json'
        reference.write_bytes(old + b'fixed')
        fresh = self.root / 'actual.json'
        # Exercise only our synthetic recipe. No Git operation or downloaded code runs.
        namespace = dict(restore=lambda *_: (self.root, None), env={}, gui_env={},
                         records=self.root, actual=fresh, subprocess=Mock(),
                         sources=dict(originals=461, projectedArchives={}))
        exec(kit.update_recipe(self.members['replay.py']), namespace)
        prepare = namespace['prepare']
        manifest = dict(base64Projection=kit.trial['CRATE'])
        for changed in (old + b'fixed', new + b'changed', b'fixed'):
            fresh.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, 'Worker receipt mismatch'):
                prepare(self.root, self.root, manifest)
        fresh.write_bytes(new + b'fixed')
        result = prepare(self.root, self.root, manifest)[-1]
        self.assertEqual(result['originals'], 460)
        self.assertEqual(result['projectedArchives'], {'base64-0.23.1.crate': kit.trial['CRATE']})
        self.assertEqual(reference.read_bytes(), old + b'fixed')

    def test_misplaced_original_is_rejected(self):
        self.members['duplicate'] = b'original'
        with self.assertRaisesRegex(ValueError, 'Misplaced'):
            self.convert()

    def test_wrong_input_never_reaches_extraction(self):
        self.original()
        with self.assertRaisesRegex(ValueError, 'Unexpected Windows source TAR'):
            kit.stage(self.raw, self.out)
        self.assertFalse(self.out.exists())

    def test_wrong_output_is_not_retained(self):
        self.original()
        with patch.object(kit, 'TAR', kit.sha(self.raw.read_bytes())), \
                patch.object(kit, 'filtered', return_value=b'changed'), \
                self.assertRaisesRegex(ValueError, 'Unexpected staged'):
            kit.stage(self.raw, self.out)
        self.assertFalse(self.out.exists())

    def test_ambiguous_reader_injection_is_rejected(self):
        self.members['replay.py'] *= 2
        with self.assertRaisesRegex(ValueError, 'Unexpected Windows replay'):
            self.convert()

    def test_changed_crate_rejected_by_real_filter(self):
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            kit.filtered(b'changed', self.root)


if __name__ == '__main__':
    unittest.main()
