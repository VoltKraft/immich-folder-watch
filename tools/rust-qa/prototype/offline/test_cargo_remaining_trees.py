"""Synthetic controls for the remaining Cargo tree and lock comparison."""
import io
from itertools import permutations
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import cargo_remaining_trees as audit


KEY = 'trial v0.1.0'
PREFIX = 'trial-0.1.0'
MANIFEST = b'[package]\nname = "trial"\nversion = "0.1.0"\n'
FILES = [('Cargo.toml', MANIFEST), ('src/lib.rs', b'pub const N: u32 = 1;\n')]


def archive(entries, mode='w:gz'):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode=mode) as tar:
        for path, data in entries:
            item = tarfile.TarInfo(path)
            if data is None:
                item.type = tarfile.SYMTYPE
                item.linkname = 'Cargo.toml'
            else:
                item.size = len(data)
            tar.addfile(item, io.BytesIO(data or b''))
    return out.getvalue()


def crate(files):
    return archive([(PREFIX + '/' + p, data) for p, data in files])


def registry(key, digest):
    name, version = key.split(' v')
    return dict(name=name, version=version, source=audit.native.REGISTRY, checksum=digest)


class RemainingTrees(unittest.TestCase):
    def setUp(self):
        self.raw = crate(FILES)
        self.digest = audit.sha(self.raw)
        self.hashes = {p: audit.sha(b) for p, b in FILES}
        self.tree = dict(originalSha256=self.digest, compilerTreeSha256=audit.sha(audit.canonical(self.hashes) + b'\n'),
                         files=2, transformations=[])
        self.locks = {role: [registry(KEY, self.digest)] for role in ('worker', 'desktop')}
        self.rows = [dict(cargo=KEY, archiveSha256=self.digest, manifestRowSha256=role * 2,
                          units={target: {role: [dict(package=KEY, features=[])]}})
                     for target, role in [('linux-x64', 'desktop'), ('windows-x64', 'worker')]]
        self.review = {KEY: dict(archiveSha256=self.digest, compilerTree=self.tree,
                                 targets={'linux-x64': None, 'windows-x64': None})}
        self.pin = audit.sha(audit.canonical(self.rows))
        with patch.object(audit, 'VARIANTS', self.pin):
            self.grouped = audit.group(self.rows, self.review)

    def test_compare_every_file_and_both_roles_of_one_archive(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'kit.tar'
            path.write_bytes(archive([(PREFIX + '.crate', self.raw)], 'w:'))
            record = audit.sources(path, self.grouped, self.review, self.locks)[KEY]
        self.assertEqual('unchanged', record['comparison'])
        self.assertEqual(2, record['originalFiles'])
        self.assertEqual({'desktop': 'registryChecksum', 'worker': 'registryChecksum'}, record['locks'])
        self.assertEqual({'desktop': 1}, record['targets']['linux-x64']['programs'])
        self.assertEqual({'worker': 1}, record['targets']['windows-x64']['programs'])

    def test_missing_duplicate_or_changed_archive(self):
        item = PREFIX + '.crate', self.raw
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'kit.tar'
            for entries, error in [([], 'Missing original'), ([item, item], 'Unexpected archive'),
                                   ([(item[0], b'changed')], 'Different original')]:
                path.write_bytes(archive(entries, 'w:'))
                with self.assertRaisesRegex(ValueError, error):
                    audit.sources(path, self.grouped, self.review, self.locks)

    def test_unindexed_file_content_presence_and_path_matter(self):
        for source in [FILES[:1], FILES + [('ignored.txt', b'')], [FILES[0], ('src/lib.rs', b'changed')],
                       [FILES[0], ('src/main.rs', FILES[1][1])]]:
            hashes = audit.file_hashes(KEY, crate(source))
            with self.assertRaisesRegex(ValueError, 'Different or transformed'):
                audit.compare_tree(KEY, hashes, self.tree, self.digest)

    def test_require_one_regular_unambiguous_member_per_path(self):
        for extra in [FILES[0], ('../other', b''), ('src//other', b''), ('link', None)]:
            with self.assertRaisesRegex(ValueError, 'Unexpected source member'):
                audit.file_hashes(KEY, crate(FILES + [extra]))

    def test_require_original_crate_identity(self):
        with self.assertRaisesRegex(ValueError, 'Missing original manifest'):
            audit.file_hashes(KEY, crate(FILES[1:]))
        with self.assertRaisesRegex(ValueError, 'Different original manifest'):
            audit.file_hashes(KEY, crate([('Cargo.toml', MANIFEST.replace(b'trial', b'other'))]))

    def test_no_role_can_borrow_another_lock(self):
        for entries in [[], self.locks['worker'] * 2, [registry(KEY, '0' * 64)],
                        [dict(registry(KEY, self.digest), source='other')]]:
            with self.assertRaisesRegex(ValueError, 'Different registry entry'):
                audit.check_locks(KEY, self.digest, self.grouped[KEY], dict(self.locks, worker=entries))

    def test_local_source_has_no_registry_checksum(self):
        key = audit.HYPER
        name, version = key.split(' v')
        targets = {'linux-x64': dict(programs={'worker': 1})}
        local = dict(name=name, version=version)
        self.assertEqual({'worker': 'localWithoutChecksum'},
                         audit.check_locks(key, self.digest, targets, {'worker': [local]}))
        for entry in [dict(local, checksum=self.digest), dict(local, source=audit.native.REGISTRY)]:
            with self.assertRaisesRegex(ValueError, 'Different local lock'):
                audit.check_locks(key, self.digest, targets, {'worker': [entry]})

    def test_exclude_reconstructed_and_transformed_sources(self):
        gui = dict(files=2, sha256=self.digest)
        for key in audit.GUI:
            self.assertEqual('reconstructedGui', audit.compare_tree(key, self.hashes, gui, self.digest))
            with self.assertRaisesRegex(ValueError, 'GUI reconstruction'):
                audit.compare_tree(key, self.hashes, self.tree, self.digest)
        for key in audit.PATCHED:
            before = 'originalSha256' if key == audit.HYPER else 'before'
            patch_input = {'path': 'src/lib.rs', before: self.hashes['src/lib.rs']}
            tree = dict(self.tree, transformations=[patch_input])
            self.assertEqual('patched', audit.compare_tree(key, self.hashes, tree, self.digest))
            with self.assertRaisesRegex(ValueError, 'Different patch input'):
                audit.compare_tree(key, {}, tree, self.digest)
            with self.assertRaisesRegex(ValueError, 'Missing patch record'):
                audit.compare_tree(key, self.hashes, self.tree, self.digest)
            with self.assertRaisesRegex(ValueError, 'Different or transformed'):
                audit.compare_tree(KEY, self.hashes, tree, self.digest)

    def test_do_not_collapse_or_repeat_target_variants(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate target'):
            audit.group(self.rows * 2, self.review)
        with self.assertRaisesRegex(ValueError, 'Different target set'):
            audit.group(self.rows[:1], self.review)
        with self.assertRaisesRegex(ValueError, 'Different archive'):
            audit.group([dict(self.rows[0], archiveSha256='0' * 64)], self.review)

    def test_bind_compiler_features_to_the_pinned_variants(self):
        self.rows[0]['units']['linux-x64']['desktop'][0]['features'].append('other')
        with patch.object(audit, 'VARIANTS', self.pin), self.assertRaisesRegex(ValueError, 'Changed manifest'):
            audit.group(self.rows, self.review)

    def test_check_pins_before_collecting_archives(self):
        with patch.object(audit.ledger, 'collect') as collect:
            with self.assertRaisesRegex(ValueError, 'Unreviewed candidate'):
                audit.verify(None, None, '0' * 40)
            with patch.object(audit.ledger.notices, 'digest', return_value='0' * 64):
                with self.assertRaisesRegex(ValueError, 'Different candidate archive'):
                    audit.verify(None, None)
            pins = audit.CANDIDATES[audit.REVISION]
            with patch.object(audit.ledger.notices, 'digest', side_effect=[pins.manifest, pins.receipt]):
                with patch.object(Path, 'read_bytes', return_value=b'{}'):
                    with self.assertRaisesRegex(ValueError, 'Different candidate worksheet'):
                        audit.verify(None, Path('candidate'))
            collect.assert_not_called()

    def test_candidate_cannot_reuse_the_other_archive_list_receipt_or_worksheet(self):
        for revision, previous in permutations(audit.CANDIDATES, 2):
            pins, other = audit.CANDIDATES[revision], audit.CANDIDATES[previous]
            for listing, receipt, error in [(other.manifest, pins.receipt, 'archive list'),
                                             (pins.manifest, other.receipt, 'Actions receipt'),
                                             (pins.manifest, pins.receipt, 'worksheet')]:
                with (self.subTest(revision=revision, previous=previous, changed=error),
                      patch.object(audit.ledger.notices, 'digest', side_effect=[listing, receipt]),
                      patch.object(audit, 'sha', return_value=other.worksheet),
                      patch.object(Path, 'read_bytes', return_value=b'{}'),
                      self.assertRaisesRegex(ValueError, error)):
                    audit.verify(Path('verified'), Path('candidate'), revision)


if __name__ == '__main__':
    unittest.main()
