"""Replay private direct and interrupted installed-profile reports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re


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
REMOTE = 'offline-switch-test'
SIGNED = {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
ORIGIN_ERRORS = {
    'priorRef': 'does not advertise',
    'commitSignedOnlyByAnotherKey': 'public key',
    'unsignedCommit': 'signature',
    'signedSummaryStillAdvertisesPriorRef': 'does not advertise',
    'unsignedSummary': 'summary.sig',
    'gpg-verifyDisabled': 'must verify',
    'gpg-verify-summaryDisabled': 'must verify',
}


def require(valid, label):
    if not valid:
        raise ValueError('Different installed handover evidence: ' + label)


def package_digest(package):
    return sha256(json.dumps(package, sort_keys=True).encode()).hexdigest()


def status(record, expected, label):
    require(type(record.get('exit')) is int and record['exit'] == expected, label)


def refusal(result, key, field='message'):
    """The host updater and the worker return 1 for an ordinary refusal."""
    record = result[key]
    status(record, 1, key)
    message = record.get(field)
    require(isinstance(message, str) and message.strip(), key)
    return message


def signed_origin(result):
    """Repeat the seven signed_origin.prepare_update controls against the same deployment."""
    origin = result['testOrigin']
    require(origin['policy'] == SIGNED and re.fullmatch('[A-F0-9]{40}', origin['fingerprint']), 'test origin')
    controls = result['originRefusals']
    require(controls.keys() == ORIGIN_ERRORS.keys(), 'origin controls')
    baseline = controls['priorRef']
    deployed = baseline['deployment']
    require(deployed['commit'] == SHIPPING and deployed['origin'] == REMOTE
            and re.fullmatch('[0-9a-f]{64}', baseline['keyringSha256']), 'origin deployment')
    for label, reason in ORIGIN_ERRORS.items():
        policy = SIGNED.copy()
        if label.endswith('Disabled'):
            policy[label.removesuffix('Disabled')] = 'false'
        row = controls[label]
        require(reason in refusal(controls, label, 'error').lower() and row['deployment'] == deployed
                and row['keyringSha256'] == baseline['keyringSha256'] and row['signingPolicy'] == policy, label)


def restore_refusal(result):
    """Distinguish a live lock refusal from a process guard followed by a separate lock test."""
    message = refusal(result, 'restoreWhileWatching')
    lock_message = 'The Flatpak profile is in use. Close its editor and worker before switching.'
    locked = message in ('The Flatpak profile is in use.', lock_message)
    if locked and 'restoreLiveEvidence' not in result:
        # Historical reports have only the live lock refusal.
        require('separateSharedLockRefusal' not in result, 'incomplete restore evidence')
        return
    observed = result.get('restoreLiveEvidence')
    require(isinstance(observed, dict) and observed.get('markerBusy') is True, 'restore while watching')
    require('separateSharedLockRefusal' in result and refusal(result, 'separateSharedLockRefusal') == lock_message,
            'isolated profile lock')
    if locked:
        return
    live = result['sessions'][1]
    require(live['pid'] != live['workerPid'], 'live watcher identity')
    probes = observed.get('probes')
    require(isinstance(probes, list) and len(probes) == 2, 'live image probes')
    for role, probe in zip(('pid', 'workerPid'), probes):
        pid = live[role]
        require(type(pid) is int and pid > 0 and isinstance(probe, dict)
                and type(probe.get('pid')) is int and type(probe.get('exit')) is int
                and probe == dict(role=role, pid=pid, exit=1, output='',
                                  error=f'readlink: /proc/{pid}/exe: Permission denied'), 'live host image')
    require(message in {
        f"Cannot verify the executable of a matching process (PID {probe['pid']}). Close any running "
        "Immich Folder Watch sessions or retry from a host session with access to that process. "
        "Permission denied (os error 13)" for probe in probes
    }, 'live process refusal')


def desktop_refusals(result, sessions):
    """Bind the late .NET process refusal to the third signed desktop launch."""
    for session in sessions:
        status(session, 0, 'desktop exit')
        pid = session['gui']['pid']
        require(session['architecture'] == 'x86_64' and type(pid) is int and pid > 0 and session['instance'],
                'desktop identity')
    require('close' in refusal(result, 'runningPredecessor').lower(), 'running predecessor')
    late = refusal(result, 'latePredecessor')
    pid = sessions[2]['gui']['pid']
    require('.net' in late.lower() or f'matching process (PID {pid})' in late
            or ('Permission denied' in late and 'Permission denied' in result['latePredecessor']['hostImageProbe']),
            'late predecessor')
    restore_refusal(result)


def writer_exclusion(result, second):
    """Match the original trust settings and the refusals before and after the writer switch."""
    require(second['signedPredecessor'] == SHIPPING and second['origin'] == REMOTE
            and second['signingPolicy'] == SIGNED and second['fingerprint'] == result['testOrigin']['fingerprint']
            and second['keyring'] == result['originRefusals']['priorRef']['keyringSha256'], 'upgrade origin')
    live = refusal(second, 'activeWatcher').lower()
    require(any(reason in live for reason in ('close', 'running', 'busy', 'in use')), 'active watcher')
    require('unapproved' in refusal(second, 'staleOrigin').lower(), 'stale origin')
    refusal(second, 'unsignedSummary')
    destination = result['sessions'][0]['destination']
    pending = refusal(second, 'beforeConfirmation')
    require(destination and destination in pending and '--update-imported-profile --from-origin' in pending
            and destination in refusal(second, 'oldRust'), 'writer exclusion')
    status(second['repeatConfirmation'], 0, 'repeat confirmation')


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
    signed_origin(result)
    desktop_refusals(result, report['desktopSessions'])
    donor = result['donorRows']
    require([r['asset_id'] for r in donor['sync_entries']] == ['signed-first-id'], 'donor')
    rows = starts(result, initial)
    appended(donor, rows, 'installed-rust-id')
    if upgrade:
        require(package_digest(initial) == predecessor, 'upgrade predecessor')
        second = result['secondRustPackage']
        interruption = second['interruption']
        pending = interruption['pending']
        require(interruption['stoppedHostExit'] == -9 and interruption['installed']['commit'] == target['commit']
                and interruption['installed']['origin'] == REMOTE and pending['state'] == 'updating'
                and pending['format'] == 'ifw-flatpak-writer-update-v2'
                and re.fullmatch('[0-9a-f]{64}', pending['generation'])
                and re.fullmatch('origin:[0-9a-f]{64}', pending['sourcePolicy'])
                and pending['fromCommit'] == initial['commit'] and pending['toCommit'] == target['commit']
                and pending['fromWorkerSha256'] == initial['files'][WORKER]
                and pending['toWorkerSha256'] == target['files'][WORKER]
                and second['ready'] == dict(pending, state='ready'), 'interrupted update')
        writer_exclusion(result, second)
        require(result['sessions'][0]['selection'] == second['sessions'][0]['selection'], 'profile')
        updated = starts(second, target)
        appended(rows, updated, 'second-installed-rust-id')
        rows = updated
    require(result['firstReturnedRows'] == rows, 'signed return')
    appended(rows, result['finalRows'], 'signed-return-id')
    require(result['uploadCount'] == (4 if upgrade else 3), 'uploads')
    responses = [code for method, path, code in result['lastSignedStartRequests']
                 if (method, path) == ('POST', '/api/assets')]
    require(responses == [400]
            and result['lastSignedUploadProbe'] == dict(kind='empty-permission-probe', bodyBytes=84, status=400),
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
