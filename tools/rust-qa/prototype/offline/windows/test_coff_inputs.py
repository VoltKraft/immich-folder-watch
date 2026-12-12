import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

from coff_inputs import archive_members, arguments, check_reads, compare, unpack


def member(name, data):
    header = f'{name:<16}{0:<12}{0:<6}{0:<6}{100644:<8}{len(data):<10}`\n'
    return header.encode('ascii') + data + (b'\n' if len(data) % 2 else b'')


def short_import(symbol):
    data = symbol.encode() + b'\0KERNEL32.dll\0'
    return (b'\0\0\xff\xff\0\0\x64\x86' + bytes(4)
            + len(data).to_bytes(4, 'little') + bytes(4) + data)


class CoffInputsTests(unittest.TestCase):
    def test_compare_duplicate_archive_member_names_by_position_and_contents(self):
        indexes = []
        with tempfile.TemporaryDirectory() as work:
            for name in ('ReadFile', 'ReadFileEx'):
                data = (b'!<arch>\n' + member('KERNEL32.dll/', short_import('OpenFile'))
                        + member('KERNEL32.dll/', short_import(name)))
                archive = Path(work) / 'kernel32.lib'
                archive.write_bytes(data)
                path = name + '/kernel32.lib'
                indexes.append(dict(files={path: dict(sha256=hashlib.sha256(data).hexdigest(),
                                                       members=archive_members(archive))},
                                    rawResponseLines=[path], orderedResponse=[{'file':path}],
                                    capturedFileOrder=[path], imageSha256=name))
        result = compare(*indexes)
        diff = result['firstExplicitInputDifference']['firstArchiveMemberDifference']
        self.assertEqual((diff['index'], diff['left']['name'], diff['left']['importSymbol'],
                          diff['right']['importSymbol']), (1, 'KERNEL32.dll', 'ReadFile', 'ReadFileEx'))

    def test_directory_spelling_change_is_not_an_object_change(self):
        def capture(path):
            return dict(imageSha256='same', files={path:{'sha256':'same'}}, rawResponseLines=[path],
                        orderedResponse=[{'file':path}], capturedFileOrder=[path])
        diff = compare(capture('old/a.obj'), capture('new/a.obj'))
        self.assertEqual(diff['firstRawResponseDifference']['index'], 0)
        self.assertIsNone(diff['firstExplicitInputDifference'])
        self.assertIsNone(diff['firstCaptureOrderDifference'])

    def test_sdk_long_names_with_zero_alignment_and_rust_pdb_basename(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            table = b'very_long_member_name.obj\x00\x00'
            self.assertEqual(len(table) % 2, 1)
            archive = root / 'sdk.lib'
            archive.write_bytes(b'!<arch>\n' + member('//', table)[:-1] + b'\0' + member('/0', b'obj'))
            self.assertEqual(archive_members(archive)[1]['name'], 'very_long_member_name.obj')
            path = root / 'response.txt'
            path.write_text('/OUT:app.exe\n/DEBUG\n/PDBALTPATH:%_PDB%\n/debug:none\n')
            self.assertEqual(arguments(path, set())[1], 'app.exe')

    def test_rust_lld_response_quoting_and_path_checks(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'response.txt'
            path.write_text('/out:app.exe\n/libpath:"program files/sdk"\n"program files/sdk/a.obj"\n')
            rows, exe = arguments(path, {'program files/sdk/a.obj'})
            self.assertEqual(exe, 'app.exe')
            self.assertEqual(rows[1], {'argument':'/libpath:program files/sdk'})
            self.assertEqual(rows[2], {'file':'program files/sdk/a.obj'})
            path.write_text('/out:app.exe\nKERNEL32.lib\n')
            self.assertEqual(arguments(path, {'sdk/kernel32.lib'})[0][1], {'file':'sdk/kernel32.lib'})
            for unexpected in ('@other.txt', '/libpath:../parent', '/out:C:/parent.exe', '/linkrepro:extra'):
                path.write_text('/out:app.exe\n' + unexpected + '\n')
                with self.subTest(unexpected=unexpected), self.assertRaises(ValueError):
                    arguments(path, set())

    def test_reject_duplicate_windows_paths_before_relink(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            archive = root / 'sample.tar'
            with tarfile.open(archive, 'w:') as output:
                for name in ('capture/lib/A.obj', 'capture/lib/a.obj'):
                    entry = tarfile.TarInfo(name)
                    entry.size = 1
                    output.addfile(entry, fileobj=io.BytesIO(b'A'))
            with self.assertRaisesRegex(ValueError, 'Duplicate Windows path'):
                unpack(archive, root)

    def test_requires_capture_for_library_implicitly_opened_by_linker(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            log = root / 'verbose.log'
            log.write_text('rust-lld: Reading sdk/k32.lib\nrust-lld: Reading k32.lib(do_a.obj)\n')
            self.assertEqual(check_reads(log, root, {'sdk/k32.lib'}), {('sdk/k32.lib', 'do_a.obj'):1})
            log.write_text('rust-lld: Reading missing.lib\n')
            with self.assertRaisesRegex(ValueError, 'unrecorded input'):
                check_reads(log, root, {'sdk/k32.lib'})


if __name__ == '__main__':
    unittest.main()
