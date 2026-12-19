"""Open a Windows log setting in the ordinary GNOME editor and inspect its private native journal."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from first_profile_start import state
from gnome_logs import invoke, prepare as prepare_logs
from worker_flow import PHOTO


def prepare(exe, profile, media, url):
    prepare_logs(exe, profile, media, url, seed_photo=False)
    config = profile / 'active/config.yaml'
    saved = config.read_bytes()
    assert saved.splitlines().count(b"  target: 'journald'") == 1
    raw = saved.replace(b"  target: 'journald'", b"  target: 'eventLog'")
    config.write_bytes(raw)
    (media / 'from-windows-profile.jpg').write_bytes(PHOTO)
    return raw


def journal_rows(directory, identifier):
    result = subprocess.run(['journalctl', '--directory', directory, '--no-pager', '--output=json',
                             'SYSLOG_IDENTIFIER='+identifier], capture_output=True, check=True,
                            text=True, timeout=5)
    return [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]


def verify(app, exe, profile, media, peer, output, ui, raw, previous):
    from gi.repository import Atspi
    directory = Path('/run/log/journal') / Path('/etc/machine-id').read_text().strip()
    assert str(directory) == os.environ.get('IFW_QA_JOURNAL_DIR') and directory.is_dir()
    subprocess.run(['systemd-cat', '-t', 'ifw-journal-control', 'echo', 'private journal ready'],
                   check=True, timeout=5)
    ui.wait(lambda: any(r['MESSAGE'] == 'private journal ready' for r in journal_rows(directory, 'ifw-journal-control')),
            'the independent private journal control')
    config = profile / 'active/config.yaml'
    database = profile / 'active/sync-state.db'
    filename = 'from-windows-profile.jpg'
    ui.control('1 uploaded', ('label',), prefix=True)
    rows, clock = state(database)
    row, = rows
    assert row[1] == filename and peer.uploads == [PHOTO]
    sent = f'Upload succeeded for {media / filename} (Album: , AssetId: {row[2]}).'
    initial = invoke(exe, profile, 'describe')
    saved_line, = [line for line in initial['activity'] if sent in line]
    assert saved_line.endswith('System log unavailable. Saved in this profile.') == previous
    def native():
        return [r for r in journal_rows(directory, 'immich-folder-watch-prototype') if sent in r['MESSAGE']]
    if previous:
        assert not native()
    else:
        record, = ui.wait(native, 'the transfer in the private systemd journal')
        assert record['PRIORITY'] == '6' and record['_PID'] == str(ui.worker_pid())
        assert record['_MACHINE_ID'] == directory.name
    expected = 'eventLog' if previous else 'journald'
    assert initial['logging']['target'] == expected and config.read_bytes() == raw
    ui.click('Settings')
    def open_popup():
        assert Atspi.Action.do_action(ui.control('Log target', ('combo box',)), 0)
    open_popup()
    choice = ui.control('Journal', ('radio button', 'toggle button', 'button', 'check box'))
    selected = any(choice.get_state_set().contains(flag) for flag in
                   (Atspi.StateType.CHECKED, Atspi.StateType.SELECTED, Atspi.StateType.PRESSED))
    assert selected == (not previous), 'The native journal option has an unexpected selection'
    open_popup()
    assert config.read_bytes() == raw
    ui.select('Log level', 'Debug')
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    applied = invoke(exe, profile, 'describe')
    assert applied['logging']['target'] == expected and applied['logging']['level'] == 'Debug'
    assert applied['logging']['logDirectory'] == initial['logging']['logDirectory']
    assert config.read_bytes() != raw and f"  target: '{expected}'".encode() in config.read_bytes().splitlines()
    backup = profile / 'backups' / ('settings-'+initial['revision']+'.yaml')
    assert backup.read_bytes() == raw
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    second = ui.relaunch('desktop-reopened.log')
    ui.control('0 uploaded', ('label',), prefix=True)
    ui.click('Connection')
    ui.click('Open logs')
    ui.control('Close log', ('button',))
    ui.control(saved_line, ('label',))
    ui.click('Close log')
    ui.click('Quit')
    assert second.wait(timeout=12) == 0 and state(database) == (rows, clock) and peer.uploads == [PHOTO]
    assert len(native()) == (0 if previous else 1)
    report = dict(gnome=subprocess.check_output(['gnome-shell','--version'], text=True).strip(),
                  editor=hashlib.sha256(exe.read_bytes()).hexdigest(),
                  worker=hashlib.sha256(exe.with_name('immich-folder-watch-worker').read_bytes()).hexdigest(),
                  beforeSave=hashlib.sha256(raw).hexdigest(), afterSave=hashlib.sha256(config.read_bytes()).hexdigest(),
                  storedBefore='eventLog', displayed=initial['logging']['target'], journalSelected=selected,
                  saved=applied['logging'], backupSha256=hashlib.sha256(backup.read_bytes()).hexdigest(),
                  nativeTransferCount=len(native()), reopenedActivity=saved_line,
                  assetId=row[2], accountClock=clock, uploaded=len(peer.uploads), normalExits=[0, 0])
    if not previous:
        report['journalTransfer'] = {key: record[key] for key in
                                     ('MESSAGE', 'PRIORITY', '_PID', '_MACHINE_ID', 'SYSLOG_IDENTIFIER')}
    (output/'result.json').write_text(json.dumps(report, indent=2)+'\n')
