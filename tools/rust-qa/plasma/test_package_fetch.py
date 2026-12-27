"""Exercise the Plasma binary archive with the same opener and cache as the guest builder."""
import hashlib
from http.client import RemoteDisconnected
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError
from urllib.response import addinfourl

from prepare import fetch_package, snapshot_url


class PlasmaPackageFetch(unittest.TestCase):
    snapshot = "20261123T100000Z"
    body = b"pinned Plasma package"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cache = Path(temporary.name)
        self.entry = {"Architecture": "arm64", "Filename": "pool/main/f/fixture/fixture_1+test~1_arm64.deb",
                      "SHA256": hashlib.sha256(self.body).hexdigest(), "Size": str(len(self.body))}
        self.open = self.enterContext(patch("inputs.urllib.request.urlopen"))
        self.sleep = self.enterContext(patch("inputs.time.sleep"))
        self.report = self.enterContext(patch("builtins.print"))

    def acquire(self, arch="arm64", download=True):
        return fetch_package(self.entry, arch=arch, snapshot=self.snapshot, cache=self.cache, acquire=download)

    def urls(self):
        pool = self.entry["Filename"]
        return snapshot_url(self.snapshot, pool), "https://ports.ubuntu.com/ubuntu-ports/" + pool

    @staticmethod
    def status(url, code=503, **headers):
        return HTTPError(url, code, "Ubuntu response", headers, BytesIO(b"error page"))

    def test_native_and_all_packages_keep_the_signed_filename_and_work_offline_after_fallback(self):
        for native, arch, host, root, status in (
            ("arm64", "arm64", "ports.ubuntu.com", "ubuntu-ports", 504),
            ("arm64", "all", "ports.ubuntu.com", "ubuntu-ports", 503),
            ("arm64", "arm64", "ports.ubuntu.com", "ubuntu-ports", 502),
            ("amd64", "amd64", "archive.ubuntu.com", "ubuntu", 504),
            ("amd64", "all", "archive.ubuntu.com", "ubuntu", 503),
            ("amd64", "amd64", "archive.ubuntu.com", "ubuntu", 500),
        ):
            with self.subTest(native=native, package_architecture=arch, primary_status=status):
                pool = f"pool/universe/f/fixture/fixture_1+test~1_{arch}.deb"
                self.entry.update(Architecture=arch, Filename=pool)
                snapshot = snapshot_url(self.snapshot, pool)
                alternate = f"https://{host}/{root}/{pool}"
                self.open.reset_mock()
                self.sleep.reset_mock()
                self.report.reset_mock()
                errors = [self.status(snapshot, status) for _ in range(3)]
                self.open.side_effect = [*errors, addinfourl(BytesIO(self.body), {}, alternate, 200)]
                path = self.acquire(arch=native)
                self.assertEqual(path.read_bytes(), self.body)
                self.assertEqual(self.acquire(arch=native, download=False), path)
                self.assertEqual(self.open.call_args_list, [call(snapshot, timeout=60)] * 3 + [call(alternate, timeout=60)])
                self.assertEqual(self.sleep.call_args_list, [call(1), call(2)])
                self.report.assert_called_once_with(
                    f"Fetching {path.name} from {host} after HTTP {status} from snapshot.ubuntu.com", flush=True)
                self.assertTrue(all(error.closed for error in errors))
                path.unlink()

    def test_mixed_failures_refusals_and_redirects_cannot_select_the_ports_pool(self):
        snapshot, _ = self.urls()
        scenarios = [
            ([self.status(snapshot), RemoteDisconnected(), self.status(snapshot)], HTTPError),
            ([self.status(snapshot, 500), RemoteDisconnected(), self.status(snapshot, 502)], HTTPError),
            ([self.status(snapshot + "?another"), self.status(snapshot), self.status(snapshot)], HTTPError),
            ([self.status(snapshot, 502), self.status(snapshot + "?redirect", 500), self.status(snapshot, 503)], HTTPError),
            ([self.status("https://other.invalid/package")], HTTPError),
            ([self.status(snapshot, 404)], HTTPError),
            ([self.status(snapshot, 403)], HTTPError),
            ([self.status(snapshot, 501)], HTTPError),
            ([self.status(snapshot, 500), self.status(snapshot, 404)], HTTPError),
            ([URLError("connection failed")], URLError),
            ([self.status(snapshot), self.status(snapshot), self.status(snapshot, **{"Retry-After": "3600"})], HTTPError),
            ([addinfourl(BytesIO(self.body), {}, "https://other.invalid/package", 200)], ValueError),
        ]
        for attempts, failure in scenarios:
            with self.subTest(failure=failure, attempts=len(attempts)):
                self.open.reset_mock()
                self.open.side_effect = attempts
                with self.assertRaises(failure):
                    self.acquire()
                self.assertEqual(self.open.call_args_list, [call(snapshot, timeout=60)] * len(attempts))
                self.assertEqual(list(self.cache.iterdir()), [])
                self.report.assert_not_called()

    def test_size_and_digest_must_match_before_publication_from_either_origin(self):
        snapshot, ports = self.urls()
        for fallback in (False, True):
            for body, expected_size in ((self.body, len(self.body) + 1), (self.body, len(self.body) - 1),
                                        (b"x" * len(self.body), len(self.body))):
                with self.subTest(fallback=fallback, expected_size=expected_size):
                    self.entry["Size"] = str(expected_size)
                    origin = ports if fallback else snapshot
                    errors = [self.status(snapshot) for _ in range(3)] if fallback else []
                    self.open.reset_mock()
                    self.open.side_effect = [*errors, addinfourl(BytesIO(body), {}, origin, 200)]
                    with self.assertRaises(ValueError):
                        self.acquire()
                    self.assertEqual(self.open.call_count, len(errors) + 1)
                    self.assertEqual(list(self.cache.iterdir()), [])

    def test_primary_can_recover_from_a_single_server_error(self):
        snapshot, _ = self.urls()
        self.open.side_effect = [self.status(snapshot, 502), addinfourl(BytesIO(self.body), {}, snapshot, 200)]
        self.assertEqual(self.acquire().read_bytes(), self.body)
        self.assertEqual(self.open.call_args_list, [call(snapshot, timeout=60)] * 2)
        self.sleep.assert_called_once_with(1)
        self.report.assert_not_called()

    def test_cache_size_and_offline_misses_make_no_network_requests(self):
        with self.assertRaises(ValueError):
            self.acquire(download=False)
        (self.cache / Path(self.entry["Filename"]).name).write_bytes(self.body)
        self.entry["Size"] = str(len(self.body) + 1)
        for download in (True, False):
            with self.assertRaises(ValueError):
                self.acquire(download=download)
        self.open.assert_not_called()

    def test_refusal_at_the_exact_ports_url_is_terminal(self):
        snapshot, ports = self.urls()
        self.open.side_effect = [self.status(snapshot, code) for code in (503, 504, 503)] + [self.status(ports, 404)]
        with self.assertRaises(HTTPError) as failure:
            self.acquire()
        self.assertEqual((failure.exception.geturl(), failure.exception.code), (ports, 404))
        self.assertEqual(self.open.call_args_list, [call(snapshot, timeout=60)] * 3 + [call(ports, timeout=60)])
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_unreviewed_native_or_mismatched_package_architecture_is_refused_before_network(self):
        for native, arch in (("riscv64", "all"), ("amd64", "arm64"), ("arm64", "amd64")):
            with self.subTest(native=native, package_architecture=arch):
                self.entry.update(Architecture=arch, Filename=f"pool/main/f/fixture/fixture_1_{arch}.deb")
                with self.assertRaisesRegex(ValueError, "reviewed Ubuntu"):
                    self.acquire(arch=native)
        self.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
