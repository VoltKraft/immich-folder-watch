"""Verify the README as a portable user sees it, outside the checkout."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import package


class PackageGuide(unittest.TestCase):
    def setUp(self):
        stage = Path(self.enterContext(tempfile.TemporaryDirectory()))
        revision = "a" * 40

        def working_copy(command, cwd):
            self.assertEqual(command[:2], ["git", "show"])
            source, path = command[2].split(":", 1)
            self.assertEqual(source, revision)
            return (cwd / path).read_bytes()

        with patch.object(package.subprocess, "check_output", working_copy):
            package.write_project_files(stage, revision, None)
        self.guide = (stage / "README.md").read_text(encoding="utf-8")
        self.links = re.findall(r"\]\(([^)]+)\)", self.guide)

    def test_links_work_without_the_repository_tree(self):
        for link in self.links:
            with self.subTest(link=link):
                self.assertTrue(link.startswith(("#", "https://")), link)

    def test_candidate_evidence_can_be_added_after_the_build(self):
        branch = "https://github.com/VoltKraft/immich-folder-watch/blob/rewrite/rust/docs/rust/"
        for name in ("candidate-artifacts.md", "candidate-checks.md"):
            self.assertIn(branch + name, self.links)
        self.assertNotIn("candidate-artifacts.md#installer-files", self.guide)
        for name in ("REVISION.txt", "SHA256SUMS", "prototype.msi", "companion.zip", "build.json"):
            self.assertIn(f"`{name}`", self.guide)

    def test_native_inputs_are_not_the_standalone_ubuntu_kit(self):
        for label in ("x86_64", "aarch64-experimental"):
            self.assertIn(f"`rust-linux-inputs-{label}-<sha>`", self.guide)
        self.assertIn("`windows-project-sources-<sha>`", self.guide)
        self.assertIn("`windows-x64-sources-<sha>`", self.guide)
        self.assertIn("`candidate/project.pack`", self.guide)
        self.assertIn("`candidate/originals.tar`", self.guide)
        self.assertIn("`kit.json`", self.guide)
        self.assertNotIn("The Linux source kit includes", self.guide)

    def test_local_windows_inputs_match_the_linux_writer(self):
        self.assertIn("LLVM-MinGW", self.guide)
        self.assertIn("Rust MSI and CAB", self.guide)
        self.assertNotIn("modified WiX sources", self.guide)

    def test_build_instructions_are_pinned_independently_of_live_verification_lists(self):
        root = "https://github.com/VoltKraft/immich-folder-watch/blob/" + "a" * 40 + "/tools/rust-qa/prototype/"
        for target in ("flatpak/README.md", "msi/README.md", "offline/native-relink.md", "offline/candidate-project.md",
                       "msi/linux/README.md#build-from-cached-inputs",
                       "offline/README.md#relink-the-desktop-with-changed-library-sources"):
            with self.subTest(target=target):
                self.assertIn(root + target, self.links)
