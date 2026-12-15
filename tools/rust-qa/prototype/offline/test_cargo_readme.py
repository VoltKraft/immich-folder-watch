"""Small synthetic archives for the offline README comparison. No Cargo or network."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import cargo_readme as reader


KEY = 'trial v1.2.3'
TARGET = 'linux-x64'
ARCHIVE = 'a'*64
EXPRESSION = 'MIT OR Apache-2.0'
MIT = 'rust/audit/notices/accesskit-MIT'
APACHE = 'rust/audit/notices/unicode-bidi-LICENSE-APACHE'


def sample():
    manifest = f'[package]\nname="trial"\nversion="1.2.3"\nlicense="{EXPRESSION}"\n'.encode()
    files = {'Cargo.toml': manifest, 'Cargo.toml.orig': manifest, 'src/lib.rs': b'fn example() {}\n',
             'LICENSE-MIT': b'mit', 'LICENSE-APACHE': b'apache', 'README.md': b'# License\n\nMIT or Apache\n'}
    catalog = {reader.sha(data): (path, data) for path, data in [(MIT, b'mit'), (APACHE, b'apache')]}
    hashes = {p: reader.sha(b) for p, b in files.items()}
    row = dict(cargo=KEY, declared=EXPRESSION, selected='MIT', conclusion='NOASSERTION', ranges=1,
               archiveSha256=ARCHIVE, units={TARGET: {'desktop': []}})
    tree = dict(originalSha256=ARCHIVE, compilerTreeSha256=reader.sha(reader.canonical(hashes) + b'\n'),
                transformations=[], files=len(files))
    digest = hashes['README.md']
    source = dict(sha256=digest, ranges=[dict(start=0, bytes=len(files['README.md']), sha256=digest)],
                  observedSpdxLines=[])
    notices = {'crates/trial-1.2.3/'+path: hashes[path] for path in ('LICENSE-MIT', 'LICENSE-APACHE')}
    notices['source-notices/' + digest + '.txt'] = digest
    review = dict(compilerTree=tree, grants={}, conclusion='NOASSERTION', selected='MIT',
                  files={'README.md': source}, notices=notices)
    return files, row, review, catalog


class SourceReview(unittest.TestCase):
    def test_require_both_indexed_comments_and_the_original_readme(self):
        files, row, review, catalog = sample()
        comments = [b'// First reference\n', b'// Second reference\n']
        path = 'src/lib.rs'
        files[path] = b''.join(comments) + files[path]
        tree = review['compilerTree']
        tree['compilerTreeSha256'] = reader.sha(reader.canonical(
            {name: reader.sha(data) for name, data in files.items()}) + b'\n')
        spans = []
        for text in comments:
            digest = reader.sha(text)
            spans.append(dict(start=files[path].index(text), bytes=len(text), sha256=digest))
            review['notices']['source-notices/' + digest + '.txt'] = digest
        spec = dict(sha256=reader.sha(files[path]), ranges=spans)
        review['files'][path] = dict(spec, observedSpdxLines=[])
        credit = dict(archiveSha256=ARCHIVE, files={path: spec})
        row['ranges'] = 3
        with patch.object(reader, 'SEPARATE', set()), patch.object(reader, 'SHARED_MIT', reader.sha(b'mit')):
            self.assertEqual(reader.selection([row], {KEY: review}), {})
            selected = reader.selection([row], {KEY: review}, {KEY: credit})
            self.assertEqual(list(selected), [KEY])
        record, texts = reader.inspect(KEY, files, row, review, catalog, credit)
        self.assertEqual(record['readme'], review['files']['README.md']['ranges'][0])
        self.assertEqual(len(texts), 5)
        for text in comments:
            self.assertIn(text, texts.values())
        for changed in (None, dict(credit, archiveSha256='b'*64), dict(credit, files={'absent.rs': spec}),
                        dict(credit, files={path: dict(spec, ranges=spans[:1])})):
            with self.assertRaises(ValueError):
                reader.inspect(KEY, files, row, review, catalog, changed)
        with self.assertRaisesRegex(ValueError, 'packaged bytes'):
            reader.compare(TARGET, {k: v for k, v in texts.items() if v != comments[-1]},
                           {KEY: row}, {KEY: texts}, {})

    def test_require_the_crates_own_mit_file(self):
        files, row, review, catalog = sample()
        with patch.object(reader, 'SEPARATE', set()), patch.object(reader, 'SHARED_MIT', reader.sha(b'mit')):
            self.assertEqual(list(reader.selection([row], {KEY: review})), [KEY])
            with self.assertRaisesRegex(ValueError, 'additional manifest'):
                reader.selection([row, row], {KEY: review})
            review['notices']['repository/extra-MIT'] = review['notices'].pop('crates/trial-1.2.3/LICENSE-MIT')
            self.assertEqual(reader.selection([row], {KEY: review}), {})

    def test_check_archive_registry_version_and_both_declarations(self):
        files, _, _, _ = sample()
        entry = dict(name='trial', version='1.2.3', checksum=ARCHIVE, source=reader.native.REGISTRY)
        reader.check_lock(KEY, ARCHIVE, [entry])
        for rows in ([], [entry, entry], [dict(entry, checksum='b'*64)], [dict(entry, source='local')],
                     [dict(entry, version='1.2.4')]):
            with self.assertRaises(ValueError):
                reader.check_lock(KEY, ARCHIVE, rows)
        for path in ('Cargo.toml', 'Cargo.toml.orig'):
            for changed in (b'MIT', b'Apache-2.0 OR MIT', b'MIT AND Apache-2.0'):
                with self.subTest(path=path, changed=changed), self.assertRaises(ValueError):
                    reader.declarations(KEY, {**files, path: files[path].replace(EXPRESSION.encode(), changed)}, EXPRESSION)

    def test_detect_changed_uncited_source_or_scope(self):
        files, row, review, catalog = sample()
        record, texts = reader.inspect(KEY, files, row, review, catalog)
        self.assertEqual(record['conclusion'], 'NOASSERTION')
        self.assertEqual(len(texts), 3)
        for name in files:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'compiler tree'):
                reader.inspect(KEY, {**files, name: files[name]+b' '}, row, review, catalog)
        for attr, change in [('conclusion', 'MIT'), ('selected', 'Apache-2.0'), ('grants', {'protocol': {}})]:
            with self.assertRaises(ValueError):
                reader.inspect(KEY, files, row, dict(review, **{attr: change}), catalog)
        changed = deepcopy(review)
        changed['files']['README.md']['ranges'][0]['start'] += 1
        with self.assertRaisesRegex(ValueError, 'source attribution'):
            reader.inspect(KEY, files, row, changed, catalog)
        with self.assertRaisesRegex(ValueError, 'license file'):
            reader.inspect(KEY, files, row, review, {**catalog, reader.sha(b'mit'): (MIT, b'mit\n')})

    def test_reject_different_unit_or_target(self):
        rows = {str(i): dict(manifestRowSha256='f'*64, units={TARGET: {'worker': [i]}}) for i in range(16)}
        pins = ''.join(key + '  ' + 'f'*64 + '\n' for key in sorted(rows))
        roles = reader.canonical({key: r['units'] for key, r in rows.items()})
        with patch.object(reader, 'ROWS', reader.sha(pins.encode())), patch.object(reader, 'ROLES', reader.sha(roles)):
            reader.verify_scope(rows)
            with self.assertRaisesRegex(ValueError, 'manifest rows'):
                reader.verify_scope(rows, {KEY: {}})
            rows['1']['units'][TARGET]['worker'].append(17)
            with self.assertRaisesRegex(ValueError, 'compiler programs'):
                reader.verify_scope(rows)
            del rows['1']
            with self.assertRaisesRegex(ValueError, 'manifest rows'):
                reader.verify_scope(rows)

    def test_search_all_members_and_report_new_credit(self):
        files, row, review, catalog = sample()
        _, texts = reader.inspect(KEY, files, row, review, catalog)
        block = b'// Example source\n'
        digest = reader.sha(block)
        payload = dict(texts, supplement=b'Header\n'+block)
        result = reader.compare(TARGET, payload, {KEY: row}, {KEY: texts}, {digest: block})
        self.assertEqual(result, dict(noticeOccurrences=3, otherSourceMatches={digest: ['supplement']}))
        for path in texts:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'packaged bytes'):
                reader.compare(TARGET, {**payload, path: b'wrong'}, {KEY: row}, {KEY: texts}, {})


if __name__ == '__main__':
    unittest.main()
