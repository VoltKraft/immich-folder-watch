"""Replay private direct and interrupted installed-profile reports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


SHIPPING = 'abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da'
# Canonical JSON hashes of the authenticated x64 Flatpak build.json documents.
CONTROL = '0aab0cb193acf4cd47fc683dc0902c374660d1fdaec14ab208cb5b53fac3deb1'
CANDIDATE = 'c9e98b592836577dbdf2d12c27ae7d1ec186c0e3322569350e23f9c938bc53d7'
STOP_REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
PAIRED_REVISION = 'af03720db80a6bea63d3183c8def3a8851b4f468'
PAIRED = '6624a63b64021eb649cf2cb4109e9da56bb55cbeb381e6f90f8f7400662bee15'
RUNTIME_REVISION = 'c77a5a00379ad3899d7860458a85ad81f07f77d2'
RUNTIME = '8314b42f784e44e70ad7bba6b26c5f640b9715bf3e17ea1365653728ebd31046'
DIVISION_REVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
DIVISION = '8d23a2a1fd3055bdd49156bbb7560552b33b3a5bdce69e8413cccc66b76f3d70'
DATABASE_REVISION = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
DATABASE = 'ed5fa0abff26caded8024acfb1fa6aa905e825aa23178a90478ff8a620cb0c5d'
NAMED_REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
NAMED = 'c96889428d23de4b57f49ba369a467b351d23cfd8ae2b35246eb42f0e6eeb748'
REVISIONS = (STOP_REVISION, PAIRED_REVISION, RUNTIME_REVISION, DIVISION_REVISION, DATABASE_REVISION, NAMED_REVISION)
WORKER = 'bin/immich-folder-watch-worker'
EDITOR = 'bin/immich-folder-watch'


def require(valid, label):
    if not valid:
        raise ValueError('Different installed handover evidence: ' + label)


def package_digest(package):
    return sha256(json.dumps(package, sort_keys=True).encode()).hexdigest()


def appended(before, after, asset):
    prior = before['sync_entries']
    current = after['sync_entries']
    require(len(current) == len(prior) + 1 and current[:-1] == prior and current[-1]['asset_id'] == asset, 'mapping history')
    require([row['rowid'] for row in current] == list(range(1, len(current) + 1)), 'row IDs')
    old, = before['sync_account_status']
    new, = after['sync_account_status']
    require(new['last_successful_sync_utc'] > old['last_successful_sync_utc'], 'account clock')


def starts(evidence, package):
    first, again = evidence['sessions']
    for key in ('pid', 'workerPid', 'instance'):
        require(first[key] != again[key], 'repeated ' + key)
    for record in (first, again):
        require(record['worker'] == package['files'][WORKER] and record['editor'] == package['files'][EDITOR],
                'installed images')
    require(first['rows'] == again['rows'] and first['selection'] == again['selection'], 'restart')
    return again['rows']


def verify(inputs, report, upgrade, revision=STOP_REVISION):
    require(revision in REVISIONS, 'revision')
    predecessor, candidate = {
        STOP_REVISION: (CONTROL, CANDIDATE),
        PAIRED_REVISION: (CANDIDATE, PAIRED),
        RUNTIME_REVISION: (PAIRED, RUNTIME),
        DIVISION_REVISION: (RUNTIME, DIVISION),
        DATABASE_REVISION: (DIVISION, DATABASE),
        NAMED_REVISION: (DATABASE, NAMED),
    }[revision]
    initial = inputs['installedFlatpak']
    target = inputs.get('profileSuccessor') if upgrade else initial
    require(package_digest(target) == candidate, 'candidate')
    require(inputs['architecture'] == 'x86_64' and inputs['ostree'] == SHIPPING
            and inputs['workerSha256'] == initial['files'][WORKER]
            and inputs['installedProfileCopy'] is True and inputs['signedOriginUpdate'] is True, 'inputs')
    result = report['installedProfileCopy']
    require(report['completed'] is True and len(report['desktopSessions']) == 6
            and result['predecessor'] == SHIPPING
            and result['candidate'] == initial['commit'], 'deployment')
    require(('profileSuccessor' in inputs) == ('secondRustPackage' in result) == upgrade, 'trial')
    for key in ('runningPredecessor', 'latePredecessor', 'restoreWhileWatching'):
        require(result[key]['exit'] != 0, key)
    donor = result['donorRows']
    require([r['asset_id'] for r in donor['sync_entries']] == ['signed-first-id'], 'donor')
    rows = starts(result, initial)
    appended(donor, rows, 'installed-rust-id')
    if upgrade:
        require(package_digest(initial) == predecessor, 'upgrade predecessor')
        second = result['secondRustPackage']
        interruption = second['interruption']
        pending = interruption['pending']
        require(interruption['stoppedHostExit'] == -9 and pending['state'] == 'updating'
                and pending['fromCommit'] == initial['commit'] and pending['toCommit'] == target['commit']
                and pending['fromWorkerSha256'] == initial['files'][WORKER]
                and pending['toWorkerSha256'] == target['files'][WORKER]
                and second['ready'] == dict(pending, state='ready'), 'interrupted update')
        require(second['activeWatcher']['exit'] != 0 and second['oldRust']['exit'] != 0
                and second['repeatConfirmation']['exit'] == 0, 'writer exclusion')
        require(result['sessions'][0]['selection'] == second['sessions'][0]['selection'], 'profile')
        updated = starts(second, target)
        appended(rows, updated, 'second-installed-rust-id')
        rows = updated
    require(result['firstReturnedRows'] == rows, 'signed return')
    appended(rows, result['finalRows'], 'signed-return-id')
    require(result['uploadCount'] == (4 if upgrade else 3), 'uploads')
    require(result['lastSignedUploadProbe'] == dict(kind='empty-permission-probe', bodyBytes=84, status=400),
            'permission probe')
    return dict(revision=target['revision'], upgrade=upgrade, uploads=result['uploadCount'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    parser.add_argument('--upgrade', action='store_true')
    parser.add_argument('--revision', choices=REVISIONS, default=STOP_REVISION)
    args = parser.parse_args()
    metadata = (args.area / 'inputs.json').read_bytes()
    raw = (args.area / 'result.json').read_bytes()
    summary = verify(json.loads(metadata), json.loads(raw), args.upgrade, args.revision)
    print(json.dumps(dict(summary, inputsSha256=sha256(metadata).hexdigest(),
                          reportSha256=sha256(raw).hexdigest()), indent=2))
