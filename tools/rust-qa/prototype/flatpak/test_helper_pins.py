import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import helper_pins as pins


REVIEWED = "485cd2594085c51d0c252f498138a4a43b3eaf83"


def receipt():
    return dict(revision="1" * 40, commit="2" * 64, ref=pins.build.REF, experimental=False,
                metadataSha256=pins.METADATA, bundleSha256=pins.build.sha(b"original"), bundleBytes=8,
                files={"bin/immich-folder-watch": "3" * 64, "bin/immich-folder-watch-worker": "4" * 64})


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


class HelperPins(unittest.TestCase):
    def test_require_the_independent_receipt_pin_and_original_policy(self):
        expected = receipt()
        raw = encode(expected)
        digest = pins.build.sha(raw)
        revision = expected["revision"]
        self.assertEqual(pins.receipt_for(raw, digest, revision), expected)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            pins.receipt_for(encode(dict(expected, bundleBytes=9)), digest, revision)
        for change in (dict(revision="5" * 40), dict(commit="bad"), dict(experimental=True),
                       dict(ref=expected["ref"].replace("x86_64", "aarch64")), dict(metadataSha256="7" * 64)):
            other = encode(dict(expected, **change))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "policy"):
                pins.receipt_for(other, pins.build.sha(other), revision)
        duplicate = raw.replace(b"{\n", b'{\n  "experimental": true,\n', 1)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pins.receipt_for(duplicate, pins.build.sha(duplicate), revision)

    def test_same_size_replacement_and_truncation_are_refused_before_import(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "candidate.flatpak"
            for data in (b"tampered", b"origina"):
                path.write_bytes(data)
                with self.subTest(data=data), self.assertRaisesRegex(ValueError, "Bundle bytes"):
                    pins.reimport(path, receipt(), {}, Path(work))
                self.assertFalse((Path(work) / "original.flatpak").exists())

    def test_import_must_have_exact_tree_and_modes(self):
        listing = ("d00755 0 0 0 /\n-00644 0 0 292 /metadata\nd00755 0 0 0 /files\n"
                   "d00755 0 0 0 /files/bin\n-00755 0 0 10 /files/bin/worker\n")
        assets = {"bin/worker": b"test"}
        pins.check_tree(listing, assets)
        for other in (listing.replace("-00755", "-00644"), listing.replace("-00755", "l00755"),
                      listing.replace("0 0 10", "9 0 10"), listing.replace("/worker", "/missing"),
                      listing + "-00755 0 0 4 /files/bin/other\n", listing + listing, ""):
            with self.subTest(listing=other), self.assertRaises(ValueError):
                pins.check_tree(other, assets)

    def test_proposal_only_adds_one_package_and_its_controls_to_reviewed_sources(self):
        current = dict(receipt(), revision=REVIEWED)
        diff = pins.proposal(current, pins.build.sha(encode(current)))
        with tempfile.TemporaryDirectory() as work:
            for name in pins.BASE:
                path = Path(work) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(pins.build.git("show", f"{REVIEWED}:{name}"))
            subprocess.run(["git", "apply", "--check", "-"], cwd=work, check=True, input=diff.encode())
        headers = [row for row in diff.splitlines() if row.startswith("-")]
        self.assertEqual(headers, ["--- a/" + path for path in pins.BASE])
        additions = [row[1:] for row in diff.splitlines() if row.startswith("+") and not row.startswith("+++")]
        name = "QA_" + current["revision"][:8].upper() + "_PROFILE_PACKAGE"
        self.assertEqual(additions.count(f"    {name},"), 2)
        self.assertIn(f"        verify_installed_update(CURRENT_PROFILE_PACKAGE, {name});", additions)
        for digest in [current["commit"], current["bundleSha256"], *current["files"].values()]:
            self.assertEqual(diff.count(digest), 1)
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(current, commit="7ea6833a31e87174c9aaea5f767366d8cdc5c42373271a0025ad1542b4d990fe"),
                          "0" * 64)
        with patch.object(pins.build, "git", return_value=b"changed installer policy"):
            with self.assertRaisesRegex(ValueError, "Review changed"):
                pins.proposal(current, "0" * 64)

    def test_compiler_from_another_source_tree_cannot_authorize_the_same_programs(self):
        compiler = dict(gitArchiveSha256="0" * 64, executables=dict.fromkeys(pins.build.PROGRAMS))
        compiler["locks"] = {name: pins.build.sha(pins.build.git("show", f"{REVIEWED}:rust/{name}"))
                             for name in ("Cargo.lock", "desktop/Cargo.lock")}
        with patch.object(pins.build, "portable", return_value={"compiler.json": encode(compiler)}):
            with self.assertRaisesRegex(ValueError, "Compiler receipt"):
                pins.compiler_inputs(REVIEWED, None, "unused", Path("inventory.json"))


if __name__ == "__main__":
    unittest.main()
