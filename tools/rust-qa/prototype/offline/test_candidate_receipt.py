"""Synthetic original-download checks. No Actions account or package archive needed."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import candidate_receipt as receipt


REVISION = 'c' * 40


class OriginalDownloads(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.manifest = self.root / 'archive-list'
        self.workflow = self.enterContext(patch.object(receipt, "workflow", return_value=b""))
        self.runs = []
        lines = []
        for run in (1, 2):
            entries = []
            kinds = receipt.LINUX if run == 1 else receipt.WINDOWS - receipt.SUPPORT - {receipt.PROJECT}
            for index, kind in enumerate(sorted(kinds), run * 10):
                name = f'{kind}-{REVISION}'
                data = name.encode()
                digest = hashlib.sha256(data).hexdigest()
                (self.root / (name + '.zip')).write_bytes(data)
                lines.append(digest + '  ' + name + '.zip')
                entries.append(dict(id=index, name=name, digest='sha256:' + digest, size_in_bytes=len(data),
                                    workflow_run=dict(id=run, head_branch='rewrite/rust', head_sha=REVISION,
                                                      repository_id=receipt.REPOSITORY,
                                                      head_repository_id=receipt.REPOSITORY)))
            self.runs.append(dict(total_count=10, artifacts=entries))
        self.manifest.write_text('\n'.join(lines) + '\n')
        self.entry = self.runs[0]['artifacts'][0]

    def read(self):
        return receipt.verify(REVISION, self.manifest, self.root, self.runs)

    def test_current_listing_status_is_separate_from_historical_replay(self):
        for run in self.runs:
            for entry in run['artifacts']:
                entry['expired'] = False
        def current():
            return receipt.verify(REVISION, self.manifest, self.root, self.runs, require_unexpired=True)
        self.assertEqual(self.read(), current())
        for flag in (True, None, 0, 'false'):
            self.entry['expired'] = flag
            self.read()
            with self.assertRaisesRegex(ValueError, 'unexpired'):
                current()

    def test_receipt_is_independent_of_listing_order(self):
        first = self.read()
        self.runs.reverse()
        self.runs[1]['artifacts'].reverse()
        self.assertEqual(list(self.read().items()), list(first.items()))
        self.assertEqual(first[sorted(receipt.LINUX)[0]]['id'], 10)
        self.assertEqual(first['windows-x64-sources']['run'], 2)

    def test_two_new_support_archives_are_both_required_on_windows(self):
        self.workflow.return_value = b"name: windows-support-"
        rows = self.runs[1]
        for index, kind in enumerate(sorted(receipt.SUPPORT), 40):
            name = kind + '-' + REVISION
            data = name.encode()
            sha = hashlib.sha256(data).hexdigest()
            (self.root / (name + '.zip')).write_bytes(data)
            with self.manifest.open('a') as listing:
                listing.write(f'{sha}  {name}.zip\n')
            rows['artifacts'].append(dict(rows['artifacts'][0], id=index, name=name,
                                          size_in_bytes=len(data), digest='sha256:' + sha))
            rows['total_count'] += 1
            if index == 40:
                with self.assertRaises(ValueError):
                    self.read()
        self.assertEqual(len(self.read()), 22)
        self.assertFalse(receipt.complete([*map(str, range(20)), 'windows-support-other', 'windows-support-x64'], REVISION))
        self.workflow.return_value = b'name: windows-project-sources-'
        with self.assertRaisesRegex(ValueError, 'complete four-target'):
            self.read()

    def test_incomplete_current_runs_cannot_use_the_twenty_file_layout(self):
        self.workflow.return_value = b'name: windows-project-sources-'
        with self.assertRaisesRegex(ValueError, 'complete four-target'):
            self.read()
        self.assertFalse(receipt.complete(receipt.LINUX | (receipt.WINDOWS - {receipt.PROJECT}), REVISION))
        self.assertFalse(receipt.complete((receipt.LINUX | receipt.WINDOWS) - receipt.SUPPORT - {receipt.PROJECT},
                                          REVISION))

    def modern(self):
        self.workflow.return_value = b'name: windows-project-sources-'
        lines = []
        for run, kinds in zip(self.runs, (receipt.LINUX, receipt.WINDOWS)):
            template = run['artifacts'][0]
            rows = run['artifacts'] = []
            for kind in sorted(kinds):
                name = kind + '-' + REVISION
                data = name.encode()
                sha = hashlib.sha256(data).hexdigest()
                (self.root / (name + '.zip')).write_bytes(data)
                lines.append(f'{sha}  {name}.zip')
                rows.append(dict(template, id=len(lines), name=name, size_in_bytes=len(data),
                                 digest='sha256:' + sha, created_at='2026-12-01T10:00:00Z',
                                 expires_at='2026-12-14T10:00:00Z'))
                if kind == receipt.PROJECT or kind.startswith('rust-linux-inputs-'):
                    rows[-1].update(created_at='2026-12-01T09:00:00Z', expires_at='2026-12-15T09:00:00Z')
            run['total_count'] = len(rows)
        self.manifest.write_text('\n'.join(lines) + '\n')
        self.assertEqual(len(self.read()), 23)

    def test_project_must_cover_all_twelve_windows_listings(self):
        self.modern()
        rows = self.runs[1]['artifacts']
        self.assertFalse(receipt.complete((receipt.LINUX | receipt.WINDOWS) - {'windows-x64-sources'}, REVISION))
        self.assertFalse(receipt.complete(receipt.LINUX | (receipt.WINDOWS - {receipt.PROJECT}) | {'other'}, REVISION))
        for row in rows:
            if row['name'].startswith(receipt.PROJECT):
                continue
            for key, value in [('created_at', '2026-12-01T08:59:59Z'), ('expires_at', '2026-12-15T09:00:00Z'),
                               ('expires_at', '2026-12-01T10:00:00Z'), ('created_at', None), ('created_at', 'bad')]:
                with self.subTest(name=row['name'], key=key, value=value):
                    previous, row[key] = row[key], value
                    with self.assertRaises(ValueError):
                        self.read()
                    row[key] = previous

    def test_linux_programs_use_their_own_architecture_and_exclude_json_reports(self):
        self.modern()
        rows = {r['name'].removesuffix('-' + REVISION): r for r in self.runs[0]['artifacts']}
        for key in ('rust-immich-linux-x64', 'rust-gnome-flatpak', 'rust-gnome-portable'):
            rows[key]['expires_at'] = '2026-12-15T12:00:00Z'
        self.assertEqual(len(self.read()), 23)
        for arch in ('x86_64', 'aarch64-experimental'):
            source = rows['rust-linux-inputs-' + arch]
            source['created_at'] = '2026-12-01T10:00:00Z'
            self.read()
            source['created_at'] = '2026-12-01T10:00:00.001Z'
            with self.assertRaisesRegex(ValueError, 'Linux input'):
                self.read()
            source['created_at'] = '2026-12-01T09:00:00Z'
            for kind in (['rust-flatpak-' + arch, 'rust-portable-' + arch]
                         + (['desktop-consumer-linux-x64'] if arch == 'x86_64' else [])):
                row = rows[kind]
                for value in (source['expires_at'], '2026-12-16T00:00:00Z', None, '2026-12-14'):
                    with self.subTest(kind=kind, value=value):
                        old, row['expires_at'] = row['expires_at'], value
                        with self.assertRaises(ValueError):
                            self.read()
                        row['expires_at'] = old

    def test_reject_substitution_or_partial_listing(self):
        for row, changes in (
                (self.entry, dict(id=11, name='../escape-' + REVISION, size_in_bytes=0, digest='sha256:' + '0'*64)),
                (self.entry['workflow_run'], dict(head_sha='a'*40, head_branch='main', id=2, head_repository_id=1)),
                (self.runs[0], dict(total_count=11))):
            for key, changed in changes.items():
                with self.subTest(key=key):
                    original = row[key]
                    row[key] = changed
                    with self.assertRaises(ValueError):
                        self.read()
                    row[key] = original

    def test_archive_cannot_move_to_the_other_platform_build(self):
        left, right = (run['artifacts'] for run in self.runs)
        left[0], right[0] = right[0], left[0]
        left[0]['workflow_run']['id'], right[0]['workflow_run']['id'] = 1, 2
        with self.assertRaisesRegex(ValueError, 'separate runs'):
            self.read()

    def test_listing_cannot_override_independent_digest(self):
        path = self.root / (self.entry['name'] + '.zip')
        data = b'x' * self.entry['size_in_bytes']
        path.write_bytes(data)
        self.entry['digest'] = 'sha256:' + hashlib.sha256(data).hexdigest()
        with self.assertRaises(ValueError):
            self.read()


if __name__ == '__main__':
    unittest.main()
