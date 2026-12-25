"""Portable controls for the worker attribution review."""
import io
import struct
import unittest
from zipfile import ZipFile

import worker_obligations as w


class WorkerObligations(unittest.TestCase):
    def test_tables_need_inclusive_worker_ranges_and_the_combined_grant(self):
        image = b'abcdef'
        item = dict(fileName='./' + w.WORKER, SPDXID='worker',
                    checksums=[dict(algorithm='SHA256', checksumValue=w.digest(image))])
        rows = [dict(snippetFromFile='worker', name='WIDTH_' + name, SPDXID=name,
                     licenseConcluded='MIT AND Unicode-3.0', comment='SHA-256 ' + w.digest(image[i:i+2]),
                     ranges=[dict(startPointer=dict(reference='worker', offset=i + 1),
                                  endPointer=dict(reference='worker', offset=i + 2))])
                for i, name in zip((0, 2, 4), ('ROOT', 'MIDDLE', 'LEAVES'))]
        document = dict(files=[item], snippets=rows)
        self.assertEqual(len(w.tables(image, document)), 3)
        rows[0]['licenseConcluded'] = 'MIT'
        with self.assertRaisesRegex(ValueError, 'width evidence'):
            w.tables(image, document)
        rows[0]['licenseConcluded'] = 'MIT AND Unicode-3.0'
        rows[1]['ranges'][0]['startPointer']['reference'] = 'editor'
        with self.assertRaisesRegex(ValueError, 'width evidence'):
            w.tables(image, document)

    def test_two_callers_both_directions_and_branch_without_link(self):
        labels = [('_4rand4rngs6thread3rng', 0),
                  ('_4rand4rngs6threadNtB4_13ReseedingCore13try_to_reseed', 20),
                  ('_11tungstenite8protocol5frame5frameNtB5_11FrameHeader15set_random_mask', 4),
                  ('_11tungstenite9handshake6client12generate_key', 12)]
        words = [0, 0x97ffffff, 0x94000003, 0x97fffffd, 0x94000001, 0]
        self.assertEqual(len(w.calls(struct.pack('<6I', *words), labels)), 2)
        words[4] = 0x14000001
        with self.assertRaisesRegex(ValueError, 'worker callers'):
            w.calls(struct.pack('<6I', *words), labels)

    def check_credit(self, expression, notice, fingerprint=None):
        keys = dict.fromkeys(map(str, range(29)), expression)
        prior = dict(indirect={k: dict(members=['credit']) for k in keys},
                     noticeMembers={'credit': fingerprint or w.digest(notice)})
        with ZipFile(io.BytesIO(), 'w') as package:
            package.writestr('credit', notice)
            return w.obligations('x64', keys, prior, package)

    def test_same_license_does_not_replace_an_individual_notice(self):
        self.assertEqual(len(self.check_credit('MIT', w.GRANTS['MIT'])), 29)
        with self.assertRaisesRegex(ValueError, 'worker credit'):
            self.check_credit('MIT', w.GRANTS['MIT'], w.digest(b'original credit'))
        with self.assertRaisesRegex(ValueError, 'Missing grant'):
            self.check_credit('MIT AND Unicode-3.0', w.GRANTS['MIT'])

    def test_unreviewed_donor_is_not_covered(self):
        with self.assertRaisesRegex(ValueError, 'additional term'):
            self.check_credit('MIT AND ' + w.DONOR, w.GRANTS['MIT'])
