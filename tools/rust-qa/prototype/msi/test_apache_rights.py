"""Offline regression checks for whole Apache notices, credits, donors and attachments."""
from io import BytesIO
import re
import tarfile
import unittest
from unittest.mock import patch

import apache_rights as rights


def crate(*members):
    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as package:
        for path, data in members:
            info = tarfile.TarInfo(path)
            info.size = len(data)
            package.addfile(info, BytesIO(data))
    return buf.getvalue()


class ApacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = rights.ROOT / 'rust/audit/notices'
        cls.raw = rights.checked(cls.root / 'tower-0.5.3-finagle-LICENSE', rights.APACHE_SHA)
        cls.reference = rights.normalized(cls.raw)
        cls.core, appendix = cls.reference.split(' APPENDIX: ')
        cls.header = appendix.split(' ' + rights.FIELD + ' ')[1]

    def test_application(self):
        full = rights.describe(self.reference, self.reference)
        self.assertEqual(full['placeholder'], rights.FIELD)
        self.assertEqual(full['appendix'], 'square')
        self.assertNotIn('credit', full)
        curly = self.reference.replace('[', '{').replace(']', '}')
        self.assertEqual(rights.describe(curly, self.reference)['appendix'], 'curly')
        applied = 'Copyright 2024 One Copyright 2025 Two'
        for text, where in [(applied + ' ' + self.header + ' ' + self.core, 'before'),
                            (self.reference.replace(rights.FIELD, applied), 'after')]:
            row = rights.describe(text, self.reference)
            self.assertEqual((row['headerPosition'], row['credit']), (where, applied))

    def test_four_conditions_and_standalone_header(self):
        core = re.sub(r'\([abcd]\) ', '', self.core)
        credit = 'Copyright 2025 Contributor ' + self.header
        marked = rights.describe(core + ' ' + credit, self.reference)
        self.assertEqual(marked['terms'], 'four unlabelled conditions')
        single = rights.describe(rights.TITLE + credit, self.reference)
        self.assertEqual(single['terms'], 'header only')
        self.assertEqual(single['credit'], marked['credit'])
        for text in [core.replace('must give', 'may give'), self.reference + ' Other terms',
                     self.reference.replace('you may not use', 'you may use')]:
            with self.subTest(text=text[:40]), self.assertRaises(ValueError):
                rights.describe(text, self.reference)

    def test_same_template_cannot_substitute_credit_or_owner(self):
        path = rights.APACHE
        owner = 'example v1'
        applied = self.raw.replace(rights.FIELD.encode(), b'Copyright 2025 Contributor')
        other = 'crates/example-1/LICENSE'
        index = {path: dict(sha256=rights.APACHE_SHA, packages=[owner]),
                 other: dict(sha256=rights.digest(applied), packages=[owner])}

        def review(data, name):
            manifest = dict(packages={name: dict(notices=[path, other])},
                            notices={path: rights.APACHE_SHA, other: rights.digest(data)})
            return rights.records({path: self.raw, other: data}, manifest, 'x64', self.reference)

        with patch.dict(rights.INDEX, x64=rights.digest(rights.encode(index))):
            self.assertEqual(review(applied, owner)[other]['credit'], 'Copyright 2025 Contributor')
            with self.assertRaisesRegex(ValueError, 'assignments'):
                review(applied.replace(b'2025', b'2024'), owner)
            with self.assertRaisesRegex(ValueError, 'assignments'):
                review(applied, 'other v1')

    def test_donors_and_notice_files(self):
        original = ('example-1/LICENSE', self.raw)
        expected = {original[0]: rights.APACHE_SHA}

        def check(*members):
            raw = crate(*members)
            rights.check_crate(raw, dict(sha256=rights.digest(raw), members=expected))

        check(original)
        for members in [(), (original, original), (original, ('example-1/sub/Notice.md', b'credit')),
                        ((original[0], self.raw + b'\n'),)]:
            with self.assertRaises(ValueError):
                check(*members)

    def test_attachment_must_be_assigned_to_its_package(self):
        files, packages = {}, {}
        for package, (name, sha) in rights.COMPANIONS.items():
            path = rights.AUDIT + name
            files[path] = rights.checked(self.root / name, sha)
            packages[package] = dict(notices=[path])
        manifest = dict(packages=packages, notices={k: rights.digest(v) for k, v in files.items()})
        self.assertEqual(len(rights.companions(files, manifest)), 2)
        packages['ring v0.17.14']['notices'] = packages['tower v0.5.3']['notices']
        with self.assertRaisesRegex(ValueError, 'companion'):
            rights.companions(files, manifest)
