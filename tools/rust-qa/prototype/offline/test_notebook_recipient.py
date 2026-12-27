"""Synthetic checks of the Linux Job Notebook archive and companion evidence."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import notebook_recipient as notebook


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class NotebookChecks(unittest.TestCase):
    def setUp(self):
        unit = dict(package=notebook.PLASMA, targetName='wayland_protocols_plasma', kinds=['lib'],
                    compiledFor=[notebook.TARGET], features=['client'])
        self.units = dict(binary=notebook.BINARY, target=notebook.TARGET, rootPackage='job-notebook v0.0.0',
                          units=[unit])
        self.editor = deepcopy(self.units)
        self.editor['units'][0]['features'].append('other')
        self.content = {notebook.LGPL: b'terms', notebook.BLUR: b'protocol'}
        self.manifest = dict(packages={notebook.PLASMA: dict(notices=list(self.content))},
                             notices={path: sha(data) for path, data in self.content.items()})

    def compare(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(self.manifest))
            for path, raw in self.content.items():
                archive.writestr(path, raw)
        with zipfile.ZipFile(data) as archive, patch.object(notebook, 'XML', sha(b'protocol')):
            return notebook.compare(self.units, self.editor['units'], archive)

    def test_subset(self):
        self.assertEqual(self.compare(), dict(matchedPackages=1, matchedNotices=2))

    def test_worker_dependency_must_match_a_compiled_unit(self):
        log = dict(package='desktop-platform-log v0.0.0', targetName='desktop_platform_log',
                   kinds=['lib'], compiledFor=[notebook.TARGET], features=[])
        self.units['units'].append(log)
        self.manifest['packages'][log['package']] = dict(notices=[notebook.LGPL])
        with self.assertRaisesRegex(ValueError, 'outside Linux portable'):
            self.compare()
        self.editor['units'].append(log)
        self.assertEqual(self.compare(), dict(matchedPackages=2, matchedNotices=2))

    def test_different_feature(self):
        self.units['units'][0]['features'].append('untested')
        with self.assertRaisesRegex(ValueError, 'outside Linux portable'):
            self.compare()

    def test_no_client(self):
        self.units['units'][0]['features'].clear()
        with self.assertRaisesRegex(ValueError, 'Missing Plasma client'):
            self.compare()

    def test_unreferenced_terms(self):
        self.manifest['packages'][notebook.PLASMA]['notices'].remove(notebook.LGPL)
        with self.assertRaisesRegex(ValueError, 'Missing Plasma terms'):
            self.compare()

    def test_modified_terms(self):
        self.content[notebook.LGPL] += b'changed'
        with self.assertRaisesRegex(ValueError, 'Notice differs'):
            self.compare()

    def test_different_protocol_with_consistent_manifest(self):
        self.content[notebook.BLUR] = b'different'
        self.manifest['notices'][notebook.BLUR] = sha(b'different')
        with self.assertRaisesRegex(ValueError, 'Different protocol'):
            self.compare()

    def test_archive_and_original_marker(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'notebook.zip'
            image = b'org_kde_kwin_blur'
            receipt = dict(revision=notebook.REVISION, target=notebook.TARGET, executableSha256=sha(image))
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr(notebook.BINARY, image)
                archive.writestr('consumer-compiler.json', json.dumps(receipt))
            with patch.object(notebook, 'ARCHIVE', sha(path.read_bytes())):
                self.assertEqual(notebook.original(path, b'new'), receipt)
                with self.assertRaisesRegex(ValueError, 'Unexpected Notebook'):
                    notebook.original(path, b'kwin')
                path.write_bytes(path.read_bytes() + b'changed')
                with self.assertRaisesRegex(ValueError, 'Different input'):
                    notebook.original(path, b'new')
