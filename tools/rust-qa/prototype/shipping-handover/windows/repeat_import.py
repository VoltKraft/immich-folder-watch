"""Re-import a real Windows profile after the reinstalled WPF application synchronized it."""
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
trial = runpy.run_path(str(HERE / 'import_trial.py'))
DISC, LOCAL, SOURCE, PREVIOUS, AREA, MEDIA = (trial[k] for k in ('DISC', 'LOCAL', 'SOURCE', 'DEST', 'AREA', 'MEDIA'))
REGISTRY = LOCAL / 'immich-folder-watch-imports'
CLAIM = REGISTRY / 'installed-profile-v1.json'
WPF_ARRIVAL = b'third original uploaded only by the reinstalled .NET worker\n'
RUST_ARRIVAL = b'fourth original after the second transfer to Rust\n'
PHOTO = MEDIA / 'after-second-switch.jpg'


def inventory(root):
    return {p.relative_to(root).as_posix(): [p.stat().st_ino, trial['digest'](p)]
            for p in sorted(root.rglob('*')) if p.is_file()}


def selected(worker, *args, refused=False):
    result = subprocess.run([worker, *args], capture_output=True, encoding='utf-8', timeout=35)
    assert trial['FIXTURE']['KEY'] not in result.stdout + result.stderr
    if refused:
        assert result.returncode == 1, (args, result.stderr)
        return json.loads(result.stderr)['error']
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def observe(gui, mode, destination=None, clock=''):
    editor = runpy.run_path(str(trial['PROTO'] / 'windows_editor.py'))['EDITOR_INPUT']
    script = editor + (HERE/'launch_controls.ps1').read_text(encoding='ascii') + (HERE/'repeat_import.ps1').read_text(encoding='ascii')
    env = dict(os.environ, IFW_LAUNCH_GUI=str(gui), IFW_REPEAT_MODE=mode, IFW_REPEAT_SOURCE=str(SOURCE),
               IFW_REPEAT_PREVIOUS=str(PREVIOUS), IFW_REPEAT_DEST=str(destination or ''), IFW_REPEAT_CLOCK=clock,
               IFW_REPEAT_FILE=str(PHOTO), IFW_REPEAT_BYTES=base64.b64encode(RUST_ARRIVAL).decode(),
               IFW_REPEAT_TITLE='Aktualisiertes .NET-Profil übernehmen?', IFW_REPEAT_CONFIRM='Aktualisiertes Profil übernehmen',
               IFW_REPEAT_ERROR='Das gespeicherte Profil konnte nicht geöffnet werden')
    return trial['WINDOWS']['run_ps'](script, env=env, timeout=100)


