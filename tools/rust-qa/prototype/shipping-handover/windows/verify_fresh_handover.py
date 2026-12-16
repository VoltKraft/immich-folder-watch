"""Reconcile the fresh Windows WPF/Rust/WPF trial with its original release and portable ZIP."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import zipfile


RELEASE = Path(__file__).resolve().parents[4] / 'RustCompatibilityOracle/installed/release.json'
reservation = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'successor_reservation.py'))
verify_reservation = reservation['verify_reservation']
WPF = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
PWSH = '7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f'
ORIGINALS = (
    ('seed', 'from-dotnet.jpg', 'old-wpf-asset', b'first original from the installed .NET desktop\n'),
    ('rust', 'guided-rust.jpg', 'guided-rust-asset', b'\xff\xd8new original after the guided WPF import\xff\xd9'),
    ('return', 'after-return.jpg', 'after-return-id', b'third original uploaded only by the reinstalled .NET worker\n'),
)
TABLES = {'sync_entries', 'sync_account_status', 'sync_timestamp_repairs', 'owned_albums'}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_transfers(result):
    stages = result['rows']
    desktop = result.get('desktopReturn')
    assert stages['rust'] == stages['restored'] == stages['wpfBeforeWitness']
    assert stages['returned'] == stages['wpfReopened']
    originals = list(ORIGINALS)
    phases = ['seed', 'rust', 'returned']
    photos = dict(result['photos'])
    if 'wpfRdpGuard' in result:
        assert not desktop and 'repeat' not in result
        photos['rdp'] = result['wpfRdpGuard']['photo']
        originals.insert(2, ('rdp', 'rdp-rust.jpg', 'rdp-rust-asset', b'\xff\xd8cross-session Rust upload after WPF Quit\xff\xd9'))
        phases.insert(1, 'reopened')
    elif desktop:
        assert desktop['rejectedRows'] == stages['reopened'] and desktop['exportsAfterRefusal'] == 0
        assert desktop['rejectedJournal'] and desktop['generation'] == result['checkpoint'] and desktop['copy'] == result['restoredCopy']
        acl = desktop['windowsAcl']
        assert acl['protectedRoot'] and acl['inheritedMembers'] and acl['parentGuestsExcluded'] and acl['principalCount'] == 3
        assert {'S-1-5-18', 'S-1-5-32-544'} < set(acl['principals']) and len(acl['principals']) == 3
        photos['final'] = desktop['photo']
        originals.insert(2, ('final', 'queued-before-return.jpg', 'gui-final-scan-asset',
                             b'\xff\xd8new arrival before returning the profile to WPF\xff\xd9'))
        phases.insert(1, 'reopened')
        attempts = desktop['requests']
        assert len(attempts) >= 2 and all(r['status']==503 for r in attempts[:-1]) and attempts[-1]['status']==201
        assert all(r['sha256']==photos['final']['sha256'] and r['bytes']==photos['final']['bytes'] for r in attempts)
        ui = desktop['ui']
        assert ui['hwnd'] and ui['exit']==0 and ui['watcherPid']==ui['cancelledWatcherPid']
        assert ui['directory']==desktop['copy']['directory'] and ui['refusal'] and ui['reason'] and ui['success']
    else:
        assert stages['rust'] == stages['reopened']
    previous, clocks, file_ids = [], [], set()
    for stage, original in zip(phases, originals, strict=True):
        phase, name, asset, data = original
        rows = stages[stage]
        assert set(rows) == TABLES
        entries = rows['sync_entries']
        assert len(entries) == len(previous) + 1 and entries[:-1] == previous
        row = entries[-1]
        assert (row['relative_path'], row['asset_id'], row['direction'], row['status']) == (name, asset, 0, 0)
        assert not rows['sync_timestamp_repairs'] and not rows['owned_albums']
        clock, = rows['sync_account_status']
        assert all(r['account_scope'] == clock['account_scope'] for r in entries)
        stamp = clock['last_successful_sync_utc']
        assert re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', stamp)
        assert not clocks or clocks[-1] < stamp
        clocks.append(stamp)
        photo = photos[phase]
        assert PureWindowsPath(photo['path']).name == name and row['file_size'] == photo['bytes'] == len(data)
        assert photo['sha256'] == hashlib.sha256(data).hexdigest() and photo['ntfsId'] > 0
        file_ids.add(photo['ntfsId'])
        previous = entries
    assert len(file_ids) == len(originals)
    bodies = result['uploads']
    expected = {key: [] for key in ('seed', 'reject', 'import', 'reopen', 'checkpoint', 'return', 'wpfReopen')}
    if 'wpfRdpGuard' in result:
        expected['rdp'] = [photos['rdp']['sha256']]
    if desktop:
        del expected['checkpoint']
    for transfer, phase in [('seed', 'seed'), ('import', 'rust'), ('return', 'return')]:
        expected[transfer] = [result['photos'][phase]['sha256']]
    assert bodies == expected
    return clocks


def verify_desktops(result, clocks):
    source, dest = (PureWindowsPath(result[key]) for key in ('source', 'destination'))
    assert source.name == 'Immich Folder Watch' and source.with_name('immich-folder-watch-imported') == dest
    assert result['claim']['source'] == str(source) and result['claim']['destination'] == str(dest)
    rust = result['rust']
    sessions = [rust[k] for k in ('rejected', 'imported', 'reopened')]
    assert len({s['pid'] for s in sessions}) == 3
    assert all(s['hwnd'] and s['exit'] == 0 and '--profile' not in s['command'] for s in sessions)
    for ui in sessions[:2]:
        prompt = ui['prompt']
        assert (prompt['source'], prompt['destination']) == (str(source), str(dest))
        assert prompt['confirm'] and prompt['sourceLabel'] and prompt['destLabel']
    rejected, imported, reopened = sessions
    assert 'MSI' in rejected['rejection']
    assert rejected['afterRefusal'] == dict(defaultExists=False, destinationExists=False, registryExists=False, watcherCount=0)
    assert '1 uploaded' in imported['newScan']
    for i, ui in enumerate((imported, reopened)):
        assert ui['clock'].endswith(clocks[i]) and f'{i+1} unchanged' in ui['initialScan'] and '0 uploaded' in ui['initialScan']
        assert str(dest) in ui['watcher']['command'] and result['claimSha256'] in ui['watcher']['command']
    assert reopened['watcher']['pid'] != imported['watcher']['pid']
    wpf = [result['wpf'][s] for s in ('seed', 'returned', 'reopened')]
    assert len({(s['pid'], s['created']) for s in wpf}) == 3
    for session in wpf:
        assert 'verifiedHighlightedCommandId=3; nativeMouseClick' in session['interaction']
    for session, stamp in zip(wpf[1:], clocks[-2:], strict=True):
        assert 'Persistent reconciliation for uploadAll queued 0 changed file(s)' in session['initialScan']
        display = session['visibleClock']
        assert (display['pid'], display['hwnd']) == (session['pid'], session['root'])
        # The disposable Windows image is provisioned in UTC.
        assert display['text'] == display['expected'] == datetime.fromisoformat(stamp).strftime('%d.%m.%Y %H:%M:%S')


def verify_files(result):
    assert result['donorBefore'] == result['donorAfter'] and {'config.yaml', 'sync-state.db'} <= result['donorBefore'].keys()
    generation, copy = result['checkpoint'], result['restoredCopy']
    for key in ('sequence', 'profileId', 'configSha256', 'databaseSha256'):
        assert generation[key] == copy[key]
    assert generation['configSha256'] == result['donorBefore']['config.yaml'][1]
    assert re.fullmatch('[a-f0-9]{64}', generation['databaseSha256'])
    exported = PureWindowsPath(copy['directory'])
    assert exported.parent == PureWindowsPath(result['destination']) and exported.name.startswith('ifw-restored-')
    sequences = [int(s) for s in result['checkpointSequences']]
    assert sequences == sorted(set(sequences)) and int(copy['sequence']) == sequences[-1]


def verify_msi(stages, release, repeat):
    log_digests = set()
    expected = ['install', 'remove', 'reinstall']
    if repeat:
        expected.append('remove-again')
    assert set(stages) == set(expected)
    for name in expected:
        stage = stages[name]
        assert stage['stage'] == name and stage['exitCode'] == 0 and stage['msiSha256'] == release['sha256']
        assert stage['productCode'].upper() == '{50554B02-DB63-4388-A959-8F0B25856F5A}'
        present = name in ('install', 'reinstall')
        assert stage['productState'] == (5 if present else -1) and stage['imagePresent'] is present
        if present:
            assert stage['wpfSha256'] == WPF
        else:
            # Windows PowerShell 5.1 encoded an empty pipeline as {} in the first receipt.
            assert stage['wpfSha256'] in (None, {})
        if name != 'install':
            assert stage['actorSid'] == 'S-1-5-18'
        assert re.fullmatch('[a-f0-9]{64}', stage['logSha256'])
        log_digests.add(stage['logSha256'])
    assert len(log_digests) == len(expected)


def verify_rdp(inputs, desktop, result):
    """Require both live refusals in distinct interactive sessions of one account."""
    assert inputs['trial'] == 'guided-handover' and result['wpfSha256'] == WPF
    assert result['packageSha256'] == inputs['packageSha256']
    assert inputs['shipping']['powershellSha256'] == inputs['files']['powershell.zip'] == PWSH
    hashes = inputs['wpfRdpGuard']
    assert set(hashes) == {'service_rdp_workers.py', 'service_rdp.ps1', 'wpf_rdp.py'}
    assert all(re.fullmatch('[a-f0-9]{64}', value) for value in hashes.values())
    assert re.fullmatch('[a-f0-9]{64}', inputs['files']['cutover_profile.py'])
    assert re.fullmatch('[a-f0-9]{64}', desktop['rdpCertificateSha256'])
    assert desktop['administrator'] is False and desktop['user'].lower() == 'ifw-ui'
    assert desktop['preparationMediumAbsent'] is True and desktop['logonCleanup'] is True
    assert re.fullmatch(r'S-1-5-21-\d+-\d+-\d+-\d+', desktop['sid'])
    machine, rid = desktop['sid'].rsplit('-', 1)
    assert rid != '500' and result['msi']['install']['actorSid'] == machine + '-500'
    local = PureWindowsPath('C:/Users/ifw-ui/AppData/Local')
    assert PureWindowsPath(result['source']) == local/'Immich Folder Watch'
    assert PureWindowsPath(result['destination']) == local/'immich-folder-watch-imported'
    proof = result['wpfRdpGuard']
    remote = proof['remote']
    assert remote['admin'] is False and remote['protocol'] == 2 and remote['state'] == 0
    assert remote['sid'] == desktop['sid'] and remote['explorer'] > 0 and remote['explorer'] != desktop['explorer']
    assert proof['console'] == desktop['session'] > 0 and remote['session'] > 0 and remote['session'] != proof['console']
    adapter = result['msi']['install']['rdpAdapter']
    assert adapter['mac'] == '52-54-00-49-46-57' and adapter['pnp'].upper().startswith('PCI\\VEN_8086&DEV_10D3&')
    assert all(stage['rdpAdapter'] == adapter for stage in result['msi'].values())
    assert all(stage['authenticode'] == 'NotSigned' for stage in result['msi'].values())
    assert proof['installed'] == proof['retained'] and proof['installed']['count'] > 1
    assert re.fullmatch('[a-f0-9]{64}', proof['installed']['sha256'])
    refused, original = proof['refused'], proof['original']
    assert refused['pins'] == dict(revision=inputs['revision'], adapterMac='52:54:00:49:46:57', wpfRdpGuard=hashes,
                                   sha256=inputs['files']['app/immich-folder-watch.exe'],
                                   workerSha256=inputs['files']['app/immich-folder-watch-worker.exe'])
    assert refused['source'] == result['source'] and refused['destination'] == result['destination']
    assert refused['exit'] == 1 and refused['error'] == (
        'Quit the .NET application in all Windows sessions before using the imported profile.')
    assert refused['owner'] == dict(pid=original['pid'], created=original['created'], session=proof['console'], sha256=WPF)
    assert proof['originalUploads'] == [] and proof['stoppedRows'] == result['rows']['seed']
    assert proof['liveBefore'] == proof['liveAfter']
    for snapshot in (proof['installedDonor'], proof['liveBefore']):
        assert snapshot['config.yaml'] == result['donorBefore']['config.yaml']
        assert snapshot['sync-state.db'][0] == result['donorBefore']['sync-state.db'][0]
        assert all(ntfs > 0 and re.fullmatch('[a-f0-9]{64}', sha) for ntfs, sha in snapshot.values())
    area = PureWindowsPath(result['source']).parent/'IFW-QA/portable-import-test'
    assert original['initialScan'].endswith(f"Persistent reconciliation for uploadAll queued 0 changed file(s) from {area/'Pictures'}.")
    shown = original['visibleClock']
    assert (shown['pid'], shown['hwnd']) == (original['pid'], original['root'])
    stamp = result['rows']['seed']['sync_account_status'][0]['last_successful_sync_utc']
    assert shown['text'] == shown['expected'] == datetime.fromisoformat(stamp).strftime('%d.%m.%Y %H:%M:%S')
    blocked, held, stopped = (proof[k] for k in ('blocked', 'held', 'stopped'))
    assert blocked['session'] == proof['console'] and blocked['defaultGuidance'] in ('de', 'en')
    assert blocked['sha256'] == WPF and PureWindowsPath(blocked['app']) == area/'retained-wpf/ImmichFolderWatch.exe'
    assert (blocked['pid'], blocked['hwnd']) == (blocked['quit']['pid'], blocked['quit']['root'])
    assert blocked['uploadCountBefore'] == blocked['uploadCountAfter'] == 0
    for visit in original, blocked['quit']:
        assert visit['pid'] > 0 and visit['root'] and 'verifiedHighlightedCommandId=3; nativeMouseClick' in visit['interaction']
    assert refused['session'] == held['session'] == remote['session']
    assert refused['pid'] > 0 and held['pid'] > 0 and refused['pid'] != original['pid'] and held['pid'] != blocked['pid']
    births = [result['wpf']['seed'], original, refused, held, blocked['quit'], result['wpf']['returned'], result['wpf']['reopened']]
    assert all(0 < a['created'] < b['created'] for a, b in zip(births, births[1:]))
    cfg = result['donorBefore']['config.yaml'][1]
    for phase in ('imported', 'reopened'):
        visit = result['rust'][phase]
        assert visit['donorBefore'] == visit['donorAfter'] == result['rust']['imported']['donorBefore']
        assert [visit['donorBefore']['ntfsId'], visit['donorBefore']['sha256']] == result['donorBefore']['config.yaml']
        free, denied = dict(Read=0, Write=0), dict(Read=32, Write=32)
        assert visit['donorAccess'] == dict(before=free, monitoring=denied, beforeQuit=denied, released=free)
    assert proof['before'] == blocked['sharing'] == proof['after'] == dict(Read=32, Write=32, sha256=cfg)
    assert proof['released'] == dict(Read=0, Write=0, sha256=cfg)
    assert proof['ready'] == held == stopped['holder'] and held['unchanged'] == 2 and held['held'] == [33, 33]
    assert stopped['selection'] == result['claimSha256'] and re.fullmatch('[a-f0-9]{64}', stopped['selection'])
    assert len(stopped['locks']) == len(set(stopped['locks'])) == 2
    assert all(re.fullmatch('[a-f0-9]+:[1-9a-f][a-f0-9]*', lock) for lock in stopped['locks'])
    assert len({lock.split(':')[0] for lock in stopped['locks']}) == 1
    assert stopped['uploaded'] == 1 and stopped['exit'] == 0 and stopped['released'] == [0, 0]
    assert PureWindowsPath(proof['photo']['path']) == area/'Pictures/rdp-rust.jpg'


def verify_unregistered_copy(blocked, destination):
    ui = blocked['ui']
    assert type(blocked['retainedId']) is int and blocked['retainedId'] > 0
    assert blocked['posted'] == [] and not ui['startupLinks']
    assert ui['hwnd'] and ui['exit'] == ui['watcherCount'] == 0 and ui['mode'] == 'unregistered'
    expected = PureWindowsPath(destination).with_name('ifw-import-42-314')
    assert re.fullmatch(r'[A-Za-z]:', expected.drive) and expected.is_absolute()
    assert ui['stage'] in (str(expected), '\\\\?\\' + str(expected))
    assert (ui['reason'] == 'An unregistered copy interrupted the profile switch.' and 'Keep the copy.' in ui['advice']
            or ui['reason'] == 'Eine noch nicht registrierte Kopie blockiert den Profilwechsel.'
            and 'Bewahren Sie die Kopie auf.' in ui['advice'])


def verify_local_reservation(probe, worker, repeat):
    """Reconstruct the synthetic NTFS receipts from the real second-generation claim."""
    assert probe['simulated'] is True and probe['workerSha256'] == worker
    before = probe['before']
    assert before == probe['after'] and before['index'] == repeat['indexBefore']
    assert before['claimId'] == repeat['claimFileBefore'][0] and before['linkId'] == repeat['successorFile'][0]
    assert re.fullmatch('[a-f0-9]{64}', before['filesSha256'])
    old, new = repeat['priorClaim'], repeat['newClaim']
    for key, record in [('firstId', old), ('secondId', new)]:
        assert before[key] == int.from_bytes(bytes(record['destinationId'][8:]), 'big')
    ids = [before[k] for k in ('registryId', 'claimId', 'linkId', 'firstId', 'secondId')]
    ids += [probe['rootId'], probe['activeId'], probe['stageId'], probe['stageActiveId'],
            before['index']['directoryId'], before['index']['fileId']]
    assert all(type(i) is int and i > 0 for i in ids) and len(ids) == len(set(ids))
    shadow = PureWindowsPath(probe['shadow'])
    assert shadow.parent.parent == PureWindowsPath(new['destination']).parent/'IFW-QA/portable-import-test'
    assert shadow.name == 'second' and re.fullmatch('local-reservation-[a-z0-9_]{8}', shadow.parent.name)

    def identity(key):
        return new['destinationId'][:8] + list(probe[key].to_bytes(16, 'big'))

    def digest_object(obj):
        data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        return hashlib.sha256(data).hexdigest()

    orphan = dict(new, destination=str(shadow), destinationId=identity('rootId'), activeId=identity('activeId'))
    assert probe['orphanSha256'] == digest_object(orphan) != repeat['newClaimSha256']
    destination, stage = shadow.parent/'immich-folder-watch-imported-3', shadow.parent/'ifw-import-43-315'
    pending = dict(orphan, previousDestination=str(shadow),
                   retainedDestinations=[old['destination'], str(shadow)], previousSelection=probe['orphanSha256'],
                   destination=str(destination), stagingName=stage.name,
                   destinationId=identity('stageId'), activeId=identity('stageActiveId'),
                   sourceGeneration=hashlib.sha256(b'IFW synthetic third generation').hexdigest())
    assert probe['stageSha256'] == digest_object(pending)
    assert probe['rootSha256'] == digest_object(dict(activeId=identity('activeId'), successor=pending))
    assert probe['fenceSha256'] == digest_object(dict(format='ifw-retired-import-v1', successor=pending))
    assert 'disconnected successor records' in probe['offerRefusal']
    paths = dict(destination=destination, stage=stage)
    assert probe['controls'] == {key: dict(path=str(path/'child'), selection=None) for key, path in paths.items()}
    refusal = 'This folder belongs to the installed application. Choose a separate prototype profile.'
    expected = dict.fromkeys(('select-profile', 'describe'), refusal)
    assert probe['checks'] == {case: dict.fromkeys(paths, expected) for case in ('both', 'rootOnly', 'fenceOnly')}
    restore = dict.fromkeys(expected, 'Restore the previous import before choosing this directory.')
    assert probe['visibleStage'] == {case: dict.fromkeys(paths, restore) for case in ('receipt', 'missingReceipt')}
    assert probe['connectedRefusal'] == ('This location is reserved for an earlier import. '
                                         'Launch the desktop normally to open the current copy.')
    assert probe['connectedDamage'] == {case: dict(destination=expected, stage=restore)
                                        for case in ('damagedRoot', 'damagedFence')}


def verify_first_registration(probe, worker, claim_file, old):
    assert probe['workerSha256'] == worker
    before = probe['before']
    assert before == probe['after'] and before['claim'] == claim_file
    assert re.fullmatch('[0-9a-f]{64}', before['filesSha256'])
    assert before['witness'][1] == claim_file[1]
    ids = [before[k] for k in ('registryId', 'firstId', 'activeId')] + [claim_file[0], before['witness'][0]]
    assert all(type(i) is int and i > 0 for i in ids) and len(set(ids)) == len(ids)
    for key, field in (('firstId', 'destinationId'), ('activeId', 'activeId')):
        assert before[key] == int.from_bytes(bytes(old[field][8:]), 'big')
    expected = dict(path=old['destination'], selection=claim_file[1])
    assert probe['original'] == probe['older'] == probe['restored'] == expected
    for case, refusal in (
        ('missingClaim', 'Restore the original installed-profile registration before starting the desktop.'),
        ('missingBoth', 'Restore the missing registration for the existing imported profile.'),
    ):
        children = 'Restore the previous import before choosing this directory.'
        assert probe[case] == dict(ordinary=refusal, background=refusal, boundLogin=refusal, offer=refusal,
                                   successor=refusal, childSelection=children, childDescribe=children)
    sibling = probe['customSibling']
    path = PureWindowsPath(sibling['path'])
    assert path.parent == PureWindowsPath(old['destination']).parent and re.fullmatch('QA Archive [0-9a-f]{16}', path.name)
    original = sibling['before']
    assert original == sibling['moved'] == sibling['restored']
    assert original['firstId'] == before['firstId'] and original['activeId'] == before['activeId']
    assert re.fullmatch('[0-9a-f]{64}', original['filesSha256'])
    assert original['marker'][1] == hashlib.sha256(b'Immich Folder Watch imported profile v1\n').hexdigest()
    assert original['receipt'][1] == claim_file[1]
    missing = 'Restore the missing registration for the existing imported profile.'
    operations = ('ordinary', 'offer', 'successor')
    assert sibling['checks'] == dict.fromkeys(operations, missing)
    lease = probe['transferLock']
    assert lease['synthetic'] is True and lease['unlocked'] == lease['released'] == missing
    assert lease['checks'] == dict.fromkeys(
        operations, 'Quit the imported watcher and restore its missing registration before continuing.')
    assert lease['file'][1] == lease['original'][1] == hashlib.sha256(b'').hexdigest()
    ids.extend([original['marker'][0], original['receipt'][0], lease['registryId'],
                lease['file'][0], lease['original'][0]])
    reserved = probe['reservedNames']
    parent = PureWindowsPath(reserved['parent'])
    assert parent.parent.parent == PureWindowsPath(old['destination']).parent/'IFW-QA'/'portable-import-test'
    assert parent.name == 'profiles' and re.fullmatch('reserved-name-[a-f0-9]{16}', parent.parent.name)
    empty = reserved['before']
    assert empty['registryAndParentEmpty'] is True and re.fullmatch('[0-9a-f]{64}', empty['filesSha256'])
    ids.extend([empty['parentId'], empty['registryId']])
    reason = 'Choose a different profile name. This name is reserved for an interrupted import.'
    assert reserved['attempts'] == [dict(name=name, error=reason, after=empty)
                                    for name in ('ifw-import-42-314', 'IfW-ImPoRt-42-314')]
    assert all(type(i) is int and i > 0 for i in ids) and len(set(ids)) == len(ids)


def verify_retained_profiles(report, repeat):
    former = report['destination']
    offer = repeat['offer']
    assert offer['source'] == report['source'] and offer['previousDestination'] == former and not offer['resume']
    assert PureWindowsPath(offer['destination']).parent == PureWindowsPath(former).parent
    assert len({offer['destination'], former, report['source']}) == 3
    old, new = repeat['priorClaim'], repeat['newClaim']
    assert old == report['claim'] and new['previousDestination'] == former
    assert new['source'] == old['source'] and new['destination'] == offer['destination']
    assert new['sourceGeneration'] != old['sourceGeneration']
    assert new['previousSelection'] == repeat['priorClaimSha256'] == report['claimSha256']
    assert new['retainedDestinations'] == [former] and repeat['newClaimSha256'] != report['claimSha256']
    assert repeat['claimFileBefore'] == repeat['claimFileAfter'] and repeat['claimFileAfter'][1] == report['claimSha256']
    assert repeat['successorFile'][1] == repeat['newClaimSha256']
    assert repeat['selection']['path'] == offer['destination']
    assert repeat['selection']['selection'] == repeat['newClaimSha256']
    assert repeat['fence'] == {'format': 'ifw-retired-import-v1', 'successor': new}
    old_files = repeat['priorFilesBefore']
    assert 'active/config.yaml' in old_files and 'active/sync-state.db' in old_files
    assert any(p.startswith('backups/') and p.endswith('/snapshot.db') for p in old_files)
    retained = dict(repeat['priorFilesAfter'])
    assert 'active/settings-transactions' not in old_files
    fence_id, _ = retained.pop('active/settings-transactions')
    worker = report['sha256']['immich-folder-watch-worker.exe']
    digest = verify_reservation(retained, worker, old, new)
    reservation['verify_index'](worker, report['claimSha256'], digest, repeat.get('indexBefore'), repeat.get('indexAfter'))
    if repeat.get('indexBefore'):
        verify_first_registration(repeat['firstRegistration'], worker, repeat['claimFileBefore'], old)
        published = repeat['firstRegistration']['customSibling']['before']
        assert published['marker'] == old_files['prototype-v1'] and published['receipt'] == old_files['legacy-import.json']
        assert published['filesSha256'] == hashlib.sha256(json.dumps(old_files, sort_keys=True).encode()).hexdigest()
        reservation['verify_offline'](repeat['offlineReservations'])
        verify_unregistered_copy(repeat['unregisteredCopy'], offer['destination'])
        verify_local_reservation(repeat['localReservation'], worker, repeat)
    assert fence_id > 0 and retained == old_files
    assert repeat['donorFilesBefore'] == repeat['donorFilesAfter']
    assert {'config.yaml', 'sync-state.db'} <= repeat['donorFilesBefore'].keys()


FIRST_LOGIN_REVISIONS = {
    '83b43f00850439d494ff33454609e686cacbaa27',
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395',
    '3c272064d2a18d5d96035da5ce9e27a22b87c46b',
    'eb9e9adba31ff29759aae2d7de31d744235dcedb',
    '89770be31685d810e66b12843d9d9a5d41d1a5ae',
    '586c6c36fd6116e6927dae12b23f188ab5b7ae96',
    'bc7b7918849bf5d16f182fd3b583315599b774b5',
    'f6ca516cc64acf0c6591f03946548c9c3cc12851',
    '58d546665ad7dd1b74c445563b025ea3dc1974db',
    '2d37d9187c717f32d2100b5fd269165bedfc8515',
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
    '00ef48f4fca976135323ff8f360a69aab3244cb1',
    'a83ecf87cebfabf171644a777eec9df0002b400d',
    'edbe202430b4232cd4c49c5e3728d214f0820b07',
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
    '98a2b39f2750335d2ca5c110b3a90fb9591d0d53',
}
FIRST_CHANGED_REVISIONS = FIRST_LOGIN_REVISIONS | {'49418a6fdc5cf8088b27f03eabd72e73af66c2fe'}
CHANGED_DONOR_REVISIONS = FIRST_CHANGED_REVISIONS | {
    'b38fec328663985b84575b55d61cb08c5c904332',
    '9153d990cc4868b043839c9288f9c14f4ef56579',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
}


def verify_login_replacement(shortcut, cleanup, previous, destination, selection):
    prior, identical, foreign, restored, current = [cleanup[name].split(':') for name in (
        'cancelled', 'refusedIdenticalCopy', 'refusedReplacement', 'reconfirmed', 'current')]
    assert all(re.fullmatch(r'[0-9a-f]{64}', entry[1]) for entry in (prior, identical, foreign, restored, current))
    assert len({int(entry[0]) for entry in (prior, identical, foreign, restored, current)}) == 5
    assert shortcut['sha256'] == prior[1] == identical[1] == restored[1]
    assert len({prior[1], foreign[1], current[1]}) == 3
    assert cleanup['former'] == shortcut['path'] != cleanup['currentPath'] and cleanup['previous'] == previous
    assert PureWindowsPath(cleanup['former']).parent == PureWindowsPath(cleanup['currentPath']).parent
    assert cleanup['currentTarget'] == shortcut['target']
    assert cleanup['currentArguments'] == f'--autostart --profile "{destination}" --expect-profile {selection}'
    assert cleanup['sameEditorRecheckPid'] and cleanup['watcherPid'] and all(s in cleanup['watcherCommand'] for s in (destination, selection))
    assert '0 uploaded' in cleanup['scan'] and '4 unchanged' in cleanup['scan']


def verify_changed_first(report):
    repeat = report['repeat']
    expected = report['sourceRevision'] in FIRST_CHANGED_REVISIONS
    assert ('changedFirst' in repeat) == expected
    if not expected:
        return None
    changed = repeat['changedFirst']
    first, current = changed['preserved'], changed['current']
    assert first['path'] == report['destination'] and current['path'] == first['path'] + '-2'
    assert first['selection'] != current['selection'] and first['directoryId'] > 0 and first['marker'][0] > 0
    resume, keep, fresh = (changed[k] for k in ('resume', 'keep', 'fresh'))
    assert resume['resume'] is True and not resume.get('preserveOnly') and 'preserveFirst' not in resume
    assert keep['resume'] is keep['preserveOnly'] is keep['preserveFirst'] is True
    assert resume['destination'] == keep['destination'] == first['path']
    assert 'previousDestination' not in resume and 'previousDestination' not in keep
    assert fresh['resume'] is False and not fresh.get('preserveOnly') and 'preserveFirst' not in fresh
    assert fresh['previousDestination'] == first['path'] and fresh['destination'] == current['path']
    offers = (resume, keep, fresh)
    assert all(o['source'] == report['source'] for o in offers)
    assert len({o['token'] for o in offers}) == 3
    assert all(re.fullmatch(r'[0-9a-f]{64}', value) for value in (
        first['selection'], current['selection'], first['marker'][1], changed['importedConfig'],
        resume['token'], keep['token'], fresh['token']))
    assert changed['originalConfig'] == report['donorBefore']['config.yaml'][1] != changed['importedConfig']
    assert changed['donor']['config.yaml'][1] == changed['importedConfig']
    assert changed['firstOfferConnections'] == changed['uploadedBodies'] == 0
    seed = report['rows']['seed']
    assert changed['rowsSha256'] == hashlib.sha256(json.dumps(seed, sort_keys=True).encode()).hexdigest()
    kept, accepted, reopened = (changed[k] for k in ('kept', 'accepted', 'reopened'))
    assert all(ui['exit'] == 0 and ui['hwnd'] and not ui['startupLinks'] for ui in (kept, accepted, reopened))
    assert kept['beforeKeep'] == kept['beforeImport'] == accepted['watcherCount'] == 0
    assert kept['prompt']['confirm'] in ('Keep copy and review', 'Kopie behalten und prüfen')
    assert 'previous' not in kept['prompt'] and kept['prompt']['destination'] == first['path']
    assert kept['prompt']['source'] == accepted['prompt']['source'] == report['source']
    assert kept['review'] == accepted['prompt']['heading'] and accepted['prompt']['previous'] == first['path']
    assert kept['nextDestination'] == accepted['prompt']['destination'] == current['path']
    check_login = report['sourceRevision'] in FIRST_LOGIN_REVISIONS
    history = {}
    for visit, ui in (('accepted', accepted), ('reopened', reopened)):
        assert all(current[k] in ui['watcher']['command'] for k in ('path', 'selection'))
        assert '0 uploaded' in ui['scan'] and '1 unchanged' in ui['scan']
        assert ui['clock'].endswith(seed['sync_account_status'][0]['last_successful_sync_utc'])
        assert ('loginHistory' in ui) == check_login
        if check_login:
            assert ui['loginHistory'] == dict(current=current, previous=None)
            history[visit] = ui['loginHistory']
    return dict(preservedDirectory=first['directoryId'], restart=reopened['scan'], rowsSha256=changed['rowsSha256'],
                **({'loginHistory': history} if check_login else {}))


def verify_changed_donor(report, latest):
    repeat = report['repeat']
    expected = report['sourceRevision'] in CHANGED_DONOR_REVISIONS
    assert ('changedDonor' in repeat) == expected
    if not expected:
        return None
    changed = repeat['changedDonor']
    a, b, c = (changed[k] for k in ('previous', 'preserved', 'current'))
    assert a == repeat['selection']
    assert len({PureWindowsPath(x['path']) for x in (a, b, c)}) == 3
    assert len({PureWindowsPath(x['path']).parent for x in (a, b, c)}) == 1
    assert len({x['selection'] for x in (a, b, c)}) == 3
    assert all(re.fullmatch(r'[0-9a-f]{64}', x['selection']) for x in (a, b, c))
    assert b['directoryId'] > 0 and b['marker'][0] > 0 and re.fullmatch(r'[0-9a-f]{64}', b['marker'][1])
    assert changed['mappings'] == [4, 3, 4] and changed['previousFilesRetained'] is True
    assert changed['firstOfferConnections'] == changed['uploadedBodies'] == 0
    assert changed['sourceRowsSha256'] == hashlib.sha256(json.dumps(latest, sort_keys=True).encode()).hexdigest()
    kept, accepted, reopened = (changed[k] for k in ('kept', 'accepted', 'reopened'))
    assert all(ui['exit'] == 0 and ui['hwnd'] and not ui['startupLinks'] for ui in (kept, accepted, reopened))
    assert kept['beforeKeep'] == kept['beforeImport'] == accepted['watcherCount'] == 0
    assert kept['review'] == accepted['prompt']['heading']
    for ui, previous, destination in ((kept, a, b), (accepted, b, c)):
        prompt = ui['prompt']
        assert prompt['source'] == report['source'] and prompt['confirm']
        assert prompt['previous'] == previous['path'] and prompt['destination'] == destination['path']
    for ui in (accepted, reopened):
        assert all(c[k] in ui['watcher']['command'] for k in ('path', 'selection'))
        assert '0 uploaded' in ui['scan'] and '4 unchanged' in ui['scan']
    shortcut = changed['loginShortcut']
    assert shortcut['disabled'] and shortcut['target'] == repeat['loginShortcut']['target']
    assert shortcut['arguments'] == f'--autostart --profile "{a["path"]}" --expect-profile {a["selection"]}'
    verify_login_replacement(shortcut, changed['retiredLogin'], a['path'], c['path'], c['selection'])
    return dict(mappings=changed['mappings'], preservedDirectory=b['directoryId'], restart=reopened['scan'])


def verify_second_import(report, require_login_cleanup=False):
    repeat = report['repeat']
    verify_retained_profiles(report, repeat)
    rows = repeat['rows']
    donor = report['rows']['wpfReopened']
    assert rows['donor'] == rows['imported'] == rows['afterStaleLogin'] == donor
    latest = rows['latest']
    assert latest == rows['reopened'] and set(latest) == TABLES
    assert latest['sync_timestamp_repairs'] == donor['sync_timestamp_repairs']
    assert latest['owned_albums'] == donor['owned_albums']
    assert latest['sync_entries'][:-1] == donor['sync_entries']
    new = latest['sync_entries'][-1]
    original = b'fourth original after the second transfer to Rust\n'
    assert (new['relative_path'], new['asset_id'], new['file_size'], new['status'], new['direction']) == (
        'after-second-switch.jpg', 'after-second-switch-id', len(original), 0, 0)
    sha = hashlib.sha256(original).hexdigest()
    before, after = repeat['photosBefore'], repeat['photosAfter']
    assert {name: after[name] for name in before} == before and set(after) - set(before) == {new['relative_path']}
    for item in report['photos'].values():
        assert before[PureWindowsPath(item['path']).name] == [item['ntfsId'], item['sha256']]
    assert after[new['relative_path']][1] == sha and len({photo[0] for photo in after.values()}) == 4
    assert repeat['uploads'] == dict(cancel=[], confirm=[], staleLogin=[], arrival=[sha], reopen=[])
    old_clock, = donor['sync_account_status']
    new_clock, = latest['sync_account_status']
    stamp = new_clock['last_successful_sync_utc']
    assert old_clock['account_scope'] == new_clock['account_scope'] == new['account_scope']
    assert stamp > old_clock['last_successful_sync_utc']
    assert re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', stamp)
    for ui in (repeat['cancelled'], repeat['accepted']):
        prompt = ui['prompt']
        assert prompt['source'] == report['source'] and prompt['previous'] == report['destination']
        assert prompt['destination'] == repeat['offer']['destination'] and prompt['confirm'] and ui['watcherCount'] == 0
    visits = [repeat[key] for key in ('cancelled', 'accepted', 'staleLogin', 'arrival', 'reopened')]
    assert all(v['hwnd'] and v['exit'] == 0 and not v['startupLinks'] for v in visits)
    for stage, count, clock in [('accepted', 3, old_clock), ('arrival', 3, old_clock), ('reopened', 4, new_clock)]:
        ui = repeat[stage]
        assert ui['exit'] == 0 and ui['hwnd'] and '--profile' not in ui['command']
        assert ui['clock'].endswith(clock['last_successful_sync_utc'])
        assert f'{count} unchanged' in ui['scan'] and '0 uploaded' in ui['scan']
        assert repeat['offer']['destination'] in ui['watcher']['command'] and repeat['newClaimSha256'] in ui['watcher']['command']
    assert '1 uploaded' in repeat['arrival']['arrival']
    shortcut, stale = repeat['loginShortcut'], repeat['staleLogin']
    assert shortcut['disabled'] and PureWindowsPath(shortcut['target']).name == 'immich-folder-watch.exe'
    assert shortcut == report['rust']['reopened']['loginShortcut']
    assert shortcut['arguments'] == f'--autostart --profile "{report["destination"]}" --expect-profile {report["claimSha256"]}'
    executable, *observed = stale['loginArgv']
    assert PureWindowsPath(executable) == PureWindowsPath(shortcut['target'])
    assert observed == ['--autostart', '--profile', report['destination'], '--expect-profile', report['claimSha256']]
    assert '--autostart' in stale['command'] and report['claimSha256'] in stale['command'] and not stale['watcherCount']
    assert stale['exit'] == 0 and stale['hwnd'] and 'reserved for an earlier import' in stale['detail']
    assert 'reserved for an earlier import' in repeat['staleLoginRefusal']
    if require_login_cleanup or 'sha256' in shortcut or 'retiredLogin' in repeat:
        verify_login_replacement(shortcut, repeat['retiredLogin'], report['destination'],
                                 repeat['offer']['destination'], repeat['newClaimSha256'])
    first_changed = verify_changed_first(report)
    changed = verify_changed_donor(report, latest)
    return dict(assetIds=[row['asset_id'] for row in latest['sync_entries']], fourthOriginalSha256=sha,
                reopenedClock=stamp, restart=repeat['reopened']['scan'], retiredFiles=len(repeat['priorFilesBefore']),
                **({'changedFirst': first_changed} if first_changed else {}),
                **({'changedDonor': changed} if changed else {}),
                formerLogin=shortcut['name'], refusedOldLogin=stale['detail'], uploads=repeat['uploads'],
                **({'retiredLogin': repeat['retiredLogin']} if 'retiredLogin' in repeat else {}))


def verify_memory(installation, expected):
    assert expected in (2048, 3072, 4096) and installation['ramMiB'] == expected
    # Historical 2 GiB runs predate the QMP memory receipt.
    if expected != 2048 or 'qemuMemory' in installation:
        measured = installation['qemuMemory']
        assert measured['base-memory'] == expected * 1024**2
        assert measured.get('plugged-memory', 0) == 0


def verify_encrypted_guest(installation, network):
    assert installation['storage'] == 'encrypted-local' and installation['network'] == network
    assert installation['scratchRemoved'] is True and installation['shutdownAcknowledged'] is True
    disk = installation['encryptedDisk']
    assert disk['format'] == 'qcow2' and disk['encryption'] == 'luks'
    assert disk['keyDestroyed'] is True and disk['removed'] is True


def verify_rdp_run(run, inputs, installation, result):
    """Replay the original COM1 packet and require an intact, retired test guest."""
    verify_encrypted_guest(installation, 'restrict=on, loopback RDP only')
    assert installation['productObserverAccepted'] is True and not installation.get('observerFailures')
    assert not installation.get('retryInputs') and not installation.get('rdpError')
    assert digest(run/'native-com1-result.json') == installation['nativeDesktopSha256']
    assert read(run/'native-com1-result.json') == result and installation['shippingReceipts'] == result['msi']
    verify_rdp(inputs, installation['desktop'], result)


def verify(run, msi, package, second_import_only=False, require_login_cleanup=False, guest_ram_mib=2048,
           require_wpf_rdp=False, require_checkpoint_return=False):
    release = read(RELEASE)['assets']['windows-x64']
    assert digest(msi) == release['sha256'] and msi.stat().st_size == release['bytes']
    inputs, installation, result = [read(run / name) for name in ('inputs.json', 'installation.json', 'result.json')]
    assert inputs['trial'] == installation['trial'] and inputs['trial'] in ('guided-handover', 'guided-repeat', 'guided-return')
    assert ('wpfRdpGuard' in inputs) == ('wpfRdpGuard' in result)
    assert not require_wpf_rdp or 'wpfRdpGuard' in inputs
    assert ('checkpointReturn' in inputs) == ('checkpointReturn' in result)
    assert not require_checkpoint_return or 'checkpointReturn' in inputs
    if 'checkpointReturn' in inputs:
        assert inputs['trial'] == 'guided-return' and installation['storage'] == 'encrypted-local'
    if 'wpfRdpGuard' in inputs:
        verify_rdp_run(run, inputs, installation, result)
    if inputs['trial'] == 'guided-return':
        assert installation['storage'] in ('ram-zstd', 'encrypted-local')
        if installation['storage'] == 'encrypted-local':
            verify_encrypted_guest(installation, 'none')
        assert result['desktopReturn'] and digest(run/'native-com1-result.json') == installation['nativeDesktopSha256']
        assert read(run/'native-com1-result.json') == result
    repeat = inputs['trial'] == 'guided-repeat'
    assert not (second_import_only or require_login_cleanup) or repeat
    assert inputs['shipping']['asset'] == release['id'] and inputs['shipping']['msiSha256'] == release['sha256']
    assert result['standardUser'] and result['architecture'].upper() == 'AMD64'
    assert installation['completed'] and installation['uiResultAccepted'] and installation['desktop']['fs'] == 'NTFS'
    assert not installation['desktop']['administrator']
    verify_memory(installation, guest_ram_mib)
    ready = read(run / 'desktop-ready.json')
    assert ready['scratch'] == installation['scratch'] and ready['desktop'] == installation['desktop']
    if inputs['trial'] == 'guided-return':
        assert set(result['desktopReturn']['windowsAcl']['principals']) == {
            ready['desktop']['sid'], 'S-1-5-18', 'S-1-5-32-544'}
    machine_sid, account_rid = ready['desktop']['sid'].rsplit('-', 1)
    assert account_rid != '500' and result['msi']['install']['actorSid'] == machine_sid + '-500'
    if 'shippingReceipts' in installation:
        assert installation['shippingReceipts'] == result['msi']
    else:
        # The first trial also captured the original guest files directly from the same NTFS volume.
        attempt = 1 + len(installation['observerFailures'])
        assert read(run / f'native-result-{attempt}.json') == result
        native = {stage: read(run / f'native-msi-{stage}.json') for stage in ('install', 'remove', 'reinstall')}
        assert native == result['msi']
        hashes = read(run / 'cleanup-confirmed.json')['sha256']
        for name in ('installation.json', 'desktop-ready.json', 'result.json', 'qmp.jsonl', f'native-result-{attempt}.json'):
            assert hashes[name] == digest(run / name)
    assert any(e['guest'] and e['reason'] == 'guest-shutdown' for e in installation['shutdownEvents'])
    assert result['packageSha256'] == digest(package) == inputs['packageSha256']
    prefix = 'immich-folder-watch-windows-x64/'
    with zipfile.ZipFile(package) as archive:
        assert result['sourceRevision'] == archive.read(prefix + 'REVISION.txt').decode().strip() == inputs['revision']
        for name in ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe'):
            with archive.open(prefix + name) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == result['sha256'][name] == inputs['files']['app/' + name]
    assert result['wpfSha256'] == WPF
    verify_msi(result['msi'], release, repeat)
    clocks = verify_transfers(result)
    verify_files(result)
    if second_import_only:
        return dict(checkedStage='second import after a writable WPF return', revision=result['sourceRevision'],
                    packageSha256=result['packageSha256'], msiSha256=release['sha256'], nativeReport=digest(run / 'result.json'),
                    initialImportObservedClock=result['rust']['imported']['clock'], expectedInitialClock=clocks[0],
                    **verify_second_import(result, require_login_cleanup))
    verify_desktops(result, clocks)
    summary = dict(revision=result['sourceRevision'], ramMiB=guest_ram_mib, packageSha256=result['packageSha256'], msiSha256=release['sha256'],
                assetIds=[row['asset_id'] for row in result['rows']['returned']['sync_entries']], accountTimes=clocks, uploads=result['uploads'],
                wpfDisplayedTimes=[result['wpf'][s]['visibleClock']['text'] for s in ('returned', 'reopened')],
                returnedGeneration=result['restoredCopy']['sequence'],
                observerRetries=len(installation.get('observerFailures', {})),
                receipts={name: digest(run / name) for name in
                          ('inputs.json', 'installation.json', 'desktop-ready.json', 'result.json')})
    if 'wpfRdpGuard' in result:
        summary['wpfRdpGuard'] = result['wpfRdpGuard']
    if repeat:
        summary['repeat'] = verify_second_import(result, require_login_cleanup)
    if 'desktopReturn' in result:
        export = result['desktopReturn']
        summary['desktopReturn'] = dict(ui=export['ui'], requests=export['requests'], copy=export['copy'], windowsAcl=export['windowsAcl'],
                                        pendingSha256=export['photo']['sha256'], exportsAfterRefusal=export['exportsAfterRefusal'])
    if 'checkpointReturn' in inputs:
        checkpoint = runpy.run_path(str(Path(__file__).with_name('guided_checkpoint.py')))
        summary['checkpointReturn'] = checkpoint['verify'](inputs, installation['desktop'], result)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('msi', type=Path)
    parser.add_argument('package', type=Path)
    parser.add_argument('--guest-ram-mib', type=int, choices=(2048, 3072, 4096), default=2048,
                        help='require the fixed memory selected when launching the guest')
    parser.add_argument('--second-import-only', action='store_true',
                        help='verify the second switch against the returned WPF rows, with its native inputs and receipts')
    parser.add_argument('--require-login-cleanup', action='store_true',
                        help='require native consent, replacement and successor-login evidence in a guided-repeat report')
    parser.add_argument('--require-wpf-rdp', action='store_true', help='require the opt-in same-account WPF/RDP observation')
    parser.add_argument('--require-checkpoint-return', action='store_true',
                        help='Require the independent return after upload, download, trash and NTFS date correction.')
    args = parser.parse_args()
    print(json.dumps(verify(args.run, args.msi, args.package, args.second_import_only,
                            args.require_login_cleanup, args.guest_ram_mib, args.require_wpf_rdp,
                            args.require_checkpoint_return), indent=2))
