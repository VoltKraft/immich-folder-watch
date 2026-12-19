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
