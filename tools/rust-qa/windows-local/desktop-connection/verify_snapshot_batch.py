"""Replay a completed cold Windows batch from its retained ZIPs and host receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

import install
import snapshot_batch as batch


digest = install.bootstrap.digest
GIB = install.GIB
PREFIX = 'immich-folder-watch-windows-x64/'
WORKER = 'immich-folder-watch-worker.exe'
CONTROL_MEDIA = {
    'log-target': ('logTargetControl', 'log-target-control'),
    'offline-connection': ('connectionControl', 'connection-control'),
    'offline-membership': ('membershipControl', 'membership-control'),
    'membership-interruption': ('membershipControl', 'membership-control'),
}


def read(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def package(path, receipt):
    """Bind the Windows revision and each staged file to both original assembly hashes."""
    data = read(receipt)
    pin = batch.package_pin(path, receipt)
    require(re.fullmatch('[a-f0-9]{40}', pin['revision']), 'Invalid package revision.')
    entries = data['entries']
    with zipfile.ZipFile(path) as archive:
        names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
        expected = [PREFIX + name for name in (*entries, 'SHA256SUMS')]
        require(sorted(names) == sorted(expected), 'Unexpected package inventory.')
        sums = archive.read(PREFIX + 'SHA256SUMS').decode('utf-8').splitlines()
        require(sorted(sums) == sorted(h+'  '+n for n, h in entries.items()), 'Invalid package checksum list.')
        for name, checksum in entries.items():
            with archive.open(PREFIX + name) as member:
                require(hashlib.file_digest(member, 'sha256').hexdigest() == checksum, 'Package member changed.')
        require(archive.read(PREFIX+'REVISION.txt').decode('ascii').strip() == pin['revision'],
                'Package revision differs from the receipt.')
    return pin, entries


def control(inputs, controls, pin):
    trial = inputs['trial']
    required = batch.CONTROLS.get(trial)
    keys = {k for k in inputs if k.endswith('Control')}
    if trial == 'clock-notifications':
        expected = install.product_observer(trial)['CONTROL']
        require(keys == {'clockControl'} and inputs['clockControl'] == expected
                and inputs['files']['clock-control/'+WORKER] == expected['workerSha256']
                and pin['revision'] != expected['revision'] and pin['packageSha256'] != expected['packageSha256'],
                'Wrong clock control.')
        return expected['revision']
    if not required:
        require(not keys, 'Unexpected comparison input.')
        return None
    argument, selection = required
    key, folder = CONTROL_MEDIA[trial]
    require(keys == {key}, 'Missing or unexpected comparison worker.')
    previous, hashes = package(*batch.options(trial, controls)[argument])
    require(previous['revision'] == install.CONTROL_REVISIONS[selection] != pin['revision']
            and previous['packageSha256'] == install.CONTROL_PACKAGES[selection] != pin['packageSha256'],
            'Wrong earlier Windows package.')
    for member in (WORKER, 'REVISION.txt'):
        require(inputs['files'][folder+'/'+member] == hashes[member], 'Different staged control.')
    recorded = inputs[key].copy()
    if key == 'membershipControl':
        require(re.fullmatch('[a-f0-9]{32}', recorded.pop('nonce')), 'Invalid membership nonce.')
    require(recorded == dict(previous, workerSha256=hashes[WORKER]), 'Control differs from its original.')
    return previous['revision']


def extra_inventory(inputs, child, pin, hashes, ntfs_inputs, controls=install.REPO/'artifacts/rust/prototype'):
    """Rebuild the offline DVD inventory and compare any replacement observers."""
    trial = inputs['trial']
    if trial != batch.ntfs.MODE:
        require('ntfsInputs' not in inputs, 'Unexpected in-place comparison.')
    if trial != batch.CONSUMER:
        require('consumerSha256' not in inputs, 'Unexpected Job Notebook input.')
    expected = {'app/'+name: hashes[name] for name in install.PACKAGE_FILES}
    qa = install.QA
    if trial == batch.CONSUMER:
        expected['app/job-notebook.exe'] = batch.consumer_build(controls, pin, hashes)
        with tempfile.TemporaryDirectory() as tmp:
            expected.update(install.observer_files(Path(tmp), trial, None))
        observer = {}
    elif trial == 'session-end':
        reviewed = install.product_observer(trial)['reviewed_hashes']
        expected.update(reviewed(pin['revision'], pin['packageSha256'], inputs['files']))
        observer = {}
    elif trial in batch.STANDARD_OBSERVERS:
        params = {}
        if trial == 'clock-notifications':
            params['archive'] = batch.options(trial, controls)['clock_control']
        if trial == 'device-recovery':
            require(pin['revision'] in batch.DEVICE_COMPILERS, 'No matching device recovery compiler.')
            receipt = install.product_observer(trial)['RECEIPT']
            require(inputs['files'][receipt] == batch.DEVICE_COMPILERS[pin['revision']], 'Different device recovery build.')
            params['revision'] = pin['revision']
        with tempfile.TemporaryDirectory() as tmp:
            expected.update(install.product_observer(trial)['stage'](Path(tmp), **params))
        # Match each archived observer only to its original DVD and portable package.
        pair = batch.candidate_pair
        previous = {
            (pair.PARENT_EDIT, pair.PARENT_PACKAGE, 'clock-notifications'):
                ('candidate_pair.py', 'f170856660dd8630df3a9a9553d79f5f657cfb71c3bfa3c9474405d92d4df039'),
            (pair.PARENT_EDIT, pair.PARENT_PACKAGE, 'device-recovery'):
                ('device_recovery.py', 'e9948604eeef2ffc7c9c82e4454e759370f1e527b517acf93f95bacdd6c26027'),
            (pair.RUST_2862, pair.RUST_2862_PACKAGE, 'clock-notifications'):
                ('candidate_pair.py', 'd9363aa01f698641006da12e187f9e231fe4ccef233862faa7a021cf355c664c'),
            (pair.RUST_2862, pair.RUST_2862_PACKAGE, 'device-recovery'):
                ('device_recovery.py', '1600362d4d932134c5657a5e6031fb25f497b7af8b2f31c0b1b40749c79d4f2b'),
        }.get((pin['revision'], pin['packageSha256'], trial))
        if previous:
            name, archived = previous
            if inputs['files'].get(name) == archived:
                expected[name] = archived
        observer = {}
    elif trial == batch.ntfs.MODE:
        receipt, files = batch.ntfs_inventory(ntfs_inputs, pin, hashes)
        require(inputs['ntfsInputs'] == receipt, 'Staged in-place receipt changed.')
        expected.update(files)
        expected['kit/candidate.zip'] = pin['packageSha256']
        helper = 'upload_new_in_place.py'
        expected[helper] = digest(install.HERE/helper)
        for name in batch.ntfs.edit_scripts(pin['revision']):
            expected['kit/'+name] = digest(qa/name)
        # These two workers predate the second source order in the mapping observer.
        mapping_script = 'kit/upload_new_mapping_edits.py'
        earlier_mapping = '3a4b583ca674d4a32e0050fe96f304331a7fa1d2bdb93f116212a4141aeff052'
        if (pin['revision'] in (batch.ntfs.MAPPING_EDIT, batch.ntfs.INCOMPLETE_EDIT)
                and inputs['files'].get(mapping_script) == earlier_mapping):
            expected[mapping_script] = earlier_mapping
        # Older media can only replay helpers that performed all trials required for that product.
        original = '14359d70d8150e165084fd8a021386f624197dfaee1b618a558701d0e6bfbca9'
        queued = '2941e02cdf0630baa1fdef917dc8b8a42f74c81a69a3d05fa781ea94c56586e2'
        commit = 'd59da62004fef1d5a94d7eb2a173e373e9f4909ad33ba3d362537989e67bc372'
        mapping = 'd9baa3198ec5a3d04fed9fa22e01d37d09c3506da8eb6b2128a132f5b6aa85b9'
        incomplete = '4e667804ffbc32de17aa67f47d7191fe5771b6aa0cf0af9353aedf55e8554896'
        overlap = 'c137be880e51543ab8a94c023a975f2419c6debb1d0e041143ca359b55f0632d'
        parent = '51e66438413222df4508688b3f7dfd4afb7d914b2ac804fda0117d935038cc6c'
        rust_2862 = '1f5fa91dc92fecf443cf202b72023d8e846b1de1d68c23e267ac4998b3aa5727'
        allowed = {batch.ntfs.RUST_2930: (),
                   batch.ntfs.RUST_2862: (rust_2862,) if pin['packageSha256'] == batch.candidate_pair.RUST_2862_PACKAGE else (),
                   batch.ntfs.PUBLICATION_EDIT: (),
                   batch.ntfs.HANDOFF_EDIT: (),
                   batch.ntfs.SEPARATION_EDIT: (),
                   batch.ntfs.WAL_EDIT: (),
                   batch.ntfs.NTFS_EDIT: (),
                   batch.ntfs.CLOSE_EDIT: (),
                   batch.ntfs.PARENT_EDIT: (parent,) if pin['packageSha256'] == batch.candidate_pair.PARENT_PACKAGE else (),
                   batch.ntfs.BATCH_EDIT: (overlap,),
                   batch.ntfs.INCOMPLETE_EDIT: (incomplete, overlap),
                   batch.ntfs.MAPPING_EDIT: (mapping, incomplete, overlap),
                   batch.ntfs.COMMIT_EDIT: (commit, mapping, incomplete, overlap),
                   batch.ntfs.QUEUED_EDIT: (queued, commit, mapping, incomplete, overlap)
                   }.get(pin['revision'], (original, queued, commit, mapping, incomplete, overlap))
        if inputs['files'].get(helper) in allowed:
            expected[helper] = inputs['files'][helper]
        for name in ('shipping-handover/windows/upload_new_ntfs.py', 'shipping-handover/windows/upload_order.py',
                     'shipping-handover/windows/remote_time.py', 'windows_editor.py', 'windows_guest.py',
                     'upload_queue_order.py', 'upload_new_replacement.py', 'overlapping_uploads.py',
                     'dotnet/OverlapReference.cs'):
            expected['kit/'+Path(name).name] = digest(qa/name)
        observer = {}
    elif trial in batch.PRESEAL:
        observer = {}
        if trial == 'offline-connection':
            for name in ('offline_connection_ui.py', 'offline_connection_ui.ps1'):
                observer[name] = digest(install.HERE/name)
            scripts = ('worker_flow.py', 'windows_editor.py', 'upload_new_stop.py', 'offline_connection_check.py',
                       'shipping-handover/windows/launch_controls.ps1')
        else:
            for name in ('config/defaults.written.yaml', 'sqlite/insensitive.sql'):
                observer['language-fixtures/'+name] = digest(install.REPO/'rust/tests/fixtures/legacy/windows'/name)
            scripts = ('windows_editor.py', 'windows_tray.py', 'worker_flow.py', *(
                'shipping-handover/windows/'+name for name in ('launch_controls.ps1', 'settings_controls.ps1',
                'build_language.py', 'build_language.ps1', 'notification_settings.ps1', 'notification_surface.ps1',
                'pending_scan.py', 'pending_scan.ps1')))
        observer.update({'tools/rust-qa/prototype/'+name: digest(qa/name) for name in scripts})
        expected.update(observer)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            observer = install.observer_files(Path(tmp), trial, None)
        # These four archived packages also ran with the earlier editor observer.
        pair = batch.candidate_pair
        editor = 'tools/rust-qa/prototype/windows_editor.py'
        earlier_editor = '9310b6b4074f55da80f3e38de2ec868f6e241145fabed46fb8b7546759fb3235'
        if (editor in observer and inputs['files'].get(editor) == earlier_editor
                and pin['revision'] in (pair.PREVIOUS, pair.DISCONNECT, pair.SESSION_MONITOR, pair.DIRECTORY_RECHECK)
                and pin['packageSha256'] == pair.PACKAGES[pin['revision']][0]):
            observer[editor] = earlier_editor
        expected.update(observer)
        if trial == 'screen-reader':
            # session.ps1 aborts before requesting a replacement on a reader failure.
            require(not child.get('observerFailures'), 'Unexpected screen reader failure.')
            observer = {}
    if trial in CONTROL_MEDIA:
        # control() checked the original archived worker and marker. Retries contain neither.
        _, folder = CONTROL_MEDIA[trial]
        for name in (WORKER, 'REVISION.txt'):
            key = folder+'/'+name
            expected[key] = inputs['files'][key]
    require(inputs['files'] == expected, 'Unexpected staged observer inventory.')
    require(all(observer and retry == observer for retry in child.get('retryInputs', {}).values()),
            'Unexpected replacement observer.')
    manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n'
    require(hashlib.sha256(manifest.encode()).hexdigest() == inputs['manifestSha256'],
            'Observer manifest differs from the recorded inputs.')


def native_result(folder, inputs, child, pin):
    if inputs['trial'] == batch.ntfs.MODE:
        require(child.get('ntfsComparisonAccepted') is True and 'ntfsComparisonError' not in child
                and 'nativeDesktopSha256' not in child, 'NTFS comparison was not confirmed.')
        raw = folder/'native-ntfs-upload-new-in-place.json'
        checksum = child['nativeNtfsSha256']
    else:
        raw = folder/'native-com1-result.json'
        checksum = child['nativeDesktopSha256']
    result = read(raw)
    require(digest(raw) == checksum and result == read(folder/'result.json')
            and result.get('packageSha256', pin['packageSha256']) == pin['packageSha256'],
            'Native COM1 result differs from the recorded desktop result.')
    install.require_combined_checks(inputs, child)
    install.validate_result(inputs, child['desktop'], result)
    if inputs['trial'] == batch.CONSUMER:
        batch.consumer_staged(folder, inputs)
        batch.consumer_activity(child, result)
    if inputs['trial'] == 'session-end':
        install.verify_session_change(folder, child, result)
    return checksum


def boot(folder, trial, pin, ram):
    inputs = read(folder/'inputs.json')
    stats = read(folder/'installation.json')
    require(inputs['trial'] == stats['trial'] == trial and all(inputs[k] == v for k, v in pin.items())
            and inputs['isoSha256'] == install.bootstrap.ISO_SHA, 'Different package, trial or setup media.')
    require(stats['completed'] is True and stats['scratchRemoved'] is True and 'error' not in stats
            and stats['storage'] == 'encrypted-local' and stats['network'] == 'none'
            and stats['logicalDiskGiB'] == 42 and stats['compact'] is False
            and stats['imageIndex'] == 2 and stats['ramMiB'] == ram and stats['vcpus'] == 2
            and stats['qemuMemory'] == {'base-memory': ram*install.MIB, 'plugged-memory': 0},
            'Unexpected guest, RAM or scratch receipt.')
    disk = stats['encryptedDisk']
    require(disk['removed'] is True and disk['keyDestroyed'] is True
            and re.fullmatch(r'/proc/[1-9][0-9]*/fd/[0-9]+', disk['image'])
            and disk['filesystem'] in ('btrfs', 'xfs', 'ext2/ext3')
            and disk['keyStorage'] == 'sealed anonymous memfd' and disk['encryption'] == 'luks'
            and disk['format'] == 'qcow2' and disk['virtualBytes'] == 42*GIB
            and disk['reserveBytes'] == 8*GIB and disk['maxFileBytes'] == stats['diskFileLimit'] == 43*GIB,
            'Missing encrypted disk or key cleanup.')
    file_limit = disk['maxFileBytes'] - 64*install.MIB
    require(stats['reserveWatcherExit'] == 0 and not (folder/'resource-watcher-stop.json').exists()
            and stats['minDiskFree'] >= disk['reserveBytes'] and stats['minHostAvailable'] >= 4.65*GIB
            and stats['maxDiskFileLength'] <= file_limit and 'resourceAtStop' not in stats
            and stats['minTmpfsFree'] >= 3.35*GIB, 'Guest reached the host reserve.')
    samples = (folder/'resources.jsonl').read_text().splitlines()
    require(samples, 'Missing host resource samples.')
    for sample in map(json.loads, samples):
        require(sample['freeDiskBytes'] >= stats['minDiskFree'] and 0 < sample['fileLength'] <= stats['maxDiskFileLength']
                and sample['availableHost'] >= stats['minHostAvailable'] and sample['freeTmpfs'] >= stats['minTmpfsFree'],
                'Invalid host resource sample.')
    events = install.shutdown_events(folder/'qmp.jsonl')
    require(events == stats['shutdownEvents'] == [dict(guest=True, reason='guest-shutdown')]
            and stats['helperExit'] == dict(code=os.CLD_EXITED, status=0), 'Unexpected Windows shutdown.')
    return inputs, stats


def disk_state(state):
    require(state['healthy'] is True and state['backing'] is False
            and state['inode'] > 0 and 0 < state['bytes'] <= 43*GIB
            and all(re.fullmatch('[a-f0-9]{64}', state[key]) for key in ('firmwareSha256', 'encryptedSha256')),
            'Unverified or backed snapshot disk.')


def verify(path, receipt, output, trials, *, ram=3072, controls=install.REPO/'artifacts/rust/prototype',
           ntfs_inputs=None):
    """Replay with temporary observer files, leaving the original evidence untouched."""
    batch.check_trials(trials, controls, ntfs_inputs)

    def offline(folder, inputs, child, pin, hashes):
        previous = control(inputs, controls, pin)
        extra_inventory(inputs, child, pin, hashes, ntfs_inputs, controls)
        return dict(controlRevision=previous)

    return verify_batch(path, receipt, output, trials, ram, offline)


def verify_batch(path, receipt, output, trials, ram, verify_child, *, guest_modes=None):
    """Replay the common cold setup, encrypted copies, native observations and shutdowns."""
    require(__debug__, 'Run without Python optimization so all observer assertions execute.')
    pin, hashes = package(path, receipt)
    base, stats = boot(output, 'snapshot-base', pin, ram)
    require(('wpfSetup' in base) == (guest_modes is not None), 'Different pre-login setup.')
    require(stats['trials'] == stats['passed'] == list(trials) and stats['snapshotRequested'] is True
            and stats['seedEjected'] is True and stats['lastPhase'] == 'PROVISION'
            and 'desktop' not in stats and 'uiResultAccepted' not in stats,
            'Unexpected pre-login state or incomplete batch.')
    events = map(json.loads, (output/'qmp.jsonl').read_text().splitlines())
    require(any(e['event'] == 'DEVICE_TRAY_MOVED' and e['data'].get('id') == 'seed-disc'
                and e['data']['tray-open'] is True for e in events), 'Setup disc ejection was not observed.')
    require(base['files']['python.zip'] == install.bootstrap.PYTHON_SHA, 'Different embedded runtime.')
    if any(t in (*batch.EXTRA_OBSERVERS, 'session-end', batch.CONSUMER) for t in trials):
        seed = {name: digest(install.HERE/name) for name in ('provision.ps1', 'session.ps1', 'clear-logon.ps1')}
        seed.update({'finish.ps1': digest(install.CORE/'finish.ps1'), 'python.zip': install.bootstrap.PYTHON_SHA})
        require(base['files'] == seed, 'Different standard-user provisioning.')
    snapshot = stats['snapshot']
    require(snapshot['verifiedAfterBatch'] is True and snapshot['storageCounters'], 'Unverified batch baseline.')
    for counters in snapshot['storageCounters'].values():
        require({'write_errs', 'read_errs', 'flush_errs', 'corruption_errs', 'generation_errs'} <= counters.keys()
                and counters['corruption_errs'] >= 0
                and all(v == 0 for k, v in counters.items() if k != 'corruption_errs'),
                'Unexpected storage error counters.')
    original = snapshot['original']
    disk_state(original)
    require(original['bytes'] == stats['encryptedDisk']['lastSample']['fileLength'], 'Different base length.')
    disks = {original['encryptedSha256']}
    scratch = {stats['scratch']}
    jobs = {}
    for trial in trials:
        folder = output/trial
        mode = trial if guest_modes is None else guest_modes[trial]
        inputs, child = boot(folder, mode, pin, ram)
        require(inputs['pythonSha256'] == install.bootstrap.PYTHON_SHA
                and re.fullmatch('[a-f0-9]{64}', inputs['observerDiscSha256'])
                and all(inputs['files']['app/'+k] == hashes[k] for k in install.PACKAGE_FILES),
                'Different staged desktop or worker.')
        details = verify_child(folder, inputs, child, pin, hashes)
        clone = child['encryptedDisk']['snapshot']
        state = clone['child']
        disk_state(state)
        require(clone['source'] == original and clone['compared'] is True
                and state['firmwareSha256'] == original['firmwareSha256']
                and state['inode'] != original['inode'] and state['encryptedSha256'] not in disks
                and child['encryptedDisk']['image'] != stats['encryptedDisk']['image']
                and child['scratch'] not in scratch, 'Changed source or reused snapshot.')
        disks.add(state['encryptedSha256'])
        scratch.add(child['scratch'])
        ready = read(folder/'desktop-ready.json')
        require(ready['scratch'] == child['scratch'] and ready['desktop'] == child['desktop']
                and child['lastPhase'] == 'READY' and child['shutdownAcknowledged'] is True
                and child['uiResultAccepted'] is True, 'Desktop was not confirmed.')
        checksum = native_result(folder, inputs, child, pin)
        jobs[trial] = dict(nativeSha256=checksum, inputsSha256=digest(folder/'inputs.json'),
                           installationSha256=digest(folder/'installation.json'), **details,
                           retries=len(child.get('retryInputs', {})))
    return dict(pin, ramMiB=ram, receiptSha256=digest(receipt), baseSha256=digest(output/'installation.json'),
                baseInputsSha256=digest(output/'inputs.json'), passed=list(trials), observations=jobs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'receipt', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('trials', nargs='+', choices=batch.TRIALS)
    parser.add_argument('--ram', type=int, choices=(2048, 3072, 4096), default=3072)
    parser.add_argument('--controls', type=Path, default=install.REPO/'artifacts/rust/prototype')
    parser.add_argument('--upload-new-ntfs-inputs', dest='ntfs_inputs', type=Path, nargs=2, metavar=('KIT', 'RECEIPT'))
    args = parser.parse_args()
    print(json.dumps(verify(args.package, args.receipt, args.output, args.trials,
                            ram=args.ram, controls=args.controls, ntfs_inputs=args.ntfs_inputs), separators=(',', ':')))
