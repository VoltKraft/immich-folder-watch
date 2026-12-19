"""Private FID record fixtures, independent of host watch quotas."""
import struct
import unittest

from directory_reads import ACCESS_DIR, HEADER, FID, decode


def event(handle=b'abcd', mask=ACCESS_DIR):
    body = FID.pack(1, 0, FID.size+len(handle), bytes(8), len(handle), 1)+handle
    return HEADER.pack(HEADER.size+len(body), 3, 0, HEADER.size, mask, -1, 0)+body


class DirectoryEvents(unittest.TestCase):
    def test_interleaved_and_repeated_directory_reads(self):
        watches = {(1, b'abcd'): 0, (1, b'efgh'): 1}
        records = event()+event(b'efgh')+event()
        self.assertEqual(list(decode(records, watches)), [0, 1, 0])

    def test_reject_overflow_unknown_directory_and_truncated_data(self):
        watches = {(1, b'abcd'): 0}
        for data in (event(mask=0x4000), event(b'bad!'), event()[:-1], event()[:2],
                     event(mask=1), event(b'')):
            with self.subTest(data=data), self.assertRaises((ValueError, KeyError, struct.error)):
                list(decode(data, watches))
