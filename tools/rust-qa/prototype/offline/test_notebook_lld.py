"""Exercise the private MSVC profile with inert PE bytes. No executable runs."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import notebook_receipt as receipt
from test_notebook_receipt import IMPORTS, windows_image


def pin(table):
    return sha256(json.dumps(table, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class PrivateLld(unittest.TestCase):
    def setUp(self):
        self.rows = list(IMPORTS.items())[:2] + [('kernel32.dll', ['CloseHandle', 'Sleep'])]
        self.pin = pin(dict(self.rows))
        self.enterContext(patch.object(receipt, 'PRIVATE_LLD_IMPORTS', self.pin))
        self.enterContext(patch.object(receipt, 'WINDOWS_IMPORTS', pin(IMPORTS)))
        self.units = self.enterContext(patch.object(receipt, 'compiled', return_value=(155, 138)))
        self.code = dict(
            linker='rust-lld.exe', linkerFlavor='lld-link', linkFlags=['/timestamp:0', '/debug:none'],
            linkerSha256='9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62',
            rustDistributionSha256='8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec',
            windowsSdk='10.0.26100.0', vcToolsVersion='14.52.37025', debugInfo=0,
            remappedSourceRoots=['/ifw/source', '/ifw/gui-vendor', '/ifw/cargo-target'],
            coffTimestamp=0, debugDirectoryBytes=0)

    def review(self, image, **changes):
        record = dict(target='x86_64-pc-windows-msvc', executableSha256=sha256(image).hexdigest(),
                      lockSha256=receipt.WINDOWS_LOCK, registryReceiptSha256=receipt.kit_fixtures.RECEIPT,
                      codegen=self.code)
        return receipt.private_lld_review(image, {**record, **changes})

    def test_explicit_profiles_without_fallback(self):
        old = windows_image(list(IMPORTS.items()))
        self.assertEqual(receipt.runtime_review(old, IMPORTS)['importsSha256'], pin(IMPORTS))
        with self.assertRaisesRegex(ValueError, 'DLLs and symbols'):
            self.review(old)
        with self.assertRaisesRegex(ValueError, 'DLLs and symbols'):
            receipt.runtime_review(windows_image(self.rows), dict(self.rows))
        reordered = [(dll, names[::-1]) for dll, names in reversed(self.rows)]
        self.assertEqual(self.review(windows_image(reordered)),
                         dict(profile='private-msvc-rust-lld', importsSha256=self.pin, directImports=5,
                              vcImports=2, ucrtImports=1, delayImports=False, staticStartupRights='unverified'))

    def test_case_multiplicity_ordinal_and_delayed_or_hidden_imports(self):
        for dll, names in [('Kernel32.dll', ['CloseHandle', 'Sleep']), ('kernel32.dll', ['CloseHandle']),
                           ('kernel32.dll', ['Sleep', 'Sleep']), ('kernel32.dll', ['Sleep', 'Other'])]:
            with self.subTest(dll=dll, names=names), self.assertRaisesRegex(ValueError, 'DLLs and symbols'):
                self.review(windows_image(self.rows[:-1] + [(dll, names)]))
        ordinal = bytearray(windows_image(self.rows))
        ordinal[640:648] = (2**63 + 1).to_bytes(8, 'little')
        with self.assertRaisesRegex(ValueError, 'DLLs and symbols'):
            self.review(bytes(ordinal))
        with self.assertRaisesRegex(ValueError, 'descriptor count'):
            self.review(windows_image([('kernel32.dll', ['Hidden'])] + self.rows))
        with self.assertRaisesRegex(ValueError, 'delay imports'):
            self.review(windows_image(self.rows, (1, 0)))

    def test_compiler_and_executable_are_bound_to_the_same_native_profile(self):
        image = windows_image(self.rows)
        for field in ('target', 'executableSha256', 'lockSha256', 'registryReceiptSha256', 'codegen'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.review(image, **{field: None})
        for field in self.code:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'rust-lld profile'):
                self.review(image, codegen={**self.code, field: None})
        for offset in (68, 72, 248):
            changed = bytearray(image)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.review(bytes(changed))
        self.units.return_value = (154, 138)
        with self.assertRaisesRegex(ValueError, 'compiler inputs'):
            self.review(image)
