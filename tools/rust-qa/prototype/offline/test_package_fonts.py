"""Small offline controls for the installed x64 font evidence."""
import copy
import io
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import package_fonts as audit

FACE = b'synthetic face'
FONT = 'Test.ttf'
FONTS = {FONT: FACE}


def elf(flags=4):
    data = bytearray(256)
    audit.elf_fonts.ELF_HEADER.pack_into(data, 0, b'\x7fELF\x02\x01\x01', 3, 62, 1, 0, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    audit.elf_fonts.PROGRAM_HEADER.pack_into(data, 64, 1, flags, 256, 4096, 0, len(FACE), len(FACE), 1)
    return bytes(data) + FACE


def pe(flags=0x40000040):
    data = bytearray(1024)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 128)
    struct.pack_into('<4sHH12xHH', data, 128, b'PE\0\0', 0x8664, 1, 240, 0x22)
    struct.pack_into('<H', data, 152, 0x20b)
    struct.pack_into('<II', data, 184, 4096, 512)
    struct.pack_into('<II', data, 208, 8192, 512)
    audit.pe_fonts.SECTION.pack_into(data, 392, b'.rdata', len(FACE), 4096, 512, 512, flags)
    data[512:512 + len(FACE)] = FACE
    return bytes(data)


def locate(platform, image, extra=None):
    desktop, *others = audit.PROGRAMS[platform]
    files = {desktop: image, **{name: FACE if name == extra else b'other' for name in others}}
    return audit.locate(platform, files, FONTS)


class ImageChecks(unittest.TestCase):
    def test_exact_read_only_occurrences(self):
        self.assertEqual(locate(audit.LINUX, elf())[FONT], dict(fileOffset=256, loadSegments=[0]))
        self.assertEqual(locate(audit.WINDOWS, pe())[FONT], dict(fileOffset=512, rva=4096, section='.rdata'))

    def test_changed_duplicate_writable_and_unmapped(self):
        for platform, image, writable in ((audit.LINUX, elf(), elf(6)), (audit.WINDOWS, pe(), pe(0xc0000040))):
            changed = image.replace(FACE, b'x' * len(FACE))
            for bad in (changed, image + FACE, writable, changed + FACE):
                with self.subTest(platform=platform, size=len(bad)), self.assertRaises(ValueError):
                    locate(platform, bad)

    def test_worker_and_starter_must_not_embed_a_reviewed_face(self):
        for platform, image in ((audit.LINUX, elf()), (audit.WINDOWS, pe())):
            for name in audit.PROGRAMS[platform][1:]:
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Unexpected font'):
                    locate(platform, image, name)

    def test_archive_requires_one_exact_pin(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'input.zip'
            with zipfile.ZipFile(path, 'x') as out:
                out.writestr('sample', FACE)
            pin = audit.sha(path.read_bytes()) + '  input.zip'
            self.assertEqual(audit.authenticated(path, [pin])[1]['sample'], FACE)
            for rows in ([], [pin, pin], ['a' * 64 + '  input.zip'], [pin + '.bak']):
                with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, 'Actions archive'):
                    audit.authenticated(path, rows)


