"""Portable mutation checks for the independent installer reader."""
from copy import deepcopy
from pathlib import Path
import tempfile
import time
import unittest

import rust_readback as rb


class Readback(unittest.TestCase):
    def setUp(self):
        stamp = time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(946728000))
        self.fields = {'1': '1252', '2': 'Installation Database', '3': 'Immich Folder Watch Rust Prototype (x64)',
                       '4': 'VoltKraft', '7': 'x64;1033', '9': 'pkg', '12': stamp, '13': stamp,
                       '14': '500', '15': '2', '18': 'Immich Folder Watch Rust MSI writer', '19': '2'}
        main, other = rb.ARCH['x64'][1], rb.ARCH['arm64'][1]
        properties = dict(ProductCode='product', ProductVersion='0.2.7', UpgradeCode=main, ALLUSERS='1',
                          ProductName=self.fields['3'], MSIRESTARTMANAGERCONTROL='DisableShutdown',
                          SecureCustomProperties='IFW_PREVIOUS;IFW_OTHER_ARCH;IFW_NEWER')
        steps = ('FindRelatedProducts LaunchConditions ObservePrototype RefuseActivePrototype InstallValidate '
                 'InstallInitialize RemoveExistingProducts ProcessComponents InstallFiles InstallFinalize').split()
        sequence = [dict(Action=step, Sequence=str(i), Condition='') for i, step in enumerate(steps)]
        sequence[2]['Condition'] = 'Installed OR IFW_PREVIOUS'
        sequence[3]['Condition'] = '(Installed OR IFW_PREVIOUS) AND IfwPrototypeOpen'
        self.rows = {
            'Property': [dict(Property=k, Value=v) for k, v in properties.items()],
            'Upgrade': [dict(ActionProperty='IFW_' + name, UpgradeCode=family, VersionMin=low, VersionMax=high,
                             Attributes=attr) for name, family, low, high, attr in [
                                 ('PREVIOUS', main, '', '0.2.7', '1'), ('NEWER', main, '0.2.7', '', '258'),
                                 ('OTHER_ARCH', other, '0.0.0', '', '258')]],
            'InstallExecuteSequence': sequence,
            'Binary': [dict(Name='IfwProcessGuard', Data='Binary.IfwProcessGuard')],
            'Media': [dict(DiskId='1', LastSequence='12', DiskPrompt='', Cabinet='#prototype.cab',
                           VolumeLabel='', Source='')],
        }

    def check(self, rows, fields):
        rb.check_product(rows, fields, 'x64', '0.2.7', 'product', 'pkg')

    def test_advertisement_excludes_registration(self):
        registration = dict(Action='RegisterProduct', Sequence='6100', Condition='')
        steps = [('CostInitialize', 800), ('CostFinalize', 1000), ('InstallValidate', 1400),
                 ('InstallInitialize', 1500), ('CreateShortcuts', 4500), ('PublishFeatures', 6300),
                 ('PublishProduct', 6400), ('InstallFinalize', 6600)]
        advertised = [dict(Action=name, Condition='', Sequence=str(n)) for name, n in steps]
        rows = dict(AdvtExecuteSequence=advertised, InstallExecuteSequence=[registration])
        rb.check_advertising(rows)
        with self.assertRaisesRegex(ValueError, 'advertised'):
            rb.check_advertising(dict(rows, AdvtExecuteSequence=advertised + [registration]))
        with self.assertRaisesRegex(ValueError, 'registration'):
            rb.check_advertising(dict(rows, InstallExecuteSequence=[]))

    def test_summary_is_closed_and_matches_the_target(self):
        self.check(self.rows, self.fields)
        for key in ('7', '9', '12', '13', '6'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'summary'):
                self.check(self.rows, {**self.fields, key: 'changed'})

    def test_upgrade_and_guard_mutations(self):
        for table, index, field, value in [
                ('InstallExecuteSequence', 6, 'Sequence', '5'),
                ('InstallExecuteSequence', 2, 'Condition', ''),
                ('InstallExecuteSequence', 3, 'Condition', 'Installed'),
                ('Upgrade', 1, 'VersionMin', '0.2.6'),
                ('Upgrade', 1, 'Attributes', '2'),
                ('Upgrade', 2, 'Attributes', '1'),
                ('Binary', 0, 'Data', 'Other'), ('Media', 0, 'Cabinet', 'external.cab')]:
            rows = deepcopy(self.rows)
            rows[table][index][field] = value
            with self.subTest(table=table, field=field), self.assertRaises(ValueError):
                self.check(rows, self.fields)

    def test_normalization_keeps_fixed_fields_and_rejects_duplicate_keys(self):
        digest = rb.normalized(self.rows)
        self.rows['Property'].reverse()
        self.assertEqual(digest, rb.normalized(self.rows))
        self.rows['InstallExecuteSequence'][0]['Condition'] = '0'
        self.assertNotEqual(digest, rb.normalized(self.rows))
        self.rows['Property'].append(self.rows['Property'][0])
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.check(self.rows, self.fields)

    def test_cabinet_substitution_and_order(self):
        stage = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (stage / 'files').mkdir()
        contents = {}
        rows = dict(File=[], Component=[], MsiFileHash=[])
        for i, name in enumerate(sorted(rb.build.FILES | {rb.build.EVENT_DLL}), 1):
            event = name == rb.build.EVENT_DLL
            data = name.encode()
            ((stage if event else stage / 'files') / name).write_bytes(data)
            key = str(i)
            contents[key] = data
            rows['File'].append(dict(File=key, Component_=key, FileName=name, FileSize=str(len(data)), Sequence=key))
            component = rb.ARCH['x64'][2] if event else rb.component_id('Immich Folder Watch Rust Prototype', name)
            rows['Component'].append(dict(Component=key, ComponentId=component, Attributes='256', KeyPath=key,
                                           Directory_='EventResourceDirectory' if event else 'INSTALLDIR'))
            words = {'HashPart' + str(j): word for j, word in enumerate(rb.file_hash(data), 1)}
            rows['MsiFileHash'].append(dict(File_=key, Options='0', **words))
        self.assertEqual(len(rb.check_payload(rows, contents, stage, 'x64')), 12)
        for changed in [dict(reversed(contents.items())), {**contents, '1': b'substitute'}]:
            with self.assertRaisesRegex(ValueError, 'content or ordering'):
                rb.check_payload(rows, changed, stage, 'x64')
        rows['MsiFileHash'][0]['HashPart1'] = 'invalid'
        with self.assertRaisesRegex(ValueError, 'MsiFileHash'):
            rb.check_payload(rows, contents, stage, 'x64')


if __name__ == '__main__':
    unittest.main()
