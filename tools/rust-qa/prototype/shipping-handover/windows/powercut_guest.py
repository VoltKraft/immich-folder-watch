"""Recover the installed WPF profile and one later Rust transfer across two abrupt Windows stops."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import time
import traceback

TRIAL = runpy.run_path(str(Path(__file__).with_name('import_trial.py')))
AREA, SOURCE, DEST, MEDIA, WORKER, DISC = (TRIAL[k] for k in ('AREA', 'SOURCE', 'DEST', 'MEDIA', 'WORKER', 'DISC'))
invoke, digest, rows = (TRIAL[k] for k in ('invoke', 'digest', 'rows'))
FIRST, SECOND = MEDIA / 'from-dotnet.jpg', MEDIA / 'from-rust.jpg'


def unchanged(result, count):
    assert result['unchanged'] == count and all(result[k] == 0 for k in ('uploaded', 'downloaded', 'failed', 'pending')), result


def emit(payload):
    print(json.dumps(payload, separators=(',', ':')), flush=True)


def expect_cut(context, **receipt):
    emit(dict(context, event='ack', **receipt))
    # No more product calls or fixture filesystem activity after the acknowledgement.
    time.sleep(120)
    raise TimeoutError('Host did not stop the disposable guest after acknowledgement')


def checked_seed(seed):
    assert TRIAL['fingerprints']() == seed['files'] and rows(SOURCE, stopped=True) == seed['before']
    assert FIRST.stat().st_ino == seed['mediaIdentity'] and FIRST.read_bytes() == TRIAL['ORIGINAL']


def run(*, preflight=None, unpack_package=None, accepted_trial=None):
    """Share the recovery checks with the fresh, encrypted desktop fixture."""
    native = (preflight or TRIAL['WINDOWS']['preflight'])()
    manifest = json.loads((DISC / 'manifest.json').read_bytes())
    for name, value in manifest['files'].items():
        assert digest(DISC / name) == value, name
    stage = manifest['stage']
    context = dict(stage=stage, boot=os.environ['IFW_TEST_BOOT'], revision=manifest['revision'],
                   manifestSha256=digest(DISC / 'manifest.json'), seedSha256=digest(AREA / 'seed.json'))
    seed = json.loads((AREA / 'seed.json').read_bytes())
    context['seedResultSha256'] = hashlib.sha256(json.dumps(seed, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if stage == 'guided-installed':
        assert TRIAL['digest'](TRIAL['APP']) == TRIAL['WPF_HASH']
    else:
        assert not TRIAL['APP'].exists()
    checked_seed(seed)
    emit(dict(context, event='ready', platform=native))
    active = DEST / 'active'
    if stage == 'guided-old-stage':
        observer = runpy.run_path(str(Path(__file__).with_name('legacy_pending.py')))
        result = observer['trial'](seed)
        emit(dict(context,event='guided',**result))
        return
    if stage in ('guided-installed','guided-retired'):
        observer = runpy.run_path(str(Path(__file__).with_name('guided_import.py')))
        result = observer['trial'](seed,context['revision'],stage)
        emit(dict(context,event='guided',**result))
        return
    if stage == 'ordinary-launch':
        observer = runpy.run_path(str(Path(__file__).with_name('ordinary_launch.py')))
        def finished(name):
            emit(dict(context,event='step',step=name))
        result = observer['trial'](seed,context['revision'],finished)
        emit(dict(context,event='launched',**result))
        return
    if stage == 'open-logs':
        observer = runpy.run_path(str(Path(__file__).with_name('open_logs.py')))
        result = observer['trial'](seed)
        emit(dict(context,event='opened',**result))
        return
    if stage in ('cut-import','cut-accepted'):
        assert not DEST.exists() and not SECOND.exists()
        package = (unpack_package or TRIAL['unpack_package'])()
        # The installation is an input to the crash trial. Finish writing its members first.
        for name in [*package['members'], 'SHA256SUMS']:
            with (WORKER.parent / name).open('r+b') as member:
                os.fsync(member.fileno())
        imported = invoke(DEST, 'import-legacy', SOURCE)
        assert not imported['alreadyImported'] and imported['importedProfile']['configSha256'] == seed['files']['config.yaml'][1]
        if stage == 'cut-accepted':
            trial = accepted_trial or runpy.run_path(str(Path(__file__).with_name('accepted_guest.py')))['trial']
            trial(context, seed, dict(imported=imported, packageSha256=package['sha256']))
            return
        expect_cut(context, imported=imported, packageSha256=package['sha256'])
    previous = json.loads((DISC / 'previous.json').read_bytes())
    assert previous['boot'] != context['boot'] and previous['seedSha256'] == context['seedSha256']
    assert previous['revision'] == context['revision'] and previous['event'] == 'ack'
    assert digest(WORKER) == digest(DISC / WORKER.name)
    gui = WORKER.with_name(TRIAL['WINDOWS']['GUI'])
    assert digest(gui) == digest(DISC / gui.name)
    assert digest(active / 'config.yaml') == seed['files']['config.yaml'][1]
    record = previous['imported']['importedProfile']
    registry = TRIAL['LOCAL'] / 'immich-folder-watch-imports'
    assert json.loads((registry / 'installed-profile-v1.json').read_bytes()) == record
    assert json.loads((DEST / 'legacy-import.json').read_bytes()) == record
    assert not (DEST.parent / record['stagingName']).exists()
    if stage == 'recover-accepted':
        trial = accepted_trial or runpy.run_path(str(Path(__file__).with_name('accepted_guest.py')))['trial']
        trial(context, seed, previous)
        return
    description = invoke(DEST, 'describe')
    assert description['revision'] == seed['revision'] and description['hasApiKey']
    assert description['sources'][0]['path'] == str(MEDIA)
    imported = invoke(DEST, 'import-legacy', SOURCE)
    assert imported['alreadyImported'] and imported['importedProfile'] == previous['imported']['importedProfile']
    if stage == 'cut-transfer':
        assert previous['stage'] == 'cut-import' and not SECOND.exists()
        assert rows(active, stopped=True) == seed['before']
        assert description['lastSuccessfulSync'] == seed['before']['sync_account_status'][0]['last_successful_sync_utc']
        alternate = AREA / 'unused duplicate'
        refusal = invoke(alternate, 'import-legacy', SOURCE, success=False)
        assert 'handover already exists' in refusal['error'] and not alternate.exists()
        with TRIAL['peer'](seed['port'], 'new-rust-asset') as server:
            first = invoke(DEST, 'scan')
            unchanged(first, 1)
            assert not server.uploads
            with SECOND.open('xb') as addition:
                addition.write(TRIAL['NEW'])
                addition.flush()
                os.fsync(addition.fileno())
            file_id = SECOND.stat().st_ino
            scan, checkpoint = invoke(DEST, 'scan', '--checkpoint')
            assert scan['uploaded'] == scan['unchanged'] == 1 and not scan['failed'] and server.uploads == [TRIAL['NEW']]
            expect_cut(context, imported=imported, scan=scan, checkpoint=checkpoint['checkpoint'],
                       packageSha256=previous['packageSha256'], firstScan=first, secondIdentity=file_id)
    assert stage == 'recover-transfer' and previous['stage'] == 'cut-transfer'
    contents = rows(active, stopped=True)
    a, b = contents['sync_entries']
    assert a == seed['before']['sync_entries'][0] and b['asset_id'] == 'new-rust-asset' and b['relative_path'] == SECOND.name
    assert b['rowid'] != a['rowid'] and b['account_scope'] == a['account_scope']
    assert description['lastSuccessfulSync'] == previous['scan']['lastSuccessfulSync'] == contents['sync_account_status'][0]['last_successful_sync_utc']
    assert SECOND.stat().st_ino == previous['secondIdentity'] and SECOND.read_bytes() == TRIAL['NEW']
    sealed = previous['checkpoint']
    restored = invoke(DEST, 'restore-copy', sealed['sequence'])['restoredCopy']
    assert restored['profileId'] == sealed['profileId'] and restored['sequence'] == sealed['sequence']
    copy = Path(restored['directory']).resolve(strict=True)
    assert copy.parent == DEST and rows(copy, stopped=True) == contents
    for name, key in [('sync-state.db','databaseSha256'), ('config.yaml','configSha256')]:
        assert digest(copy / name) == restored[key] == sealed[key]
    with TRIAL['peer'](seed['port'], 'unexpected-duplicate') as server:
        scans = [invoke(DEST, 'scan') for _ in range(2)]
        for scan in scans:
            unchanged(scan, 2)
        desktop = TRIAL['WINDOWS']['observe_gui'](gui, DEST)
        assert not server.uploads
    checked_seed(seed)
    assert rows(active, stopped=True) == contents
    assert SECOND.stat().st_ino == previous['secondIdentity'] and SECOND.read_bytes() == TRIAL['NEW']
    emit(dict(context, event='recovered', imported=imported, packageSha256=previous['packageSha256'],
              scans=scans, repeatedUploads=0, rows=contents, restored=restored, desktop=desktop,
              donorFiles=TRIAL['fingerprints'](),
              originals={f.name:[f.stat().st_ino,digest(f)] for f in (FIRST,SECOND)}))


if __name__ == '__main__':
    try:
        run()
    except Exception:
        emit(dict(event='error', error=traceback.format_exc()))
        raise
