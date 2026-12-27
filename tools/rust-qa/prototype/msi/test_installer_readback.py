"""Synthetic comparisons for the installer-only import. No native tools or private archives."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch
import uuid

import installer_readback as reader
from installer_readback import digest, encode


class Readback(TestCase):
    def test_derive_product_and_package_from_the_reviewed_recipe(self):
        for arch, family in reader.candidate.FAMILIES.items():
            facts = dict(revision='a'*40, version='0.2.31', architecture=arch, upgradeCode=str(family))
            facts['productCode'] = '{' + str(uuid.uuid5(family, 'product ' + facts['revision'])).upper() + '}'
            facts['packageCode'] = '{' + str(uuid.uuid5(family, json.dumps(facts, sort_keys=True))).upper() + '}'
            facts.update(sha256='b'*64, repeatedSha256='b'*64)
            reader.identity(facts)
            for field in ('productCode', 'upgradeCode', 'packageCode', 'revision', 'version'):
                with self.subTest(arch=arch, field=field), self.assertRaisesRegex(ValueError, 'identifiers'):
                    reader.identity(facts | {field: 'other'})
            with self.assertRaisesRegex(ValueError, 'installer bytes'):
                reader.verify(b'inert', facts, {}, b'guard')

    def test_reject_unknown_streams_changes_to_the_fixed_tables_and_swapped_strings(self):
        streams = {k: b'' for k in (reader.CAB, reader.inventory.GUARD_STREAM, reader.msi_layout.SUMMARY,
                                   '!_StringPool', '!_StringData', '!File', '!MsiFileHash')}
        tables = {str(i): digest(b'table') for i in range(20)}
        streams.update({'!' + k: b'table' for k in tables})
        facts = dict(version='0.2.31', productCode='product', architecture='x64')
        ids = {str(i): i for i in range(3, 235)}
        normal = ids | {'<version>': 1, '<product>': 2}
        ids.update({'0.2.31': 1, 'product': 2})
        with patch.object(reader, 'TABLES', digest(encode(tables))), \
                patch.dict(reader.STRINGS, x64=digest(encode(normal))), \
                patch.object(reader.msi_layout, 'indexes', return_value=ids):
            reader.fixed(streams, facts)
            for change in ({'!3': b'other'}, {'Binary.Wix4UtilCA_X64': b'dll'}, {'!Other': b'table'}):
                with self.assertRaisesRegex(ValueError, 'tables'):
                    reader.fixed(streams | change, facts)
            ids['8'], ids['9'] = ids['9'], ids['8']
            with self.assertRaisesRegex(ValueError, 'string assignments'):
                reader.fixed(streams, facts)

    def test_validate_every_cabinet_size_identifier_and_compatibility_field(self):
        contents = {f'id{i}': bytes([i]) for i in range(12)}
        rows = [dict(File=k, FileSize='1', Sequence=str(i)) for i, k in enumerate(sorted(contents))]
        stable = [dict(File=row['File'], Sequence=row['Sequence']) for row in rows]
        hashes = [dict(File_=k, Options='0', **{f'HashPart{i}': value for i, value in
                       enumerate(reader.file_hash(raw), 1)}) for k, raw in contents.items()]
        with patch.object(reader, 'FILES', digest(encode(stable))):
            reader.files(rows, hashes, contents)
            for part in range(1, 5):
                with patch.dict(hashes[0], {f'HashPart{part}': 'other'}), self.assertRaisesRegex(ValueError, 'hash'):
                    reader.files(rows, hashes, contents)
            with self.assertRaisesRegex(ValueError, 'hash'):
                reader.files(rows, hashes + hashes[:1], contents)
            for key in ('Sequence', 'File', 'FileSize'):
                with patch.dict(rows[0], {key: '30'}), self.assertRaises(ValueError):
                    reader.files(rows, hashes, contents)
            with self.assertRaisesRegex(ValueError, 'lengths'):
                reader.files(rows, hashes, contents | {'id0': b'larger'})

    def test_detect_changed_companion_metadata_even_when_digests_are_intact(self):
        guard = b'guard'
        receipt = dict(builderSha256='builder', sourceSha256='source')
        facts = dict(processGuard=receipt, revision='a'*40)
        installed = {'app.exe': dict(size=1, sha256=digest(b'a'), sha1='sha1', cabinetId='app', directory='product')}
        action = dict(stream=reader.inventory.GUARD_STREAM, sha256=digest(guard), entryPoints=['observe'],
                      sourceCommit=facts['revision'], sourceSha256='source', builderSha256='builder',
                      license=reader.inventory.PROJECT_LICENSE, receiptSha256=digest(encode(receipt)))
        report = dict(installed=deepcopy(installed), installerAction=action)
        reader.compare(report, facts, installed, guard, ['observe'])
        for field, value in [('size', True), ('directory', 'elsewhere'), ('cabinetId', 'other'), ('sha1', 'other')]:
            with patch.dict(report['installed']['app.exe'], {field: value}), self.assertRaisesRegex(ValueError, 'cabinet'):
                reader.compare(report, facts, installed, guard, ['observe'])
        for key in action.copy():
            with patch.dict(action, {key: 'different'}), self.assertRaisesRegex(ValueError, 'action'):
                reader.compare(report, facts, installed, guard, ['observe'])