class CurrentDownloads(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.verify = self.home / 'verified.json'
        self.revision = '4' * 40
        self.enterContext(patch.object(audit, 'ROOT', self.home))
        import candidate_receipt
        self.names = candidate_receipt.LINUX | candidate_receipt.WINDOWS
        self.enterContext(patch.object(candidate_receipt, 'expected_names', return_value=self.names))
        self.rows = {k: dict(archive=k + '-' + self.revision + '.zip', sha256='b' * 64) for k in self.names}

    def write(self):
        raw = json.dumps(self.rows).encode()
        self.verify.write_bytes(raw)
        return audit.sha(raw)

    def test_require_the_independent_receipt_and_all_archive_identities(self):
        with self.assertRaisesRegex(ValueError, 'verified.json'):
            audit.verify(self.home, self.revision)
        self.assertEqual(len(audit.imported(self.verify, self.write(), self.revision)), 23)
        with self.assertRaisesRegex(ValueError, 'verified.json'):
            audit.imported(self.verify, '0' * 64, self.revision)
        with patch.dict(self.rows['windows-payload-x64'], archive='other.zip'), self.assertRaises(ValueError):
            audit.imported(self.verify, self.write(), self.revision)
        del self.rows['windows-project-sources']
        with self.assertRaises(ValueError):
            audit.imported(self.verify, self.write(), self.revision)

    def test_no_override_of_archived_manifest_or_replay_pins(self):
        with self.assertRaisesRegex(ValueError, 'historical'):
            audit.verify(self.home, next(iter(audit.flatpak.PINS['OUTPUTS'])), self.verify, self.write())
        folder = self.home / 'docs/rust'
        folder.mkdir(parents=True)
        (folder / f'candidate-{self.revision[:8]}.sha256').write_text('other')
        with self.assertRaisesRegex(ValueError, 'repository manifest'):
            audit.imported(self.verify, self.write(), self.revision)

    def test_require_the_three_actual_delivered_fonts(self):
        def read(names):
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode='w') as archive:
                for name in names:
                    entry = tarfile.TarInfo('artifacts/rust/gui-source-inputs/' + name)
                    entry.size = len(FACE)
                    archive.addfile(entry, io.BytesIO(FACE))
            stream.seek(0)
            return audit.delivered_fonts(stream)

        names = sorted(audit.EXTRA)
        self.assertEqual(read(names), dict.fromkeys(names, FACE))
        for bad in (names[1:], names + names[:1]):
            with self.assertRaises(ValueError):
                read(bad)

    def test_exact_source_attachments_and_unchanged_program_bytes(self):
        bundle = {'immich-folder-watch.flatpak': b'bundle', 'build.json': b'build', 'SOURCE.txt': b'text'}
        portable = {audit.flatpak.PORTABLE + '.tar.gz': b'archive', 'SOURCE.txt': b'text'}
        files = {'rust-portable-x86_64': portable, 'rust-flatpak-x86_64': bundle}
        self.assertEqual(audit.current_linux(files.__getitem__), (b'archive', b'build', b'bundle'))
        for rows in files.values():
            for additions in ({'SOURCE.txt': b'different'}, {'other': b'file'}):
                with patch.dict(rows, additions), self.assertRaises(ValueError):
                    audit.current_linux(files.__getitem__)


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        self.record = dict(assetSha256=audit.sha(FACE), notice='original', source='upstream',
                           version='v1', copyright='Author', trademark=['Mark'], license='OFL-1.1')
        self.originals = {FONT: self.record}
        self.notices = {'original': b'original text'}
        self.manifest = dict(fonts=copy.deepcopy(self.originals), notices={'original': audit.sha(b'original text')})
        self.row = dict(name=FONT, SPDXID='SPDXRef-Font-Test.ttf', checksums=[audit.checksum(audit.sha(FACE))],
                        sourceInfo='upstream', versionInfo='v1', copyrightText='Author',
                        licenseConcluded='OFL-1.1', licenseDeclared='OFL-1.1')
        self.edge = dict(spdxElementId='editor', relationshipType='CONTAINS', relatedSpdxElement=self.row['SPDXID'])
        self.doc = dict(packages=[self.row], relationships=[self.edge])

    def check(self, doc=None, nested=None):
        audit.check_fonts(self.manifest, doc or self.doc, nested or self.notices,
                          self.originals, self.notices, 'editor')

    def test_each_font_is_required_once(self):
        self.check()
        for rows in ([], [self.row, self.row], [self.row, dict(self.row, name='Extra.otf')]):
            with self.subTest(rows=len(rows)), self.assertRaisesRegex(ValueError, 'Unexpected SPDX fonts'):
                self.check(dict(self.doc, packages=rows))
        self.manifest['fonts'].clear()
        with self.assertRaisesRegex(ValueError, 'metadata'):
            self.check(dict(self.doc, packages=[]))

    def test_rewritten_notice_and_manifest(self):
        self.manifest['notices']['original'] = audit.sha(b'forged')
        with self.assertRaisesRegex(ValueError, 'original notice'):
            self.check(nested={'original': b'forged'})

    def test_self_consistent_substitute_source_is_not_the_original(self):
        self.row['sourceInfo'] = self.manifest['fonts'][FONT]['source'] = 'another revision'
        with self.assertRaisesRegex(ValueError, 'metadata'):
            self.check()

    def test_each_spdx_field_and_edge(self):
        for field in set(self.row) - {'name'}:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'source differs'):
                self.check(dict(self.doc, packages=[dict(self.row, **{field: 'wrong'})]))
        for edges in ([], [self.edge, self.edge], [dict(self.edge, spdxElementId='worker')],
                      [dict(self.edge, relationshipType='DEPENDS_ON')]):
            with self.subTest(edges=edges), self.assertRaisesRegex(ValueError, 'font owner'):
                self.check(dict(self.doc, relationships=edges))

    def test_installer_reference_and_cabinet_files(self):
        result = dict(spdxSha256='a'*64, namespace='namespace')
        installed = {name: dict(directory='bin', sha256='b'*64, sha1='c'*40)
                     for name in (*audit.PROGRAMS[audit.WINDOWS], audit.NOTICE)}
        ref = dict(externalDocumentId='DocumentRef-Portable', checksum=audit.checksum(result['spdxSha256']),
                   spdxDocument=result['namespace'])
        root = dict(spdxElementId='SPDXRef-Installer', relationshipType='GENERATED_FROM',
                    relatedSpdxElement='DocumentRef-Portable:SPDXRef-PortablePackage')
        files = [dict(fileName='./bin/' + name, SPDXID=name, checksums=audit.msi.checksums('b'*64, 'c'*40))
                 for name in installed]
        edges = [root] + [dict(root, relationshipType='CONTAINS', relatedSpdxElement=n) for n in installed]
        doc = dict(externalDocumentRefs=[ref], files=files, relationships=edges)
        audit.check_companion(doc, result, installed)
        for bad in (dict(doc, externalDocumentRefs=[dict(ref, spdxDocument='other')]),
                    dict(doc, externalDocumentRefs=[dict(ref, checksum=audit.checksum('d'*64))]),
                    dict(doc, relationships=edges[1:]), dict(doc, relationships=edges[:-1]),
                    dict(doc, files=files[:-1]), dict(doc, files=[dict(files[0], checksums=[]), *files[1:]])):
            with self.assertRaisesRegex(ValueError, 'MSI'):
                audit.check_companion(bad, result, installed)


if __name__ == '__main__':
    unittest.main()
