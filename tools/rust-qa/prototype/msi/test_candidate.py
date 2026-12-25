"""Private MSI checks on synthetic compiler inputs, including mixed-platform failures."""
import io
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid
import xml.etree.ElementTree as ET
import zipfile

import build
import candidate
import build_windows_launcher as starter
import inventory


REVISION = 'c' * 40


def pe(machine, *, messages=False):
    data = bytearray(1024)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 128)
    struct.pack_into('<4sHHI', data, 128, b'PE\0\0', machine, 1, 0)
    struct.pack_into('<HHH', data, 148, 240, 0x2000 if messages else 0, 0x20b)
    if messages:
        struct.pack_into('<II', data, 152 + 128, 4096, 512)
        struct.pack_into('<8sIIII', data, 152 + 240, b'.rsrc', 512, 4096, 512, 512)
        for level, identifier in enumerate((11, 1, 0x409)):
            child = 24 * (level + 1)
            struct.pack_into('<HHII', data, 512 + level * 24 + 12, 0, 1, identifier,
                             child | (0x80000000 if level < 2 else 0))
        struct.pack_into('<II', data, 512 + 72, 4096 + 88, 24)
        struct.pack_into('<IIIIHH4s', data, 512 + 88, 1, 1, 1, 16, 8, 0, b'%1\0\0')
    return bytes(data)


def synthetic_programs(test, arch):
    """The PE fixtures lack imports and real object maps. Exercise the ABI checks around both readers."""
    image = pe(candidate.windows_codegen.MACHINES[candidate.TARGETS[arch]])
    test.enterContext(patch.dict(starter.IMAGE_SHA256, {arch: inventory.sha(image)}))
    test.enterContext(patch.object(starter, 'inspect_image', return_value=starter.IMPORTS))
    validate = Mock()
    test.enterContext(patch.dict(sys.modules, gnullvm=SimpleNamespace(validate=validate)))
    return validate


def inputs(folder, arch, *, wrong_executable=False, gnu=False):
    target = candidate.TARGETS[arch]
    codegen = candidate.windows_codegen
    machine = codegen.MACHINES[target]
    linker = codegen.LINKERS[target]
    prefix = 'immich-folder-watch-windows-' + arch
    files = {'LICENSE': b'test', 'README.md': b'test', 'REVISION.txt': (REVISION + '\n').encode()}
    programs = {}
    for stem in build.EXES:
        executable = stem + '.exe'
        executable_machine = 0x8664 if wrong_executable and stem == build.EXES[-1] else machine
        files[executable] = pe(executable_machine)
        record = dict(revision=REVISION, target=target, codegen=dict(linkerSha256=linker))
        if gnu and executable != starter.BINARY:
            record = dict(revision=REVISION, target=candidate.APPLICATION_TARGETS[arch], gnullvm={},
                          compilerUnits=dict(binary=executable))
        if gnu and executable == starter.BINARY:
            from test_process_guard import codegen as compiler
            metadata = compiler(target)
            del metadata['windowsSdk'], metadata['vcToolsVersion']
            record.update(sourceSha256=starter.SOURCE_SHA256, entryPoint='ifw_start', imports=starter.IMPORTS,
                          codegen=metadata, generatedImportSha256=starter.named_imports.hashes(starter.IMPORTS),
                          importBuilderSha256=starter.sha(Path(starter.named_imports.__file__)))
        record['executableSha256' if stem == 'immich-folder-watch' else 'sha256'] = inventory.sha(files[executable])
        compiler = files[stem + '-compiler.json'] = json.dumps(record).encode()
        programs[executable] = dict(sha256=inventory.sha(files[executable]), compilerReceiptSha256=inventory.sha(compiler))
    notices = io.BytesIO()
    with zipfile.ZipFile(notices, 'w') as archive:
        manifest = dict(platform='windows-' + arch, revision=REVISION, programs=programs)
        if gnu:
            manifest['nativeComponents'] = dict.fromkeys(('mingw-w64', 'libunwind', 'windows-rs'))
        archive.writestr('manifest.json', json.dumps(manifest))
        archive.writestr('portable.spdx.json', json.dumps(dict(name=prefix + '-' + REVISION)))
    files['third-party-notices.zip'] = notices.getvalue()
    files['SHA256SUMS'] = ''.join(f'{inventory.sha(files[k])}  {k}\n' for k in sorted(files)).encode()
    package = folder / (prefix + '.zip')
    with zipfile.ZipFile(package, 'w') as archive:
        for name, data in files.items():
            archive.writestr(prefix + '/' + name, data)
    event = folder / 'message-resource'
    event.mkdir(exist_ok=True)
    data = pe(machine, messages=True)
    (event / build.EVENT_DLL).write_bytes(data)
    dll = dict(name=build.EVENT_DLL, **candidate.MESSAGE['describe'](data), **candidate.MESSAGE['inspect'](data, target))
    record = dict(revision=REVISION, target=target, dll=dll, tools={'rust-lld.exe': dict(sha256=linker)},
                  resource=candidate.MESSAGE['RESOURCE'], commands=[candidate.MESSAGE['command'](target)],
                  source=dict(sha256=candidate.MESSAGE['SOURCE_SHA256']))
    (event / 'compiler.json').write_text(json.dumps(record))
    return package


