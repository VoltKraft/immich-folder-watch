"""Exercise the actual byte checks and temporary files without network access."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError

from bidi_candidate import acquire_candidate

URL = "https://example.invalid/original"
DATA = b"reviewed input"
DIGEST = sha256(DATA).hexdigest()


class DownloadTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "original"
        self.fetch = self.enterContext(patch("urllib.request.urlopen"))
        self.sleep = self.enterContext(patch("time.sleep"))

    def tearDown(self):
        self.assertEqual(list(self.path.parent.iterdir()), [self.path] if self.path.is_file() else [])

    def unavailable(self, status=503, headers=None):
        error = HTTPError(URL, status, "unavailable", headers or {}, BytesIO())
        self.addCleanup(error.close)
        return error

    def acquire(self):
        acquire_candidate(self.path, URL, DIGEST)

    def test_busy_source_recovers_after_the_short_retries(self):
        self.fetch.side_effect = [self.unavailable() for _ in range(3)] + [BytesIO(DATA)]
        self.acquire()
        self.assertEqual(self.path.read_bytes(), DATA)
        self.assertEqual(self.fetch.call_args_list, [call(URL, timeout=90)] * 4)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2), call(15)])

    def test_persistent_failure_remains_a_failure(self):
        self.fetch.side_effect = [self.unavailable() for _ in range(6)]
        with self.assertRaises(HTTPError):
            self.acquire()
        self.assertEqual(self.fetch.call_count, 6)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2), call(15), call(1), call(2)])
        self.assertFalse(self.path.exists())

    def test_no_extra_attempt_on_permanent_error_or_explicit_backoff(self):
        for error in (self.unavailable(404), self.unavailable(headers={"Retry-After": "120"})):
            with self.subTest(error=error):
                self.fetch.reset_mock()
                self.fetch.side_effect = [self.unavailable(), self.unavailable(), error]
                with self.assertRaises(HTTPError):
                    self.acquire()
                self.assertEqual(self.fetch.call_count, 3)

    def test_bad_bytes_never_reach_the_cache(self):
        for data in (b"incorrect", b"x" * 10_000_001):
            with self.subTest(size=len(data)):
                self.fetch.reset_mock()
                self.fetch.side_effect = [BytesIO(data)]
                with self.assertRaises(ValueError):
                    self.acquire()
                self.fetch.assert_called_once()
                self.sleep.assert_not_called()
                self.assertFalse(self.path.exists())
