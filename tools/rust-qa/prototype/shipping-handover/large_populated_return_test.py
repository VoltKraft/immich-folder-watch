"""Small controls for the populated return observer, without running either product."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import large_populated_return as observer


def mapping(number):
    relative = f'Pictures/{number}.jpg'
    return dict(rowid=number, account_scope=observer.history.HISTORY, source_key='/media', source_path='/media',
                relative_path=relative, relative_path_key=relative, asset_id=f'asset-{number}', album_name='Pictures',
                file_size=number, last_write_time_utc=observer.RETIRED_CLOCK, direction=number % 2, status=0,
                last_synchronized_at_utc=observer.RETIRED_CLOCK, tombstone_expires_at_utc=None)


class ReturnTests(unittest.TestCase):
    def test_points_use_every_key_and_field_including_partial_last_batch(self):
        points = observer.point_cases((mapping(i) for i in range(1, 4)), 3)
        first, last = observer.batched(points, 2)
        self.assertEqual(len(first), 2)
        point, = last
        self.assertEqual((point['account'], point['source'], point['relative']),
                         (observer.history.HISTORY, '/media', 'Pictures/3.jpg'))
        self.assertEqual(point['shipping'], dict(outcome='point', value=dict(
            AccountScope=observer.history.HISTORY, SourcePath='/media', RelativePath='Pictures/3.jpg',
            AssetId='asset-3', AlbumName='Pictures', FileSize=3, LastWriteTimeUtc=observer.RETIRED_CLOCK,
            Direction=1, Status=0, LastSynchronizedAtUtc=observer.RETIRED_CLOCK, TombstoneExpiresAtUtc=None)))

    def test_reject_incomplete_history_and_changed_ids_or_keys(self):
        for rows in ([], [mapping(1)], [mapping(1), mapping(1)], [mapping(1), mapping(3)]):
            with self.assertRaises(AssertionError):
                list(observer.point_cases(rows, 2))
        for key in ('account_scope', 'relative_path_key', 'source_key'):
            with self.assertRaises(AssertionError):
                list(observer.point_cases([dict(mapping(1), **{key: 'changed'})], 1))

    def test_reject_reader_change_missing_point_and_clock_drift(self):
        expected = dict(readerSha256='reader', coreSha256='core', runtime='10.0.12')
        identity = dict(assembly='reader', core='core', runtime='10.0.12')
        successful = dict(identity=identity, outcomes=['point', 'point'])
        observer.check_reader(successful, expected, points=2)
        for key in identity:
            with self.assertRaises(AssertionError):
                observer.check_reader(dict(successful, identity=dict(identity, **{key: 'changed'})), expected, points=2)
        for outcomes in (['point'], ['point', 'missing'], ['point']*3):
            with self.assertRaises(AssertionError):
                observer.check_reader(dict(successful, outcomes=outcomes), expected, points=2)
        ticks = observer.checkpoint.utc_ticks(observer.RETIRED_CLOCK)
        observer.check_reader(dict(identity, values=[ticks]), expected)
        with self.assertRaises(AssertionError):
            observer.check_reader(dict(identity, values=[ticks+1]), expected)

    def test_reject_mismatched_seal_and_unexpected_sidecar(self):
        with TemporaryDirectory() as tmp:
            profile = Path(tmp).resolve()
            pair = profile/'ifw-restored-0000000000000002'
            sealed = profile/'backups/ifw-backup-0000000000000002'
            pair.mkdir()
            sealed.mkdir(parents=True)
            receipt = dict(sequence=2, directory=str(pair))
            manifest = sealed/'recovery.manifest'
            data = b'IFWREC01' + (2).to_bytes(8, 'big') + bytes(32) + bytes([1, 7, 0, 0])
            for name, copy, key in [('config.yaml', 'config.yaml', 'configSha256'),
                                     ('sync-state.db', 'snapshot.db', 'databaseSha256')]:
                content = name.encode()
                (pair/name).write_bytes(content)
                (sealed/copy).write_bytes(content)
                receipt[key] = observer.fixture.digest(pair/name)
                data += len(content).to_bytes(8, 'big') + bytes.fromhex(receipt[key])
            manifest.write_bytes(data)
            args = (profile, '00'*32, receipt, receipt['configSha256'])
            self.assertEqual(observer.sealed_pair(*args), (pair, observer.fixture.digest(manifest)))
            with self.assertRaises(AssertionError):
                observer.sealed_pair(profile, '01'*32, receipt, receipt['configSha256'])
            (pair/'sync-state.db-wal').touch()
            with self.assertRaises(AssertionError):
                observer.sealed_pair(*args)


if __name__ == '__main__':
    unittest.main()
