"""Replay the private disk transitions, WPF seed, native receipts and upload bodies."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import runpy


HERE = Path(__file__).resolve().parent
MEDIA = runpy.run_path(str(HERE / 'media.py'))
install, read, digest, RAM = (MEDIA[key] for key in ('install', 'read', 'digest', 'RAM'))
WPF = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
FIRST = b'first original from the installed .NET desktop\n'
SECOND = b'second original from the imported Rust profile\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_seed(phase, receipt, worker, desktop):
    assert receipt['event'] == 'seeded' and read(phase / 'ejected.json')['seedEjected']
    assert read(phase / 'install.json') == receipt['msi']['install']
    assert set(receipt['msi']) == {'install', 'remove'}
    machine, rid = desktop['sid'].rsplit('-', 1)
    assert rid != '500'
    for name, stage in receipt['msi'].items():
        present = name == 'install'
        assert stage['stage'] == name and stage['exitCode'] == 0 and stage['msiSha256'] == install.MSI_SHA
        assert stage['productCode'].upper() == '{50554B02-DB63-4388-A959-8F0B25856F5A}'
        assert stage['productState'] == (5 if present else -1) and stage['imagePresent'] is present
        assert stage['actorSid'] == (machine + '-500' if present else 'S-1-5-18')
        if present:
            assert stage['wpfSha256'] == WPF
        else:
            assert stage['wpfSha256'] in (None, {})
        assert re.fullmatch('[a-f0-9]{64}', stage['logSha256'])
    seed = receipt['seed']
    assert seed['wpf']['interaction'].startswith('tray-menu-quit;') and seed['wpf']['pid'] > 0
    assert seed['workerSha256'] == worker and seed['uploads'] == [sha(FIRST)]
    assert [r['asset_id'] for r in seed['before']['sync_entries']] == ['old-wpf-asset']
    assert len(seed['before']['sync_account_status']) == 1
    return seed


def check_transition(phase, previous, disk):
    before, after = read(phase / 'before.json'), read(phase / 'after.json')
    if previous:
        assert before == read(previous / 'after.json')
        assert read(phase / 'console-confirmed.json') == dict(stage=phase.name)
    for seen in (before, after):
        assert seen['healthy'] and not seen['backing'] and seen['inode'] == before['inode']
        assert 0 < seen['bytes'] <= disk['maxFileBytes']
        for k in ('encryptedSha256', 'firmwareSha256'):
            assert re.fullmatch('[a-f0-9]{64}', seen[k])
    assert before['encryptedSha256'] != after['encryptedSha256']
    devices = read(phase / 'devices.json')
    assert devices['memory'] == {'base-memory': RAM * install.MIB, 'plugged-memory': 0}
    assert len(devices['writable']) == 2
    assert [d['inode'] for d in devices['writable'] if d['device'] == 'os'] == [before['inode']]
    assert all(d['cache']['direct'] and not d['cache']['no-flush'] for d in devices['writable'])
    guard = read(phase / 'guard.json')
    assert guard['reserveWatcherExit'] == 0 and not (phase / 'resource-watcher-stop.json').exists()
    samples = (phase / 'resources.jsonl').read_text().splitlines()
    assert samples
    for line in samples:
        sample = json.loads(line)
        assert sample['availableHost'] >= 4.8 * install.GIB and sample['freeTmpfs'] >= 3.45 * install.GIB
        assert sample['freeDiskBytes'] >= disk['reserveBytes'] and sample['fileLength'] <= disk['maxFileBytes']
    events = [json.loads(line) for line in (phase / 'qmp.jsonl').read_text().splitlines()]
    assert not any(e['event'] in ('BLOCK_IO_ERROR', 'GUEST_PANICKED') for e in events)
    if phase.name.startswith('cut-'):
        cut = read(phase / 'cut.json')
        assert cut['signal'] == 9 and cut['childPid'] == guard['pid'] and cut['sentNs'] >= cut['observedNs']
        assert cut['written'] > 0 and cut['diskFlushes'] > 0 and not any(e['event'] == 'SHUTDOWN' for e in events)
        return (cut['sentNs'] - cut['observedNs']) / 1e6
    assert read(phase / 'shutdown.json') == dict(acknowledged=True, exit=0)
    assert any(e['event'] == 'SHUTDOWN' and e['data'].get('guest') is True
               and e['data'].get('reason') == 'guest-shutdown' for e in events)


def check_checkpoint(campaign, seed, result):
    first = read(campaign / 'cut-import/ack.json')
    latest = read(campaign / 'cut-transfer/ack.json')
    assert not first['imported']['alreadyImported'] and latest['imported']['alreadyImported']
    assert latest['firstScan']['unchanged'] == 1 and not latest['firstScan']['uploaded']
    assert latest['scan']['uploaded'] == latest['scan']['unchanged'] == 1
    assert result['repeatedUploads'] == 0 and result['rows']['sync_entries'][1]['asset_id'] == 'new-rust-asset'
    assert result['originals']['from-dotnet.jpg'] == [seed['mediaIdentity'], sha(FIRST)]
    assert result['originals']['from-rust.jpg'] == [latest['secondIdentity'], sha(SECOND)]
    assert latest['scan']['lastSuccessfulSync'] == result['rows']['sync_account_status'][0]['last_successful_sync_utc']
    checkpoint = latest['checkpoint']
    for key in ('sequence', 'profileId', 'configSha256', 'databaseSha256'):
        assert checkpoint[key] == result['restored'][key]
    return dict(checkpoint=checkpoint, newUploads=1, repeatedUploads=0)


def check_accepted(campaign, seed, result):
    peer = MEDIA['peer']
    ack = read(campaign / 'cut-accepted/ack.json')
    asset = ack['asset']
    assert ack['remoteOutcome'] == 'created' and ack['responseDelivered'] is False
    assert ack['withheldResponse'] == dict(httpStatus=201, body=dict(id=asset['id'], status='created'))
    ledger, = (campaign / 'remote-assets').iterdir()
    assert ledger.name == sha(peer.ORIGINAL) + '.json' and read(ledger) == asset
    assert asset['sha256'] == sha(peer.ORIGINAL) and asset['length'] == len(peer.ORIGINAL)
    for name in ('cut-accepted', 'recover-accepted'):
        phase = campaign / name
        before = read(phase / 'baseline.json')
        assert before['event'] == 'baseline' and before['local'] == seed['before']
        assert before['fileId'] == ack['fileId'] and before['boot'] == read(phase / 'ready.json')['boot']
        assert before['stage'] == name and before['manifestSha256'] == read(phase / 'inputs.json')['manifestSha256']
        assert before['packageSha256'] == ack['packageSha256'] and before['revision'] == ack['revision']
        assert before['imported']['alreadyImported']
        assert before['imported']['importedProfile'] == ack['imported']['importedProfile']
        fields, data = peer.parse(read(phase / 'upload-request.json'), before)
        assert data == peer.ORIGINAL == base64.b64decode(asset['original'], validate=True)
        assert fields == asset['fields']
    reply = read(campaign / 'recover-accepted/peer-response.json')
    assert reply == dict(httpStatus=200, body=dict(id=asset['id'], status='duplicate'))
    assert result['replies'] == [reply] and result['laterUploadRequests'] == 0
    assert result['fileId'] == ack['fileId'] and result['oldMediaId'] == seed['mediaIdentity']
    assert result['sha256'] == asset['sha256']
    second = result['rows']['sync_entries'][1]
    assert second['asset_id'] == asset['id'] and second['file_size'] == asset['length']
    assert second['relative_path'] == asset['fields']['filename']
    assert result['result']['lastSuccessfulSync'] == result['rows']['sync_account_status'][0]['last_successful_sync_utc']
    albums = result['incompleteAlbumReceipts']
    assert [a['cleanup'] for a in albums] == [False, True] and [a['originalReads'] for a in albums] == [0, 1]
    assert all(a['retryInSameWorker'] and a['missingIdRefused']
               and a['albumAssignments'] == a['duplicateReceipts'] == 1 for a in albums)
    return dict(remoteAssetId=asset['id'], fullUploadBodies=2, createdAssets=1, duplicateReplies=1,
                firstResponseDelivered=False, laterUploadRequests=0)


def verify(campaign, package, receipt, revision, checksum):
    """Require the original package, full native boot sequence and successful disposal."""
    if not __debug__:
        raise RuntimeError('Assertions must be enabled.')
    archive = read(receipt)
    MEDIA['bundle'].check(package, archive, revision, checksum)
    source = read(campaign / 'inputs.json')
    assert source['packageSha256'] == checksum and source['revision'] == revision
    assert source['receiptSha256'] == digest(receipt)
    assert source['isoSha256'] == install.bootstrap.ISO_SHA and source['pythonSha256'] == install.bootstrap.PYTHON_SHA
    assert source['msiSha256'] == install.MSI_SHA and source['powershellSha256'] == install.PWSH_SHA
    report = read(campaign / 'installation.json')
    assert report['completed'] and report['scratchRemoved'] and report['network'] == 'none' and report['ramMiB'] == RAM
    disk = report['encryptedDisk']
    assert disk['removed'] and disk['keyDestroyed'] and disk['encryption'] == 'luks'
    assert disk['format'] == 'qcow2' and disk['virtualBytes'] == 42 * install.GIB
    previous = record = None
    boots, cuts = [], {}
    for name in MEDIA['PHASES'][report['mode']]:
        phase = campaign / name
        ms = check_transition(phase, previous, disk)
        if ms is not None:
            cuts[name] = ms
        inputs = read(phase / 'inputs.json')
        assert inputs['stage'] == name and inputs['revision'] == revision and inputs['packageSha256'] == checksum
        assert inputs['manifestSha256'] == digest(phase / 'manifest.json') and inputs['dvdSha256'] == digest(phase / 'inputs.iso')
        assert inputs == dict(read(phase / 'manifest.json'), manifestSha256=inputs['manifestSha256'], dvdSha256=inputs['dvdSha256'])
        for executable in (MEDIA['bundle'].WORKER, MEDIA['bundle'].EDITOR):
            assert inputs['files'][executable] == archive['entries'][executable]
        desktop = read(phase / 'desktop-ready.json')
        assert desktop['boot'] not in boots and desktop['session'] > 0 and desktop['explorer'] > 0
        assert desktop['stage'] == name and desktop['manifestSha256'] == inputs['manifestSha256']
        assert desktop['user'].lower() == 'ifw-ui' and not desktop['administrator'] and desktop['fs'] == 'NTFS'
        assert desktop['preparationMediumAbsent'] and desktop['logonCleanup'] and not desktop['hasNetworkAdapter']
        boots.append(desktop['boot'])
        event = 'seeded' if name == 'prepare' else 'ready'
        ready = read(phase / (event + '.json'))
        assert ready['event'] == event and ready['boot'] == desktop['boot'] and ready['stage'] == name
        assert ready['revision'] == revision and ready['manifestSha256'] == inputs['manifestSha256']
        assert not ready['platform']['hasNetworkAdapter'] and ready['platform']['filesystem'] == 'NTFS'
        if name == 'prepare':
            assert inputs['files']['powershell.zip'] == install.PWSH_SHA
            seed = check_seed(phase, ready, archive['entries'][MEDIA['bundle'].WORKER], desktop)
            original = desktop
            seed_hash = ready['seedSha256']
        else:
            assert desktop['volume'] == original['volume'] and desktop['sid'] == original['sid']
            assert ready['seedResultSha256'] == sha(json.dumps(seed, sort_keys=True, separators=(',', ':')).encode())
            assert ready['seedSha256'] == seed_hash == inputs['seedSha256']
            if previous.name == 'prepare':
                assert inputs['files']['prototype.zip'] == checksum
                assert inputs['files']['windows-package.json'] == digest(receipt)
            else:
                assert inputs['files']['previous.json'] == digest(previous / 'ack.json')
            event = 'ack' if name.startswith('cut-') else 'recovered'
            result = read(phase / (event + '.json'))
            assert result['event'] == event and result['stage'] == name and result['boot'] == desktop['boot']
            assert result['revision'] == revision and result['manifestSha256'] == inputs['manifestSha256']
            assert result['seedSha256'] == ready['seedSha256']
            assert result['seedResultSha256'] == ready['seedResultSha256']
            assert result['packageSha256'] == checksum
            if record is None:
                record = result['imported']['importedProfile']
                assert record['configSha256'] == seed['files']['config.yaml'][1]
            else:
                assert result['imported']['alreadyImported'] and result['imported']['importedProfile'] == record
        previous = phase
    assert len(result['scans']) == 2 and result['donorFiles'] == seed['files']
    assert all(s['unchanged'] == 2 and not any(s[k] for k in ('uploaded', 'downloaded', 'failed', 'pending'))
               for s in result['scans'])
    assert result['desktop']['exit'] == 0 and len(result['desktop']['controls']) == 4 and result['desktop']['hwnd'] > 0
    first, second = result['rows']['sync_entries']
    assert first == seed['before']['sync_entries'][0] and first['rowid'] != second['rowid']
    assert first['account_scope'] == second['account_scope']
    clock = result['rows']['sync_account_status'][0]['last_successful_sync_utc']
    assert clock > seed['before']['sync_account_status'][0]['last_successful_sync_utc']
    compare = check_checkpoint if report['mode'] == 'checkpoint' else check_accepted
    return dict(revision=revision, packageSha256=checksum, mode=report['mode'], boots=boots, cutDelayMs=cuts,
                lastSuccessfulSync=clock, desktopExit=0, **compare(campaign, seed, result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('campaign', 'package', 'receipt'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--package-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.campaign, args.package, args.receipt, args.revision, args.package_sha256), indent=2))
