"""Inert inputs for the legacy UI fixture review."""
from io import BytesIO
import tarfile
import unittest

import wix_ui_history as ui


def tree(extra=None):
    raw = BytesIO()
    with tarfile.open(fileobj=raw, mode='w:gz') as archive:
        for name, value in {'wix-test/src/ext/UI/wixlib/License.rtf': b'example', **(extra or {})}.items():
            info = tarfile.TarInfo(name)
            info.size = len(value)
            archive.addfile(info, BytesIO(value))
    return raw.getvalue()


class UIHistory(unittest.TestCase):
    def test_require_the_exact_archives_before_inspection(self):
        with self.assertRaisesRegex(ValueError, 'Release digest'):
            ui.reference('wix311rtm', b'other', b'')
        with self.assertRaisesRegex(ValueError, 'Source digest'):
            ui.source_check(b'other', 'missing', 'wix-test', b'example', b'')

    def test_reassess_a_cabinet_or_different_placeholder(self):
        raw = tree({'wix-test/data/Cab1.CAB': b''})
        with self.assertRaisesRegex(ValueError, 'cabinet'):
            ui.source_check(raw, ui.sha(raw), 'wix-test', b'example', b'')
        with self.assertRaisesRegex(ValueError, 'placeholder'):
            ui.source_check(raw, ui.sha(raw), 'wix-test', b'other', b'')

    def test_newline_conversion_counts_a_distinct_candidate(self):
        raw = tree({'wix-test/renamed': b'x' * 1008 + b'\n'})
        pin = ui.hashlib.md5(b'x' * 1008 + b'\r\n', usedforsecurity=False).digest()
        result = ui.source_check(raw, ui.sha(raw), 'wix-test', b'example', pin)
        self.assertEqual(result['rawAndCrlfCandidates'], 1)
        self.assertEqual(result['productMatches'], ['wix-test/renamed'])
