"""Portable controls for the optional, isolated second WPF return. No GUI or guest."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import sqlite3
import tempfile
import unittest
import zipfile


HERE = Path(__file__).resolve().parent
EXTRA = runpy.run_path(str(HERE/'guided_checkpoint.py'))
GUEST = runpy.run_path(str(HERE/'guest.py'))
REPLAY = runpy.run_path(str(HERE/'verify.py'))
OLD = r'IFW-QA25\ifw-test'
FRESH = r'IFW-DESKTOP-QA\ifw-ui'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def synthetic_evidence(account):
    """Build the minimum local fixture for replaying the two launcher identities."""
    common = REPLAY['COMMON']
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'synthetic.db'
        db = sqlite3.connect(path)
        try:
            for table in common['CHECK']['TABLES']:
                db.execute(f'CREATE TABLE {table}(value INTEGER)')
            db.commit()
        finally:
            db.close()
        rows = common['database'](path)
        database = path.read_bytes()
    receipt = dict(configSha256=digest(b'yaml'), databaseSha256=digest(database))
    state = dict(account=account, hasNetworkAdapter=False)
    sample = dict(rows=rows, sameDatabaseAndCorrectedFile=True, inventoryReads=1, originals=[common['ADDED_ID']],
                  correctedMtimeNs='100', shippingReadback=dict(clockUtcTicks=11))
    result = dict(platform=state, installation=dict(installExit=0,
        msiSha256='419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187',
        exeSha256='b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'),
        rust=dict(workerSha256='expected', accountClockUtcTicks='10'),
        restoredReceipt=receipt, dateCorrection=dict(generation=dict(receipt=receipt, copy='generation'),
        fileMtimeNsAfter='100'), donorFiles={'generation/config.yaml':digest(b'yaml')},
        irrelevantOrRepeatedMutations=[], shippingSessions=[sample, sample], wpf=[])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for folder in ('profile/generation/', 'installed-profile/'):
            archive.writestr(folder+'config.yaml', b'yaml')
            archive.writestr(folder+'sync-state.db', database)
        for i in (1, 2):
            record = dict(created=i, pid=i)
            archive.writestr(f'quit-{i}.json', json.dumps(record))
            archive.writestr(f'wpf-{i}.log', b'log')
            result['wpf'].append(dict(**record, exitCode=0, logSha256=digest(b'log')))
        archive.writestr('result.json', json.dumps(result))
        archive.writestr('media/'+common['ADDED_NAME'], common['ADDED_BYTES'])
        archive.writestr('media/remote.jpg', common['FLOW']['EXISTING'])
        archive.writestr('witness/local.jpg', common['FLOW']['NEW'])
    return buf.getvalue()


class CheckpointReturn(unittest.TestCase):
    def test_quit_tree_must_match_the_observer_disc(self):
        relative = Path('tools/rust-qa/prototype/shipping-handover/windows/quit.ps1')
        with tempfile.TemporaryDirectory() as tmp:
            disc, area = Path(tmp)/'disc', Path(tmp)/'area'
            for path in (relative, Path('tools/rust-qa/windows-msi-interop/reverse/quit-source.ps1'),
                         Path('packaging/windows/Test-InstalledUpgrade.ps1')):
                for base in (disc, area):
                    (base/path).parent.mkdir(parents=True, exist_ok=True)
                    (base/path).write_bytes(b'original')
            self.assertEqual(GUEST['local_quit'](disc, area), area/relative)
            for target in area.rglob('*.ps1'):
                target.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    GUEST['local_quit'](disc, area)
                target.write_bytes(b'original')

    def test_private_quit_failure_does_not_export_stderr(self):
        for marker, error in [('Missing original WPF window', 'QuitWindowError'),
                              ('WPF tray receiver', 'QuitReceiverError'),
                              ('Expected the original installed', 'QuitIdentityError'), ('other', 'QuitCommandError')]:
            failure = GUEST['quit_failure'](marker + ' private detail')
            self.assertEqual(type(failure).__name__, error)
            self.assertNotIn('private detail', str(failure))

    def test_guest_rejects_crossed_accounts_and_external_network_before_launch(self):
        for fresh, wrong in ((False, FRESH), (True, OLD)):
            for name, network in ((wrong, False), (FRESH if fresh else OLD, True)):
                with self.subTest(fresh=fresh, account=name, network=network), self.assertRaises(RuntimeError):
                    GUEST['observe'](None, None, None, dict(account=name, hasNetworkAdapter=network), fresh=fresh)

    def test_each_replay_accepts_only_its_original_account_and_worker(self):
        for fresh, account in ((False, OLD), (True, FRESH)):
            proof = synthetic_evidence(account)
            replay = REPLAY['verify_evidence']
            result = replay(io.BytesIO(proof), 'expected', fresh=fresh)
            self.assertEqual(len(result['shippingSessions']), 2)
            with self.assertRaises(AssertionError):
                replay(io.BytesIO(proof), 'expected', fresh=not fresh)
            with self.assertRaises(AssertionError):
                replay(io.BytesIO(proof), 'other', fresh=fresh)

    def test_restore_previous_profile_by_identity_even_after_failed_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile, held = Path(tmp)/'profile', Path(tmp)/'held'
            profile.mkdir()
            (profile/'original').write_bytes(b'original')
            inode = profile.stat().st_ino
            with self.assertRaisesRegex(ValueError, 'synthetic failure'):
                with EXTRA['preserve'](profile, held):
                    self.assertFalse(profile.exists())
                    self.assertEqual(held.stat().st_ino, inode)
                    raise ValueError('synthetic failure')
            self.assertEqual(profile.stat().st_ino, inode)
            self.assertEqual((profile/'original').read_bytes(), b'original')

    def test_never_overwrite_an_unexpected_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile, held = Path(tmp)/'profile', Path(tmp)/'held'
            profile.mkdir()
            (profile/'original').touch()
            with self.assertRaisesRegex(RuntimeError, 'Both folders retained'):
                with EXTRA['preserve'](profile, held):
                    profile.mkdir()
                    (profile/'replacement').touch()
            self.assertTrue((profile/'replacement').exists())
            self.assertTrue((held/'original').exists())
            with self.assertRaises(FileExistsError):
                with EXTRA['preserve'](profile, held):
                    self.fail('unexpected overwrite')

    def test_missing_or_changed_reader_media_never_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            iso = root/'inputs.iso'
            for supplied in (False, True):
                if supplied:
                    iso.write_bytes(b'not the retained DVD')
                with self.assertRaisesRegex(ValueError, '77977c7'):
                    EXTRA['prepare'](iso, root)
                self.assertFalse((root/'checkpoint-return').exists())

    def test_partial_or_failed_return_does_not_pass_as_a_checkpoint(self):
        files = {EXTRA['PROTO']+name: 'staged' for name in EXTRA['SCRIPTS']}
        files.update({'checkpoint-return/'+name:v for name,v in EXTRA['ZIPS'].items()})
        inputs = dict(trial='guided-return', files=files,
                      checkpointReturn=dict(isoSha256=EXTRA['ISO'], archives=EXTRA['ZIPS']))
        with self.assertRaisesRegex(ValueError, 'MissingReceipt'):
            EXTRA['verify'](inputs, {}, dict(checkpointReturn=dict(failed='MissingReceipt', frames=[])))
        with self.assertRaises(AssertionError):
            EXTRA['verify'](inputs, {}, dict(checkpointReturn=dict(previousProfile={'old':1}, restoredProfile={})))
        files['checkpoint-return/reader.zip'] = 'mismatched'
        with self.assertRaises(AssertionError):
            EXTRA['verify'](inputs, {}, {})


if __name__ == '__main__':
    unittest.main()
