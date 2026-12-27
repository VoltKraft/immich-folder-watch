"""Synthetic COFF map comparisons only. No Notebook or Microsoft files needed."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notebook_maps as maps


SYMBOLS = ''' Address Publics by Value Rva+Base Lib:Object
 0001:00000000 entry 0000000140001000 entry.obj
 0001:00000010 startup 0000000140001010 mock:startup.obj
 entry point at 0001:00000000
'''
SECTIONS = '''Address Size Align Out In Symbol
00001000 00000011 4096 .text
00001000 00000001 16 entry.obj:(.text)
00001010 0000000a 16 startup.obj:(.text)
00001020 00000002 16 startup.obj:(.data)
00001030 00000000 16 ignored.obj:(.text)
'''


class Maps(unittest.TestCase):
    def test_duplicate_library_candidates_and_unassigned_sections(self):
        roots = [Path(self.enterContext(tempfile.TemporaryDirectory())) for _ in range(2)]
        for root in roots:
            (root / 'mock.lib').write_bytes(b'!<arch>\n' + b'startup.obj/'.ljust(48) + b'2'.ljust(10) + b'`\nAB')
        report = maps.contributions(SYMBOLS, SECTIONS, roots)
        self.assertEqual(set(report), {'entry.obj', 'startup.obj'})
        self.assertEqual(report['entry.obj']['candidates'], [])
        self.assertEqual(report['startup.obj']['mappedBytes'], 12)
        candidates = report['startup.obj']['candidates']
        self.assertEqual([row['libIndex'] for row in candidates], [0, 1])
        self.assertEqual(candidates[0]['objectSha256'], sha256(b'AB').hexdigest())
        self.assertNotIn(str(roots[0]), str(report))

    def test_msvc_long_archive_members_and_standalone_drive_paths(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        first = r'E:\agent builds\start up.obj'
        second = r'D:\another\START UP.OBJ'

        def member(name, data):
            return name.ljust(48) + str(len(data)).encode().ljust(10) + b'`\n' + data + b'\n' * (len(data) % 2)

        table = first.encode() + b'\0' + second.encode() + b'\0'
        (root / 'ms.test.lib').write_bytes(b'!<arch>\n' + member(b'//', table) + member(b'/0', b'AB')
                                           + member(f'/{len(first)+1}'.encode(), b'CD'))
        symbols = SYMBOLS.replace('mock:startup.obj', 'ms.test:' + first).replace('entry.obj', r'D:\obj\entry.obj')
        sections = SECTIONS.replace('startup.obj', first)
        report = maps.contributions(symbols, sections, [root])
        self.assertEqual(report['entry.obj']['symbolLibraries'], [])
        self.assertEqual(report['start up.obj']['mappedBytes'], 12)
        matches = report['start up.obj']['candidates']
        self.assertEqual([row['memberIndex'] for row in matches], [1, 2])
        self.assertEqual([row['objectSha256'] for row in matches], [sha256(x).hexdigest() for x in (b'AB', b'CD')])
        self.assertNotIn('agent builds', str(report))

    def test_native_drive_qualified_object_after_library_and_symbol_flags(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / 'mock.lib').write_bytes(b'!<arch>\n' + b'startup.obj/'.ljust(48) + b'2'.ljust(10) + b'`\nAB')
        path = r'D:\agent\_work\project\startup.obj'
        symbols = SYMBOLS.replace('mock:startup.obj', 'f i mock:' + path)
        report = maps.contributions(symbols, SECTIONS.replace('startup.obj', path), [root])
        self.assertEqual(report['startup.obj']['symbolLibraries'], ['mock.lib'])
        self.assertEqual(report['startup.obj']['candidates'][0]['memberIndex'], 0)

    def test_incomplete_input(self):
        for symbols, sections in [('', SECTIONS), (SYMBOLS, SYMBOLS), (SYMBOLS, SECTIONS.replace('.obj', '.o')),
                                  (SYMBOLS, SECTIONS)]:
            with self.assertRaises(ValueError):
                maps.contributions(symbols, sections, [])

    def test_only_the_final_binary_receives_map_options_and_must_match(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        record = dict(registryReceiptSha256='reference', executableSha256='reference', codegen={}, compilerUnits={})
        env = dict(CARGO_TARGET_DIR=str(root))
        with patch.object(maps.windows_build, 'prepare', return_value=(root, env)), \
                patch.object(maps.code, 'release', return_value=(env, {}, [], None)), \
                patch.object(maps.code, 'verify_image', return_value={}), \
                patch.object(maps.code, 'sha', side_effect=['reference', 'changed']), \
                patch.object(maps.portable_units, 'from_messages', return_value={}), \
                patch.object(maps.subprocess, 'check_output') as run:
            with self.assertRaisesRegex(ValueError, 'ordinary Notebook'):
                maps.capture(root, root, record)
            command = run.call_args.args[0]
            self.assertEqual(command[:2], ['cargo', 'rustc'])
            self.assertEqual(command[command.index('--bin') + 1], 'job-notebook')
            self.assertEqual(command[command.index('--') + 1:], ['-Clink-arg=/map:' + str(root / 'symbols.map'),
                                                                '-Clink-arg=/lldmap:' + str(root / 'sections.map')])
