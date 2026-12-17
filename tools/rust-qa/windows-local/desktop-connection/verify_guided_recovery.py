"""Replay a saved WPF handover and its requested NTFS recovery comparisons offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

import hot_handover
import hot_space
import install
import membership_interruption
from verify_snapshot_batch import WORKER, boot, digest, package, read, require


ARTIFACTS = install.REPO / 'artifacts/rust'
ZIP = 'immich-folder-watch-windows-x64.zip'
HANDOVER = runpy.run_path(str(install.QA / 'shipping-handover/windows/verify_fresh_handover.py'))
ROLLBACK_RECEIPT = '5fc0bafec3159faf664d4f3c0916eff6cc1f390562d9b8d3495572acf016e62e'
CASES = {
    'hot-space': {'hotJournalControl'},
    'first-start': {'firstStartControl'},
    'membership-rollback': {'membershipControl', 'rollbackControl'},
}


def check_control(root, inputs, record, directory, selection=None):
    """Reopen the original archived worker, independently of the candidate receipt."""
    selection = selection or directory
    revision = install.CONTROL_REVISIONS[selection]
    archive = root / 'prototype' / revision[:7]
    pin, hashes = package(archive / 'windows-x64' / ZIP, archive / 'checks/windows-package.json')
    require(pin['revision'] == revision != inputs['revision']
            and pin['packageSha256'] == install.CONTROL_PACKAGES[selection] != inputs['packageSha256']
            and hashes[WORKER] != inputs['files']['app/' + WORKER],
            'Expected the distinct archived Windows worker.')
    require(all(record[key] == value for key, value in dict(pin, workerSha256=hashes[WORKER]).items())
            and all(inputs['files'][directory + '/' + name] == hashes[name] for name in (WORKER, 'REVISION.txt')),
            'The comparison worker differs from the original archive.')


def check_capture(inputs, folder, prefix, staged, expected):
    require(staged == expected, 'The captured SQLite family changed.')
    for name, checksum in expected.items():
        require(digest(folder / name) == checksum == inputs['files'][prefix + name],
                'The staged database or journal differs from its capture.')


def check_volume(control):
    volume = control['spaceVolume']
    require(volume['imageBytes'] == hot_space.BYTES and volume['volumeLabel'] == hot_space.LABEL
            and re.fullmatch('[a-f0-9]{32}', volume['nonce']), 'Unexpected NTFS recovery volume.')


def check_first_ui(proof):
    default = proof['ordinaryDefault']
    if 'retained' not in default:  # Older observers used the foreground mouse.
        return {}
    sessions = default['editors'] + proof['current']['editors']
    actions = [session.get('foldersAction') for session in sessions]
    require(len(actions) == 4 and all(action in ('Toggle', 'Invoke') for action in actions),
            'Missing Folders action on one of the four editor starts.')
    old = default['retained']
    if old is not None:
        names = {'prototype-v1', 'active/config.yaml', 'active/sync-state.db'}
        require(old.keys() == default['files'].keys() == names
                and all(old[key]['identity'] != default['files'][key]['identity'] for key in names),
                'The retried default profile must be distinct from the retained one.')
    return dict(foldersActions=actions, retainedDefault=old is not None)


def check_hot(root, inputs, result):
    control = inputs['hotJournalControl']
    check_volume(control)
    check_control(root, inputs, control, 'hot-journal-control')
    check_control(root, inputs, control['spaceWorker'], 'hot-journal-control/space-worker', 'space-worker')
    folder = root / 'rw03-mapping-interruption/ea8b464'
    receipt = folder / 'verified.json'
    require(digest(receipt) == hot_handover.CAPTURE_RECEIPT, 'Unexpected journal capture receipt.')
    expected = {'verified.json': hot_handover.CAPTURE_RECEIPT}
    for name, source in read(receipt)['cases'].items():
        case = result['hotJournalReplay']['cases'][name]
        for field, suffix in (('modifiedMain', ''), ('hotJournal', '-journal')):
            require(case[field] == source[field], 'The guest replayed a different journal pair.')
            expected[name + '/interrupted/state.db' + suffix] = source[field]
    check_capture(inputs, folder, 'hot-journal-control/captures/', control['captures'], expected)
    current = result['boundedRecoverySpace']['current']
    require(current['worker']['workerSha256'] == result['sha256'][WORKER], 'Wrong recovery worker.')
    return dict(captures=len(result['hotJournalReplay']['cases']), refusals=len(current['refusals']),
                uploads=current['uploads'])


def check_membership(root, run, inputs, stats, result):
    control = inputs['membershipControl']
    require(re.fullmatch('[a-f0-9]{32}', control['nonce']), 'Invalid membership nonce.')
    check_control(root, inputs, control, 'membership-control', 'membership-interruption')
    rollback = inputs['rollbackControl']
    check_control(root, inputs, rollback, 'rollback-control')
    folder = root / 'prototype/7de7cdf/checks/windows-guided-handover/native-after-move-sqlite'
    receipt = folder / 'evidence.json'
    require(digest(receipt) == ROLLBACK_RECEIPT, 'Unexpected NTFS interruption receipt.')
    expected = {name: data['sha256'] for name, data in read(receipt)['files'].items()}
    expected['evidence.json'] = ROLLBACK_RECEIPT
    check_capture(inputs, folder, 'rollback-control/family/', rollback['files'], expected)
    path = run / 'native-com1-membership.json'
    require(digest(path) == stats['nativeMembershipSha256']
            and stats['membershipGuidedSha256'] == stats['nativeDesktopSha256'],
            'The membership observation does not belong to this handover.')
    report = read(path)
    require(report['sha256'] == result['sha256'], 'Different application in the membership trial.')
    membership_interruption.verify(inputs, report)
    install.verify_rollback_replay(inputs, report['rollbackReplay'])
    return dict(nativeSha256=stats['nativeMembershipSha256'],
                sourceModes={k: v['sourceMode'] for k, v in report['cases'].items()},
                uploads=[s['uploaded'] for s in report['rollbackReplay']['report']['recovery']['scans']])


def verify(run, msi, payload, revision, cases, *, root=ARTIFACTS, ram=3072):
    require(__debug__, 'Run without optimization to enable all observer assertions.')
    require(cases and len(set(cases)) == len(cases) and set(cases) <= CASES.keys(),
            'Select distinct guided recovery cases.')
    pin, hashes = package(payload / ZIP, payload / 'windows-package.json')
    require(pin['revision'] == revision, 'The ZIP is not the requested candidate revision.')
    inputs, stats = boot(run, 'guided-handover', pin, ram)
    required = set().union(*(CASES[name] for name in cases))
    require(required == {k for k in inputs if k.endswith('Control')},
            'The recorded controls differ from the requested recovery cases.')
    require(inputs['pythonSha256'] == install.bootstrap.PYTHON_SHA
            and inputs['files']['powershell.zip'] == HANDOVER['PWSH']
            and all(inputs['files']['app/' + key] == hashes[key] for key in install.PACKAGE_FILES),
            'Unexpected staged runtime or application.')
    # Recreate the original observer manifest with the recorded file order and bytes.
    manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n'
    require(hashlib.sha256(manifest.encode()).hexdigest() == inputs['manifestSha256'],
            'The job manifest differs from the recorded inputs.')
    HANDOVER['verify_encrypted_guest'](stats, 'none')
    native = run / 'native-com1-result.json'
    result = read(native)
    require(stats['seedEjected'] is True and stats['nativeDesktopSha256'] == digest(native)
            and result == read(run / 'result.json') and stats['shippingReceipts'] == result['msi'],
            'Missing or inconsistent original COM1 or MSI observations.')
    summary = HANDOVER['verify'](run, msi, payload / ZIP, guest_ram_mib=ram)
    # Reapply the same first-profile, journal replay and low-space checks used at guest exit.
    install.validate_result(inputs, stats['desktop'], result)
    observations = {}
    if 'first-start' in cases:
        control = inputs['firstStartControl']
        check_volume(control)
        check_control(root, inputs, control, 'first-start-control')
        new = result['firstProfile']['current']
        observations['first-start'] = dict(available=new['space']['available'],
                                            **check_first_ui(result['firstProfile']),
                                            uploads=[new['transfer'][k] for k in ('resumedUploads', 'repeatUploads')])
    if 'hot-space' in cases:
        observations['hot-space'] = check_hot(root, inputs, result)
    if 'membership-rollback' in cases:
        observations['membership-rollback'] = check_membership(root, run, inputs, stats, result)
    return dict(summary, nativeSha256=stats['nativeDesktopSha256'], recovery=observations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('msi', type=Path, help='Original 3.0.4 x64 MSI')
    parser.add_argument('payload', type=Path, help='Directory with the x64 ZIP and windows-package.json')
    parser.add_argument('revision', help='Expected full candidate commit')
    parser.add_argument('cases', choices=CASES, nargs='+')
    parser.add_argument('--artifacts', type=Path, default=ARTIFACTS)
    parser.add_argument('--guest-ram-mib', type=int, default=3072, choices=(2048, 3072, 4096))
    args = parser.parse_args()
    print(json.dumps(verify(args.run, args.msi, args.payload, args.revision, args.cases,
                            root=args.artifacts, ram=args.guest_ram_mib), indent=2))
