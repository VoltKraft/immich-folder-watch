"""Check snapshot input selection without starting a worker or opening a real donor."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import archived_import as observer


CURRENT = '55eead6822509b025979cf925052a50540d51928'
PREVIOUS = '239ac522b75e520faef213caf4c8eb60f67006d4'
WORKER = '819ed3d664515f5e4de32de65ff45c0deca91dd49e24745aca9616cc7640804d'
OLD_WORKER = '4419754fb84da0a57df5c51d480bb0e993c600040a8c773e052da315a49fa5d4'
DONOR = '70b356db2a759309b4c2a3bbc5a1d540fd439e0cdfee7515c9342d8d3c1ace0b'


class ArchiveSelected(Exception):
    """Stop at the first access to a validated archive."""


class InputSelection(unittest.TestCase):
    def select(self, revision, worker, donor=DONOR):
        hashes = {observer.WORKER: worker, Path('/handover.zip'): donor}
        with (
            patch.object(sys, 'argv', ['archived_import.py', 'x64']),
            patch.object(observer.socket, 'if_nameindex', return_value=[(1, 'lo')]),
            patch.object(Path, 'read_text', return_value=revision + '\n'),
            patch.object(observer, 'digest', side_effect=hashes.__getitem__),
            patch.object(observer.zipfile, 'ZipFile', side_effect=ArchiveSelected),
        ):
            observer.main()

    def test_accepts_each_exact_pair(self):
        for revision, worker in [(CURRENT, WORKER), (PREVIOUS, OLD_WORKER)]:
            with self.subTest(revision=revision), self.assertRaises(ArchiveSelected):
                self.select(revision, worker)

    def test_rejects_mismatches_before_opening_archive(self):
        for revision, worker, donor in [
            (CURRENT, OLD_WORKER, DONOR),
            (PREVIOUS, WORKER, DONOR),
            (CURRENT[:8], WORKER, DONOR),
            ('0' * 40, WORKER, DONOR),
            (CURRENT, '0' * 64, DONOR),
            (CURRENT, WORKER, observer.ARCHIVES['arm64']),
        ]:
            with self.subTest(revision=revision, worker=worker, donor=donor):
                error = io.StringIO()
                with redirect_stderr(error), self.assertRaises(SystemExit) as failure:
                    self.select(revision, worker, donor)
                self.assertEqual(failure.exception.code, 2)
                self.assertIn('Unexpected worker or archived handover.', error.getvalue())


if __name__ == '__main__':
    unittest.main()
