"""Start the Windows desktop without arguments after a real WPF profile import."""
import json
import os
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
TRIAL = runpy.run_path(str(HERE/'import_trial.py'))
EDITOR_INPUT = runpy.run_path(str(HERE.parents[1]/'windows_editor.py'))['EDITOR_INPUT']
OLD = '5586e839f7fa36440a0818892e21369e874f0737'


def observe(mode, gui, profile, clock, **paths):
    env = dict(os.environ, IFW_LAUNCH_CASE=mode, IFW_LAUNCH_GUI=str(gui),
               IFW_LAUNCH_PROFILE=str(profile), IFW_LAUNCH_CLOCK=clock,
               IFW_ERROR_EN='Could not open the saved profile',
               IFW_ERROR_DE='Das gespeicherte Profil konnte nicht geöffnet werden')
    env.update({key:str(path) for key,path in paths.items()})
    script = EDITOR_INPUT + (HERE/'launch_controls.ps1').read_text(encoding='ascii') + (HERE/'ordinary_launch.ps1').read_text(encoding='ascii')
    return TRIAL['WINDOWS']['run_ps'](script,env=env,timeout=100)


def worker(*args, success=True):
    child = subprocess.run([TRIAL['WORKER'],*args],capture_output=True,timeout=25)
    assert TRIAL['FIXTURE']['KEY'].encode() not in child.stdout + child.stderr
    assert (child.returncode == 0) == success, (args, child.stderr[-300:])
    return json.loads(child.stdout if success else child.stderr)


def substitute(standalone, destination, selection):
    standalone.rename(destination)
    active = destination/'active'
    def files():
        return {p.name:(p.stat().st_ino,TRIAL['digest'](p)) for p in active.iterdir() if p.is_file()}
    try:
        before = files()
        assert 'config.yaml' in before
        assert worker('--profile',destination,'--expect-profile',selection,'describe',success=False)['error']
        assert worker('select-profile',success=False)['error'] and files() == before
    finally:
        destination.rename(standalone)


def trial(seed, revision, finished):
    source, dest, local = (TRIAL[k] for k in ('SOURCE','DEST','LOCAL'))
    default = local/'immich-folder-watch-prototype'
    claim = local/'immich-folder-watch-imports/installed-profile-v1.json'
    assert not default.exists() and not dest.exists() and not claim.exists()
    package = TRIAL['unpack_package']()
    gui = TRIAL['WORKER'].with_name(TRIAL['WINDOWS']['GUI'])
    if revision != OLD:
        assert worker('select-profile') == {'path':str(default),'selection':'default'}
        assert not default.exists() and not claim.exists()
    imported = TRIAL['invoke'](dest,'import-legacy',source)
    assert not imported['alreadyImported'] and json.loads(claim.read_bytes()) == imported['importedProfile']
    saved_claim = TRIAL['digest'](claim)
    clock = seed['before']['sync_account_status'][0]['last_successful_sync_utc']
    assert TRIAL['rows'](dest/'active',stopped=True) == seed['before']
    result = dict(packageSha256=package['sha256'],guiSha256=TRIAL['digest'](gui),
                  workerSha256=TRIAL['digest'](TRIAL['WORKER']),destination=str(dest),
                  claimSha256=saved_claim,clock=clock,originalWpfRows=seed['before'])
    with TRIAL['peer'](seed['port'],'unexpected-repeat') as server:
        if revision == OLD:
            control = observe('control',gui,default,clock)
            assert default.is_dir() and TRIAL['invoke'](default,'describe')['sources'] == []
            result.update(control=control,unusedEmptyDefault=True)
        else:
            selected = worker('select-profile')
            assert selected == {'path':str(dest),'selection':saved_claim}
            assert worker('--profile',dest,'select-profile') == selected
            assert worker('--profile',default,'--expect-profile','default','describe',success=False)['error']
            assert not default.exists()
            finished('selected')
            primary = observe('healthy',gui,dest,clock,IFW_LAUNCH_SELECTION=saved_claim)
            assert saved_claim in primary['workerCommand']
            assert not default.exists() and TRIAL['rows'](dest/'active',stopped=True) == seed['before']
            finished('healthy')
            parked = dest.with_name('offline imported profile')
            assert not parked.exists()
            standalone = TRIAL['AREA']/'separate explicit profile'
            assert not standalone.exists()
            dest.rename(parked)
            try:
                missing = observe('missing',gui,dest,clock,IFW_LAUNCH_STANDALONE=standalone,
                                  IFW_LAUNCH_LOGIN=primary['startupShortcut']['arguments'])
                assert not default.exists() and not dest.exists()
                assert (standalone/'active/config.yaml').is_file()
                substitute(standalone,dest,saved_claim)
                finished('missing')
            finally:
                parked.rename(dest)
            receipt = dest/'legacy-import.json'
            original = TRIAL['AREA']/'original saved import receipt'
            assert not original.exists()
            receipt.rename(original)
            try:
                receipt.write_bytes(b'{}')
                damaged = observe('damaged',gui,dest,clock,IFW_LAUNCH_ORIGINAL=original,IFW_LAUNCH_RECEIPT=receipt)
                assert not default.exists() and not original.exists()
                assert json.loads(receipt.read_bytes()) == imported['importedProfile']
                finished('damaged')
            finally:
                if original.exists():
                    original.replace(receipt)
            assert TRIAL['rows'](dest/'active',stopped=True) == seed['before']
            result.update(primary=primary,missing=missing,damaged=damaged,selection=selected,
                          substitutedProfilePreserved=True,emptyDefaultCreated=False)
        assert not server.uploads
    assert TRIAL['fingerprints']() == seed['files'] and TRIAL['digest'](claim) == saved_claim
    result.update(donorFiles=TRIAL['fingerprints'](),repeatedUploads=0)
    return result
