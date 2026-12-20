"""Portable controls for the distinction between program, input and worker file."""
import struct
import unittest

import worker_decision as w


def runtime():
    return dict(mingw='ZPL-2.1', llvm=w.LLVM, windowsRs='MIT',
                runtime={'core': dict(selected='MIT', additions={'tables': 'Unicode-3.0'}),
                         'compiler_builtins': dict(selected='MIT AND (' + w.LLVM + ')',
                                                   additions={'other': 'Apache-2.0'})})


def application():
    return {w.ROOT_PACKAGE: dict(component=w.PROJECT, evidence='mapped')}


class WorkerDecision(unittest.TestCase):
    def test_scoped_code_and_data_remain_in_the_file_conclusion(self):
        ledger = application()
        ledger['macro'] = dict(component=None, evidence='host')
        ledger['possible'] = dict(component='MIT', evidence='conditional')
        ledger['source'] = dict(component=None, evidence='inactive path')
        expression = w.conclude(ledger, runtime(), {'tables': 'MIT AND BSD-3-Clause'})
        self.assertEqual(expression, w.PROJECT + ' AND Apache-2.0 AND (' + w.LLVM + ') AND BSD-3-Clause'
                                                 ' AND MIT AND Unicode-3.0 AND ZPL-2.1')
        with self.assertRaisesRegex(ValueError, 'program'):
            w.conclude({}, runtime(), {})

    def test_type_names_and_speculative_retention_cannot_add_a_grant(self):
        for kind in ('symbol', 'conditional'):
            ledger = application()
            ledger['candidate'] = dict(component='BSD-2-Clause-Views', evidence=kind)
            with self.assertRaisesRegex(ValueError, 'uncertain'):
                w.conclude(ledger, runtime(), {})

    def test_only_the_selected_donor_is_counted(self):
        src = 'MIT AND ' + w.DONOR
        self.assertEqual(w.selection(w.CHACHA, src, True, {w.CHACHA: 'MIT'}), 'MIT')
        self.assertEqual(w.selection(w.CHACHA, src, True, {w.CHACHA: src}), src)
        self.assertIsNone(w.selection(w.CHACHA, src, False, {}))
        with self.assertRaisesRegex(ValueError, 'selection'):
            w.selection(w.CHACHA, 'MIT', True, {w.CHACHA: src})

    def test_no_alternative_or_absent_condition_becomes_a_conjunction(self):
        for invalid in ['MIT OR Apache-2.0', 'NONE', 'NOASSERTION', '', '(MIT AND ISC)']:
            with self.assertRaisesRegex(ValueError, 'term'):
                w.flatten([invalid])

    def test_custom_permissions_need_an_extracted_text(self):
        class Notices:
            def read(self, path):
                return b'## LicenseRef-ring-public-domain\nSUPERCOP ref10 and Mike Hamburg'
        with self.assertRaisesRegex(ValueError, 'licensing information'):
            empty = dict(hasExtractedLicensingInfos=[])
            w.references(w.RING + ' AND LicenseRef-Missing', empty, empty, Notices())

    def test_an_extra_payload_or_resource_directory_reopens_the_review(self):
        image = bytearray(1600)
        pe = 128
        struct.pack_into('<I', image, 60, pe)
        struct.pack_into('<4sHHIIIHHH', image, pe, b'PE\0\0', 0x8664, 6, 0, 1536, 0, 240, 34, 0x20b)
        struct.pack_into('<I', image, pe + 84, 768)
        for i, name in enumerate((b'.text', b'.rdata', b'.data', b'.pdata', b'.tls', b'.reloc')):
            struct.pack_into('<8sIIII', image, pe + 264 + i * 40, name, 128, i * 128, 128, 768 + i * 128)
        struct.pack_into('<I', image, 1536, 4)
        image[-1] = 1
        with self.assertRaisesRegex(ValueError, 'payload'):
            w.image_scope(image, 'x64', {})
        image[pe + 152] = 1
        with self.assertRaisesRegex(ValueError, 'resources'):
            w.image_scope(image, 'x64', {})
