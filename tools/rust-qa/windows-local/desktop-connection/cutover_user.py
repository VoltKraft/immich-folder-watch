"""Visit the installed predecessor, the restored WPF image and the committed Rust desktop."""
import argparse
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess


HERE = Path(__file__).resolve().parent
PROTO = HERE/'tools/rust-qa/prototype'
WPF = runpy.run_path(str(PROTO/'shipping-handover/windows/import_trial.py'))
DESKTOP = runpy.run_path(str(HERE/'prototype_msi_user.py'))
WORK = Path('C:/ifw-ui')
STATE = Path('C:/ifw-runtime/msi-state')


def stage(name):
    codes = {'install': 0, 'mismatch': 1, 'active': 1, 'rollback': 1603, 'commit': 0}
    return DESKTOP['admin_stage'](name, WORK, STATE, expected_exit=codes[name])


def installed_visits(editor, stages):
    media = WORK/'After installed upgrade'
    profile = Path(os.environ['LOCALAPPDATA'])/'IFW-QA'/'Installed Rust profile'
    worker = editor.with_name('immich-folder-watch-worker.exe')
    assert all(DESKTOP['sha'](editor.with_name(n))==stages['commit']['files'][n] for n in DESKTOP['EXES'])
    fixture = WPF['FIXTURE']
    visits = []
    with WPF['peer'](0,'msi-photo-1') as peer:
        DESKTOP['prepare_profile'](worker,profile,media,peer,fixture['KEY'])
        for fresh in (True,False):
            with subprocess.Popen([editor,'--profile',profile],cwd=editor.parent) as proc:
                try:
                    DESKTOP['powershell']('inspect',editor,profile,proc.pid)
                    if fresh:
                        first=DESKTOP['transfer'](profile,media,peer,0)
                    visits.append(DESKTOP['powershell']('quit',editor,profile,proc.pid,unchanged=None if fresh else 1))
                    assert proc.wait(timeout=15)==0
                finally:
                    if proc.poll() is None: proc.terminate()
            current=DESKTOP['snapshot'](profile,media)
            assert current==first and peer.uploads==DESKTOP['PHOTOS'][:1]
    return dict(firstRustTransfer=first,rustRestart=current,installedSessions=visits,privateRustProfile=str(profile))


def trial(editor):
    spec=json.loads((HERE/'manifest.json').read_bytes())
    identity=DESKTOP['powershell']('identity',editor,WORK)
    (WORK/'install-vc-runtime.request').touch(exist_ok=True)
    stages={'install':stage('install')}
    seed=WPF['seed'](installed_worker=HERE/'app/immich-folder-watch-worker.exe',powershell_zip=HERE/'powershell.zip')
    def assert_donor():
        assert WPF['rows'](WPF['SOURCE'],stopped=True)==seed['before']
        assert WPF['MEDIA'].joinpath('from-dotnet.jpg').stat().st_ino==seed['mediaIdentity']
    assert_donor()
    before = WPF['fingerprints']()
    stages['mismatch']=stage('mismatch')
    assert WPF['fingerprints']()==before
    with WPF['peer'](seed['port'],'unexpected') as server:
        def while_open(proc):
            assert proc.poll() is None
            stages['active']=stage('active')
            assert proc.poll() is None
        def unchanged():
            return WPF['rows'](WPF['SOURCE'],stopped=False)==seed['before']
        active=WPF['wpf_visit'](server,[],unchanged,fresh=True,after_start=while_open)
        before=WPF['fingerprints']()
        stages['rollback']=stage('rollback')
        assert WPF['fingerprints']()==before
        restored=WPF['wpf_visit'](server,[],unchanged,fresh=True)
        assert not server.uploads
    assert_donor()
    before=WPF['fingerprints']()
    stages['commit']=stage('commit')
    assert WPF['fingerprints']()==before
    assert_donor()
    refused_destination = WORK/'private import destination'
    refused = subprocess.run([editor.with_name('immich-folder-watch-worker.exe'), '--profile', refused_destination,
                              'import-legacy', WPF['SOURCE']], capture_output=True, timeout=40)
    assert refused.returncode != 0 and not refused_destination.exists()
    refusal = json.loads(refused.stderr.splitlines()[-1])
    assert 'MSI' in refusal['error'] and 'uninstall' in refusal['error']
    # The supported ordinary writer for this successor is a separate private
    # profile. The .NET profile remains available for an explicit handover.
    successor=installed_visits(editor,stages)
    assert WPF['fingerprints']()==before
    assert_donor()
    return dict(**identity,sourceRevision=spec['sourceRevision'],sha256=spec['packageExecutables'],
                architecture=platform.machine(),standardUser=True,stages=stages,
                seedWpf=seed['wpf'], activeWpf=active, restoredWpf=restored, shippingUploads=seed['uploads'],
                shippingRows=seed['before'], shippingFiles=before, shippingMediaId=seed['mediaIdentity'],
                originalProfileRetained=True, installedImportRefusal=refusal['error'], **successor)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.write_text(json.dumps(trial(args.editor),indent=2)+'\n',encoding='utf-8')
