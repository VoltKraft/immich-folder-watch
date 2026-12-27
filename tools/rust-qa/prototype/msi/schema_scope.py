"""Trace record selection to the guarded templates, actual files and WiX 6.0.2 symbol rules."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tarfile
import tempfile
import uuid
import xml.etree.ElementTree as ET

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate
from archive_rights import original
from inventory import WIX_REVISION, WIX_SOURCE, table
from license_review import PROJECT, UNKNOWN, archive, checked, digest, encode, require
from msi_layout import constraints
from msi_origin import SEQUENCES
from paired_rights import CURRENT
from rebuild_imports import ROOT

RULES = 'src/wix/WixToolset.Core.WindowsInstaller/Bind/SequenceActionsCommand.cs'
SYMBOLS = ['Component', 'File', 'LaunchCondition', 'Registry', 'Shortcut', 'Upgrade']
N = candidate.NAMESPACE


def actions(source, migrate):
    """Apply the package defaults and only the branches used by these two templates."""
    def additions(text):
        return [v.replace('AdvertiseExecuteSequence/', 'AdvtExecuteSequence/')
                for v in re.findall(r'set.Add\("(\w+/\w+)"\);', text)]

    start = source.index('if (SectionType.Package == this.Section.Type)', source.index('GetRequiredActionIds()\n'))
    rules = {'Package': additions(source[start:source.index('// Gather the required actions', start)])}
    for symbol in SYMBOLS:
        case = source.split('case SymbolDefinitionType.' + symbol + ':', 1)[1].split('break;', 1)[0]
        if symbol == 'File':
            case = case.split('var foundFont', 1)[0]
        if symbol == 'Upgrade' and not migrate:
            case = case.split('if (this.Section.Symbols', 1)[0]
        rules[symbol] = additions(case)
    require([len(v) for v in rules.values()] == [37, 2, 2, 2, 2, 3, 4 if migrate else 2],
            'Different automatic action rules')
    return rules


def match(rows, fields, expected):
    """Compare multisets so an additional row cannot hide behind an existing key."""
    present = Counter(tuple(row[k] for k in fields.split()) for row in rows)
    require(present == Counter(expected), 'Different selection for ' + fields)


def schedule(rows, package, source):
    require(all(rows.get(k) for k in SYMBOLS), 'Missing installer feature')
    migrate = any(int(row['Attributes']) & 1 for row in rows['Upgrade'])
    rules = actions(source, migrate)
    conditions = {e.attrib['Action']: e.attrib['Condition'] for e in package.findall(N+'InstallExecuteSequence/'+N+'Custom')}
    require(set(conditions) == {row['Action'] for row in rows['CustomAction']}
            and len(conditions) == 2 and package.find(N+'MajorUpgrade').get('Schedule') == 'afterInstallInitialize',
            'Different relative scheduling')
    rules['Project'] = ['InstallExecuteSequence/' + k for k in [*conditions, 'RemoveExistingProducts']]
    expected = []
    for group in rules.values():
        for key in group:
            sequence, action = key.split('/')
            expected.append((sequence, action, conditions.get(action, '')))
    observed = [(k, r['Action'], r['Condition']) for k in SEQUENCES for r in rows[k]]
    require(Counter(observed) == Counter(expected), 'Different scheduled symbols')
    return rules


def file_hash(data):
    # Windows Installer compatibility fields only. Archive authentication uses SHA-256.
    raw = hashlib.md5(data, usedforsecurity=False).digest()
    return tuple(map(str, struct.unpack('<4i', raw)))


def row_key(*parts, alphabet=b'._'):
    """Reproduce WiX row identifiers for interoperability only."""
    data = '|'.join(parts).encode('utf-8')
    return base64.b64encode(hashlib.sha1(data, usedforsecurity=False).digest(), altchars=alphabet).decode().rstrip('=')


def field_name(name, kind, *parts):
    """Check the simple 8.3 names present in these two projects."""
    if kind == 'File' and re.fullmatch(r'[A-Za-z0-9]{1,8}([.][A-Za-z0-9]{1,3})?', name):
        return name
    prefix = row_key(name.lower(), kind, *parts, alphabet=b'-_')[:8].lower()
    suffix = '' if kind == 'Directory' else Path(name).suffix[:4].lower()
    return prefix + suffix + '|' + name


def component_id(folder, name):
    """WiX version-5 UUIDs use little-endian UTF-16 for the canonical path."""
    namespace = uuid.UUID('3064E5C6-FB63-4FE9-AC49-E446A792EFA5')
    path = '\\'.join(['ProgramFiles64Folder', folder.lower(), name.lower()])
    raw = hashlib.sha1(namespace.bytes + path.encode('utf-16le'), usedforsecurity=False).digest()
    return '{' + str(uuid.UUID(bytes=raw[:16], version=5)).upper() + '}'


def files(rows, template, feature, payload):
    group, = template.findall('.//'+N+'ComponentGroup')
    event, = template.findall('.//'+N+'Directory/'+N+'Component')
    directory, = template.findall('.//'+N+'Directory['+N+'Component]')
    require(feature.find(N+'ComponentGroupRef').get('Id') == group.get('Id')
            and feature.find(N+'ComponentRef').get('Id') == event.get('Id'), 'Different feature inputs')
    units = [(c, group.get('Directory')) for c in group.findall(N+'Component')] + [(event, directory.get('Id'))]
    names = {r['FileName'].split('|')[-1]: r['File'] for r in rows['File']}
    require(len(names) == len(units) == len(rows['File']) == 12 and names.keys() == payload.keys(),
            'Different installed file names')
    install, = template.findall('.//'+N+'Directory[@Id="INSTALLDIR"]')
    keys, filenames, expected = [], [], {}
    for unit, folder in units:
        item, = unit.findall(N+'File')
        name = item.get('Name') or item.get('Source').split('\\')[-1]
        require(item.get('KeyPath') == 'yes' and item.get('Id', names[name]) == names[name] and
                not {'FontTitle', 'TrueType', 'SelfRegCost', 'BindPath'}.intersection(item.attrib),
                'Unexpected file selection')
        file_id = item.get('Id') or 'fil' + row_key(folder, name)
        require(file_id == names[name], 'Different file identifier')
        component = component_id(install.get('Name'), name) if unit.get('Guid') == '*' else '{'+unit.get('Guid')+'}'
        keys.append((unit.get('Id'), component))
        filenames.append((file_id, field_name(name, 'File', folder)))
        expected[unit.get('Id')] = (folder, names[name])
    require(len(expected) == 12, 'Duplicate component')
    match(rows['Component'], 'Component ComponentId', keys)
    match(rows['File'], 'File FileName', filenames)
    match(rows['Component'], 'Component Directory_ KeyPath', [(c, *v) for c, v in expected.items()])
    match(rows['FeatureComponents'], 'Feature_ Component_', [(feature.get('Id'), c) for c in expected])
    match(rows['File'], 'File Component_ Version', [(k, c, '') for c, (_, k) in expected.items()])
    match(rows['MsiFileHash'], 'File_ Options HashPart1 HashPart2 HashPart3 HashPart4',
          [(k, '0', *file_hash(payload[n])) for n, k in names.items()])
    starter, = [c for c, _ in units if c.find(N+'File/'+N+'Shortcut') is not None]
    shortcut, = starter.findall(N+'File/'+N+'Shortcut')
    require(shortcut.get('Advertise') == 'yes', 'Expected advertised shortcut')
    match(rows['Shortcut'], 'Shortcut Directory_ Component_ Target WkDir',
          [(shortcut.get('Id'), shortcut.get('Directory'), starter.get('Id'),
            feature.get('Id'), shortcut.get('WorkingDirectory'))])
    short = field_name(shortcut.get('Name'), 'Shortcut', starter.get('Id'), shortcut.get('Directory'))
    match(rows['Shortcut'], 'Name', [(short,)])
    key, = event.findall(N+'RegistryKey')
    require(key.get('Root') == 'HKLM', 'Different registry hive')
    match(rows['Registry'], 'Registry Name',
          [('reg'+row_key(event.get('Id'), '2', key.get('Key').lower(), value.get('Name').lower()), value.get('Name'))
           for value in key.findall(N+'RegistryValue')])
    match(rows['Registry'], 'Root Key Name Value Component_',
          [('2', key.get('Key'), item.get('Name'), ('#' if item.get('Type') == 'integer' else '') + item.get('Value'),
            event.get('Id')) for item in key.findall(N+'RegistryValue')])
    return expected


def project(rows, template, facts):
    package, = template.findall(N+'Package')
    feature, = package.findall(N+'Feature')
    media, = package.findall(N+'Media')
    require(package.get('Scope') == 'perMachine' and media.get('EmbedCab') == 'yes', 'Different package scope')
    match(rows['Feature'], 'Feature Title Level', [(feature.get('Id'), feature.get('Title'), feature.get('Level'))])
    match(rows['Media'], 'DiskId Cabinet LastSequence', [(media.get('Id'), '#'+media.get('Cabinet'), '12')])
    standard = {'ProgramMenuFolder': 'PMenu', 'ProgramFiles64Folder': 'PFiles64', 'CommonFiles64Folder': 'CFiles64'}
    dirs = [('TARGETDIR', '', 'SourceDir')]
    for folder in template.findall('.//'+N+'StandardDirectory'):
        parent = folder.get('Id')
        dirs.append((parent, 'TARGETDIR', standard[parent]))
        dirs.extend((child.get('Id'), parent, field_name(child.get('Name'), 'Directory', parent))
                    for child in folder.findall(N+'Directory'))
    match(rows['Directory'], 'Directory Directory_Parent DefaultDir', dirs)
    match(rows['Binary'], 'Name', [(e.get('Id'),) for e in package.findall(N+'Binary')])
    match(rows['CustomAction'], 'Action Source Target',
          [(e.get('Id'), e.get('BinaryRef', ''), e.get('Error') or e.get('DllEntry'))
           for e in package.findall(N+'CustomAction')])
    other, = package.findall(N+'Upgrade')
    detection, = other.findall(N+'UpgradeVersion')
    major, = package.findall(N+'MajorUpgrade')
    family = '{' + package.get('UpgradeCode') + '}'
    version = facts['version']
    match(rows['Upgrade'], 'UpgradeCode VersionMin VersionMax Attributes ActionProperty',
          [(family, '', version, '1', 'WIX_UPGRADE_DETECTED'), (family, version, '', '2', 'WIX_DOWNGRADE_DETECTED'),
           ('{'+other.get('Id')+'}', detection.get('Minimum'), '', '258', detection.get('Property'))])
    match(rows['LaunchCondition'], 'Condition Description',
          [('NOT WIX_DOWNGRADE_DETECTED', major.get('DowngradeErrorMessage'))] +
          [(e.get('Condition'), e.get('Message')) for e in package.findall(N+'Launch')])
    props = [('ALLUSERS', '1'), ('Manufacturer', package.get('Manufacturer')), ('ProductCode', facts['productCode']),
             ('ProductLanguage', package.get('Language')), ('ProductName', package.get('Name')),
             ('ProductVersion', version), ('UpgradeCode', family),
             ('SecureCustomProperties', ';'.join(sorted(r['ActionProperty'] for r in rows['Upgrade'])))]
    match(rows['Property'], 'Property Value', props + [(e.get('Id'), e.get('Value')) for e in package.findall(N+'Property')])
    return package, feature


def inspect(path, facts, payload, source):
    template = candidate.source(path.parent, facts['architecture'], guarded=True, private=True)
    data = template.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    require(digest(data) == facts['templateSha256'], 'Different Windows template')
    root = ET.fromstring(data)
    tables = table(path, '_Tables')
    columns = table(path, '_Columns')
    feature_tables = {'Feature', 'FeatureComponents', 'Component', 'File', 'MsiFileHash', 'Media', 'Directory',
                      'Registry', 'Shortcut', 'Property', 'Upgrade', 'LaunchCondition', 'Binary', 'CustomAction'}
    match(tables, 'Name', [(k,) for k in feature_tables | set(SEQUENCES) | {'_Validation'}])
    rows = {r['Name']: table(path, r['Name'], cwd=path.parent) for r in tables}
    require(len(columns) == 104 and {c['Table'] for c in columns} == set(rows), 'Different column selection')
    constraints(columns, rows['_Validation'])
    require(sum(len(rows[k]) for k in feature_tables) == 76, 'Different feature record total')
    package, feature = project(rows, root, facts)
    mappings = files(rows, root, feature, payload)
    rules = schedule(rows, package, source)
    return dict(msiSha256=facts['sha256'], templateSha256=digest(data), projectPackaging=PROJECT,
                licenseConcluded=UNKNOWN, actions=rules, components=mappings,
                featureRecords={k: len(rows[k]) for k in feature_tables}, fileHashes=len(rows['MsiFileHash']),
                schemaRecords=len(tables)+len(columns)+len(rows['_Validation']))


def review(archives, wix):
    checked(wix, WIX_SOURCE)
    with tarfile.open(wix, 'r:gz') as tar:
        source = tar.extractfile('wix-' + WIX_REVISION + '/' + RULES).read().decode('utf-8-sig')
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    result = {}
    for arch, label in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
        with archive(original(archives, f'private-rust-msi-{label}-{CURRENT}.zip', pins)) as product:
            data = product.read('prototype.msi')
            facts = json.loads(product.read('build.json'))
        with archive(original(archives, f'windows-payload-{arch}-{CURRENT}.zip', pins)) as container:
            prefix = 'immich-folder-watch-windows-' + arch
            with archive(container.read(prefix+'.zip')) as z:
                payload = {name: z.read(prefix+'/'+name) for name in facts['files']}
            event = facts['eventMessages']
            payload[event['name']] = container.read('message-resource/'+event['name'])
        require(facts['architecture'] == arch and facts['revision'] == CURRENT and digest(data) == facts['sha256']
                and {k: digest(v) for k, v in payload.items()} == {**facts['files'], event['name']: event['sha256']},
                'Different product')
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'candidate.msi'
            path.write_bytes(data)
            result[arch] = inspect(path, facts, payload, source)
    return dict(revision=CURRENT, targets=result, wixSourceSha256=WIX_SOURCE, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('wix', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
