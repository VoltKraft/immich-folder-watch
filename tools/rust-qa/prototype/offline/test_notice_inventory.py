"""Synthetic negative controls for four-target notice comparisons."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import notice_inventory as audit


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.text = audit.sha(b'license')
        self.path = 'source-notices/' + self.text + '.txt'
        self.hashes = {self.path: self.text}
        self.row = dict(notices=[self.path], sourceAttributions={'x': dict(ranges=[dict(sha256=self.text)])},
                        licenseDeclared='MIT', licenseConcluded=audit.UNKNOWN, reviewedTopLevelLicense='MIT',
                        compilerTree=dict(files=2), archiveSha256='a'*64, upstreamArchive='upstream', sourceInfo='crate')
        self.manifest = dict(packages={'example v1': self.row}, notices=self.hashes)
        self.package = dict(name='example', versionInfo='1', SPDXID='SPDXRef-Cargo-example', sourceInfo='crate',
                            licenseDeclared='MIT', licenseConcluded=audit.UNKNOWN, downloadLocation='upstream',
                            checksums=audit.msi.checksums('a'*64))

    def test_supply_list_refuses_mixed_revisions_and_changed_archive_bytes(self):
        revision = '0'*40
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'archives').mkdir()
            (root/'checks').mkdir()
            rows = {str(i): dict(run=1, id=i, archive=f'{i}-{revision}.zip', sha256=self.text) for i in range(20)}
            (root/'checks/archives.sha256').write_text(''.join(f"{self.text}  {r['archive']}\n" for r in rows.values()))
            verified = root/'verified.json'
            verified.write_text(json.dumps(rows))
            archive, used = audit.originals(verified, revision)
            path = root/'archives'/rows['0']['archive']
            path.write_bytes(b'license')
            self.assertEqual(archive('0'), path)
            self.assertEqual(used['0']['sha256'], self.text)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Different Actions archive'):
                archive('0')
            wrong, _ = audit.originals(verified, '1'*40)
            with self.assertRaisesRegex(ValueError, 'Different Actions archive'):
                wrong('0')
            rows.pop('9')
            verified.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, 'Actions list'):
                audit.originals(verified, revision)

    def test_match_exact_cargo_row_and_license(self):
        self.assertEqual(audit.cargo_rows(self.manifest, [self.package]), self.manifest['packages'])
        for changed in [[], [self.package]*2, [dict(self.package, licenseConcluded='MIT')],
                        [dict(self.package, sourceInfo='other')], [dict(self.package, checksums=[])]]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                audit.cargo_rows(self.manifest, changed)

    def test_reconstructed_tree_must_not_claim_the_upstream_archive(self):
        for field in [self.row, self.row['compilerTree']]:
            field['transformations' if field is not self.row else 'verifiedReconstruction'] = ['changed']
            with self.assertRaisesRegex(ValueError, 'modified source'):
                audit.cargo_rows(self.manifest, [self.package])
            audit.cargo_rows(self.manifest, [dict(self.package, checksums=[], downloadLocation=audit.UNKNOWN)])
            self.row.pop('verifiedReconstruction', None)

    def test_excerpt_bytes_and_protocol_text_are_bound_to_this_row(self):
        audit.check_texts('example', self.row, self.hashes)
        with self.assertRaisesRegex(ValueError, 'source excerpts'):
            audit.check_texts('example', self.row, {self.path: 'b'*64})
        grant = dict(protocolXml=['protocol.xml'], protocolGrants={'protocol.xml': dict(text='license')},
                     notices=['protocol.xml', 'license'])
        texts = {'protocol.xml': 'a'*64, 'license': self.text}
        audit.check_texts('protocol', grant, texts)
        grant['notices'].remove('license')
        with self.assertRaisesRegex(ValueError, 'protocol grant'):
            audit.check_texts('protocol', grant, texts)

    def test_only_target_selection_can_differ_in_shared_ring_rows(self):
        left = ({audit.RING: self.row}, self.hashes)
        right = copy.deepcopy(left)
        right[0][audit.RING]['ringTargetSelection'] = {'kind': 'arm'}
        self.assertEqual(audit.compare(left, right)['differences'], {audit.RING: ['ringTargetSelection']})
        worksheet = audit.worksheet(dict(first=left, second=right))
        self.assertEqual(len(set(worksheet[audit.RING]['manifestRowSha256'].values())), 2)
        right[0][audit.RING]['reviewedTopLevelLicense'] = 'other'
        with self.assertRaisesRegex(ValueError, 'shared row'):
            audit.compare(left, right)
        with self.assertRaisesRegex(ValueError, 'shared notice'):
            audit.compare(left, (left[0], {self.path: 'c'*64}))

    def test_ring_requires_correct_target_and_original_authors(self):
        rule = audit.fiat.provenance.source_notices
        build = b'build recipe'
        raw = {'build.rs': build, audit.fiat.FIAT: b'AUTHORS file'}
        row = dict(ringSourceInputs={'build.rs': audit.sha(build)}, ringTargetSelection={'generatedFrom': {}},
                   notices=[audit.AUTHORS])
        with patch.object(rule, 'ring_targets', return_value={'arm64': {'generatedFrom': {'a': 'b'}},
                                                              'x64': {'generatedFrom': {}}}), \
                patch.object(audit.fiat, 'metadata', return_value={'crateSha256': 'a'*64}), \
                patch.object(audit.fiat, 'notice_set', return_value={'attributedFiles': 1}):
            with self.assertRaisesRegex(ValueError, 'target-specific ring inputs'):
                audit.check_ring(raw, row, {}, {}, '0'*40, 'arm64')
            with self.assertRaisesRegex(ValueError, 'Fiat attribution'):
                audit.check_ring(raw, row, {audit.AUTHORS: b'different'}, {}, '0'*40, 'x64')


if __name__ == '__main__':
    unittest.main()
