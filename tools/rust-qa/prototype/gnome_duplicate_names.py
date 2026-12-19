"""Observe an ordinary GNOME watcher's selected photo before and after a restart."""
import json
from pathlib import Path
import subprocess

import duplicate_names as d
from gnome_logs import invoke


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(d.running_peer())
    invoke(exe, profile, 'save', d.settings(invoke(exe, profile, 'describe'), media, peer))
    return peer


def verify(app, exe, profile, media, peer, output, expectation, click, control, wait, worker_pid, snapshot):
    worker = exe.with_name('immich-folder-watch-worker')
    refusal = expectation == 'refuse'
    expected = {d.CONTROL_NAME:d.CONTROL} if refusal else {d.NAME:d.A,d.CONTROL_NAME:d.CONTROL}
    label = f'0 uploaded  ·  0 downloaded  ·  {len(expected)} unchanged  ·  0 pending  ·  {2 if refusal else 0} failed'
    original_pid = wait(worker_pid, 'the first ordinary watcher')
    assert Path('/proc',str(original_pid),'exe').samefile(worker)
    wait(lambda: peer.pages.count(3) >= 3, 'three complete inventories of the selected album')
    control(label, ('label',))
    before, clock = d.state(profile)
    assert clock and {p:row[1] for p,row in before.items()} == expected
    assert sorted(peer.requests) == sorted(expected.values()) and not peer.mutations
    assert (media/d.NAME).exists() != refusal
    ids = {n:(media/n).stat().st_ino for n in expected}
    for name,key in expected.items():
        assert (media/name).read_bytes() == peer.assets[key]['bytes']
    snapshot('duplicateNamesFirstWatcher')
    click('Stop watching')
    control('Watching stopped', ('label',))
    assert worker_pid() is None
    peer.assets = dict(reversed(peer.assets.items()))
    mark = len(peer.requests)
    click('Start watching')
    new_pid = wait(worker_pid, 'a new watcher after clicking Start')
    assert new_pid != original_pid and Path('/proc',str(new_pid),'exe').samefile(worker)
    start = len(peer.pages)
    wait(lambda: peer.pages[start:].count(3) >= 3, 'three complete new inventories after the restarted PID')
    rounds = peer.pages[start:].count(3)
    control(label, ('label',))
    snapshot('duplicateNamesRestarted')
    assert worker_pid() == new_pid
    click('Quit')
    assert app.wait(timeout=12) == 0
    assert d.state(profile) == (before,clock) and (media/d.NAME).exists() != refusal
    assert not peer.requests[mark:] and not peer.mutations and all(not row['trashed'] for row in peer.assets.values())
    for n,key in expected.items():
        assert (media/n).stat().st_ino == ids[n] and (media/n).read_bytes() == peer.assets[key]['bytes']
    result = dict(desktop=subprocess.check_output(['gnome-shell','--version'],text=True).strip(), protocol='Wayland',
                  sha256={p.name:d.digest(p.read_bytes()) for p in (exe,worker)}, watcherPids=[original_pid,new_pid],
                  freshInventoriesAfterRestart=rounds, afterRestartLabel=label, originalRequests=peer.requests[:mark],
                  restartOriginalRequests=peer.requests[mark:], mutations=peer.mutations, mapped=before,
                  accountClockAfterBothReads=clock, localFileIds=ids, activeOriginals={k:d.digest(r['bytes']) for k,r in peer.assets.items()}, normalQuit=True)
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
