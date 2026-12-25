"""Check which portable variants can be reproduced and how a relink identifies its source."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import kit

# Other QA suites also provide a module named relink.
spec = importlib.util.spec_from_file_location('offline_relink', Path(__file__).with_name('relink.py'))
relink = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relink)


class RelinkInputs(unittest.TestCase):
    def test_hash_identifies_changed_source_contents_paths_and_executable_bits(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work)
            first = source / 'a'
            second = source / 'b'
            first.write_bytes(b'one')
            second.write_bytes(b'two')
            original = relink.source_tree(source)
            first.unlink()
            first.write_bytes(b'one')
            self.assertEqual(original, relink.source_tree(source))
            first.write_bytes(b'ONE')
            self.assertNotEqual(original, relink.source_tree(source))
            first.write_bytes(b'one')
            first.chmod(first.stat().st_mode | 0o111)
            self.assertNotEqual(original, relink.source_tree(source))
            first.chmod(first.stat().st_mode & ~0o111)
            first.rename(source / 'new-name')
            self.assertNotEqual(original, relink.source_tree(source))
            (source / 'linked').symlink_to(second)
            with self.assertRaisesRegex(ValueError, 'ordinary source'):
                relink.source_tree(source)

    def test_nested_or_linked_output_is_refused_before_writing(self):
        with tempfile.TemporaryDirectory() as work:
            top = Path(work)
            build = top / 'initial'
            build.mkdir()
            replacement = top / 'edited'
            replacement.mkdir()
            alias = top / 'source-link'
            alias.symlink_to(replacement, target_is_directory=True)
            for parent in (replacement, alias, build):
                with self.subTest(path=parent), self.assertRaisesRegex(ValueError, 'outside'):
                    relink.prepare_output(parent / 'build/out', build, replacement)
                self.assertFalse((parent / 'build').exists())
            relink.prepare_output(top / 'result', build, replacement)
            self.assertTrue((top / 'result').is_dir())


class StandardPortable(unittest.TestCase):
    def test_preflight_has_a_private_copy_of_the_kit_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            sources = Path(work) / 'inputs'
            project = Path(work) / 'project'
            project.mkdir()
            notices = kit.NOTICE_DIR / 'linux-x64.zip'
            (sources / notices.parent).mkdir(parents=True)
            (sources / notices).write_bytes(b'original')
            kit.prepare_notice_sources(project, sources)
            self.assertEqual((project / notices).read_bytes(), b'original')
            (project / notices).write_bytes(b'changed')
            self.assertEqual((sources / notices).read_bytes(), b'original')
            self.assertFalse((project / 'artifacts').is_symlink())

    def verify_package(self, revision, archive_dir, expected_sha, expected_error):
        root = kit.ROOT / 'artifacts/rust/prototype' / revision
        archive = root / archive_dir / 'immich-folder-watch-linux-x64.tar.gz'
        if not archive.is_file():
            self.skipTest('Requires retained portable package ' + revision)
        receipt = json.loads((root / 'checks/portable-inventory-linux.json').read_bytes())
        self.assertEqual(receipt['archiveSha256'], expected_sha)
        self.assertEqual(receipt['revision'], kit.git('rev-parse', revision).decode().strip())
        files = kit.portable(archive, expected_sha, receipt['revision'])
        with tempfile.TemporaryDirectory() as work:
            sources = Path(work) / 'inputs'
            sources.mkdir()
            staged = kit.stage(receipt['revision'], sources)
            if expected_error:
                with self.assertRaisesRegex(ValueError, 'standard portable package'):
                    kit.verify_standard_package(files, expected_sha, work, sources)
            else:
                kit.verify_standard_package(files, expected_sha, work, sources)
            self.assertEqual({p.relative_to(sources).as_posix(): kit.digest(p)
                              for p in sources.rglob('*') if p.is_file()},
                             {key: item['sha256'] for key, item in staged['files'].items()})

    def test_ordinary_package_matches_the_replay(self):
        self.verify_package('7dd1ec5', 'linux-x64',
                            '710ef431328ebd3ff60ddb02fa3567ab0ef1e9e5545d6f7ea859ac12ac0dd446', False)

    def test_earlier_package_with_later_inventory_is_refused(self):
        self.verify_package('6a25a83', 'portable-inventory/linux-x64',
                            'dadbd930df06e85fb9c92dbbd76febc2cc139176aebb936bce0e8fd4e5dd302c', True)


if __name__ == '__main__':
    unittest.main()
