"""Isolated checks for the standalone Windows desktop upload."""
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import desktop_gui as gui


class DesktopGui(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.revision = 'a' * 40
        self.image = b'desktop'
        self.unit = dict(package=gui.ROOT, targetName=Path(gui.BINARY).stem,
                         kinds=['bin'], compiledFor=[gui.win.TARGET])
        graph = dict(target=gui.win.TARGET, rootPackage=gui.ROOT, binary=gui.BINARY, units=[self.unit])
        self.compiler = dict(revision=self.revision, target=gui.win.TARGET, compilerUnits=graph,
                             lockSha256=gui.LOCK, registryReceiptSha256=gui.win.REGISTRY,
                             executableSha256=gui.digest(self.image),
                             codegen=dict(linker='rust-lld.exe', windowsSdk='10', vcToolsVersion='14'))

    def test_graph_requires_desktop_target_root_and_approved_packages(self):
        for field in ('revision', 'target', 'lockSha256', 'registryReceiptSha256', 'executableSha256'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Different MSVC'):
                gui.dependencies({**self.compiler, field: 'wrong'}, self.image, self.revision)
        with self.assertRaisesRegex(ValueError, 'Different MSVC'):
            gui.dependencies(dict(self.compiler, registryReceiptSha256=gui.win.PRE_FIXTURES_REGISTRY),
                             self.image, self.revision)
        with self.assertRaisesRegex(ValueError, 'changed MSVC desktop packages'):
            gui.dependencies(self.compiler, self.image, self.revision)
        self.unit['compiledFor'] = ['host']
        with self.assertRaisesRegex(ValueError, 'executable'):
            gui.dependencies(self.compiler, self.image, self.revision)

    def test_both_font_sources_must_match_image_and_review(self):
        data = {str(n) + '.ttf': bytes([n]) for n in range(5)}
        entries = [dict(path=n, sha256=gui.digest(b)) for n, b in list(data.items())[:2]]
        fonts = {}
        for name, value in list(data.items())[2:]:
            (self.root / name).write_bytes(value)
            fonts[name] = dict(sha256=gui.digest(value), copyright=['owner'], trademark=[], notice='OFL')
        blobs = {'rust/' + n: b for n, b in data.items()}
        blobs['rust/audit/gui-inputs.json'] = json.dumps(dict(files=entries)).encode()
        with patch.object(gui, 'blob', lambda rev, path: blobs[path]), \
                patch.object(gui.inputs.source_profile, 'FONTS', self.root):
            self.assertEqual(gui.fonts('', bytes(range(5)), dict(fonts=fonts)).keys(), data.keys())
            for image in (bytes(range(1, 5)), bytes(range(4))):
                with self.assertRaisesRegex(ValueError, 'Different desktop font'):
                    gui.fonts('', image, dict(fonts=fonts))

            self.assertEqual(gui.fonts('', None, dict(fonts=fonts)).keys(), data.keys())
            (self.root / '4.ttf').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Different desktop font'):
                gui.fonts('', None, dict(fonts=fonts))

    def test_staged_zip_preserves_vm_input_and_rejects_notice_drift(self):
        source, out = self.root / 'input', self.root / 'out'
        source.mkdir()
        (source / gui.BINARY).write_bytes(self.image)
        (source / 'compiler.json').write_bytes(json.dumps(self.compiler).encode())

        def prepare(revision, dest):
            self.assertEqual(revision, self.revision)
            dest.mkdir()
            (dest / 'SHA256SUMS').write_bytes(b'checked project')

        with patch.dict(os.environ, GITHUB_SHA=self.revision), \
                patch.object(gui.project, 'head', return_value=self.revision), \
                patch.object(gui.project, 'prepare', prepare), \
                patch.object(gui, 'PACKAGES', gui.digest(json.dumps([gui.ROOT]).encode())), \
                patch.object(gui, 'blob', lambda rev, path: path.encode()), \
                patch.object(gui, 'notices', return_value=b'texts'):
            with self.assertRaisesRegex(ValueError, 'changed MSVC desktop notices'):
                gui.stage(source, out, self.root)
            self.assertFalse(out.exists())
            with patch.object(gui, 'BUNDLE', gui.digest(b'texts')):
                gui.stage(source, out, self.root)

        self.assertIn(gui.digest(b'checked project'), (out / 'SOURCE.txt').read_text())
        self.assertEqual((out / 'BUILD.md').read_bytes(), gui.GUIDE.encode())
        self.assertEqual((out / 'OFL-CJK-1.1.txt').read_bytes(), gui.CJK.encode())
        self.assertEqual((out / gui.win.ARCHIVE).read_bytes(), b'texts')
        archive = BytesIO()
        with ZipFile(archive, 'w') as bundle:
            for path in out.rglob('*'):
                if path.is_file():
                    bundle.write(path, path.relative_to(out))
        read = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'package.py'))['windows_image']
        self.assertEqual(read(self.root, archive, gui.BINARY, 'compiler.json', 'executableSha256',
                              gui.win.TARGET), self.revision)
        self.assertEqual((self.root / gui.BINARY).read_bytes(), self.image)
