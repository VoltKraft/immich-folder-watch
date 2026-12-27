"""Policy and package-integrity checks for the private Linux x64 replay."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

if __package__:
    from .linux_replay_pins import ARCHIVE, BUNDLE, CANDIDATE, CONTROL, RECEIPT, checksum_block
else:
    from linux_replay_pins import ARCHIVE, BUNDLE, CANDIDATE, CONTROL, RECEIPT, checksum_block


WORKFLOWS = Path(__file__).resolve().parents[2] / ".github/workflows"
NAME = "rust-linux-candidate-replay.yaml"
SOURCE = (WORKFLOWS / NAME).read_text()
TRIGGER, JOBS = SOURCE.split("\njobs:\n")
BUILD, GNOME = JOBS.split("\n  gnome:\n")


def script(prefix):
    step = SOURCE.split("      - name: " + prefix, 1)[1].split("\n      - ", 1)[0]
    return textwrap.dedent(step.split("        run: |\n", 1)[1])


class CandidateReplayTests(unittest.TestCase):
    def test_private_branch_and_same_run_only(self):
        self.assertEqual(re.findall(r"^  (\w+):$", TRIGGER, re.M), ["push", "workflow_dispatch"])
        self.assertIn("branches: [rewrite/rust]", TRIGGER)
        self.assertEqual(re.findall(r"^      - '([^']+)'$", TRIGGER, re.M), [".github/workflows/" + NAME])
        self.assertEqual(SOURCE.count("if: github.ref == 'refs/heads/rewrite/rust'"), 2)
        self.assertIn("\npermissions:\n  contents: read\n", TRIGGER)
        self.assertNotRegex(SOURCE, r"(?m)^\s*(?:[\w-]+: write|(?:github-token|run-id|repository|environment):)")
        self.assertNotRegex(SOURCE, r"secrets[.:]|gh\s+(?:release|workflow)|dispatches|deploy-pages|flatpak\s+build-update-repo")
        self.assertNotIn(SOURCE.splitlines()[0][6:], (WORKFLOWS / "release.yaml").read_text().split("permissions:")[0])
        standard = (WORKFLOWS / "rust-candidate-linux.yaml").read_text()
        actions = r"^\s*- uses: (\S+)"
        self.assertEqual(set(re.findall(actions, SOURCE, re.M)), set(re.findall(actions, standard, re.M)))
        self.assertEqual(SOURCE.count("uses: actions/checkout@"), 2)
        self.assertEqual(SOURCE.count("persist-credentials: false"), 2)
        self.assertNotIn("actions/download-artifact", BUILD)
        self.assertIn("needs: build", GNOME)
        self.assertEqual(GNOME.count("actions/download-artifact@"), 2)
        for kind in ("candidate", "control"):
            self.assertIn("name: rust-linux-replay-packages-" + kind + "-${{ github.sha }}", GNOME)

    def test_two_clean_builds_enclose_graph_compilation_and_packaging(self):
        self.assertNotEqual(CONTROL, CANDIDATE)
        self.assertEqual(re.findall(r"^ +CONTROL: (.+)$", TRIGGER, re.M), [CONTROL])
        self.assertEqual(re.findall(r"^ +CANDIDATE: (.+)$", TRIGGER, re.M), [CANDIDATE])
        self.assertEqual(BUILD.count("env.CONTROL || env.CANDIDATE"), 2)
        self.assertIn('grep -Fx "$CANDIDATE" REVISION.txt', GNOME)
        self.assertIn("kind: [control, candidate]", BUILD)
        self.assertIn("ref: ${{ matrix.kind == 'control' && env.CONTROL || env.CANDIDATE }}", BUILD)
        self.assertIn('test "$(git rev-parse HEAD)" = "$REVISION"', BUILD)
        self.assertIn('test ! -e artifacts/rust/prototype-release-target', BUILD)
        pre, isolated = BUILD.split("bwrap --unshare-all --clearenv")
        self.assertIn("hosted-linux-namespace.sh prepare", pre)
        self.assertIn("native-notice-input.py cache --fetch-missing", pre)
        namespace, commands = isolated.split("<<'OFFLINE'\n")
        commands, post = commands.split("\n          OFFLINE\n")
        for mount in ('--ro-bind "$PWD" "$PWD"', '--bind "$PWD/artifacts/rust" "$PWD/artifacts/rust"',
                      '--tmpfs /tmp', '--setenv HOME /tmp/home', '--setenv CARGO_NET_OFFLINE true'):
            self.assertIn(mount, namespace)
        self.assertNotRegex(namespace + commands, r"--share-net|--target-dir|--fetch|curl|wget")
        for required in ("socket.if_nameindex()", "combined-profile/run.py", 'build_linux.py" "$revision"',
                         '--arch x86_64 --consumer', '--replay-stage "ifw-prototype-build-${revision:0:8}"',
                         'flatpak/build.py" --revision "$revision"'):
            self.assertIn(required, commands)
        self.assertIn("if: always()\n        run: bash tools/rust-qa/hosted-linux-namespace.sh cleanup", post)
        self.assertEqual(post.count("sha256sum --strict --check"), 2)
        self.assertLess(post.index("sha256sum --strict --check"), post.index("actions/upload-artifact"))
        self.assertIn("name: rust-linux-replay-checksums-${{ matrix.kind }}-${{ github.sha }}", post)
        for kind, revision in (("control", CONTROL), ("candidate", CANDIDATE)):
            with self.subTest(kind=kind):
                step = "Require byte identity with the original x64 " + kind
                self.assertIn(f"- name: {step}\n        if: matrix.kind == '{kind}'\n", post)
                self.assertEqual(script(step).strip(), 'cd "$OUT"\n' + checksum_block(revision))

    def test_gnome_runs_independently_and_keeps_no_session_data(self):
        self.assertIn("fail-fast: false", GNOME)
        self.assertIn("mode: [update, repair-portal, three-modes]", GNOME)
        self.assertIn("--check-trash-rollback --check-rollback --mode update --output results control/" + BUNDLE + " candidate/" + BUNDLE, GNOME)
        self.assertIn("--mode repair-portal --output results candidate/" + BUNDLE, GNOME)
        self.assertNotIn("--patched-documents", GNOME)
        self.assertIn("--real-server --three-modes", GNOME)
        self.assertIn("sha256sum --check SHA256SUMS", GNOME)
        self.assertIn("--gpg-verify-remote=ifw-runtime", GNOME)
        self.assertNotIn("--no-gpg-verify", GNOME)
        self.assertIn("gnome_diagnostics.py results", GNOME)
        self.assertIn("hosted-linux-namespace.sh cleanup", GNOME)
        self.assertEqual(re.findall(r"^ +path: (.+)$", GNOME, re.M), ["candidate", "control", "results/result.json"])

    @unittest.skipUnless(sys.platform == "linux", "The replay scripts run in Bash on Linux")
    def test_download_gate_rejects_modified_files_and_wrong_revisions(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            env = dict(os.environ, GITHUB_SHA="a" * 40, CANDIDATE=CANDIDATE, CONTROL=CONTROL, MODE="update")
            def run(step, **changes):
                return subprocess.run(["bash", "-eo", "pipefail", "-c", script(step)], cwd=root,
                                      env={**env, **changes}, capture_output=True, timeout=10)
            def stage(kind, revision):
                dest = root / kind
                for path in (ARCHIVE, BUNDLE):
                    (dest / path).parent.mkdir(parents=True, exist_ok=True)
                    (dest / path).write_bytes(path.encode())
                (dest / RECEIPT).write_text(json.dumps({
                    "revision": revision, "portableSha256": hashlib.sha256(ARCHIVE.encode()).hexdigest(),
                    "bundleSha256": hashlib.sha256(BUNDLE.encode()).hexdigest(),
                }))
                self.assertEqual(run("Record the same package", OUT=kind).returncode, 0)
            gate = "Check the package set"
            stage("candidate", env["CANDIDATE"])
            self.assertEqual(run(gate, MODE="three-modes").returncode, 0)
            self.assertNotEqual(run(gate).returncode, 0)
            stage("control", CONTROL)
            self.assertEqual(run(gate).returncode, 0)
            for kind in ("control", "candidate"):
                self.assertNotEqual(run("Require byte identity with the original x64 " + kind, OUT=kind).returncode, 0)
            for kind, revision in (("candidate", env["CANDIDATE"]), ("control", CONTROL)):
                for path in (ARCHIVE, RECEIPT, BUNDLE, "SHA256SUMS"):
                    with self.subTest(kind=kind, path=path):
                        (root / kind / path).write_bytes(b"modified")
                        self.assertNotEqual(run(gate).returncode, 0)
                        stage(kind, revision)
                stage(kind, "b" * 40)
                self.assertNotEqual(run(gate).returncode, 0)
                stage(kind, revision)


if __name__ == "__main__":
    unittest.main()
