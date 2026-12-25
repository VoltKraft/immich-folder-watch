"""Portable WiX 2 and 3 evidence checks without Internet, archived programs or external tools."""
from hashlib import sha1
from io import BytesIO
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import wix2_archive as old
import wix_legacy as legacy


class LegacyChecks(unittest.TestCase):
    def test_fixed_and_text_versions_are_not_interchangeable(self):
        data = bytes.fromhex('bd04effe') + bytes(4) + struct.pack('<4H', 11, 3, 0, 11810)
        raw = data + '3.11.0.11810'.encode('utf-16le')
        self.assertEqual(legacy.version(raw, '3.11.0.11810'), '3.11.11810.0')
        for bad in (data, raw + data):
            with self.assertRaisesRegex(ValueError, 'version resource'):
                legacy.version(bad, '3.11.0.11810')

    def test_classic_pdb_identity_and_algorithm(self):
        name = b'/src/files/C:\\s\\src\\file.cs\0'
        header = bytes(8) + b'age!' + bytes(range(16)) + struct.pack('<I', len(name))
        info = header + name + struct.pack('<6I', 1, 4, 0, 0, 0, 2)
        image = b'RSDS' + bytes(range(16)) + b'age!'
        checksum = bytes(48) + bytes.fromhex('ec1618ff5eaa104d87f76f4963833460') + struct.pack('<II', 20, 0)
        streams = [b'', info, checksum + bytes(20)]
        self.assertEqual(legacy.documents(streams, image), {'/src/files/C:/s/src/file.cs': bytes(20)})
        for bad in (image + image, image[:-1]):
            with self.assertRaisesRegex(ValueError, 'identity'):
                legacy.documents(streams, bad)
        streams[2] = bytes(92)
        with self.assertRaisesRegex(ValueError, 'checksum record'):
            legacy.documents(streams, image)

    def test_pdb_matches_bytes_and_distinguishes_generated_inputs(self):
        files = {f'src/{n}.cs': f'code {n}\r\n'.encode() for n in range(175)}
        records = {'/src/files/x/' + k: sha1(v, usedforsecurity=False).digest() for k, v in files.items()}
        subset = dict(list(records.items())[:3])
        self.assertFalse(legacy.compare_documents(subset, files, False)['generatedSha1'])
        with self.assertRaisesRegex(ValueError, 'coverage'):
            legacy.compare_documents(records, files, True)
        for name in ('wix.cs', 'messages.cs'):
            records['/src/files/x/build/obj/ship/x86/wix/' + name] = bytes(20)
        self.assertEqual(len(legacy.compare_documents(records, files, True)['matched']), 175)
        with self.assertRaisesRegex(ValueError, 'generated'):
            legacy.compare_documents(records, files, False)
        files['src/1.cs'] = b'code 1\n'
        with self.assertRaisesRegex(ValueError, 'compiler source'):
            legacy.compare_documents(subset, files, False)

    def test_generator_selection_requires_license_and_fresh_output(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'selected'
        files = dict.fromkeys(legacy.GENERATOR_INPUTS, b'source')
        for bad in (dict(files, **{'extra.exe': b''}), {k: v for k, v in files.items() if k != 'LICENSE.TXT'}):
            with self.assertRaisesRegex(ValueError, 'selection'):
                legacy.write_inputs(root, bad)
            self.assertFalse(root.exists())
        legacy.write_inputs(root, files)
        self.assertEqual({p.relative_to(root).as_posix(): p.read_bytes()
                          for p in root.rglob('*') if p.is_file()}, files)
        with self.assertRaises(FileExistsError):
            legacy.write_inputs(root, files)

    def test_wrong_wix_archive_stops_before_parsing(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            legacy.historical(Path(__file__))

    def test_only_the_requested_range_is_accepted(self):
        class Response(BytesIO):
            status = 206
            headers = {'Content-Range': 'bytes 20-23/' + str(old.SIZE)}

            def geturl(self):
                return old.URL

        for status, content, size in ((206, b'abc', old.SIZE), (200, b'abcd', old.SIZE),
                                      (206, b'abcd', 40), (206, b'abcde', old.SIZE)):
            response = Response(content)
            response.status = status
            response.headers = {'Content-Range': f'bytes 20-23/{size}'}
            with patch.object(old.urllib.request, 'urlopen', return_value=response), self.assertRaises(ValueError):
                old.request(20, 4)
        with patch.object(old.urllib.request, 'urlopen', return_value=Response(b'abcd')):
            self.assertEqual(old.request(20, 4), b'abcd')

    def test_local_record_and_directory_must_agree(self):
        out = BytesIO()
        with ZipFile(out, 'w', compression=ZIP_DEFLATED) as z:
            z.writestr('sample', b'unique')
        with ZipFile(out) as z:
            item, = z.infolist()
            raw = out.getvalue()[:z.start_dir]
        with patch.object(old, 'request', return_value=raw):
            self.assertEqual(old.member(item, 0, len(raw)), b'unique')
        for bad in (raw + b'x', raw.replace(b'sample', b'sample'.upper()), raw[:-1]):
            with patch.object(old, 'request', return_value=bad), self.assertRaises(ValueError):
                old.member(item, 0, len(raw))

    def test_pins_before_write_and_offline_readback(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'trial'
        with patch.dict(old.PINS, trial=(3, old.sha(b'one'))):
            for content, crc in ((b'two', None), (b'one', 0)):
                with self.assertRaises(ValueError):
                    old.obtain(path, True, lambda: content, crc)
                self.assertFalse(path.exists())
            old.obtain(path, True, lambda: b'one')
            with self.assertRaises(FileExistsError):
                old.obtain(path, True, lambda: b'one')
            self.assertEqual(old.obtain(path, False, None), b'one')
            path.write_bytes(b'two')
            with self.assertRaises(ValueError):
                old.obtain(path, False, None)

    def test_changed_rtm_stamp_or_notice_needs_review(self):
        files = dict.fromkeys(['CPL.TXT', 'src/ui/wixui/License.rtf', 'src/votive/Setup/License.rtf',
                               'src/candle/candle.exe.config', 'src/candle/candle.exe.manifest'], b'same')
        binary = dict.fromkeys(['CPL.TXT', 'License.rtf', 'candle.exe.config'], b'same')
        files.update({'inc/wixver.cs': b'AssemblyVersion("2.0.0.0") AssemblyFileVersion("2.0.7518.0")',
                      'inc/wixver.h': b'"2.0.7518.0"', 'wix.include': b'file.wixver wixver.cs',
                      'src/candle/candle.build': b'${file.wixver}'})
        for name in ('candle.cs', 'AssemblyInfo.cs', 'candle.rc'):
            files['src/candle/' + name] = b'Common Public License 1.0'
        self.assertEqual(len(old.check_source(files, binary, b'same')), len(files))
        for path in files:
            with patch.dict(files, {path: b'changed'}), self.assertRaises(ValueError):
                old.check_source(files, binary, b'same')

    def test_cvs_line_endings_and_binary_icon(self):
        files = {'src/candle/' + n: b'a\r\nb' for n in ('App.ico', *'abcdefg')}

        def digest(kind, data):
            return sha1(kind + b' %d\0' % len(data) + data, usedforsecurity=False).digest()

        icon = b'100644 App.ico\0' + digest(b'blob', b'a\r\nb')
        text = b''.join(b'100644 %c\0' % c + digest(b'blob', b'a\nb') for c in b'abcdefg')
        expected = digest(b'tree', icon + text).hex()
        with patch.object(old, 'CVS_CANDLE', expected):
            self.assertEqual(old.candle_tree(files), expected)
            files['src/candle/a'] = b'a\nb'
            self.assertEqual(old.candle_tree(files), expected)
            files['src/candle/App.ico'] = b'a\nb'
            with self.assertRaisesRegex(ValueError, 'CVS'):
                old.candle_tree(files)
            files.pop('src/candle/a')
            with self.assertRaisesRegex(ValueError, 'size'):
                old.candle_tree(files)

    def test_header_scan_detects_possible_earlier_version(self):
        refs = 'head ref\n' * 34

        def git(*args, stdin=None):
            if args[0] == 'rev-list':
                return b''.join(f'{i} inc/wixver.h\n'.encode() for i in range(253))
            return b''.join(k + b' blob 4\n' + stamp + b'\n' for k in stdin.splitlines())

        stamp = b'7518'
        self.assertEqual(old.version_headers(git, refs), 253)
        stamp = b'5805'
        with self.assertRaisesRegex(ValueError, '5805'):
            old.version_headers(git, refs)


if __name__ == '__main__':
    unittest.main()
