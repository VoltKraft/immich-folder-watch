"""Regression controls for the data passed between the native worker and SQLite assessment."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from run import run_worker_activities
from evidence import sha256, write_json
from worker_activity import (PRODUCT_HANDOFF, PRODUCT_PATH, ROOT, SCENARIOS, original_bytes, original_rows,
                             product_readback, run_backup, stale_control)
from verify_activity import check_peer_requests, schema


class WorkerActivityTests(unittest.TestCase):
    def test_stale_refusal_identifies_the_download_attempt_and_its_before_backup(self):
        request = {"token": "1" * 32, "beforeSha256": "2" * 64}
        refusal = {"format": "ifw-worker-backup-stale-v1", "token": request["token"],
                   "sourceSha256": request["beforeSha256"]}
        line = b"IFW_WORKER_STALE=" + json.dumps(refusal).encode() + b"\n"
        reason = b'Error: "no completed worker download"\n'
        stale_control(line + reason, request, 1)
        for data, code in ((reason, 1), (line + line + reason, 1), (line + reason, 0),
                           (line.replace(b"1" * 32, b"3" * 32) + reason, 1),
                           (line.replace(b"2" * 64, b"4" * 64) + reason, 1)):
            with self.subTest(data=data, code=code), self.assertRaises(ValueError):
                stale_control(data, request, code)

    def test_stale_upload_and_download_refusals_cannot_be_exchanged(self):
        request = {"token": "1" * 32, "beforeSha256": "2" * 64}
        marker = json.dumps({"format": "ifw-worker-upload-backup-stale-v1", "token": request["token"],
                             "sourceSha256": request["beforeSha256"]}).encode()
        refusal = b"IFW_WORKER_STALE=" + marker + b'\nError: "no completed worker upload"\n'
        stale_control(refusal, request, 1, upload=True)
        with self.assertRaises(ValueError):
            stale_control(refusal, request, 1)
        with self.assertRaises(ValueError):
            stale_control(refusal.replace(b"worker-upload-backup", b"worker-backup"), request, 1, upload=True)
        with self.assertRaises(ValueError):
            stale_control(refusal.replace(b"completed worker upload", b"completed worker download"), request, 1, upload=True)

    def test_restarted_peer_requires_its_original_asset_without_new_requests(self):
        asset = {"id": "asset-original", "originalFileName": "capture.jpg"}
        valid = {"uploads": 0, "downloads": 0, "rejectedRequests": [], "listings": [asset]}
        check_peer_requests(valid, 0, asset)
        for key, value in (("uploads", 1), ("downloads", 1), ("rejectedRequests", [{"method": "AddAssetsToAlbumAsync",
                           "arguments": ["Camera", "asset-original"]}]), ("listings", []), ("listings", [None]),
                           ("listings", [dict(asset, id="asset-other")])):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                check_peer_requests({**valid, key: value}, 0, asset)

    def test_earlier_repair_and_deletion_donors_need_their_own_refusal(self):
        request = {"token": "1" * 32, "beforeSha256": "2" * 64}
        for kind, reason in (("repair", "no pending worker timestamp repair"), ("deletion", "no worker tombstone")):
            marker = {"format": f"ifw-worker-{kind}-backup-stale-v1", "token": request["token"],
                      "sourceSha256": request["beforeSha256"]}
            lines = b"IFW_WORKER_STALE=" + json.dumps(marker).encode() + f'\nError: "{reason}"\n'.encode()
            with self.subTest(kind=kind):
                stale_control(lines, request, 1, kind=kind)
                other = "deletion" if kind == "repair" else "repair"
                with self.assertRaises(ValueError):
                    stale_control(lines, request, 1, kind=other)

    def test_oversized_backup_is_rejected_before_readback(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "returned.db")
            with path.open("xb") as file:
                file.truncate((16 << 20) + 1)
            with self.assertRaises(ValueError):
                original_bytes(path, 16 << 20)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires a Unix FIFO")
    def test_archive_reader_refuses_a_fifo_and_its_link_without_waiting(self):
        with tempfile.TemporaryDirectory() as root:
            fifo = Path(root, "fifo")
            link = Path(root, "returned.db")
            os.mkfifo(fifo)
            link.symlink_to(fifo)
            for path in (fifo, link):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    original_bytes(path, 16 << 20)


class ProductHandoffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.probe, self.product = self.root / "validator", self.root / "writer"
        self.probe.write_bytes(b"validator")
        self.product.write_bytes(b"product")
        self.donor = self.root / "donor.db"
        db = sqlite3.connect(self.donor)
        try:
            sql = ROOT / "rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql"
            db.executescript(sql.read_text(encoding="utf-8"))
            self.schema = schema(db)
        finally:
            db.close()

    def exercise(self, kind, *, copy=False, stale_product=False):
        case = SCENARIOS[kind]
        directory = self.root / kind
        exchange = directory / "exchange"
        exchange.mkdir(parents=True)
        (exchange / "before.db").write_bytes(b"earlier donor")
        shutil.copyfile(self.donor, exchange / "after.db")
        request = {"format": case.stem + "-backup-request-v1", "token": "c" * 32,
                   "beforeSha256": sha256(exchange / "before.db"), "afterSha256": sha256(exchange / "after.db")}
        write_json(exchange / "request.json", request)
        rust = {"format": case.receipt_format, "token": request["token"], "sourceSha256": request["afterSha256"],
                "restoredSha256": request["afterSha256"], "productBackup": {
                    "library": "ifw-persistence", "path": PRODUCT_PATH, "sha256": request["afterSha256"]}}

        def producer(args, **kwargs):
            name = args[2]
            self.assertEqual(args, [self.probe, exchange, name, request[name + "Sha256"],
                                    self.product.resolve(strict=True)])
            if name == "before":
                stale = {"format": case.stem + "-backup-stale-v1", "token": request["token"],
                         "sourceSha256": request["beforeSha256"]}
                kwargs["stderr"].write(b"IFW_WORKER_STALE=" + json.dumps(stale).encode() +
                                       f'\nError: "{case.stale_reason}"\n'.encode())
                if stale_product:
                    (directory / "product").mkdir()
                return subprocess.CompletedProcess(args, 1)
            snapshot = directory / PRODUCT_PATH
            snapshot.parent.mkdir(parents=True)
            shutil.copyfile(self.donor, snapshot)
            if copy:
                shutil.copyfile(snapshot, exchange / "returned.db")
            else:
                os.link(snapshot, exchange / "returned.db")
            kwargs["stdout"].write(json.dumps(rust).encode())
            return subprocess.CompletedProcess(args, 0)

        with patch("worker_activity.subprocess.run", side_effect=producer):
            # Windows may expose the same temporary directory under an 8.3 alias.
            run_backup(self.probe, directory, {}, kind=kind,
                       product_executable=directory / ".." / self.product.name)
        return directory, rust, request

    def test_original_product_survives_archive_extraction_for_each_scenario(self):
        for kind in SCENARIOS:
            with self.subTest(kind=kind):
                directory, rust, request = self.exercise(kind)
                returned = directory / "exchange/returned.db"
                ready = json.loads((returned.parent / "ready.json").read_bytes())
                digest = ready["restoredSha256"]
                returned.unlink()
                shutil.copyfile(directory / PRODUCT_PATH, returned)
                rows = original_rows(returned, self.schema, digest)
                platform = "windows" if os.name == "nt" else "linux"
                result = product_readback(directory, rust, request, platform, self.schema, digest, rows,
                                          self.product, self.probe)
                self.assertEqual(result["rowids"], {k: [r[0] for r in values] for k, values in rows.items()})
                self.assertEqual(result["productExecutableSha256"], sha256(self.product))
                self.assertEqual(result["validatorExecutableSha256"], sha256(self.probe))
                self.assertEqual(result["snapshotSha256"], digest)

    def test_prepublication_rejects_a_copy_or_an_output_from_the_stale_donor(self):
        for kind, kwargs, reason in (("upload", {"copy": True}, "original product file"),
                                     ("repair", {"stale_product": True}, "stale donor")):
            if kwargs.get("copy") and os.name == "nt" and not self.donor.stat().st_ino:
                continue
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, reason):
                self.exercise(kind, **kwargs)
            self.assertFalse((self.root / kind / "exchange/ready.json").exists())

    def test_replay_checks_program_bytes_roundtrip_token_and_physical_rowids(self):
        directory, rust, request = self.exercise("deletion")
        digest = request["afterSha256"]
        rows = original_rows(directory / PRODUCT_PATH, self.schema, digest)
        wrong_rows = dict(rows)
        wrong_rows["sync_entries"] = [(99, *r[1:]) for r in rows["sync_entries"]]
        for product, validator, data, r, reason in (
                (self.probe, self.probe, rows, request, "productExecutableSha256"),
                (self.product, self.product, rows, request, "validatorExecutableSha256"),
                (self.product, self.probe, wrong_rows, request, "physical rows"),
                (self.product, self.probe, rows, dict(request, token="d" * 32), "unrelated")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                product_readback(directory, rust, r, "windows", self.schema, digest, data, product, validator)
        receipt = json.loads((directory / PRODUCT_HANDOFF).read_bytes())
        receipt["sameFileAtHandoff"] = None
        write_json(directory / PRODUCT_HANDOFF, receipt)
        self.assertIsNone(product_readback(directory, rust, request, "windows", self.schema, digest,
                                           rows, self.product, self.probe)["sameFileAtHandoff"])
        with self.assertRaisesRegex(ValueError, "file identity"):
            product_readback(directory, rust, request, "linux", self.schema, digest, rows, self.product, self.probe)


class WorkerActivityRunnerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name)
        self.probe = self.output / "probe"
        self.product = self.output / "product-writer"
        self.assembly = self.output / "assembly"
        self.probe.write_bytes(b"Rust fixture")
        self.product.write_bytes(b"Rust product fixture")
        self.assembly.write_bytes(b"C# fixture")
        self.result = {"source": "test-source"}

    def run_cases(self, trial):
        with patch("worker_activity.run", side_effect=trial):
            run_worker_activities(self.output, self.result, self.probe, self.product, self.assembly,
                                  sys.executable, os.environ, "synthetic-target")

    def test_independent_cases_retain_their_original_results_and_failures(self):
        def trial(directory, *args, kind, product_executable):
            self.assertEqual(product_executable, self.product)
            directory.mkdir()
            (directory / "worker.log").write_text(kind)
            if kind in ("upload", "deletion"):
                raise ValueError(kind + " fixture failed")
            return {"case": kind}

        with self.assertRaisesRegex(RuntimeError, "upload, deletion"):
            self.run_cases(trial)
        activity = json.loads((self.output / "result.json").read_bytes())["workerActivity"]
        self.assertEqual(activity["readback"], {"case": "download"})
        self.assertEqual(activity["repairReadback"], {"case": "repair"})
        self.assertEqual(set(activity["failures"]), {"upload", "deletion"})
        for kind, failure in activity["failures"].items():
            self.assertIn("ValueError: " + kind + " fixture failed", (self.output / failure["log"]).read_text())
            self.assertEqual((self.output / failure["directory"] / "worker.log").read_text(), kind)

    def test_success_keeps_the_existing_readback_names(self):
        self.run_cases(lambda *args, kind, product_executable: kind)
        self.assertEqual(set(self.result["workerActivity"]),
                         {"rustExecutable", "productExecutable", "testAssembly", "readback", "uploadReadback",
                          "deletionReadback", "repairReadback"})
        self.assertEqual(self.result["workerActivity"]["productExecutable"], sha256(self.product))

    def test_failed_case_with_a_changed_executable_stops_the_remaining_cases(self):
        for changed in (self.probe, self.product, self.assembly):
            attempted = []

            def change_and_fail(*args, kind, product_executable):
                attempted.append(kind)
                changed.write_bytes(changed.read_bytes() + b" changed")
                raise ValueError("fixture failed")

            with self.subTest(changed=changed.name), self.assertRaisesRegex(ValueError, "executable changed"):
                self.run_cases(change_and_fail)
            self.assertEqual(attempted, ["download"])
            self.assertEqual(self.result["workerActivity"]["failures"]["download"]["error"], "fixture failed")

    def test_cancellation_stops_before_the_next_case(self):
        attempted = []

        def cancel(*args, kind, product_executable):
            attempted.append(kind)
            raise KeyboardInterrupt()

        with self.assertRaises(KeyboardInterrupt):
            self.run_cases(cancel)
        self.assertEqual(attempted, ["download"])
        self.assertNotIn("failures", self.result["workerActivity"])
