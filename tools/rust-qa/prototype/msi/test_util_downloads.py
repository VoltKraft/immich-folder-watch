"""Synthetic controls for the historical WiX download comparison. No Windows binaries needed."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import util_downloads as u


def packed(files):
    raw = BytesIO()
    with ZipFile(raw, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return raw.getvalue()


class UtilDownloads(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.facts = dict(architecture='x64', revision='rev', experimental=False, sha256=u.sha(b'msi'),
                          repeatedSha256=u.sha(b'msi'), archiveSha256='portable', version='0.2.1858',
                          sdkSha256=u.build.WIX, utilSha256=u.build.UTIL)
        self.link = {'prototype.msi': b'msi', 'build.json': json.dumps(self.facts).encode()}

    def test_wrong_snapshot_or_zip_fails_before_msi_reader(self):
        with self.assertRaisesRegex(ValueError, 'inventory'):
            u.review(Path(__file__), self.root)
        (self.root / '1.zip').write_bytes(b'bad')
        with patch.object(u, 'stream') as read, self.assertRaisesRegex(ValueError, 'original download'):
            u.inspect(self.root, dict(id='1', bytes=3, digest='other'), 'x64', 1, 'rev', False)
        read.assert_not_called()

    def test_action_must_match_architecture_and_receipt(self):
        raw = packed(self.link)
        (self.root / '1.zip').write_bytes(raw)
        item = dict(id='1', bytes=len(raw), digest='sha256:' + u.sha(raw))
        with patch.object(u, 'stream', return_value=b'fake') as read:
            with self.assertRaisesRegex(ValueError, 'installer record'):
                u.inspect(self.root, item, 'arm64', 1, 'rev', False)
            read.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'Util program'):
                u.inspect(self.root, item, 'x64', 1, 'rev', False)
            with patch.dict(u.DLL, x64=u.sha(b'fake')):
                result, source = u.inspect(self.root, item, 'x64', 1, 'rev', False)
                self.assertIsNone(source)
                self.assertEqual(result['actionSha256'], u.sha(b'fake'))

    def test_link_and_both_final_layouts_are_distinct(self):
        files = self.link | {'companion.zip': b'companion'}
        raw = packed(files)
        self.assertEqual(u.installer_files(raw, True, 3), files)
        for final, number in ((False, 3), (True, 4)):
            with self.assertRaisesRegex(ValueError, 'ZIP member'):
                u.installer_files(raw, final, number)
        order = ('prototype.msi', 'companion.zip', 'build.json')
        files['SHA256SUMS'] = ''.join(f'{u.sha(files[k])}  {k}\n' for k in order).encode()
        self.assertEqual(u.installer_files(packed(files), True, 4), files)
        files['companion.zip'] = b'other'
        with self.assertRaisesRegex(ValueError, 'inner MSI'):
            u.installer_files(packed(files), True, 4)

    def test_archive_and_resource_checks_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'WiX source'):
            u.archive_inputs(b'bad')
        path = 'src/wix/test/WixToolsetTest.CoreIntegration/TestData/Assembly1x/data/candle.exe'
        with self.assertRaisesRegex(ValueError, 'Candle'):
            u.candle_manifests({path: b'Common Public License 1.0 CPL.TXT'})

    def test_companion_links_action_source_and_original_license(self):
        files = dict.fromkeys(u.COMPANION, b'test')
        action = dict(stream=u.ACTION_STREAMS['x64'], sha256=u.DLL['x64'], nugetSha256=u.build.UTIL,
                      sourceCommit=u.WIX_REVISION, sourceSha256=u.sha(b'test'))
        files['inventory.json'] = json.dumps(dict(revision='rev', msiSha256=u.sha(b'msi'),
                                                   portableSha256='portable', installerAction=action)).encode()
        binary = dict(SPDXID='id', fileName='./' + action['stream'], licenseConcluded='NOASSERTION',
                      checksums=[dict(algorithm='SHA256', checksumValue=action['sha256'])])
        source = dict(SPDXID='SPDXRef-WiXSource', versionInfo=u.WIX_REVISION, licenseDeclared='MS-RL',
                      licenseConcluded='NOASSERTION', checksums=[dict(algorithm='SHA256', checksumValue=u.sha(b'test'))])
        relation = dict(spdxElementId='id', relationshipType='GENERATED_FROM', relatedSpdxElement=source['SPDXID'])
        doc = dict(files=[binary], packages=[source], relationships=[relation])

        def check():
            files['installer.spdx.json'] = json.dumps(doc).encode()
            return u.companion(packed(files), self.facts, 'x64')

        with patch.multiple(u, WIX_SOURCE=u.sha(b'test'), MS_RL=u.sha(b'test'), AGREEMENT=u.sha(b'test')):
            self.assertEqual(check(), b'test')
            for key in (u.SOURCE, 'wix/LICENSE.TXT', 'wix/OSMFEULA.txt'):
                with patch.dict(files, {key: b'other'}), self.assertRaisesRegex(ValueError, 'WiX companion'):
                    check()
            with patch.dict(self.facts, revision='wrong'), self.assertRaisesRegex(ValueError, 'inventory'):
                check()
            with patch.dict(binary, licenseConcluded='MS-RL'), self.assertRaisesRegex(ValueError, 'SPDX'):
                check()
            with patch.dict(doc, relationships=[]), self.assertRaisesRegex(ValueError, 'SPDX'):
                check()
            with patch.dict(source, checksums=[]), self.assertRaisesRegex(ValueError, 'checksum'):
                check()

    def test_different_intermediate_bytes_cannot_match_final(self):
        entries = [dict(name=name, id=str(index)) for index, name in enumerate(
            ('windows-linked-x64', 'windows-linked-arm64', 'private-rust-msi-x64'))]
        runs = [dict(workflow='windows', number=n, revision='rev', artifacts=entries[:n+1]) for n in (1, 2)]
        raw = json.dumps(dict(runs=runs)).encode()
        path = self.root / 'snapshot'
        path.write_bytes(raw)
        links = [(dict(buildSha256='first'), None)] * 3 + [(dict(buildSha256='different'), b'source')]
        with (patch.object(u, 'SNAPSHOT', u.sha(raw)), patch.object(u, 'inspect', side_effect=links),
              self.assertRaisesRegex(ValueError, 'Different intermediate')):
            u.review(path, self.root)


if __name__ == '__main__':
    unittest.main()
