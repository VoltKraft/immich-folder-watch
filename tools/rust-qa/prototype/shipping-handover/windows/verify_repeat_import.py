"""Reconcile both Windows desktop trials with the original WPF rollback and published compiler inputs."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import runpy
import zipfile

COMMON = runpy.run_path(str(Path(__file__).with_name('verify_powercut.py')))
read, sha = COMMON['read'], COMMON['sha']
PREFIX = 'immich-folder-watch-windows-x64/'
EXES = {'worker': ('immich-folder-watch-worker.exe', 'workerSha256', 'build.json'),
        'desktop': ('immich-folder-watch.exe', 'guiSha256', 'compiler.json')}


def phase_result(phase, expected, returned):
    wrapper = read(phase/'guest.json')
    assert wrapper['status'] == 'passed'
    guest = wrapper['result']
    inputs = read(phase/'inputs.json')
    assert guest['stage'] == inputs['stage'] == expected
    assert guest['platform']['filesystem'] == 'NTFS' and not guest['platform']['hasNetworkAdapter']
    assert guest['platform']['architecture'] and guest['platform']['account'].endswith('\\ifw-test')
    assert sha(phase/'inputs.iso') == inputs['dvdSha256'] and guest['manifestSha256'] == inputs['manifestSha256']
    assert read(phase.parent/'runtime-control/qmp-memory.json') == {'base-memory': 2147483648, 'plugged-memory': 0}
    assert read(phase.parent/'shutdown.json') == dict(vmStopped=True, guestSlotFree=True, guestMemoryMiB=2048, stop='ACPI')
    result = guest['result']
    assert result['donorPreserved'] and result['previousProfilePreserved']
    assert result['returnedWpfReceiptSha256'] == inputs['files']['returned-wpf.json'] == sha(returned)
    assert result['packageSha256'] == inputs['files']['prototype.zip']
    for exe, key, _ in EXES.values():
        assert result[key] == inputs['files'][exe]
    return result, inputs['revision']


def verify(control, candidate, returned, portable):
    old, old_revision = phase_result(control, 'repeat-control', returned)
    new, revision = phase_result(candidate, 'repeat-import', returned)
    parents = read(control.parent/'runtime-control/backing-identities.json')
    assert parents == read(candidate.parent/'runtime-control/backing-identities.json')
    rollback = read(returned)['result']['result']
    assert rollback['originalAndImportedMappingsPreserved'] and rollback['newShippingUpload'] == 1
    assert rollback['shippingRows'] == old['sourceRows'] == new['sourceRows']
    for key in ('priorClaimSha256','previousRowIds','sourceFiles','originalMedia','priorFiles'):
        assert old[key] == new[key]
    assert 'changed since handover' in old['error'] and old['blocked']['detail'] == old['error']
    assert old['blocked']['exit'] == 0 and not old['blocked']['startupLinks']
    assert sha(portable) == new['packageSha256'] and old_revision != revision
    compiler = read(candidate.parent/'compiler-downloads.json')
    with zipfile.ZipFile(portable) as package:
        assert package.testzip() is None and package.read(PREFIX+'REVISION.txt').decode().strip() == revision
        member_hashes = dict(reversed(line.split('  ',1)) for line in package.read(PREFIX+'SHA256SUMS').decode().splitlines())
        assert {k.removeprefix(PREFIX) for k in package.namelist()} == set(member_hashes) | {'SHA256SUMS'}
        for name, digest in member_hashes.items():
            assert hashlib.sha256(package.read(PREFIX+name)).hexdigest() == digest
        for role, (exe, key, metadata) in EXES.items():
            archive = candidate.parent/(role+'.zip')
            assert compiler[role]['sha256'] == sha(archive)
            with zipfile.ZipFile(archive) as acquisition:
                record = json.loads(acquisition.read(metadata))
                assert record['revision'] == revision and record['target'] == 'x86_64-pc-windows-msvc'
                assert hashlib.sha256(acquisition.read(exe)).hexdigest() == member_hashes[exe] == new[key]
    donor = new['sourceRows']
    latest = new['latest']
    assert latest['sync_entries'][:3] == donor['sync_entries'] and len(latest['sync_entries']) == 4
    assert new['previousRowIds'] == [r['rowid'] for r in donor['sync_entries'][:2]]
    row = latest['sync_entries'][3]
    body = b'fourth original after the second transfer to Rust\n'
    assert row['asset_id'] == 'after-second-switch-id' and row['file_size'] == len(body)
    assert row['relative_path'] == 'after-second-switch.jpg' and row['account_scope'] == donor['sync_entries'][0]['account_scope']
    assert new['posted'] == [hashlib.sha256(body).hexdigest()]
    source, previous, destination = (PureWindowsPath(new['offer'][key]) for key in ('source','previousDestination','destination'))
    assert len({source, previous, destination}) == 3 and not new['offer']['resume']
    assert new['priorClaimSha256'] != new['newClaimSha256'] and 'reserved for an earlier import' in new['staleLoginRefusal']
    sessions = [new[name] for name in ('cancelled', 'accepted', 'arrival', 'reopened')]
    assert len({session['pid'] for session in sessions}) == 4
    for session in sessions:
        assert session['hwnd'] > 0 and session['exit'] == 0 and '--profile' not in session['command']
        assert not session['startupLinks']
    for session in sessions[:2]:
        prompt = session['prompt']
        assert prompt['heading'] in ('Import the updated .NET profile?', 'Aktualisiertes .NET-Profil übernehmen?')
        assert [PureWindowsPath(prompt[k]) for k in ('source','previous','destination')] == [source, previous, destination]
    clock = donor['sync_account_status'][0]['last_successful_sync_utc']
    final_clock = latest['sync_account_status'][0]['last_successful_sync_utc']
    assert final_clock > clock
    for session, value, count in zip(sessions[1:], (clock, clock, final_clock), (3, 3, 4), strict=True):
        assert session['clock'].endswith(value)
        assert f'{count} unchanged' in session['scan'] and '0 uploaded' in session['scan']
        assert new['newClaimSha256'] in session['watcher']['command'] and str(destination) in session['watcher']['command']
    assert '1 uploaded' in new['arrival']['arrival']
    return dict(revision=revision, packageSha256=sha(portable), compilerArtifacts=compiler,
                controlRevision=old_revision, controlSha256=sha(control/'guest.json'), nativeSha256=sha(candidate/'guest.json'),
                returnedWpfSha256=sha(returned), originalAssetIds=[r['asset_id'] for r in donor['sync_entries']],
                staleSelectionRefused=new['staleLoginRefusal'], originalFilesPreserved=len(new['priorFiles']),
                fourthAsset=row['asset_id'], fourthOriginalSha256=new['posted'][0], openedClock=clock, reopenedClock=final_clock,
                scans=[s['scan'] for s in sessions[1:]], previousLoginShortcut=False, guestMemoryMiB=2048, guestSlotFree=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('control','candidate','returned','portable'):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2))
