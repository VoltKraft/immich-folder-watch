"""Exercise MSI metadata that a matching archive checksum alone cannot verify."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid
import zipfile

import inventory
import process_guard
from test_process_guard import codegen, image


class InstallerInventory(unittest.TestCase):
    def test_spdx_creator_tracks_paired_generator_revision(self):
        facts = dict(revision='a'*40)
        tool = 'Tool: immich-folder-watch-portable-sbom'
        self.assertEqual(inventory.spdx_creator(facts, dict(creators=[tool])), 'Tool: IFW MSI inventory')
        current = dict(creators=[tool + '-' + facts['revision']])
        self.assertEqual(inventory.spdx_creator(facts, current), 'Tool: IFW-MSI-inventory-' + facts['revision'])
        with self.assertRaisesRegex(ValueError, 'Different portable SPDX tool revision'):
            inventory.spdx_creator(dict(revision='b'*40), current)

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
        portable = json.dumps(dict(creationInfo=dict(created='2000-01-01T00:00:00Z',
                                                     creators=['Tool: immich-folder-watch-portable-sbom']),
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
        self.assertEqual(doc['packages'][1]['SPDXID'], 'SPDXRef-WiXSource')
        self.assertEqual(doc['packages'][1]['licenseConcluded'], 'NOASSERTION')
        self.assertTrue(all(f['licenseConcluded'] == 'NOASSERTION' for f in doc['files']))


class ProcessGuardInventory(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name)
        self.msi, self.receipt, self.portable, self.output = [
            root/name for name in ('prototype.msi', 'build.json', 'payload.zip', 'companion.zip')]
        self.compiler = root/'message-resource/compiler.json'
        self.compiler.parent.mkdir()
        revision = 'e'*40
        self.msi.write_bytes(b'installer')
        self.portable.write_bytes(b'archive')
        self.image = bytes(image(0x8664))
        self.sources = {'process_guard.rs': process_guard.SOURCE.read_bytes(),
                        'Messages.mc': (inventory.ROOT / inventory.MESSAGE_SOURCE).read_bytes(),
                        'process_guard.py': Path(process_guard.__file__).read_bytes(),
                        'README.md': (inventory.ROOT / 'README.md').read_bytes(),
                        'prototype.md': b'See [project](../project.md).\n',
                        'LICENSE': (inventory.ROOT / 'LICENSE').read_bytes()}
        digest = inventory.sha(self.image)
        self.enterContext(patch.object(process_guard, 'SDK_BUILDER', inventory.sha(self.sources['process_guard.py'])))
        self.guard = process_guard.receipt_for('x64', revision, digest, digest, codegen(process_guard.TARGETS['x64']),
                                               process_guard.LIBRARIES['x64'])
        message = inventory.sha(b'message resource')
        source = dict(sha256=inventory.sha(self.sources['Messages.mc']), path=inventory.MESSAGE_SOURCE)
        self.compiler.write_text(json.dumps(dict(revision=revision, target=self.guard['target'], source=source,
                                                 dll=dict(sha256=message))))
        self.installed = {name: name.encode() for name in inventory.build.FILES}
        self.installed['LICENSE'] = self.sources['LICENSE']
        self.installed['README.md'] = (f'See [project](https://github.com/VoltKraft/immich-folder-watch/blob/'
                                      f'{revision}/docs/project.md).\n').encode()
        self.installed['REVISION.txt'] = (revision+'\n').encode()
        self.installed[inventory.MESSAGE] = b'message resource'
        self.installed['SHA256SUMS'] = self.checksums(self.installed)
        self.recipe = dict(revision=revision, architecture='x64', target=self.guard['target'], version='0.2.2000',
                           processGuard=self.guard, archiveSha256=inventory.build.digest(self.portable),
                           productCode='{5B6E62DE-02B0-4805-A943-18C13821C33F}', upgradeCode=str(inventory.build.FAMILY),
                           packageCode='{71F5F98A-51FB-4725-9D91-57595DD203D5}',
                           eventMessages=dict(sha256=message, compilerSha256=inventory.build.digest(self.compiler)))
        self.actions = [
            dict(Action='ObservePrototype', Type='1', Source='IfwProcessGuard', Target='IfwObserveProcesses', ExtendedType=''),
            dict(Action='RefuseActivePrototype', Type='19', Source='', ExtendedType='',
                 Target='Quit the Rust prototype in every session before changing this installation.')]
        self.sequence = [dict(Action=name, Sequence=str(index), Condition='') for index, name in zip(
            (1398, 1399, 1400, 1500, 1501, 6600),
            ('ObservePrototype', 'RefuseActivePrototype', 'InstallValidate', 'InstallInitialize',
             'RemoveExistingProducts', 'InstallFinalize'), strict=True)]
        self.sequence[0]['Condition'] = 'Installed OR WIX_UPGRADE_DETECTED'
        self.sequence[1]['Condition'] = '(Installed OR WIX_UPGRADE_DETECTED) AND IfwPrototypeOpen'
        self.streams = b'Binary.IfwProcessGuard\nprototype.cab\n\x05SummaryInformation\n'
        self.binary = [dict(Name='IfwProcessGuard', Data='Binary.IfwProcessGuard')]
        self.ui_sequence = [dict(Action='FindRelatedProducts', Sequence='25', Condition=''),
                            dict(Action='LaunchConditions', Sequence='100', Condition='')]
        self.sequence.extend(row.copy() for row in self.ui_sequence)
        self.ui_sequence.append(dict(Action='ExecuteAction', Sequence='1300', Condition=''))
        self.launch = [dict(Condition='NOT WIX_DOWNGRADE_DETECTED'),
                       dict(Condition='Installed OR NOT IFW_OTHER_ARCH')]
        family = inventory.build.FAMILY
        other = uuid.uuid5(family, 'experimental arm64')
        self.upgrades = [
            dict(UpgradeCode=str(family), VersionMin='', VersionMax=self.recipe['version'], Language='1033',
                 Attributes='1', Remove='', ActionProperty='WIX_UPGRADE_DETECTED'),
            dict(UpgradeCode=str(family), VersionMin=self.recipe['version'], VersionMax='', Language='1033',
                 Attributes='2', Remove='', ActionProperty='WIX_DOWNGRADE_DETECTED'),
            dict(UpgradeCode=str(other), VersionMin='0.0.0', VersionMax='', Language='',
                 Attributes='258', Remove='', ActionProperty='IFW_OTHER_ARCH')]
        self.properties = [dict(Property='SecureCustomProperties',
                                Value='IFW_OTHER_ARCH;WIX_DOWNGRADE_DETECTED;WIX_UPGRADE_DETECTED'),
                           dict(Property='ProductLanguage', Value='1033'),
                           dict(Property='MSIRESTARTMANAGERCONTROL', Value='DisableShutdown')]

    def checksums(self, files):
        return ''.join(f'{inventory.sha(files[name])}  {name}\n' for name in
                       sorted(inventory.build.FILES - {'SHA256SUMS'})).encode()

    def table(self, msi, name, cwd=None):
        if name == 'Binary':
            directory = Path(cwd)/'Binary'
            directory.mkdir()
            (directory/'Binary.IfwProcessGuard').write_bytes(self.image)
            return self.binary
        if name == 'Property':
            return self.properties + [dict(Property=key, Value=self.recipe[field]) for key, field in (
                ('ProductVersion', 'version'), ('ProductCode', 'productCode'), ('UpgradeCode', 'upgradeCode'))]
        return {'CustomAction': self.actions, 'InstallExecuteSequence': self.sequence, 'Upgrade': self.upgrades,
                'InstallUISequence': self.ui_sequence, 'LaunchCondition': self.launch}[name]

    def external(self, args, **kwargs):
        if args[:2] == ['git', 'show']:
            revision, path = args[2].split(':', 1)
            self.assertEqual(revision, self.recipe['revision'])
            self.assertIn(path, ('README.md', 'LICENSE', inventory.MESSAGE_SOURCE, inventory.GUIDE_SOURCE,
                                 'tools/rust-qa/prototype/msi/process_guard.rs',
                                 'tools/rust-qa/prototype/msi/process_guard.py'))
            return self.sources[Path(path).name]
        self.assertEqual(args[0], 'msiinfo')
        return dict(streams=self.streams, tables=b'InstallUISequence\nInstallExecuteSequence\n',
                    suminfo='Template: x64;1033\nRevision number: '+self.recipe['packageCode'])[args[1]]

    def run_inventory(self):
        digest = inventory.build.digest(self.msi)
        self.receipt.write_text(json.dumps(dict(self.recipe, sha256=digest, repeatedSha256=digest)))
        portable = json.dumps(dict(creationInfo=dict(created='2000-01-01T00:00:00Z',
                                                     creators=['Tool: immich-folder-watch-portable-sbom']),
                                   documentDescribes=['SPDXRef-PortablePackage'],
                                   documentNamespace='https://example.invalid/portable')).encode()
        files = {name: dict(sha1=inventory.spdx_sha1(data), sha256=inventory.sha(data),
                            directory='[CommonFiles64Folder]/Immich Folder Watch', cabinetId=name)
                 for name, data in self.installed.items()}
        with patch.object(inventory, 'table', side_effect=self.table), \
                patch.object(inventory.subprocess, 'check_output', side_effect=self.external), \
                patch.object(inventory, 'windows_recipe', return_value=self.recipe) as recipe, \
                patch.object(inventory, 'cabinet_files', return_value=files), \
                patch.object(inventory, 'portable_members', return_value=({}, portable)):
            inventory.main([str(p) for p in (self.msi, self.receipt, self.portable, self.output)]
                           + ['--event-compiler', str(self.compiler), '--process-guard'])
            recipe.assert_called_once_with(self.portable.parent, 'x64', self.recipe['revision'], self.guard, private=False)

    def test_product_requires_the_source_compiler_creator(self):
        from wix_sdk_bind import CREATOR
        self.recipe['sourceBinder'] = {'creator': CREATOR}
        summary = self.external(['msiinfo', 'suminfo'])
        with patch.object(inventory, 'windows_recipe', return_value=self.recipe) as recipe, \
                patch.object(inventory, 'table', side_effect=self.table), \
                patch.object(inventory.subprocess, 'check_output') as read:
            args = (self.msi, self.recipe, self.portable, self.compiler)
            for other in ('', 'WiX Toolset (6.0.2.0)'):
                read.return_value = summary + '\nApplication: ' + other
                with self.assertRaisesRegex(ValueError, 'creator'):
                    inventory.verify_candidate(*args)
            read.side_effect = [summary + '\nApplication: ' + CREATOR, self.external(['msiinfo', 'tables'])]
            with patch('validation_readback.check_database') as verify:
                inventory.verify_candidate(*args)
                verify.assert_called_once_with(self.msi, 'x64')
            recipe.assert_called_with(self.portable.parent, 'x64', self.recipe['revision'], self.guard, private=True)

    def test_guard_dll_receipt_and_source_inventory(self):
        self.run_inventory()
        with zipfile.ZipFile(self.output) as companion:
            for name in ('process_guard.rs', 'process_guard.py'):
                self.assertEqual(companion.read('project/'+name), self.sources[name])
            self.assertEqual(json.loads(companion.read('project/process-guard.json')), self.guard)
            self.assertFalse(any(name.startswith('wix/') for name in companion.namelist()))
            report = json.loads(companion.read('inventory.json'))['installerAction']
            self.assertEqual(report['entryPoints'], ['IfwObserveProcesses'])
            self.assertEqual(report['sha256'], self.guard['sha256'])
            doc = json.loads(companion.read('installer.spdx.json'))
        self.assertEqual(len(doc['packages']), 1)
        guard = [row for row in doc['files'] if 'guard' in row['fileName'].lower()]
        self.assertEqual(len(guard), 4)
        self.assertEqual({f['licenseConcluded'] for f in guard}, {'AGPL-3.0-only'})
        contained = {r['relatedSpdxElement'] for r in doc['relationships'] if r['relationshipType'] == 'CONTAINS'}
        self.assertEqual([f['fileName'] for f in guard if f['SPDXID'] in contained], ['./Binary.IfwProcessGuard'])
        hashes = sorted(inventory.spdx_sha1(data) for data in (*self.installed.values(), self.image))
        self.assertEqual(doc['packages'][0]['packageVerificationCode']['packageVerificationCodeValue'],
                         inventory.spdx_sha1(''.join(hashes).encode()))

    def test_project_license_is_distinct_from_the_license_documents_copying_permission(self):
        with patch.dict(inventory.MESSAGE_IMAGES, x64=inventory.sha(self.installed[inventory.MESSAGE])):
            self.run_inventory()
        with zipfile.ZipFile(self.output) as companion:
            doc = json.loads(companion.read('installer.spdx.json'))
            evidence = json.loads(companion.read('inventory.json'))['projectLicenseEvidence']
        self.assertEqual(evidence['revision'], self.recipe['revision'])
        self.assertEqual(evidence['declarationPath'], 'README.md')
        self.assertEqual(evidence['readmeSha256'], inventory.sha(self.sources['README.md']))
        self.assertEqual(evidence['licenseSha256'], inventory.sha(self.installed['LICENSE']))
        self.assertEqual(evidence['messageSourceSha256'], inventory.sha(self.sources['Messages.mc']))
        self.assertIs(evidence['reviewedResource'], True)
        self.assertEqual(doc['packages'][0]['licenseConcluded'], 'NOASSERTION')
        self.assertEqual(doc['packages'][0]['licenseDeclared'], 'NOASSERTION')
        self.assertEqual(evidence['guideSourceSha256'], inventory.sha(self.sources['prototype.md']))
        self.assertEqual(evidence['documentSha256'], {n: inventory.sha(self.installed[n])
                                                      for n in ('LICENSE', 'README.md', 'REVISION.txt', 'SHA256SUMS')})
        grant, = doc['hasExtractedLicensingInfos']
        self.assertEqual(grant['licenseId'], 'LicenseRef-FSF-Verbatim')
        self.assertEqual(grant['extractedText'], '\n'.join(self.sources['LICENSE'].decode().splitlines()[4:6]))
        self.assertEqual(sum(f['licenseConcluded'] == 'NOASSERTION' for f in doc['files']), 7)
        for item in doc['files']:
            name = Path(item['fileName']).name
            if name in (inventory.MESSAGE, 'Messages.mc', 'README.md') or 'guard' in name.lower():
                self.assertEqual(item['licenseConcluded'], 'AGPL-3.0-only')
                self.assertIn(self.recipe['revision'], item['licenseComments'])
            elif name == 'LICENSE':
                self.assertEqual(item['licenseConcluded'], grant['licenseId'])
                self.assertIn('2007 Free Software Foundation', item['copyrightText'])
            elif name in ('REVISION.txt', 'SHA256SUMS'):
                self.assertEqual(item['licenseConcluded'], 'NONE')
            else:
                self.assertEqual(item['licenseConcluded'], 'NOASSERTION', name)
        self.assertRegex(doc['documentNamespace'], r'-[a-f0-9]{64}-[a-f0-9]{64}$')

    def test_document_names_and_matching_archive_digests_are_insufficient(self):
        for name in ('README.md', 'REVISION.txt', 'SHA256SUMS'):
            with self.subTest(name=name), patch.dict(self.installed, {name: self.installed[name] + b'new text'}):
                if name != 'SHA256SUMS':
                    self.installed['SHA256SUMS'] = self.checksums(self.installed)
                with self.assertRaisesRegex(ValueError, 'Unexpected installed document '+name):
                    self.run_inventory()
        self.assertFalse(self.output.exists())

    def test_unreviewed_dll_does_not_inherit_the_message_source_license(self):
        self.run_inventory()
        with zipfile.ZipFile(self.output) as companion:
            doc = json.loads(companion.read('installer.spdx.json'))
            evidence = json.loads(companion.read('inventory.json'))['projectLicenseEvidence']
        self.assertIs(evidence['reviewedResource'], False)
        labels = {Path(row['fileName']).name: row['licenseConcluded'] for row in doc['files']}
        self.assertEqual(labels['Messages.mc'], 'AGPL-3.0-only')
        self.assertEqual(labels[inventory.MESSAGE], 'NOASSERTION')

    def test_missing_or_changed_project_declaration_and_license_require_review(self):
        for collection, name, data in [(self.sources, 'README.md', b'## License\nAGPL-3.0-or-later'),
                                       (self.sources, 'LICENSE', b'other license'),
                                       (self.installed, 'LICENSE', b'changed text')]:
            with self.subTest(name=name), patch.dict(collection, {name: data}), \
                    self.assertRaisesRegex(ValueError, 'requires review'):
                self.run_inventory()
        self.assertFalse(self.output.exists())

    def test_each_architecture_requires_its_own_resource_and_exact_source(self):
        with patch.object(inventory.subprocess, 'check_output', side_effect=self.external):
            for arch, image in inventory.MESSAGE_IMAGES.items():
                facts = dict(self.recipe, architecture=arch, target=process_guard.TARGETS[arch])
                compiler = json.loads(self.compiler.read_bytes())
                compiler['target'] = facts['target']
                payload = self.installed.copy()
                if arch == 'arm64':
                    payload['README.md'] += (b'\n## Experimental ARM64 build\n\nOnly package creation is required on ARM64. '
                                             b'Native runtime behavior remains unqualified.\n')
                    payload['SHA256SUMS'] = self.checksums(payload)
                files = {name: dict(sha256=inventory.sha(data)) for name, data in payload.items()}
                with self.assertRaisesRegex(ValueError, 'Unexpected installed document README.md'):
                    inventory.portable_documents(facts['revision'], 'x64' if arch == 'arm64' else 'arm64', files)
                for other, digest in inventory.MESSAGE_IMAGES.items():
                    compiler['dll']['sha256'] = digest
                    files[inventory.MESSAGE]['sha256'] = digest
                    evidence = inventory.project_evidence(facts, files, compiler)
                    self.assertEqual(evidence['reviewedResource'], arch == other)
                    with patch.dict(compiler['source'], sha256='0'*64):
                        changed = inventory.project_evidence(facts, files, compiler)
                        self.assertFalse(changed['reviewedResource'] or changed['reviewedSource'])
                    with patch.dict(compiler['source'], path='external/Messages.mc'), self.assertRaises(ValueError):
                        inventory.project_evidence(facts, files, compiler)

    def test_guard_registration_cannot_be_substituted(self):
        for field, value in [('Type', '65'), ('Type', '3073'), ('ExtendedType', '1'),
                             ('Source', 'Wix4UtilCA_X64'), ('Target', 'AnotherExport')]:
            with self.subTest(field=field, value=value), patch.dict(self.actions[0], {field: value}), \
                    self.assertRaises(ValueError):
                self.run_inventory()
        with patch.dict(self.actions[1], Target='Quit first.'), self.assertRaises(ValueError):
            self.run_inventory()
        for extra in [dict(self.actions[0], Action='Other'), dict(self.actions[1], Action='AnotherError')]:
            with patch.object(self, 'actions', self.actions+[extra]), self.assertRaises(ValueError):
                self.run_inventory()
        with patch.object(self, 'streams', self.streams+b'Binary.Wix4UtilCA_X64\n'), self.assertRaises(ValueError):
            self.run_inventory()
        with patch.object(self, 'binary', self.binary*2), self.assertRaises(ValueError):
            self.run_inventory()

    def test_guard_conditions_and_transaction_order(self):
        for index, field, value in [(0, 'Condition', 'Installed'), (1, 'Condition', 'IfwPrototypeOpen'),
                                    (0, 'Sequence', '1399'), (1, 'Sequence', '1400'), (4, 'Sequence', '6601')]:
            with self.subTest(index=index, field=field), patch.dict(self.sequence[index], {field: value}), \
                    self.assertRaises(ValueError):
                self.run_inventory()
        self.ui_sequence.append(self.sequence[0])
        with self.assertRaisesRegex(ValueError, 'additional process guard'):
            self.run_inventory()

    def test_silent_and_interactive_upgrades_detect_related_products_before_guard(self):
        for attribute in ('sequence', 'ui_sequence'):
            rows = getattr(self, attribute)
            for change in (None, dict(Condition='Installed'), dict(Sequence='-1'),
                           dict(Sequence='100'), dict(Sequence='1399')):
                changed = [r for r in rows if r['Action'] != 'FindRelatedProducts']
                if change:
                    changed.append(dict(self.ui_sequence[0], **change))
                with self.subTest(attribute=attribute, change=change), patch.object(self, attribute, changed), \
                        self.assertRaisesRegex(ValueError, 'FindRelatedProducts'):
                    self.run_inventory()
        with patch.dict(self.sequence[0], Sequence='20'), self.assertRaisesRegex(ValueError, 'FindRelatedProducts'):
            self.run_inventory()
        with patch.dict(self.ui_sequence[2], Sequence='90'), self.assertRaisesRegex(ValueError, 'ExecuteAction'):
            self.run_inventory()

    def test_ui_execution_and_upgrade_transaction_cannot_be_skipped(self):
        for action in ('ExecuteAction', 'InstallValidate', 'InstallInitialize',
                       'RemoveExistingProducts', 'InstallFinalize'):
            attribute = 'ui_sequence' if action == 'ExecuteAction' else 'sequence'
            rows = getattr(self, attribute)
            row, = [item for item in rows if item['Action'] == action]
            with self.subTest(action=action, change='conditional'), patch.dict(row, Condition='0'), \
                    self.assertRaisesRegex(ValueError, action):
                self.run_inventory()
            without = [item for item in rows if item['Action'] != action]
            with self.subTest(action=action, change='missing'), patch.object(self, attribute, without), \
                    self.assertRaisesRegex(ValueError, action):
                self.run_inventory()
        self.assertFalse(self.output.exists())

    def test_product_language_and_restart_manager_policy_must_be_explicit(self):
        for key, value in (('ProductLanguage', '1031'), ('MSIRESTARTMANAGERCONTROL', 'Disable')):
            others = [row for row in self.properties if row['Property'] != key]
            wrong = dict(Property=key, Value=value)
            for rows in (others, others + [wrong], [wrong] + self.properties):
                with self.subTest(key=key, rows=rows), patch.object(self, 'properties', rows), \
                        self.assertRaisesRegex(ValueError, f'{key}|Duplicate installer property'):
                    self.run_inventory()
        self.assertFalse(self.output.exists())

    def test_only_earlier_versions_of_own_family_are_removable(self):
        for index, field, value in [(0, 'UpgradeCode', self.upgrades[2]['UpgradeCode']),
                                    (0, 'VersionMin', '0.2.1'), (0, 'VersionMax', '0.2.1900'),
                                    (0, 'Language', '1031'), (0, 'Attributes', '2'),
                                    (0, 'Remove', 'SomeFeature'), (0, 'ActionProperty', 'ANOTHER_PROPERTY'),
                                    (1, 'Attributes', '1'), (2, 'Attributes', '256')]:
            with self.subTest(index=index, field=field), patch.dict(self.upgrades[index], {field: value}), \
                    self.assertRaisesRegex(ValueError, 'Upgrade families'):
                self.run_inventory()
        for rows in (self.upgrades[1:], self.upgrades + [self.upgrades[0]]):
            with patch.object(self, 'upgrades', rows), self.assertRaisesRegex(ValueError, 'Upgrade families'):
                self.run_inventory()
        with patch.dict(self.properties[0], Value='WIX_DOWNGRADE_DETECTED;IFW_OTHER_ARCH'), \
                self.assertRaisesRegex(ValueError, 'secure'):
            self.run_inventory()
        with patch.dict(self.launch[1], Condition='Installed'), self.assertRaisesRegex(ValueError, 'architecture'):
            self.run_inventory()
        self.properties.append(dict(Property='WIX_UPGRADE_DETECTED', Value='1'))
        with self.assertRaisesRegex(ValueError, 'secure'):
            self.run_inventory()

    def test_arm64_searches_its_own_family_and_only_detects_x64(self):
        x64, arm64 = self.upgrades[0]['UpgradeCode'], self.upgrades[2]['UpgradeCode']
        with patch.object(inventory, 'table', side_effect=self.table):
            with self.assertRaisesRegex(ValueError, 'Upgrade families'):
                inventory.guard_upgrade(self.msi, 'arm64', self.recipe['version'])
            for row, family in zip(self.upgrades, (arm64, arm64, x64), strict=True):
                row['UpgradeCode'] = family
            inventory.guard_upgrade(self.msi, 'arm64', self.recipe['version'])

    def test_original_sources_and_both_builds_must_agree(self):
        for field in ('sourceSha256', 'builderSha256', 'revision', 'architecture', 'sha256', 'repeatedSha256',
                      'export', 'property', 'target'):
            with self.subTest(field=field), patch.dict(self.guard, {field: 'wrong'}), self.assertRaises(ValueError):
                self.run_inventory()
        with patch.object(self, 'image', b'another embedded DLL'), self.assertRaises(ValueError):
            self.run_inventory()
        with patch.dict(self.sources, {'process_guard.rs': b'changed Git blob'}), self.assertRaisesRegex(
                ValueError, 'Different process guard source'):
            self.run_inventory()
        self.image = self.image.replace(b'IfwObserveProcesses', b'IfwObserveSomething')
        digest = inventory.sha(self.image)
        self.guard.update(sha256=digest, repeatedSha256=digest)
        with self.assertRaisesRegex(ValueError, 'guard export'):
            self.run_inventory()
        self.assertFalse(self.output.exists())

    def test_keep_historical_invocation_separate(self):
        old = ['old.msi', 'build.json', 'portable.zip', 'util.nupkg', 'wix.tar.gz', 'out.zip']
        with patch.object(inventory, 'inventory') as run, patch.object(inventory, 'write') as write:
            inventory.main(old)
            run.assert_called_once_with(*(Path(arg) for arg in old[:-1]), None, process_guard=False)
            write.assert_called_once_with(Path(old[-1]), run.return_value)
        for cli in (old+['--process-guard', '--event-compiler', 'compiler.json'],
                    old[:3]+[old[-1], '--process-guard'], old[:3]+[old[-1]]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                inventory.main(cli)