class PrivateInstaller(unittest.TestCase):
    def prepare(self, folder, arch, guard=None):
        with patch.object(candidate.subprocess, 'check_output', side_effect=[REVISION, 'false', '100']), \
                tempfile.TemporaryDirectory() as work:
            facts, path = candidate.prepare(folder, Path(work), arch, REVISION, guard)
            return facts, ET.parse(path)

    def test_private_recipe_replaces_sdk_and_preserves_upgrade_family(self):
        for arch in candidate.TARGETS:
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as work:
                inputs(Path(work), arch)
                guard = dict(revision=REVISION, architecture=arch, target=candidate.TARGETS[arch],
                             sha256='d' * 64, repeatedSha256='d' * 64)

                def recipe(private, receipt):
                    with patch.object(candidate.subprocess, 'check_output', side_effect=[REVISION, 'false', '100']):
                        return inventory.windows_recipe(Path(work), arch, REVISION, receipt, private=private)

                old = recipe(False, guard)
                with self.assertRaisesRegex(ValueError, 'starter'):
                    recipe(True, guard)
                validate = synthetic_programs(self, arch)
                inputs(Path(work), arch, gnu=True)
                new = recipe(True, guard)
                self.assertEqual(new['applicationTarget'], candidate.APPLICATION_TARGETS[arch])
                self.assertEqual([call.args[1] for call in validate.call_args_list],
                                 [candidate.APPLICATION_TARGETS[arch]] * 2)
                with self.assertRaisesRegex(ValueError, 'native compiler'):
                    recipe(False, guard)
                worker = Path(work) / 'immich-folder-watch-worker.exe'
                worker.write_bytes(pe(candidate.windows_codegen.MACHINES[candidate.TARGETS[arch]]))
                for wrong in (dict(target=candidate.TARGETS[arch]),
                              dict(target=new['applicationTarget'], compilerUnits=dict(binary='wrong.exe'))):
                    with self.assertRaisesRegex(ValueError, 'LLVM-MinGW'):
                        candidate.check_program(worker, wrong, arch, gnu=True)
                self.assertEqual(new['sdkSha256'], candidate.PRIVATE_SDK)
                self.assertEqual(old['sdkSha256'], build.WIX)
                self.assertEqual(new['sourceBinder']['host'], 'x64')
                self.assertNotEqual(new['packageCode'], old['packageCode'])
                self.assertEqual(new['sourceBinder']['generatorSha256'], candidate.wix_sdk_text.MODIFIED)
                self.assertNotEqual(new['templateSha256'], old['templateSha256'])
                for field in ('productCode', 'upgradeCode', 'processGuard'):
                    self.assertEqual(new[field], old[field])
                with self.assertRaisesRegex(ValueError, 'native guard'):
                    recipe(True, None)
                with self.assertRaisesRegex(ValueError, 'Different private SDK'):
                    candidate.private_tools(Path(work) / ('immich-folder-watch-windows-' + arch + '.zip'),
                                            Path(work) / 'tools')

    def test_guard_replaces_both_util_actions_before_refusal(self):
        ns = candidate.NAMESPACE
        for arch, target in candidate.TARGETS.items():
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                inputs(root, arch)
                guard = dict(revision=REVISION, architecture=arch, target=target,
                             sha256='d' * 64, repeatedSha256='d' * 64)
                facts, tree = self.prepare(root, arch, guard)
                self.assertEqual(facts['processGuard'], guard)
                self.assertNotIn('utilSha256', facts)
                self.assertNotIn(b'/wxs/util', ET.tostring(tree.getroot()))
                package = tree.find(ns + 'Package')
                binary, = package.findall(ns + 'Binary')
                self.assertEqual(binary.attrib, dict(Id='IfwProcessGuard', SourceFile='$(var.ProcessGuard)'))
                actions = {a.get('Id'): a for a in package.findall(ns + 'CustomAction')}
                self.assertEqual(set(actions), {'ObservePrototype', 'RefuseActivePrototype'})
                self.assertEqual(actions['ObservePrototype'].attrib, dict(
                    Id='ObservePrototype', BinaryRef='IfwProcessGuard', DllEntry='IfwObserveProcesses',
                    Execute='immediate', Return='check'))
                observe, refuse = package.find(ns + 'InstallExecuteSequence')
                self.assertEqual(observe.attrib, dict(Action='ObservePrototype', Before='RefuseActivePrototype',
                                                     Condition='Installed OR WIX_UPGRADE_DETECTED'))
                self.assertEqual(refuse.attrib, dict(Action='RefuseActivePrototype', Before='InstallValidate',
                    Condition='(Installed OR WIX_UPGRADE_DETECTED) AND IfwPrototypeOpen'))
                legacy, _ = self.prepare(root, arch)
                self.assertEqual(legacy['files'], facts['files'])
                self.assertNotEqual(legacy['packageCode'], facts['packageCode'])
                for key in ('revision', 'architecture', 'target', 'repeatedSha256'):
                    with self.assertRaisesRegex(ValueError, 'Process guard'):
                        self.prepare(root, arch, {**guard, key: 'other'})

    def test_distinct_private_identities_and_upgrade_checks(self):
        by_arch = {}
        for arch in ('x64', 'arm64'):
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as work:
                inputs(Path(work), arch)
                facts, tree = self.prepare(Path(work), arch)
                self.assertEqual(facts, self.prepare(Path(work), arch)[0])
                self.assertEqual(facts['version'], '0.2.100')
                self.assertEqual(facts['experimental'], arch == 'arm64')
                package = tree.find(candidate.NAMESPACE + 'Package')
                self.assertEqual(uuid.UUID(package.get('UpgradeCode')), candidate.FAMILIES[arch])
                self.assertNotEqual(candidate.FAMILIES[arch], build.SHIPPING_FAMILY)
                self.assertEqual(package.find(candidate.NAMESPACE + 'MajorUpgrade').get('Schedule'), 'afterInstallInitialize')
                other = 'x64' if arch == 'arm64' else 'arm64'
                upgrade = package.find(candidate.NAMESPACE + 'Upgrade')
                self.assertEqual(uuid.UUID(upgrade.get('Id')), candidate.FAMILIES[other])
                self.assertEqual(upgrade[0].get('OnlyDetect'), 'yes')
                self.assertEqual(len(tree.findall('.//' + candidate.NAMESPACE + 'File')), 12)
                by_arch[arch] = facts
        for key in ('upgradeCode', 'productCode', 'packageCode'):
            self.assertNotEqual(by_arch['x64'][key], by_arch['arm64'][key])

    def test_rejects_mixed_binaries_despite_matching_checksums(self):
        with tempfile.TemporaryDirectory() as work:
            inputs(Path(work), 'arm64', wrong_executable=True)
            with self.assertRaisesRegex(ValueError, 'arm64 PE'):
                self.prepare(Path(work), 'arm64')
        with tempfile.TemporaryDirectory() as work:
            inputs(Path(work), 'x64')
            (Path(work) / 'message-resource' / build.EVENT_DLL).write_bytes(pe(0xaa64, messages=True))
            with self.assertRaisesRegex(ValueError, 'target DLL'):
                self.prepare(Path(work), 'x64')

    def test_reconstruct_both_original_windows_xml_digests_on_linux(self):
        # Native WiX compiler records from 4137b47b. Review before changing the template.
        for arch, digest in [('x64', '27bcbf77417cf48a56315fbccf89079d9afc1eb238e34929c19980e7f68e0b96'),
                             ('arm64', 'c564f6de798a8fbcab6bcd40cccb7e42f7253525bdb1f59df682c55cecfd932c')]:
            with tempfile.TemporaryDirectory() as work, self.subTest(arch=arch):
                inputs(Path(work), arch)
                with patch.object(candidate.subprocess, 'check_output', side_effect=[REVISION, 'false', '100']):
                    facts = inventory.windows_recipe(Path(work), arch, REVISION)
                self.assertEqual(facts['templateSha256'], digest)
                code = facts.pop('packageCode')
                expected = uuid.uuid5(candidate.FAMILIES[arch], json.dumps(facts, sort_keys=True))
                self.assertEqual(uuid.UUID(code), expected)

    def test_compiled_installer_must_refuse_before_removal_inside_rollback(self):
        with tempfile.TemporaryDirectory() as work:
            portable = inputs(Path(work), 'arm64')
            facts, _ = self.prepare(Path(work), 'arm64')
            summary = 'Template: Arm64;1033\nRevision number: ' + facts['packageCode']
            sequence = ['Wix4CloseApplications_A64', 'RefuseActivePrototype', 'InstallValidate',
                        'InstallInitialize', 'RemoveExistingProducts', 'InstallFinalize']
            rows = [dict(Action=key, Sequence=i) for i, key in enumerate(sequence)]
            with patch.object(inventory, 'windows_recipe', return_value=facts), \
                    patch.object(inventory.subprocess, 'check_output', return_value=summary), \
                    patch.object(inventory, 'table', return_value=rows):
                args = (Path('example.msi'), facts, portable, Path(work) / 'message-resource/compiler.json')
                inventory.verify_candidate(*args)
                rows[4]['Sequence'] = 1
                with self.assertRaisesRegex(ValueError, 'rollback'):
                    inventory.verify_candidate(*args)
