"""Replay Windows cut acknowledgements, backing lineage and recovery against the original WPF seed."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify(root, seed_file, package):
    original = read(seed_file)['result']['result']
    seed_hash = hashlib.sha256(json.dumps(original, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    package_hash = sha(package)
    boots = []
    cuts = {}
    previous = None
    for stage in ('cut-import','cut-transfer','recover-transfer'):
        phase = root / stage
        inputs = read(phase / 'inputs.json')
        manifest = inputs['manifestSha256']
        assert inputs['stage'] == stage and sha(phase / 'inputs.iso') == inputs['dvdSha256']
        ready = read(phase / 'ready.json')
        assert ready['event'] == 'ready' and ready['stage'] == stage and ready['seedResultSha256'] == seed_hash
        assert ready['platform']['filesystem'] == 'NTFS' and not ready['platform']['hasNetworkAdapter']
        assert ready['manifestSha256'] == manifest and inputs['revision'] == ready['revision']
        assert ready['boot'] not in boots
        boots.append(ready['boot'])
        assert read(phase / 'devices.json')['memory'] == {'base-memory': 2147483648, 'plugged-memory': 0}
        stop = read(phase / 'stopped.json')
        assert stop['backingsPreserved'] and stop['observation'] == stage
        if previous is None:
            assert inputs['files']['prototype.zip'] == package_hash
        else:
            assert inputs['files']['previous.json'] == sha(root / previous / 'ack.json')
            assert stop['parent'] == (root / previous / 'runtime-control/disk-location').read_text()
        result = read(phase / ('recovered.json' if stage == 'recover-transfer' else 'ack.json'))
        assert result['stage'] == stage and result['boot'] == ready['boot'] and result['manifestSha256'] == manifest
        assert result['revision'] == ready['revision'] and result['packageSha256'] == package_hash
        if stage != 'recover-transfer':
            cut = read(phase / 'cut.json')
            assert cut['signal'] == 9 and cut['sentNs'] >= cut['observedNs'] and cut['diskFlushes'] > 0
            cuts[stage] = (cut['sentNs'] - cut['observedNs']) / 1e6
        if stage == 'cut-import':
            record = result['imported']['importedProfile']
            assert record['configSha256'] == original['files']['config.yaml'][1] and not result['imported']['alreadyImported']
        else:
            assert result['imported']['alreadyImported'] and record == result['imported']['importedProfile']
        if stage == 'cut-transfer':
            sealed = result['checkpoint']
            second_id = result['secondIdentity']
            first, scan = result['firstScan'], result['scan']
            assert first['uploaded'] == 0 and first['unchanged'] == scan['uploaded'] == scan['unchanged'] == 1
        previous = stage
    assert result['repeatedUploads'] == 0 and len(result['scans']) == 2 and result['desktop']['exit'] == 0
    assert len(result['desktop']['controls']) == 4 and result['desktop']['hwnd'] > 0
    assert all(x['unchanged'] == 2 and all(x[k] == 0 for k in ('uploaded','downloaded','failed','pending')) for x in result['scans'])
    rows = result['rows']
    assert rows['sync_entries'][0] == original['before']['sync_entries'][0]
    assert len(rows['sync_entries']) == 2 and rows['sync_entries'][1]['asset_id'] == 'new-rust-asset'
    assert rows['sync_account_status'][0]['last_successful_sync_utc'] == scan['lastSuccessfulSync']
    assert result['donorFiles'] == original['files']
    assert result['originals']['from-dotnet.jpg'] == [original['mediaIdentity'],hashlib.sha256(b'first original from the installed .NET desktop\n').hexdigest()]
    assert result['originals']['from-rust.jpg'] == [second_id,hashlib.sha256(b'second original from the imported Rust profile\n').hexdigest()]
    for key in ('sequence','profileId','configSha256','databaseSha256'):
        assert result['restored'][key] == sealed[key]
    return dict(revision=result['revision'], packageSha256=package_hash, seedReceiptSha256=sha(seed_file),
                bootTimes=boots, acknowledgementToSignalMs=cuts, restoredSequence=sealed['sequence'],
                restoredProfileId=sealed['profileId'], restoredDatabaseSha256=sealed['databaseSha256'],
                originalMappingPreserved=True, donorFiles=result['donorFiles'], originals=result['originals'],
                newUploads=1, repeatedUploads=0, desktopExitCode=result['desktop']['exit'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    parser.add_argument('shipping_seed_receipt', type=Path)
    parser.add_argument('portable_package', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.campaign, args.shipping_seed_receipt, args.portable_package), indent=2))
