"""Repeat the explicit migration on an already migrated disposable standard desktop.

Call verify(editor, expected_binary_hashes, completed_candidate_result) after
service_migration_desktop.candidate, with that result and its sealed input hashes.
"""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DESKTOP = runpy.run_path(str(HERE / 'service_migration_desktop.py'))
FIXTURE = DESKTOP['FIXTURE']


def verify(editor, expected, candidate):
    editor = Path(editor)
    worker = editor.with_name('immich-folder-watch-worker.exe')
    if os.name != 'nt' or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA':
        raise ValueError('This trial requires the disposable Windows desktop.')
    identity = FIXTURE['ps']('identity')
    assert not identity['admin'] and identity['name'].lower().endswith('\\ifw-ui')
    assert identity['sid'] == candidate['identity']['sid'] and identity['explorer'] > 0
    for binary in (editor, worker):
        assert FIXTURE['digest'](binary) == expected[binary.name]

    local = Path(os.environ['LOCALAPPDATA'])
    destination = local / 'immich-folder-watch-imported'
    assert destination == Path(candidate['destination']) and candidate['serviceMigration'] is True
    selection = candidate['selection']
    registration = local / 'immich-folder-watch-imports/installed-profile-v1.json'
    journal = local / 'immich-folder-watch-service-migration/login-complete.json'
    state = FIXTURE['file_state']
    protected = {journal: state(journal), registration: state(registration)}
    assert protected[journal] == candidate['loginCompletion']
    assert json.loads(journal.read_bytes()) == selection
    assert selection['selection'] == protected[registration]['sha256']
    assert json.loads(registration.read_bytes())['serviceMigration'] is True
    assert json.loads(subprocess.check_output([worker, 'select-profile'], timeout=30)) == selection

    own = Path(candidate['shortcut']['path'])
    foreign = Path(candidate['foreignShortcut']['path'])
    assert own.parent == foreign.parent == Path(FIXTURE['ps']('profile')['startup']).parent
    assert own.name.startswith('Immich Folder Watch Prototype ') and own.suffix == '.lnk'
    assert foreign.name == 'Immich Folder Watch.lnk'
    shell = DESKTOP['shell']
    invoke = DESKTOP['invoke']

    def shortcuts():
        return {Path(entry['path']): entry for entry in shell('shortcuts', editor, destination)['links']}

    original = state(own)
    protected[foreign] = state(foreign)
    entries = shortcuts()
    assert entries[own] == candidate['shortcut'] and entries[foreign] == candidate['foreignShortcut']
    assert entries[foreign]['description'] == 'Independent synthetic shortcut'
    assert Path(entries[own]['target']) == editor and Path(entries[own]['directory']) == editor.parent
    assert entries[own]['arguments'] == f'--autostart --profile "{destination}" --expect-profile {selection["selection"]}'
    assert original['sha256'] == entries[own]['sha256'] and protected[foreign]['sha256'] == entries[foreign]['sha256']

    # Keep the original file and its identity outside Startup until all cases
    # finish. On an unexpected replacement, leave both files for inspection.
    work = Path(tempfile.mkdtemp(prefix='ifw-repeat-', dir=local))
    retained = work / 'original.lnk'
    own.rename(retained)
    try:
        assert state(retained) == original and not own.exists()
        ordinary = shell('launch', editor, destination)
        assert ordinary['sid'] == identity['sid'] and ordinary['exitCode'] == 0 and not own.exists()
        with own.open('xb') as stream:
            stream.write(foreign.read_bytes())
        replacement = state(own)
        assert replacement['sha256'] == protected[foreign]['sha256']
        rejected = invoke(editor)
        assert rejected['exit'] != 0 and state(own) == replacement
        own.rename(work / 'collision.lnk')

        repaired = invoke(editor)
        current = shortcuts()[own]
        renewed = state(own)
        assert repaired['exit'] == 0 and renewed['fileId'] != original['fileId']
        for field in ('arguments', 'target', 'directory', 'description'):
            assert current[field] == entries[own][field]
        repeat = invoke(editor)
        assert repeat['exit'] == 0 and state(own) == renewed
        assert json.loads(subprocess.check_output([worker, 'select-profile'], timeout=30)) == selection
        assert all(state(path) == before for path, before in protected.items())
        own.rename(work / 'repaired.lnk')
    finally:
        if not own.exists():
            retained.rename(own)
    assert state(own) == original
    for name in ('collision.lnk', 'repaired.lnk'):
        (work / name).unlink()
    work.rmdir()
    return dict(selection=selection, journal=protected[journal], registration=protected[registration],
                original=original, ordinaryWithoutShortcut=ordinary, collision=replacement, rejected=rejected,
                repaired=repaired, repairedShortcut=current, repairedFile=renewed, repeat=repeat,
                foreignShortcut=protected[foreign], restoredOriginal=state(own))
