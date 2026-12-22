"""Portable notices retain source-level rights for exactly the selected components."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import gnullvm_notices as native
import portable_notices as portable
import portable_sbom


ROOT = portable.ROOT
BASELINES = portable.COMBINED / "qualified-notices-7517e3b/first"
HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
CURRENT = Path(os.environ.get("IFW_CURRENT_INVENTORY", portable.COMBINED / "runs/candidate/inventory.json"))
PREVIOUS_WINDOWS_REVISION = "0caf81653c615fa148419f7e68d19b46aa8a39ba"
PREVIOUS_CONNECTOR_REVISION = "3b70decdd2cb701c06cb5feae087ee677c643c9d"


class CreatorTests(unittest.TestCase):
    def test_selected_generator_controls_tool_revision(self):
        old = 'Tool: immich-folder-watch-portable-sbom'
        current = (ROOT / portable_sbom.FORMAT_SOURCE).read_bytes()
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', side_effect=[b'legacy generator', current]):
            self.assertEqual(portable_sbom.spdx_creator(HEAD), old)
            self.assertEqual(portable_sbom.spdx_creator(HEAD), old + '-' + HEAD)


def import_archive(platform):
    target = portable.application_target(platform, HEAD)
    return {native.crate_name(target) + " v0.52.6"} if target.endswith("-gnullvm") else set()


class WindowsComponents(unittest.TestCase):
    def test_import_descriptions_are_distinct_from_statically_linked_runtimes(self):
        for target in native.PINS:
            with self.subTest(target=target):
                crate = native.crate_name(target)
                key = crate + " v0.52.6"
                prefix = "crates/" + crate + "-0.52.6/"
                licenses = {p: p.encode() for p in native.LICENSES}
                editor, worker = (stem + ".exe" for stem in portable_sbom.NAMES)
                cargo = {key: ["host", target]}
                arm = target.startswith("aarch64-")
                programs = {editor: dict(cargo=cargo), worker: dict(cargo=cargo if arm else {})}

                def assemble():
                    members = {prefix + path: data for path, data in licenses.items()}
                    packages, edges = [], []
                    with patch.dict(native.LICENSES, {p: native.sha(raw) for p, raw in licenses.items()}), \
                            patch.object(portable.sbom, "blob", side_effect=lambda _, p: (ROOT/p).read_bytes()):
                        records, guide = portable_sbom.windows_components(
                            target, HEAD, programs, members, packages, lambda *edge: edges.append(edge))
                    self.assertIn("MinGW-w64", guide)
                    self.assertEqual({row["name"]: row["licenseConcluded"] for row in packages},
                                     {k: v["licenseConcluded"] for k, v in records.items()})
                    return edges

                edges = assemble()
                ident = portable.sbom.ident
                expected = [(ident("Executable", exe), "STATIC_LINK", ident("Native", lib))
                            for lib in ("libunwind", "mingw-w64") for exe in (editor, worker)]
                expected += [(ident("Native", "windows-rs"), "BUILD_DEPENDENCY_OF", ident("Executable", exe),
                              "Import descriptions from " + key) for exe in ((editor, worker) if arm else (editor,))]
                self.assertCountEqual(edges, expected)
                programs[worker]["cargo"] = {} if arm else cargo
                with self.assertRaisesRegex(ValueError, "import archive"):
                    assemble()


class PortableSourceIdentity(unittest.TestCase):
    def test_unreviewed_decoder_manifest_is_refused(self):
        source = portable.workspace_http.DECODERS.read_bytes()
        with patch.object(portable.sbom, "blob", return_value=source + b" "):
            with self.assertRaisesRegex(ValueError, "Unreviewed metadata decoder"):
                portable.decoder_inventory(HEAD, portable.BROTLI_PACKAGES, {"originalNoticeFiles": {}})

    def test_first_party_names_come_from_git_manifests(self):
        local, locked = portable.source_manifests(HEAD)
        self.assertEqual(local["ifw-yaml-assessment v0.0.0"], "tools/rust-qa/yaml/Cargo.toml")
        self.assertEqual(local["immich-folder-watch-desktop v0.0.0"], "rust/desktop/Cargo.toml")
        self.assertNotIn("ifw-combined-assessment v0.0.0", local)
        self.assertNotIn("hyper-util v0.1.21", local)
        self.assertEqual(locked["hyper-util v0.1.21"], (None, None))

    def test_unreviewed_archive_fails_before_loading_any_cache(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "notices.zip"
            path.write_bytes(b"other notice material")
            with self.assertRaisesRegex(ValueError, "reviewed original notices"):
                portable.assemble("linux-x64", HEAD, set(), path)


@unittest.skipUnless(CURRENT.is_file(), "Requires a regenerated combined profile")
class RegeneratedSourceNotices(unittest.TestCase):
    def test_native_architecture_and_reconstructed_sources_on_all_targets(self):
        names = {"immich-folder-watch-desktop v0.0.0", "ring v0.17.14", "hyper-util v0.1.21",
                 "egui v0.37.0", "libsqlite3-sys v0.40.0", *portable.BROTLI_PACKAGES}
        for platform in portable.TARGETS:
            with self.subTest(platform=platform):
                selected = names | import_archive(platform)
                members, records, fonts = portable.assemble(platform, HEAD, selected, CURRENT)
                self.assertEqual(records.keys(), selected)
                self.assertEqual(len(fonts), 5)
                self.assertTrue(all(f["notice"] in members for f in fonts.values()))
                native = records["ring v0.17.14"]["ringTargetSelection"]["archSourceCandidates"]
                self.assertEqual(len(native), 22 if platform.endswith("arm64") else 28)

    def test_libloading_describes_the_reduced_compiler_source_on_all_targets(self):
        for platform in portable.TARGETS:
            with self.subTest(platform=platform):
                key = "libloading v0.8.9"
                files, rows, _ = portable.assemble(platform, HEAD, {key} | import_archive(platform), CURRENT)
                info = rows[key]
                self.assertEqual(info["licenseConcluded"], "ISC")
                self.assertEqual(info["compilerTree"]["files"], 23)
                self.assertEqual(portable.sbom.sha(files["crates/libloading-0.8.9/LICENSE"]),
                                 "b29f8b01452350c20dd1af16ef83b598fea3053578ccc1c7a0ef40e57be2620f")
                self.assertNotIn("retainedNativeInputs", info)
                changes = info["verifiedReconstruction"]
                self.assertEqual(set(changes["removedTestFiles"]), {"tests/nagisa32.dll", "tests/nagisa64.dll"})
                self.assertEqual(changes["archiveSha256"], "4f06b19588878c9163d2d59674bedcb14b5f82728c4999f364032849ae425661")
                self.assertIn(portable.sbom.canonical(changes), info["sourceInfo"])

    def test_kit_projections_and_original_lock_identities_on_each_target(self):
        pin = "tools/rust-qa/kit-sources.json"
        review = json.loads(portable.sbom.blob(HEAD, pin))
        for platform in portable.TARGETS:
            names = {"libc v0.2.191", "libm v0.2.16", "memchr v2.8.3", "zerocopy v0.8.63",
                     "egui-wgpu v0.37.0", "read-fonts v0.41.0", "pxfm v0.1.30", "vello_common v0.2.0"}
            if platform.startswith("linux"):
                names.update({"quick-xml v0.41.0", "x11rb v0.13.2", "xkeysym v0.2.1"})
            files, records, _ = portable.assemble(platform, HEAD, names | import_archive(platform), CURRENT)
            self.assertEqual(files["repository/" + pin], portable.sbom.blob(HEAD, pin))
            self.assertIn("repository/rust/audit/notices/reduced-sources.md", files)
            for filename in ("x11rb-credits.txt", "xkeysym-credits.txt", "samples-8.md",
                             "pxfm-credits.txt", "vello-credits.txt"):
                path = "rust/audit/notices/" + filename
                if filename.startswith("x") and platform.startswith("windows"):
                    self.assertNotIn("repository/" + path, files)
                else:
                    self.assertEqual(files["repository/" + path], portable.sbom.blob(HEAD, path))
            self.assertNotIn("source-notices/e64ed232132ff9d7ceaa43d9d24c6367b567108875ebd4948c7c5e66da1ab931.txt",
                             files)
            for key in names:
                record = records[key]
                crate = key.replace(" v", "-")
                self.assertEqual(record["archiveSha256"], review["upstream"][crate])
                self.assertEqual(record["sourceProjection"]["archiveSha256"], review["archives"][crate])
                self.assertEqual(record["sourceProjection"], record["verifiedReconstruction"])
                self.assertEqual(record["compilerTree"]["transformations"], review["changes"][crate])
                self.assertEqual(record["licenseConcluded"], "NOASSERTION")
                self.assertFalse({"src/unix/nto/mod.rs", "src/unix/linux_like/mod.rs", "src/escape.rs"}
                                 & record.get("sourceAttributions", {}).keys())

    def test_linux_backport_carries_both_grants_and_the_exact_reconstructor(self):
        key = "atspi-common v0.13.0"
        for arch in ("x64", "arm64"):
            files, records, _ = portable.assemble("linux-" + arch, HEAD, {key}, CURRENT)
            info = records[key]
            self.assertEqual(info["licenseConcluded"], "MIT")
            self.assertEqual(len(info["compilerTree"]["transformations"]), 5)
            review = info["verifiedReconstruction"]
            self.assertEqual(review["upstreamFix"], "c1c855f27e52c71b0649b63469c6b4be6b28f804")
            for name, digest in review["notices"].items():
                self.assertEqual(hashlib.sha256(files["crates/atspi-common-0.13.0/" + name]).hexdigest(), digest)
            for name in ("atspi_source.py", "atspi-review.json"):
                path = "tools/rust-qa/gui/flatpak-accessibility/" + name
                self.assertEqual(files["repository/" + path], portable.sbom.blob(HEAD, path))
            with self.assertRaisesRegex(ValueError, "not reviewed for this platform"):
                portable.assemble("windows-" + arch, HEAD, {key} | import_archive("windows-" + arch), CURRENT)
            for retired in ("zbus-lockstep v0.5.2", "zbus-lockstep-macros v0.5.2", "zbus_xml v5.2.1"):
                with self.assertRaisesRegex(ValueError, "Unreviewed portable"):
                    portable.assemble("linux-" + arch, HEAD, {retired}, CURRENT)

    def test_linux_reuse_and_windows_platform_exclusion(self):
        key = "wayland-protocols-misc v0.3.12"
        members, packages, _ = portable.assemble("linux-arm64", HEAD, {key}, CURRENT)
        grant, = (g for g in packages[key]["protocolGrants"].values() if g["license"] == "LGPL-2.1-or-later")
        self.assertIn(b"GNU LESSER GENERAL PUBLIC LICENSE", members[grant["text"]])
        with self.assertRaisesRegex(ValueError, "not reviewed for this platform"):
            portable.assemble("windows-arm64", HEAD, {key} | import_archive("windows-arm64"), CURRENT)

    def test_regenerated_inventory_and_target_graph_have_independent_pins(self):
        with tempfile.TemporaryDirectory() as work:
            inv = Path(work) / CURRENT.name
            inv.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Unreviewed source"):
                portable.assemble("linux-x64", HEAD, set(), inv)
            inv.write_bytes(CURRENT.read_bytes())
            target = portable.TARGETS["linux-x64"]
            graph = inv.parent / (target + ".json")
            graph.write_bytes((CURRENT.parent / (portable.TARGETS["linux-arm64"] + ".json")).read_bytes())
            with self.assertRaisesRegex(ValueError, "Unreviewed target graph"):
                portable.assemble("linux-x64", HEAD, set(), inv)


@unittest.skipUnless(portable.INVENTORY.is_file() and (BASELINES / "linux-x64.zip").is_file()
                     and (BASELINES / "windows-x64.zip").is_file(), "Requires the reviewed offline source cache")
class ReviewedSourceNotices(unittest.TestCase):
    def test_brotli_original_and_supplemental_grants_on_both_portable_targets(self):
        for target in portable.BASELINES:
            revision = PREVIOUS_WINDOWS_REVISION if target.startswith("windows-") else HEAD
            files, records, _ = portable.assemble(target, revision, portable.BROTLI_PACKAGES, BASELINES / (target + ".zip"))
            self.assertEqual(records.keys(), portable.BROTLI_PACKAGES)
            brotli = records["brotli-decompressor v6.4.2"]
            self.assertEqual(brotli["licenseDeclared"], "BSD-3-Clause OR MIT")
            self.assertEqual(brotli["licenseConcluded"], "BSD-3-Clause AND MIT")
            self.assertIn(b"Copyright 2013 Google Inc.", b"".join(files[path] for path in brotli["notices"]))
            self.assertTrue(any(path.endswith("/google-brotli-LICENSE") for path in brotli["notices"]))
            self.assertEqual(brotli["standardDictionary"]["bytes"], 122784)
            alloc = records["alloc-stdlib v0.3.0"]
            self.assertEqual(alloc["licenseConcluded"], "BSD-3-Clause")
            self.assertEqual(len(alloc["notices"]), 1)
            self.assertIn(b"Copyright (c) 2016 Dropbox", files[alloc["notices"][0]])
    def test_historical_package_uses_its_own_connector_and_leaves_the_active_tree_intact(self):
        helper = portable.source_notices.hyper_util_source
        if helper.PATCH_SHA != portable.HYPER_DNS_PATCH_SHA or subprocess.run(
                ["git", "cat-file", "-e", PREVIOUS_CONNECTOR_REVISION], cwd=ROOT, capture_output=True).returncode:
            self.skipTest("Requires both connector revisions")
        key = "hyper-util v0.1.21"
        active = portable.source_notices.HYPER_ROOT / portable.HYPER_DNS
        self.assertEqual(helper.sha(active), portable.HYPER_DNS_CHANGE["patchedSha256"])
        for target in portable.BASELINES:
            files, records, _ = portable.assemble(target, PREVIOUS_CONNECTOR_REVISION, {key}, BASELINES / (target + ".zip"))
            receipt = records[key]["verifiedReconstruction"]
            self.assertNotIn(portable.HYPER_DNS, receipt["changes"])
            self.assertEqual(receipt["treeSha256"], "acd12c39160b6bfe7d7872fcbb6b7974ae880b23e01936576934c23127f4d4a4")
            self.assertEqual(receipt["patchSha256"], hashlib.sha256(files["repository/" + portable.HYPER_PATCH]).hexdigest())
        self.assertEqual(helper.sha(active), portable.HYPER_DNS_CHANGE["patchedSha256"])

    def test_hyper_review_keeps_the_old_row_and_rejects_unknown_changes(self):
        row = next(r for r in json.loads(portable.INVENTORY.read_bytes())["packages"] if r["name"] == "hyper-util")
        previous = row["reconstructedSource"]
        with patch.object(portable.sbom, "sha", return_value=previous["patchSha256"]):
            self.assertIs(portable.hyper_source_row(row, HEAD), row)
        with patch.object(portable.sbom, "blob", return_value=b"unreviewed changes"):
            with self.assertRaisesRegex(ValueError, "Unreviewed hyper-util patch"):
                portable.hyper_source_row(row, HEAD)
        with patch.object(portable.sbom, "sha", return_value=portable.HYPER_DNS_PATCH_SHA):
            for changed in ({"notices": {}}, {"changes": {}}, {"archiveSha256": "0" * 64}):
                receipt = {**previous, "patchSha256": portable.HYPER_DNS_PATCH_SHA,
                           "treeSha256": portable.HYPER_DNS_TREE_SHA,
                           "changes": {**previous["changes"], portable.HYPER_DNS: portable.HYPER_DNS_CHANGE},
                           **changed}
                with self.subTest(changed=changed), patch.object(portable.source_notices.hyper_util_source,
                        "verify", return_value=receipt), self.assertRaisesRegex(ValueError, "reviewed DNS update"):
                    portable.hyper_source_row(row, HEAD)

    def test_linux_digest_texts_and_accesskit_changes(self):
        keys = {"md-5 v0.11.0", "accesskit_unix v0.24.1"}
        members, packages, fonts = portable.assemble("linux-x64", HEAD, keys, BASELINES / "linux-x64.zip")
        self.assertEqual(packages.keys(), keys)
        self.assertEqual(fonts, {})
        digest = packages["md-5 v0.11.0"]
        self.assertEqual(digest["licenseDeclared"], "MIT OR Apache-2.0")
        for filename, expected in {
                "LICENSE-APACHE": "a9040321c3712d8fd0b09cf52b17445de04a23a10165049ae187cd39e5c86be5",
                "LICENSE-MIT": "831e0f43ad0bf014c1c4fec5767aae470434c1d66d6e671be2d823e729063e25",
        }.items():
            data = members["crates/md-5-0.11.0/" + filename]
            self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
        self.assertIn("src/compress/soft.rs", digest["compressionSource"]["files"])
        correction = packages["accesskit_unix v0.24.1"]["verifiedReconstruction"]
        self.assertEqual(set(correction["files"]), {"src/atspi/bus.rs", "src/context.rs"})
        self.assertIn("repository/rust/audit/notices/accesskit-Chromium-BSD", members)
        self.assertNotIn("repository/LICENSE", members)

    def test_independent_protocol_retains_its_referenced_full_license(self):
        key = "wayland-protocols-misc v0.3.12"
        members, packages, _ = portable.assemble("linux-x64", HEAD, {key}, BASELINES / "linux-x64.zip")
        self.assertEqual(set(packages), {key})
        grant, = (g for g in packages[key]["protocolGrants"].values() if g["license"] == "LGPL-2.1-or-later")
        self.assertIn(b"GNU LESSER GENERAL PUBLIC LICENSE", members[grant["text"]])

    def test_windows_patched_http_text_font_and_native_inputs(self):
        keys = {"hyper-util v0.1.21", "egui v0.37.0", "epaint v0.37.0", "unicode-bidi v0.3.18",
                "immich-folder-watch-desktop v0.0.0", "granit-parser v2.2.0",
                "ring v0.17.14", "libsqlite3-sys v0.40.0"}
        members, packages, fonts = portable.assemble("windows-x64", PREVIOUS_WINDOWS_REVISION, keys,
                                                  BASELINES / "windows-x64.zip")
        self.assertEqual(packages.keys(), keys)
        self.assertNotIn("md-5 v0.11.0", packages)
        for key in ["hyper-util v0.1.21", "egui v0.37.0", "epaint v0.37.0", "unicode-bidi v0.3.18"]:
            self.assertTrue(packages[key]["verifiedReconstruction"])
        reconstruction = packages["hyper-util v0.1.21"]["verifiedReconstruction"]
        patch_sha = hashlib.sha256(members["repository/" + portable.HYPER_PATCH]).hexdigest()
        self.assertEqual(reconstruction["patchSha256"], patch_sha)
        self.assertEqual(reconstruction["treeSha256"], {
            "761b075d5fbf1d5c98c478bcc6f443898a1171973d4dcc557380ce45d84f9cd0":
                "acd12c39160b6bfe7d7872fcbb6b7974ae880b23e01936576934c23127f4d4a4",
            portable.HYPER_DNS_PATCH_SHA: portable.HYPER_DNS_TREE_SHA,
        }[patch_sha])
        self.assertEqual(reconstruction["changes"].get(portable.HYPER_DNS),
                         portable.HYPER_DNS_CHANGE if patch_sha == portable.HYPER_DNS_PATCH_SHA else None)
        self.assertEqual(hashlib.sha256(members["crates/hyper-util-0.1.21/LICENSE"]).hexdigest(),
                         "9e0a97848ea543aef745c98e84fde696a9a3e0735538f6daefdd3cb1942effc1")
        self.assertEqual(len(fonts), 5)
        self.assertTrue(all(f["notice"] in members for f in fonts.values()))
        self.assertIn(packages["libsqlite3-sys v0.40.0"]["sqlitePublicDomainHeader"], members)
        self.assertIn("crates/ring-0.17.14/build.rs", members)
        self.assertTrue(packages["ring v0.17.14"]["ringTargetSelection"]["archSourceCandidates"])
        self.assertTrue(packages["granit-parser v2.2.0"]["extractedLicenses"])
        self.assertTrue(all(set(r["notices"]) <= members.keys() for r in packages.values()))

    def test_wrong_platform_or_unrecognized_project_name(self):
        baseline = BASELINES / "windows-x64.zip"
        for key, message in [("md-5 v0.11.0", "not reviewed for this platform"),
                             ("ifw-combined-assessment v0.0.0", "Unreviewed portable Cargo packages")]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, message):
                portable.assemble("windows-x64", PREVIOUS_WINDOWS_REVISION, {key}, baseline)


class SourceCredits(unittest.TestCase):
    def setUp(self):
        self.data = (portable_sbom.ROOT / portable_sbom.CREDIT_FILE).read_bytes()
        self.crates = {}
        for path in ('rust/Cargo.lock', 'rust/desktop/Cargo.lock'):
            for row in tomllib.loads((portable_sbom.ROOT / path).read_text())['package']:
                if 'checksum' in row:
                    key = row['name'] + ' v' + row['version']
                    self.crates[key] = dict(archiveSha256=row['checksum'])
        self.windows = {k: v for k, v in self.crates.items() if k not in portable_sbom.LINUX_CREDITS}

    def render(self, platform, members, crates):
        def read(revision, filename):
            self.assertEqual(revision, 'selected')
            self.assertIn(filename, (portable_sbom.CREDIT_FILE, portable_sbom.FORMAT_SOURCE, portable_sbom.RUNTIME_FILE, portable_sbom.DIVISION_FILE, *portable_sbom.SUPPLEMENTS, *portable_sbom.FOLLOWUP_CREDITS, *portable_sbom.RESOLUTION_CREDITS, *portable_sbom.REVIEW_17_CREDITS))
            return (portable_sbom.ROOT / filename).read_bytes()
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', side_effect=read):
            return portable_sbom.additional_notices(platform, 'selected', members, crates)

    def test_locked_sources(self):
        sections = portable_sbom.credit_index(self.data, self.crates)
        self.assertEqual(len(sections), 40)
        self.assertEqual(sections['hyper-rustls v0.27.10'], 'hyper-tls stream wrapper')
        self.assertIn(b'Copyright (c) 2017 Sean McArthur', self.data)
        self.assertTrue(portable_sbom.LINUX_CREDITS <= sections.keys())

    def test_changed_text_or_archive(self):
        with self.assertRaisesRegex(ValueError, 'Changed source credits'):
            portable_sbom.credit_index(self.data + b' ', self.crates)
        self.crates['hyper-rustls v0.27.10']['archiveSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'Different credited Cargo source'):
            portable_sbom.credit_index(self.data, self.crates)

    def test_windows_guide_and_selection(self):
        members = {}
        sections, guide = self.render('windows-x64', members, self.windows)
        self.assertEqual(members[portable_sbom.CREDIT_PATH], self.data)
        for path in portable_sbom.SUPPLEMENTS | portable_sbom.FOLLOWUP_CREDITS | portable_sbom.RESOLUTION_CREDITS | portable_sbom.REVIEW_17_CREDITS:
            self.assertIn('repository/' + path, guide)
            self.assertEqual(members['repository/' + path], (ROOT / path).read_bytes())
        self.assertEqual(len(sections), 31)
        self.assertIn(portable_sbom.CREDIT_PATH, guide)
        self.assertNotIn(portable_sbom.LGPL, guide)
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            self.render('windows-x64', members, self.windows)
        self.windows.pop('itoa v1.0.19')
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.render('windows-arm64', {}, self.windows)

    def test_runtime_credits_and_ietf_source_reference(self):
        for arch in ('x64', 'arm64'):
            members = {}
            _, guide = self.render('windows-' + arch, members, self.windows)
            key = 'repository/' + portable_sbom.RUNTIME_FILE
            self.assertEqual(guide.count(key), 1)
            for line in ('Copyright 2015 Andrew Gallant, bluss and Nicolas Koch',
                         'Copyright (c) 2019 The Crossbeam Project Developers',
                         'Copyright 2016 The rust-dwarf Developers',
                         'Copyright (c) 2009-2016 by the contributors listed in CREDITS.TXT',
                         'Copyright (c) 2016-2018 The gimli Developers',
                         'Copyright (c) 2015 The Gimli Developers',
                         'Copyright © 1991-2024 Unicode, Inc.'):
                self.assertIn(line.encode(), members[key])
            native = members['repository/rust/audit/notices/native-supplement.md']
            self.assertIn(b'https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf', native)
            self.assertNotIn(b'Licenses For Use Outside the IETF Standards Process', native)
            self.assertIn(b'Copyright (c) 2014 IETF Trust and the persons identified as authors of the code.', native)
            with patch.object(portable_sbom, 'RUNTIME_SHA', '0' * 64):
                with self.assertRaisesRegex(ValueError, 'rust-runtime-credits'):
                    self.render('windows-' + arch, {}, self.windows)

    def test_division_grants_are_indexed_only_for_windows_x64(self):
        path = 'repository/' + portable_sbom.DIVISION_FILE
        members = {}
        _, guide = self.render('windows-x64', members, self.windows)
        self.assertEqual(guide.splitlines().count(path), 1)
        self.assertEqual(members[path], (ROOT / portable_sbom.DIVISION_FILE).read_bytes())
        self.assertIn(b'Copyright (c) 2013, Jacob Wells', members[path])
        self.assertEqual(members[path].count(b'Redistributions in binary form'), 2)
        with self.assertRaisesRegex(ValueError, 'windows-division-notice'):
            self.render('windows-x64', {path: members[path]}, self.windows)
        with patch.object(portable_sbom, 'DIVISION_SHA', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'windows-division-notice'):
                self.render('windows-x64', {}, self.windows)
            arm = {}
            _, guide = self.render('windows-arm64', arm, self.windows)
            self.assertNotIn(path, arm)
            self.assertNotIn(path, guide)

    def test_runtime_credits_before_division_keep_their_original_index(self):
        def read(revision, path):
            self.assertNotEqual(path, portable_sbom.DIVISION_FILE)
            data = (ROOT / path).read_bytes()
            if path == portable_sbom.FORMAT_SOURCE:
                return data.replace(portable_sbom.DIVISION_FILE.encode(), b'')
            return data
        members = {}
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), patch.object(
                portable_sbom.sbom, 'blob', side_effect=read):
            _, guide = portable_sbom.additional_notices('windows-x64', 'old', members, self.windows)
        self.assertIn('repository/' + portable_sbom.RUNTIME_FILE, members)
        self.assertNotIn(portable_sbom.DIVISION_FILE, guide)

    def test_historical_native_notice_cannot_be_substituted(self):
        def read(revision, path):
            data = (ROOT / path).read_bytes()
            if path == portable_sbom.FORMAT_SOURCE:
                return data.replace(portable_sbom.RUNTIME_FILE.encode(), b'')
            self.assertNotEqual(path, portable_sbom.RUNTIME_FILE)
            return data
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), patch.object(
                portable_sbom.sbom, 'blob', side_effect=read):
            with self.assertRaisesRegex(ValueError, 'native-supplement'):
                portable_sbom.additional_notices('windows-x64', 'old', {}, self.windows)

    def test_linux_requires_actual_blur_and_license(self):
        grant = dict(license=portable_sbom.LGPL, text=portable_sbom.LGPL_PATH)
        grants = {f'{i}.xml': grant for i in range(17)}
        self.crates['wayland-protocols-plasma v0.3.12']['protocolGrants'] = grants
        members = {portable_sbom.BLUR: b'xml', portable_sbom.LGPL_PATH: b'license'}
        with patch.multiple(portable_sbom, BLUR_SHA=portable_sbom.sbom.sha(b'xml'),
                            LGPL_SHA=portable_sbom.sbom.sha(b'license')):
            grants['other.xml'] = grant
            with self.assertRaisesRegex(ValueError, 'Wayland'):
                self.render('linux-x64', members, self.crates)
            grants[portable_sbom.BLUR] = grants.pop('other.xml')
            for path in members:
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Wayland'):
                    self.render('linux-x64', {**members, path: b'changed'}, self.crates)
            sections, guide = self.render('linux-arm64', members, self.crates)
        self.assertEqual(len(sections), 40)
        self.assertNotIn('repository/' + portable_sbom.RUNTIME_FILE, members)
        self.assertNotIn('repository/' + portable_sbom.DIVISION_FILE, members)
        self.assertIn('KWin blur', guide)
        self.assertIn(portable_sbom.LGPL_PATH, guide)

    def test_different_supplement_fails_closed(self):
        path = 'rust/audit/notices/ports-supplement.md'
        with patch.dict(portable_sbom.SUPPLEMENTS, {path: '0' * 64}):
            with self.assertRaisesRegex(ValueError, 'notice supplement'):
                self.render('windows-x64', {}, self.windows)

    def test_no_new_resolution_texts_in_previous_followup(self):
        old = (ROOT / portable_sbom.FORMAT_SOURCE).read_bytes().replace(b'libc-resolution.md', b'')
        def read(revision, path):
            if path == portable_sbom.FORMAT_SOURCE:
                return old
            self.assertNotIn(path, portable_sbom.RESOLUTION_CREDITS)
            return (ROOT / path).read_bytes()

        members = {}
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', side_effect=read):
            portable_sbom.additional_notices('windows-x64', 'old', members, self.windows)
        previous = portable_sbom.SUPPLEMENTS | portable_sbom.FOLLOWUP_CREDITS
        self.assertEqual(set(members), {portable_sbom.CREDIT_PATH, *('repository/' + p for p in previous)})

    def test_new_credits_are_pinned_and_not_retroactive(self):
        for path in portable_sbom.REVIEW_17_CREDITS:
            with patch.dict(portable_sbom.REVIEW_17_CREDITS, {path: '0' * 64}):
                with self.assertRaisesRegex(ValueError, 'notice supplement'):
                    self.render('windows-x64', {}, self.windows)
        def read(revision, path):
            self.assertNotIn(path, portable_sbom.REVIEW_17_CREDITS)
            data = (ROOT / path).read_bytes()
            return data.replace(b'data-17.md', b'') if path == portable_sbom.FORMAT_SOURCE else data

        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), patch.object(
                portable_sbom.sbom, 'blob', side_effect=read):
            portable_sbom.additional_notices('windows-x64', 'old', {}, self.windows)

    def test_resolution_digests_are_enforced(self):
        for path in portable_sbom.RESOLUTION_CREDITS:
            with self.subTest(path=path), patch.dict(portable_sbom.RESOLUTION_CREDITS, {path: '0' * 64}):
                with self.assertRaisesRegex(ValueError, 'notice supplement'):
                    self.render('windows-arm64', {}, self.windows)

    def test_previous_supplements_are_frozen_at_the_generator_revision(self):
        generator = (ROOT / portable_sbom.FORMAT_SOURCE).read_bytes().replace(b'native-followup.md', b'')
        def read(revision, path):
            if path == portable_sbom.FORMAT_SOURCE:
                return generator
            self.assertNotIn(path, portable_sbom.FOLLOWUP_CREDITS)
            return (ROOT / path).read_bytes()

        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', side_effect=read):
            members = {}
            portable_sbom.additional_notices('windows-x64', 'old', members, self.windows)
        self.assertEqual(set(members), {portable_sbom.CREDIT_PATH, *('repository/' + p for p in portable_sbom.SUPPLEMENTS)})

    def test_first_credit_format_has_no_later_supplements(self):
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', side_effect=[portable_sbom.CREDIT_FILE.encode(), self.data]):
            members = {}
            portable_sbom.additional_notices('windows-x64', 'old', members, self.windows)
            self.assertEqual(members, {portable_sbom.CREDIT_PATH: self.data})

    def test_historical_package_uses_no_current_credits(self):
        with patch.object(portable_sbom, 'uses_package_inventory', return_value=True), \
                patch.object(portable_sbom.sbom, 'blob', return_value=b'older format') as blob:
            self.assertEqual(portable_sbom.additional_notices('linux-x64', 'old', {}, {}), ({}, ''))
            blob.assert_called_once_with('old', portable_sbom.FORMAT_SOURCE)


if __name__ == "__main__":
    unittest.main()
