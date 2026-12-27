"""Offer and complete a real WPF profile import through the ordinary Windows desktop."""
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
TRIAL = runpy.run_path(str(HERE/'import_trial.py'))
EDITOR = runpy.run_path(str(HERE.parents[1]/'windows_editor.py'))['EDITOR_INPUT']
OLD = '52b44ece6c681ad8733db8a5e1505003555b173c'
NEW = b'\xff\xd8new original after the guided WPF import\xff\xd9'
LOCAL, SOURCE, MEDIA = (TRIAL[k] for k in ('LOCAL','SOURCE','MEDIA'))
DEFAULT = LOCAL/'immich-folder-watch-prototype'
DEST = LOCAL/'immich-folder-watch-imported'
REGISTRY = LOCAL/'immich-folder-watch-imports'
CLAIM = REGISTRY/'installed-profile-v1.json'
PHOTO = MEDIA/'guided-rust.jpg'


def donor_snapshot():
    path = SOURCE/'config.yaml'
    info = path.stat()
    return dict(ntfsId=info.st_ino, createdNs=info.st_birthtime_ns, modifiedNs=info.st_mtime_ns,
                attributes=info.st_file_attributes, size=info.st_size, sha256=TRIAL['digest'](path))


def verify_donor(observation):
    free, held = dict(Read=0, Write=0), dict(Read=32, Write=32)
    if observation['donorAccess'] != dict(before=free, monitoring=held, beforeQuit=held, released=free):
        raise RuntimeError(f"Unexpected WPF access during guided import: {observation['donorAccess']}")
    if observation['donorBefore'] != observation['donorAfter'] or not observation['donorBefore']['ntfsId']:
        raise RuntimeError('The retained WPF configuration or its NTFS metadata changed.')


def observe(mode, gui, clock, *, quit_on_refusal=False, capture_login=None, check_donor=False):
    env = dict(os.environ,IFW_LAUNCH_CASE=mode,IFW_LAUNCH_GUI=str(gui),IFW_GUIDED_CLOCK=clock,
               IFW_GUIDED_SOURCE=str(SOURCE),IFW_GUIDED_DEST=str(DEST),IFW_GUIDED_DEFAULT=str(DEFAULT),
               IFW_GUIDED_REGISTRY=str(REGISTRY),IFW_GUIDED_NEW=str(PHOTO),IFW_GUIDED_PHOTO=base64.b64encode(NEW).decode(),
               IFW_GUIDED_HEADING='Vorhandenes .NET-Profil übernehmen?',IFW_GUIDED_CONFIRM='Profil übernehmen',
               IFW_GUIDED_CONTINUE='Ohne Übernahme fortfahren', IFW_GUIDED_DEST_LABEL='Ziel für das Rust-Profil')
    if quit_on_refusal:
        env['IFW_GUIDED_QUIT_ON_REFUSAL'] = '1'
    if capture_login:
        env['IFW_LAUNCH_SELECTION'] = capture_login
        env['IFW_GUIDED_CAPTURE_LOGIN'] = '1'
        env['IFW_GUIDED_LOGIN_ARCHIVE'] = str(TRIAL['AREA'] / 'previous-login.lnk')
    controls = (HERE/'launch_controls.ps1').read_text(encoding='ascii')
    observer = (HERE/'guided_import.ps1').read_text(encoding='ascii')
    env['IFW_GUIDED_CHECK_DONOR'] = '1' if check_donor else '0'
    if check_donor:
        before = donor_snapshot()
    result = TRIAL['WINDOWS']['run_ps'](EDITOR + controls + observer,env=env,timeout=140)
    if check_donor:
        result.update(donorBefore=before, donorAfter=donor_snapshot())
        verify_donor(result)
    return result


def photo(path):
    return {'path':str(path),'ntfsId':path.stat().st_ino,'sha256':TRIAL['digest'](path),'bytes':path.stat().st_size}


