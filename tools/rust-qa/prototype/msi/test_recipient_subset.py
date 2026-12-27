"""Cross-check the standalone WiX archive observer using only synthetic inputs."""
from functools import partial
import gzip
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_sdk_selected as historical
import wix_sources as source

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'offline'))
import recipient_subset as subset
sys.path.pop(0)


class ArchiveComparison(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.text = b'\xef\xbb\xbf; synthetic\r\n\r\n' + b''.join(
            f'{i:04d}=Köln={i} '.encode() + b'x' * (i % 160) + b'\r\n' for i in reversed(range(396)))
        count, data = source.error_table(self.text)
        self.assertEqual(count, 396)
        self.table = data.replace(b'\n', b'\r\n')
        self.icon = self.root / 'stub.ico'
        self.icon.write_bytes(b'placeholder')

    def test_pins_match_the_build_recipe(self):
        self.assertEqual(subset.PREFIX, 'wix-' + source.sdk.WIX_REVISION + '/')
        self.assertEqual(subset.ERRORS, source.ERRORS)
        self.assertEqual(subset.ICON, source.ICON)
        self.assertEqual(subset.RESOURCE, historical.RESOURCE)
        self.assertEqual(subset.CONTENTS, dict(selected=historical.CONTENTS, edited=historical.EDITED_CONTENTS))

    def test_independent_resource_encoding(self):
        self.assertEqual(subset.resource(self.text), self.table)
        for text in (b'0100=one', self.text + b'0000=duplicate', self.text + b'xxx1=bad',
                     self.text.replace(b'0001=', b'0001=' + b'x' * 16384)):
            with self.assertRaises(ValueError):
                subset.resource(text)

    def inputs(self, route):
        name = 'texts-originals.zip' if route == 'selected' else 'texts-edited.zip'
        raw = {f'src/{i}.cs': f'test-{route}-{i}'.encode() for i in range(1025)}
        raw.update({'LICENSE.TXT': b'license', 'OSMFEULA.txt': b'terms', source.ERRORS + '.txt': self.text})
        with ZipFile(self.root / name, 'w') as archive:
            for path, data in raw.items():
                archive.writestr(path, data)
            if route == 'edited':
                archive.writestr('notices/windows-sys-MIT.txt', b'kept outside compiler input')
                archive.writestr('selection.json', b'{}')
        expected = {k: v for k, v in raw.items() if not k.endswith('Errors.txt')}
        expected.update({source.ERRORS + '.resources': self.table, source.ICON: self.icon.read_bytes()})
        hashes = {path: historical.digest(data) for path, data in expected.items()}
        pin = historical.digest(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode())
        self.enterContext(patch.dict(subset.CONTENTS, {route: pin}))
        self.enterContext(patch.object(subset, 'RESOURCE', historical.digest(self.table)))
        return expected, {p: historical.digest((self.root / p).read_bytes()) for p in (name, 'stub.ico')}

    def test_both_archives_match_the_historical_writer(self):
        for route in ('selected', 'edited'):
            expected, pins = self.inputs(route)
            actual = subset.source_files(route, self.root, pins)
            self.assertEqual(actual, expected)
            original = historical.write_subset(self.root / route, subset.PREFIX, expected)
            self.assertEqual(subset.verify(route, self.root, pins, original), original)

    def test_same_files_with_other_compression_require_matching_local_replay(self):
        expected, pins = self.inputs('edited')
        original = historical.write_subset(self.root / 'original', subset.PREFIX, expected)
        alternate_gzip = SimpleNamespace(GzipFile=partial(gzip.GzipFile, compresslevel=1))
        with patch.object(historical, 'gzip', alternate_gzip), patch.object(subset, 'gzip', alternate_gzip):
            alternate = historical.write_subset(self.root / 'variant', subset.PREFIX, expected)
            self.assertNotEqual(alternate, original)
            self.assertEqual(subset.verify('edited', self.root, pins, alternate), alternate)
            with self.assertRaisesRegex(ValueError, 'regenerated'):
                subset.verify('edited', self.root, pins, original)
        with self.assertRaisesRegex(ValueError, 'regenerated'):
            subset.verify('edited', self.root, pins, alternate)

    def test_changed_input_or_content_pin_is_rejected(self):
        _, pins = self.inputs('selected')
        for path in pins:
            with self.assertRaisesRegex(ValueError, 'Changed subset input'):
                subset.source_files('selected', self.root, dict(pins, **{path: '0' * 64}))
        with patch.dict(subset.CONTENTS, selected='0' * 64):
            with self.assertRaisesRegex(ValueError, 'subset contents'):
                subset.source_files('selected', self.root, pins)
        with patch.object(subset, 'RESOURCE', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'resource'):
                subset.source_files('selected', self.root, pins)


if __name__ == '__main__':
    unittest.main()
