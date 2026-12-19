"""Observe the ordinary Windows log button with a retired MSI and a relative file destination."""
from datetime import datetime, timezone
import os
from pathlib import Path
import runpy
import shutil
import winreg

HERE = Path(__file__).resolve().parent
TRIAL = runpy.run_path(str(HERE/'import_trial.py'))
EDITOR = runpy.run_path(str(HERE.parents[1]/'windows_editor.py'))['EDITOR_HOST']
GUI = TRIAL['WORKER'].with_name(TRIAL['WINDOWS']['GUI'])


def observe(profile, mode, english, line='', directory=None):
    labels = ('Connection','Open logs','Close log','Quit') if english else ('Verbindung','Protokolle öffnen','Protokoll schließen','Beenden')
    env = dict(os.environ,IFW_EDITOR_PROFILE=str(profile),IFW_EDITOR_EXE=str(GUI),IFW_LOG_CASE=mode,
               IFW_NAV_NAME=labels[0],IFW_OPEN_NAME=labels[1],IFW_CLOSE_LOG=labels[2],IFW_QUIT_NAME=labels[3],
               IFW_LOG_LINE=line,IFW_LOG_DIRECTORY=str(directory or ''))
    script = EDITOR + (HERE/'open_logs.ps1').read_text(encoding='ascii')
    return TRIAL['WINDOWS']['run_ps'](script,env=env,timeout=140)


def fingerprint(path):
    stat = path.stat()
    return dict(name=path.name, ntfsId=stat.st_ino, bytes=stat.st_size, sha256=TRIAL['digest'](path))


def shipping_log(folder, day):
    # On a later test date the immutable donor has its original earlier name.
    # Reuse its exact bytes under today's shipping name in this throwaway VM.
    installed, = folder.glob('immich-folder-watch-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].log')
    assert b'ImmichFolderWatch.Core.' in installed.read_bytes().splitlines()[0]
    today = folder / f'immich-folder-watch-{day}.log'
    if installed != today:
        assert not today.exists()
        shutil.copyfile(installed,today)
    return installed, today


def relative_directory(profile, base, draft, *, english, installed):
    invoke = TRIAL['invoke']
    yaml = profile/'active/config.yaml'
    expected = base/'logs'
    day = datetime.now(timezone.utc).strftime('%Y%m%d')
    external = expected / f'immich-folder-watch-rust-{day}.log'
    assert not external.exists()
    old = shipping_log(expected, day) if installed else ()
    original = [fingerprint(path) for path in old]
    invoke(profile,'save',payload=dict(draft,logging=dict(draft['logging'],target='file',logDirectory='logs')))
    assert invoke(profile,'describe')['logging']['logDirectory'] == 'logs'
    report = invoke(profile,'logs')
    assert report['viewer'] == {'target':'file','directory':str(expected)}, report['viewer']
    saved, = [line for line in report['activity'] if line.endswith('[Information] Worker: Settings saved.')]
    lines = external.read_text(encoding='utf-8').splitlines()
    assert lines[0] == 'Immich Folder Watch prototype activity v1' and saved in lines
    assert TRIAL['FIXTURE']['KEY'] not in '\n'.join(lines)
    first = fingerprint(external)
    saved_hash = TRIAL['digest'](yaml)
    viewer = observe(profile,'explorer',english,directory=expected)
    assert Path(viewer['directory']).samefile(expected) and viewer['watcherPreserved']
    after = fingerprint(external)
    assert first['ntfsId'] == after['ntfsId'] and saved in external.read_text(encoding='utf-8').splitlines()
    original_after = [fingerprint(path) for path in old]
    assert original == original_after
    assert all(f['ntfsId'] != after['ntfsId'] for f in original)
    viewer.update(externalLog=after,externalLogAfterSave=first,settingsSavedLine=saved)
    if old:
        viewer.update(originalWpfLog=original[0],sameDayWpfLog=original[1],
                      originalWpfLogAfter=original_after[0],sameDayWpfLogAfter=original_after[1],
                      sameDayIsCopy=old[0] != old[1])
    assert TRIAL['digest'](yaml) == saved_hash
    return viewer, saved_hash


def trial(seed):
    source, dest, media, invoke = (TRIAL[k] for k in ('SOURCE','DEST','MEDIA','invoke'))
    assert not dest.exists() and not TRIAL['APP'].exists()
    source_key = r'SYSTEM\CurrentControlSet\Services\EventLog\Immich Folder Watch\Immich Folder Watch'
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,source_key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY):
            raise AssertionError('The retired MSI event-source registration is present')
    except FileNotFoundError:
        pass
    package = TRIAL['unpack_package']()
    imported = invoke(dest,'import-legacy',source)
    assert not imported['alreadyImported']
    saved = invoke(dest,'describe')
    assert saved['logging']['target'] == 'eventLog' and saved['logging']['logDirectory'] == 'logs'
    imported_yaml = dest/'active/config.yaml'
    original_hash = TRIAL['digest'](imported_yaml)
    assert original_hash == seed['files']['config.yaml'][1]
    with TRIAL['peer'](seed['port'],'log-ui-witness') as server:
        original = b'previous worker session visible in the ordinary Windows editor'
        (media/'log-witness.jpg').write_bytes(original)
        before = invoke(dest,'scan')
        assert before['uploaded'] == before['unchanged'] == 1 and server.uploads == [original]
        history_report = invoke(dest,'logs')
        assert history_report['viewer']['target'] == 'activity'
        witness, = [line for line in history_report['activity'] if 'Scan finished. Uploaded 1,' in line]
        assert TRIAL['FIXTURE']['KEY'] not in witness
        history = observe(dest,'history',False,line=witness)
        assert history['previousSessionLine'] == witness and history['watcherPreserved']
        assert server.uploads == [original] and TRIAL['digest'](imported_yaml) == seed['files']['config.yaml'][1]
        # An imported file target retains the shipping config directory as its
        # path base, even though its YAML and writable database are private.
        original_draft = dict(invoke(dest,'describe'),apiKey=TRIAL['FIXTURE']['KEY'])
        imported_explorer, imported_file_hash = relative_directory(
            dest,source,original_draft,english=False,installed=True)
        assert TRIAL['fingerprints']() == seed['files']

        profile = TRIAL['AREA']/'relative file logs'
        folder = TRIAL['AREA']/'separate log QA media'
        folder.mkdir()
        draft = invoke(profile,'describe')
        configured = dict(draft,serverUrl=f"http://127.0.0.1:{seed['port']}/api",
                          allowInsecureHttp=True,apiKey=TRIAL['FIXTURE']['KEY'],
                          sources=[dict(path=str(folder),mode='uploadAll',extensions=['.jpg'])],
                          localization=dict(draft['localization'],language='en'))
        daily_dir = profile/'active/logs'
        viewer, portable_yaml = relative_directory(
            profile,profile/'active',configured,english=True,installed=False)
        assert server.uploads == [original]
    assert TRIAL['fingerprints']() == seed['files'] and TRIAL['rows'](source,stopped=True) == seed['before']
    return dict(packageSha256=package['sha256'],guiSha256=TRIAL['digest'](GUI),workerSha256=TRIAL['digest'](TRIAL['WORKER']),
                eventSourcePresent=False,savedImportedLogging=saved['logging'],importedYamlSha256=original_hash,
                importedFileYamlSha256=imported_file_hash,importedExplorer=imported_explorer,donorFiles=TRIAL['fingerprints'](),
                history=history,portableSavedDirectory='logs',resolvedDirectory=str(daily_dir),fileYamlSha256=portable_yaml,
                explorer=viewer,uploads=1)
