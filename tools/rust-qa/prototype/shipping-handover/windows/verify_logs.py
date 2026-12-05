"""Replay the native Windows log-window and Explorer observations against the selected ZIP and WPF seed."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import zipfile

POWER = runpy.run_path(str(Path(__file__).with_name('verify_powercut.py')))
read, sha = POWER['read'], POWER['sha']


def verify(phase, seed_receipt, package):
    result, ready, inputs = (read(phase/name) for name in ('opened.json','ready.json','inputs.json'))
    assert result['event'] == 'opened' and result['stage'] == ready['stage'] == inputs['stage'] == 'open-logs'
    assert result['revision'] == ready['revision'] == inputs['revision'] and result['boot'] == ready['boot']
    assert result['manifestSha256'] == ready['manifestSha256'] == inputs['manifestSha256']
    assert sha(phase/'inputs.iso') == inputs['dvdSha256'] and sha(package) == inputs['files']['prototype.zip'] == result['packageSha256']
    assert ready['platform']['filesystem'] == 'NTFS' and not ready['platform']['hasNetworkAdapter']
    assert read(phase/'devices.json')['memory'] == {'base-memory':2147483648,'plugged-memory':0}
    assert read(phase/'stopped.json')['backingsPreserved'] and read(phase/'shutdown.json')['guestSlotFree']
    with zipfile.ZipFile(package) as archive:
        prefix = 'immich-folder-watch-windows-x64/'
        assert archive.read(prefix+'REVISION.txt').decode('ascii').strip() == result['revision']
        for name,key in [('immich-folder-watch.exe','guiSha256'),('immich-folder-watch-worker.exe','workerSha256')]:
            assert hashlib.sha256(archive.read(prefix+name)).hexdigest() == inputs['files'][name] == result[key]
    seed = read(seed_receipt)['result']['result']
    assert hashlib.sha256(json.dumps(seed,sort_keys=True,separators=(',',':')).encode()).hexdigest() == ready['seedResultSha256']
    assert seed['files']['config.yaml'][1] == result['importedYamlSha256'] and result['donorFiles'] == seed['files']
    assert not result['eventSourcePresent'] and result['savedImportedLogging']['target'] == 'eventLog'
    assert result['portableSavedDirectory'] == 'logs' and result['uploads'] == 1
    h, e, imported = result['history'], result['explorer'], result['importedExplorer']
    assert all(x['watcherPreserved'] and x['quitExit'] == 0 and x['hwnd'] and x['watcher'] for x in (h,e,imported))
    assert len({x['pid'] for x in (h,e,imported)}) == 3 and e['explorerHwnd'] and imported['explorerHwnd']
    assert 'Scan finished. Uploaded 1,' in h['previousSessionLine']
    assert e['directory'].casefold() == result['resolvedDirectory'].casefold()
    assert result['resolvedDirectory'].endswith(r'\relative file logs\active\logs')
    assert imported['directory'] == r'C:\Users\ifw-test\AppData\Local\Immich Folder Watch\logs'
    for window in (imported,e):
        stored = window['externalLog']
        saved = window['settingsSavedLine']
        date = saved[:10].replace('-','')
        assert saved.endswith('[Information] Worker: Settings saved.')
        assert date.isdigit() and len(date) == 8
        assert stored['name'] == f'immich-folder-watch-rust-{date}.log'
        assert stored['ntfsId'] == window['externalLogAfterSave']['ntfsId']
        assert stored['bytes'] >= window['externalLogAfterSave']['bytes'] > len(saved)
    old, today = imported['originalWpfLog'], imported['sameDayWpfLog']
    assert old == imported['originalWpfLogAfter'] and today == imported['sameDayWpfLogAfter']
    assert old['sha256'] == today['sha256'] and old['bytes'] == today['bytes'] > 0
    assert today['name'] == imported['externalLog']['name'].replace('-rust-','-')
    assert (old['name'] != today['name']) == imported['sameDayIsCopy']
    assert imported['externalLog']['ntfsId'] not in {old['ntfsId'],today['ntfsId']}
    return dict(revision=result['revision'],packageSha256=result['packageSha256'],seedReceiptSha256=sha(seed_receipt),
                nativeReceiptSha256=sha(phase/'opened.json'),eventSourcePresent=False,savedDefaultTarget='eventLog',
                displayedEarlierLine=h['previousSessionLine'],savedRelativeDirectory='logs',
                explorerDirectory=e['directory'],explorerHwnd=e['explorerHwnd'],watchersPreserved=True,
                importedExplorerDirectory=imported['directory'],importedExplorerHwnd=imported['explorerHwnd'],
                originalWpfDaily=old, sameDayWpfDaily=today, sameDayIsCopy=imported['sameDayIsCopy'],
                importedRustDaily=imported['externalLog'],portableRustDaily=e['externalLog'],
                normalQuitCount=3,originalShippingFilesPreserved=True,guestSlotFree=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',type=Path)
    parser.add_argument('wpf_seed_receipt',type=Path)
    parser.add_argument('package',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.phase,args.wpf_seed_receipt,args.package),indent=2))
