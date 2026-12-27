"""Synthetic metadata and cabinet checks. No WiX, Windows or download required."""
from hashlib import sha1
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import wix_burn_fixtures as burn


def manifest(*keys):
    data = b'example'
    checksum = sha1(data, usedforsecurity=False).hexdigest()
    rows = ''.join(f'<Payload FilePath="file" SourcePath="{k}" Packaging="embedded" '
                   f'FileSize="{len(data)}" Hash="{checksum}"/>' for k in keys)
    return {'0': f'<BurnManifest xmlns="urn:test"><UX>{rows}</UX></BurnManifest>'.encode(), 'u0': data}


class FixtureReview(unittest.TestCase):
    def test_pin_before_opening_archive(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(burn.tarfile, 'open') as reader:
            (Path(folder) / 'wix6.tar.gz').write_bytes(b'other archive')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                burn.review(Path(folder))
            reader.assert_not_called()

    def test_detached_reference_has_no_observed_digest(self):
        records = burn.inventory(manifest('u0', 'a0'), {'a0'}, set())['payloads']
        self.assertEqual(records['u0']['sha256'], burn.sha(b'example'))
        self.assertEqual(records['a0']['packaging'], 'embedded')
        self.assertNotIn('sha256', records['a0'])

    def test_missing_repeated_or_unreported_members(self):
        for items in [manifest('u0', 'u0'), manifest('u0', 'a0'), manifest('u1')]:
            with self.assertRaisesRegex(ValueError, 'disagree'):
                burn.inventory(items, set(), set())
        with self.assertRaisesRegex(ValueError, 'disagree'):
            burn.inventory(manifest('u0'), {'u0'}, set())

    def test_member_content_and_type(self):
        with self.assertRaisesRegex(ValueError, 'payload mismatch'):
            burn.inventory(dict(manifest('u0'), u0=b'changed'), set(), set())
        with self.assertRaisesRegex(ValueError, 'PE members'):
            burn.inventory(dict(manifest('u0'), u0=b'MZtest'), set(), set(), v4=True)

    def test_cabinet_boundaries_before_extraction(self):
        raw = bytearray(36)
        raw[:4] = b'MSCF'
        struct.pack_into('<I', raw, 8, len(raw))
        struct.pack_into('<H', raw, 28, 1)
        with patch.object(burn, 'extract', return_value=b'') as extract:
            for data, names in [(raw+b'x', ['u0']), (raw, ['u0', 'u1'])]:
                with self.assertRaisesRegex(ValueError, 'extent or count'):
                    burn.cabinet(data, names)
            extract.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'Missing cabinet'):
                burn.cabinet(raw, ['u0'])

    def test_debug_path_alone_is_insufficient(self):
        with self.assertRaisesRegex(ValueError, 'runtime evidence'):
            burn.diagnostics(rb'\Debug\x86\burn.pdb')

    def test_distinguish_normal_and_delayed_imports(self):
        raw = bytearray(640)
        struct.pack_into('<I', raw, 60, 64)
        struct.pack_into('<4s2xH12xH2xH', raw, 64, b'PE\0\0', 1, 224, 267)
        struct.pack_into('<III', raw, 312+12, 4096, 240, 400)
        struct.pack_into('<II', raw, 184+8, 4096, 40)
        struct.pack_into('<II', raw, 184+13*8, 4136, 64)
        struct.pack_into('<I', raw, 412, 4200)
        struct.pack_into('<II', raw, 440, 1, 4206)
        raw[504:516] = b'A.dll\0B.dll\0'
        self.assertEqual(burn.pe_tables(raw),
                         dict(imports=['a.dll'], delayed=['b.dll'], certificate=(0, 0)))
        raw[440] = 0
        with self.assertRaisesRegex(ValueError, 'delay-load'):
            burn.pe_tables(raw)


if __name__ == '__main__':
    unittest.main()
