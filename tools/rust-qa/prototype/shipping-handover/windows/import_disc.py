"""Build phase-specific test DVDs for switching a real installed WPF profile to Rust."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
REPO = PROTO.parents[2]
MEDIA = runpy.run_path(str(PROTO / 'windows_media.py'))
sha = MEDIA['digest']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['seed', 'installed', 'remove', 'switch', 'reinstall', 'rollback',
                                          'cut-import', 'cut-transfer', 'recover-transfer', 'cut-accepted', 'recover-accepted',
                                          'open-logs', 'ordinary-launch', 'guided-installed', 'guided-retired', 'guided-old-stage',
                                          'repeat-control', 'repeat-import'])
    parser.add_argument('output', type=Path)
    parser.add_argument('--revision')
    parser.add_argument('--worker', type=Path)
    parser.add_argument('--worker-sha256')
    parser.add_argument('--gui', type=Path)
    parser.add_argument('--gui-sha256')
    parser.add_argument('--package', type=Path, help='Portable Windows ZIP built from the same revision')
    parser.add_argument('--legacy-worker',type=Path,help='Original 52b44ec Windows x64 compiler archive for the old receipt trial')
    parser.add_argument('--powershell', type=Path)
    parser.add_argument('--msi', type=Path)
    parser.add_argument('--previous-ack', type=Path, help='Host serial receipt from the preceding abrupt stop')
    parser.add_argument('--returned-wpf', type=Path, help='Verified rollback guest receipt after WPF wrote its third original')
    args = parser.parse_args()
    args.output.mkdir()
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        dvd = Path(tmp)
        if args.stage in ('remove','reinstall'):
            if not args.msi or sha(args.msi) != '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187':
                parser.error('Supply the original 3.0.4 Windows x64 MSI')
            shutil.copyfile(args.msi, dvd / 'shipping.msi')
            shutil.copyfile(HERE / 'import_msi.ps1', dvd / 'run.ps1')
        else:
            if not args.revision or not args.worker or not args.worker_sha256:
                parser.error('Supply the worker compiler ZIP, its original digest and revision')
            MEDIA['extract'](args.worker, args.worker_sha256, args.revision, dvd, False)
            if args.gui:
                MEDIA['extract'](args.gui, args.gui_sha256, args.revision, dvd, True)
            if args.stage in ('switch', 'cut-import', 'cut-accepted', 'open-logs', 'ordinary-launch',
                              'guided-installed', 'guided-retired', 'guided-old-stage', 'repeat-control', 'repeat-import'):
                if not args.package or not args.gui:
                    parser.error('Supply the portable ZIP and both compiler archives for the switch')
                shutil.copyfile(args.package, dvd / 'prototype.zip')
            sources = [HERE / 'import_trial.py', PROTO / 'worker_flow.py', PROTO / 'windows_guest.py']
            parents = {'cut-transfer':'cut-import', 'recover-transfer':'cut-transfer',
                       'recover-accepted':'cut-accepted'}
            power = args.stage in ('cut-import','cut-accepted','open-logs','ordinary-launch','guided-installed','guided-retired','guided-old-stage') or args.stage in parents
            if power:
                if not args.gui:
                    parser.error('Supply the corresponding GUI compiler archive')
                if args.stage in parents:
                    if not args.previous_ack:
                        parser.error('Supply the serial receipt captured before the preceding cut')
                    receipt = json.loads(args.previous_ack.read_bytes())
                    prior = parents[args.stage]
                    if receipt['stage'] != prior or receipt['revision'] != args.revision:
                        parser.error('Previous acknowledgement belongs to a different phase or build')
                    shutil.copyfile(args.previous_ack, dvd / 'previous.json')
                sources.append(HERE / 'powercut_guest.py')
                if args.stage == 'guided-old-stage':
                    if not args.legacy_worker:
                        parser.error('Supply the original 52b44ec worker compiler archive')
                    old = dvd/'old'
                    old.mkdir()
                    MEDIA['extract'](args.legacy_worker,'798ae5d3c81ff58d17bbd3fbd91773ad408a806a4eb71192d78259ca01e60969',
                                     '52b44ece6c681ad8733db8a5e1505003555b173c',old,False)
                    sources.append(HERE/'legacy_pending.py')
                if args.stage in ('cut-accepted', 'recover-accepted'):
                    sources.append(HERE / 'accepted_guest.py')
                if args.stage == 'recover-accepted':
                    sources += [HERE / 'album_receipt.py', PROTO / 'upload_new_stop.py']
                if args.stage == 'open-logs':
                    sources += [HERE / 'open_logs.py', HERE / 'open_logs.ps1', PROTO / 'windows_editor.py']
                if args.stage == 'ordinary-launch':
                    sources += [HERE / 'ordinary_launch.py', HERE / 'ordinary_launch.ps1', PROTO / 'windows_editor.py']
                if args.stage in ('guided-installed','guided-retired'):
                    sources += [HERE / 'guided_import.py', HERE / 'guided_import.ps1', PROTO / 'windows_editor.py']
                if args.stage in ('ordinary-launch','guided-installed','guided-retired'):
                    sources.append(HERE / 'launch_controls.ps1')
            if args.stage == 'seed':
                if not args.powershell or sha(args.powershell) != '7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f':
                    parser.error('Supply the original Windows x64 PowerShell 7.7.0 ZIP')
                shutil.copyfile(args.powershell, dvd / 'powershell.zip')
                sources += [HERE / 'quit.ps1', PROTO.parent / 'windows-msi-interop/reverse/quit-source.ps1',
                            REPO / 'packaging/windows/Test-InstalledUpgrade.ps1']
            entrypoint = HERE / 'import_trial.py'
            if args.stage in ('repeat-control', 'repeat-import'):
                if not args.returned_wpf:
                    parser.error('Supply the successful WPF rollback receipt from this donor')
                returned = json.loads(args.returned_wpf.read_bytes())
                if (returned.get('status') != 'passed' or returned['result']['stage'] != 'rollback'
                        or returned['result']['result']['newShippingUpload'] != 1):
                    parser.error('Expected a real return of the two mapped originals and one new WPF upload')
                shutil.copyfile(args.returned_wpf, dvd / 'returned-wpf.json')
                entrypoint = HERE/'repeat_import.py'
                sources.append(HERE.parent/'successor_reservation.py')
                sources += [entrypoint, HERE/'repeat_import.ps1', HERE/'launch_controls.ps1', PROTO/'windows_editor.py']
            for source in sources:
                target = dvd / source.relative_to(REPO)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            if power:
                shutil.copyfile(HERE / 'powercut.ps1', dvd / 'run.ps1')
            else:
                entry = str(entrypoint.relative_to(REPO)).replace('/', '\\')
                (dvd / 'run.ps1').write_text(MEDIA['BOOTSTRAP'].replace('windows_guest.py', entry), encoding='ascii')
        (dvd / 'run.cmd').write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        manifest = dict(stage=args.stage, revision=args.revision,
                        files={p.relative_to(dvd).as_posix():sha(p) for p in sorted(dvd.rglob('*')) if p.is_file()})
        (dvd / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        iso = args.output / 'inputs.iso'
        subprocess.run(['xorriso','-as','mkisofs','-quiet','-iso-level','3','-J','-R','-V','IFWIMPORT','-o',iso.resolve(),dvd], check=True)
        (args.output / 'inputs.json').write_text(json.dumps({**manifest,'dvdSha256':sha(iso),
              'manifestSha256':sha(dvd / 'manifest.json')}, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
