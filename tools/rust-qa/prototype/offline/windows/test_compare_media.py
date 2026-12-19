import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from compare_media import CANDIDATES, TARGET, compare, digest, read


class CompareMediaTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        first = self.root / 'candidate-media'
        self.repeat = self.root / 'candidate-repeat'
        files = first / 'files'
        files.mkdir(parents=True)
        self.replay = self.root / 'isolated/replay'
        self.replay.mkdir(parents=True)
        revision = 'a' * 40
        worker = self.replay / 'worker-sources.json'
        worker.write_bytes(b'worker receipt')
        (self.replay / 'sources.json').write_text(json.dumps(dict(
            revision=revision, target=TARGET, workerSourcesSha256=digest(worker), originals=99, compiled=False)))
        data = json.dumps(dict(revision=revision, target=TARGET, inputs=dict(registryArchives=99),
                               files={'reference/worker-sources.json': digest(worker)})).encode()
        with tarfile.open(files / 'sources.tar', 'w:') as archive:
            entry = tarfile.TarInfo('kit.json')
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
        pins = dict(sources=digest(files / 'sources.tar'), portable='b' * 64, reference='c' * 64)
        self.enterContext(patch.dict(CANDIDATES, {revision: pins}))
        (self.root / 'archive-checks.json').write_text(json.dumps(dict(
            revision=revision, pins=pins, nativeBuilt=False)))
        (files / 'inputs.json').write_text(json.dumps(dict(
            revision=revision, nativeBuilt=False, candidate=dict(revision=revision, **pins),
            files={'sources.tar': pins['sources']})))
        (first / 'compiler.iso').write_bytes(b'dvd test')
        self.build = SimpleNamespace(revision=revision, manifest=digest(files / 'inputs.json'),
                                     dvd=digest(first / 'compiler.iso'))
        shutil.copytree(first, self.repeat)

    def test_records_the_actual_restored_count_and_both_identical_images(self):
        result = compare(self.root, self.build)
        self.assertEqual(result['originals'], 99)
        self.assertEqual(result['media']['candidate-media'], result['media']['candidate-repeat'])
        self.assertFalse(result['nativeBuilt'])

    def test_matching_unpinned_images_do_not_pass(self):
        for folder in ('candidate-media', 'candidate-repeat'):
            (self.root / folder / 'compiler.iso').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'guest pins'):
            compare(self.root, self.build)

    def test_rejects_a_second_name_for_the_same_image(self):
        path = self.repeat / 'compiler.iso'
        path.unlink()
        path.hardlink_to(self.root / 'candidate-media/compiler.iso')
        with self.assertRaisesRegex(ValueError, 'distinct regular files'):
            compare(self.root, self.build)

    def test_changed_repeat_or_staged_source_is_rejected(self):
        image = self.repeat / 'compiler.iso'
        image.write_bytes(b'changed')
        with self.assertRaises(subprocess.CalledProcessError):
            compare(self.root, self.build)
        image.write_bytes(b'dvd test')
        (self.repeat / 'files/sources.tar').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'stage differs'):
            compare(self.root, self.build)

    def test_source_count_and_worker_are_verified_against_the_dvd(self):
        path = self.replay / 'sources.json'
        sources = read(path)
        for change in (dict(originals=98), dict(compiled=True), dict(revision='c' * 40)):
            path.write_text(json.dumps({**sources, **change}))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Source replay'):
                compare(self.root, self.build)
        worker = self.replay / 'worker-sources.json'
        worker.write_bytes(b'other')
        path.write_text(json.dumps({**sources, 'workerSourcesSha256': digest(worker)}))
        with self.assertRaisesRegex(ValueError, 'Source replay'):
            compare(self.root, self.build)
