"""Exercise the documented Windows preflight with synthetic, inert ZIP members."""
from hashlib import sha256, sha512
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from wix_framework_probe import LOCAL


DOC = Path(__file__).resolve().parents[4] / 'docs/rust/wix-reference-terms.md'


@unittest.skipUnless(sys.platform == 'linux' and all(map(shutil.which, (
    'bash', 'sha512sum', 'sha256sum', 'unzip'))), 'Linux preparation tools required')
class WindowsMediaTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        section = DOC.read_text().split('## Windows support and notices\n')[1].split('\n## ')[0]
        self.notice, self.support = re.findall(r'^```bash\n(.*?)^```', section, re.S | re.M)
        self.six = ['NuGet.' + name for name in
                    'Common Configuration Credentials Frameworks Packaging Packaging.Core Protocol Versioning'.split()]
        self.six += ['Newtonsoft.Json', 'System.Security.Cryptography.Pkcs',
                     'System.Security.Cryptography.ProtectedData']
        self.ten = LOCAL + ['System.Collections.Immutable', 'System.Reflection.Metadata', 'System.IO.Pipelines']

    def prepare(self, route, changed=False, missing=False):
        self.area = self.root / route
        (self.area / 'terms').mkdir(parents=True)
        (self.area / 'inputs').mkdir()
        media = self.area if route == 'whole' else self.root
        self.env = dict(PATH=os.environ['PATH'], area=str(self.area), route=route, profile='windows')
        if route == 'selected':
            self.env['media'] = str(media)
        self.expected = set()
        script = self.notice + self.support
        for name, version, prefix, dlls in (
                ('sdk6.zip', '6.0.428', '', self.six),
                ('sdk10.zip', '10.0.401', 'Sdks/Microsoft.NET.Sdk/tools/net472/', self.ten)):
            path = media / name
            with ZipFile(path, 'w') as archive:
                for file in ('LICENSE.txt', 'ThirdPartyNotices.txt'):
                    rel = version + '/' + file
                    raw = rel.encode()
                    archive.writestr(file, b'changed' if changed and rel == '10.0.401/ThirdPartyNotices.txt' else raw)
                    script = re.sub(r'^[a-f0-9]{64}  ' + re.escape(rel) + '$',
                                    sha256(raw).hexdigest() + '  ' + rel, script, flags=re.M)
                for dll in dlls + ['NuGet.Unused']:
                    member = 'sdk/' + version + '/' + prefix + dll + '.dll'
                    if dll in dlls:
                        self.expected.add(member)
                    if not (missing and dll == 'NuGet.Packaging.Core'):
                        archive.writestr(member, b'synthetic')
            script = re.sub(r'^[a-f0-9]{128}  ' + re.escape(name) + '$',
                            sha512(path.read_bytes()).hexdigest() + '  ' + name, script, flags=re.M)
        self.script = script

    def extract(self):
        return subprocess.run(['bash', '-c', self.script], env=self.env, cwd=self.root, capture_output=True)

    def test_both_routes_without_linux_media(self):
        for route in ('whole', 'selected'):
            with self.subTest(route=route):
                self.prepare(route)
                result = self.extract()
                self.assertEqual(result.returncode, 0, result.stderr)
                folder = self.area / 'windows'
                self.assertEqual({str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file()}, self.expected)
                self.assertEqual(len(list((self.area / 'terms').glob('*/*.txt'))), 4)
                self.assertFalse(list((self.area / 'inputs').iterdir()))
                self.assertNotEqual(self.extract().returncode, 0)

    def test_changed_media_stops_before_notice_extraction(self):
        self.prepare('whole')
        with (self.area / 'sdk6.zip').open('ab') as media:
            media.write(b'changed')
        self.assertNotEqual(self.extract().returncode, 0)
        self.assertFalse(list((self.area / 'terms').iterdir()))

    def test_changed_notice_stops_before_dll_extraction(self):
        self.prepare('selected', changed=True)
        self.assertNotEqual(self.extract().returncode, 0)
        self.assertFalse((self.area / 'windows').exists())

    def test_incomplete_support_set_fails(self):
        self.prepare('whole', missing=True)
        self.assertNotEqual(self.extract().returncode, 0)
