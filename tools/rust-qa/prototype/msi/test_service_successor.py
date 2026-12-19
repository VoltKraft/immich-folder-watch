"""Contracts separating the original service transaction from WPF and ordinary private installs."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

import build
import build_service_update as service


class ServiceSuccessor(unittest.TestCase):
    def test_native_kit_requires_all_original_programs_and_spdx_bindings(self):
        with tempfile.TemporaryDirectory() as work:
            receipt = Path(work) / 'windows-package.json'
            notices = Path(work) / 'third-party-notices.zip'
            files = {name: hashlib.sha256(name.encode()).hexdigest() for name in build.FILES - {'SHA256SUMS'}}
            programs = {name: digest for name, digest in files.items() if name.endswith('.exe')}
            revision = 'a' * 40
            packages = [dict(name=name, checksums=[dict(algorithm='SHA256', checksumValue=digest)])
                        for name, digest in programs.items()]
            record = dict(revision=revision, packageSha256='b'*64, repeatSha256='b'*64,
                          comparison='two portable assemblies from one compiler pair', entries=files,
                          compilerInputs={key: dict(digest='sha256:' + 'c'*64) for key in ('desktop', 'worker')},
                          inventory=dict(boundPrograms=programs))
            def write(rows):
                data = json.dumps(dict(name='immich-folder-watch-windows-x64-' + revision, packages=rows)).encode()
                with zipfile.ZipFile(notices, 'w') as archive:
                    archive.writestr('portable.spdx.json', data)
                files[notices.name] = build.digest(notices)
                record['inventory']['sha256'] = hashlib.sha256(data).hexdigest()
                receipt.write_text(json.dumps(record))
            write(packages)
            self.assertEqual(service.service_package((receipt, build.digest(receipt))), record)
            service.verify_service_notices(notices, record)
            for rows in (packages[:-1], packages + packages[:1]):
                write(rows)
                with self.assertRaisesRegex(ValueError, 'different service successor'):
                    service.verify_service_notices(notices, record)
            for change in (dict(standardPackaging=False), dict(boundPrograms={}), dict(sha256='')):
                invalid = dict(record, inventory={**record['inventory'], **change})
                self.assertFalse(service.service_inventory(invalid))
            self.assertFalse(service.service_inventory(dict(record, compilerInputs={})))
            self.assertFalse(service.service_inventory(dict(record, entries={})))

    def test_selects_only_the_original_service_after_checking_the_machine_gate(self):
        with tempfile.TemporaryDirectory() as work:
            package = ET.parse(build.package_source(Path(work), build.SERVICE_WXS)).getroot()[0]
        ns = {'w': 'http://wixtoolset.org/schemas/v4/wxs'}
        upgrade, = package.findall('w:Upgrade/w:UpgradeVersion', ns)
        self.assertEqual(upgrade.attrib, dict(Minimum='1.6.3', Maximum='1.6.3', IncludeMinimum='yes',
                                              IncludeMaximum='yes', Property='IFW_SERVICE_163'))
        condition = package.find('w:Launch', ns).get('Condition')
        self.assertIn('IFW_SERVICE_163 = "{6763A86C-D420-4F63-8AF1-966E66548DEA}"', condition)
        self.assertIn('IFW_SERVICE_GATE AND IFW_SERVICE_NONCE = IFW_SERVICE_GATE', condition)
        search, = package.findall('w:Property[@Id="IFW_SERVICE_GATE"]/w:RegistrySearch', ns)
        self.assertEqual((search.get('Root'), search.get('Bitness'), search.get('Name')),
                         ('HKLM', 'always64', 'Nonce'))
        resets = [(r.get('Id'), r.get('Before'), r.get('Value'), r.get('Sequence'))
                  for r in package.findall('w:SetProperty', ns)]
        self.assertCountEqual(resets, [('IFW_SERVICE_GATE', 'AppSearch', '', 'both'),
                                       ('IFW_SERVICE_163', 'FindRelatedProducts', '', 'both')])
        remove, = package.findall('w:InstallExecuteSequence/w:RemoveExistingProducts', ns)
        self.assertEqual(remove.attrib, dict(After='InstallInitialize', Condition='IFW_SERVICE_163'))
        for action in package.findall('w:CustomAction', ns):
            self.assertEqual(set(action.attrib), {'Id', 'Error'})
        self.assertFalse(package.findall('.//w:RemoveFile', ns))

    def test_requires_independently_pinned_receipt_and_equal_archive_digests(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'windows-package.json'
            record = dict(revision='a'*40, packageSha256='b'*64, repeatSha256='b'*64,
                          inventory=dict(standardPackaging=True))
            path.write_text(json.dumps(record))
            pin = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(build.service_package((path, pin)), record)
            self.assertEqual(service.service_package((path, pin)), record)
            record['repeatSha256'] = 'f'*64
            path.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, 'pinned'):
                build.service_package((path, pin))
            with self.assertRaisesRegex(ValueError, 'repeated x64'):
                build.service_package((path, build.digest(path)))


if __name__ == '__main__':
    unittest.main()
