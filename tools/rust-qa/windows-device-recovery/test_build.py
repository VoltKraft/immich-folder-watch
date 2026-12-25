"""Check the staged source changes without a Windows SDK or a network."""
import difflib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('device_build', Path(__file__).with_name('build.py'))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class FixtureBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.desktop = build.archive(Path(work.name)) / 'rust/desktop'

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.copy = shutil.copytree(self.desktop, Path(work.name) / 'desktop')

    def test_only_insert_observations_and_the_private_fixture(self):
        hashes = build.instrument(self.copy)
        paths = {p.relative_to(self.copy).as_posix() for p in self.copy.rglob('*') if p.is_file()}
        changed = {p for p in paths if not (self.desktop / p).exists()
                   or build.sha(self.desktop / p) != build.sha(self.copy / p)}
        self.assertEqual(changed, {'Cargo.toml', 'src/main.rs', 'src/graphics.rs', 'src/device_qa.rs'})
        self.assertEqual(hashes, {name: build.sha(self.copy / name) for name in changed})
        self.assertEqual(hashes['src/device_qa.rs'], build.fixture_hashes()['device_qa.rs'])
        self.assertEqual(build.sha(self.copy / 'Cargo.lock'),
                         '37f9211466c4f3b37e736b0c56a934e98013dc1e79809e4e2feb62cfe694fe21')
        for name in ('src/main.rs', 'src/graphics.rs', 'src/window.rs', 'src/app.rs'):
            original = subprocess.check_output(['git', 'show', build.REVISION + ':rust/desktop/' + name],
                                               cwd=build.ROOT).decode().splitlines()
            current = (self.copy / name).read_text('utf-8').splitlines()
            diff = difflib.SequenceMatcher(None, original, current, autojunk=False)
            self.assertTrue(all(op in ('insert', 'equal') for op, *_ in diff.get_opcodes()), name)
        original, staged = [tomllib.loads((p / 'Cargo.toml').read_text('utf-8')) for p in (self.desktop, self.copy)]
        features = staged['target']['cfg(target_os = "windows")']['dependencies']['windows']['features']
        features.remove('Win32_Graphics_Direct3D12')
        features.remove('Win32_System_WindowsProgramming')
        self.assertEqual(original, staged)

    def test_ambiguous_or_missing_anchor_aborts_before_any_edit(self):
        graphics = self.copy / 'src/graphics.rs'
        original = graphics.read_text('utf-8')
        for changed in (original + original, original.replace('options = cpu;', 'options = other;')):
            with self.subTest(length=len(changed)):
                graphics.write_text(changed, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Unexpected candidate source'):
                    build.instrument(self.copy)
                self.assertEqual(build.sha(self.copy / 'src/main.rs'), build.sha(self.desktop / 'src/main.rs'))
                self.assertEqual(build.sha(self.copy / 'Cargo.toml'), build.sha(self.desktop / 'Cargo.toml'))
                self.assertFalse((self.copy / 'src/device_qa.rs').exists())

    def test_windows_checkout_and_linux_verifier_share_receipt(self):
        expected = build.fixture_hashes()
        for name in expected:
            data = (build.HERE / name).read_text('utf-8')
            (self.copy / name).write_text(data, encoding='utf-8', newline='\r\n')
        with patch.object(build, 'HERE', self.copy):
            self.assertEqual(expected, build.fixture_hashes())
            self.assertEqual(build.instrument(self.copy)['src/device_qa.rs'], expected['device_qa.rs'])
            with (self.copy / 'device_qa.rs').open('ab') as stream:
                stream.write(b'// changed')
            self.assertNotEqual(expected, build.fixture_hashes())


if __name__ == '__main__':
    unittest.main()
