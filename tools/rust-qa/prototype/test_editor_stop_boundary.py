"""Offline checks for the Linux stop observer. No worker, guest or network."""
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import tempfile
import unittest

import editor_stop_boundary as probe
from editor_disconnect import FILES, FIRST, LATE, ROUTES


def receipt(case, omit=False):
    originals = {name: dict(sha256=hashlib.sha256(data).hexdigest(), inode=index)
                 for index, (name, data) in enumerate(FILES.items(), 10)}

    def state(count, pending):
        slots = [dict(generation=2, valid=True, rows=[dict(name=LATE, root=True, stamp=True)] if pending else []),
                 dict(generation=1, valid=True, rows=[dict(name=FIRST, root=True, stamp=True)])]
        if count == 2:
            slots[1] = dict(generation=3, valid=True, rows=[])
        return dict(originals=deepcopy(originals), database=21, lateCtimeNs=42, slots=slots,
                    rows=deepcopy(probe.ROWS[:count]), posts=[FIRST, LATE][:count],
                    clocks=[f'2026-12-19T04:41:0{count}+00:00'])

    before = state(1, not omit)
    after = deepcopy(before) if omit else state(2, True)
    uploads = [int(not omit), 0]
    return dict(scratchRemoved=True, pid=123, originals=originals, stopBeforeReply='EOF',
                baseline=probe.BASELINE.copy(), signalSent=case in probe.TERMINATED, summaryObserved=case not in probe.TERMINATED,
                watchExit=-15 if case in probe.TERMINATED else 0, witness='pipe_write', blockedNs=12,
                pipeCapacity=4096, pipeBytes=4096, observerPadding=4096 if case == 'full' else 4096-18,
                exactTransferEnd=case != 'full',
                lateCtimeNs=42, afterExit=before, firstRestart=after, secondRestart=deepcopy(after),
                committed=deepcopy({k: before[k] for k in ('rows', 'clocks', 'posts')}), restartUploads=uploads,
                reports=[dict(uploaded=i, failed=0, pending=0, downloaded=0) for i in uploads],
                requests=[['GET', ROUTES[0]]] + [['POST', '/api/assets']] * len(after['posts']))


class StopBoundaryTests(unittest.TestCase):
    def test_only_confirmed_termination_can_classify_an_omission(self):
        for case in probe.CASES:
            with self.subTest(case=case):
                self.assertEqual(probe.validate(case, receipt(case)), 'recovered')
                if case == 'term':
                    self.assertEqual(probe.validate(case, receipt(case, omit=True)), 'late-unmapped')
                else:
                    with self.assertRaises(AssertionError):
                        probe.validate(case, receipt(case, omit=True))

    def test_incomplete_barrier_and_changed_identity_prevent_both_verdicts(self):
        for omit in (False, True):
            for keys, value in (
                    (('pipeBytes',), 4095), (('watchExit',), 0), (('witness',), None),
                    (('exactTransferEnd',), False), (('committed', 'rows'), []),
                    (('afterExit', 'slots', 1, 'rows', 0, 'stamp'), False),
                    (('afterExit', 'slots', 0, 'valid'), False),
                    (('afterExit', 'originals', LATE, 'inode'), 500),
                    (('afterExit', 'lateCtimeNs'), 41), (('secondRestart', 'database'), 500),
                    (('secondRestart', 'posts'), [FIRST, LATE, LATE]), (('reports', 1, 'failed'), 1)):
                with self.subTest(omit=omit, keys=keys):
                    record = receipt('term', omit=omit)
                    item = record
                    for key in keys[:-1]:
                        item = item[key]
                    item[keys[-1]] = value
                    with self.assertRaises(AssertionError):
                        probe.validate('term', record)

    def test_late_row_in_stale_slot_does_not_count_as_pending(self):
        record = receipt('term')
        record['afterExit']['slots'][1] = dict(generation=3, valid=True, rows=[])
        with self.assertRaises(AssertionError):
            probe.validate('term', record)

    def test_exact_padding_and_reject_unexpected_output(self):
        read, write = os.pipe()
        with os.fdopen(read, 'rb', buffering=0) as stream, os.fdopen(write, 'wb', buffering=0) as writer:
            record = {}
            padding = probe.fill_pipe(stream, writer, record)
            self.assertEqual(len(padding), os.sysconf('SC_PAGESIZE') - 18)
            with self.assertRaises(probe.Missed):
                probe.fill_pipe(stream, writer, {})
            writer.write(probe.END)
            self.assertEqual(probe.queued(stream), record['pipeCapacity'])
            self.assertEqual(stream.read(record['pipeCapacity']), padding + b'{"transfer":null}\n')

    def test_full_pipe_blocks_before_transfer_end_and_requires_a_durable_mapping(self):
        read, write = os.pipe()
        with os.fdopen(read, 'rb', buffering=0) as stream, os.fdopen(write, 'wb', buffering=0) as writer:
            record = {}
            padding = probe.fill_pipe(stream, writer, record, full=True)
            self.assertEqual(len(padding), os.sysconf('SC_PAGESIZE'))
            self.assertEqual(probe.queued(stream), len(padding))
        for field, value in (('observerPadding', 4096-18), ('exactTransferEnd', True),
                             ('committed', dict(rows=[], clocks=[], posts=[FIRST]))):
            with self.subTest(field=field), self.assertRaises(AssertionError):
                probe.validate('full', dict(receipt('full'), **{field: value}))

    def test_revision_requires_a_full_commit_and_preserves_package_metadata(self):
        with tempfile.TemporaryDirectory() as name:
            worker = Path(name) / 'worker'
            worker.write_bytes(b'fixture')
            for invalid in (None, '', 'abcdefab', 'z' * 40):
                with self.assertRaises(ValueError):
                    probe.source(worker, invalid)
            revision = 'a' * 40
            self.assertEqual(probe.source(worker, revision)['revisionSource'], 'argument')
            worker.with_name('REVISION.txt').write_text(revision + '\n')
            self.assertEqual(probe.source(worker, None)['revision'], revision)
            self.assertEqual(probe.source(worker, revision)['revisionSource'], 'REVISION.txt')
            with self.assertRaises(ValueError):
                probe.source(worker, 'b' * 40)


if __name__ == '__main__':
    unittest.main()
