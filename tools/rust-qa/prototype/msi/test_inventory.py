"""Exercise MSI metadata that a matching archive checksum alone cannot verify."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import inventory


class InstallerInventory(unittest.TestCase):
    def test_new_standalone_resource_is_bound_to_its_family_version_and_recipe(self):
        import build_event_update as update
        facts = dict(archiveSha256=update.ARCHIVE, version=update.VERSION,
                     productCode=inventory.build.guid('product 0.1.4'), upgradeCode=str(inventory.build.FAMILY),
                     baseBuilderSha256=update.BASE_FILES['build.py'], fileManifestSha256=update.BASE_FILES['Prototype.wxs'],
                     builderSha256=inventory.build.digest(Path(update.__file__)),
                     eventMessages=dict(templateSha256=update.BASE_FILES['NativeEventLog.wxs']))
        self.assertEqual(inventory.resource_pin(facts), update.RESOURCE)
        for field, wrong in [('version', '0.1.3'), ('productCode', inventory.build.guid('product 0.1.3')),
                             ('upgradeCode', str(inventory.build.SHIPPING_FAMILY)), ('archiveSha256', '0'*64),
                             ('baseBuilderSha256', '0'*64), ('builderSha256', '0'*64)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                inventory.resource_pin({**facts, field: wrong})

    def test_receipt_version_and_identity_must_come_from_the_installer(self):
        family = str(inventory.build.FAMILY)
        code = '{5B6E62DE-02B0-4805-A943-18C13821C33F}'
        facts = dict(version='0.1.3', productCode=code, upgradeCode=family)
        rows = [dict(Property=k, Value=v) for k, v in
                dict(ProductCode=code, ProductVersion='0.1.3', UpgradeCode=family).items()]
        with patch.object(inventory, 'table', return_value=rows):
            self.assertIn('ProgramFiles64Folder', inventory.product_directory(Path('private.msi'), facts))
            for key, wrong in [('version', '0.1.2'), ('productCode', family), ('upgradeCode', code)]:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'product identity'):
                    inventory.product_directory(Path('private.msi'), {**facts, key: wrong})

    def test_source_in_companion_is_excluded_from_installer_verification_code(self):
        raw, action, source = b'message image', b'custom action', b'message source'
        row = dict(sha1=inventory.spdx_sha1(raw), sha256=inventory.sha(raw),
                   directory='[CommonFiles64Folder]/Immich Folder Watch', cabinetId='EventMessages')
        portable = json.dumps(dict(creationInfo=dict(created='2000-01-01T00:00:00Z'),
                                   documentDescribes=['SPDXRef-PortablePackage'],
                                   documentNamespace='https://example.invalid/portable')).encode()
        doc = inventory.spdx_document(dict(version='0.1.3', sha256='0'*64), {inventory.MESSAGE: row},
                                      action, portable, source)
        contained = {r['relatedSpdxElement'] for r in doc['relationships'] if r['relationshipType'] == 'CONTAINS'}
        self.assertEqual(len(contained), 2)
        self.assertNotIn('SPDXRef-MessageSource', contained)
        codes = sorted(inventory.spdx_sha1(data) for data in (raw, action))
        verification = doc['packages'][0]['packageVerificationCode']['packageVerificationCodeValue']
        self.assertEqual(verification, inventory.spdx_sha1(''.join(codes).encode()))
        for file in doc['files']:
            self.assertEqual({c['algorithm'] for c in file['checksums']}, {'SHA1', 'SHA256'})
