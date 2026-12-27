"""Visit the installed predecessor, the restored WPF image and the committed Rust desktop."""
import argparse
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess


HERE = Path(__file__).resolve().parent
PROTO = HERE/'tools/rust-qa/prototype'
WPF = runpy.run_path(str(PROTO/'shipping-handover/windows/import_trial.py'))
DESKTOP = runpy.run_path(str(HERE/'prototype_msi_user.py'))
WORK = Path('C:/ifw-ui')
STATE = Path('C:/ifw-runtime/msi-state')


def stage(name):
    codes = {'install': 0, 'mismatch': 1, 'active': 1, 'rollback': 1603, 'commit': 0,
             'downgrade': 1603, 'return': 0, 'minor-active': 1603, 'minor-rollback': 1603, 'minor-update': 0}
    return DESKTOP['admin_stage'](name, WORK, STATE, expected_exit=codes[name])


def installed_visits(editor, stages, attempt):
    media = WORK/f'After installed upgrade {attempt}'
    profile = Path(os.environ['LOCALAPPDATA'])/'IFW-QA'/f'Installed Rust profile {attempt}'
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


def previous_sessions(*, installed_profile=False):
    stages = {'install': stage('install')}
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
    control = {}
    if installed_profile:
        fixture = runpy.run_path(str(HERE/'cutover_profile.py'))
        retained = WPF['AREA']/'retained-wpf'
        shutil.copytree(WPF['APP'].parent, retained)
        assert WPF['digest'](retained/WPF['APP'].name) == WPF['WPF_HASH']
        invoke = fixture['command']
        portable = HERE/'app/immich-folder-watch-worker.exe'
        selection, = invoke(portable, 'select-profile', '--offer-import')
        offer = selection['importOffer']
        assert Path(offer['source']) == WPF['SOURCE'] and Path(offer['destination']) == fixture['DEST']
        rejection = invoke(portable, '--profile', offer['destination'], 'import-legacy', offer['source'],
                           '--expect-offer', offer['token'], refused=True)
        assert 'MSI' in rejection and 'uninstall' in rejection and not fixture['DEST'].exists()
        assert WPF['fingerprints']() == before
        control['wpfInstalledImportRefusal'] = rejection
    stages['commit']=stage('commit')
    assert WPF['fingerprints']()==before
    assert_donor()
    return dict(stages=stages, seedWpf=seed['wpf'], activeWpf=active, restoredWpf=restored,
                shippingUploads=seed['uploads'], shippingRows=seed['before'], shippingFiles=before,
                shippingMediaId=seed['mediaIdentity'], shippingPort=seed['port'], **control)


def trial(editor, attempt):
    spec = json.loads((HERE/'manifest.json').read_bytes())
    rust = spec.get('rustCutover', False)
    if rust and (rust is not True or spec.get('installedProfile') is not True):
        raise ValueError('The Rust successor requires the installed-profile rehearsal.')
    identity = DESKTOP['powershell']('identity', editor, WORK)
    checkpoint = WORK/'verified-wpf-sessions.json'
    if attempt == '1':
        request = 'msi-install.request' if rust else 'install-vc-runtime.request'
        (WORK/request).touch(exist_ok=True)
        previous = previous_sessions(installed_profile=bool(spec.get('installedProfile')))
        with checkpoint.open('x', encoding='utf-8') as stream:
            json.dump(previous, stream)
    else:
        previous = json.loads(checkpoint.read_bytes())
        for name, receipt in previous['stages'].items():
            assert json.loads((STATE/(name+'.json')).read_bytes()) == receipt
    def verify_original():
        assert WPF['fingerprints']() == previous['shippingFiles']
        assert WPF['rows'](WPF['SOURCE'], stopped=True) == previous['shippingRows']
        assert (WPF['MEDIA']/'from-dotnet.jpg').stat().st_ino == previous['shippingMediaId']
    verify_original()
    common = dict(**identity, sourceRevision=spec['sourceRevision'], sha256=spec['packageExecutables'],
                  architecture=platform.machine(), standardUser=True, originalProfileRetained=True, **previous)
    if spec.get('installedProfile'):
        successor = runpy.run_path(str(HERE/'cutover_profile.py'))['trial'](editor, previous, DESKTOP, stage)
        return dict(**common, **successor)
    refused_destination = WORK/'private import destination'
    refused = subprocess.run([editor.with_name('immich-folder-watch-worker.exe'), '--profile', refused_destination,
                              'import-legacy', WPF['SOURCE']], capture_output=True, timeout=40)
    assert refused.returncode != 0 and not refused_destination.exists()
    refusal = json.loads(refused.stderr.splitlines()[-1])
    assert 'MSI' in refusal['error'] and 'uninstall' in refusal['error']
    successor = installed_visits(editor, previous['stages'], attempt)
    verify_original()
    return dict(**common, installedImportRefusal=refusal['error'], **successor)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    attempt = args.output.stem.removeprefix('result-')
    assert attempt in ('1','2','3','4')
    args.output.write_text(json.dumps(trial(args.editor, attempt),indent=2)+'\n',encoding='utf-8')
