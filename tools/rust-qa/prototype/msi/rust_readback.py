"""Independent msitools and 7-Zip checks for the Linux Rust MSI writer."""
import hashlib
import json
from pathlib import Path
import tempfile
import time

import build
from inventory import require, stream, table
from schema_scope import component_id, file_hash
from validation_readback import members, summary

GUARD = 'Binary.IfwProcessGuard'
CAB = 'prototype.cab'
SUMMARY = '[5]SummaryInformation'
ARCH = {
    'x64': ('x64;1033', '{5CC2816A-E16B-505C-9063-12526ABF607F}', '{6F1882D0-CAD8-5D56-A7DD-FD0641674E2F}'),
    'arm64': ('Arm64;1033', '{7C4B8DB7-AB26-5313-90D2-C94E2A96F90D}', '{99DB5548-2322-51FE-A385-4378ADCD0CFE}'),
}
TABLES = set('''_Validation Property Upgrade LaunchCondition Directory Feature Component FeatureComponents
File MsiFileHash Media Registry Shortcut Binary CustomAction InstallExecuteSequence InstallUISequence
AdminUISequence AdminExecuteSequence AdvtExecuteSequence'''.split())
# Normalized invariant fields include the schema, all actions and their conditions,
# registration, short names, destination directories and component identities.
FIXED = {
    'x64': '14e589576b1123b9556829d5640951a38d7d262c731fa546c826f37a3088132f',
    'arm64': 'd735201e14d670e189cfa063d7e8939d7ae707a215f97e794feb93fada6e8dcb',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(rows, key):
    result = {row[key]: row for row in rows}
    require(len(rows) == len(result), f'Duplicate {key} value')
    return result


def check_advertising(rows):
    # Windows Installer limits the advertised installation to a subset of standard actions.
    expected = {'CostInitialize': 800, 'CostFinalize': 1000, 'InstallValidate': 1400,
                'InstallInitialize': 1500, 'CreateShortcuts': 4500, 'PublishFeatures': 6300,
                'PublishProduct': 6400, 'InstallFinalize': 6600}
    advertised = unique(rows['AdvtExecuteSequence'], 'Action')
    require(advertised == {name: dict(Action=name, Sequence=str(position), Condition='')
                           for name, position in expected.items()}, 'Invalid advertised sequence')
    registration = unique(rows['InstallExecuteSequence'], 'Action').get('RegisterProduct')
    require(registration == dict(Action='RegisterProduct', Sequence='6100', Condition=''),
            'Invalid product registration')


def check_product(rows, fields, arch, version, product_code, package_code):
    platform, family, _ = ARCH[arch]
    opposite = ARCH['arm64' if arch == 'x64' else 'x64'][1]
    expected = {'1': '1252', '2': 'Installation Database', '4': 'VoltKraft', '7': platform,
                '9': package_code, '14': '500', '15': '2', '18': 'Immich Folder Watch Rust MSI writer', '19': '2'}
    # libmsi renders the two FILETIME values in the observer's time zone.
    stamp = time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(946728000))
    expected.update({'3': 'Immich Folder Watch Rust Prototype (' +
                     ('ARM64 experimental' if arch == 'arm64' else 'x64') + ')', '12': stamp, '13': stamp})
    require(fields == expected, 'Unexpected MSI summary')
    properties = unique(rows['Property'], 'Property')
    for key, value in [('ProductCode', product_code), ('ProductVersion', version), ('UpgradeCode', family),
                       ('ProductName', fields['3']), ('ALLUSERS', '1'), ('MSIRESTARTMANAGERCONTROL', 'DisableShutdown')]:
        require(properties[key]['Value'] == value, 'Invalid property ' + key)
    upgrades = unique(rows['Upgrade'], 'ActionProperty')
    require(set(upgrades) == set(properties['SecureCustomProperties']['Value'].split(';')),
            'Unprotected upgrade detection')
    for name, code, minimum, maximum, attributes in [
            ('IFW_PREVIOUS', family, '', version, '1'), ('IFW_NEWER', family, version, '', '258'),
            ('IFW_OTHER_ARCH', opposite, '0.0.0', '', '258')]:
        row = upgrades[name]
        require((row['UpgradeCode'], row['VersionMin'], row['VersionMax'], row['Attributes']) ==
                (code, minimum, maximum, attributes), 'Invalid upgrade range for ' + name)
    sequence = unique(rows['InstallExecuteSequence'], 'Action')
    actions = ['FindRelatedProducts', 'LaunchConditions', 'ObservePrototype', 'RefuseActivePrototype',
               'InstallValidate', 'InstallInitialize', 'RemoveExistingProducts', 'ProcessComponents',
               'InstallFiles', 'InstallFinalize']
    order = [int(sequence[action]['Sequence']) for action in actions]
    require(order == sorted(set(order)), 'Invalid guard or transactional upgrade sequence')
    require(sequence['ObservePrototype']['Condition'] == 'Installed OR IFW_PREVIOUS'
            and sequence['RefuseActivePrototype']['Condition'] == '(Installed OR IFW_PREVIOUS) AND IfwPrototypeOpen',
            'Process protection missing')
    require(rows['Binary'] == [dict(Name='IfwProcessGuard', Data=GUARD)], 'Invalid embedded action')
    require(rows['Media'] == [dict(DiskId='1', LastSequence='12', DiskPrompt='', Cabinet='#' + CAB,
                                   VolumeLabel='', Source='')], 'Invalid cabinet reference')


