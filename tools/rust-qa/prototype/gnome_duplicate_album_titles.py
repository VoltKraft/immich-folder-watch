"""Observe unaffected folders and the recovery of an album title in the ordinary GNOME editor."""
import json
from pathlib import Path
import subprocess

import duplicate_album_titles as d
from gnome_logs import invoke


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(d.running_peer())
    invoke(exe,profile,'save',d.settings(invoke(exe,profile,'describe'),media,peer))
    return peer


def verify(app,exe,profile,media,peer,output,mode,click,control,wait,worker_pid,snapshot):
    worker = exe.with_name('immich-folder-watch-worker')
    def label(unchanged,failed):
        return f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  {failed} failed'
    def rounds():
        start = peer.album_reads
        wait(lambda:peer.album_reads-start>=6,'new album inventories from the ordinary watcher',45)
        return peer.album_reads-start
    first = wait(worker_pid,'initial watcher PID')
    assert Path('/proc',str(first),'exe').samefile(worker)
    control(label(1,0),('label',))
    baseline,_ = d.state(profile)
    d.verify_files(media,peer,baseline,d.BEFORE)
    prior = (media/'Holiday/first.jpg').stat().st_ino
    mark = len(peer.originals)
    d.introduce_conflict(peer)
    isolated = mode=='isolate'
    expected = {**d.BEFORE,**(d.UNRELATED if isolated else {})}
    if isolated:
        wait(lambda: set(d.state(profile)[0])==set(expected),'new originals in the unique album and without an album',45)
    rounds()
    conflict_label = label(2 if isolated else 0,1)
    control(conflict_label,('label',))
    snapshot('albumTitleConflict')
    saved,clock = d.state(profile)
    d.verify_files(media,peer,saved,expected)
    assert saved['Holiday/first.jpg']==baseline['Holiday/first.jpg'] and (media/'Holiday/first.jpg').stat().st_ino==prior
    assert sorted(peer.originals[mark:]) == (sorted(d.UNRELATED.values()) if isolated else []) and not peer.mutations
    click('Stop watching')
    control('Watching stopped',('label',))
    assert worker_pid() is None
    mark = len(peer.originals)
    click('Start watching')
    second = wait(worker_pid,'new watcher PID after normal Start')
    assert second!=first and Path('/proc',str(second),'exe').samefile(worker)
    fresh = rounds()
    control(conflict_label,('label',))
    snapshot('albumTitleConflictRestart')
    assert worker_pid()==second and d.state(profile)==(saved,clock) and not peer.originals[mark:]
    d.resolve_conflict(peer)
    wait(lambda:set(d.state(profile)[0])==set(d.ALL),'separately named albums and all four mappings',45)
    control(label(4,0),('label',))
    snapshot('albumTitleResolved')
    resolved, final_clock = d.state(profile)
    d.verify_files(media,peer,resolved,d.ALL)
    assert sorted(peer.originals[mark:])==sorted(set(d.ALL.values())-set(expected.values()))
    assert all(resolved[k]==v for k,v in saved.items()) and not peer.mutations
    assert (media/'Holiday/first.jpg').stat().st_ino==prior
    click('Quit')
    assert app.wait(timeout=12)==0 and not any(r['trashed'] for r in peer.assets.values())
    result=dict(desktop=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),protocol='Wayland',
                sha256={p.name:d.duplicate_names.digest(p.read_bytes()) for p in (exe,worker)},watcherPids=[first,second],
                freshAlbumListsAfterRestart=fresh,conflictLabel=conflict_label,resolvedLabel=label(4,0),before=baseline,
                during=saved,accountClockAcrossRestart=clock,resolved=resolved,finalClock=final_clock,
                originalRequests=peer.originals,mutations=peer.mutations,initialFileId=prior,normalQuit=True)
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
