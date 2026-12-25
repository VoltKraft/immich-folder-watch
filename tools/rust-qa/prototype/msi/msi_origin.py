"""Account for retained MSI identifiers, project text and sequence choices in both 6860e960 products."""
import argparse
from collections import Counter
import html
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate
from archive_rights import original
from inventory import WIX_REVISION, WIX_SOURCE, table
from license_review import archive, checked, digest, encode, require
from msi_strings import inspect
from paired_rights import CURRENT
from rebuild_imports import ROOT

STANDARD = 'src/api/wix/WixToolset.Data/WindowsInstaller/WindowsInstallerStandard.cs'
SEQUENCES = ['AdminExecuteSequence', 'AdminUISequence', 'AdvtExecuteSequence',
             'InstallExecuteSequence', 'InstallUISequence']
EXTRA = {'InstallUISequence': {'FindRelatedProducts', 'ValidateProductID', 'MigrateFeatureStates'},
         'InstallExecuteSequence': {'FindRelatedProducts', 'MigrateFeatureStates', 'RemoveExistingProducts'}}
RELATIVE = {'ObservePrototype': ('InstallValidate', -2), 'RefuseActivePrototype': ('InstallValidate', -1),
            'RemoveExistingProducts': ('InstallInitialize', 1)}
UPGRADE = {'WIX_UPGRADE_DETECTED', 'WIX_DOWNGRADE_DETECTED', 'NOT WIX_DOWNGRADE_DETECTED',
           'IFW_OTHER_ARCH;WIX_DOWNGRADE_DETECTED;WIX_UPGRADE_DETECTED'}


def reference(directory, name):
    """Read the published data cells only. These pages are never executed."""
    text = (directory / (name + '.html')).read_text(encoding='utf-8')
    tables = re.findall(r'<table\b[^>]*>(.*?)</table>', text, re.S)
    require(tables, 'Missing Microsoft table ' + name)
    rows = []
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', "".join(tables) if name == "property-reference" else tables[0], re.S):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S)
        if cells:
            rows.append([html.unescape(re.sub('<[^>]+>', '', value)).strip() for value in cells])
    require(rows, 'Missing Microsoft rows ' + name)
    return rows


def names(directory, name):
    return {r[0] for r in reference(directory, name)}


def column_names(name, path, rows):
    fields = [r[0] for r in rows]
    if name == 'MsiFileHash' and fields[-1] == 'Hashpart4':
        require('id="HashPart4"' in path.read_text(encoding='utf-8'), 'Missing HashPart4 definition')
        fields[-1] = 'HashPart4'
    return fields


def schema(directory, tables, columns):
    require(len(tables) == 20 and len(columns) == 104 and tables <= names(directory, 'database-tables'),
            'Different database schema')
    result = {}
    for name in sorted(tables):
        page = name.lower().replace('_', '-') + '-table'
        items = sorted((int(row['Number']), row['Name']) for row in columns if row['Table'] == name)
        expected = column_names(name, directory / (page + '.html'), reference(directory, page))
        require(items == list(enumerate(expected, 1)), 'Different field order for ' + name)
        result[name] = expected
    require(sum(map(len, result.values())) == 104, 'Unaccounted field')
    return result


def defaults(source):
    checked(source, WIX_SOURCE)
    with tarfile.open(source, 'r:gz') as tar:
        text = tar.extractfile('wix-' + WIX_REVISION + '/' + STANDARD).read().decode('utf-8-sig')
    results = {}
    for line in text.splitlines():
        if 'new WixActionSymbol(' not in line:
            continue
        match = re.search(r'Action\s*=\s*"(\w+)".*?Sequence\s*=\s*(\d+).*?SequenceTable\.(\w+)', line)
        if match:
            name, number, seq = match.groups()
            key = (seq.replace('AdvertiseExecute', 'AdvtExecute'), name)
            require(key not in results, 'Ambiguous standard action')
            results[key] = int(number)
    return results


def sequence(name, rows, actions, suggested, wix, conditions):
    numbers = {row['Action']: int(row['Sequence']) for row in rows}
    require(len(numbers) == len(set(numbers.values())) == len(rows), 'Duplicate sequence entry')
    require({row['Action']: row['Condition'] for row in rows if row['Condition']} ==
            (conditions if name == 'InstallExecuteSequence' else {}), 'Different launch condition')
    expected = {(a, int(n)) for a, _, n in suggested if n.isdecimal()}
    extra = set()
    roles = {}
    for action, number in numbers.items():
        relative = name == 'InstallExecuteSequence' and action in RELATIVE
        if relative:
            anchor, delta = RELATIVE[action]
            require(numbers.get(anchor) == number - delta, 'Changed relative order')
        if action in conditions:
            require(relative, 'Unexpected custom action')
            roles[action] = 'project'
            continue
        require(action in actions, 'Unknown standard action')
        if not relative:
            require(wix.get((name, action)) == number, 'Different WiX default')
        if (action, number) in expected:
            roles[action] = 'Microsoft example'
        else:
            extra.add(action)
            roles[action] = 'project scheduling' if relative else 'WiX default'
    require(extra == EXTRA.get(name, set()), 'Different coverage by Microsoft example')
    return {k: dict(sequence=v, basis=roles[k]) for k, v in numbers.items()}


