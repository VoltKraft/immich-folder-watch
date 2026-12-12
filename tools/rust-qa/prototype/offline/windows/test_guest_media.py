import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from cold_build import PACKAGE_REFERENCES, qualified_package
from guest_media import CURRENT, REVISION, UPDATE, add, checked, package_from_build, sha, stage_drivers, write_iso, zip_tree


class LocalCompilerMediaTests(unittest.TestCase):
    def test_driver_selection_preserves_the_original_control(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for revision in (REVISION, CURRENT, UPDATE):
                directory = root / revision
                directory.mkdir()
                stage_drivers(directory, revision)
                self.assertEqual((directory/'coff_inputs.py').exists(), revision != REVISION)
                self.assertEqual((directory/'guest_checkout.py').exists(), revision == UPDATE)
            self.assertEqual(sha(root/REVISION/'cold_build.py'),
                             'ec160173a9c4c11ec89f1ae0ccf084ccb7734f8b982bd3b0f3d5504e5bc625ae')
            self.assertEqual(sha(root/REVISION/'cold_build.ps1'),
                             '382d71f30c108a8a14f2fad10f8fb849febd1b833a2ff69192bd9c9892c44e45')

    def test_package_reference_binds_its_archives_and_revision(self):
        with tempfile.TemporaryDirectory() as name:
            kit = Path(name)
            (kit/'reference').mkdir()
            path = kit/'reference/portable-package.json'
            row = dict(revision=CURRENT, byteIdentical=True, packageSha256='a'*64, repeatSha256='a'*64)
            path.write_text(json.dumps(row))
            with patch.dict(PACKAGE_REFERENCES, {CURRENT:(sha(path), 'a'*64)}):
                self.assertEqual(qualified_package(kit), row)
                path.write_text(json.dumps({**row, 'repeatSha256':'b'*64}))
                with self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit)
                path.write_text(json.dumps({**row, 'revision':REVISION}))
                with self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit)

    def test_returned_images_cannot_select_another_packaging_revision(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root/'reference').mkdir()
            path = root/'reference/portable-package.json'
            path.write_text(json.dumps({'revision':REVISION}))
            with self.assertRaisesRegex(ValueError, 'another revision'):
                package_from_build(CURRENT, root, root, root, root, {})
            with self.assertRaisesRegex(ValueError, 'Original input differs'):
                package_from_build(REVISION, root, root, root, root, {})

    @unittest.skipUnless(shutil.which('xorriso'), 'requires the DVD mastering tool')
    def test_iso_is_stable_across_independent_staging_directories(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for label in ('first','second'):
                media = root/label
                media.mkdir()
                (media/'inputs.json').write_bytes(b'dvd test')
                write_iso(media, root/(label+'.iso'))
            self.assertEqual(sha(root/'first.iso'), sha(root/'second.iso'))
            (root/'second/inputs.json').write_bytes(b'changed')
            write_iso(root/'second', root/'changed.iso')
            self.assertNotEqual(sha(root/'first.iso'), sha(root/'changed.iso'))

    def test_only_the_requested_toolset_tree_is_mapped(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            vsix = root/'tools.vsix'
            prefix = 'Contents/VC/Tools/MSVC/14.52.37025/'
            with zipfile.ZipFile(vsix, 'w') as archive:
                archive.writestr(prefix+'bin/Hostx64/x64/cl.exe', b'compiler')
                archive.writestr('metadata.xml', b'metadata')
                archive.writestr('Contents/VC/Tools/MSVC/14.51.0/bin/Hostx64/x64/cl.exe', b'other compiler')
            zip_tree(vsix, prefix, 'vc', root/'tree')
            files = [p for p in (root/'tree').rglob('*') if p.is_file()]
            self.assertEqual(files, [root/'tree/vc/bin/Hostx64/x64/cl.exe'])
            self.assertEqual(files[0].read_bytes(), b'compiler')
            with self.assertRaises(FileExistsError):
                zip_tree(vsix, prefix, 'vc', root/'tree')

    def test_changed_original_and_unsafe_layout_are_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            original = path/'input'
            original.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Original input differs'):
                checked(original, '0'*64)
            for unsafe in ('../escape', '/absolute', 'C:/absolute', 'vc/..\\escape'):
                with self.subTest(path=unsafe), self.assertRaises(ValueError):
                    add(path, unsafe, io.BytesIO(b'file'))


if __name__ == '__main__':
    unittest.main()
