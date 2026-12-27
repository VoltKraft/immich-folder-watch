"""Synthetic evidence and pipe tests. No product, network or desktop session."""
from copy import deepcopy
from io import BytesIO
import json
import os
import unittest

import editor_disconnect as probe


def receipt():
    def row(index, name):
        return [index, name, probe.IDS[name], len(probe.FILES[name]), 0, 0]

    before = dict(rows=[row(7, probe.FIRST)], posts=[probe.FIRST], clocks=['2026-12-17T00:00:00.0000000+00:00'])
    after = dict(rows=[row(7, probe.FIRST), row(9, probe.LATE)], posts=[probe.FIRST, probe.LATE],
                 clocks=['2026-12-17T00:00:01.0000000+00:00'])
    return dict(watchExit=0, afterExit=before, firstRestart=after, secondRestart=deepcopy(after), restartUploads=[1, 0])


class DisconnectTests(unittest.TestCase):
    def test_exact_identity_requires_single_original(self):
        def part(data):
            return (b'--test\r\nContent-Disposition: form-data; name="assetData"; filename="image.png"\r\n'
                    b'Content-Type: image/png\r\n\r\n' + data + b'\r\n')

        def parse(*items):
            return probe.original('multipart/form-data; boundary=test', b''.join(map(part, items)) + b'--test--\r\n')

        for name, payload in probe.FILES.items():
            self.assertEqual(parse(payload), name)
        first = probe.FILES[probe.FIRST]
        self.assertIsNone(parse(first[:-1] + b'?'))
        self.assertIsNone(parse(first, first))
        self.assertIsNone(parse())

    def test_baseline_reader_releases_stdout_before_the_next_response(self):
        reports = []
        with BytesIO(b'{"transfer":null}\n{"unchanged":0,"pending":1,"failed":0}\n'
                     b'{"unchanged":1,"pending":0,"failed":0}\n{"pending":1}\n') as stream:
            probe.read_baseline(stream, reports)
            self.assertEqual(reports, [{'unchanged': 1, 'pending': 0, 'failed': 0}])
            self.assertEqual(json.loads(stream.readline()), {'pending': 1})
        read_fd, write_fd = os.pipe()
        with os.fdopen(write_fd, 'wb', buffering=0) as writer:
            with os.fdopen(read_fd, 'rb') as reader:
                writer.write(b'{"unchanged":1,"pending":0,"failed":0}\n')
                probe.read_baseline(reader, [])
                writer.write(b'open control')
                self.assertEqual(reader.read(12), b'open control')
            with self.assertRaises(BrokenPipeError):
                writer.write(b'disconnected')

    def test_requires_a_stable_second_restart(self):
        data = receipt()
        self.assertTrue(probe.verdict(data))
        for key in ('rows', 'posts', 'clocks'):
            with self.subTest(key=key):
                changed = deepcopy(data)
                changed['secondRestart'][key] = []
                self.assertFalse(probe.verdict(changed))

    def test_missed_late_arrival_fails_even_with_clean_exit(self):
        data = receipt()
        data.update(firstRestart=data['afterExit'], secondRestart=data['afterExit'], restartUploads=[0, 0])
        self.assertFalse(probe.verdict(data))

    def test_rejects_repeated_transfers_changed_history_or_nonzero_exit(self):
        for path, replacement in (
            (('watchExit',), 1),
            (('restartUploads',), [1, 1]),
            (('afterExit', 'rows', 0, 0), 4),
            (('afterExit', 'clocks'), []),
            (('afterExit', 'posts'), [probe.FIRST, probe.LATE]),
            (('firstRestart', 'clocks'), receipt()['afterExit']['clocks']),
            (('firstRestart', 'posts'), [probe.FIRST, probe.LATE, probe.LATE]),
            (('firstRestart', 'rows', 1, 2), probe.IDS[probe.FIRST]),
            (('firstRestart', 'rows', 1, 0), 7),
        ):
            with self.subTest(path=path):
                data = receipt()
                target = data
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = replacement
                data['secondRestart'] = deepcopy(data['firstRestart'])
                self.assertFalse(probe.verdict(data), data)


if __name__ == '__main__':
    unittest.main()
