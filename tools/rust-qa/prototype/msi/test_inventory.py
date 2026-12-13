"""Exercise MSI metadata that a matching archive checksum alone cannot verify."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import inventory
import process_guard
from test_process_guard import codegen, image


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
        self.sources = {'process_guard.rs': process_guard.SOURCE.read_bytes(), 'Messages.mc': b'messages',
                        'process_guard.py': Path(process_guard.__file__).read_bytes()}
        digest = inventory.sha(self.image)
        self.guard = process_guard.receipt_for('x64', revision, digest, digest, codegen(process_guard.TARGETS['x64']),
                                               process_guard.LIBRARIES['x64'])
        message = inventory.sha(b'message resource')
        self.compiler.write_text(json.dumps(dict(revision=revision, source=dict(sha256=inventory.sha(b'messages')),
                                                 dll=dict(sha256=message))))
        self.recipe = dict(revision=revision, architecture='x64', target=self.guard['target'], version='0.2.2000',
                           processGuard=self.guard, archiveSha256=inventory.build.digest(self.portable),
                           productCode='{5B6E62DE-02B0-4805-A943-18C13821C33F}', upgradeCode=str(inventory.build.FAMILY),
                           packageCode='{71F5F98A-51FB-4725-9D91-57595DD203D5}',
                           eventMessages=dict(sha256=message, compilerSha256=inventory.build.digest(self.compiler)))
        self.actions = [
            dict(Action='ObservePrototype', Type='1', Source='IfwProcessGuard', Target='IfwObserveProcesses', ExtendedType=''),
            dict(Action='RefuseActivePrototype', Type='19', Source='', ExtendedType='',
                 Target='Quit the Rust prototype in every session before changing this installation.')]
        self.sequence = [dict(Action=name, Sequence=str(index), Condition='') for index, name in enumerate(
            ('ObservePrototype', 'RefuseActivePrototype', 'InstallValidate', 'InstallInitialize',
             'RemoveExistingProducts', 'InstallFinalize'), 1)]
        self.sequence[0]['Condition'] = 'Installed OR WIX_UPGRADE_DETECTED'
        self.sequence[1]['Condition'] = '(Installed OR WIX_UPGRADE_DETECTED) AND IfwPrototypeOpen'
        self.streams = b'Binary.IfwProcessGuard\nprototype.cab\n\x05SummaryInformation\n'
        self.binary = [dict(Name='IfwProcessGuard', Data='Binary.IfwProcessGuard')]
        self.ui_sequence = []

    def table(self, msi, name, cwd=None):
        if name == 'Binary':
            directory = Path(cwd)/'Binary'
            directory.mkdir()
            (directory/'Binary.IfwProcessGuard').write_bytes(self.image)
            return self.binary
        if name == 'Property':
            return [dict(Property=key, Value=self.recipe[field]) for key, field in (
                ('ProductVersion', 'version'), ('ProductCode', 'productCode'), ('UpgradeCode', 'upgradeCode'))]
        return {'CustomAction': self.actions, 'InstallExecuteSequence': self.sequence,
                'InstallUISequence': self.ui_sequence}[name]

    def external(self, args, **kwargs):
        if args[:2] == ['git', 'show']:
            self.assertTrue(args[2].startswith(self.recipe['revision']+':tools/rust-qa/'))
            return self.sources[Path(args[2]).name]
        self.assertEqual(args[0], 'msiinfo')
        return dict(streams=self.streams, tables=b'InstallUISequence\nInstallExecuteSequence\n',
                    suminfo='Template: x64;1033\nRevision number: '+self.recipe['packageCode'])[args[1]]

    def run_inventory(self):
        digest = inventory.build.digest(self.msi)
        self.receipt.write_text(json.dumps(dict(self.recipe, sha256=digest, repeatedSha256=digest)))
        portable = json.dumps(dict(creationInfo=dict(created='2000-01-01T00:00:00Z'),
                                   documentDescribes=['SPDXRef-PortablePackage'],
                                   documentNamespace='https://example.invalid/portable')).encode()
        row = dict(sha1=inventory.spdx_sha1(b'message resource'), sha256=inventory.sha(b'message resource'),
                   directory='[CommonFiles64Folder]/Immich Folder Watch', cabinetId='EventMessages')
        with patch.object(inventory, 'table', side_effect=self.table), \
                patch.object(inventory.subprocess, 'check_output', side_effect=self.external), \
                patch.object(inventory, 'windows_recipe', return_value=self.recipe) as recipe, \
                patch.object(inventory, 'cabinet_files', return_value={inventory.MESSAGE: row}), \
                patch.object(inventory, 'portable_members', return_value=({}, portable)):
            inventory.main([str(p) for p in (self.msi, self.receipt, self.portable, self.output)]
                           + ['--event-compiler', str(self.compiler), '--process-guard'])
            recipe.assert_called_once_with(self.portable.parent, 'x64', self.recipe['revision'], self.guard)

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
        hashes = sorted(inventory.spdx_sha1(data) for data in (b'message resource', self.image))
        self.assertEqual(doc['packages'][0]['packageVerificationCode']['packageVerificationCodeValue'],
                         inventory.spdx_sha1(''.join(hashes).encode()))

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
                                    (0, 'Sequence', '2'), (1, 'Sequence', '4'), (4, 'Sequence', '7')]:
            with self.subTest(index=index, field=field), patch.dict(self.sequence[index], {field: value}), \
                    self.assertRaises(ValueError):
                self.run_inventory()
        self.ui_sequence.append(self.sequence[0])
        with self.assertRaisesRegex(ValueError, 'additional process guard'):
            self.run_inventory()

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