def run():
    platform = trial['WINDOWS']['preflight']()
    manifest = json.loads((DISC/'manifest.json').read_bytes())
    assert all(trial['digest'](DISC/name) == value for name, value in manifest['files'].items())
    stage = manifest['stage']
    assert stage in ('repeat-control', 'repeat-import') and not trial['APP'].exists()
    returned = json.loads((DISC/'returned-wpf.json').read_bytes())
    assert returned['status'] == 'passed' and returned['result']['stage'] == 'rollback'
    donor = returned['result']['result']['shippingRows']
    seed = json.loads((AREA/'seed.json').read_bytes())
    switch = json.loads((AREA/'switch.json').read_bytes())
    prior = switch['rows']
    assert trial['rows'](SOURCE, stopped=True) == donor and trial['rows'](PREVIOUS/'active', stopped=True) == prior
    assert donor['sync_entries'][:2] == prior['sync_entries'] and [r['asset_id'] for r in donor['sync_entries']] == [
        'old-wpf-asset', 'new-rust-asset', 'after-return-id']
    clock = donor['sync_account_status'][0]['last_successful_sync_utc']
    assert clock > prior['sync_account_status'][0]['last_successful_sync_utc']
    originals = {'from-dotnet.jpg': trial['ORIGINAL'], 'from-rust.jpg': trial['NEW'], 'after-return.jpg': WPF_ARRIVAL}
    assert all((MEDIA/name).read_bytes() == value for name, value in originals.items()) and not PHOTO.exists()
    photos = inventory(MEDIA)
    source_files, prior_files, claim_hash = trial['fingerprints'](), inventory(PREVIOUS), trial['digest'](CLAIM)
    old_claim = json.loads(CLAIM.read_bytes())
    assert old_claim == switch['imported']['importedProfile'] == json.loads((PREVIOUS/'legacy-import.json').read_bytes())
    assert Path(old_claim['destination']) == PREVIOUS and Path(old_claim['source']) == SOURCE
    assert (MEDIA/'from-dotnet.jpg').stat().st_ino == seed['mediaIdentity']

    successor = REGISTRY / ('successor-' + claim_hash + '.json')
    assert not successor.exists() and 'active/settings-transactions' not in prior_files

    def preserved(new_claim=None):
        assert trial['fingerprints']() == source_files and trial['rows'](SOURCE, stopped=True) == donor
        assert trial['digest'](CLAIM) == claim_hash and trial['rows'](PREVIOUS/'active', stopped=True) == prior
        retained = inventory(PREVIOUS)
        if new_claim is None:
            assert not successor.exists()
        else:
            assert json.loads(successor.read_bytes()) == new_claim
            assert json.loads((PREVIOUS/'active/settings-transactions').read_bytes()) == {
                'format': 'ifw-retired-import-v1', 'successor': new_claim}
            del retained['active/settings-transactions']
        assert retained == prior_files
        for name, metadata in photos.items():
            path = MEDIA / name
            assert [path.stat().st_ino, trial['digest'](path)] == metadata

    with tempfile.TemporaryDirectory(prefix='ifw-repeat-package-') as tmp:
        pair = Path(tmp)
        package = trial['unpack_package'](pair)
        worker, gui = (pair / trial['WINDOWS'][key] for key in ('WORKER', 'GUI'))
        result = dict(packageSha256=package['sha256'], workerSha256=trial['digest'](worker), guiSha256=trial['digest'](gui),
                      priorClaimSha256=claim_hash, returnedWpfReceiptSha256=trial['digest'](DISC/'returned-wpf.json'),
                      previousRowIds=[r['rowid'] for r in prior['sync_entries']], sourceFiles=source_files,
                      sourceRows=donor, originalMedia=photos)
        claim = None
        with trial['peer'](seed['port'], 'after-second-switch-id') as peer:
            if stage == 'repeat-control':
                error = selected(worker, 'select-profile', '--offer-import', refused=True)
                assert 'changed since handover' in error
                blocked = observe(gui, 'old')
                assert 'changed since handover' in blocked['detail']
                assert trial['digest'](CLAIM) == claim_hash and not peer.uploads
                result.update(error=error, blocked=blocked)
            else:
                offer = selected(worker, 'select-profile', '--offer-import')['importOffer']
                dest = Path(offer['destination'])
                assert Path(offer['source']) == SOURCE and Path(offer['previousDestination']) == PREVIOUS
                assert dest.parent == LOCAL and dest != PREVIOUS and not dest.exists()
                before = observe(gui, 'cancel', dest)
                assert not dest.exists() and not peer.uploads and trial['digest'](CLAIM) == claim_hash
                preserved()
                assert selected(worker, 'select-profile', '--offer-import')['importOffer'] == offer
                accepted = observe(gui, 'confirm', dest, clock)
                assert not peer.uploads and trial['rows'](dest/'active', stopped=True) == donor
                assert trial['digest'](dest/'active/config.yaml') == source_files['config.yaml'][1]
                claim = json.loads(successor.read_bytes())
                assert claim == json.loads((dest/'legacy-import.json').read_bytes()) and Path(claim['destination']) == dest
                assert claim['previousSelection'] == claim_hash and Path(claim['previousDestination']) == PREVIOUS
                token = selected(worker, 'select-profile')['selection']
                assert token == trial['digest'](successor) != claim_hash
                stale = selected(worker, '--profile', str(PREVIOUS), '--expect-profile', claim_hash,
                                 'select-profile', '--background', refused=True)
                assert 'reserved for an earlier import' in stale and not peer.uploads
                arrival = observe(gui, 'arrival', dest, clock)
                latest = trial['rows'](dest/'active', stopped=True)
                assert latest['sync_entries'][:3] == donor['sync_entries'] and len(latest['sync_entries']) == 4
                assert latest['sync_entries'][3]['asset_id'] == 'after-second-switch-id'
                assert PHOTO.read_bytes() == RUST_ARRIVAL and peer.uploads == [RUST_ARRIVAL]
                final = observe(gui, 'reopen', dest, latest['sync_account_status'][0]['last_successful_sync_utc'])
                assert trial['rows'](dest/'active', stopped=True) == latest and peer.uploads == [RUST_ARRIVAL]
                assert len({ui['pid'] for ui in (before, accepted, arrival, final)}) == 4
                assert all(token in ui['watcher']['command'] for ui in (accepted, arrival, final))
                result.update(offer=offer, cancelled=before, accepted=accepted, arrival=arrival, reopened=final,
                              newClaimSha256=token, staleLoginRefusal=stale, latest=latest,
                              posted=[hashlib.sha256(body).hexdigest() for body in peer.uploads])
            preserved(claim)
        result.update(priorFiles=prior_files, previousProfilePreserved=True, donorPreserved=True)
    return dict(stage=stage, platform=platform, manifestSha256=trial['digest'](DISC/'manifest.json'), result=result)


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=True))
