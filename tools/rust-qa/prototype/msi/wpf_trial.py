"""Check the exact private rollback rehearsal against the original Rust MSI."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import require, table
from rust_readback import CAB, GUARD, TABLES, component_id, members, sha, summary, unique

ORIGINAL = '6a341ead5074c11cbaaa32a33a6f62753d67e46087c57567813ea312188e28d2'
TRIAL = '101cb22800572e9488fdb0797ce85f890166fea73bffffe99da43c0032067746'
FAMILY = '{F82E51D6-6D61-4A5D-B8AA-9D84A5D0D57D}'
PRODUCT = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
PACKAGE = '{A3B0E38F-C6E9-58E7-A09F-9319A68C0668}'
FOLDER = 'Immich Folder Watch Rust Successor'
NAME = FOLDER + ' Trial (x64)'


def expected(rows):
    props = unique(rows['Property'], 'Property')
    for key, value in {
        'ProductName': NAME, 'ProductVersion': '3.0.5', 'ProductCode': PRODUCT, 'UpgradeCode': FAMILY,
        'SecureCustomProperties': 'IFW_CUTOVER_TEST;IFW_ROLLBACK;IFW_SHIPPING_304;IFW_NEWER;IFW_OTHER_ARCH;IFW_PROTOTYPE',
    }.items():
        props[key]['Value'] = value
    unique(rows['Feature'], 'Feature')['Main']['Title'] = FOLDER
    unique(rows['Directory'], 'Directory')['INSTALLDIR']['DefaultDir'] = 'IFWSUCC|' + FOLDER
    unique(rows['Shortcut'], 'Shortcut')['PrototypeStartMenu']['Name'] = 'IFWSUCC|' + FOLDER
    files = unique(rows['File'], 'File')
    for entry in rows['Component']:
        if entry['Directory_'] == 'INSTALLDIR':
            filename = files[entry['KeyPath']]['FileName'].split('|')[-1]
            entry['ComponentId'] = component_id(FOLDER, filename)
    rows['Upgrade'] = [
        dict(UpgradeCode=code, VersionMin=low, VersionMax=high, Language='', Attributes=flags,
             Remove='', ActionProperty='IFW_' + key)
        for key, code, low, high, flags in (
            ('SHIPPING_304', FAMILY, '3.0.4', '3.0.4', '768'),
            ('NEWER', FAMILY, '3.0.4', '', '2'),
            ('PROTOTYPE', '{5CC2816A-E16B-505C-9063-12526ABF607F}', '0.0.0', '', '258'),
            ('OTHER_ARCH', '{7C4B8DB7-AB26-5313-90D2-C94E2A96F90D}', '0.0.0', '', '258'),
        )]
    rows['LaunchCondition'].extend([
        dict(Condition='ComputerName ~= "IFW-DESKTOP-QA"', Description='Use the isolated Windows QA desktop.'),
        dict(Condition='Installed OR (IFW_CUTOVER_TEST = "1" AND IFW_SHIPPING_304 = "{50554B02-DB63-4388-A959-8F0B25856F5A}")',
             Description='Use the bound WPF 3.0.4 upgrade client.'),
        dict(Condition='Installed OR NOT IFW_PROTOTYPE', Description='Use a fresh QA desktop without the prototype.')])
    for row in rows['InstallExecuteSequence']:
        if row['Action'] in ('ObservePrototype', 'RefuseActivePrototype', 'RemoveExistingProducts'):
            row['Condition'] = row['Condition'].replace('IFW_PREVIOUS', 'IFW_SHIPPING_304')
    rows['InstallExecuteSequence'].extend([
        dict(Action='InstallExecute', Condition='', Sequence='6500'),
        dict(Action='TrialFailure', Condition='NOT Installed AND IFW_ROLLBACK = "1"', Sequence='6501')])
    rows['CustomAction'].append(dict(Action='TrialFailure', Type='19', Source='', ExtendedType='',
                                     Target='Requested private successor rollback after InstallExecute.'))
    return rows


def read(path):
    with tempfile.TemporaryDirectory() as work:
        return {name: table(path, name, cwd=work) for name in sorted(TABLES | {'_Tables', '_Columns'})}


def verify(source, trial, repeat):
    source, trial, repeat = (path.resolve(strict=True) for path in (source, trial, repeat))
    require(sha(source.read_bytes()) == ORIGINAL, 'Different x64 source')
    require(not trial.samefile(repeat) and trial.read_bytes() == repeat.read_bytes(), 'Two identical builds required')
    left, right = (dict(members(path, 'Compound')) for path in (source, trial))
    require(left.keys() == right.keys() and all(left[n] == right[n] for n in (GUARD, CAB)),
            'Changed streams, guard or cabinet')
    require(summary(trial) == {**summary(source), '3': NAME, '9': PACKAGE}, 'Changed summary')
    after = read(trial)
    for name, rows in expected(read(source)).items():
        require(sorted(rows, key=repr) == sorted(after[name], key=repr), 'Unexpected change to ' + name)
    require(sha(trial.read_bytes()) == TRIAL, 'Unreviewed trial bytes')
    return dict(originalSha256=ORIGINAL, sha256=TRIAL, repeatedSha256=TRIAL,
                cabinetSha256=sha(right[CAB]), guardSha256=sha(right[GUARD]),
                columns=len(after['_Columns']), tables=len(after['_Tables']), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'trial', 'repeat'):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), sort_keys=True))
