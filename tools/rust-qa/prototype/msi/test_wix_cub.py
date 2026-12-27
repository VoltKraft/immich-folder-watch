"""Synthetic validation stream checks without Microsoft files or 7-Zip."""
from io import BytesIO
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import wix_cub as cub


def image(name):
    header = bytearray(88)
    header[:2] = b'MZ'
    struct.pack_into('<I', header, 60, 64)
    struct.pack_into('<4sH', header, 64, b'PE\0\0', 0x14c)
    struct.pack_into('<H', header, 86, 0x2000)
    fixed = bytes.fromhex('bd04effe0000010000000500f3025d58')
    return bytes(header) + fixed + f'{name}\0{cub.VERSION}\0{cub.CREDIT}\0'.encode('utf-16le')


def streams(cube):
    result = {key: image(name) for key, name in cub.LIBRARIES[cube].items()}
    for number in cub.SCRIPTS[cube]:
        result[f'ice{number}.vbs'] = f'Function ICE{number}()\r\nEnd Function'.encode()
    return result


class CubeTests(unittest.TestCase):
    def setUp(self):
        self.archive = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'source.tar.gz'
        with tarfile.open(self.archive, 'w:gz') as package:
            for name in cub.CUBES:
                member = tarfile.TarInfo(cub.ROOT + name)
                member.size = len(name)
                package.addfile(member, BytesIO(name.encode()))
        self.enterContext(patch.object(cub, 'WIX_SOURCE', cub.sha(self.archive.read_bytes())))
        self.enterContext(patch.dict(cub.CUBES, {key: cub.sha(key.encode()) for key in cub.CUBES}))

    def test_changed_tar_or_cube_stops_before_reading_streams(self):
        with patch.object(cub, 'read_streams') as read:
            with self.assertRaisesRegex(ValueError, 'database'):
                cub.inspect('mergemod.cub', b'other')
            self.archive.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'TAR'):
                cub.review(self.archive)
            read.assert_not_called()

    def test_compound_selection_does_not_accept_unexpected_or_repeated_streams(self):
        with patch.object(cub.shutil, 'which', return_value='/tools/7z'), \
                patch.object(cub.os, 'memfd_create', create=True), patch.object(cub.os, 'fdopen'), \
                patch.object(cub.subprocess, 'check_output') as run:
            stream = b'Path = Binary.test\n'
            for listing in (b'', stream * 2, stream + b'Path = Binary.other\n'):
                run.return_value = listing
                with self.assertRaisesRegex(ValueError, 'Binary streams'):
                    cub.read_streams(b'database', {'test'})
            run.side_effect = [stream, b'contents']
            self.assertEqual(cub.read_streams(b'database', {'test'}), {'test': b'contents'})
            args = run.call_args.args[0]
            self.assertIn('-tCompound', args)
            self.assertEqual(args[-4:], ['-so', '-spd', '--', 'Binary.test'])

    def test_dll_requires_machine_characteristic_version_filename_and_credit(self):
        data = image('test.dll')
        for changed in (data[:63], data.replace(b'PE\0\0L', b'PE\0\0X'), data[:87] + b'\0' + data[88:],
                        data[:88] + data[89:], data.replace(b't\0e\0', b'x\0e\0'), data[:-3]):
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                cub.library(changed, 'test.dll')

    def test_wrong_function_or_renamed_copy_is_rejected(self):
        for changed, error in ((b'Function ICE99()\r\nEnd Function', 'validation script'),
                               (b'Function ICE08()\r\nEnd Function\r\n', 'shared ICE')):
            records = [streams('darice.cub'), streams('mergemod.cub')]
            records[1]['ice08.vbs'] = changed
            with patch.object(cub, 'read_streams', side_effect=records), self.assertRaisesRegex(ValueError, error):
                cub.review(self.archive)

    def test_stream_counts_are_separate_from_unique_files_and_rights(self):
        with patch.object(cub, 'read_streams', side_effect=lambda data, keys: streams(data.decode())):
            report = cub.review(self.archive)
        self.assertEqual((report['dllStreams'], report['scriptStreams'], report['distinctFiles']), (7, 6, 11))
        self.assertFalse(report['sourceDeliveryVerified'])
        self.assertFalse(report['distributionApproved'])
        row = report['cubes']['mergemod.cub']['streams']['Binary.ModuleIce']
        self.assertEqual(row['filename'], 'modice.dll')
        self.assertEqual(row['sha256'], cub.sha(image('modice.dll')))


if __name__ == '__main__':
    unittest.main()
