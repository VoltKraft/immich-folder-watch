import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from guest_media import add, checked, zip_tree


class LocalCompilerMediaTests(unittest.TestCase):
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
