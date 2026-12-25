"""Reopen an interrupted first profile in the Windows desktop on a separately bounded NTFS disk."""
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile


def open_editor(editor, profile=None):
    here = Path(__file__).resolve().parent
    script = (runpy.run_path(str(here.parents[1]/'windows_editor.py'))['EDITOR_INPUT']
              + (here/'launch_controls.ps1').read_text('ascii')
              + (here/'first_profile.ps1').read_text('ascii'))
    run_ps = runpy.run_path(str(here.parents[1]/'windows_guest.py'))['run_ps']
    return run_ps(script, env=dict(os.environ, IFW_FIRST_EDITOR=str(editor),
                                   IFW_FIRST_PROFILE=str(profile) if profile else ''))


def ordinary_default(editor, default):
    """Open and reopen the packaged app under the new account's real LocalAppData."""
    assert default == Path(os.environ['LOCALAPPDATA'])/'immich-folder-watch-prototype'
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import first_profile_start as first
    entries = ('prototype-v1', 'active/config.yaml', 'active/sync-state.db')
    retained = None
    if default.exists():
        # Only a failed first-default phase in the disposable guided guest can get here.
        state = editor.parent.parent/'guided-receipts'
        assert state == Path(r'C:\ifw-ui\guided-receipts') and (state/'package.json').is_file()
        assert not any((state/name).exists() for name in ('first-default.json', 'seed.json'))
        assert not default.is_symlink() and not default.is_junction()
        assert all((default/name).is_file() for name in entries)
        assert first.state(default/'active/sync-state.db') == ([], [])
        before = first.tree(default)
        held = state/'interrupted-default'
        assert not os.path.lexists(held)
        default.rename(held)
        assert first.tree(held) == before
        retained = {k:before[k] for k in entries}
    assert not os.path.lexists(default)
    opened = open_editor(editor)
    created = first.tree(default)
    assert all(created[k]['identity'][1] and created[k]['size'] for k in entries)
    reopened = open_editor(editor)
    after = first.tree(default)
    assert all(after[k] == created[k] for k in entries)
    assert first.state(default/'active/sync-state.db') == ([], [])
    if retained:
        assert all(created[k]['identity'] != retained[k]['identity'] for k in entries)
    return dict(path=str(default), editors=[opened,reopened], files={k:created[k] for k in entries},
                retained=retained)


def compare(trial, editor, worker, work, control, saved):
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parents[1]))
    import first_profile_start as first

    previous = work/'first-start-control'/worker.name
    assert first.digest(previous) == control['workerSha256']
    space = runpy.run_path(str(trial['DISC']/'hot_space.py'))
    volume = control['spaceVolume']

    def interrupted():
        with tempfile.TemporaryDirectory(dir=work, prefix='first-start-') as name:
            return first.trial(worker, previous, Path(name))

    def shortage(image, old):
        disk, serial, capacity = space['drive'](volume)
        assert serial and capacity < 33*1024**2
        with tempfile.TemporaryDirectory(dir=disk/'IFW-HOT-TESTS', prefix='first-') as name:
            area = Path(name)
            profile, filler = area/'profile', area/'allocated-space.bin'
            profile.mkdir()
            reservation = space['fill'](volume, disk, filler, reserve=24*1024)
            try:
                error = first.call(image, profile, area, 'describe', ok=False)
                interrupted_tree = first.tree(profile)
                assert 'prototype-v1' not in interrupted_tree and 'active' in interrupted_tree, (error, interrupted_tree)
                assert 'active/sync-state.db' in interrupted_tree, (error, interrupted_tree)
                after = shutil.disk_usage(disk).free
            finally:
                assert space['drive'](volume) == (disk, serial, capacity)
                filler.unlink()
            released = shutil.disk_usage(disk).free
            assert released > reservation['available'] + 2*1024**2
            result = dict(workerSha256=first.digest(image), volumeSerial=serial, volumeBytes=capacity,
                          space=reservation, freeAfterError=after, freeAfterRelease=released, error=error,
                          interrupted=interrupted_tree)
            if old:
                result.update(previousRefusal=first.refused_unchanged(image, profile, area),
                              candidateRefusal=first.refused_unchanged(worker, profile, area))
            else:
                assert any(n.startswith('ifw-first-start-sealed-') for n in interrupted_tree), interrupted_tree
                result['passive'] = first.passive(worker, profile, area)
                result['editors'] = [open_editor(editor, profile)]
                complete = first.tree(profile)
                assert complete['active']['identity'] == interrupted_tree['active']['identity']
                assert complete['active/sync-state.db']['identity'] == interrupted_tree['active/sync-state.db']['identity']
                result['editors'].append(open_editor(editor, profile))
                again = first.tree(profile)
                assert all(again[k] == complete[k] for k in ('prototype-v1','active/config.yaml','active/sync-state.db'))
                result['completed'] = {k:complete[k] for k in ('prototype-v1','active/config.yaml','active/sync-state.db')}
                result['transfer'] = first.usable(worker, profile, area/'transfer')
            return result

    return dict(control=control, process=saved('first-profile-process', interrupted),
                former=saved('first-profile-old-space', lambda: shortage(previous, True)),
                current=saved('first-profile-new-space', lambda: shortage(worker, False)))


def verify(inputs, proof):
    old, new, process = proof['former'], proof['current'], proof['process']
    default = proof['ordinaryDefault']
    assert default['path'].lower().endswith(r'\appdata\local\immich-folder-watch-prototype')
    assert len({session['editorPid'] for session in default['editors']}) == 2
    assert all(session['window'] and session['exit'] == 0 and not session['explicitProfile'] for session in default['editors'])
    first_acl, second_acl = [session['access'] for session in default['editors']]
    assert first_acl == second_acl and len(first_acl) == 2 and all(acl['sddl'] for acl in first_acl.values())
    assert all(f['size'] and f['identity'][1] for f in default['files'].values())
    assert proof['control'] == inputs['firstStartControl']
    assert old['workerSha256'] == process['previousSha256'] == proof['control']['workerSha256']
    assert new['workerSha256'] == process['workerSha256'] == inputs['files']['app/immich-folder-watch-worker.exe']
    assert old['volumeSerial'] == new['volumeSerial'] and old['volumeBytes'] == new['volumeBytes']
    assert old['previousRefusal'] and old['candidateRefusal']
    for case in (old,new):
        assert 24*1024 <= case['space']['available'] < 28*1024 and case['freeAfterRelease'] > 2*1024**2
        assert case['error'] and 'prototype-v1' not in case['interrupted']
        assert case['interrupted']['active/sync-state.db']['identity'][1]
    assert new['completed']['active/sync-state.db']['identity'] == new['interrupted']['active/sync-state.db']['identity']
    assert 0 < new['completed']['active/sync-state.db']['size']
    assert len({e['editorPid'] for e in new['editors']}) == 2
    assert all(e['window'] and e['exit'] == 0 and e['folders'] in ('No folders configured','Keine Ordner eingerichtet')
               for e in new['editors'])
    for flow in (new['transfer'], process['candidateInterrupted']['reopened']):
        assert (flow['resumedUploads'], flow['repeatUploads'], flow['unchangedAfterRestart']) == (1,0,1)
        assert flow['assetId'] == 'synthetic-photo-id' and flow['accountClock']
