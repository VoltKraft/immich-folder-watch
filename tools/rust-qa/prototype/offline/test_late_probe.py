"""Inert checks for private notice input comparisons."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import late_probe as probe
finally:
    sys.path.pop(0)


class ProbeTests(unittest.TestCase):
    def test_reject_changed_inventory_before_archive_access(self):
        with TemporaryDirectory() as tmp:
            report = Path(tmp) / 'delta.json'
            report.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                probe.review(report, None, None)

    def test_missing_and_substituted_probe(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            items = {}
            for expected in ('nine distinct', 'SHA-256'):
                raw = json.dumps(dict(additional=items)).encode()
                report = root / 'report'
                report.write_bytes(raw)
                with (patch.object(probe, 'REPORT', probe.sha(raw)), self.assertRaisesRegex(ValueError, expected)):
                    probe.review(report, root, None)
                items['1'] = dict(name=f'rust-realtime-{probe.TARGET}-head', revision='head', digest='sha256:bad')
                (root / '1.zip').write_bytes(b'not an archive')

    def test_reject_wrong_run(self):
        with ZipFile(BytesIO(), 'w') as archive:
            result = dict(passed=True, target=probe.TARGET, head='a', workflowRun='1')
            archive.writestr('result.json', json.dumps(result))
            with self.assertRaisesRegex(ValueError, 'run'):
                probe.inspect(archive, dict(revision='a', run='2'))

    def test_notice_and_archive_checked_separately(self):
        buffer = BytesIO()
        text = b'Example'
        with tarfile.open(fileobj=buffer, mode='w:gz') as tar:
            header = tarfile.TarInfo('hyper-util-0.1.21/LICENSE')
            header.size = len(text)
            tar.addfile(header, BytesIO(text))
        raw = buffer.getvalue()
        package = dict(name='hyper-util', version='0.1.21', archiveSha256=probe.sha(raw),
                       notices={'LICENSE': probe.sha(text)})
        graph = dict(packages=[package])
        self.assertEqual(probe.crate_notices(graph, None, raw), {'crates/hyper-util-0.1.21/LICENSE': text})
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            probe.crate_notices(graph, None, raw + b'x')
        package['notices']['LICENSE'] = probe.sha(b'something else')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            probe.crate_notices(graph, None, raw)


if __name__ == '__main__':
    unittest.main()