def trial(seed, revision, stage):
    assert not any(p.exists() for p in (DEFAULT, DEST, REGISTRY, PHOTO))
    before = seed['before']
    clock = before['sync_account_status'][0]['last_successful_sync_utc']
    original = MEDIA/'from-dotnet.jpg'
    held = photo(original)
    assert held['ntfsId'] == seed['mediaIdentity'] and original.read_bytes() == TRIAL['ORIGINAL']
    stages = set(LOCAL.glob('ifw-import-*'))
    package = TRIAL['unpack_package']()
    gui = TRIAL['WORKER'].with_name(TRIAL['WINDOWS']['GUI'])
    result = dict(packageSha256=package['sha256'],guiSha256=TRIAL['digest'](gui),workerSha256=TRIAL['digest'](TRIAL['WORKER']),
                  source=str(SOURCE),destination=str(DEST),shippingClock=clock,original=held,installed=TRIAL['APP'].exists())
    with TRIAL['peer'](seed['port'],'guided-rust-asset') as server:
        if revision == OLD:
            assert stage == 'guided-retired'
            control = observe('before',gui,clock)
            assert (DEFAULT/'active/config.yaml').is_file() and not DEST.exists() and not REGISTRY.exists()
            assert TRIAL['invoke'](DEFAULT,'describe')['sources'] == []
            result.update(control=control)
        elif stage == 'guided-installed':
            assert TRIAL['digest'](TRIAL['APP']) == TRIAL['WPF_HASH']
            rejection = observe('reject',gui,clock)
            assert not DEST.exists() and not REGISTRY.exists() and (DEFAULT/'active/config.yaml').is_file()
            assert TRIAL['invoke'](DEFAULT,'describe')['sources'] == [] and not server.uploads
            result.update(rejection=rejection,wpfExeSha256=TRIAL['digest'](TRIAL['APP']))
        else:
            assert not TRIAL['APP'].exists()
            cancelled = observe('quit',gui,clock)
            assert not any(p.exists() for p in (DEFAULT,DEST,REGISTRY,PHOTO)) and not server.uploads
            assert set(LOCAL.glob('ifw-import-*')) == stages and TRIAL['fingerprints']() == seed['files']
            assert TRIAL['rows'](SOURCE,stopped=True) == before and photo(original) == held
            result['afterQuit'] = dict(defaultExists=DEFAULT.exists(), destinationExists=DEST.exists(),
                                       registryExists=REGISTRY.exists(),uploads=len(server.uploads),
                                       donorFiles=TRIAL['fingerprints'](),photo=photo(original))
            imported = observe('confirm',gui,clock)
            registration = json.loads(CLAIM.read_bytes())
            assert registration['destination'] == str(DEST) and registration['source'] == str(SOURCE)
            assert registration == json.loads((DEST/'legacy-import.json').read_bytes()) and not DEFAULT.exists()
            active = DEST/'active'
            assert TRIAL['digest'](active/'config.yaml') == seed['files']['config.yaml'][1]
            rows = TRIAL['rows'](active,stopped=True)
            old, new = rows['sync_entries']
            assert old == before['sync_entries'][0]
            assert new['relative_path'] == PHOTO.name and new['asset_id'] == 'guided-rust-asset'
            assert server.uploads == [NEW] and PHOTO.read_bytes() == NEW
            transferred = photo(PHOTO)
            next_clock = rows['sync_account_status'][0]['last_successful_sync_utc']
            assert next_clock > clock
            again = observe('reopen',gui,next_clock)
            assert again['pid'] != imported['pid'] and server.uploads == [NEW]
            assert TRIAL['rows'](active,stopped=True) == rows and photo(PHOTO) == transferred and not DEFAULT.exists()
            claim_hash = TRIAL['digest'](CLAIM)
            assert all(claim_hash in ui['watcher']['command'] for ui in (imported,again))
            result.update(cancelled=cancelled,imported=imported,reopened=again,claim=registration,claimSha256=claim_hash,
                          rows=rows,newPhoto=transferred,uploadedOriginalSha256=hashlib.sha256(server.uploads[0]).hexdigest(),
                          defaultCreated=DEFAULT.exists())
        result['uploads'] = len(server.uploads)
    assert set(LOCAL.glob('ifw-import-*')) == stages and TRIAL['rows'](SOURCE,stopped=True) == before
    assert photo(original) == held and TRIAL['fingerprints']() == seed['files']
    result['donorFiles'] = TRIAL['fingerprints']()
    return result
