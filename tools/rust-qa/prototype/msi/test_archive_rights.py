"""Portable controls for mixed notice treatments. No downloads or build products."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import archive_rights as rights


def packed(rows):
    buf = io.BytesIO()
    with ZipFile(buf, 'w') as archive:
        for name, value in rows.items():
            archive.writestr(name, value)
    return buf.getvalue()


class CreditTests(unittest.TestCase):
    def setUp(self):
        self.documents = rights.corpus.checkout()
        self.rows, self.parts = rights.classify(self.documents)

    def test_exact_coverage(self):
        self.assertEqual(len(self.rows), 20)
        self.assertEqual(len(self.parts), 213)
        self.assertEqual(sum(len(v['parts']) for k, v in self.rows.items() if k.endswith('.md')), 192)
        for choice in [{'MIT': [1, 1]}, {'MIT': []}, {'MIT': [1, 3]}]:
            with self.subTest(choice=choice), self.assertRaises(ValueError):
                rights.decisions(choice, [1])

    def test_unquoted_attribution_is_required(self):
        self.documents['data-supplement.md'] = self.documents['data-supplement.md'].replace(b'2024 World Wide Web Consortium', b'World Wide Web Consortium', 1)
        with self.assertRaisesRegex(ValueError, 'documents'):
            rights.classify(self.documents)

    def test_html_preserves_link_punctuation(self):
        raw = b'<p>A <a href="/">link</a>.</p><li>B&nbsp;C.</li>'
        self.assertEqual(rights.visible(raw), 'A link. B C.')

    def test_w3c_edition_mismatch(self):
        actual = self.parts['samples-8', 193].replace('•'.encode(), b' ')
        rights.w3c(actual + b'<h2>Versions</h2>', rights.W3C['w3c23'])
        with self.assertRaisesRegex(ValueError, 'W3C'):
            rights.w3c(actual + b'<h2>Versions</h2>', rights.W3C['w3c15'])

    def test_template_grant_distinct_from_software(self):
        text = self.parts['ports-followup', 41].replace(b' THE AUTHOR ', b' ISC ')
        with self.assertRaisesRegex(ValueError, 'license text'):
            rights.isc(text)
        publisher = rights.ISC_PERMISSION.encode() + b' ' + text
        body = rights.isc(publisher)
        files = {'one': self.parts['data-17', 306], 'two': self.parts['ports-followup', 224],
                 'free': self.parts['data-resolution', 386], 'partial': text[:200]}
        with rights.archive(packed(files)) as notices:
            copies = rights.template_copies(notices, body)
        self.assertEqual({name: list(entries) for name, entries in copies.items()},
                         {'singular': ['one'], 'plural': ['two'], '0BSD': ['free']})

    def test_reject_shortened_qualifiers(self):
        reference = self.parts['data-17', 147]
        rights.qualifiers(self.parts, reference)
        for start in [1190, 1701]:
            changed = self.parts.copy()
            changed['data-followup', start] = changed['data-followup', start][:400]
            with self.subTest(start=start), self.assertRaises(ValueError):
                rights.qualifiers(changed, reference)

    def test_transfer_requires_pinned_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'transfer.zip'
            p.write_bytes(packed({'archives/input.zip': b'archive'}))
            self.assertEqual(rights.original(p, 'input.zip', {'input.zip': rights.digest(b'archive')}), b'archive')
            with self.assertRaisesRegex(ValueError, 'transferred'):
                rights.original(p, 'input.zip', {'input.zip': rights.digest(b'other')})


class PayloadTests(unittest.TestCase):
    def test_check_files_independently_of_matching_package_hashes(self):
        revision = 'a' * 40
        folder = 'immich-folder-watch-windows-x64'
        members = {str(i): str(i).encode() for i in range(11)}
        portable = packed({folder + '/' + k: v for k, v in members.items()})
        message = dict(name='ImmichFolderWatchMessages.dll', sha256=rights.digest(b'message'))
        hashes = {k: rights.digest(data) for k, data in members.items()}
        facts = dict(architecture='x64', revision=revision, archiveSha256=rights.digest(portable),
                     sha256=rights.digest(b'msi'), repeatedSha256=rights.digest(b'msi'),
                     eventMessages=message, files=hashes)
        installed = {k: dict(sha256=value) for k, value in hashes.items()}
        installed[message['name']] = dict(sha256=message['sha256'])
        inventory = dict(revision=revision, portableSha256=facts['archiveSha256'],
                         installed=installed, msiSha256=facts['sha256'])
        with tempfile.TemporaryDirectory() as tmp:
            def check():
                companion = packed({'inventory.json': json.dumps(inventory)})
                product = packed({'companion.zip': companion, 'build.json': json.dumps(facts),
                                  'prototype.msi': b'msi'})
                items = {f'windows-payload-x64-{revision}.zip': packed({folder + '.zip': portable}),
                         f'private-rust-msi-x64-{revision}.zip': product}
                for name, data in items.items():
                    (Path(tmp) / name).write_bytes(data)
                pins = {k: rights.digest(v) for k, v in items.items()}
                return rights.payload(Path(tmp), revision, pins, 'x64')

            self.assertEqual(check(), (portable, inventory))
            installed[message['name']]['sha256'] = 'other'
            with self.assertRaisesRegex(ValueError, 'installed'):
                check()
            installed[message['name']]['sha256'] = message['sha256']
            installed['1']['sha256'] = hashes['1'] = rights.digest(b'changed')
            with self.assertRaisesRegex(ValueError, 'portable'):
                check()
