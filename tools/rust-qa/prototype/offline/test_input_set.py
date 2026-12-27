"""Check source selection, refusal of damaged originals, and the x64 offline staging layout."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import input_set
import rebuild
import zbus_removal


class OriginalInputs(unittest.TestCase):
    def test_both_kit_commands_support_an_isolated_interpreter(self):
        for command in ('kit.py', 'windows/kit.py'):
            script = Path(__file__).parent / command
            subprocess.run([sys.executable, '-IB', script, '--help'], stdout=subprocess.DEVNULL, check=True)

    def test_current_locks_exclude_validation_dependencies_and_old_vendor(self):
        with patch.object(input_set, 'git_blob', side_effect=lambda _, p: (input_set.ROOT/p).read_bytes()):
            archives, locks = input_set.registry_pins('a'*40)
        self.assertTrue(zbus_removal.reduced(locks))
        self.assertEqual(len(archives), 472)
        self.assertEqual(zbus_removal.vendor_tar(locks, zbus_removal.GUI_RECEIPT, 'old'), zbus_removal.VENDOR_TAR)
        with self.assertRaisesRegex(ValueError, 'vendor receipt'):
            zbus_removal.vendor_tar(locks, 'previous', 'old')
        locks['rust/desktop/Cargo.lock'] = 'previous'
        with self.assertRaisesRegex(ValueError, 'Mixed'):
            zbus_removal.reduced(locks)
        locks['tools/rust-qa/gui/Cargo.lock'] = 'previous'
        self.assertEqual(zbus_removal.vendor_tar(locks, 'previous', 'old'), 'old')

    def test_projection_marker_and_lock_must_match(self):
        archives = {key + '.crate': value for key, value in input_set.kit_sources.PINS.items()}
        with patch.object(input_set.subprocess, 'check_output', return_value=b''):
            self.assertEqual(input_set.projected_archives('old', archives), {})
        with patch.object(input_set.subprocess, 'check_output', return_value=b'marker'):
            with self.assertRaisesRegex(ValueError, 'disagree'):
                input_set.projected_archives('changed', archives)
            with patch.object(input_set, 'git_blob', return_value=input_set.kit_sources.REVIEW.read_bytes()):
                base = input_set.kit_base64
                with self.assertRaisesRegex(ValueError, 'base64 lock'):
                    input_set.projected_archives('new', archives)
                archives[base.FILE] = base.ORIGINAL
                fixtures = input_set.kit_fixtures
                with self.assertRaisesRegex(ValueError, 'fixture crate locks'):
                    input_set.projected_archives('new', archives)
                archives.update(fixtures.ORIGINALS)
                current = input_set.projected_archives('new', archives)
                self.assertEqual(len(current), 14)
                self.assertEqual(current[base.FILE], base.FILTERED)
                self.assertEqual({name: current[name] for name in fixtures.ORIGINALS}, fixtures.REDUCED)
                with patch.object(input_set.subprocess, 'check_output', side_effect=[b'marker', b'base', b'']):
                    self.assertEqual(len(input_set.projected_archives('previous', archives)), 12)
                with patch.object(input_set.subprocess, 'check_output', side_effect=[b'marker', b'', b'']):
                    self.assertEqual(len(input_set.projected_archives('previous', archives)), 11)
                with patch.object(input_set.subprocess, 'check_output', side_effect=[b'marker', b'', b'fixtures']):
                    with self.assertRaisesRegex(ValueError, 'missing base64'):
                        input_set.projected_archives('mixed', archives)
                del archives[next(iter(archives))]
                with self.assertRaisesRegex(ValueError, 'disagree'):
                    input_set.projected_archives('new', archives)

    def test_fixture_caches_select_the_reviewed_form_for_each_generation(self):
        fixtures = input_set.kit_fixtures
        for name in fixtures.ORIGINALS:
            original = hashlib.sha256(b'original').hexdigest()
            reduced = hashlib.sha256(b'reduced').hexdigest()
            with (tempfile.TemporaryDirectory() as work,
                  patch.dict(fixtures.ORIGINALS, {name: original}), patch.dict(fixtures.REDUCED, {name: reduced}),
                  patch.dict(fixtures._review, reduce_archive=lambda key, raw: {b'original': b'reduced'}[raw])):
                root = Path(work)
                caches = [root / 'staged', root / 'upstream']
                for location, data in zip(caches, [b'reduced', b'original']):
                    location.mkdir()
                    (location / name).write_bytes(data)
                for version, locations, projections, data in [
                        ('historical', caches, {}, b'original'),
                        ('staged-again', caches, fixtures.REDUCED, b'reduced'),
                        ('new', caches[1:], fixtures.REDUCED, b'reduced')]:
                    files = {}
                    input_set.registry_file(root / version, name, original, locations, files, projections)
                    target = input_set.REGISTRY / name
                    self.assertEqual((root / version / target).read_bytes(), data)
                    self.assertEqual(files[target.as_posix()]['sha256'], hashlib.sha256(data).hexdigest())
                with self.assertRaisesRegex(ValueError, 'fixture crate input'):
                    input_set.registry_file(root, name, reduced, caches, {}, fixtures.REDUCED)

    def test_stage_only_pinned_review_and_features_in_current_ubuntu_kit(self):
        fingerprint = hashlib.sha256(b'{}').hexdigest()
        review = dict(inventorySha256=fingerprint,
                      targets={input_set.TARGET: dict(normalBuildFeatureSetsSha256=fingerprint)})
        with tempfile.TemporaryDirectory() as work, patch.object(input_set, 'git_blob', return_value=json.dumps(review)):
            root = Path(work)
            source = root/'inventory.json'
            source.write_bytes(b'{}')
            target = root/(input_set.TARGET + '.json')
            target.write_bytes(b'{"features":{},"unreviewed":"other"}')
            files = {}
            input_set.stage_review('a'*40, root, files, source)
            self.assertEqual(len(files), 2)
            self.assertEqual(json.loads((root/input_set.CURRENT.parent/target.name).read_bytes()), {'features': {}})
            manifest = dict(inputs=dict(notices={}, noticeInventory=input_set.CURRENT.as_posix()))
            self.assertEqual(rebuild.notice_args(root, manifest), ['--notices', root/input_set.CURRENT])
            manifest['inputs']['notices'] = {'linux-x64': 'old.zip'}
            self.assertEqual(rebuild.notice_args(root, manifest), [])
            target.write_bytes(b'{"features":{"unexpected":[]}}')
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                input_set.stage_review('a'*40, root, files, source)

    def test_conflicting_checksums_in_two_locks(self):
        def lock(_revision, name):
            digest = ("1" if name == input_set.LOCKS[0] else "2") * 64
            return (f'[[package]]\nname="example"\nversion="1.0.0"\n'
                    f'source="{input_set.CRATES_IO}"\nchecksum="{digest}"\n').encode()

        with patch.object(input_set, "git_blob", side_effect=lock), self.assertRaisesRegex(ValueError, "Conflicting"):
            input_set.registry_pins("a" * 40)

    def test_invalid_archive_path_and_unqualified_git_dependency(self):
        with self.assertRaisesRegex(ValueError, "Invalid source filename"):
            input_set.pin({}, "../unexpected.crate", "a" * 64)
        data = b'[[package]]\nname="other"\nversion="0.1.0"\nsource="git+https://example.invalid/repo"'
        with patch.object(input_set, "git_blob", return_value=data), self.assertRaisesRegex(ValueError, "Unsupported"):
            input_set.registry_pins("b" * 40)

    def test_failed_stage_leaves_destination_empty(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            dest = root / "export"
            dest.mkdir()
            # Simulate the original disappearing or changing after lock verification.
            cache = root / input_set.REGISTRY
            cache.mkdir(parents=True)
            item = cache / "example-0.1.0.crate"
            with (patch.object(input_set, "ROOT", root),
                  patch.object(input_set, "projected_archives", return_value={}),
                  patch.object(input_set, "registry_pins", return_value=({item.name: "a" * 64}, {})),
                  patch.object(input_set, "gui_pins", return_value={}),
                  patch.object(input_set, "git_blob", return_value=(
                      b'{"packages":[{"name":"hyper-util","version":"0.1.21","archiveSha256":"' + b'b' * 64 + b'"}]}'))):
                with self.assertRaises(FileNotFoundError):
                    input_set.stage("a" * 40, dest)
                self.assertEqual(list(dest.iterdir()), [])
                item.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "checksum differs"):
                    input_set.stage("a" * 40, dest)
                self.assertEqual(list(dest.iterdir()), [])
            (dest / "keep").touch()
            with self.assertRaisesRegex(ValueError, "empty directory"):
                input_set.stage("a" * 40, dest)
            self.assertTrue((dest / "keep").is_file())

    @unittest.skipUnless((input_set.ROOT / input_set.INVENTORY_PATH).is_file(),
                         "Requires the retained x64 source corpus")
    def test_reconstruct_portable_7dd1ec5_input_set(self):
        from subprocess import check_output
        revision = check_output(["git", "rev-parse", "--verify", "7dd1ec5^{commit}"],
                                cwd=input_set.ROOT, text=True).strip()
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work)
            result = input_set.stage(revision, dest)
            self.assertEqual(result["revision"], revision)
            self.assertEqual((result["registryArchives"], result["guiInputCount"]), (472, 13))
            self.assertEqual(set(result["notices"]), {"windows-x64", "linux-x64"})
            paths = [p for p in dest.rglob("*") if p.is_file()]
            self.assertEqual({p.relative_to(dest).as_posix() for p in paths}, result["files"].keys())
            self.assertEqual(len(paths), 489)
            for path in paths:
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                self.assertEqual(result["files"][path.relative_to(dest).as_posix()],
                                 {"bytes": path.stat().st_size, "sha256": digest})


if __name__ == "__main__":
    unittest.main()
