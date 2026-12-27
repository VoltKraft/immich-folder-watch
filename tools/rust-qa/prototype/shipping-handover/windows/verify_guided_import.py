"""Verify the native Windows first-run import against the genuine shipping WPF donor and portable ZIP."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import runpy

COMMON = runpy.run_path(str(Path(__file__).with_name('verify_ordinary_launch.py')))
sha = COMMON['sha']


def verify(phase, seed_receipt, package):
    result, seed = COMMON['bind_launch'](phase,seed_receipt,package,'guided')
    prefix = b'IFW-POWER '
    raw = [json.loads(line[len(prefix):]) for line in (phase/'guided-serial.log').read_bytes().splitlines()
           if line.startswith(prefix)]
    assert raw == [COMMON['read'](phase/'ready.json'),result]
    if result['stage'] == 'guided-old-stage':
        return verify_old_pending(result, seed, phase, seed_receipt)
    original = result['original']
    assert result['donorFiles'] == seed['files'] and original['ntfsId'] == seed['mediaIdentity']
    assert original['sha256'] == hashlib.sha256(b'first original from the installed .NET desktop\n').hexdigest()
    assert result['shippingClock'] == seed['before']['sync_account_status'][0]['last_successful_sync_utc']
    source, dest = (PureWindowsPath(result[key]) for key in ('source','destination'))
    assert source.name == 'Immich Folder Watch' and source.with_name('immich-folder-watch-imported') == dest
    receipt = dict(revision=result['revision'],packageSha256=sha(package),nativeSha256=sha(phase/'guided.json'),
                   wpfSeedSha256=sha(seed_receipt),shippingClock=result['shippingClock'],stage=result['stage'],
                   wpfPhoto=original,uploads=result['uploads'],guestSlotFree=True)
    if 'control' in result:
        control = result['control']
        assert control['case'] == 'before' and control['exit'] == 0 and control['hwnd'] > 0
        assert not result['installed'] and not result['uploads']
        return dict(receipt,oldDesktopOpenedEmptyDefault=True)
    sessions = [result['rejection']] if result['installed'] else [result[key] for key in ('cancelled','imported','reopened')]
    for session in sessions:
        assert session['exit'] == 0 and session['pid'] > 0 and session['hwnd'] > 0 and '--profile' not in session['command']
        if session['case'] != 'reopen':
            prompt = session['prompt']
            assert prompt['heading'] in ('Import your .NET profile?','Vorhandenes .NET-Profil übernehmen?')
            assert (prompt['source'],prompt['destination']) == (str(source),str(dest)) and prompt['sourceLabel'] and prompt['destLabel']
            assert all(prompt[k] for k in ('confirm','proceed','quit'))
    if result['installed']:
        rejection = sessions[0]
        assert result['stage'] == 'guided-installed' and result['uploads'] == 0 and rejection['case'] == 'reject'
        assert rejection['afterRefusal'] == dict(defaultExists=False,destinationExists=False,registryExists=False,watcherCount=0)
        assert 'MSI' in rejection['rejection'] and rejection['continued']
        assert result['wpfExeSha256'] == 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
        return dict(receipt,source=str(source),destination=str(dest),installedRefusal=rejection['rejection'],
                    continuedWithoutImport=rejection['continued'])
    assert result['stage'] == 'guided-retired' and result['uploads'] == 1
    assert not result['defaultCreated'] and result['afterQuit'] == dict(defaultExists=False,destinationExists=False,
               registryExists=False,uploads=0,donorFiles=seed['files'],photo=original)
    cancelled, imported, reopened = sessions
    assert (cancelled['case'],imported['case'],reopened['case']) == ('quit','confirm','reopen')
    assert len({s['pid'] for s in sessions}) == 3
    if 'restore' in cancelled:
        restored = cancelled['restore']
        assert restored['primaryPid'] == cancelled['pid'] != restored['secondPid'] and restored['secondExit'] == 0
        assert restored['minimizedBefore'] and not restored['minimizedAfter']
        assert restored['hwnd'] == cancelled['hwnd'] and restored['heading'] == cancelled['prompt']['heading']
        receipt['restoredImportDialog'] = restored
    else:
        assert result['revision'] == '56dfbd890bf3690a614017fdc23fbe450294cb2a'
    assert result['claim']['source'] == str(source) and result['claim']['destination'] == str(dest)
    rows = result['rows']
    old, new = rows['sync_entries']
    new_clock = rows['sync_account_status'][0]['last_successful_sync_utc']
    assert old == seed['before']['sync_entries'][0] and new['asset_id'] == 'guided-rust-asset'
    assert new['relative_path'] == PureWindowsPath(result['newPhoto']['path']).name == 'guided-rust.jpg'
    assert new['account_scope'] == old['account_scope'] and new['rowid'] != old['rowid']
    assert result['newPhoto']['sha256'] == result['uploadedOriginalSha256'] == hashlib.sha256(b'\xff\xd8new original after the guided WPF import\xff\xd9').hexdigest()
    assert new_clock > result['shippingClock'] and '1 uploaded' in imported['newScan']
    for session, clock, skip in ((imported,result['shippingClock'],1),(reopened,new_clock,2)):
        assert session['clock'].endswith(clock) and '0 uploaded' in session['initialScan'] and f'{skip} unchanged' in session['initialScan']
        assert str(dest) in session['watcher']['command'] and result['claimSha256'] in session['watcher']['command']
    return dict(receipt,source=str(source),destination=str(dest),claimSha256=result['claimSha256'],quitBeforeImport=True,
                firstScan=imported['initialScan'],transfer=imported['newScan'],reopenedScan=reopened['initialScan'],
                importedClock=new_clock,uploadedOriginalSha256=result['uploadedOriginalSha256'])


def verify_old_pending(result, seed, phase, seed_receipt):
    old_worker = 'd6d278e57cf811096d680cdd14eb248655c977686a9b9e9d26973b5055d37a71'
    assert result['oldWorkerSha256'] == COMMON['read'](phase/'inputs.json')['files']['old/immich-folder-watch-worker.exe'] == old_worker
    assert result['donorFiles'] == seed['files'] and result['rows'] == seed['before']
    assert result['claim']['destination'] == result['destination'] and 'stagedDatabase' not in result['claim']
    assert result['claimSha256'] == result['recovered'] and result['stagingDirectoryId'] > 0
    config = result['originals']['config.yaml'][1]
    database = result['originals']['sync-state.db'][1]
    assert result['claim']['configSha256'] == config == seed['files']['config.yaml'][1]
    assert database == seed['files']['sync-state.db'][1]
    changed = result['wrongDatabase']
    wal = result['activeWal']
    assert changed['files']['sync-state.db'][1] != database == wal['files']['sync-state.db'][1]
    assert all(wal['files']['sync-state.db'+suffix] for suffix in ('-wal','-shm'))
    assert all('older staged import lacks a database checksum' in case[k] for case in (changed,wal)
               for k in ('discovery','confirmation','manual'))
    return dict(revision=result['revision'],packageSha256=result['packageSha256'],nativeSha256=sha(phase/'guided.json'),
                wpfSeedSha256=sha(seed_receipt),stage=result['stage'],oldWorkerSha256=old_worker,
                originalDbSha256=database,claimSha256=result['claimSha256'],originalStageResumed=True,
                substitutedDatabaseRefused=True,activeWalRefused=True,shippingClock=seed['before']['sync_account_status'][0]['last_successful_sync_utc'],
                guestSlotFree=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('phase','wpf_seed_receipt','package'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.phase,args.wpf_seed_receipt,args.package),indent=2))