def project(work, arch):
    source = candidate.source(work, arch, guarded=True, private=True)
    elements = list(ET.parse(source).iter())
    attrs = {value for element in elements for value in element.attrib.values()}
    attrs.update(value.rsplit('\\', 1)[1] for value in list(attrs) if value.startswith('$(var.Payload)\\'))
    attrs.update('#' + key for key in ('7', 'prototype.cab') if key in attrs)
    conditions = {e.attrib['Action']: e.attrib['Condition'] for e in elements if e.tag.endswith('}Custom')}
    require(set(conditions) == {'ObservePrototype', 'RefuseActivePrototype'}
            and 'afterInstallInitialize' in attrs, 'Different project actions')
    return attrs, conditions


def basis(value, refs, actions, properties, attrs):
    """Use one primary group per distinct string. Keep all field uses in the paired strings report."""
    require(refs, 'String without a field')
    if any(field.startswith(('_Tables.', '_Columns.')) for field in refs):
        return 'schema'
    if all(field.startswith('_Validation.') for field in refs):
        return 'constraint'
    if value in actions:
        return 'standard action'
    if 'Property.Property' in refs and value in properties:
        return 'standard property'
    if value in attrs:
        return 'project'
    if value in UPGRADE:
        return 'upgrade wiring'
    if value in {'TARGETDIR', 'SourceDir', 'CFiles64', 'PFiles64', 'PMenu', '1', '<product>', '<version>'}:
        return 'installer field'
    if re.fullmatch(r'\{[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}\}', value):
        return 'GUID'
    if re.fullmatch(r'(?:reg|fil)[A-Za-z0-9_.]{27}', value):
        return 'generated key'
    short, sep, long = value.partition('|')
    if sep and long in attrs and re.fullmatch(r'[a-z0-9_]{8}(?:\.[a-z0-9_]{1,3})?', short):
        return 'short name and project name'
    raise ValueError('Unclassified MSI text in ' + ', '.join(refs))


def review(archives, directory, source):
    for name in ('candidate.py', 'build.py', 'Prototype.wxs', 'NativeEventLog.wxs', 'wix_sdk_text.py'):
        path = candidate.HERE / name
        spec = CURRENT + ':' + path.relative_to(ROOT).as_posix()
        require(path.read_bytes() == subprocess.check_output(['git', '--no-replace-objects', 'show', spec], cwd=ROOT),
                'Changed installer input ' + name)
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    actions = names(directory, 'standard-actions-reference')
    properties = names(directory, 'property-reference')
    require('>SecureCustomProperties property</h1>' in (directory / 'securecustomproperties.html').read_text(),
            'Missing SecureCustomProperties reference')
    properties.add('SecureCustomProperties')
    wix = defaults(source)
    result = {}
    for arch, label in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
        facts, uses, _ = inspect(archives, CURRENT, arch)
        with archive(original(archives, f'private-rust-msi-{label}-{CURRENT}.zip', pins)) as outer:
            data = outer.read('prototype.msi')
        require(digest(data) == facts['msiSha256'], 'Different MSI')
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'candidate.msi'
            path.write_bytes(data)
            attrs, conditions = project(Path(work), arch)
            fields = schema(directory, {r['Name'] for r in table(path, '_Tables')}, table(path, '_Columns'))
            sequences = {name: sequence(name, table(path, name), actions,
                                        reference(directory, 'suggested-' + name.lower()), wix, conditions)
                         for name in SEQUENCES}
            require({r['Property'] for r in table(path, 'Property')} <= properties, 'Unknown MSI property')
        groups = {v: basis(v, refs, actions, properties, attrs) for v, refs in uses.items()}
        require(len(groups) == 234 and sum(sum(r.values()) for r in uses.values()) == 887,
                'Incomplete string inventory')
        result[arch] = dict(msiSha256=facts['msiSha256'], stringsSha256=digest(encode(uses)),
                            columns=fields, sequences=sequences, groups=groups, counts=Counter(groups.values()),
                            scheduling=Counter(row['basis'] for seq in sequences.values() for row in seq.values()))
    return dict(revision=CURRENT, targets=result, wixSourceSha256=WIX_SOURCE, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'directory', 'source'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
