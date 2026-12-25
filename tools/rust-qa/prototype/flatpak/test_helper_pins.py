import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import helper_pins as pins


REVIEWED = "485cd2594085c51d0c252f498138a4a43b3eaf83"
ORIGINAL = "448d53b9d669cf6046438e48acc4ed4a20e4ef50"
NEXT = "08551812640401294e09668d7d0e70f6f52bc3ea"
ORIGINAL_PIN = "a4e172464b204ec718d89b76f1ef4b62ba120e8c33ad540f20214f9920a55ca1"


def receipt():
    return dict(revision="1" * 40, commit="2" * 64, ref=pins.build.REF, experimental=False,
                metadataSha256=pins.METADATA, bundleSha256=pins.build.sha(b"original"), bundleBytes=8,
                files={"bin/immich-folder-watch": "3" * 64, "bin/immich-folder-watch-worker": "4" * 64})


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def apply_in_scratch(revision, diff):
    with tempfile.TemporaryDirectory() as work:
        for name in pins.BASE:
            path = Path(work) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pins.build.git("show", f"{revision}:{name}"))
        subprocess.run(["git", "apply", "--no-index", "-"], cwd=work, check=True, input=diff.encode())
        return {name: (Path(work) / name).read_text() for name in pins.BASE}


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
        apply_in_scratch(REVIEWED, diff)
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

    def test_original_bundle_reproduces_both_committed_helper_files(self):
        candidate = dict(
            revision=ORIGINAL, commit="6b24399dc7c7bf1cd4dd661ec3f56b8f86771d0d724732947404673a12d6dbb6",
            bundleSha256="8e0147575a894bff273c1b1e212ef348f7c20f765167db92816b92c540ad363a",
            bundleBytes=21_662_272, files={
                "bin/immich-folder-watch": "09ec036de93c6ad246e98d38e8d1bf7b81bb900b0eb11fb5fdb6e966e367836b",
                "bin/immich-folder-watch-worker": "e481c4cf268cc248d70ac3526bdba284325ba65fc652ecd1b5fe4d244653e9ff"})
        diff = pins.proposal(candidate, ORIGINAL_PIN)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "5c352693c7700c3b6dd18c75d39860a4a7f16844f8e603f0ac200236cd5628c3")
        for path, text in apply_in_scratch(ORIGINAL, diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_448D53B9}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=NEXT), ORIGINAL_PIN)

    def test_next_bundle_preserves_the_prior_writer_and_adds_distinct_tests(self):
        current = dict(receipt(), revision=NEXT)
        diff = pins.proposal(current, pins.build.sha(encode(current)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(NEXT, diff)
        for path, text in sources.items():
            before = pins.build.git("show", f"{pins.APPROVED_448D53B9}:{path}").decode()
            self.assertIn("    QA_448D53B9_PROFILE_PACKAGE,\n    QA_08551812_PROFILE_PACKAGE,\n];", text)
            tests = r"#\[test\]\s+fn (\w+)\("
            old, new = re.findall(tests, before), re.findall(tests, text)
            self.assertLess(set(old), set(new))
            self.assertEqual(len(new), len(old) + 1)
            self.assertEqual(len(new), len(set(new)))
        self.assertIn("let expected = QA_08551812_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_448D53B9_PROFILE_PACKAGE, QA_08551812_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_08551812_helper_and_extend_its_writer_order(self):
        candidate = dict(
            revision=NEXT, commit="72519c169a841384c8cd8baa1720f700b31a55ca866463c5c92e0bdda4cfb363",
            bundleSha256="a38ab60588e35587c0dfe4d51827aee614fbe18bcfcf9a94f8831d326e441b53",
            bundleBytes=21_655_280, files={
                "bin/immich-folder-watch": "e5f73492d467f377056027a008a438b193894f7d706b1e6b256f3ca88f5b4abb",
                "bin/immich-folder-watch-worker": "b9b0a87dcdb5ed0105218456613f26eeb55808f1c3882104f304892722d033e1"})
        diff = pins.proposal(candidate, "0ba0ee5b9ff3c6eb9aa379eabe1ecf0349c7eac292cb8578609f41c69863125d")
        self.assertEqual(pins.build.sha(diff.encode()),
                         "b8cd734d48606a897e56abe12db4231b7ded4a2f4106525207fc6ecdfb2e2cec")
        for path, text in apply_in_scratch(NEXT, diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_08551812}:{path}"))
        current = dict(receipt(), revision=pins.APPROVED_08551812)
        patch_text = pins.proposal(current, pins.build.sha(encode(current)))
        writer = apply_in_scratch(current["revision"], patch_text)[pins.WRITER]
        self.assertIn("fn installed_update_from_08551812_to_ab0b7922()", writer)
        self.assertIn("verify_installed_update(QA_08551812_PROFILE_PACKAGE, QA_AB0B7922_PROFILE_PACKAGE);", writer)

    def test_numeric_import_order_preserves_chronological_writer_order(self):
        candidate = dict(
            revision="0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b", commit="3ec420d76eeb1302bf6ec57b0124870e7dcfc6c93b9a62c030abba94cc2eaae0",
            bundleSha256="e8ba3f8693f253481081ac69cb8b14b9124623a58e903d221b73c7322cb9a3ca",
            bundleBytes=21_664_960, files={
                "bin/immich-folder-watch": "ee154aaa7582752ce8eeba688a6f9cd3c2746ee8e895144be32f53d1e979bc47",
                "bin/immich-folder-watch-worker": "9a5250a9b738069a5f55a15469993cd474b1b17b43575a2b8e16cf3acde4c01a"})
        diff = pins.proposal(candidate, "7c735bdde356dd035598a9b7dce13b993b3229b131dfb9bbc46d40f8c2819c9d")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_0BBAF0D7}:{path}"))
        self.assertEqual(pins.reviewed_policy(pins.APPROVED_0BBAF0D7)[1], "QA_0BBAF0D7_PROFILE_PACKAGE")

    def test_reproduce_the_edbe2024_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="edbe202430b4232cd4c49c5e3728d214f0820b07",
            commit="e738e11ae66ce73bb822a47446fee19ab7c2d423c436b36764fdbc676ffa7bf3",
            bundleSha256="a36eb62c1d50bfbee1254891045033da1086006e66b06a829423cbc18c88363c",
            bundleBytes=21_820_952, files={
                "bin/immich-folder-watch": "86ad3604c901a113a4297df7d923ca7ab4548dbed01e7a5a67a4302386ca143e",
                "bin/immich-folder-watch-worker": "d7a863fe7a16b3ecab8a55dba5cab530bb167f0ae4cd65b1bb913982a7ef80dc"})
        pin = "01b7ec6b6490447794ce0973d63946740aeda8e1eccd1a098427de8b7a3d51af"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "6bfb8c3ff30c1e6d36a32cd3e0b515a48723141419693a5827d9e71aa71014ea")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_EDBE2024}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_EDBE2024), pin)

    def test_f69ded14_uses_the_edbe2024_helper_for_a_review_only_proposal(self):
        revision = "f69ded148f2eb0fb1e8be85af2441bafe0072266"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_EDBE2024_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_EDBE2024)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_EDBE2024_PROFILE_PACKAGE,\n    QA_F69DED14_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_F69DED14_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_EDBE2024_PROFILE_PACKAGE, QA_F69DED14_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_f69ded14_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="f69ded148f2eb0fb1e8be85af2441bafe0072266",
            commit="0e446258a41b7b972127c1a21fe634758bc62f38724b646b500f47beed284264",
            bundleSha256="c51b0bdde4ca6c472ac1ed8c025b8ef103b6b776205a15842004c13dce6a9193",
            bundleBytes=21_821_352, files={
                "bin/immich-folder-watch": "7cc9bc3fa519550ad04eb400c29fa655d049744259e9ccc155aee042dcaeaf18",
                "bin/immich-folder-watch-worker": "8a1442beaf0aac826be19d8ceb4a2d4ac1a3f58633ff20c58ebdd8e034566f64"})
        pin = "1a8a37de75f4a62ce3e8985eba9672826b904c3fff6d17e76d28c1586462c19b"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "81b757e5b944bf5d7947d491422e0468d014b3c8971f5ba49f18104e6f057454")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_F69DED14}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_F69DED14), pin)

    def test_567c8472_uses_the_f69ded14_helper_for_a_review_only_proposal(self):
        revision = "567c847299727fc1e7bd24791f043bf2f77c0102"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_F69DED14_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_F69DED14)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_F69DED14_PROFILE_PACKAGE,\n    QA_567C8472_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_567C8472_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_F69DED14_PROFILE_PACKAGE, QA_567C8472_PROFILE_PACKAGE);",
                      sources[pins.WRITER])
        self.assertIn("use super::super::QA_448D53B9_PROFILE_PACKAGE;\n"
                      "use super::super::QA_567C8472_PROFILE_PACKAGE;\n"
                      "use super::super::QA_08551812_PROFILE_PACKAGE;", sources[pins.WRITER])

    def test_reproduce_the_567c8472_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="567c847299727fc1e7bd24791f043bf2f77c0102",
            commit="53f42b5bba6529b4ba33633078f4b9e0f31d6112a07af18e854daab16b032cc3",
            bundleSha256="3bb82ef9251b88ddc7b6f0cc71df126089d50d654087c69b8324018a6ccbea62",
            bundleBytes=21_825_608, files={
                "bin/immich-folder-watch": "928f866f086da8032b5b6b70ef5048fc34c2cb48e30b2245760ca07cf263776b",
                "bin/immich-folder-watch-worker": "548c55842a5e76de5fdc7b64365120bacffcf9e0eea9e5d2e783a7f486363c8e"})
        pin = "98e4112dc73dab72f16a0acde65c8836a9601224378e0f025fae6fd9d2ec66e0"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "c626190b8565b77c1abf97ac55ef8b555a6653078bfeb53ccdef3a410042700f")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_567C8472}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_567C8472), pin)

    def test_00ef48f4_uses_the_567c8472_helper_for_a_review_only_proposal(self):
        revision = "00ef48f4fca976135323ff8f360a69aab3244cb1"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_567C8472_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_567C8472)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_567C8472_PROFILE_PACKAGE,\n    QA_00EF48F4_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_00EF48F4_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_567C8472_PROFILE_PACKAGE, QA_00EF48F4_PROFILE_PACKAGE);",
                      sources[pins.WRITER])
        self.assertIn("use super::super::QA_0BBAF0D7_PROFILE_PACKAGE;\n"
                      "use super::super::QA_00EF48F4_PROFILE_PACKAGE;\n"
                      "use super::super::QA_448D53B9_PROFILE_PACKAGE;", sources[pins.WRITER])

    def test_reproduce_the_00ef48f4_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="00ef48f4fca976135323ff8f360a69aab3244cb1",
            commit="c3f95fa6795d0a22031aed9885bb728f432665257bb692db48834bec5a6c8f9e",
            bundleSha256="3ec6371048fd0080380035f2abd10755313c4f9f73458564f33622b985d8dbbc",
            bundleBytes=21_823_464, files={
                "bin/immich-folder-watch": "7159284f9ad4ffdd01e0d656e1cef625fe888b3dfa862be2c390a883d1f72031",
                "bin/immich-folder-watch-worker": "cfd6c7ae83aa0e2b5db1187e3f0ef86b93a4286e48200f72641609c8f1a9bd81"})
        pin = "31736c9361c8d7b0bc877e9f0d0023a45759701b94017b69ca6b0bd6e1e2afe7"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "0fe71791c63e74103ea316a05aaaa4be1402551d05b19ab08d58876638c467c3")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_00EF48F4}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_00EF48F4), pin)

    def test_bb98cf11_uses_the_00ef48f4_helper_for_a_review_only_proposal(self):
        revision = "bb98cf11ca2b64e9f710f77fe8d7f1dbee013170"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_00EF48F4_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_00EF48F4)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_00EF48F4_PROFILE_PACKAGE,\n    QA_BB98CF11_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_BB98CF11_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_00EF48F4_PROFILE_PACKAGE, QA_BB98CF11_PROFILE_PACKAGE);",
                      sources[pins.WRITER])
        self.assertIn("use super::super::QA_08551812_PROFILE_PACKAGE;\n"
                      "use super::super::QA_BB98CF11_PROFILE_PACKAGE;\n"
                      "use super::super::QA_EDBE2024_PROFILE_PACKAGE;", sources[pins.WRITER])

    def test_reproduce_the_eb9e9adb_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="eb9e9adba31ff29759aae2d7de31d744235dcedb",
            commit="3e770629c2c3bf2793ba815b9db9d08605f3896715ef35fbe14128ee5dba9f6a",
            bundleSha256="e4325ce8890c39c2f19e44c6af7766419680b435ad4cd81b96ab46762e87951c",
            bundleBytes=21_837_288, files={
                "bin/immich-folder-watch": "4c6cb94c922229696e6330c393ed7707ca51500452626cea974b0f0875a3f986",
                "bin/immich-folder-watch-worker": "98470ac5cb8b0d726e3cd0987ec8788de084f9e2cee0a80d9e2e2f418d11462d"})
        pin = "786bf3aa3e51e227794e4310d49fed4b24869d0da6ad7f21b21e30816d71feb3"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "2a432bccd098a40856c8686023d97ee6fe1c7f375e8c5509df773baba1334da0")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_EB9E9ADB}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_EB9E9ADB), pin)

    def test_reproduce_the_6860e960_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="6860e9607a6d1a4e52ca5ead4f8699ad35b927c0",
            commit="3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b",
            bundleSha256="0933d83a812a5a1d583b2c9fe12780e06f951b34fe50c9345674f8a30e9b3f3c",
            bundleBytes=21_939_376, files={
                "bin/immich-folder-watch": "b30291e5ad95c4a737f99881969ac6a25855dc0df10133d18db0cf818903a483",
                "bin/immich-folder-watch-worker": "e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2"})
        pin = "e890248b271bb0f85412253b2df3afc080d593c56d59819190e094f7db5795ab"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "3ccad5631e707712a8f8cba9635bb233f7b1d0dd9e8937563d3646a1b4578064")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_6860E960}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_6860E960), pin)

    def test_reproduce_the_e2845a6c_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="e2845a6cfe4b4f342c2170cfa41317ab2933a243",
            commit="36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525",
            bundleSha256="307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713",
            bundleBytes=21_942_192, files={
                "bin/immich-folder-watch": "269e3df86cfe7b3376d09b3cdfa730ee11d58b339a37037425feeb46797bd53e",
                "bin/immich-folder-watch-worker": "9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f"})
        pin = "33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "e73b18f4016c25dd8a6012ac7bfeedb8cac5342d8cdecf03372cebb1256d13f2")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_E2845A6C}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_E2845A6C), pin)

    def test_updates_preserve_all_earlier_transitions(self):
        for revision, origin, expected in (
                ("89770be31685d810e66b12843d9d9a5d41d1a5ae", "EB9E9ADB", pins.AFTER_EB9E9ADB),
                ("bc7b7918849bf5d16f182fd3b583315599b774b5", "586C6C36", pins.AFTER_586C6C36),
                ("d0e8d92e854256ad7416fcade700aa41049c9293", "BC7B7918", pins.AFTER_BC7B7918),
                ("bcb582c189ec9a4f81e98ce75241614e716cdd5d", "D0E8D92E", pins.AFTER_D0E8D92E),
                ("6db1b8ece884a478711654c55f791936b1730699", "BCB582C1", pins.AFTER_BCB582C1),
                ("56a250079d0ebbe4f2751c9714648ad801ea706e", "6DB1B8EC", pins.AFTER_6DB1B8EC),
                ("07e3a7efc245916cccf2236985b6cb91d56fd93c", "56A25007", pins.AFTER_56A25007),
                ("af03720db80a6bea63d3183c8def3a8851b4f468", "07E3A7EF", pins.AFTER_07E3A7EF),
                ("c77a5a00379ad3899d7860458a85ad81f07f77d2", "AF03720D", pins.AFTER_AF03720D),
                ("35097ab0763ca096a4f72f31693caed26507bf6c", "C77A5A00", pins.AFTER_C77A5A00),
                ("6860e9607a6d1a4e52ca5ead4f8699ad35b927c0", "35097AB0", pins.AFTER_35097AB0),
                ("e2845a6cfe4b4f342c2170cfa41317ab2933a243", "6860E960", pins.AFTER_6860E960),
                ("20c5c34db724969e0a8f744ecb28a091fcebbca8", "E2845A6C", pins.AFTER_E2845A6C)):
            with self.subTest(revision=revision):
                originals, previous = pins.reviewed_policy(revision)
                self.assertEqual(previous, f"QA_{origin}_PROFILE_PACKAGE")
                self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                                 expected)
                synthetic = dict(receipt(), revision=revision)
                diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
                self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                                 ["--- a/" + path for path in pins.BASE])
                sources = apply_in_scratch(revision, diff)
                target = f"QA_{revision[:8].upper()}_PROFILE_PACKAGE"
                for text in sources.values():
                    self.assertIn(f"    {previous},\n    {target},\n];", text)
                self.assertIn(f"let expected = {target};", sources[pins.LINUX])
                self.assertIn(f"verify_installed_update({previous}, {target});", sources[pins.WRITER])

    def test_586c6c36_replays_the_intermediate_89770be3_receipt_before_updating(self):
        revision = "586c6c36fd6116e6927dae12b23f188ab5b7ae96"
        synthetic = dict(receipt(), revision=revision)
        with patch.object(pins, "extend", wraps=pins.extend) as extend:
            diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        first, second = extend.call_args_list
        predecessor, pin = first.args[2:]
        self.assertEqual(predecessor["revision"], "89770be31685d810e66b12843d9d9a5d41d1a5ae")
        intermediate = pins.proposal(predecessor, pin)
        self.assertEqual(pins.build.sha(intermediate.encode()),
                         "391bfdedfa4dd71ae91033b79ea5f2cc4757f4bc7694c01a5d10da1d71842db1")
        self.assertEqual(second.args[0], apply_in_scratch(predecessor["revision"], intermediate))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_EB9E9ADB_PROFILE_PACKAGE,\n    QA_89770BE3_PROFILE_PACKAGE,\n"
                          "    QA_586C6C36_PROFILE_PACKAGE,\n];", text)
        for origin, target in (("EB9E9ADB", "89770BE3"), ("89770BE3", "586C6C36")):
            self.assertIn(f"let expected = QA_{target}_PROFILE_PACKAGE;", sources[pins.LINUX])
            self.assertIn(f"verify_installed_update(QA_{origin}_PROFILE_PACKAGE, QA_{target}_PROFILE_PACKAGE);",
                          sources[pins.WRITER])
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(synthetic, commit=predecessor["commit"]), pin)

    def test_586c6c36_requires_the_same_reviewed_helper_as_89770be3(self):
        revision = "586c6c36fd6116e6927dae12b23f188ab5b7ae96"
        synthetic = dict(receipt(), revision=revision)
        baseline = pins.reviewed_policy(revision)
        with patch.object(pins, "reviewed_policy", side_effect=[baseline, ({}, baseline[1])]):
            with self.assertRaisesRegex(ValueError, "shared helper baseline"):
                pins.proposal(synthetic, pins.build.sha(encode(synthetic)))

    def test_reproduce_the_3c272064_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="3c272064d2a18d5d96035da5ce9e27a22b87c46b",
            commit="9f22981a17b10b24e872d3b845f2b0a46d7f25642f726d950542894c48e1d275",
            bundleSha256="8458d5d47e6f345242fbc1e377b34c680a2e87087c1285851508db18080505d0",
            bundleBytes=21_847_568, files={
                "bin/immich-folder-watch": "a4a08e64c2a205df2c231bfb67a9539a0dc1c1a0fae312ad5dbd1d36dbe22ad6",
                "bin/immich-folder-watch-worker": "cbcfa090347433a21aba08c6afe6677a0bf0575973426d2bb7d52b15711e6052"})
        pin = "c986b9c5be19860a5c799966e1b8216ef3b8a8ef95b108f18c4928e2251c125e"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "87086867be0c90f1b89b93f2e1af049ef927387b36a5b4082bc28e2ba350f047")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_3C272064}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_3C272064), pin)

    def test_eb9e9adb_update_preserves_all_earlier_transitions(self):
        revision = "eb9e9adba31ff29759aae2d7de31d744235dcedb"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_3C272064_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_3C272064)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_3C272064_PROFILE_PACKAGE,\n    QA_EB9E9ADB_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_EB9E9ADB_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_3C272064_PROFILE_PACKAGE, QA_EB9E9ADB_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_9bd98eb0_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="9bd98eb0b94a4d401a4d246d66b240247d0b6395",
            commit="a8b4b49e821b37aac3ad35a8cc81c277c38ddb812eae76d287a4421e7cc5af23",
            bundleSha256="24f6d5a4c03853f062f60832bec6ccfdf9fc4247ddb6b815320109e5af9adb7c",
            bundleBytes=21_838_512, files={
                "bin/immich-folder-watch": "8227dba7df00dafb329e780ddcdbe247d7c1f879ad881d01a41445304c63fa19",
                "bin/immich-folder-watch-worker": "3141df8ab2a918e10399929a2f3c97d915856fe7d866770d3cec6222b41b69c2"})
        pin = "33138f18d7e00dbf49358a9382c5a4da5b3a6b2f1b5ddff7a0dd18c08175b0fa"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "d96b94ce5826b0c1bb414b6cdd3c12dd7af01f2e96ae419ab6b93b0f27f6b071")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_9BD98EB0}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_9BD98EB0), pin)

    def test_3c272064_update_preserves_all_earlier_transitions(self):
        revision = "3c272064d2a18d5d96035da5ce9e27a22b87c46b"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_9BD98EB0_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_9BD98EB0)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_9BD98EB0_PROFILE_PACKAGE,\n    QA_3C272064_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_3C272064_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_9BD98EB0_PROFILE_PACKAGE, QA_3C272064_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_ebfbe9f5_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="ebfbe9f5d7c3e378711365d47216f0a448ed8cdc",
            commit="a7be38c3bd54b2f7e3d84262fc4b8c5068da01ce491b8a5c5e9f4aef847aca0a",
            bundleSha256="e90cba96724be58cd90186e1a5889c81e3027bb66f15bfefb11320c2185ad353",
            bundleBytes=21_850_512, files={
                "bin/immich-folder-watch": "3bacd6d483226f5677605cde595317c7591025649451f9dddfbc3c6e780115fe",
                "bin/immich-folder-watch-worker": "0ff371b6a6148d4083b5c760ced2425fe25c734fae13936c21f369242ba894d4"})
        pin = "4b8ba518b789b3592da2c7de0bed3cd8d10baff822da46dc4ac85824afdd8d99"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "816b33e19f51ebcf273f881c9a5f515c9a7e5239835fc438717bbb63a7257e43")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_EBFBE9F5}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_EBFBE9F5), pin)

    def test_9bd98eb0_update_preserves_all_earlier_transitions(self):
        revision = "9bd98eb0b94a4d401a4d246d66b240247d0b6395"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_EBFBE9F5_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_EBFBE9F5)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_EBFBE9F5_PROFILE_PACKAGE,\n    QA_9BD98EB0_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_9BD98EB0_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_EBFBE9F5_PROFILE_PACKAGE, QA_9BD98EB0_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_83b43f00_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="83b43f00850439d494ff33454609e686cacbaa27",
            commit="219902b207d75979b0627a027b9a1f183cedc25c8b12d7454909a5ce5184eea4",
            bundleSha256="7c6a3fbcf9594b926e5409f640856aa26b6953dceb7920827c025afac6a976ae",
            bundleBytes=21_845_384, files={
                "bin/immich-folder-watch": "e0dd020a5bd0037da096781ca662e22f17281104340cb8cc479cee34ce9132bc",
                "bin/immich-folder-watch-worker": "80d401601d37c20f28a1d6d1835f9627800ae844c9ba8a8c91f8413213806e07"})
        pin = "5c3983b6cfd3ef3c54283f111354ffbf949dfd05be4f5f3752de1e6a979c2902"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "1b1dd6d5bdd41e48fbe3f1aeb58c6cc3921b5b87fbde6b95208b1e07c8cef14b")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_83B43F00}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_83B43F00), pin)

    def test_ebfbe9f5_update_preserves_all_earlier_transitions(self):
        revision = "ebfbe9f5d7c3e378711365d47216f0a448ed8cdc"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_83B43F00_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_83B43F00)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_83B43F00_PROFILE_PACKAGE,\n    QA_EBFBE9F5_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_EBFBE9F5_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_83B43F00_PROFILE_PACKAGE, QA_EBFBE9F5_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_f6ca516c_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="f6ca516cc64acf0c6591f03946548c9c3cc12851",
            commit="43d6b0da989ea24f9e725f4345cb417d30ef1ed4047321ff111b2b4cc8583788",
            bundleSha256="311210d53929074909723cbfc22b044264540abdd57a291784618078dd3bd3a7",
            bundleBytes=21_841_800, files={
                "bin/immich-folder-watch": "0b372f3d5d703f346b99144d4d19469b142d1319f591fb08e671b643795246c7",
                "bin/immich-folder-watch-worker": "202e99fac320a618bbbc70530626e98ff6d4b89f256c11dc11baf8f8677b69b7"})
        pin = "f8f4189f1a2ff18108021f8ec43ff3c882bda5335933bb2c4a75dec5b70432be"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "df17e3a4bc576411a6d10185186f2796d7f068be004f16def09263690ade19e2")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_F6CA516C}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_F6CA516C), pin)

    def test_83b43f00_update_preserves_all_earlier_transitions(self):
        revision = "83b43f00850439d494ff33454609e686cacbaa27"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_F6CA516C_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_F6CA516C)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_F6CA516C_PROFILE_PACKAGE,\n    QA_83B43F00_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_83B43F00_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_F6CA516C_PROFILE_PACKAGE, QA_83B43F00_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_58d54666_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="58d546665ad7dd1b74c445563b025ea3dc1974db",
            commit="89e35889cb00c371960a01f3e4e541886c471265ebfdd49aa0787a8c24278529",
            bundleSha256="45301a04a5630fbee400aea4c730b23e0c6f226813e3bab0370fb9d2bb7c7b41",
            bundleBytes=21_844_288, files={
                "bin/immich-folder-watch": "f67afa916a6fde584137dde7e44c8c1042cda6924cd90abf701644b40a1890e5",
                "bin/immich-folder-watch-worker": "7248d49acfbdd170648ec9f1dc13688e9416cc41dda9a3fa5a40cec875147954"})
        pin = "70ef3344104743a5e5e8087f913aebbfcc97b3326fcbe356bf20866d66773096"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "5172efa981947d7ddaeb28a20143139ec9a3a6c5475c7b7aec888027544f1265")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_58D54666}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_58D54666), pin)

    def test_f6ca516c_update_preserves_all_earlier_transitions(self):
        revision = "f6ca516cc64acf0c6591f03946548c9c3cc12851"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_58D54666_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_58D54666)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_58D54666_PROFILE_PACKAGE,\n    QA_F6CA516C_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_F6CA516C_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_58D54666_PROFILE_PACKAGE, QA_F6CA516C_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_2d37d918_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="2d37d9187c717f32d2100b5fd269165bedfc8515",
            commit="6281757fd79e4b4840e8e755d35c215830c0ce6b7b8851a7d84881e682a9cfce",
            bundleSha256="b99551aa7f256652439177cce97d0bfbb7717364c05ecca941d6133fb527f2d8",
            bundleBytes=21_844_664, files={
                "bin/immich-folder-watch": "8b5fe0b159477106b0cb450321028985110163de085ce61822ff48c34febe909",
                "bin/immich-folder-watch-worker": "33a4a648fc17bb82aade96ec4cd64b8ad69a9291d036183d0ce7dd036afd9bc6"})
        pin = "e705f5ed44373066984a2ce57a2a9ef064f02e45ae51cd75d50e7df975b4c128"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "22e2eeee48a26578e97928d6d0444497ee1afc58c544ce96f307e6f9c1183b1d")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_2D37D918}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_2D37D918), pin)

    def test_58d54666_update_preserves_all_earlier_transitions(self):
        revision = "58d546665ad7dd1b74c445563b025ea3dc1974db"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_2D37D918_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_2D37D918)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_2D37D918_PROFILE_PACKAGE,\n    QA_58D54666_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_58D54666_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_2D37D918_PROFILE_PACKAGE, QA_58D54666_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_37a79e77_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="37a79e7706d19b9ec4c5e167e1f9dca2fa01c917",
            commit="66efc1773e58c47e8100a0b5fea55fd471b7de0412a8cf35192e6438382e8d21",
            bundleSha256="a4375f1f4d18ccc78aab7f8e096b4e567c50a1e1622884e1b216dd05fd230eaa",
            bundleBytes=21_828_176, files={
                "bin/immich-folder-watch": "483fca5eb03b79f8e4a48217baaa25559247f0a791e1d5bdee4e7ef1d7dd0590",
                "bin/immich-folder-watch-worker": "a89d8632483590ba97c0156e30870176a13a007e512fea05b5887ebab21cfd1d"})
        pin = "88dfca748d62c38f08cf8f831767fcfb07e56fb8f4aeae07e77291db49a01774"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "87908f74af43a8c5ed6ff7fa2f4a0edf464a826e7131e8c44f1a627dac1d2063")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_37A79E77}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_37A79E77), pin)

    def test_2d37d918_update_preserves_all_earlier_transitions(self):
        revision = "2d37d9187c717f32d2100b5fd269165bedfc8515"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_37A79E77_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_37A79E77)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_37A79E77_PROFILE_PACKAGE,\n    QA_2D37D918_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_2D37D918_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_37A79E77_PROFILE_PACKAGE, QA_2D37D918_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reproduce_the_bb98cf11_helper_from_its_original_receipt(self):
        candidate = dict(
            revision="bb98cf11ca2b64e9f710f77fe8d7f1dbee013170",
            commit="b27967eb56d1e81555bbe18358f0ffa42506e92c06f4d9b0ba267c0e477ad0b5",
            bundleSha256="b23d89f96ba100ab39cc80a826bed5e9d315c71c4117974a006f0757a2c61d4b",
            bundleBytes=21_809_640, files={
                "bin/immich-folder-watch": "72da76d58632901c0bea6b9564dfa85b151b879a6595da766ac842c417a8f681",
                "bin/immich-folder-watch-worker": "5ab87954b04387539e09e173bd46bd24dc98f0c253cdc015df41bf3147a4e527"})
        pin = "ee892033564135b742b8831c0f374ade1af5578aa8ece319e9518a1a21213cdb"
        diff = pins.proposal(candidate, pin)
        self.assertEqual(pins.build.sha(diff.encode()),
                         "d779842729dc1f0670ebb15198c98a9615f9867915715d33d502fd4378786cf9")
        for path, text in apply_in_scratch(candidate["revision"], diff).items():
            self.assertEqual(text.encode(), pins.build.git("show", f"{pins.APPROVED_BB98CF11}:{path}"))
        with self.assertRaisesRegex(ValueError, "already known"):
            pins.proposal(dict(candidate, revision=pins.APPROVED_BB98CF11), pin)

    def test_37a79e77_update_preserves_all_earlier_transitions(self):
        revision = "37a79e7706d19b9ec4c5e167e1f9dca2fa01c917"
        originals, previous = pins.reviewed_policy(revision)
        self.assertEqual(previous, "QA_BB98CF11_PROFILE_PACKAGE")
        self.assertEqual({path: pins.build.sha(text.encode()) for path, text in originals.items()},
                         pins.AFTER_BB98CF11)
        synthetic = dict(receipt(), revision=revision)
        diff = pins.proposal(synthetic, pins.build.sha(encode(synthetic)))
        self.assertEqual([row for row in diff.splitlines() if row.startswith("-")],
                         ["--- a/" + path for path in pins.BASE])
        sources = apply_in_scratch(revision, diff)
        for text in sources.values():
            self.assertIn("    QA_BB98CF11_PROFILE_PACKAGE,\n    QA_37A79E77_PROFILE_PACKAGE,\n];", text)
        self.assertIn("let expected = QA_37A79E77_PROFILE_PACKAGE;", sources[pins.LINUX])
        self.assertIn("verify_installed_update(QA_BB98CF11_PROFILE_PACKAGE, QA_37A79E77_PROFILE_PACKAGE);",
                      sources[pins.WRITER])

    def test_reject_foreign_history_and_reverted_or_partly_changed_policy(self):
        git = pins.build.git

        def altered(*args):
            if args[0] == "show" and args[1].endswith(":" + pins.WRITER):
                return git("show", ORIGINAL + ":" + pins.WRITER)
            return git(*args)

        with patch.object(pins.build, "git", side_effect=altered), self.assertRaisesRegex(ValueError, "Review changed"):
            pins.reviewed_policy(NEXT)
        with patch.object(pins.build, "git", return_value=b"unrelated"), self.assertRaisesRegex(ValueError, "divergent"):
            pins.reviewed_policy(NEXT)
        with self.assertRaisesRegex(ValueError, "unrelated"):
            pins.reviewed_policy("170eb55a178f121aa570d42730b572cfc4bf9093")

    def test_branch_and_helper_directory_are_checked_independently_of_the_supplied_revision(self):
        git = pins.build.git

        def absent(*args):
            if args == ("merge-base", "--is-ancestor", NEXT, "refs/heads/rewrite/rust"):
                raise subprocess.CalledProcessError(1, args)
            return git(*args)

        def reverted(*args):
            if args[:2] == ("ls-tree", NEXT):
                return git("ls-tree", ORIGINAL, "--", pins.SOURCE)
            return git(*args)

        for operation, issue in ((absent, "unrelated"), (reverted, "Review changed")):
            with patch.object(pins.build, "git", side_effect=operation), self.assertRaisesRegex(ValueError, issue):
                pins.reviewed_policy(NEXT)

    def test_compiler_from_another_source_tree_cannot_authorize_the_same_programs(self):
        compiler = dict(gitArchiveSha256="0" * 64, executables=dict.fromkeys(pins.build.PROGRAMS))
        compiler["locks"] = {name: pins.build.sha(pins.build.git("show", f"{REVIEWED}:rust/{name}"))
                             for name in ("Cargo.lock", "desktop/Cargo.lock")}
        with patch.object(pins.build, "portable", return_value={"compiler.json": encode(compiler)}):
            with self.assertRaisesRegex(ValueError, "Compiler receipt"):
                pins.compiler_inputs(REVIEWED, None, "unused", Path("inventory.json"))


if __name__ == "__main__":
    unittest.main()
