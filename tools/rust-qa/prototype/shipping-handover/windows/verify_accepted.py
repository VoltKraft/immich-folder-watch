"""Reconcile raw upload bodies, host-owned assets and the two real Windows boot receipts."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
POWER = runpy.run_path(str(HERE/'verify_powercut.py'))
PEER = runpy.run_path(str(HERE/'accepted_peer.py'))
read, sha = POWER['read'], POWER['sha']


def verify(campaign, seed_receipt, package):
    seed = read(seed_receipt)['result']['result']
    seed_hash = hashlib.sha256(json.dumps(seed,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    package_hash = sha(package)
    first, last = (campaign/name for name in ('cut-accepted','recover-accepted'))
    acknowledgement = read(first/'ack.json')
    result = read(last/'recovered.json')
    asset = acknowledgement['asset']
    boots = []
    requests = []
    for phase in (first,last):
        inputs, ready, baseline = (read(phase/name) for name in ('inputs.json','ready.json','baseline.json'))
        assert inputs['stage'] == ready['stage'] == baseline['stage'] == phase.name
        assert inputs['revision'] == ready['revision'] == baseline['revision'] == result['revision']
        assert ready['event'] == 'ready' and baseline['event'] == 'baseline'
        assert ready['manifestSha256'] == baseline['manifestSha256'] == inputs['manifestSha256']
        assert inputs['dvdSha256'] == sha(phase/'inputs.iso') and baseline['packageSha256'] == package_hash
        assert ready['seedResultSha256'] == seed_hash and baseline['local'] == seed['before']
        assert not ready['platform']['hasNetworkAdapter'] and ready['platform']['filesystem'] == 'NTFS'
        assert read(phase/'devices.json')['memory'] == {'base-memory':2147483648,'plugged-memory':0}
        assert read(phase/'stopped.json')['backingsPreserved'] and ready['boot'] == baseline['boot']
        assert baseline['fileId'] == acknowledgement['fileId'] and ready['boot'] not in boots
        boots.append(ready['boot'])
        req = read(phase/'upload-request.json')
        fields, data = PEER['parse'](req, baseline)
        assert base64.b64decode(asset['original'],validate=True) == data == PEER['ORIGINAL']
        assert fields == asset['fields']
        requests.append(sha(phase/'upload-request.json'))
    assert read(first/'inputs.json')['files']['prototype.zip'] == package_hash
    assert read(last/'inputs.json')['files']['previous.json'] == sha(first/'ack.json')
    assert read(last/'stopped.json')['parent'] == (first/'runtime-control/disk-location').read_text()
    assert acknowledgement['event'] == 'ack' and acknowledgement['boot'] == boots[0] and result['boot'] == boots[1]
    assert acknowledgement['remoteOutcome'] == 'created' and not acknowledgement['responseDelivered']
    assert acknowledgement['withheldResponse'] == {'httpStatus':201,'body':{'id':asset['id'],'status':'created'}}
    id_hash = hashlib.sha256(PEER['ORIGINAL']).hexdigest()
    assert asset['sha256'] == id_hash and asset['length'] == len(PEER['ORIGINAL'])
    ledger_file, = (campaign/'remote-assets').iterdir()
    assert ledger_file.name == id_hash+'.json' and read(ledger_file) == asset
    cut = read(first/'cut.json')
    assert cut['signal'] == 9 and cut['sentNs'] >= cut['observedNs'] and cut['diskFlushes'] > 0
    response = read(last/'peer-response.json')
    assert response == {'httpStatus':200,'body':{'id':asset['id'],'status':'duplicate'}}
    assert result['replies'] == [response] and result['laterUploadRequests'] == 0
    a,b = result['rows']['sync_entries']
    assert a == seed['before']['sync_entries'][0] and b['asset_id'] == asset['id'] and b['relative_path'] == asset['fields']['filename']
    assert a['rowid'] != b['rowid'] and b['file_size'] == asset['length'] and a['account_scope'] == b['account_scope']
    clock = result['rows']['sync_account_status'][0]['last_successful_sync_utc']
    assert clock == result['result']['lastSuccessfulSync'] > seed['before']['sync_account_status'][0]['last_successful_sync_utc']
    assert result['donorFiles'] == seed['files'] and result['oldMediaId'] == seed['mediaIdentity']
    assert result['fileId'] == acknowledgement['fileId'] and result['sha256'] == id_hash
    assert len(result['scans']) == 2 and all(scan['unchanged'] == 2 and scan['failed'] == scan['uploaded'] == 0 for scan in result['scans'])
    assert result['desktop']['exit'] == 0 and result['desktop']['hwnd'] > 0 and len(result['desktop']['controls']) == 4
    albums = result['incompleteAlbumReceipts']
    assert [a['cleanup'] for a in albums] == [False,True] and [a['originalReads'] for a in albums] == [0,1]
    assert all(a['retryInSameWorker'] and a['missingIdRefused'] and a['albumAssignments'] == a['duplicateReceipts'] == 1 for a in albums)
    return dict(revision=result['revision'], packageSha256=package_hash, seedReceiptSha256=sha(seed_receipt), bootTimes=boots,
                acceptedToSignalMs=(cut['sentNs']-cut['observedNs'])/1e6,
                requestReceiptSha256=requests, remoteAssetId=asset['id'],remoteAssetSha256=id_hash,
                fullUploadBodies=2, createdAssets=1, duplicateReplies=1, laterUploadRequests=0,
                firstResponseDelivered=False, mappingAbsentOnColdBoot=True, lastSuccessfulSync=clock,
                desktopExitCode=result['desktop']['exit'], incompleteAlbumReceipts=albums)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign',type=Path)
    parser.add_argument('shipping_seed_receipt',type=Path)
    parser.add_argument('portable_package',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.campaign,args.shipping_seed_receipt,args.portable_package),indent=2))
