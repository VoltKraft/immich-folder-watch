"""Private archive transformation controls with synthetic inputs and no local package cache."""
import importlib.util
import io
import json
from pathlib import Path
import runpy
import tarfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fixture_archives', HERE / 'windows/fixture_archives.py')
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


def archive(files, *, crate=False):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz' if crate else 'w:') as tar:
        for name, raw in files:
            member = tarfile.TarInfo(name)
            member.size = len(raw)
            tar.addfile(member, io.BytesIO(raw))
    return output.getvalue()


def read(raw):
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return {member.name: tar.extractfile(member).read() for member in tar}


class FixtureArchiveTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = {p: {k: k.encode() for k in rows} for p, rows in trial.REMOVALS.items()}
        targets = {p: {k: trial.sha(b) for k, b in rows.items()} for p, rows in self.fixtures.items()}
        replacement = patch.object(trial, 'REMOVALS', targets)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.kept = {'LICENSE': b'Synthetic notice', 'src/lib.rs': b'pub fn test() {}',
                     'other/nagisa32.dll': b'Same name at a different path'}
        self.vendor = {'unrelated/tests/nagisa32.dll': b'Unrelated'}
        for package, fixtures in self.fixtures.items():
            hashes = {}
            for name, raw in {**fixtures, **self.kept}.items():
                self.vendor[package + '/' + name] = raw
                hashes[name] = trial.sha(raw)
            record = dict(package=trial.ORIGINALS[package + '.crate'], files=hashes)
            self.vendor[package + '/.cargo-checksum.json'] = json.dumps(record).encode()

    def test_vendor_changes_only_exact_files_and_checksum_entries(self):
        original = archive(self.vendor.items())
        result = trial._transform(trial.VENDOR, original)
        with patch.dict(trial.ORIGINALS, {trial.VENDOR: trial.sha(original)}), \
                patch.dict(trial.REDUCED, {trial.VENDOR: trial.sha(result)}):
            self.assertEqual(trial.reduce_archive(trial.VENDOR, original), result)
            with self.assertRaisesRegex(ValueError, 'original'):
                trial.reduce_archive(trial.VENDOR, result)
        actual = read(result)
        expected = self.vendor.copy()
        for package, fixtures in self.fixtures.items():
            for name in fixtures:
                del expected[package + '/' + name]
            path = package + '/.cargo-checksum.json'
            record = json.loads(actual.pop(path))
            self.assertEqual(record['package'], json.loads(expected.pop(path))['package'])
            self.assertEqual(record['files'], {k: trial.sha(v) for k, v in self.kept.items()})
        self.assertEqual(actual, expected)

    def test_crates_match_the_regular_fixed_archive_format(self):
        pack = runpy.run_path(str(HERE.parents[1] / 'kit_sources.py'))['_pack']
        for package, fixtures in self.fixtures.items():
            kept = dict(self.kept, large=b'x' * 131072)
            files = {package + '/' + k: v for k, v in {**kept, **fixtures}.items()}
            original = archive(reversed(list(files.items())), crate=True)
            result = trial._transform(package + '.crate', original)
            self.assertEqual(result, pack(package, kept))
            self.assertEqual(read(result), {package + '/' + k: v for k, v in kept.items()})

    def test_reject_unknown_basename_changed_input_and_wrong_output_pin(self):
        raw = archive(self.vendor.items())
        for name in ('nested/' + trial.VENDOR, 'other.crate', trial.VENDOR):
            with self.assertRaisesRegex(ValueError, 'original'):
                trial.reduce_archive(name, raw)
        with patch.dict(trial.ORIGINALS, {trial.VENDOR: trial.sha(raw)}):
            with self.assertRaisesRegex(ValueError, 'reduced'):
                trial.reduce_archive(trial.VENDOR, raw)

    def test_reject_missing_duplicate_or_changed_fixtures(self):
        name = trial.LIB + '/tests/nagisa32.dll'
        missing = self.vendor.copy()
        del missing[name]
        for rows in (list(missing.items()), list(self.vendor.items()) + [(name, self.vendor[name])],
                     list({**missing, name: b'wrong'}.items())):
            with self.assertRaises(ValueError):
                trial._transform(trial.VENDOR, archive(rows))

    def test_reject_missing_or_inconsistent_vendor_checksums(self):
        name = trial.WIT + '/.cargo-checksum.json'
        files = self.vendor.copy()
        record = json.loads(files.pop(name))
        with self.assertRaisesRegex(ValueError, 'Missing'):
            trial._transform(trial.VENDOR, archive(files.items()))
        for change in (dict(record, package='other'), dict(record, files={}),
                       dict(record, files={**record['files'], 'wasi-cli@0.2.0.wasm': 'wrong'})):
            files[name] = json.dumps(change).encode()
            with self.assertRaisesRegex(ValueError, 'checksum'):
                trial._transform(trial.VENDOR, archive(files.items()))
