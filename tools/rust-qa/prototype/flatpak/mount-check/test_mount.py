"""Offline checks for accidental fallback, trash, duplicate requests and stale mounts."""
import hashlib
import os
import subprocess
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run

from observer import ALBUM, ORIGINAL, PHOTOS, verify_history, verify_peer
from volume import require_absent


class TestMount(unittest.TestCase):
    def test_only_the_local_stock_control_selects_the_new_documents_binary(self):
        for revision in run.PACKAGES:
            with self.subTest(revision=revision):
                stock = run.expected_provider(revision, 'stock-38')
                self.assertEqual(stock == run.PROVIDER['stock-38'],
                                 revision not in (run.LOCAL_REVISION, run.RECOVERY_REVISION, run.MAPPING_REVISION,
                                                  run.BUSY_REVISION, run.INCOMPLETE_REVISION,
                                                  run.BATCH_REVISION, run.PROFILE_REVISION))
                self.assertRegex(stock, '^[a-f0-9]{64}$')
                self.assertNotEqual(stock, run.PROVIDER['documents'])
                self.assertEqual(run.expected_provider(revision, 'documents'), run.PROVIDER['documents'])
                self.assertIsNone(run.expected_provider(revision, 'native'))

    def setUp(self):
        self.source = Path('/synthetic/doc/123/export/slot/Camera')
        self.asset = 'uploaded-' + ORIGINAL
        self.row = dict(source_path=str(self.source), source_key=str(self.source), relative_path=ORIGINAL,
                        asset_id=self.asset, file_size=len(PHOTOS[ORIGINAL]), album_name='Camera',
                        account_scope='synthetic', direction=0, status=0, tombstone_expires_at_utc=None)
        self.state = dict(rows=[self.row], clocks=[dict(account_scope='synthetic')])
        self.peer = SimpleNamespace(assets={self.asset: dict(album=ALBUM, bytes=PHOTOS[ORIGINAL], trashed=False)},
                                    albums={ALBUM:'Camera'}, originals=[], mutations=[
                                        ['POST', ORIGINAL, hashlib.sha256(PHOTOS[ORIGINAL]).hexdigest()],
                                        ['PUT', f'/api/albums/{ALBUM}/assets', {'ids':[self.asset]}]])

    def test_private_bind_uses_mount2_only_in_its_child_and_propagates_errors(self):
        flag = 'LIBMOUNT_FORCE_MOUNT2'
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, {flag: 'never'}), \
                patch('volume.require_private') as private, patch('volume.mount_id', return_value=11), \
                patch('volume.subprocess.run', side_effect=subprocess.CalledProcessError(32, 'mount')) as mount:
            drive = run.Drive(Path(work).resolve())
            private.side_effect = RuntimeError('not isolated')
            with self.assertRaises(RuntimeError):
                drive.attach()
            mount.assert_not_called()
            private.side_effect = None
            with self.assertRaises(subprocess.CalledProcessError):
                drive.attach()
            mount.assert_called_once_with(['mount', '-n', '--bind', drive.medium, drive.slot], check=True,
                                          env={**os.environ, flag: 'always'})
            self.assertEqual(os.environ[flag], 'never')
            self.assertIsNone(drive.bound)

    def test_package_rejects_mixed_programs_and_wrong_revision(self):
        names = ('immich-folder-watch', 'immich-folder-watch-worker')
        revision = 'e' * 40
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            editor, worker = (folder/name for name in names)
            editor.write_bytes(b'editor')
            worker.write_bytes(b'worker')
            images = {name: run.digest(folder/name) for name in names}
            with patch.dict(run.PACKAGES, {revision: images}):
                record = folder/'REVISION.txt'
                record.write_text(revision + '\n')
                self.assertEqual(run.package(editor), (revision, images))
                record.write_text('a' * 40)
                with self.assertRaises(ValueError):
                    run.package(editor)
                record.write_text(revision)
                worker.write_bytes(b'other worker')
                with self.assertRaises(ValueError):
                    run.package(editor)

    def test_restored_row_and_original(self):
        verify_history(self.state, self.source, [ORIGINAL])
        verify_peer(self.peer, [ORIGINAL])

    def test_no_silent_rebinding_or_tombstone(self):
        for key, value in [('source_path', '/direct'), ('source_key', '/direct'), ('status', 1),
                           ('tombstone_expires_at_utc', '123'), ('asset_id', 'other')]:
            with self.subTest(key=key), self.assertRaises(AssertionError):
                verify_history(dict(self.state, rows=[{**self.row, key:value}]), self.source, [ORIGINAL])

    def test_even_refused_deletion_is_a_failure(self):
        self.peer.mutations.append(['DELETE', '/api/assets'])
        with self.assertRaises(AssertionError):
            verify_peer(self.peer, [ORIGINAL])

    def test_no_duplicate_requests(self):
        self.peer.mutations *= 2
        with self.assertRaises(AssertionError):
            verify_peer(self.peer, [ORIGINAL])
        self.peer.mutations = self.peer.mutations[:2]
        self.peer.originals.append(self.asset)
        with self.assertRaises(AssertionError):
            verify_peer(self.peer, [ORIGINAL])

    def test_stock_has_no_history(self):
        verify_history(dict(rows=[], clocks=[]), self.source, [])
        with self.assertRaises(AssertionError):
            verify_history(self.state, self.source, [])

    def test_empty_directory_and_dangling_link_are_not_an_absent_source(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/'Camera'
            require_absent(folder)
            folder.mkdir()
            with self.assertRaises(AssertionError):
                require_absent(folder)
            folder.rmdir()
            folder.symlink_to('absent')
            with self.assertRaises(AssertionError):
                require_absent(folder)


if __name__ == '__main__':
    unittest.main()
