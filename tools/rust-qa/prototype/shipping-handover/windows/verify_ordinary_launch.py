"""Reconcile a native no-argument Windows launch with its WPF donor and portable ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import zipfile

CHECK = runpy.run_path(str(Path(__file__).with_name('verify_powercut.py')))
read, sha = CHECK['read'], CHECK['sha']


def bind_launch(phase, seed_receipt, package, event):
    ready, result, inputs = (read(phase/name) for name in ('ready.json',event+'.json','inputs.json'))
    assert result['event'] == event and inputs['stage'] == ready['stage'] == result['stage']
    assert ready['boot'] == result['boot'] and ready['revision'] == result['revision'] == inputs['revision']
    assert ready['platform']['filesystem'] == 'NTFS' and not ready['platform']['hasNetworkAdapter']
    assert read(phase/'devices.json')['memory'] == {'base-memory':2147483648,'plugged-memory':0}
    assert sha(phase/'inputs.iso') == inputs['dvdSha256'] and ready['manifestSha256'] == inputs['manifestSha256'] == result['manifestSha256']
    assert read(phase/'stopped.json')['backingsPreserved'] and read(phase/'shutdown.json')['guestSlotFree']
    seed = read(seed_receipt)['result']['result']
    assert hashlib.sha256(json.dumps(seed,sort_keys=True,separators=(',',':')).encode()).hexdigest() == ready['seedResultSha256']
    assert sha(package) == inputs['files']['prototype.zip'] == result['packageSha256']
    with zipfile.ZipFile(package) as archive:
        prefix = 'immich-folder-watch-windows-x64/'
        assert archive.read(prefix+'REVISION.txt').decode('ascii').strip() == result['revision']
        for name,key in [('immich-folder-watch.exe','guiSha256'),('immich-folder-watch-worker.exe','workerSha256')]:
            assert hashlib.sha256(archive.read(prefix+name)).hexdigest() == inputs['files'][name] == result[key]
    return result,seed


def verify(phase, seed_receipt, package):
    result, seed = bind_launch(phase,seed_receipt,package,'launched')
    assert result['stage'] == 'ordinary-launch'
    assert result['originalWpfRows'] == seed['before'] and result['donorFiles'] == seed['files']
    assert result['clock'] == seed['before']['sync_account_status'][0]['last_successful_sync_utc']
    assert result['repeatedUploads'] == 0
    receipt = dict(revision=result['revision'],packageSha256=sha(package),nativeSha256=sha(phase/'launched.json'),
                   claimSha256=result['claimSha256'],wpfSeedSha256=sha(seed_receipt),shippingClock=result['clock'],guestSlotFree=True)
    if 'control' in result:
        assert result['unusedEmptyDefault'] and not result['control']['explicit'] and result['control']['exit'] == 0
        return dict(receipt,oldDesktopOpenedEmptyDefault=True)
    primary, missing, damaged = (result[k] for k in ('primary','missing','damaged'))
    explicit = missing['separateWindow']
    assert all(r['exit'] == 0 and r['hwnd'] > 0 and r['pid'] > 0 for r in (primary,missing,damaged,explicit))
    assert not any(item['explicit'] for item in (primary,missing,damaged)) and missing['errorHwnd'] != explicit['hwnd']
    assert missing['pid'] != explicit['pid'] and explicit['opened']
    assert missing['login']['exit'] == 0 and missing['login']['heading'] == missing['heading']
    assert missing['login']['hwnd'] != missing['errorHwnd'] and missing['login']['pid'] != missing['pid']
    assert result['substitutedProfilePreserved'] and not result['emptyDefaultCreated']
    assert primary['clockText'].endswith(result['clock'])
    assert '0 uploaded' in primary['scanText'] and '1 unchanged' in primary['scanText']
    assert result['selection'] == {'path':result['destination'],'selection':result['claimSha256']}
    assert result['destination'] in primary['workerCommand'] and result['claimSha256'] in primary['workerCommand'] and primary['watcher']
    shortcut = primary['startupShortcut']
    assert shortcut['arguments'] == f'--autostart --profile "{result["destination"]}" --expect-profile {result["claimSha256"]}'
    assert len({primary['pid'],primary['secondOrdinary'],primary['secondExplicit']}) == 3
    assert missing['heading'] == damaged['heading'] and missing['retry'] == damaged['retry']
    assert damaged['clockAfterRetry'].endswith(result['clock']) and damaged['watcherAfterRetry'] > 0
    return dict(receipt,destination=result['destination'],nativeWindow=primary['hwnd'],watcher=primary['watcher'],
                secondaryLaunches=2,startupShortcut=shortcut,firstScan=primary['scanText'],errorHeading=missing['heading'],
                missingAndDamagedRefused=True,loginDisplayedError=True,retryReopenedOriginal=True,
                explicitSeparateProfile=True,defaultCreated=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',type=Path)
    parser.add_argument('wpf_seed_receipt',type=Path)
    parser.add_argument('package',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.phase,args.wpf_seed_receipt,args.package),indent=2))
