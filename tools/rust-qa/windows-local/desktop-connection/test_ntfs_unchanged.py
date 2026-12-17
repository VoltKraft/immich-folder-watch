"""Reject changed NTFS observations and unrecognized snapshot observers without booting a guest."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

import candidate_pair as current
import clock_notifications as candidate
import install
import ntfs_unchanged as trial
import snapshot_batch as batch
import verify_snapshot_batch as replay


def example():
    files = {'app/'+name: value for name, value in candidate.PAIR.items()}
    inputs = dict(trial=trial.MODE, revision=candidate.REVISION, packageSha256=candidate.PACKAGE, files=files)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    state = dict(fileId=123, size=len(trial.PHOTO), mtime=1580789106000000000, row=[1, 'remote.jpg', 'remote-id', 1, 0])
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=candidate.REVISION, sha256=candidate.PAIR,
                  packageSha256=candidate.PACKAGE, profilesRemoved=True, before=state, during=state.copy(), after=state.copy(),
                  first=[0, 1, 0, 0, 0], locked=[0, 0, 1, 0, 0], released=[0, 0, 1, 0, 0], lockedBytes=len(trial.PHOTO),
                  controls=[33, 33], digestBefore=sha256(trial.PHOTO).hexdigest(), digestAfter=sha256(trial.PHOTO).hexdigest(),
                  originals=['remote-id'], mutations=0, syncBefore='t1', syncLocked='t1', syncAfter='t1')
    return inputs, desktop, report


class Unchanged(unittest.TestCase):
    def test_exact_package_for_each_snapshot_observer(self):
        for mode in ('no-tray', 'ntfs-unchanged', 'pipe-loss'):
            check = install.product_observer(mode)['check_package']
            check(current.REVISION, current.PACKAGE, current.PAIR)
            check(candidate.REVISION, candidate.PACKAGE, candidate.PAIR)
            for revision, package, entries in [
                (candidate.REVISION, current.PACKAGE, current.PAIR),
                (current.REVISION, candidate.PACKAGE, current.PAIR),
                (current.REVISION, current.PACKAGE, dict(current.PAIR, **{trial.GUI: '0'*64})),
                (current.REVISION, current.PACKAGE, dict(current.PAIR, **{trial.WORKER: '0'*64})),
            ]:
                with self.subTest(mode=mode, revision=revision, package=package), self.assertRaises(ValueError):
                    check(revision, package, entries)

    def test_require_controls_and_identical_history(self):
        inputs, desktop, report = example()
        install.validate_result(inputs, desktop, report)
        for key, value in [('lockedBytes', 1), ('controls', [33, 5]), ('controls', [33]), ('locked', [0, 0, 0, 0, 0]),
                           ('first', [0, 0, 1, 0, 0]), ('released', [0, 1, 0, 0, 0]), ('originals', ['remote-id']*2),
                           ('digestBefore', '1'*64), ('during.fileId', 456), ('after.mtime', 1), ('after.row', []),
                           ('profilesRemoved', False), ('error', {'kind': 'OSError'}), ('mutations', 1),
                           ('syncLocked', 't2'), ('syncAfter', 't2'), ('packageSha256', '0'*64)]:
            with self.subTest(key=key):
                bad = deepcopy(report)
                path = key.split('.')
                obj = bad if len(path) == 1 else bad[path[0]]
                obj[path[-1]] = value
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, bad)

    def test_encrypted_clones_rebuild_the_observer_inventory(self):
        for mode in ('no-tray', 'ntfs-unchanged'):
            with self.subTest(trial=mode), tempfile.TemporaryDirectory() as name:
                self.assertEqual(batch.options(mode, Path(name)), {})
                inputs, _, _ = example()
                inputs['trial'] = mode
                hashes = {k:candidate.PAIR.get(k, '1'*64) for k in install.PACKAGE_FILES}
                files = {'app/'+k:v for k, v in hashes.items()}
                files.update(install.product_observer(mode)['stage'](Path(name)))
                inputs['files'] = files
                manifest = json.dumps(install.manifest(inputs, files), indent=2)+'\n'
                inputs['manifestSha256'] = sha256(manifest.encode()).hexdigest()
                replay.extra_inventory(inputs, {}, {}, hashes, None)
                with self.assertRaisesRegex((ValueError, RuntimeError), 'replacement'):
                    replay.extra_inventory(inputs, {'retryInputs': {'2': files}}, {}, hashes, None)
                files['windows_guest.py'] = '0'*64
                with self.assertRaisesRegex((ValueError, RuntimeError), 'inventory'):
                    replay.extra_inventory(inputs, {}, {}, hashes, None)


if __name__ == '__main__':
    unittest.main()