def check_payload(rows, contents, stage, arch):
    files = unique(rows['File'], 'File')
    hashes = unique(rows['MsiFileHash'], 'File_')
    components = unique(rows['Component'], 'Component')
    names = build.FILES | {build.EVENT_DLL}
    require(len(files) == len(components) == len(names) == len(contents) == 12
            and set(files) == set(hashes) == set(contents), 'Invalid file selection')
    require(set(components) == {row['Component_'] for row in files.values()}, 'Invalid component references')
    require({row['FileName'].split('|')[-1] for row in files.values()} == names, 'Unexpected installed names')
    folder = 'Immich Folder Watch Rust Prototype' + (' (ARM64 experimental)' if arch == 'arm64' else '')
    installed = {}
    for position, (key, data) in enumerate(contents.items(), 1):
        row = files[key]
        name = row['FileName'].split('|')[-1]
        event = name == build.EVENT_DLL
        path = (stage if event else stage / 'files') / name
        require(data == path.read_bytes() and row['FileSize'] == str(len(data))
                and row['Sequence'] == str(position), 'Invalid cabinet content or ordering for ' + key)
        actual = tuple(hashes[key]['HashPart' + str(i)] for i in range(1, 5))
        require(actual == file_hash(data) and hashes[key]['Options'] == '0', 'Incorrect MsiFileHash')
        component = components[row['Component_']]
        require(component['ComponentId'] == (ARCH[arch][2] if event else component_id(folder, name))
                and component['Directory_'] == ('EventResourceDirectory' if event else 'INSTALLDIR')
                and component['KeyPath'] == key and component['Attributes'] == '256',
                'Different component identity or destination for ' + key)
        installed[name] = sha(data)
    return installed


def normalized(rows):
    """Replace only the fields separately verified against variable build inputs."""
    result = {}
    for name, records in rows.items():
        fixed = []
        for record in records:
            row = record.copy()
            if name == 'File':
                row.pop('FileSize')
            elif name == 'MsiFileHash':
                row = {'File_': row['File_']}
            elif name == 'Property' and row['Property'] in ('ProductVersion', 'ProductCode'):
                row['Value'] = '<verified>'
            elif name == 'Upgrade' and row['ActionProperty'] != 'IFW_OTHER_ARCH':
                row['VersionMin' if row['ActionProperty'] == 'IFW_NEWER' else 'VersionMax'] = '<verified>'
            fixed.append(sorted(row.items()))
        result[name] = sorted(fixed)
    return sha(json.dumps(result, sort_keys=True, separators=(',', ':')).encode())


def verify(stage: Path, msi: Path, arch: str, version: str, product_code: str, package_code: str):
    """Read the actual database, embedded guard and every decompressed CAB file."""
    msi = msi.resolve(strict=True)
    physical = dict(members(msi, 'Compound'))
    expected = {'!' + name for name in TABLES | {'_Tables', '_Columns', '_StringData', '_StringPool'}}
    require(set(physical) == expected | {CAB, GUARD, SUMMARY}, 'Invalid compound file streams')
    for name in (CAB, GUARD):
        require(physical[name] == stream(msi, name), 'Compound stream mismatch for ' + name)
    require(physical[GUARD] == (stage / 'process-guard.dll').read_bytes(), 'Process guard differs')
    require({r['Name'] for r in table(msi, '_Tables')} == TABLES, 'Unexpected table set')
    with tempfile.TemporaryDirectory() as work:
        cab = Path(work) / CAB
        cab.write_bytes(physical[CAB])
        contents = dict(members(cab, 'Cab'))
        # libmsi exports the Binary column into the working directory.
        rows = {name: table(msi, name, cwd=work) for name in sorted(TABLES | {'_Columns'})}
    columns = {(r['Table'], r['Name']) for r in rows['_Columns']}
    require(len(columns) == len(rows['_Columns']) == len(rows['_Validation']) == 104
            and columns == {(r['Table'], r['Column']) for r in rows['_Validation']}, 'Incomplete validation schema')
    check_product(rows, summary(msi), arch, version, product_code, package_code)
    check_advertising(rows)
    installed = check_payload(rows, contents, stage, arch)
    fixed = normalized(rows)
    require(fixed == FIXED[arch], 'Unexpected invariant database fields: ' + fixed)
    return dict(installed=installed, guardSha256=sha(physical[GUARD]), cabinetSha256=sha(physical[CAB]),
                databaseSha256=fixed, tables=len(TABLES), columns=len(columns), streams=len(physical))
