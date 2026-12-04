"""Reconcile the fresh Windows WPF/Rust/WPF trial with its original release and portable ZIP."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import zipfile


RELEASE = Path(__file__).resolve().parents[4] / 'RustCompatibilityOracle/installed/release.json'
WPF = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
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
    assert stages['rust'] == stages['reopened'] == stages['restored'] == stages['wpfBeforeWitness']
    assert stages['returned'] == stages['wpfReopened']
    previous, clocks, file_ids = [], [], set()
    for stage, original in zip(('seed', 'rust', 'returned'), ORIGINALS, strict=True):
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
        photo = result['photos'][phase]
        assert PureWindowsPath(photo['path']).name == name and row['file_size'] == photo['bytes'] == len(data)
        assert photo['sha256'] == hashlib.sha256(data).hexdigest() and photo['ntfsId'] > 0
        file_ids.add(photo['ntfsId'])
        previous = entries
    assert len(file_ids) == 3
    bodies = result['uploads']
    expected = {key: [] for key in ('seed', 'reject', 'import', 'reopen', 'checkpoint', 'return', 'wpfReopen')}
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
    for session, stamp in zip(wpf[1:], clocks[1:], strict=True):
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


def verify_msi(stages, release):
    log_digests = set()
    for name in ('install', 'remove', 'reinstall'):
        stage = stages[name]
        assert stage['stage'] == name and stage['exitCode'] == 0 and stage['msiSha256'] == release['sha256']
        assert stage['productCode'].upper() == '{50554B02-DB63-4388-A959-8F0B25856F5A}'
        present = name != 'remove'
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
    assert len(log_digests) == 3


def verify(run, msi, package):
    release = read(RELEASE)['assets']['windows-x64']
    assert digest(msi) == release['sha256'] and msi.stat().st_size == release['bytes']
    inputs, installation, result = [read(run / name) for name in ('inputs.json', 'installation.json', 'result.json')]
    assert inputs['trial'] == installation['trial'] == 'guided-handover'
    assert inputs['shipping']['asset'] == release['id'] and inputs['shipping']['msiSha256'] == release['sha256']
    assert result['standardUser'] and result['architecture'].upper() == 'AMD64'
    assert installation['completed'] and installation['uiResultAccepted'] and installation['desktop']['fs'] == 'NTFS'
    assert not installation['desktop']['administrator'] and installation['ramMiB'] == 2048
    ready = read(run / 'desktop-ready.json')
    assert ready['scratch'] == installation['scratch'] and ready['desktop'] == installation['desktop']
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
    verify_msi(result['msi'], release)
    clocks = verify_transfers(result)
    verify_desktops(result, clocks)
    verify_files(result)
    return dict(revision=result['sourceRevision'], packageSha256=result['packageSha256'], msiSha256=release['sha256'],
                assetIds=[row[2] for row in ORIGINALS], accountTimes=clocks, uploads=result['uploads'],
                wpfDisplayedTimes=[result['wpf'][s]['visibleClock']['text'] for s in ('returned', 'reopened')],
                returnedGeneration=result['restoredCopy']['sequence'],
                observerRetries=len(installation.get('observerFailures', {})),
                receipts={name: digest(run / name) for name in
                          ('inputs.json', 'installation.json', 'desktop-ready.json', 'result.json')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('msi', type=Path)
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.run, args.msi, args.package), indent=2))
