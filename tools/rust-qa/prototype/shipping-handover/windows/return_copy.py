"""Verify the copy prepared by the Windows desktop with a pending uploadNew original."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import tempfile
import time


ORIGINAL = b'\xff\xd8new arrival before returning the profile to WPF\xff\xd9'
ASSET = 'gui-final-scan-asset'
GERMAN = dict(prepare='Rückkehr zu .NET vorbereiten', confirm='Abschlussscan starten und Kopie vorbereiten',
              prompt='Geprüfte Kopie für .NET vorbereiten?', refused='Rückkehrkopie konnte nicht vorbereitet werden',
              scope='Der Abschlussscan berücksichtigt nur ausgewählte Dateien. Sichere Änderungen an ausgeschlossenen '
                    'Dateien und inaktiven Ordnern separat. Die Prüfsummen für ausstehende Bereinigungen bleiben im Rust-Profil.',
              reason='Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen.',
              ready='Geprüfte Kopie für .NET')


def pending_photo(area):
    return area / 'New photos' / 'queued-before-return.jpg'


def generation(directory, digest):
    data = (directory / 'recovery.manifest').read_bytes()
    magic, number, owner, yaml_size, yaml_sha, db_size, db_sha = struct.unpack('>8sQ32s4xQ32sQ32s', data)
    assert magic == b'IFWREC01' and directory.name == f'ifw-backup-{number:016x}'
    for file, length, checksum in [('config.yaml', yaml_size, yaml_sha), ('snapshot.db', db_size, db_sha)]:
        assert (directory / file).stat().st_size == length and digest(directory / file) == checksum.hex()
    return dict(sequence=str(number), profileId=owner.hex(), configSha256=yaml_sha.hex(),
                databaseSha256=db_sha.hex())


def observe(guided, seed, editor, before):
    trial = guided['TRIAL']
    profile, photo = guided['DEST'], pending_photo(trial['AREA'])
    assert not photo.exists() and not list(profile.glob('ifw-restored-*'))
    source_files = seed['files']
    assert trial['fingerprints']() == source_files
    expected_hash = hashlib.sha256(ORIGINAL).hexdigest()
    replies = []
    with tempfile.TemporaryDirectory(dir=trial['AREA']) as temp:
        gates = Path(temp)

        class Peer(trial['FIXTURE']['Peer']):
            def accept_original(self, body):
                assert body == ORIGINAL
                code = 201 if (gates/'allow-upload').exists() else 503
                replies.append(dict(status=code, bytes=len(body), sha256=hashlib.sha256(body).hexdigest()))
                if code == 503:
                    (gates/'received-refused').touch()
                    return self.respond(503, {})
                return super().accept_original(body)

        with trial['peer'](seed['port'], ASSET, handler=Peer), ThreadPoolExecutor(max_workers=1) as pool:
            here = Path(__file__).parent
            script = (guided['EDITOR'] + (here/'launch_controls.ps1').read_text('ascii')
                      + (here/'return_copy.ps1').read_text('ascii'))
            env = dict(os.environ, IFW_LAUNCH_GUI=str(editor), IFW_RETURN_PROFILE=str(profile),
                       IFW_RETURN_FILE=str(photo), IFW_RETURN_BODY=base64.b64encode(ORIGINAL).decode('ascii'),
                       IFW_RETURN_GATES=str(gates), IFW_RETURN_DE=json.dumps(GERMAN,ensure_ascii=False))
            gui = pool.submit(trial['WINDOWS']['run_ps'], script, env=env, timeout=165)
            end = time.monotonic() + 115
            while not (gates/'ui-refused').exists():
                if gui.done():
                    raise AssertionError(f'No refusal before editor exit: {gui.result()}')
                if time.monotonic() >= end:
                    raise TimeoutError('Desktop did not show a refused final scan.')
                time.sleep(.1)
            assert replies and all(r['status']==503 and r['sha256']==expected_hash for r in replies)
            journal = {p.name:trial['digest'](p) for p in profile.glob('upload-new-*.pending')}
            rejected_rows = trial['rows'](profile/'active', stopped=True)
            assert journal and rejected_rows == before and not list(profile.glob('ifw-restored-*'))
            assert trial['fingerprints']() == source_files
            identity = guided['photo'](photo)
            count = len(replies)
            (gates/'allow-upload').touch()
            ui = gui.result()
    assert replies[count:] == [dict(status=201, bytes=len(ORIGINAL), sha256=expected_hash)]
    assert guided['photo'](photo) == identity and identity['sha256'] == expected_hash
    published, = profile.glob('ifw-restored-*')
    assert str(published) == ui['directory'] and {p.name for p in published.iterdir()} == {'config.yaml','sync-state.db'}
    record = generation(profile/'backups'/published.name.replace('ifw-restored-', 'ifw-backup-'), trial['digest'])
    acl = runpy.run_path(str(trial['PROTO']/'checkpoint_acl.py'))['verify'](profile, published, require_broad_parent=False)
    restored = dict(record, directory=str(published))
    for name,key in [('config.yaml','configSha256'), ('sync-state.db','databaseSha256')]:
        assert trial['digest'](published/name) == record[key]
    assert record['configSha256'] == source_files['config.yaml'][1]
    after = trial['rows'](published, stopped=True)
    assert before['sync_entries'] == after['sync_entries'][:-1]
    row = after['sync_entries'][-1]
    assert (row['relative_path'],row['source_path'],row['asset_id'],row['file_size']) == (photo.name,str(photo.parent),ASSET,len(ORIGINAL))
    assert after['sync_account_status'][0]['last_successful_sync_utc'] > before['sync_account_status'][0]['last_successful_sync_utc']
    return dict(ui=ui, photo=identity, requests=replies, rejectedRows=rejected_rows, rejectedJournal=journal,
                exportsAfterRefusal=0, generation=record, copy=restored, windowsAcl=acl)
