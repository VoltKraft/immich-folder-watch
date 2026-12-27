"""Reconcile synthetic operator worksheets without GitHub or private logs."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import operator_followup as reader


class Followup(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.index = self.root / 'index'
        self.index.mkdir()
        self.pending = {'11': ('workflow', 'a' * 40), '13': ('workflow', 'c' * 40)}
        self.item = ('11', 'a' * 40, 'archive', 7, 'sha256:' + 'b' * 64, '2026-12-01T10:00:00Z')
        self.expiry = '2026-12-08T10:00:00Z'
        self.records = {'7': dict(run_id='11', run_revision=self.item[1], artifact_name='archive',
                                  archive_bytes='7', digest=self.item[4], created_utc=self.item[5],
                                  expires_utc=self.expiry)}
        self.current = {'7': (self.item, self.expiry, False)}

    def test_supplement_does_not_duplicate_old_ids_or_assert_delivery(self):
        self.current['8'] = (self.item, self.expiry, False)
        data, report = reader.reconcile(self.records, self.pending, self.current)
        self.assertEqual((report['retained'], report['additional'], report['observedIds']), (1, 1, 2))
        self.assertFalse(report['accessVerified'] or report['distributionApproved'])
        header, row = data.decode().splitlines()
        self.assertEqual(header.split('\t'), reader.inventory.COLUMNS)
        self.assertEqual(row.split('\t')[-7:], [''] * 7)
        path = self.root / 'original.tsv'
        path.write_bytes(data)
        source = (path, report['supplementSha256'])
        restored = self.records | reader.frozen([source])
        repeated, report = reader.reconcile(restored, self.pending, self.current)
        self.assertEqual(repeated.decode(), header + '\n')
        self.assertEqual(report['retained'], 2)
        with self.assertRaisesRegex(ValueError, 'disjoint'):
            reader.frozen([source, source])
        path.write_bytes(data[:-1] + b'private reference\n')
        with self.assertRaisesRegex(ValueError, 'frozen'):
            reader.frozen([source])
        with self.assertRaisesRegex(ValueError, 'evidence'):
            reader.frozen([(path, sha256(path.read_bytes()).hexdigest())])

    def test_missing_and_expired_rows_stay_in_scope(self):
        self.records['8'] = dict(self.records['7'])
        self.records['9'] = dict(self.records['7'], run_id='222')
        current = {'7': (self.item, 'changed', True)}
        _, report = reader.reconcile(self.records, self.pending, current)
        self.assertEqual(report['missing'], ['8'])
        self.assertEqual(report['changedExpiry'], {'7': dict(previous=self.expiry, observed='changed')})
        self.assertEqual(report['markedExpired'], ['7'])
        self.assertEqual((report['earlier'], report['observedIds'], report['observedRuns']), (2, 3, 2))

    def test_changed_immutable_fields_are_never_new_copies(self):
        for key in ('run_id', 'run_revision', 'artifact_name', 'archive_bytes', 'digest', 'created_utc'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'retained'):
                reader.reconcile({'7': self.records['7'] | {key: 'other'}}, self.pending, self.current)
        with self.assertRaisesRegex(ValueError, 'revision'):
            reader.reconcile({}, {'11': ('workflow', 'b' * 40)}, self.current)

    def test_even_previously_empty_run_requires_its_own_listing(self):
        names = self.index / 'workflow.yaml.tsv'
        names.write_text('1\t11\t1\t' + 'a' * 40 + '\t\trewrite/rust\t.github/workflows/workflow.yaml\tdate\n')
        self.enterContext(patch.object(reader, 'INDEX', {'workflow': sha256(names.read_bytes()).hexdigest()}))
        self.enterContext(patch.object(reader.inventory.access, 'BROAD', {'workflow': 1}))
        repo = self.root / 'repository.tsv'
        repo.write_text('1152889808\tVoltKraft/immich-folder-watch\tpublic\tfalse\n')
        def check():
            return reader.selected(self.index, self.root)
        with self.assertRaisesRegex(ValueError, 'every'):
            check()
        listing = self.root / '11.tsv'
        listing.write_text('0\t0\n')
        self.assertEqual(check(), ({'11': self.pending['11']}, {}))
        listing.write_text('1\t0\n')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            check()
        names.write_bytes(names.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'index'):
            check()
